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
| **Full system** | `optimize_shipments` (vital, then essential, then non-essential, each weighted by 1 + stockout probability) | Up to the solver's target: 7-day moving-average forecast x (7 + 6 + weather buffer) + safety stock |
| Full system, no stockout-risk model | Ablation: as Full system with alpha = 0, so the classifier has no effect | as Full system |
| Full system, no weather buffer | Ablation: as Full system with the weather delay buffer set to 0 days | as Full system |
| Full system, rule-label risk model | Variant: the stockout classifier trained on the original rule label instead of real outcomes | as Full system |
| Full system, original stage order | Variant: the optimizer without the vital-safety-stock stage (vital safety stock only after every tier's expected demand) | as Full system |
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

That gives 45 scenarios x 8 policies = 360 runs.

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

_Generated 2026-11-20 from 360 runs: seeds 42, 43, 44, 45, 46; 90-day replay, shipments every 7 days, 6-day nominal transit; weather: real 2025 ECCC observations. Values are mean ± standard deviation over the 5 seeds._

### Headline: vital stockout-days

Item-days on which a vital supply could not meet that day's demand (30 vital item series: 5 facilities x 6 vital products, over 90 days). Lower is better.

| Capacity | Extra noise | Naive | V1 rule-based | Classical base-stock | Full system | Full system, no stockout-risk model | Full system, rule-label risk model | Full system, original stage order | Full system, no weather buffer |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 100% | 0% | 266 ± 21 | 266 ± 21 | 123 ± 19 | 103 ± 24 | 103 ± 24 | 103 ± 24 | 108 ± 23 | 123 ± 19 |
| 100% | 15% | 264 ± 25 | 264 ± 25 | 121 ± 18 | 100 ± 17 | 100 ± 17 | 100 ± 17 | 108 ± 17 | 121 ± 18 |
| 100% | 30% | 280 ± 26 | 280 ± 26 | 127 ± 16 | 106 ± 14 | 106 ± 14 | 106 ± 14 | 118 ± 18 | 127 ± 16 |
| 80% | 0% | 514 ± 15 | 266 ± 21 | 123 ± 19 | 103 ± 24 | 103 ± 24 | 103 ± 24 | 180 ± 20 | 123 ± 19 |
| 80% | 15% | 513 ± 21 | 264 ± 25 | 121 ± 18 | 100 ± 17 | 100 ± 17 | 100 ± 17 | 194 ± 19 | 121 ± 18 |
| 80% | 30% | 484 ± 38 | 280 ± 26 | 127 ± 16 | 106 ± 14 | 106 ± 14 | 106 ± 14 | 233 ± 14 | 127 ± 16 |
| 60% | 0% | 973 ± 13 | 266 ± 21 | 123 ± 19 | 103 ± 24 | 103 ± 24 | 103 ± 24 | 186 ± 20 | 123 ± 19 |
| 60% | 15% | 961 ± 22 | 264 ± 25 | 121 ± 18 | 100 ± 17 | 100 ± 17 | 100 ± 17 | 206 ± 22 | 121 ± 18 |
| 60% | 30% | 954 ± 9 | 280 ± 26 | 127 ± 16 | 106 ± 14 | 106 ± 14 | 106 ± 14 | 264 ± 23 | 127 ± 16 |

![Vital stockout-days by policy and capacity](evaluation/vital-stockout-days.svg)

### What the numbers support

Generated from the paired (same-seed) differences below. A setting only counts as better or worse when every seed agrees.

- **Full system vs Naive, vital stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 870 ± 31 fewer (a reduction of 89% from Naive's 973) at 60% capacity, 0% extra noise.
- **Full system vs Naive, criticality-weighted stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 1293 ± 63 fewer (a reduction of 19% from Naive's 6814) at 60% capacity, 15% extra noise.
- **Full system vs Naive, fill rate:** Full system is better in every seed in 6 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 3. Largest consistent gain: 4.4% ± 0.4% higher at 100% capacity, 30% extra noise.
- **Full system vs V1, vital stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 174 ± 19 fewer (a reduction of 62% from V1 rule-based's 280) at 100% capacity, 30% extra noise.
- **Full system vs V1, criticality-weighted stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 1097 ± 106 fewer (a reduction of 51% from V1 rule-based's 2140) at 100% capacity, 30% extra noise.
- **Full system vs V1, fill rate:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 4.4% ± 0.4% higher at 100% capacity, 30% extra noise.
- **Full system vs classical base-stock, vital stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 21 ± 5 fewer (a reduction of 18% from Classical base-stock's 121) at 100% capacity, 15% extra noise.
- **Full system vs classical base-stock, criticality-weighted stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 238 ± 53 fewer (a reduction of 8% from Classical base-stock's 2947) at 80% capacity, 15% extra noise.
- **Full system vs classical base-stock, fill rate:** Full system is better in every seed in 7 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 2. Largest consistent gain: 2.3% ± 0.4% higher at 60% capacity, 0% extra noise.
- **Optimizer vs greedy base-stock (no weather buffer in either), vital stockout-days:** Full system, no weather buffer is better in every seed in 0 of 9 settings, worse in every seed in 0, identical in 9 and mixed in 0.
- **Optimizer vs greedy base-stock (no weather buffer in either), criticality-weighted stockout-days:** Full system, no weather buffer is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 131 ± 62 fewer (a reduction of 5% from Classical base-stock's 2870) at 80% capacity, 30% extra noise.
- **Optimizer vs greedy base-stock (no weather buffer in either), fill rate:** Full system, no weather buffer is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 2.2% ± 0.3% higher at 60% capacity, 0% extra noise.
- **Vital safety stock first (vs original stage order), vital stockout-days:** Full system is better in every seed in 8 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 1. Largest consistent gain: 159 ± 12 fewer (a reduction of 60% from Full system, original stage order's 264) at 60% capacity, 30% extra noise.
- **Vital safety stock first (vs original stage order), criticality-weighted stockout-days:** Full system is better in every seed in 6 of 9 settings, worse in every seed in 3, identical in 0 and mixed in 0. Largest consistent gain: 125 ± 46 fewer (a reduction of 2% from Full system, original stage order's 5603) at 60% capacity, 30% extra noise. Largest consistent loss: 36 ± 21 more at 100% capacity, 30% extra noise.
- **Vital safety stock first (vs original stage order), fill rate:** Full system is better in every seed in 0 of 9 settings, worse in every seed in 9, identical in 0 and mixed in 0. Largest consistent loss: 0.9% ± 0.1% lower at 80% capacity, 30% extra noise.
- **Stockout-risk model (ablation), vital stockout-days:** Full system is better in every seed in 0 of 9 settings, worse in every seed in 0, identical in 9 and mixed in 0.
- **Stockout-risk model (ablation), criticality-weighted stockout-days:** Full system is better in every seed in 2 of 9 settings, worse in every seed in 1, identical in 0 and mixed in 6. Largest consistent gain: 58 ± 30 fewer (a reduction of 1% from Full system, no stockout-risk model's 5579) at 60% capacity, 15% extra noise. Largest consistent loss: 26 ± 6 more at 80% capacity, 30% extra noise.
- **Stockout-risk model (ablation), fill rate:** Full system is better in every seed in 0 of 9 settings, worse in every seed in 6, identical in 0 and mixed in 3. Largest consistent loss: 0.2% ± 0.1% lower at 80% capacity, 15% extra noise.
- **Weather buffer (ablation), vital stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 21 ± 5 fewer (a reduction of 18% from Full system, no weather buffer's 121) at 100% capacity, 15% extra noise.
- **Weather buffer (ablation), criticality-weighted stockout-days:** Full system is better in every seed in 5 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 4. Largest consistent gain: 117 ± 25 fewer (a reduction of 4% from Full system, no weather buffer's 2881) at 80% capacity, 0% extra noise.
- **Weather buffer (ablation), fill rate:** Full system is better in every seed in 2 of 9 settings, worse in every seed in 3, identical in 0 and mixed in 4. Largest consistent gain: 0.3% ± 0.1% higher at 80% capacity, 0% extra noise. Largest consistent loss: 0.3% ± 0.1% lower at 100% capacity, 0% extra noise.

### Paired differences: vital stockout-days avoided

Baseline minus policy, per seed, then mean ± sd. Positive = the full system had fewer vital stockout-days.

| Capacity | Extra noise | Full system vs Naive | Full system vs V1 | Full system vs classical base-stock | Optimizer vs greedy base-stock (no weather buffer in either) | Vital safety stock first (vs original stage order) | Stockout-risk model (ablation) | Weather buffer (ablation) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 100% | 0% | 162 ± 11 (5/5 seeds better) | 162 ± 11 (5/5 seeds better) | 20 ± 7 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 5 ± 5 (3/5 seeds better) | 0 ± 0 (0/5 seeds better) | 20 ± 7 (5/5 seeds better) |
| 100% | 15% | 164 ± 12 (5/5 seeds better) | 164 ± 12 (5/5 seeds better) | 21 ± 5 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 9 ± 6 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 21 ± 5 (5/5 seeds better) |
| 100% | 30% | 174 ± 19 (5/5 seeds better) | 174 ± 19 (5/5 seeds better) | 21 ± 3 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 12 ± 8 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 21 ± 3 (5/5 seeds better) |
| 80% | 0% | 411 ± 26 (5/5 seeds better) | 162 ± 11 (5/5 seeds better) | 20 ± 7 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 77 ± 9 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 20 ± 7 (5/5 seeds better) |
| 80% | 15% | 413 ± 23 (5/5 seeds better) | 164 ± 12 (5/5 seeds better) | 21 ± 5 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 94 ± 8 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 21 ± 5 (5/5 seeds better) |
| 80% | 30% | 378 ± 34 (5/5 seeds better) | 174 ± 19 (5/5 seeds better) | 21 ± 3 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 127 ± 3 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 21 ± 3 (5/5 seeds better) |
| 60% | 0% | 870 ± 31 (5/5 seeds better) | 162 ± 11 (5/5 seeds better) | 20 ± 7 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 83 ± 8 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 20 ± 7 (5/5 seeds better) |
| 60% | 15% | 861 ± 17 (5/5 seeds better) | 164 ± 12 (5/5 seeds better) | 21 ± 5 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 106 ± 7 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 21 ± 5 (5/5 seeds better) |
| 60% | 30% | 848 ± 7 (5/5 seeds better) | 174 ± 19 (5/5 seeds better) | 21 ± 3 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 159 ± 12 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 21 ± 3 (5/5 seeds better) |

### Paired differences: criticality-weighted stockout-days avoided

| Capacity | Extra noise | Full system vs Naive | Full system vs V1 | Full system vs classical base-stock | Optimizer vs greedy base-stock (no weather buffer in either) | Vital safety stock first (vs original stage order) | Stockout-risk model (ablation) | Weather buffer (ablation) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 100% | 0% | 1060 ± 78 (5/5 seeds better) | 1060 ± 78 (5/5 seeds better) | 73 ± 47 (5/5 seeds better) | 64 ± 11 (5/5 seeds better) | -32 ± 13 (0/5 seeds better) | 0 ± 2 (2/5 seeds better) | 9 ± 49 (3/5 seeds better) |
| 100% | 15% | 1065 ± 76 (5/5 seeds better) | 1065 ± 76 (5/5 seeds better) | 121 ± 31 (5/5 seeds better) | 70 ± 11 (5/5 seeds better) | -31 ± 5 (0/5 seeds better) | -2 ± 7 (1/5 seeds better) | 50 ± 37 (5/5 seeds better) |
| 100% | 30% | 1097 ± 106 (5/5 seeds better) | 1097 ± 106 (5/5 seeds better) | 175 ± 45 (5/5 seeds better) | 100 ± 30 (5/5 seeds better) | -36 ± 21 (0/5 seeds better) | -1 ± 8 (2/5 seeds better) | 75 ± 64 (4/5 seeds better) |
| 80% | 0% | 891 ± 34 (5/5 seeds better) | 590 ± 51 (5/5 seeds better) | 197 ± 25 (5/5 seeds better) | 79 ± 44 (5/5 seeds better) | 64 ± 24 (5/5 seeds better) | -4 ± 8 (2/5 seeds better) | 117 ± 25 (5/5 seeds better) |
| 80% | 15% | 865 ± 85 (5/5 seeds better) | 596 ± 105 (5/5 seeds better) | 238 ± 53 (5/5 seeds better) | 123 ± 48 (5/5 seeds better) | 54 ± 30 (5/5 seeds better) | -13 ± 11 (0/5 seeds better) | 115 ± 9 (5/5 seeds better) |
| 80% | 30% | 832 ± 131 (5/5 seeds better) | 594 ± 123 (5/5 seeds better) | 202 ± 54 (5/5 seeds better) | 131 ± 62 (5/5 seeds better) | 41 ± 10 (5/5 seeds better) | -26 ± 6 (0/5 seeds better) | 71 ± 20 (5/5 seeds better) |
| 60% | 0% | 1246 ± 104 (5/5 seeds better) | 374 ± 65 (5/5 seeds better) | 178 ± 57 (5/5 seeds better) | 122 ± 53 (5/5 seeds better) | 95 ± 44 (5/5 seeds better) | 17 ± 27 (4/5 seeds better) | 56 ± 39 (5/5 seeds better) |
| 60% | 15% | 1293 ± 63 (5/5 seeds better) | 419 ± 82 (5/5 seeds better) | 138 ± 24 (5/5 seeds better) | 111 ± 42 (5/5 seeds better) | 115 ± 23 (5/5 seeds better) | 58 ± 30 (5/5 seeds better) | 28 ± 30 (4/5 seeds better) |
| 60% | 30% | 1271 ± 87 (5/5 seeds better) | 465 ± 80 (5/5 seeds better) | 81 ± 30 (5/5 seeds better) | 80 ± 44 (5/5 seeds better) | 125 ± 46 (5/5 seeds better) | 51 ± 17 (5/5 seeds better) | 1 ± 21 (3/5 seeds better) |

### Paired differences: fill rate gained

Positive = the full system served a higher share of demand.

| Capacity | Extra noise | Full system vs Naive | Full system vs V1 | Full system vs classical base-stock | Optimizer vs greedy base-stock (no weather buffer in either) | Vital safety stock first (vs original stage order) | Stockout-risk model (ablation) | Weather buffer (ablation) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 100% | 0% | 3.5% ± 0.4% (5/5 seeds better) | 3.5% ± 0.4% (5/5 seeds better) | 0.0% ± 0.1% (2/5 seeds better) | 0.4% ± 0.1% (5/5 seeds better) | -0.2% ± 0.1% (0/5 seeds better) | 0.0% ± 0.0% (2/5 seeds better) | -0.3% ± 0.1% (0/5 seeds better) |
| 100% | 15% | 4.0% ± 0.3% (5/5 seeds better) | 4.0% ± 0.3% (5/5 seeds better) | 0.3% ± 0.2% (4/5 seeds better) | 0.4% ± 0.1% (5/5 seeds better) | -0.2% ± 0.1% (0/5 seeds better) | 0.0% ± 0.0% (3/5 seeds better) | -0.1% ± 0.3% (3/5 seeds better) |
| 100% | 30% | 4.4% ± 0.4% (5/5 seeds better) | 4.4% ± 0.4% (5/5 seeds better) | 0.7% ± 0.2% (5/5 seeds better) | 0.6% ± 0.2% (5/5 seeds better) | -0.3% ± 0.2% (0/5 seeds better) | 0.0% ± 0.0% (2/5 seeds better) | 0.1% ± 0.4% (4/5 seeds better) |
| 80% | 0% | 0.8% ± 0.3% (5/5 seeds better) | 1.0% ± 0.3% (5/5 seeds better) | 1.1% ± 0.1% (5/5 seeds better) | 0.9% ± 0.1% (5/5 seeds better) | -0.4% ± 0.0% (0/5 seeds better) | -0.2% ± 0.1% (0/5 seeds better) | 0.3% ± 0.1% (5/5 seeds better) |
| 80% | 15% | 0.7% ± 0.1% (5/5 seeds better) | 0.9% ± 0.4% (5/5 seeds better) | 1.1% ± 0.3% (5/5 seeds better) | 0.9% ± 0.3% (5/5 seeds better) | -0.6% ± 0.0% (0/5 seeds better) | -0.2% ± 0.1% (0/5 seeds better) | 0.2% ± 0.1% (5/5 seeds better) |
| 80% | 30% | 1.0% ± 0.1% (5/5 seeds better) | 1.0% ± 0.3% (5/5 seeds better) | 0.9% ± 0.2% (5/5 seeds better) | 0.9% ± 0.3% (5/5 seeds better) | -0.9% ± 0.1% (0/5 seeds better) | -0.2% ± 0.1% (0/5 seeds better) | 0.0% ± 0.1% (3/5 seeds better) |
| 60% | 0% | 0.3% ± 0.4% (4/5 seeds better) | 1.5% ± 0.2% (5/5 seeds better) | 2.3% ± 0.4% (5/5 seeds better) | 2.2% ± 0.3% (5/5 seeds better) | -0.4% ± 0.1% (0/5 seeds better) | -0.1% ± 0.0% (0/5 seeds better) | 0.1% ± 0.2% (4/5 seeds better) |
| 60% | 15% | 0.4% ± 0.3% (4/5 seeds better) | 1.7% ± 0.3% (5/5 seeds better) | 1.9% ± 0.2% (5/5 seeds better) | 2.0% ± 0.1% (5/5 seeds better) | -0.5% ± 0.1% (0/5 seeds better) | -0.2% ± 0.1% (0/5 seeds better) | -0.1% ± 0.1% (0/5 seeds better) |
| 60% | 30% | 0.4% ± 0.4% (4/5 seeds better) | 1.6% ± 0.2% (5/5 seeds better) | 1.6% ± 0.1% (5/5 seeds better) | 1.9% ± 0.2% (5/5 seeds better) | -0.9% ± 0.1% (0/5 seeds better) | -0.2% ± 0.1% (0/5 seeds better) | -0.3% ± 0.1% (0/5 seeds better) |

### All metrics

| Capacity | Extra noise | Policy | Vital stockout-days | Criticality-weighted stockout-days | Fill rate | Vital fill rate | Capacity use |
|---|---|---|---:|---:|---:|---:|---:|
| 100% | 0% | Naive | 266 ± 21 | 2026 ± 132 | 92.5% ± 0.8% | 92.4% ± 1.0% | 83.6% ± 0.9% |
| 100% | 0% | V1 rule-based | 266 ± 21 | 2026 ± 132 | 92.5% ± 0.8% | 92.4% ± 1.0% | 83.6% ± 0.9% |
| 100% | 0% | Classical base-stock | 123 ± 19 | 1038 ± 138 | 95.9% ± 0.6% | 96.8% ± 0.6% | 88.3% ± 0.6% |
| 100% | 0% | Full system | 103 ± 24 | 965 ± 166 | 96.0% ± 0.7% | 97.4% ± 0.6% | 88.8% ± 0.8% |
| 100% | 0% | Full system, no stockout-risk model | 103 ± 24 | 965 ± 167 | 96.0% ± 0.7% | 97.4% ± 0.6% | 88.8% ± 0.8% |
| 100% | 0% | Full system, rule-label risk model | 103 ± 24 | 965 ± 168 | 96.0% ± 0.7% | 97.4% ± 0.6% | 88.8% ± 0.8% |
| 100% | 0% | Full system, original stage order | 108 ± 23 | 933 ± 160 | 96.2% ± 0.7% | 97.2% ± 0.6% | 88.9% ± 0.8% |
| 100% | 0% | Full system, no weather buffer | 123 ± 19 | 975 ± 134 | 96.3% ± 0.6% | 96.8% ± 0.6% | 88.5% ± 0.7% |
| 100% | 15% | Naive | 264 ± 25 | 2027 ± 149 | 92.0% ± 0.8% | 92.2% ± 1.0% | 83.3% ± 0.8% |
| 100% | 15% | V1 rule-based | 264 ± 25 | 2027 ± 149 | 92.0% ± 0.8% | 92.2% ± 1.0% | 83.3% ± 0.8% |
| 100% | 15% | Classical base-stock | 121 ± 18 | 1083 ± 144 | 95.7% ± 0.7% | 96.7% ± 0.5% | 88.4% ± 0.7% |
| 100% | 15% | Full system | 100 ± 17 | 962 ± 172 | 96.0% ± 0.9% | 97.3% ± 0.4% | 89.0% ± 0.8% |
| 100% | 15% | Full system, no stockout-risk model | 100 ± 17 | 960 ± 176 | 96.0% ± 0.9% | 97.3% ± 0.4% | 89.1% ± 0.8% |
| 100% | 15% | Full system, rule-label risk model | 100 ± 17 | 961 ± 174 | 96.0% ± 0.9% | 97.3% ± 0.4% | 89.0% ± 0.8% |
| 100% | 15% | Full system, original stage order | 108 ± 17 | 931 ± 171 | 96.2% ± 0.9% | 97.0% ± 0.5% | 89.2% ± 0.8% |
| 100% | 15% | Full system, no weather buffer | 121 ± 18 | 1012 ± 140 | 96.0% ± 0.7% | 96.7% ± 0.5% | 88.6% ± 0.7% |
| 100% | 30% | Naive | 280 ± 26 | 2140 ± 165 | 90.9% ± 0.8% | 91.3% ± 1.0% | 82.4% ± 0.8% |
| 100% | 30% | V1 rule-based | 280 ± 26 | 2140 ± 165 | 90.9% ± 0.8% | 91.3% ± 1.0% | 82.4% ± 0.8% |
| 100% | 30% | Classical base-stock | 127 ± 16 | 1218 ± 148 | 94.5% ± 1.0% | 96.0% ± 0.6% | 88.0% ± 0.9% |
| 100% | 30% | Full system | 106 ± 14 | 1043 ± 179 | 95.2% ± 1.1% | 96.7% ± 0.5% | 89.1% ± 1.0% |
| 100% | 30% | Full system, no stockout-risk model | 106 ± 14 | 1042 ± 178 | 95.2% ± 1.1% | 96.7% ± 0.5% | 89.1% ± 1.0% |
| 100% | 30% | Full system, rule-label risk model | 106 ± 14 | 1046 ± 176 | 95.2% ± 1.1% | 96.7% ± 0.5% | 89.1% ± 0.9% |
| 100% | 30% | Full system, original stage order | 118 ± 18 | 1007 ± 166 | 95.5% ± 1.0% | 96.3% ± 0.7% | 89.2% ± 0.9% |
| 100% | 30% | Full system, no weather buffer | 127 ± 16 | 1118 ± 122 | 95.1% ± 0.7% | 96.0% ± 0.6% | 88.4% ± 0.9% |
| 80% | 0% | Naive | 514 ± 15 | 3654 ± 43 | 84.3% ± 0.3% | 84.2% ± 1.7% | 94.6% ± 0.5% |
| 80% | 0% | V1 rule-based | 266 ± 21 | 3353 ± 35 | 84.1% ± 0.2% | 92.4% ± 1.0% | 95.0% ± 0.5% |
| 80% | 0% | Classical base-stock | 123 ± 19 | 2960 ± 45 | 83.9% ± 0.2% | 96.8% ± 0.6% | 96.4% ± 0.2% |
| 80% | 0% | Full system | 103 ± 24 | 2764 ± 43 | 85.1% ± 0.2% | 97.4% ± 0.6% | 97.3% ± 0.2% |
| 80% | 0% | Full system, no stockout-risk model | 103 ± 24 | 2760 ± 43 | 85.3% ± 0.2% | 97.4% ± 0.6% | 97.3% ± 0.2% |
| 80% | 0% | Full system, rule-label risk model | 103 ± 24 | 2755 ± 51 | 85.1% ± 0.2% | 97.4% ± 0.6% | 97.3% ± 0.2% |
| 80% | 0% | Full system, original stage order | 180 ± 20 | 2827 ± 53 | 85.5% ± 0.2% | 95.1% ± 0.6% | 97.3% ± 0.2% |
| 80% | 0% | Full system, no weather buffer | 123 ± 19 | 2881 ± 41 | 84.8% ± 0.2% | 96.8% ± 0.6% | 96.5% ± 0.2% |
| 80% | 15% | Naive | 513 ± 21 | 3574 ± 139 | 84.4% ± 0.5% | 83.7% ± 1.1% | 94.7% ± 0.4% |
| 80% | 15% | V1 rule-based | 264 ± 25 | 3306 ± 130 | 84.1% ± 0.5% | 92.2% ± 1.0% | 95.0% ± 0.5% |
| 80% | 15% | Classical base-stock | 121 ± 18 | 2947 ± 98 | 83.9% ± 0.6% | 96.7% ± 0.5% | 96.9% ± 0.2% |
| 80% | 15% | Full system | 100 ± 17 | 2709 ± 59 | 85.1% ± 0.4% | 97.3% ± 0.4% | 97.7% ± 0.2% |
| 80% | 15% | Full system, no stockout-risk model | 100 ± 17 | 2696 ± 60 | 85.3% ± 0.4% | 97.3% ± 0.4% | 97.7% ± 0.2% |
| 80% | 15% | Full system, rule-label risk model | 100 ± 17 | 2705 ± 62 | 85.0% ± 0.4% | 97.3% ± 0.4% | 97.7% ± 0.2% |
| 80% | 15% | Full system, original stage order | 194 ± 19 | 2763 ± 46 | 85.7% ± 0.4% | 94.2% ± 0.6% | 97.7% ± 0.2% |
| 80% | 15% | Full system, no weather buffer | 121 ± 18 | 2824 ± 68 | 84.9% ± 0.5% | 96.7% ± 0.5% | 96.9% ± 0.2% |
| 80% | 30% | Naive | 484 ± 38 | 3500 ± 215 | 84.0% ± 0.8% | 84.6% ± 1.8% | 94.7% ± 0.4% |
| 80% | 30% | V1 rule-based | 280 ± 26 | 3263 ± 159 | 84.0% ± 0.8% | 91.3% ± 1.0% | 95.0% ± 0.5% |
| 80% | 30% | Classical base-stock | 127 ± 16 | 2870 ± 110 | 84.0% ± 0.9% | 96.0% ± 0.6% | 97.6% ± 0.2% |
| 80% | 30% | Full system | 106 ± 14 | 2668 ± 126 | 85.0% ± 0.8% | 96.7% ± 0.5% | 98.3% ± 0.1% |
| 80% | 30% | Full system, no stockout-risk model | 106 ± 14 | 2642 ± 122 | 85.2% ± 0.8% | 96.7% ± 0.5% | 98.3% ± 0.1% |
| 80% | 30% | Full system, rule-label risk model | 106 ± 14 | 2671 ± 128 | 84.9% ± 0.8% | 96.7% ± 0.5% | 98.3% ± 0.1% |
| 80% | 30% | Full system, original stage order | 233 ± 14 | 2710 ± 123 | 85.8% ± 0.8% | 92.2% ± 0.7% | 98.3% ± 0.2% |
| 80% | 30% | Full system, no weather buffer | 127 ± 16 | 2740 ± 122 | 84.9% ± 0.8% | 96.0% ± 0.6% | 97.6% ± 0.1% |
| 60% | 0% | Naive | 973 ± 13 | 6836 ± 53 | 65.8% ± 0.3% | 65.1% ± 0.5% | 96.5% ± 0.3% |
| 60% | 0% | V1 rule-based | 266 ± 21 | 5964 ± 30 | 64.6% ± 0.2% | 92.4% ± 1.0% | 96.5% ± 0.3% |
| 60% | 0% | Classical base-stock | 123 ± 19 | 5769 ± 52 | 63.8% ± 0.5% | 96.8% ± 0.6% | 97.9% ± 0.3% |
| 60% | 0% | Full system | 103 ± 24 | 5591 ± 64 | 66.1% ± 0.2% | 97.4% ± 0.6% | 98.6% ± 0.3% |
| 60% | 0% | Full system, no stockout-risk model | 103 ± 24 | 5608 ± 37 | 66.3% ± 0.2% | 97.4% ± 0.6% | 98.6% ± 0.3% |
| 60% | 0% | Full system, rule-label risk model | 103 ± 24 | 5587 ± 48 | 66.1% ± 0.2% | 97.4% ± 0.6% | 98.6% ± 0.3% |
| 60% | 0% | Full system, original stage order | 186 ± 20 | 5685 ± 37 | 66.5% ± 0.2% | 94.9% ± 0.7% | 98.6% ± 0.3% |
| 60% | 0% | Full system, no weather buffer | 123 ± 19 | 5646 ± 29 | 66.1% ± 0.2% | 96.8% ± 0.6% | 97.9% ± 0.3% |
| 60% | 15% | Naive | 961 ± 22 | 6814 ± 75 | 65.8% ± 0.4% | 65.7% ± 0.9% | 96.5% ± 0.3% |
| 60% | 15% | V1 rule-based | 264 ± 25 | 5941 ± 92 | 64.5% ± 0.4% | 92.2% ± 1.0% | 96.5% ± 0.3% |
| 60% | 15% | Classical base-stock | 121 ± 18 | 5660 ± 61 | 64.2% ± 0.3% | 96.7% ± 0.5% | 98.5% ± 0.2% |
| 60% | 15% | Full system | 100 ± 17 | 5521 ± 53 | 66.1% ± 0.3% | 97.3% ± 0.4% | 98.9% ± 0.2% |
| 60% | 15% | Full system, no stockout-risk model | 100 ± 17 | 5579 ± 53 | 66.3% ± 0.4% | 97.3% ± 0.4% | 98.9% ± 0.2% |
| 60% | 15% | Full system, rule-label risk model | 100 ± 17 | 5527 ± 61 | 66.2% ± 0.3% | 97.3% ± 0.4% | 98.9% ± 0.2% |
| 60% | 15% | Full system, original stage order | 206 ± 22 | 5637 ± 55 | 66.7% ± 0.3% | 93.8% ± 0.7% | 98.9% ± 0.2% |
| 60% | 15% | Full system, no weather buffer | 121 ± 18 | 5549 ± 35 | 66.3% ± 0.3% | 96.7% ± 0.5% | 98.5% ± 0.2% |
| 60% | 30% | Naive | 954 ± 9 | 6749 ± 46 | 65.7% ± 0.3% | 65.3% ± 0.5% | 96.5% ± 0.3% |
| 60% | 30% | V1 rule-based | 280 ± 26 | 5943 ± 106 | 64.6% ± 0.5% | 91.3% ± 1.0% | 96.5% ± 0.3% |
| 60% | 30% | Classical base-stock | 127 ± 16 | 5558 ± 117 | 64.6% ± 0.7% | 96.0% ± 0.6% | 99.3% ± 0.1% |
| 60% | 30% | Full system | 106 ± 14 | 5477 ± 89 | 66.2% ± 0.6% | 96.7% ± 0.5% | 99.5% ± 0.1% |
| 60% | 30% | Full system, no stockout-risk model | 106 ± 14 | 5528 ± 98 | 66.3% ± 0.6% | 96.7% ± 0.5% | 99.5% ± 0.1% |
| 60% | 30% | Full system, rule-label risk model | 106 ± 14 | 5491 ± 107 | 66.2% ± 0.6% | 96.7% ± 0.5% | 99.5% ± 0.1% |
| 60% | 30% | Full system, original stage order | 264 ± 23 | 5603 ± 97 | 67.0% ± 0.6% | 91.3% ± 0.8% | 99.5% ± 0.1% |
| 60% | 30% | Full system, no weather buffer | 127 ± 16 | 5478 ± 86 | 66.5% ± 0.6% | 96.0% ± 0.6% | 99.3% ± 0.1% |

<!-- RESULTS:END -->

## What the results mean

Every number below is from the generated tables (run of 2026-11-20, with the optimizer's vital-safety-stock stage). If
the scripts are re-run with different settings, this section must be re-checked by hand; the "What the numbers
support" list updates itself.

**Against the simple baselines, the full system wins everywhere.** Fewer vital stockout-days, fewer weighted
stockout-days and a higher fill rate than Naive and V1 in all 9 settings and every seed (e.g. 103 ± 24 vital
stockout-days vs 266 ± 21 for V1 at full capacity).

**Against the classical base-stock policy, the full system now wins on every safety metric.** The first version of
this evaluation found the opposite under tight capacity: base-stock had fewer vital stockout-days in all 6 settings at
80% and 60% capacity (e.g. 127 vs 264). The cause was the optimizer's stage order - vital safety stock only came after
every tier's expected demand, so it was the first thing given up. The optimizer now covers vital safety stock right
after vital expected demand ("stage 1b", `docs/optimization-formulation.md` section 7). With that change:

| Full system vs classical base-stock | Result (paired by seed) |
|---|---|
| Vital stockout-days | Better in 9/9 settings, by 20-21 (e.g. 100 ± 17 vs 121 ± 18 at 80% capacity, 15% noise) |
| Criticality-weighted stockout-days | Better in 9/9 settings, by 73-238 |
| Fill rate | Better in 7/9 settings (by up to 2.3 percentage points), mixed in 2 at full capacity |

Vital stockout-days no longer rise as capacity shrinks: they are the same at 100%, 80% and 60% capacity (103, 100 and
106 at 0%, 15% and 30% extra noise). Vital items are fully protected first, and tighter capacity is absorbed by the
lower tiers.

**What each part contributes**, read off the paired comparisons:

- *Vital-safety-stock stage vs the original order:* 77-159 fewer vital stockout-days in every seed whenever capacity
  is tight (8 of 9 settings better, 1 mixed). It costs 0.2-0.9 percentage points of fill rate in every setting, and at
  full capacity a slightly worse weighted score (by 31-36): vital items get their margin before lower tiers' expected
  demand. That is the intended trade for medical supplies.
- *The weather buffer:* 20-21 fewer vital stockout-days in every seed of every setting. Without it, the optimizer's
  vital result is exactly the same as base-stock's (both now cover vital targets in full), so the remaining vital
  advantage over base-stock is the buffer. The sensitivity analysis shows it helps even when delays are unrelated to
  weather, so its value is mostly the extra days of cover.
- *The optimizer itself* (vs greedy base-stock, neither with a weather buffer): the same vital stockout-days, but a
  better weighted score and a higher fill rate in all 9 settings - it spreads the remaining capacity across essential
  and non-essential items better than a greedy fill.
- *The stockout-risk model* still changes nothing measurable in the plan (see the ablation rows); it is a better
  predictor when trained on real outcomes (see "Stockout-risk classifier" below), but a probability only re-weights
  shortfalls within a tier.

**Claims this evaluation supports**, on synthetic data:

1. The full system had fewer vital and weighted stockout-days than the naive, V1 and classical base-stock policies in
   every tested setting and seed.
2. That required protecting vital safety stock before lower tiers' expected demand; with the original stage order, the
   classical policy was better on vital stockouts under tight capacity.
3. The weather buffer reduced vital stockouts in every setting, mainly by holding extra days of stock.
4. The optimizer's own advantage over a well-tuned greedy policy is in the essential and non-essential tiers (weighted
   score, fill rate), not in vital stockouts.
5. Training the stockout classifier on real outcomes made it a better predictor, but it does not change the plan.

## Sensitivity analysis

<!-- SENSITIVITY:START (generated by backend/scripts/sensitivity_analysis.py - do not edit by hand) -->

_Generated 2026-11-20: 80% capacity, 15% extra noise, seeds 42, 43, 44, 45, 46; one factor varied at a time. Mean ± sd over seeds._

#### Delay model

| Level | V1 rule-based: vital / weighted stockout-days | Classical base-stock: vital / weighted stockout-days | Full system: vital / weighted stockout-days | Full system, no weather buffer: vital / weighted stockout-days |
|---|---:|---:|---:|---:|
| No delays | 210 ± 9 / 3185 ± 93 | 74 ± 8 / 2816 ± 99 | 57 ± 8 / 2600 ± 58 | 74 ± 8 / 2707 ± 54 |
| Assumed (default) | 264 ± 25 / 3306 ± 130 | 121 ± 18 / 2947 ± 98 | 100 ± 17 / 2709 ± 59 | 121 ± 18 / 2824 ± 68 |
| Weather-independent | 279 ± 33 / 3312 ± 98 | 134 ± 31 / 2919 ± 133 | 108 ± 24 / 2694 ± 81 | 134 ± 31 / 2810 ± 78 |
| Severe | 448 ± 50 / 4148 ± 215 | 297 ± 41 / 3500 ± 151 | 262 ± 29 / 3243 ± 121 | 297 ± 41 / 3335 ± 141 |
| Assumed + 2 days late every time | 487 ± 23 / 4033 ± 168 | 330 ± 15 / 3506 ± 104 | 288 ± 23 / 3266 ± 102 | 330 ± 15 / 3360 ± 88 |

#### Weather buffer

| Level | Full system: vital / weighted stockout-days |
|---|---:|
| x0 | 121 ± 18 / 2824 ± 68 |
| x0.5 | 106 ± 17 / 2740 ± 57 |
| x1 | 100 ± 17 / 2709 ± 59 |
| x2 | 94 ± 16 / 2799 ± 55 |

#### Service levels (z)

| Level | Classical base-stock: vital / weighted stockout-days | Full system: vital / weighted stockout-days |
|---|---:|---:|
| x0 | 254 ± 24 / 3261 ± 107 | 214 ± 27 / 3041 ± 69 |
| x0.5 | 181 ± 20 / 3106 ± 92 | 151 ± 21 / 2854 ± 55 |
| x1 | 121 ± 18 / 2947 ± 98 | 100 ± 17 / 2709 ± 59 |
| x1.5 | 84 ± 12 / 2828 ± 83 | 68 ± 14 / 2591 ± 60 |

<!-- SENSITIVITY:END -->

**Reading the sensitivity tables.**

- *Delay model.* The ranking does not depend on the assumed delays. Under every delay model - none, assumed,
  weather-independent, severe, and every shipment 2 days late - the full system has the fewest vital and the fewest
  weighted stockout-days, then base-stock, then V1. Worse delays raise everyone's stockouts roughly in parallel.
- *Weather buffer.* Larger buffers keep lowering vital stockout-days (121 at x0 to 94 at x2), but the weighted score is
  best at the default x1 (2709) and worse at x2 (2799): beyond that, the extra vital stock crowds out other tiers.
- *Service levels.* More safety stock lowers vital stockout-days for both the full system (214 to 68) and base-stock
  (254 to 84), and the full system stays ahead at every level. Before the vital-safety-stock stage, the full system
  barely responded (214 to 185), which is how the stage-order problem was diagnosed.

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
