# Policy evaluation: ML-driven system vs. naive baseline (SCRUM-53)

Does NorthMedFlow's full system (forecasts, stockout risk and transport risk feeding the optimizer) prevent more
stockouts of vital supplies than simpler ways of deciding what to ship? This document describes the simulation
used to answer that, defines the metrics, reports the results and lists what the results do **not** show.

Everything here runs on **synthetic** data. The numbers compare policies with each other under the same
assumptions; they are not predictions of real-world stockouts.

## How to reproduce

From `backend/` with the venv active:

```bash
python -m scripts.evaluate_policies            # full grid: 5 seeds x 3 noise levels x 3 capacity levels
python -m scripts.evaluate_policies --quick    # 2 seeds, no extra noise - a quick check
python -m scripts.sensitivity_analysis         # one-at-a-time sensitivity of the assumed parameters (~5 min)
python -m scripts.evaluate_stockout_labels     # classifier vs real outcomes on held-out days (~20 s)
python -m scripts.evaluate_quantiles           # safety-stock quantiles vs real outcomes (~2 min)
python -m pytest app/tests/test_simulation.py -v
```

The script rewrites the [Results](#results) section below, `docs/evaluation/vital-stockout-days.svg` and the raw
per-run metrics in `docs/evaluation/policy-evaluation-results.json`. It uses the real 2025 ECCC weather file
(`data/real_weather_observations_structured.csv`) when it is present; without it every day's transport risk is
"unknown".

## The simulation

`backend/simulation/harness.py` replays the **last 90 days** of the synthetic usage year (3 Oct - 31 Dec 2025) at
each of the 5 facilities, for the 20 products. The first 275 days are history.

- Every **7 days** each facility gets one shipment. A policy decides how many units of each product go on it,
  within that facility's weight capacity.
- The shipment arrives after the **6-day** nominal transit plus that shipment's actual delay.
- Each day, **actual usage** - not any forecast - is served from stock. Demand that cannot be served is lost
  (no backorders), and that item-day counts as a stockout day.
- Order within a day: shipments due today arrive, then (on a shipment day) the policy decides, then demand is served.

**What a policy can and cannot see.** At each decision it gets usage observed *before* that day, stock on hand,
stock in transit, the nominal transit time, the capacity and that day's weather assessment. Future demand and
actual delays are kept in the scenario and never passed to a policy. Before the replay a policy may train on the
275 history days only (the full system trains its stockout-risk classifier this way, so it never sees the days it
is tested on). Tests check both rules.

**Identical scenarios.** A scenario is fixed by its seed, noise level and capacity level. All five policies run on
the same scenario object: same demand, same starting stock, same delays, same weather. For a given seed the
starting stock and delays are also identical across noise and capacity levels, so differences between settings are
paired too.

### Policies

| Policy | Order of priority | Quantity |
|---|---|---|
| **Naive** | Lowest days of stock cover first (stock / average usage). Ignores criticality, risk and weather. | Each item up to average usage x (7 + 6) days, greedily in that order until the shipment is full |
| **V1 rule-based** | The Progress Report 1 score, `app/scoring.py`: criticality x 10 - buffer days, highest first | Same rule as Naive |
| **Full system** | `optimize_shipments`: vital expected demand, then vital safety stock, then essential, then non-essential, each weighted by 1 + stockout probability | Up to the solver's target: 7-day moving-average forecast x (7 + 6 + weather buffer) + safety stock from the learned demand quantiles |
| Full system, no stockout-risk model | Ablation: as Full system with alpha = 0, so the classifier has no effect | as Full system |
| Full system, no weather buffer | Ablation: as Full system with the weather delay buffer set to 0 days | as Full system |
| Full system, rule-label risk model | Variant: the stockout classifier trained on the original rule label instead of real outcomes | as Full system |
| Full system, original stage order | Variant: the optimizer without the vital-safety-stock stage (vital safety stock only after every tier's expected demand) | as Full system |
| Full system, normal safety stock | Variant: safety stock from the textbook formula z x sigma x sqrt(H) instead of the learned quantiles | as Full system, but normal-approximation safety stock |
| **Classical base-stock** | Textbook periodic-review order-up-to policy: vital, then essential, then non-essential; within a tier lowest days of cover first | Up to forecast x (7 + 6) + z x sigma x sqrt(13), with the same forecast, sigma and tier z values as the full system, greedily until the shipment is full |

The two baselines share one quantity rule on purpose, so the only difference between them is the order. "Average
usage" for both is the all-history mean, which is exactly what `GET /priorities` feeds the V1 score. The full system
reuses the production code unchanged: the forecast and demand-variability fallbacks from `optimization/inputs.py`,
the XGBoost classifier and its features from `risk/`, the low/moderate/high/unknown = 0/2/5/2-day buffer table, and
the solver. "Stock" always means on hand + in transit, so no policy re-orders what is already on its way.

The two ablations come from the formulation doc (section 12): whether the ML stockout probability actually helps
inside the optimizer is "an empirical question for the SCRUM-53 ablation, not assumed".

### Scenarios

| Factor | Levels | Why |
|---|---|---|
| Seed | 42, 43, 44, 45, 46 | Each seed regenerates the usage year with the project's own generator (`scripts/generate_usage_data.py`; seed 42 is the project dataset), and draws its own starting stock and delays |
| Extra demand noise | 0%, 15%, 30% | Each day's usage x Normal(1, noise), on the whole year. Tests whether the result survives demand that is harder to forecast than the generator's built-in ~10% |
| Capacity | 100%, 80%, 60% of the SCRUM-45 weekly capacity | 100% is 1.10 x expected weekly demand weight; at 80% and 60% not everything fits, which is when prioritization matters |

That gives 45 scenarios x 9 policies = 405 runs.

## Metrics

All metrics are summed over the 5 facilities and 90 days, then reported as mean ± standard deviation over the 5
seeds for each noise and capacity setting.

| Metric | Definition | Why this metric |
|---|---|---|
| **Vital stockout-days** (headline) | Number of item-days on which a vital product's demand exceeded the stock available (30 vital series x 90 days = 2,700 item-days) | Running out of IV fluids or needles is the failure the system exists to prevent. Counting days (not units) treats a shortage of a small-volume item like sharps containers as seriously as one of a high-volume item, which units would not |
| **Criticality-weighted stockout-days** | Stockout-days weighted 3 / 2 / 1 for vital / essential / non-essential | The same VEN weights as the V1 score and the optimizer, so a system that protects vital items by starving everything else does not look better than it is |
| **Fill rate** | Units served / units demanded, all items (also reported for vital only) | The standard service measure. It is dominated by high-volume items (gloves, masks), so it shows whether the gains on vital items cost overall service |
| **Capacity use** | Shipped kg / available kg, over all shipments | Shows whether a policy wins by shipping more, and how much room it leaves unused |

A partial day counts as a stockout day: if 10 units are needed and 6 are available, that day is a stockout.

**When an improvement is claimed.** Differences are paired by seed (same scenario, different policy). A setting is
only described as better or worse when every seed agrees on the direction; otherwise it is reported as mixed. The
"What the numbers support" list below is generated from these paired differences, not written by hand.

## Results

<!-- RESULTS:START (generated by backend/scripts/evaluate_policies.py - do not edit by hand) -->

_Generated 2026-11-20 from 405 runs: seeds 42, 43, 44, 45, 46; 90-day replay, shipments every 7 days, 6-day nominal transit; weather: real 2025 ECCC observations. Values are mean ± standard deviation over the 5 seeds._

### Headline: vital stockout-days

Item-days on which a vital supply could not meet that day's demand (30 vital item series: 5 facilities x 6 vital products, over 90 days). Lower is better.

| Capacity | Extra noise | Naive | V1 rule-based | Classical base-stock | Full system | Full system, no stockout-risk model | Full system, rule-label risk model | Full system, original stage order | Full system, normal safety stock | Full system, no weather buffer |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100% | 0% | 266 ± 21 | 266 ± 21 | 123 ± 19 | 44 ± 12 | 44 ± 12 | 44 ± 12 | 51 ± 13 | 103 ± 24 | 55 ± 15 |
| 100% | 15% | 264 ± 25 | 264 ± 25 | 121 ± 18 | 41 ± 8 | 41 ± 8 | 41 ± 8 | 50 ± 11 | 100 ± 17 | 52 ± 11 |
| 100% | 30% | 280 ± 26 | 280 ± 26 | 127 ± 16 | 37 ± 8 | 37 ± 8 | 37 ± 8 | 46 ± 13 | 106 ± 14 | 45 ± 9 |
| 80% | 0% | 514 ± 15 | 266 ± 21 | 123 ± 19 | 44 ± 12 | 44 ± 12 | 44 ± 12 | 170 ± 21 | 103 ± 24 | 55 ± 15 |
| 80% | 15% | 513 ± 21 | 264 ± 25 | 121 ± 18 | 41 ± 8 | 41 ± 8 | 41 ± 8 | 181 ± 13 | 100 ± 17 | 52 ± 11 |
| 80% | 30% | 484 ± 38 | 280 ± 26 | 127 ± 16 | 37 ± 8 | 37 ± 8 | 37 ± 8 | 215 ± 13 | 106 ± 14 | 45 ± 9 |
| 60% | 0% | 973 ± 13 | 266 ± 21 | 123 ± 19 | 44 ± 12 | 44 ± 12 | 44 ± 12 | 182 ± 21 | 103 ± 24 | 55 ± 15 |
| 60% | 15% | 961 ± 22 | 264 ± 25 | 121 ± 18 | 41 ± 8 | 41 ± 8 | 41 ± 8 | 202 ± 20 | 100 ± 17 | 52 ± 11 |
| 60% | 30% | 954 ± 9 | 280 ± 26 | 127 ± 16 | 37 ± 8 | 37 ± 8 | 37 ± 8 | 259 ± 23 | 106 ± 14 | 45 ± 9 |

![Vital stockout-days by policy and capacity](evaluation/vital-stockout-days.svg)

### What the numbers support

Generated from the paired (same-seed) differences below. A setting only counts as better or worse when every seed agrees.

- **Full system vs Naive, vital stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 929 ± 21 fewer (a reduction of 95% from Naive's 973) at 60% capacity, 0% extra noise.
- **Full system vs Naive, criticality-weighted stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 1616 ± 86 fewer (a reduction of 76% from Naive's 2140) at 100% capacity, 30% extra noise.
- **Full system vs Naive, fill rate:** Full system is better in every seed in 6 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 3. Largest consistent gain: 6.7% ± 0.3% higher at 100% capacity, 30% extra noise.
- **Full system vs V1, vital stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 242 ± 20 fewer (a reduction of 87% from V1 rule-based's 280) at 100% capacity, 30% extra noise.
- **Full system vs V1, criticality-weighted stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 1616 ± 86 fewer (a reduction of 76% from V1 rule-based's 2140) at 100% capacity, 30% extra noise.
- **Full system vs V1, fill rate:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 6.7% ± 0.3% higher at 100% capacity, 30% extra noise.
- **Full system vs classical base-stock, vital stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 90 ± 8 fewer (a reduction of 71% from Classical base-stock's 127) at 100% capacity, 30% extra noise.
- **Full system vs classical base-stock, criticality-weighted stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 694 ± 49 fewer (a reduction of 57% from Classical base-stock's 1218) at 100% capacity, 30% extra noise.
- **Full system vs classical base-stock, fill rate:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 3.1% ± 0.4% higher at 100% capacity, 30% extra noise.
- **Optimizer vs greedy base-stock (no weather buffer in either), vital stockout-days:** Full system, no weather buffer is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 82 ± 11 fewer (a reduction of 64% from Classical base-stock's 127) at 100% capacity, 30% extra noise.
- **Optimizer vs greedy base-stock (no weather buffer in either), criticality-weighted stockout-days:** Full system, no weather buffer is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 732 ± 68 fewer (a reduction of 60% from Classical base-stock's 1218) at 100% capacity, 30% extra noise.
- **Optimizer vs greedy base-stock (no weather buffer in either), fill rate:** Full system, no weather buffer is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 3.5% ± 0.5% higher at 100% capacity, 30% extra noise.
- **Learned quantile safety stock (vs normal formula), vital stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 68 ± 7 fewer (a reduction of 65% from Full system, normal safety stock's 106) at 100% capacity, 30% extra noise.
- **Learned quantile safety stock (vs normal formula), criticality-weighted stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 519 ± 66 fewer (a reduction of 50% from Full system, normal safety stock's 1043) at 100% capacity, 30% extra noise.
- **Learned quantile safety stock (vs normal formula), fill rate:** Full system is better in every seed in 6 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 3. Largest consistent gain: 2.4% ± 0.5% higher at 100% capacity, 30% extra noise.
- **Vital safety stock first (vs original stage order), vital stockout-days:** Full system is better in every seed in 7 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 2. Largest consistent gain: 222 ± 16 fewer (a reduction of 86% from Full system, original stage order's 259) at 60% capacity, 30% extra noise.
- **Vital safety stock first (vs original stage order), criticality-weighted stockout-days:** Full system is better in every seed in 6 of 9 settings, worse in every seed in 3, identical in 0 and mixed in 0. Largest consistent gain: 190 ± 42 fewer (a reduction of 3% from Full system, original stage order's 5558) at 60% capacity, 30% extra noise. Largest consistent loss: 68 ± 15 more at 100% capacity, 15% extra noise.
- **Vital safety stock first (vs original stage order), fill rate:** Full system is better in every seed in 0 of 9 settings, worse in every seed in 9, identical in 0 and mixed in 0. Largest consistent loss: 1.2% ± 0.1% lower at 80% capacity, 30% extra noise.
- **Stockout-risk model (ablation), vital stockout-days:** Full system is better in every seed in 0 of 9 settings, worse in every seed in 0, identical in 9 and mixed in 0.
- **Stockout-risk model (ablation), criticality-weighted stockout-days:** Full system is better in every seed in 2 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 7. Largest consistent gain: 44 ± 11 fewer (a reduction of 1% from Full system, no stockout-risk model's 5491) at 60% capacity, 0% extra noise.
- **Stockout-risk model (ablation), fill rate:** Full system is better in every seed in 0 of 9 settings, worse in every seed in 7, identical in 0 and mixed in 2. Largest consistent loss: 0.3% ± 0.1% lower at 80% capacity, 15% extra noise.
- **Weather buffer (ablation), vital stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 11 ± 9 fewer (a reduction of 20% from Full system, no weather buffer's 55) at 100% capacity, 0% extra noise.
- **Weather buffer (ablation), criticality-weighted stockout-days:** Full system is better in every seed in 3 of 9 settings, worse in every seed in 3, identical in 0 and mixed in 3. Largest consistent gain: 117 ± 21 fewer (a reduction of 4% from Full system, no weather buffer's 2695) at 80% capacity, 0% extra noise. Largest consistent loss: 53 ± 20 more at 60% capacity, 30% extra noise.
- **Weather buffer (ablation), fill rate:** Full system is better in every seed in 2 of 9 settings, worse in every seed in 6, identical in 0 and mixed in 1. Largest consistent gain: 0.3% ± 0.1% higher at 80% capacity, 0% extra noise. Largest consistent loss: 0.6% ± 0.1% lower at 100% capacity, 0% extra noise.

### Paired differences: vital stockout-days avoided

Baseline minus policy, per seed, then mean ± sd. Positive = the full system had fewer vital stockout-days.

| Capacity | Extra noise | Full system vs Naive | Full system vs V1 | Full system vs classical base-stock | Optimizer vs greedy base-stock (no weather buffer in either) | Learned quantile safety stock (vs normal formula) | Vital safety stock first (vs original stage order) | Stockout-risk model (ablation) | Weather buffer (ablation) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 100% | 0% | 221 ± 12 (5/5 seeds better) | 221 ± 12 (5/5 seeds better) | 79 ± 8 (5/5 seeds better) | 68 ± 10 (5/5 seeds better) | 59 ± 13 (5/5 seeds better) | 6 ± 6 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 11 ± 9 (5/5 seeds better) |
| 100% | 15% | 222 ± 18 (5/5 seeds better) | 222 ± 18 (5/5 seeds better) | 80 ± 11 (5/5 seeds better) | 69 ± 10 (5/5 seeds better) | 58 ± 8 (5/5 seeds better) | 9 ± 9 (3/5 seeds better) | 0 ± 0 (0/5 seeds better) | 10 ± 8 (5/5 seeds better) |
| 100% | 30% | 242 ± 20 (5/5 seeds better) | 242 ± 20 (5/5 seeds better) | 90 ± 8 (5/5 seeds better) | 82 ± 11 (5/5 seeds better) | 68 ± 7 (5/5 seeds better) | 9 ± 8 (4/5 seeds better) | 0 ± 0 (0/5 seeds better) | 8 ± 6 (5/5 seeds better) |
| 80% | 0% | 470 ± 18 (5/5 seeds better) | 221 ± 12 (5/5 seeds better) | 79 ± 8 (5/5 seeds better) | 68 ± 10 (5/5 seeds better) | 59 ± 13 (5/5 seeds better) | 126 ± 11 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 11 ± 9 (5/5 seeds better) |
| 80% | 15% | 472 ± 21 (5/5 seeds better) | 222 ± 18 (5/5 seeds better) | 80 ± 11 (5/5 seeds better) | 69 ± 10 (5/5 seeds better) | 58 ± 8 (5/5 seeds better) | 140 ± 6 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 10 ± 8 (5/5 seeds better) |
| 80% | 30% | 447 ± 35 (5/5 seeds better) | 242 ± 20 (5/5 seeds better) | 90 ± 8 (5/5 seeds better) | 82 ± 11 (5/5 seeds better) | 68 ± 7 (5/5 seeds better) | 178 ± 12 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 8 ± 6 (5/5 seeds better) |
| 60% | 0% | 929 ± 21 (5/5 seeds better) | 221 ± 12 (5/5 seeds better) | 79 ± 8 (5/5 seeds better) | 68 ± 10 (5/5 seeds better) | 59 ± 13 (5/5 seeds better) | 138 ± 10 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 11 ± 9 (5/5 seeds better) |
| 60% | 15% | 920 ± 17 (5/5 seeds better) | 222 ± 18 (5/5 seeds better) | 80 ± 11 (5/5 seeds better) | 69 ± 10 (5/5 seeds better) | 58 ± 8 (5/5 seeds better) | 161 ± 12 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 10 ± 8 (5/5 seeds better) |
| 60% | 30% | 917 ± 6 (5/5 seeds better) | 242 ± 20 (5/5 seeds better) | 90 ± 8 (5/5 seeds better) | 82 ± 11 (5/5 seeds better) | 68 ± 7 (5/5 seeds better) | 222 ± 16 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 8 ± 6 (5/5 seeds better) |

### Paired differences: criticality-weighted stockout-days avoided

| Capacity | Extra noise | Full system vs Naive | Full system vs V1 | Full system vs classical base-stock | Optimizer vs greedy base-stock (no weather buffer in either) | Learned quantile safety stock (vs normal formula) | Vital safety stock first (vs original stage order) | Stockout-risk model (ablation) | Weather buffer (ablation) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 100% | 0% | 1438 ± 65 (5/5 seeds better) | 1438 ± 65 (5/5 seeds better) | 451 ± 44 (5/5 seeds better) | 504 ± 35 (5/5 seeds better) | 377 ± 44 (5/5 seeds better) | -51 ± 17 (0/5 seeds better) | -1 ± 2 (2/5 seeds better) | -53 ± 43 (1/5 seeds better) |
| 100% | 15% | 1474 ± 62 (5/5 seeds better) | 1474 ± 62 (5/5 seeds better) | 529 ± 34 (5/5 seeds better) | 574 ± 48 (5/5 seeds better) | 409 ± 64 (5/5 seeds better) | -68 ± 15 (0/5 seeds better) | 0 ± 2 (2/5 seeds better) | -45 ± 25 (0/5 seeds better) |
| 100% | 30% | 1616 ± 86 (5/5 seeds better) | 1616 ± 86 (5/5 seeds better) | 694 ± 49 (5/5 seeds better) | 732 ± 68 (5/5 seeds better) | 519 ± 66 (5/5 seeds better) | -64 ± 16 (0/5 seeds better) | -4 ± 5 (1/5 seeds better) | -37 ± 25 (0/5 seeds better) |
| 80% | 0% | 1076 ± 38 (5/5 seeds better) | 775 ± 63 (5/5 seeds better) | 382 ± 23 (5/5 seeds better) | 265 ± 14 (5/5 seeds better) | 185 ± 16 (5/5 seeds better) | 127 ± 25 (5/5 seeds better) | -8 ± 18 (2/5 seeds better) | 117 ± 21 (5/5 seeds better) |
| 80% | 15% | 1038 ± 93 (5/5 seeds better) | 770 ± 89 (5/5 seeds better) | 411 ± 70 (5/5 seeds better) | 306 ± 62 (5/5 seeds better) | 173 ± 27 (5/5 seeds better) | 108 ± 16 (5/5 seeds better) | -5 ± 19 (3/5 seeds better) | 106 ± 20 (5/5 seeds better) |
| 80% | 30% | 1016 ± 133 (5/5 seeds better) | 779 ± 104 (5/5 seeds better) | 387 ± 41 (5/5 seeds better) | 356 ± 50 (5/5 seeds better) | 185 ± 36 (5/5 seeds better) | 67 ± 21 (5/5 seeds better) | -10 ± 15 (2/5 seeds better) | 31 ± 22 (5/5 seeds better) |
| 60% | 0% | 1389 ± 81 (5/5 seeds better) | 517 ± 46 (5/5 seeds better) | 321 ± 49 (5/5 seeds better) | 319 ± 35 (5/5 seeds better) | 143 ± 29 (5/5 seeds better) | 174 ± 14 (5/5 seeds better) | 44 ± 11 (5/5 seeds better) | 2 ± 21 (3/5 seeds better) |
| 60% | 15% | 1399 ± 45 (5/5 seeds better) | 526 ± 59 (5/5 seeds better) | 245 ± 41 (5/5 seeds better) | 273 ± 61 (5/5 seeds better) | 106 ± 32 (5/5 seeds better) | 160 ± 30 (5/5 seeds better) | 39 ± 17 (5/5 seeds better) | -28 ± 25 (1/5 seeds better) |
| 60% | 30% | 1381 ± 74 (5/5 seeds better) | 575 ± 64 (5/5 seeds better) | 190 ± 41 (5/5 seeds better) | 243 ± 51 (5/5 seeds better) | 109 ± 30 (5/5 seeds better) | 190 ± 42 (5/5 seeds better) | 34 ± 30 (4/5 seeds better) | -53 ± 20 (0/5 seeds better) |

### Paired differences: fill rate gained

Positive = the full system served a higher share of demand.

| Capacity | Extra noise | Full system vs Naive | Full system vs V1 | Full system vs classical base-stock | Optimizer vs greedy base-stock (no weather buffer in either) | Learned quantile safety stock (vs normal formula) | Vital safety stock first (vs original stage order) | Stockout-risk model (ablation) | Weather buffer (ablation) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 100% | 0% | 4.8% ± 0.4% (5/5 seeds better) | 4.8% ± 0.4% (5/5 seeds better) | 1.4% ± 0.2% (5/5 seeds better) | 1.9% ± 0.2% (5/5 seeds better) | 1.4% ± 0.2% (5/5 seeds better) | -0.4% ± 0.1% (0/5 seeds better) | 0.0% ± 0.0% (2/5 seeds better) | -0.6% ± 0.1% (0/5 seeds better) |
| 100% | 15% | 5.6% ± 0.3% (5/5 seeds better) | 5.6% ± 0.3% (5/5 seeds better) | 1.9% ± 0.2% (5/5 seeds better) | 2.4% ± 0.3% (5/5 seeds better) | 1.6% ± 0.3% (5/5 seeds better) | -0.5% ± 0.1% (0/5 seeds better) | 0.0% ± 0.0% (1/5 seeds better) | -0.4% ± 0.1% (0/5 seeds better) |
| 100% | 30% | 6.7% ± 0.3% (5/5 seeds better) | 6.7% ± 0.3% (5/5 seeds better) | 3.1% ± 0.4% (5/5 seeds better) | 3.5% ± 0.5% (5/5 seeds better) | 2.4% ± 0.5% (5/5 seeds better) | -0.4% ± 0.1% (0/5 seeds better) | 0.0% ± 0.0% (0/5 seeds better) | -0.4% ± 0.2% (0/5 seeds better) |
| 80% | 0% | 1.0% ± 0.4% (5/5 seeds better) | 1.3% ± 0.3% (5/5 seeds better) | 1.4% ± 0.1% (5/5 seeds better) | 1.1% ± 0.1% (5/5 seeds better) | 0.2% ± 0.1% (5/5 seeds better) | -0.7% ± 0.1% (0/5 seeds better) | -0.2% ± 0.1% (0/5 seeds better) | 0.3% ± 0.1% (5/5 seeds better) |
| 80% | 15% | 0.9% ± 0.2% (5/5 seeds better) | 1.2% ± 0.3% (5/5 seeds better) | 1.4% ± 0.4% (5/5 seeds better) | 1.2% ± 0.3% (5/5 seeds better) | 0.3% ± 0.1% (5/5 seeds better) | -0.9% ± 0.1% (0/5 seeds better) | -0.3% ± 0.1% (0/5 seeds better) | 0.2% ± 0.1% (5/5 seeds better) |
| 80% | 30% | 1.3% ± 0.2% (5/5 seeds better) | 1.3% ± 0.3% (5/5 seeds better) | 1.3% ± 0.3% (5/5 seeds better) | 1.4% ± 0.3% (5/5 seeds better) | 0.3% ± 0.2% (5/5 seeds better) | -1.2% ± 0.1% (0/5 seeds better) | -0.2% ± 0.0% (0/5 seeds better) | -0.1% ± 0.1% (2/5 seeds better) |
| 60% | 0% | 0.4% ± 0.4% (4/5 seeds better) | 1.6% ± 0.2% (5/5 seeds better) | 2.3% ± 0.4% (5/5 seeds better) | 2.5% ± 0.4% (5/5 seeds better) | 0.1% ± 0.1% (3/5 seeds better) | -0.6% ± 0.0% (0/5 seeds better) | -0.1% ± 0.1% (0/5 seeds better) | -0.1% ± 0.1% (0/5 seeds better) |
| 60% | 15% | 0.4% ± 0.3% (4/5 seeds better) | 1.7% ± 0.4% (5/5 seeds better) | 1.9% ± 0.2% (5/5 seeds better) | 2.2% ± 0.2% (5/5 seeds better) | 0.0% ± 0.2% (3/5 seeds better) | -0.8% ± 0.1% (0/5 seeds better) | -0.2% ± 0.1% (0/5 seeds better) | -0.3% ± 0.1% (0/5 seeds better) |
| 60% | 30% | 0.4% ± 0.3% (4/5 seeds better) | 1.6% ± 0.1% (5/5 seeds better) | 1.6% ± 0.3% (5/5 seeds better) | 2.1% ± 0.2% (5/5 seeds better) | 0.0% ± 0.1% (3/5 seeds better) | -1.1% ± 0.2% (0/5 seeds better) | -0.2% ± 0.1% (0/5 seeds better) | -0.5% ± 0.1% (0/5 seeds better) |

### All metrics

| Capacity | Extra noise | Policy | Vital stockout-days | Criticality-weighted stockout-days | Fill rate | Vital fill rate | Capacity use |
|---|---|---|---:|---:|---:|---:|---:|
| 100% | 0% | Naive | 266 ± 21 | 2026 ± 132 | 92.5% ± 0.8% | 92.4% ± 1.0% | 83.6% ± 0.9% |
| 100% | 0% | V1 rule-based | 266 ± 21 | 2026 ± 132 | 92.5% ± 0.8% | 92.4% ± 1.0% | 83.6% ± 0.9% |
| 100% | 0% | Classical base-stock | 123 ± 19 | 1038 ± 138 | 95.9% ± 0.6% | 96.8% ± 0.6% | 88.3% ± 0.6% |
| 100% | 0% | Full system | 44 ± 12 | 588 ± 125 | 97.3% ± 0.5% | 98.8% ± 0.4% | 90.4% ± 0.6% |
| 100% | 0% | Full system, no stockout-risk model | 44 ± 12 | 587 ± 125 | 97.3% ± 0.6% | 98.8% ± 0.4% | 90.4% ± 0.6% |
| 100% | 0% | Full system, rule-label risk model | 44 ± 12 | 588 ± 125 | 97.3% ± 0.5% | 98.8% ± 0.4% | 90.4% ± 0.6% |
| 100% | 0% | Full system, original stage order | 51 ± 13 | 537 ± 138 | 97.7% ± 0.7% | 98.6% ± 0.5% | 90.6% ± 0.7% |
| 100% | 0% | Full system, normal safety stock | 103 ± 24 | 965 ± 166 | 96.0% ± 0.7% | 97.4% ± 0.6% | 88.8% ± 0.8% |
| 100% | 0% | Full system, no weather buffer | 55 ± 15 | 534 ± 116 | 97.9% ± 0.5% | 98.5% ± 0.5% | 90.4% ± 0.6% |
| 100% | 15% | Naive | 264 ± 25 | 2027 ± 149 | 92.0% ± 0.8% | 92.2% ± 1.0% | 83.3% ± 0.8% |
| 100% | 15% | V1 rule-based | 264 ± 25 | 2027 ± 149 | 92.0% ± 0.8% | 92.2% ± 1.0% | 83.3% ± 0.8% |
| 100% | 15% | Classical base-stock | 121 ± 18 | 1083 ± 144 | 95.7% ± 0.7% | 96.7% ± 0.5% | 88.4% ± 0.7% |
| 100% | 15% | Full system | 41 ± 8 | 553 ± 114 | 97.6% ± 0.6% | 98.9% ± 0.2% | 91.0% ± 0.7% |
| 100% | 15% | Full system, no stockout-risk model | 41 ± 8 | 554 ± 114 | 97.6% ± 0.6% | 98.9% ± 0.2% | 91.0% ± 0.7% |
| 100% | 15% | Full system, rule-label risk model | 41 ± 8 | 555 ± 111 | 97.6% ± 0.6% | 98.9% ± 0.2% | 91.0% ± 0.7% |
| 100% | 15% | Full system, original stage order | 50 ± 11 | 485 ± 111 | 98.1% ± 0.6% | 98.6% ± 0.4% | 91.3% ± 0.7% |
| 100% | 15% | Full system, normal safety stock | 100 ± 17 | 962 ± 172 | 96.0% ± 0.9% | 97.3% ± 0.4% | 89.0% ± 0.8% |
| 100% | 15% | Full system, no weather buffer | 52 ± 11 | 508 ± 106 | 98.0% ± 0.5% | 98.6% ± 0.3% | 90.9% ± 0.7% |
| 100% | 30% | Naive | 280 ± 26 | 2140 ± 165 | 90.9% ± 0.8% | 91.3% ± 1.0% | 82.4% ± 0.8% |
| 100% | 30% | V1 rule-based | 280 ± 26 | 2140 ± 165 | 90.9% ± 0.8% | 91.3% ± 1.0% | 82.4% ± 0.8% |
| 100% | 30% | Classical base-stock | 127 ± 16 | 1218 ± 148 | 94.5% ± 1.0% | 96.0% ± 0.6% | 88.0% ± 0.9% |
| 100% | 30% | Full system | 37 ± 8 | 524 ± 122 | 97.6% ± 0.6% | 99.0% ± 0.1% | 91.9% ± 0.7% |
| 100% | 30% | Full system, no stockout-risk model | 37 ± 8 | 520 ± 125 | 97.6% ± 0.6% | 99.0% ± 0.1% | 91.9% ± 0.8% |
| 100% | 30% | Full system, rule-label risk model | 37 ± 8 | 525 ± 124 | 97.6% ± 0.6% | 99.0% ± 0.1% | 91.9% ± 0.7% |
| 100% | 30% | Full system, original stage order | 46 ± 13 | 460 ± 113 | 98.0% ± 0.5% | 98.7% ± 0.4% | 92.0% ± 0.7% |
| 100% | 30% | Full system, normal safety stock | 106 ± 14 | 1043 ± 179 | 95.2% ± 1.1% | 96.7% ± 0.5% | 89.1% ± 1.0% |
| 100% | 30% | Full system, no weather buffer | 45 ± 9 | 487 ± 103 | 98.0% ± 0.5% | 98.8% ± 0.3% | 91.7% ± 0.8% |
| 80% | 0% | Naive | 514 ± 15 | 3654 ± 43 | 84.3% ± 0.3% | 84.2% ± 1.7% | 94.6% ± 0.5% |
| 80% | 0% | V1 rule-based | 266 ± 21 | 3353 ± 35 | 84.1% ± 0.2% | 92.4% ± 1.0% | 95.0% ± 0.5% |
| 80% | 0% | Classical base-stock | 123 ± 19 | 2960 ± 45 | 83.9% ± 0.2% | 96.8% ± 0.6% | 96.4% ± 0.2% |
| 80% | 0% | Full system | 44 ± 12 | 2579 ± 53 | 85.3% ± 0.2% | 98.8% ± 0.4% | 97.9% ± 0.3% |
| 80% | 0% | Full system, no stockout-risk model | 44 ± 12 | 2571 ± 42 | 85.6% ± 0.2% | 98.8% ± 0.4% | 97.9% ± 0.3% |
| 80% | 0% | Full system, rule-label risk model | 44 ± 12 | 2573 ± 44 | 85.3% ± 0.2% | 98.8% ± 0.4% | 97.9% ± 0.3% |
| 80% | 0% | Full system, original stage order | 170 ± 21 | 2706 ± 69 | 86.0% ± 0.2% | 95.3% ± 0.6% | 97.9% ± 0.3% |
| 80% | 0% | Full system, normal safety stock | 103 ± 24 | 2764 ± 43 | 85.1% ± 0.2% | 97.4% ± 0.6% | 97.3% ± 0.2% |
| 80% | 0% | Full system, no weather buffer | 55 ± 15 | 2695 ± 55 | 85.0% ± 0.2% | 98.5% ± 0.5% | 97.0% ± 0.3% |
| 80% | 15% | Naive | 513 ± 21 | 3574 ± 139 | 84.4% ± 0.5% | 83.7% ± 1.1% | 94.7% ± 0.4% |
| 80% | 15% | V1 rule-based | 264 ± 25 | 3306 ± 130 | 84.1% ± 0.5% | 92.2% ± 1.0% | 95.0% ± 0.5% |
| 80% | 15% | Classical base-stock | 121 ± 18 | 2947 ± 98 | 83.9% ± 0.6% | 96.7% ± 0.5% | 96.9% ± 0.2% |
| 80% | 15% | Full system | 41 ± 8 | 2536 ± 49 | 85.3% ± 0.4% | 98.9% ± 0.2% | 98.3% ± 0.2% |
| 80% | 15% | Full system, no stockout-risk model | 41 ± 8 | 2531 ± 41 | 85.6% ± 0.3% | 98.9% ± 0.2% | 98.3% ± 0.2% |
| 80% | 15% | Full system, rule-label risk model | 41 ± 8 | 2544 ± 43 | 85.3% ± 0.3% | 98.9% ± 0.2% | 98.3% ± 0.2% |
| 80% | 15% | Full system, original stage order | 181 ± 13 | 2644 ± 38 | 86.2% ± 0.4% | 94.4% ± 0.6% | 98.3% ± 0.2% |
| 80% | 15% | Full system, normal safety stock | 100 ± 17 | 2709 ± 59 | 85.1% ± 0.4% | 97.3% ± 0.4% | 97.7% ± 0.2% |
| 80% | 15% | Full system, no weather buffer | 52 ± 11 | 2642 ± 67 | 85.1% ± 0.4% | 98.6% ± 0.3% | 97.5% ± 0.2% |
| 80% | 30% | Naive | 484 ± 38 | 3500 ± 215 | 84.0% ± 0.8% | 84.6% ± 1.8% | 94.7% ± 0.4% |
| 80% | 30% | V1 rule-based | 280 ± 26 | 3263 ± 159 | 84.0% ± 0.8% | 91.3% ± 1.0% | 95.0% ± 0.5% |
| 80% | 30% | Classical base-stock | 127 ± 16 | 2870 ± 110 | 84.0% ± 0.9% | 96.0% ± 0.6% | 97.6% ± 0.2% |
| 80% | 30% | Full system | 37 ± 8 | 2484 ± 98 | 85.3% ± 0.6% | 99.0% ± 0.1% | 98.9% ± 0.2% |
| 80% | 30% | Full system, no stockout-risk model | 37 ± 8 | 2473 ± 102 | 85.5% ± 0.6% | 99.0% ± 0.1% | 98.9% ± 0.2% |
| 80% | 30% | Full system, rule-label risk model | 37 ± 8 | 2484 ± 97 | 85.3% ± 0.6% | 99.0% ± 0.1% | 98.9% ± 0.2% |
| 80% | 30% | Full system, original stage order | 215 ± 13 | 2550 ± 112 | 86.5% ± 0.7% | 92.8% ± 0.7% | 98.9% ± 0.2% |
| 80% | 30% | Full system, normal safety stock | 106 ± 14 | 2668 ± 126 | 85.0% ± 0.8% | 96.7% ± 0.5% | 98.3% ± 0.1% |
| 80% | 30% | Full system, no weather buffer | 45 ± 9 | 2514 ± 103 | 85.4% ± 0.6% | 98.8% ± 0.3% | 98.5% ± 0.2% |
| 60% | 0% | Naive | 973 ± 13 | 6836 ± 53 | 65.8% ± 0.3% | 65.1% ± 0.5% | 96.5% ± 0.3% |
| 60% | 0% | V1 rule-based | 266 ± 21 | 5964 ± 30 | 64.6% ± 0.2% | 92.4% ± 1.0% | 96.5% ± 0.3% |
| 60% | 0% | Classical base-stock | 123 ± 19 | 5769 ± 52 | 63.8% ± 0.5% | 96.8% ± 0.6% | 97.9% ± 0.3% |
| 60% | 0% | Full system | 44 ± 12 | 5447 ± 39 | 66.2% ± 0.2% | 98.8% ± 0.4% | 99.0% ± 0.4% |
| 60% | 0% | Full system, no stockout-risk model | 44 ± 12 | 5491 ± 33 | 66.3% ± 0.1% | 98.8% ± 0.4% | 99.0% ± 0.4% |
| 60% | 0% | Full system, rule-label risk model | 44 ± 12 | 5442 ± 26 | 66.2% ± 0.2% | 98.8% ± 0.4% | 99.0% ± 0.4% |
| 60% | 0% | Full system, original stage order | 182 ± 21 | 5622 ± 36 | 66.8% ± 0.2% | 95.0% ± 0.7% | 99.0% ± 0.4% |
| 60% | 0% | Full system, normal safety stock | 103 ± 24 | 5591 ± 64 | 66.1% ± 0.2% | 97.4% ± 0.6% | 98.6% ± 0.3% |
| 60% | 0% | Full system, no weather buffer | 55 ± 15 | 5450 ± 25 | 66.3% ± 0.2% | 98.5% ± 0.5% | 98.6% ± 0.3% |
| 60% | 15% | Naive | 961 ± 22 | 6814 ± 75 | 65.8% ± 0.4% | 65.7% ± 0.9% | 96.5% ± 0.3% |
| 60% | 15% | V1 rule-based | 264 ± 25 | 5941 ± 92 | 64.5% ± 0.4% | 92.2% ± 1.0% | 96.5% ± 0.3% |
| 60% | 15% | Classical base-stock | 121 ± 18 | 5660 ± 61 | 64.2% ± 0.3% | 96.7% ± 0.5% | 98.5% ± 0.2% |
| 60% | 15% | Full system | 41 ± 8 | 5415 ± 41 | 66.2% ± 0.3% | 98.9% ± 0.2% | 99.4% ± 0.3% |
| 60% | 15% | Full system, no stockout-risk model | 41 ± 8 | 5455 ± 35 | 66.3% ± 0.3% | 98.9% ± 0.2% | 99.4% ± 0.3% |
| 60% | 15% | Full system, rule-label risk model | 41 ± 8 | 5425 ± 45 | 66.2% ± 0.2% | 98.9% ± 0.2% | 99.4% ± 0.3% |
| 60% | 15% | Full system, original stage order | 202 ± 20 | 5575 ± 40 | 66.9% ± 0.3% | 93.9% ± 0.7% | 99.4% ± 0.3% |
| 60% | 15% | Full system, normal safety stock | 100 ± 17 | 5521 ± 53 | 66.1% ± 0.3% | 97.3% ± 0.4% | 98.9% ± 0.2% |
| 60% | 15% | Full system, no weather buffer | 52 ± 11 | 5387 ± 61 | 66.5% ± 0.3% | 98.6% ± 0.3% | 99.1% ± 0.2% |
| 60% | 30% | Naive | 954 ± 9 | 6749 ± 46 | 65.7% ± 0.3% | 65.3% ± 0.5% | 96.5% ± 0.3% |
| 60% | 30% | V1 rule-based | 280 ± 26 | 5943 ± 106 | 64.6% ± 0.5% | 91.3% ± 1.0% | 96.5% ± 0.3% |
| 60% | 30% | Classical base-stock | 127 ± 16 | 5558 ± 117 | 64.6% ± 0.7% | 96.0% ± 0.6% | 99.3% ± 0.1% |
| 60% | 30% | Full system | 37 ± 8 | 5368 ± 87 | 66.2% ± 0.5% | 99.0% ± 0.1% | 99.9% ± 0.1% |
| 60% | 30% | Full system, no stockout-risk model | 37 ± 8 | 5402 ± 94 | 66.3% ± 0.6% | 99.0% ± 0.1% | 99.9% ± 0.1% |
| 60% | 30% | Full system, rule-label risk model | 37 ± 8 | 5361 ± 71 | 66.2% ± 0.5% | 99.0% ± 0.1% | 99.9% ± 0.1% |
| 60% | 30% | Full system, original stage order | 259 ± 23 | 5558 ± 90 | 67.3% ± 0.5% | 91.4% ± 0.8% | 99.9% ± 0.1% |
| 60% | 30% | Full system, normal safety stock | 106 ± 14 | 5477 ± 89 | 66.2% ± 0.6% | 96.7% ± 0.5% | 99.5% ± 0.1% |
| 60% | 30% | Full system, no weather buffer | 45 ± 9 | 5315 ± 88 | 66.6% ± 0.6% | 98.8% ± 0.3% | 99.9% ± 0.1% |

<!-- RESULTS:END -->

## What the results mean

Every number below is from the generated tables (run of 2026-11-20, final system: learned quantile safety stock and
the vital-safety-stock stage). If the scripts are re-run with different settings, this section must be re-checked by
hand; the "What the numbers support" list updates itself.

**Headline.** The full system had fewer vital stockout-days, fewer criticality-weighted stockout-days and a higher
fill rate than the naive, V1 and classical base-stock policies, in every seed of every setting (one exception: its fill
rate is only consistently higher than Naive's in 6 of 9 settings; at 60% capacity it is higher in 4 of 5 seeds).

| Vital stockout-days (5 seeds) | V1 | Classical base-stock | Full system |
|---|---:|---:|---:|
| 100% capacity, no extra noise | 266 ± 21 | 123 ± 19 | **44 ± 12** |
| 80% capacity, 15% noise | 264 ± 25 | 121 ± 18 | **41 ± 8** |
| 60% capacity, 30% noise | 280 ± 26 | 127 ± 16 | **37 ± 8** |

Against the classical base-stock policy - the strongest baseline, with the same point forecast - the full system had
79-90 fewer vital stockout-days (a 64-71% reduction), 190-694 fewer weighted stockout-days and a 1.3-3.1 percentage
point higher fill rate, in every setting and seed. Its vital fill rate is 99.0% at 60% capacity with 30% noise, against
96.0% for base-stock.

**How the result was reached - and what each part contributes.** The first version of this evaluation found that the
full system lost to base-stock on vital stockouts whenever capacity was tight. Two changes fixed that, and the
variants in the tables isolate each one:

1. *Learned safety stock* (the largest effect, and the main ML contribution). The textbook formula z x sigma x sqrt(H)
   promised 95% coverage for vital items but delivered about 75-78% on held-out days (see "Safety stock" below).
   Replacing it with calibrated quantiles from the XGBoost quantile model cut vital stockout-days by 58-68 in every
   seed of every setting (about 60%), and weighted stockout-days by 106-519; fill rate was higher in 6 settings and
   showed no consistent difference in the other 3.
2. *Vital safety stock before lower tiers' expected demand* (stage 1b of the optimizer). Without it, the full system has
   170-259 vital stockout-days under tight capacity instead of 37-44: tight capacity squeezes out vital safety stock
   first. It costs up to 1.2 percentage points of fill rate (every setting), the intended trade for medical supplies.

The other parts:

- *The optimizer itself* (vs greedy base-stock, neither with a weather buffer): fewer vital and weighted stockout-days
  and a higher fill rate in all 9 settings - it allocates scarce capacity better than a greedy fill.
- *The weather buffer* now adds little: 8-11 fewer vital stockout-days in every setting, but the weighted score is
  better in 3 settings, worse in 3 and mixed in 3, and fill rate is lower in 6. Once safety stock is learned, most of
  the delay risk is already covered, so the extra days mostly crowd out other tiers. It is worth keeping for vital items
  but its size could be reduced (see the weather-buffer sensitivity table).
- *The stockout-risk model* still changes nothing in the plan: identical vital stockout-days in all 9 settings, a
  slightly better weighted score in 2 settings and a slightly lower fill rate in 7. It is a better predictor when
  trained on real outcomes (see "Stockout-risk classifier" below), but a probability only re-weights shortfalls within
  a tier.

**Claims this evaluation supports**, on synthetic data:

1. The full system had fewer vital and weighted stockout-days than naive, V1 and classical base-stock policies in
   every tested setting and seed.
2. The biggest single improvement came from machine learning: calibrated quantile forecasts for safety stock reduced
   vital stockout-days by about 60% compared with the textbook normal-approximation formula.
3. Protecting vital safety stock before lower tiers' expected demand was necessary for the optimizer to beat the
   classical policy under tight capacity.
4. The weather buffer and the stockout-risk classifier contribute little once safety stock is learned; the classifier
   does not change the plan at all.

## Sensitivity analysis

<!-- SENSITIVITY:START (generated by backend/scripts/sensitivity_analysis.py - do not edit by hand) -->

_Generated 2026-11-20: 80% capacity, 15% extra noise, seeds 42, 43, 44, 45, 46; one factor varied at a time. Mean ± sd over seeds._

#### Delay model

| Level | V1 rule-based: vital / weighted stockout-days | Classical base-stock: vital / weighted stockout-days | Full system: vital / weighted stockout-days | Full system, no weather buffer: vital / weighted stockout-days |
|---|---:|---:|---:|---:|
| No delays | 210 ± 9 / 3185 ± 93 | 74 ± 8 / 2816 ± 99 | 12 ± 3 / 2466 ± 31 | 17 ± 3 / 2556 ± 44 |
| Assumed (default) | 264 ± 25 / 3306 ± 130 | 121 ± 18 / 2947 ± 98 | 41 ± 8 / 2536 ± 49 | 52 ± 11 / 2642 ± 67 |
| Weather-independent | 279 ± 33 / 3312 ± 98 | 134 ± 31 / 2919 ± 133 | 47 ± 15 / 2528 ± 45 | 61 ± 21 / 2626 ± 51 |
| Severe | 448 ± 50 / 4148 ± 215 | 297 ± 41 / 3500 ± 151 | 185 ± 19 / 2955 ± 62 | 219 ± 31 / 3054 ± 99 |
| Assumed + 2 days late every time | 487 ± 23 / 4033 ± 168 | 330 ± 15 / 3506 ± 104 | 180 ± 11 / 2996 ± 62 | 212 ± 14 / 3103 ± 93 |

#### Weather buffer

| Level | Full system: vital / weighted stockout-days |
|---|---:|
| x0 | 52 ± 11 / 2642 ± 67 |
| x0.5 | 44 ± 10 / 2568 ± 54 |
| x1 | 41 ± 8 / 2536 ± 49 |
| x2 | 39 ± 9 / 2638 ± 53 |

#### Service levels (z)

| Level | Classical base-stock: vital / weighted stockout-days | Full system, normal safety stock: vital / weighted stockout-days |
|---|---:|---:|
| x0 | 254 ± 24 / 3261 ± 107 | 214 ± 27 / 3041 ± 69 |
| x0.5 | 181 ± 20 / 3106 ± 92 | 151 ± 21 / 2854 ± 55 |
| x1 | 121 ± 18 / 2947 ± 98 | 100 ± 17 / 2709 ± 59 |
| x1.5 | 84 ± 12 / 2828 ± 83 | 68 ± 14 / 2591 ± 60 |

<!-- SENSITIVITY:END -->

**Reading the sensitivity tables.**

- *Delay model.* The ranking does not depend on the assumed delays. Under every delay model - none, assumed,
  weather-independent, severe, and every shipment 2 days late - the full system has the fewest vital and weighted
  stockout-days, then base-stock, then V1. Its lead holds under severe delays (185 vs 297 vital stockout-days).
- *Weather buffer.* Larger buffers keep lowering vital stockout-days slightly (52 at x0 to 39 at x2); the weighted
  score is best at the default x1 (2536) and worse at x2 (2638).
- *Service levels (z).* z only drives the normal-approximation safety stock, so this factor is shown for base-stock
  and for the full system in normal-approximation mode: more safety stock lowers vital stockout-days for both (to 84
  and 68 at x1.5), but neither gets close to the learned quantiles at their default target (41 at 15% noise, 80%
  capacity). Simply raising z is a blunter tool than learning the quantiles.

## Safety stock: normal approximation vs. learned demand quantiles

<!-- QUANTILES:START (generated by backend/scripts/evaluate_quantiles.py - do not edit by hand) -->

_Generated 2026-11-20: seeds 42, 43, 44, 45, 46; trained on days 1-275, scored on the 90 held-out days for coverage periods of 13, 15, 18 days. Coverage = share of windows where actual demand was at or below the predicted quantile (should equal the target). Pinball loss is per unit of mean demand; lower is better. Mean ± sd over seeds._

| Extra noise | Tier (target) | Normal approximation (z x sigma x sqrt(H)): coverage / pinball | Quantile model (XGBoost): coverage / pinball |
|---|---|---:|---:|
| 0% | Vital (95%) | 74.6% ± 0.6% / 0.0152 ± 0.0012 | 94.6% ± 1.1% / 0.0069 ± 0.0004 |
| 0% | Essential (90%) | 69.1% ± 1.3% / 0.0185 ± 0.0010 | 88.6% ± 1.7% / 0.0108 ± 0.0004 |
| 0% | Non-essential (80%) | 60.4% ± 1.9% / 0.0261 ± 0.0027 | 76.5% ± 1.2% / 0.0173 ± 0.0019 |
| 15% | Vital (95%) | 77.5% ± 1.4% / 0.0179 ± 0.0012 | 94.2% ± 1.3% / 0.0089 ± 0.0004 |
| 15% | Essential (90%) | 71.5% ± 1.2% / 0.0241 ± 0.0009 | 88.6% ± 1.7% / 0.0143 ± 0.0007 |
| 15% | Non-essential (80%) | 62.8% ± 1.2% / 0.0340 ± 0.0026 | 77.8% ± 3.8% / 0.0235 ± 0.0022 |
| 30% | Vital (95%) | 77.9% ± 1.7% / 0.0253 ± 0.0016 | 94.1% ± 0.6% / 0.0135 ± 0.0004 |
| 30% | Essential (90%) | 73.1% ± 1.5% / 0.0350 ± 0.0019 | 88.6% ± 0.9% / 0.0218 ± 0.0013 |
| 30% | Non-essential (80%) | 64.1% ± 2.1% / 0.0496 ± 0.0035 | 78.2% ± 3.7% / 0.0344 ± 0.0033 |

Paired by seed, quantile model vs normal approximation:

| Extra noise | Tier | Coverage gap closed (normal gap - model gap, percentage points) | Pinball loss reduction |
|---|---|---:|---:|
| 0% | Vital (95%) | 19.4 ± 0.9 | 55% ± 3% (5/5 seeds lower) |
| 0% | Essential (90%) | 19.3 ± 1.5 | 41% ± 3% (5/5 seeds lower) |
| 0% | Non-essential (80%) | 16.0 ± 2.1 | 34% ± 3% (5/5 seeds lower) |
| 15% | Vital (95%) | 16.4 ± 1.6 | 50% ± 4% (5/5 seeds lower) |
| 15% | Essential (90%) | 16.6 ± 1.3 | 41% ± 1% (5/5 seeds lower) |
| 15% | Non-essential (80%) | 14.1 ± 2.7 | 31% ± 3% (5/5 seeds lower) |
| 30% | Vital (95%) | 16.1 ± 1.3 | 47% ± 3% (5/5 seeds lower) |
| 30% | Essential (90%) | 15.5 ± 1.4 | 38% ± 2% (5/5 seeds lower) |
| 30% | Non-essential (80%) | 13.6 ± 1.6 | 31% ± 5% (5/5 seeds lower) |

<!-- QUANTILES:END -->

Safety stock is the extra stock held so that an item covers its service level - 95% of outcomes for vital items, 90%
for essential, 80% for non-essential. The optimizer used to compute it with the textbook normal approximation
z x sigma x sqrt(H). On held-out days that formula covered only about 75-78% of real outcomes for vital items, 69-73%
for essential and 60-64% for non-essential, because demand drifts and spikes rather than being normal and stationary.

`forecasting/quantile.py` learns those percentiles directly: one XGBoost model with the quantile loss, trained across
all items by predicting future demand relative to each item's recent average, then **conformally calibrated** on the
most recent quarter of the history (an uncalibrated quantile model was also too narrow on new data - its "95%" covered
about 84% in our tests). Coverage is now within 1-4 points of every target, and the pinball loss is 31-55% lower for every tier in
every seed. The optimizer uses it in production for items with at least 28 days of history.


## Stockout-risk classifier: rule labels vs. real outcomes

<!-- STOCKOUT-LABELS:START (generated by backend/scripts/evaluate_stockout_labels.py - do not edit by hand) -->

_Generated 2026-11-20: seeds 42, 43, 44, 45, 46; trained on days 1-275, scored on the 90 held-out days against whether stock actually ran out within the 6-day delivery time; 3900 test rows per run. Mean ± sd over seeds._

| Extra noise | Model | ROC-AUC (higher is better) | Brier score (lower is better) | F1 at 0.5 (higher is better) | Recall at 0.5 (higher is better) |
|---|---|---:|---:|---:|---:|
| 0% | V1 rule | 0.961 ± 0.003 | 0.0321 ± 0.0026 | 0.950 ± 0.005 | 0.942 ± 0.005 |
| 0% | XGBoost, rule labels | 0.989 ± 0.001 | 0.0414 ± 0.0014 | 0.926 ± 0.006 | 0.960 ± 0.007 |
| 0% | XGBoost, outcome labels | 0.993 ± 0.001 | 0.0376 ± 0.0017 | 0.936 ± 0.009 | 0.936 ± 0.006 |
| 0% | Logistic, outcome labels | 0.992 ± 0.001 | 0.0287 ± 0.0021 | 0.942 ± 0.005 | 0.934 ± 0.008 |
| 15% | V1 rule | 0.947 ± 0.006 | 0.0441 ± 0.0047 | 0.931 ± 0.008 | 0.923 ± 0.010 |
| 15% | XGBoost, rule labels | 0.986 ± 0.001 | 0.0451 ± 0.0010 | 0.916 ± 0.005 | 0.944 ± 0.006 |
| 15% | XGBoost, outcome labels | 0.990 ± 0.002 | 0.0420 ± 0.0025 | 0.922 ± 0.007 | 0.908 ± 0.009 |
| 15% | Logistic, outcome labels | 0.988 ± 0.002 | 0.0365 ± 0.0032 | 0.927 ± 0.008 | 0.917 ± 0.010 |
| 30% | V1 rule | 0.916 ± 0.009 | 0.0701 ± 0.0068 | 0.891 ± 0.012 | 0.876 ± 0.015 |
| 30% | XGBoost, rule labels | 0.977 ± 0.003 | 0.0566 ± 0.0035 | 0.891 ± 0.009 | 0.911 ± 0.012 |
| 30% | XGBoost, outcome labels | 0.983 ± 0.003 | 0.0513 ± 0.0039 | 0.897 ± 0.016 | 0.861 ± 0.025 |
| 30% | Logistic, outcome labels | 0.978 ± 0.004 | 0.0507 ± 0.0047 | 0.899 ± 0.014 | 0.883 ± 0.018 |

Paired by seed, new outcome-label XGBoost vs each alternative (Brier improvement = alternative minus new; positive = new is better):

| Extra noise | vs V1 rule | vs XGBoost, rule labels | vs Logistic, outcome labels |
|---|---:|---:|---:|
| 0% | -0.0055 ± 0.0017 (0/5 seeds better) | 0.0039 ± 0.0009 (5/5 seeds better) | -0.0088 ± 0.0018 (0/5 seeds better) |
| 15% | 0.0022 ± 0.0025 (4/5 seeds better) | 0.0032 ± 0.0018 (5/5 seeds better) | -0.0055 ± 0.0012 (0/5 seeds better) |
| 30% | 0.0187 ± 0.0032 (5/5 seeds better) | 0.0053 ± 0.0016 (5/5 seeds better) | -0.0006 ± 0.0017 (2/5 seeds better) |

<!-- STOCKOUT-LABELS:END -->

The original classifier was trained on the V1 buffer rule computed from its own features, so it could only re-learn
that rule. It is now trained on whether stock **actually** ran out: for a past snapshot, did the usage that really
happened over the delivery time use up the stock? (`risk/features.py`, `outcome_label`.) The test above trains on
the first 275 days and scores the last 90 against what actually happened, so no model sees the future.

- The outcome-label model has better probability accuracy (Brier score) than the old rule-label model in every seed
  at every noise level.
- It beats the plain V1 rule only when demand is noisy: worse with no extra noise (0/5 seeds), close at 15% (4/5),
  clearly better at 30% (5/5; Brier 0.051 vs 0.070). With smooth demand the next few days are almost exactly the
  recent average, so the rule is already close to perfect.
- A logistic regression on the same labels is as accurate on probabilities (better Brier with no extra noise or 15%
  noise, level at 30%). XGBoost ranks risk best (highest ROC-AUC) but its probabilities are less well calibrated;
  calibrating it, or switching to the logistic model, is a reasonable next step.
- Recall at the 0.5 cut-off is slightly lower for the outcome-label model; the threshold, not the model, sets that
  trade-off, and the optimizer uses the probability, not the cut-off.


## Assumptions and limitations

- **Synthetic demand.** Usage comes from the project's generator: a seasonal curve, a weekday effect, ~2% demand
  spikes and ~10% noise. Real demand may have trends, outbreaks or reporting gaps that this does not. The 90 held-out
  days are October-December, when the generator's demand is rising, which favours any forecast that tracks recent
  usage over a long-run average.
- **Delays are assumed, not learned.** The synthetic shipments arrive 0.75 days late on average with no link to
  weather, so there is no data to fit a weather-to-delay relationship. The simulation assumes the chance and size of
  a delay rise with the transport-risk level on the departure day (`DELAY_MODEL` in `simulation/scenarios.py`:
  low 10% / 1-2 days, moderate 35% / 1-4, high 60% / 2-6, unknown 20% / 1-3). Only the full system sees the weather,
  so the size of the weather buffer's benefit depends on this assumption. The sensitivity analysis varies it (no
  delays, weather-independent, severe, systematically late): the ranking of the policies never changes, and the
  buffer still helps when delays are unrelated to weather, i.e. mostly as extra days of stock.
- **Learned safety stock is trained on synthetic usage.** Its calibration (94-95% coverage for vital items) is measured
  on held-out synthetic days; on real data it would need to be re-checked, and it needs 28 days of history per item.
- **Outcome labels are realised synthetic usage.** The stockout classifier is now trained on whether stock actually
  ran out, but "actually" means in the synthetic usage series, with stock levels swept around each item's break-even
  point because there is no historical stock record. Real stockout records would be the next step.
- **Fixed parameters.** Capacities, unit weights, criticality tiers, the 6-day transit time, the 7-day review period
  and the safety-stock service levels are the synthetic SCRUM-45 values. Shipment capacity is per facility; there is
  no shared fleet.
- **Lost sales.** Unmet demand is lost rather than carried over. A real clinic would substitute, borrow or
  emergency-order, so stockout-days here are a comparative measure, not a count of patient impact.
- **Starting stock.** Each item starts with 7-14 days of its recent average usage (random per seed), so the first
  shipment normally lands before stock runs out. Results include those early days for every policy alike.
- **Five seeds.** Standard deviations over five seeds are rough. The paired, every-seed-must-agree rule is used for
  that reason.
- **One shipment decision at a time.** Every policy, including the full system, plans one shipment ahead, as the
  production optimizer does.

## Reusing the harness (SCRUM-52)

`simulation/harness.py` does not depend on any particular policy. A policy is any object with a `name`, a
`decide(context) -> {product: units}` method and, optionally, `prepare(training_views)` for training on history.

```python
from simulation.harness import run_policies
from simulation.policies import NaivePolicy, FullSystemPolicy
from simulation.scenarios import build_scenario, load_weather

scenario = build_scenario(seed=42, noise=0.15, capacity_scale=0.8, weather=load_weather())
for result in run_policies(scenario, [NaivePolicy(), FullSystemPolicy()]):
    print(result.policy, result.metrics)
```

The harness rejects invalid decisions (negative or fractional units, unknown products, over capacity) with a
`PolicyError`. A new scenario type (for example a disruption) only needs a different `FacilityScenario`: other
demand, delays or weather.
