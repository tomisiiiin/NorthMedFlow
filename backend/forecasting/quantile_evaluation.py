"""
Held-out evaluation of safety-stock quantiles: the normal approximation the
optimizer used vs the learned quantile model (forecasting/quantile.py).

Chronological: the model trains on days before `split_day` only; every test
window ends on or after it and is scored against the demand that actually
followed. For each item the quantile asked for is its tier's service level
(vital 95%, essential 90%, non-essential 80%).

Metrics per tier:
    coverage      share of test windows where actual demand <= the predicted quantile
                  (should be close to the target level: 0.95 / 0.90 / 0.80)
    coverage_gap  coverage - target (negative = under-covered = more stockouts than intended)
    pinball       quantile (pinball) loss, divided by the item's mean demand over the window,
                  so items of different volumes count equally - lower is better
    stock_ratio   predicted quantile / (7-day average x H): how much stock the method asks for
"""

from collections import defaultdict
from statistics import mean

from .quantile import (
    TIER_QUANTILE,
    normal_total_demand_quantile,
    train_quantile_model,
)

TEST_HORIZONS = (13, 15, 18)  # 7-day review + 6-day transit + 0 / 2 / 5-day weather buffer
TEST_STRIDE_DAYS = 3
METHODS = ["Normal approximation (z x sigma x sqrt(H))", "Quantile model (XGBoost)"]


def _pinball(actual, predicted, q):
    return q * (actual - predicted) if actual >= predicted else (1 - q) * (predicted - actual)


def evaluate(series_by_pair, criticality, split_day) -> dict:
    """{method: {tier: metrics}} for one dataset. series_by_pair: {(facility, product): [daily usage]}."""
    model = train_quantile_model([values[:split_day] for values in series_by_pair.values()])

    requests, meta = [], []
    for (facility, product), values in series_by_pair.items():
        tier = criticality[product]
        q = TIER_QUANTILE[tier]
        for horizon in TEST_HORIZONS:
            for end in range(split_day, len(values) - horizon + 1, TEST_STRIDE_DAYS):
                history = values[:end]
                actual = sum(values[end:end + horizon])
                requests.append((history, horizon, q))
                meta.append((tier, q, actual, mean(history[-7:]) * horizon, horizon, history))

    learned = model.total_demand_quantiles(requests)
    scores = {method: defaultdict(lambda: {"covered": 0, "pinball": 0.0, "ratio": 0.0, "n": 0}) for method in METHODS}
    for (tier, q, actual, point, horizon, history), learned_q in zip(meta, learned):
        normal_q = normal_total_demand_quantile(history, horizon, tier)
        scale = actual / horizon if actual > 0 else 1.0
        for method, predicted in zip(METHODS, (normal_q, learned_q)):
            s = scores[method][tier]
            s["covered"] += actual <= predicted
            s["pinball"] += _pinball(actual, predicted, q) / (scale * horizon)
            s["ratio"] += predicted / point if point > 0 else 1.0
            s["n"] += 1

    results = {}
    for method, by_tier in scores.items():
        results[method] = {}
        for tier, s in by_tier.items():
            coverage = s["covered"] / s["n"]
            results[method][tier] = {
                "target": TIER_QUANTILE[tier],
                "coverage": coverage,
                "coverage_gap": coverage - TIER_QUANTILE[tier],
                "pinball": s["pinball"] / s["n"],
                "stock_ratio": s["ratio"] / s["n"],
                "n": s["n"],
            }
    return results
