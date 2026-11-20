"""
Quantile demand model for safety stock (improvement after the SCRUM-53 evaluation).

The optimizer's full target is   T = d x H + safety stock,
and safety stock used the textbook normal approximation   z_tier x sigma x sqrt(H)
(sigma = std of the last 28 days). That assumes demand is normal, independent
day to day and centred on the 7-day average - none of which the evaluation
data guarantees (seasonal drift, spikes, noise that scales with volume).

This module learns the high quantiles directly instead. For a horizon of H days
it predicts the q-th quantile of total demand over the next H days, with q set
by criticality to the same service levels the z values stand for:

    vital 95%   essential 90%   non-essential 80%

One XGBoost model (objective "reg:quantileerror", all three quantiles at once)
is trained across every item series. To pool series of very different volumes,
the target is a RATIO - average daily demand over the next H days divided by the
item's recent 7-day average - and the features are scale-free too. The quantile
of total demand is then  ratio_q x recent average x H, and the safety stock the
optimizer adds is  max(0, that - d x H).

Calibration (conformalized quantile regression, Romano et al., 2019): a raw
quantile model's tails come out too narrow on new data - on held-out series its
"95%" covered only ~84%, and more trees made it worse (it learns the overlapping
training windows too closely). So the model is fitted on the first 75% of each
series and its quantiles are then shifted on the most recent 25%: for level q
the shift is the q-th quantile of (actual ratio - predicted ratio) there, which
makes coverage on that calibration period equal q. Calibrating on the most
recent days also adapts the tails to recent drift.

Like the forecasting baselines, this works on plain daily series (no database).
"""

import math
from statistics import mean, pstdev

import numpy as np
import pandas as pd
from xgboost import XGBRegressor

TIER_QUANTILE = {"vital": 0.95, "essential": 0.90, "non_essential": 0.80}
QUANTILE_LEVELS = sorted(set(TIER_QUANTILE.values()))

MIN_HISTORY_DAYS = 28
CALIBRATION_FRACTION = 0.25  # most recent share of each series used to calibrate the quantiles
TRAIN_STRIDE_DAYS = 7
# Coverage periods to learn: H = review (7) + lead time + weather buffer covers roughly 9-21 days here.
TRAIN_HORIZONS = (9, 11, 13, 15, 17, 19, 21)

FEATURE_COLUMNS = ["horizon", "avg28_ratio", "std28_ratio", "std7_ratio", "trend", "max7_ratio"]


def quantile_features(history, horizon) -> dict:
    """Scale-free features from the usage observed so far (oldest first)."""
    if len(history) < MIN_HISTORY_DAYS:
        raise ValueError(f"At least {MIN_HISTORY_DAYS} days of history are required.")
    recent, previous, month = history[-7:], history[-14:-7], history[-28:]
    base = mean(recent)
    scale = base if base > 0 else 1.0
    previous_mean = mean(previous)
    return {
        "horizon": float(horizon),
        "avg28_ratio": mean(month) / scale,
        "std28_ratio": pstdev(month) / scale,
        "std7_ratio": pstdev(recent) / scale,
        "trend": (base - previous_mean) / previous_mean if previous_mean > 0 else 0.0,
        "max7_ratio": max(recent) / scale,
    }


def training_rows(series_list, horizons=TRAIN_HORIZONS, stride=TRAIN_STRIDE_DAYS, first_end=None) -> pd.DataFrame:
    """
    One row per (series, window end, horizon); target = future average / recent average.
    first_end: {series index: earliest window end} - used to build calibration rows from
    the most recent part of each series only.
    """
    rows = []
    for index, values in enumerate(series_list):
        values = list(values)
        start = max(MIN_HISTORY_DAYS, (first_end or {}).get(index, 0))
        for horizon in horizons:
            for end in range(start, len(values) - horizon + 1, stride):
                history = values[:end]
                base = mean(history[-7:])
                if base <= 0:
                    continue
                future_mean = sum(values[end:end + horizon]) / horizon
                rows.append({**quantile_features(history, horizon), "target": future_mean / base})
    return pd.DataFrame(rows)


class QuantileDemandModel:
    def __init__(self, n_estimators=300, max_depth=3, learning_rate=0.05):
        self.model = XGBRegressor(
            objective="reg:quantileerror",
            quantile_alpha=np.array(QUANTILE_LEVELS),
            n_estimators=n_estimators,
            max_depth=max_depth,
            learning_rate=learning_rate,
            random_state=42,
            n_jobs=1,
        )
        self.offsets = np.zeros(len(QUANTILE_LEVELS))  # conformal shifts, set by calibrate()

    def fit(self, rows: pd.DataFrame):
        self.model.fit(rows[FEATURE_COLUMNS], rows["target"])
        return self

    def _raw_ratios(self, features: pd.DataFrame) -> np.ndarray:
        predictions = np.asarray(self.model.predict(features[FEATURE_COLUMNS]))
        return predictions.reshape(-1, 1) if predictions.ndim == 1 else predictions

    def calibrate(self, rows: pd.DataFrame):
        """Conformal shift per level: the q-th quantile of (actual - predicted) on held-back rows."""
        residuals = rows["target"].to_numpy()[:, None] - self._raw_ratios(rows)
        self.offsets = np.array([
            np.quantile(residuals[:, j], q, method="higher") for j, q in enumerate(QUANTILE_LEVELS)
        ])
        return self

    def predict_ratios(self, feature_rows: list[dict]) -> np.ndarray:
        """(n, len(QUANTILE_LEVELS)) calibrated ratios, sorted per row so quantiles never cross."""
        predictions = self._raw_ratios(pd.DataFrame(feature_rows)) + self.offsets
        return np.sort(np.maximum(predictions, 0.0), axis=1)

    def total_demand_quantile(self, history, horizon, quantile) -> float:
        """q-th quantile of total demand over the next `horizon` days."""
        return self.total_demand_quantiles([(history, horizon, quantile)])[0]

    def total_demand_quantiles(self, requests) -> list[float]:
        """Batch version: requests = [(history, horizon, quantile), ...]."""
        if not requests:
            return []
        ratios = self.predict_ratios([quantile_features(h, horizon) for h, horizon, _ in requests])
        out = []
        for (history, horizon, quantile), row in zip(requests, ratios):
            column = QUANTILE_LEVELS.index(quantile)
            out.append(float(row[column] * mean(history[-7:]) * horizon))
        return out


def train_quantile_model(series_list, horizons=TRAIN_HORIZONS, calibrate=True):
    """
    Fitted (and, by default, conformally calibrated) QuantileDemandModel, or None if there
    isn't enough history to train on. Calibration needs enough recent windows too; without
    them the model is returned uncalibrated.
    """
    series_list = [list(values) for values in series_list]
    if calibrate:
        cuts = {i: int(len(values) * (1 - CALIBRATION_FRACTION)) for i, values in enumerate(series_list)}
        fit_rows = training_rows([values[:cuts[i]] for i, values in enumerate(series_list)], horizons)
        calibration_rows = training_rows(series_list, horizons, first_end=cuts)
        if len(fit_rows) >= 50 and len(calibration_rows) >= 30:
            return QuantileDemandModel().fit(fit_rows).calibrate(calibration_rows)
    rows = training_rows(series_list, horizons)
    if len(rows) < 50:
        return None
    return QuantileDemandModel().fit(rows)


def normal_total_demand_quantile(history, horizon, criticality) -> float:
    """The optimizer's original target: 7-day average x H + z x sigma(last 28 days) x sqrt(H)."""
    from optimization.solver import SERVICE_LEVEL_Z

    window = history[-28:]
    sigma = pstdev(window) if len(history) >= 14 else 0.0
    return mean(history[-7:]) * horizon + SERVICE_LEVEL_Z[criticality] * sigma * math.sqrt(horizon)
