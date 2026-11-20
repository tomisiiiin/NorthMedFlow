# Demand Forecasting: Model Choice (Week 7)

## Decision

**Moving Average is the chosen forecasting method.** Not Linear Regression, not XGBoost,
even though both are "real" ML models and Moving Average is just arithmetic.

## Why

`scripts/evaluate_forecasting.py` trains and evaluates all three methods across every
facility/product combination in `data/synthetic_usage_records.csv` (100 series, 80/20
chronological train/test split, held-out test data never seen during training). Result,
averaged across all series:

| Model | MAE | RMSE |
|---|---|---|
| **Moving Average** | **1.246** | **1.933** |
| Linear Regression | 1.319 | 2.085 |
| XGBoost | 1.344 | 2.089 |

Moving Average has the lowest error on both metrics. This isn't a case of "the ML models
are broken" - `test_forecasting.py` confirms both train and predict correctly. It's a real,
honest finding: the synthetic usage data (generated with fairly simple seasonal/weekday
multipliers - see `backend/scripts/generate_usage_data.py`) doesn't have complex enough
structure for a model that can learn non-linear patterns (XGBoost) or feature interactions
(Linear Regression) to find an edge over "what did the last 7 days look like."

## Why we're not forcing a fancier model to "win"

Reporting the model that actually performs best, even when it's the simplest one, is the
right call methodologically - not reporting that would mean cherry-picking a worse result to
look more sophisticated, which defeats the point of evaluating rigorously in the first place.
The evaluation methodology (multiple models, proper train/test split, held-out metrics) is
itself the ML/data-science content here, independent of which model happened to win.

This also isn't the project's only ML component - stockout-risk and transport-disruption-risk
are genuine classification tasks (Week 7-8), where a learned model is expected to meaningfully
outperform a naive baseline, unlike smooth day-to-day usage trends.

## Caveat, for the record

This conclusion is specific to the *synthetic* usage data. Real-world medical supply demand
is typically noisier and has sharper, less-regular spikes (disease outbreaks, supply chain
disruptions, etc.) that a naive moving average handles poorly - so this finding should not be
read as "simple always beats ML," only as "on this dataset, it did." Worth re-running this
comparison if/when real usage data becomes available.

## What "chosen" means in code

`forecasting.baselines.moving_average_forecast` is the production forecasting function.
`forecasting.models.train_linear_regression` / `train_xgboost` are kept (not deleted) since
they're valuable to show the comparison was actually done, and as a baseline to re-check
against if real usage data ever replaces the synthetic set.

## Update: learned demand quantiles for safety stock

The moving average above is still the **point** forecast (expected demand). Safety stock - how much extra to hold so
a vital item covers 95% of outcomes - used the textbook normal approximation z x sigma x sqrt(H). On held-out days it
fell well short of its promise: the "95%" level for vital items covered only about 75-78% of real outcomes, because
demand drifts and spikes instead of being normal and stationary.

`forecasting/quantile.py` now learns those quantiles directly: one XGBoost model with the quantile loss predicts the
80th / 90th / 95th percentile of demand over the coverage period (non-essential / essential / vital), trained on all
items at once by predicting future demand relative to each item's recent average. Its tails are then **conformally
calibrated** on the most recent quarter of the history (conformalized quantile regression), because an uncalibrated
quantile model also came out too narrow on new data.

Held-out result (`python -m scripts.evaluate_quantiles`, 5 seeds x 3 noise levels): vital coverage 94-95% against
the 95% target (normal approximation: 75-78%), and 31-55% lower pinball loss for every tier in every seed. In the
policy simulation it cuts vital stockout-days by roughly 60%. The optimizer now uses it in production
(`optimization/inputs.py`); items with under 28 days of history keep the normal approximation, with a note.
Full tables: "Safety stock" in `docs/policy-evaluation.md`.
