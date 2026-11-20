# Stockout-Risk Classifier: Model Choice (Week 7)

## Decision

**XGBoost is the chosen stockout-risk classifier.**

(Revised 2026-11-09 - originally Logistic Regression, on a near-tied result from before
Aditi's inventory-level fix. See "Why this changed" below.)

## Results

`scripts/evaluate_stockout_risk.py`, trained on 7207 rows and tested on 1802 held-out rows
(stratified split, never seen during training) from `data/stockout_risk_dataset.csv`, rebuilt
after Aditi lowered several synthetic inventory levels to realistic values (previously every
product was comfortably stocked, so the dataset leaned more heavily on the synthetic stock-level
sweeps described in `features.py`'s docstring - now a meaningful share of the at-risk examples
come from real, not swept, inventory numbers):

| Model | Precision | Recall | F1 | ROC-AUC |
|---|---|---|---|---|
| Logistic Regression | **0.968** | 0.966 | 0.967 | 0.993 |
| **XGBoost** | 0.967 | **0.979** | **0.973** | **0.996** |

Not a tie this time - XGBoost leads on recall, F1, and ROC-AUC, only a hair behind on
precision.

## Why this changed from the original decision

The original comparison (see the first entry in git history for this file) was run against
inventory data where literally nothing was realistically low - every at-risk example in that
dataset came from the synthetic stock-level sweep in `build_stockout_risk_dataset.py`, not real
observed stock. That made the two models' scores nearly indistinguishable, and the tie-breaker
was Logistic Regression's interpretability advantage, not a real performance edge.

With real at-risk examples now in the mix, XGBoost's recall advantage (97.9% vs 96.6%) is a
real, repeatable gap, not noise - and recall matters more than precision for this specific
decision: missing a product that's genuinely about to stock out is worse than a false alarm
that gets double-checked and dismissed. That's enough to outweigh Logistic Regression's
interpretability edge this time.

## Why both scores are still high (worth being upfront about)

Both models still score 96%+ across the board. Still explained, not a bug, same reasoning as
before: the label is a close-to-deterministic function of several of the same numbers used as
features (`quantity_on_hand`, `avg_usage`, `delivery_time_days`), by design - see
`features.py`'s docstring. The classifier's job is to learn to approximate `scoring.py`'s
already-validated rule from leading indicators, not to discover a hidden pattern in noisy
real-world outcome data.

**Caveat for the report, unchanged:** describe this as "the classifier learned to reproduce a
known deterministic rule from leading indicators," not "the classifier discovered real-world
stockout risk." True generalization to novel situations would need real historical stockout
outcome data, which doesn't exist in this project yet.

## What "chosen" means in code

`risk.models.train_xgboost_classifier` is the production stockout-risk classifier.
`train_logistic_regression` is kept (not deleted) as the comparison baseline and as a fallback
worth re-checking if the dataset's composition changes again (e.g. once real weather/transport
data feeds into a future version of this model).

## Update (SCRUM-53 follow-up): trained on real outcomes, not the rule

The policy evaluation (`docs/policy-evaluation.md`) found that the classifier above changed no shipment decision,
because its label is the `buffer_days <= 0` rule computed from its own features - it can only re-learn that rule.

The production classifier (`risk/dataset.py`, `risk/predictor.py`) is now trained on an **outcome label**: for a
snapshot with stock S and delivery time L, did the usage that actually happened over the next L days use up S? Same
features, same XGBoost settings. A pair needs L days of usage after a window for it to be labelled, so a very young
database may have nothing to train on yet; that is now a clean 404 / "prediction unavailable" instead of an error.

Scored on held-out future days against what actually happened (chronological split, 5 seeds x 3 noise levels,
`python -m scripts.evaluate_stockout_labels`), the outcome-label model beats the rule-label model in every seed at
every noise level, and beats the plain V1 rule only when demand is noisy (30% extra noise: Brier 0.051 vs 0.070).
A logistic regression on the same labels is as accurate on probabilities (Brier) - XGBoost ranks risk best (AUC)
but is less well calibrated. Full tables: "Stockout-risk classifier" in `docs/policy-evaluation.md`.
