# Stockout-Risk Classifier: Model Choice (Week 7)

## Decision

**Logistic Regression is the chosen stockout-risk classifier.**

## Results

`scripts/evaluate_stockout_risk.py`, trained on 7207 rows and tested on 1802 held-out rows
(stratified split, never seen during training) from `data/stockout_risk_dataset.csv`:

| Model | Precision | Recall | F1 | ROC-AUC |
|---|---|---|---|---|
| **Logistic Regression** | **0.974** | 0.968 | **0.971** | 0.995 |
| XGBoost | 0.973 | 0.968 | 0.970 | **0.997** |

Essentially a tie - XGBoost's ROC-AUC is marginally higher, Logistic Regression's F1 is
marginally higher. Neither difference is large enough to be the deciding factor.

## Why Logistic Regression, given the near-tie

Same philosophy as the forecasting decision (see `forecasting/MODEL_CHOICE.md`): don't reach
for the more complex model unless it actually earns it, and here it didn't - the gap is
noise-sized, not a real performance advantage. On top of that, Logistic Regression has a real
practical edge for this specific use case: it's directly interpretable (its coefficients show
exactly how much each feature pushes the risk prediction up or down), which matters for a
decision-support tool a coordinator needs to trust and potentially question - "why is this
flagged as at-risk?" has a legible answer with Logistic Regression that XGBoost's ensemble of
trees doesn't give as directly.

## Why both scores are so high (worth being upfront about)

Both models score 97%+ across the board, which could look suspicious. It's explained, not a
bug: as documented in `features.py`, the label is a close-to-deterministic function of several
of the same numbers used as features (quantity_on_hand, avg_usage, delivery_time_days), by
design - the classifier's job here is to learn to approximate `scoring.py`'s already-validated
rule from leading indicators, not to discover a hidden pattern in noisy real-world outcome
data. A near-perfect score means both models correctly recovered that rule, which is a
legitimate result given the setup - not evidence the dataset or the evaluation is broken.

**Caveat for the report:** this should be described honestly as "the classifier learned to
reproduce a known deterministic rule from leading indicators," not "the classifier discovered
97% of real-world stockout risk" - those are different claims, and only the first one is
actually what was tested here. True generalization to novel situations would need real
historical stockout outcome data, which doesn't exist in this project yet.

## What "chosen" means in code

`risk.models.train_logistic_regression` is the production stockout-risk classifier.
`train_xgboost_classifier` is kept (not deleted) as the comparison baseline, same reasoning as
keeping the forecasting comparison models.
