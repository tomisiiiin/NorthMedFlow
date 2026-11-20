"""
Does the stockout-risk classifier predict real stockouts? (SCRUM-53 follow-up)

Compares, on HELD-OUT FUTURE days scored against what actually happened:

    V1 rule                   no model: at risk iff stock <= recent average x delivery time
    XGBoost, rule labels      the original production classifier (learns the rule)
    XGBoost, outcome labels   the new production classifier (learns from realized usage)
    Logistic, outcome labels  a simple linear model on the same outcome labels

Split is chronological, not random: training windows (and the future days their
outcome labels look at) all fall inside the first `split_day` days; test windows
start at or after it. A random split of overlapping windows from the same
series would leak information between train and test.

Ground truth for every test row is the outcome label - did realized usage over
the next `lead_time_days` use up the stock? - since that is the event a nurse
actually cares about. Test stock levels are drawn continuously around each
window's break-even point (not the fixed training multipliers), so the models
are scored on stock levels they have not seen.

Works on plain daily series (no database), so it can run on the project's
synthetic generator for any seed.
"""

import math
import random

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, f1_score, precision_score, recall_score, roc_auc_score

from .dataset import SYNTHETIC_STOCK_MULTIPLIERS, WINDOW_STRIDE_DAYS
from .features import FEATURE_COLUMNS, MIN_HISTORY_DAYS, build_feature_row, to_feature_dict
from .models import train_logistic_regression, train_xgboost_classifier

TEST_STRIDE_DAYS = 7
TEST_STOCK_DRAWS = 3
TEST_STOCK_RANGE = (0.3, 2.5)  # x break-even, same span as the training multipliers

MODELS = ["V1 rule", "XGBoost, rule labels", "XGBoost, outcome labels", "Logistic, outcome labels"]


def _row(facility, product, criticality, stock, window, lead_time_days, future, synthetic=True):
    feature_row = build_feature_row(
        facility=facility, product=product, quantity_on_hand=stock, reorder_point=0,
        delivery_time_days=lead_time_days, criticality=criticality, daily_quantities=window,
        quantity_on_hand_is_synthetic=synthetic, future_quantities=future,
    )
    return {"at_risk": feature_row.at_risk, **to_feature_dict(feature_row)}


def training_rows(series, criticality, lead_time_days, split_day, label):
    """series: {(facility, product): [daily usage]}. Windows + their future days end before split_day."""
    future_days = math.ceil(lead_time_days)
    rows = []
    for (facility, product), values in series.items():
        history = values[:split_day]
        for window_end in range(MIN_HISTORY_DAYS, len(history) - future_days + 1, WINDOW_STRIDE_DAYS):
            window = history[:window_end]
            future = history[window_end:window_end + future_days] if label == "outcome" else None
            breakeven = sum(window[-7:]) / 7 * lead_time_days
            for multiplier in SYNTHETIC_STOCK_MULTIPLIERS:
                rows.append(_row(facility, product, criticality[product], breakeven * multiplier,
                                 window, lead_time_days, future))
    return pd.DataFrame(rows)


def test_rows(series, criticality, lead_time_days, split_day, seed):
    """Held-out rows from split_day on, always labelled by what actually happened."""
    rng = random.Random(f"{seed}:label-test")
    future_days = math.ceil(lead_time_days)
    rows = []
    for (facility, product), values in series.items():
        for window_end in range(split_day, len(values) - future_days + 1, TEST_STRIDE_DAYS):
            window = values[:window_end]
            future = values[window_end:window_end + future_days]
            breakeven = sum(window[-7:]) / 7 * lead_time_days
            for _ in range(TEST_STOCK_DRAWS):
                stock = breakeven * rng.uniform(*TEST_STOCK_RANGE)
                rows.append(_row(facility, product, criticality[product], stock, window, lead_time_days, future))
    return pd.DataFrame(rows)


def _metrics(actual, probabilities):
    predicted = (probabilities >= 0.5).astype(int)
    return {
        "roc_auc": float(roc_auc_score(actual, probabilities)),
        "brier": float(brier_score_loss(actual, probabilities)),
        "precision": float(precision_score(actual, predicted, zero_division=0)),
        "recall": float(recall_score(actual, predicted, zero_division=0)),
        "f1": float(f1_score(actual, predicted, zero_division=0)),
        "positive_rate": float(actual.mean()),
    }


def rule_probability(test, lead_time_days):
    """The V1 buffer rule as a 0/1 'probability': stock <= recent average x delivery time."""
    return (test["quantity_on_hand"] <= test["avg_usage"] * lead_time_days).astype(float).to_numpy()


def evaluate(series, criticality, lead_time_days, split_day, seed) -> dict:
    """{model name: metrics} for one dataset."""
    test = test_rows(series, criticality, lead_time_days, split_day, seed)
    rule_train = training_rows(series, criticality, lead_time_days, split_day, "rule")
    outcome_train = training_rows(series, criticality, lead_time_days, split_day, "outcome")
    features, actual = test[FEATURE_COLUMNS], test["at_risk"]

    probabilities = {
        "V1 rule": rule_probability(test, lead_time_days),
        "XGBoost, rule labels": train_xgboost_classifier(rule_train).predict_proba(features)[:, 1],
        "XGBoost, outcome labels": train_xgboost_classifier(outcome_train).predict_proba(features)[:, 1],
        "Logistic, outcome labels": train_logistic_regression(outcome_train).predict_proba(features)[:, 1],
    }
    results = {name: _metrics(actual, np.asarray(p)) for name, p in probabilities.items()}
    for name in results:
        results[name]["test_rows"] = len(test)
    return results
