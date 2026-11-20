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

That gives 45 scenarios x 5 policies = 225 runs.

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

_Generated 2026-11-20 from 225 runs: seeds 42, 43, 44, 45, 46; 90-day replay, shipments every 7 days, 6-day nominal transit; weather: real 2025 ECCC observations. Values are mean ± standard deviation over the 5 seeds._

### Headline: vital stockout-days

Item-days on which a vital supply could not meet that day's demand (30 vital item series: 5 facilities x 6 vital products, over 90 days). Lower is better.

| Capacity | Extra noise | Naive | V1 rule-based | Full system | Full system, no stockout-risk model | Full system, no weather buffer |
|---|---|---:|---:|---:|---:|---:|
| 100% | 0% | 254 ± 15 | 254 ± 15 | 99 ± 19 | 99 ± 19 | 117 ± 14 |
| 100% | 15% | 254 ± 23 | 254 ± 23 | 100 ± 24 | 99 ± 24 | 117 ± 23 |
| 100% | 30% | 268 ± 29 | 268 ± 29 | 113 ± 21 | 113 ± 20 | 126 ± 19 |
| 80% | 0% | 505 ± 14 | 254 ± 15 | 168 ± 19 | 168 ± 18 | 205 ± 14 |
| 80% | 15% | 503 ± 24 | 254 ± 23 | 183 ± 18 | 183 ± 18 | 226 ± 18 |
| 80% | 30% | 480 ± 35 | 268 ± 29 | 227 ± 16 | 227 ± 17 | 268 ± 12 |
| 60% | 0% | 960 ± 6 | 254 ± 15 | 171 ± 18 | 171 ± 18 | 207 ± 15 |
| 60% | 15% | 947 ± 14 | 254 ± 23 | 195 ± 22 | 195 ± 22 | 232 ± 19 |
| 60% | 30% | 956 ± 15 | 268 ± 29 | 256 ± 26 | 255 ± 27 | 294 ± 20 |

![Vital stockout-days by policy and capacity](evaluation/vital-stockout-days.svg)

### What the numbers support

Generated from the paired (same-seed) differences below. A setting only counts as better or worse when every seed agrees.

- **Full system vs Naive, vital stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 789 ± 20 fewer (a reduction of 82% from Naive's 960) at 60% capacity, 0% extra noise.
- **Full system vs Naive, criticality-weighted stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 1193 ± 67 fewer (a reduction of 17% from Naive's 6825) at 60% capacity, 0% extra noise.
- **Full system vs Naive, fill rate:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 4.3% ± 0.5% higher at 100% capacity, 30% extra noise.
- **Full system vs V1, vital stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 155 ± 8 fewer (a reduction of 58% from V1 rule-based's 268) at 100% capacity, 30% extra noise.
- **Full system vs V1, criticality-weighted stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 1081 ± 83 fewer (a reduction of 53% from V1 rule-based's 2051) at 100% capacity, 30% extra noise.
- **Full system vs V1, fill rate:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 4.3% ± 0.5% higher at 100% capacity, 30% extra noise.
- **Stockout-risk model (ablation), vital stockout-days:** Full system is better in every seed in 0 of 9 settings, worse in every seed in 0, identical in 1 and mixed in 8.
- **Stockout-risk model (ablation), criticality-weighted stockout-days:** Full system is better in every seed in 2 of 9 settings, worse in every seed in 3, identical in 0 and mixed in 4. Largest consistent gain: 31 ± 34 fewer (a reduction of 1% from Full system, no stockout-risk model's 5629) at 60% capacity, 15% extra noise. Largest consistent loss: 21 ± 14 more at 80% capacity, 30% extra noise.
- **Stockout-risk model (ablation), fill rate:** Full system is better in every seed in 0 of 9 settings, worse in every seed in 7, identical in 0 and mixed in 2. Largest consistent loss: 0.2% ± 0.1% lower at 80% capacity, 15% extra noise.
- **Weather buffer (ablation), vital stockout-days:** Full system is better in every seed in 9 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 0. Largest consistent gain: 42 ± 5 fewer (a reduction of 19% from Full system, no weather buffer's 226) at 80% capacity, 15% extra noise.
- **Weather buffer (ablation), criticality-weighted stockout-days:** Full system is better in every seed in 7 of 9 settings, worse in every seed in 0, identical in 0 and mixed in 2. Largest consistent gain: 162 ± 17 fewer (a reduction of 6% from Full system, no weather buffer's 2898) at 80% capacity, 15% extra noise.
- **Weather buffer (ablation), fill rate:** Full system is better in every seed in 4 of 9 settings, worse in every seed in 1, identical in 0 and mixed in 4. Largest consistent gain: 0.4% ± 0.2% higher at 100% capacity, 30% extra noise. Largest consistent loss: 0.2% ± 0.1% lower at 60% capacity, 30% extra noise.

### Paired differences: vital stockout-days avoided

Baseline minus policy, per seed, then mean ± sd. Positive = the full system had fewer vital stockout-days.

| Capacity | Extra noise | Full system vs Naive | Full system vs V1 | Stockout-risk model (ablation) | Weather buffer (ablation) |
|---|---|---:|---:|---:|---:|
| 100% | 0% | 155 ± 7 (5/5 seeds better) | 155 ± 7 (5/5 seeds better) | 0 ± 1 (1/5 seeds better) | 18 ± 7 (5/5 seeds better) |
| 100% | 15% | 154 ± 5 (5/5 seeds better) | 154 ± 5 (5/5 seeds better) | 0 ± 1 (1/5 seeds better) | 17 ± 3 (5/5 seeds better) |
| 100% | 30% | 155 ± 8 (5/5 seeds better) | 155 ± 8 (5/5 seeds better) | 0 ± 1 (1/5 seeds better) | 13 ± 4 (5/5 seeds better) |
| 80% | 0% | 337 ± 25 (5/5 seeds better) | 86 ± 7 (5/5 seeds better) | 0 ± 1 (1/5 seeds better) | 37 ± 7 (5/5 seeds better) |
| 80% | 15% | 320 ± 20 (5/5 seeds better) | 70 ± 5 (5/5 seeds better) | -1 ± 1 (0/5 seeds better) | 42 ± 5 (5/5 seeds better) |
| 80% | 30% | 254 ± 24 (5/5 seeds better) | 41 ± 14 (5/5 seeds better) | 0 ± 3 (2/5 seeds better) | 42 ± 5 (5/5 seeds better) |
| 60% | 0% | 789 ± 20 (5/5 seeds better) | 83 ± 4 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 36 ± 4 (5/5 seeds better) |
| 60% | 15% | 753 ± 21 (5/5 seeds better) | 59 ± 4 (5/5 seeds better) | 0 ± 0 (1/5 seeds better) | 37 ± 5 (5/5 seeds better) |
| 60% | 30% | 700 ± 35 (5/5 seeds better) | 12 ± 8 (5/5 seeds better) | 0 ± 0 (0/5 seeds better) | 39 ± 10 (5/5 seeds better) |

### Paired differences: criticality-weighted stockout-days avoided

| Capacity | Extra noise | Full system vs Naive | Full system vs V1 | Stockout-risk model (ablation) | Weather buffer (ablation) |
|---|---|---:|---:|---:|---:|
| 100% | 0% | 1041 ± 75 (5/5 seeds better) | 1041 ± 75 (5/5 seeds better) | -1 ± 2 (1/5 seeds better) | 27 ± 54 (3/5 seeds better) |
| 100% | 15% | 1051 ± 79 (5/5 seeds better) | 1051 ± 79 (5/5 seeds better) | -5 ± 3 (0/5 seeds better) | 75 ± 40 (5/5 seeds better) |
| 100% | 30% | 1081 ± 83 (5/5 seeds better) | 1081 ± 83 (5/5 seeds better) | -6 ± 3 (0/5 seeds better) | 101 ± 48 (5/5 seeds better) |
| 80% | 0% | 825 ± 56 (5/5 seeds better) | 535 ± 81 (5/5 seeds better) | -19 ± 10 (0/5 seeds better) | 155 ± 31 (5/5 seeds better) |
| 80% | 15% | 797 ± 99 (5/5 seeds better) | 531 ± 133 (5/5 seeds better) | -22 ± 21 (1/5 seeds better) | 162 ± 17 (5/5 seeds better) |
| 80% | 30% | 741 ± 143 (5/5 seeds better) | 472 ± 128 (5/5 seeds better) | -21 ± 14 (0/5 seeds better) | 118 ± 47 (5/5 seeds better) |
| 60% | 0% | 1193 ± 67 (5/5 seeds better) | 300 ± 38 (5/5 seeds better) | 26 ± 21 (5/5 seeds better) | 91 ± 14 (5/5 seeds better) |
| 60% | 15% | 1171 ± 64 (5/5 seeds better) | 304 ± 34 (5/5 seeds better) | 31 ± 34 (5/5 seeds better) | 78 ± 22 (5/5 seeds better) |
| 60% | 30% | 1150 ± 83 (5/5 seeds better) | 328 ± 29 (5/5 seeds better) | 33 ± 26 (4/5 seeds better) | 51 ± 45 (4/5 seeds better) |

### Paired differences: fill rate gained

Positive = the full system served a higher share of demand.

| Capacity | Extra noise | Full system vs Naive | Full system vs V1 | Stockout-risk model (ablation) | Weather buffer (ablation) |
|---|---|---:|---:|---:|---:|
| 100% | 0% | 3.4% ± 0.3% (5/5 seeds better) | 3.4% ± 0.3% (5/5 seeds better) | 0.0% ± 0.0% (1/5 seeds better) | -0.2% ± 0.2% (2/5 seeds better) |
| 100% | 15% | 3.8% ± 0.3% (5/5 seeds better) | 3.8% ± 0.3% (5/5 seeds better) | 0.0% ± 0.0% (0/5 seeds better) | 0.1% ± 0.2% (3/5 seeds better) |
| 100% | 30% | 4.3% ± 0.5% (5/5 seeds better) | 4.3% ± 0.5% (5/5 seeds better) | -0.1% ± 0.0% (1/5 seeds better) | 0.4% ± 0.2% (5/5 seeds better) |
| 80% | 0% | 1.2% ± 0.2% (5/5 seeds better) | 1.4% ± 0.3% (5/5 seeds better) | -0.2% ± 0.0% (0/5 seeds better) | 0.4% ± 0.1% (5/5 seeds better) |
| 80% | 15% | 1.2% ± 0.3% (5/5 seeds better) | 1.3% ± 0.5% (5/5 seeds better) | -0.2% ± 0.1% (0/5 seeds better) | 0.3% ± 0.1% (5/5 seeds better) |
| 80% | 30% | 1.7% ± 0.3% (5/5 seeds better) | 1.5% ± 0.4% (5/5 seeds better) | -0.2% ± 0.0% (0/5 seeds better) | 0.1% ± 0.1% (5/5 seeds better) |
| 60% | 0% | 0.7% ± 0.4% (5/5 seeds better) | 1.9% ± 0.3% (5/5 seeds better) | -0.2% ± 0.1% (0/5 seeds better) | 0.1% ± 0.1% (4/5 seeds better) |
| 60% | 15% | 1.1% ± 0.2% (5/5 seeds better) | 2.2% ± 0.2% (5/5 seeds better) | -0.1% ± 0.1% (0/5 seeds better) | 0.0% ± 0.1% (1/5 seeds better) |
| 60% | 30% | 1.4% ± 0.4% (5/5 seeds better) | 2.5% ± 0.1% (5/5 seeds better) | -0.1% ± 0.1% (0/5 seeds better) | -0.2% ± 0.1% (0/5 seeds better) |

### All metrics

| Capacity | Extra noise | Policy | Vital stockout-days | Criticality-weighted stockout-days | Fill rate | Vital fill rate | Capacity use |
|---|---|---|---:|---:|---:|---:|---:|
| 100% | 0% | Naive | 254 ± 15 | 1931 ± 115 | 93.0% ± 1.0% | 93.0% ± 1.0% | 83.7% ± 1.1% |
| 100% | 0% | V1 rule-based | 254 ± 15 | 1931 ± 115 | 93.0% ± 1.0% | 93.0% ± 1.0% | 83.7% ± 1.1% |
| 100% | 0% | Full system | 99 ± 19 | 891 ± 146 | 96.3% ± 0.7% | 97.4% ± 0.5% | 89.0% ± 0.8% |
| 100% | 0% | Full system, no stockout-risk model | 99 ± 19 | 890 ± 146 | 96.3% ± 0.7% | 97.4% ± 0.5% | 89.0% ± 0.8% |
| 100% | 0% | Full system, no weather buffer | 117 ± 14 | 918 ± 121 | 96.5% ± 0.6% | 96.9% ± 0.5% | 88.6% ± 0.7% |
| 100% | 15% | Naive | 254 ± 23 | 1933 ± 156 | 92.4% ± 1.0% | 92.7% ± 1.1% | 83.4% ± 1.0% |
| 100% | 15% | V1 rule-based | 254 ± 23 | 1933 ± 156 | 92.4% ± 1.0% | 92.7% ± 1.1% | 83.4% ± 1.0% |
| 100% | 15% | Full system | 100 ± 24 | 882 ± 176 | 96.3% ± 0.9% | 97.2% ± 0.8% | 89.2% ± 0.6% |
| 100% | 15% | Full system, no stockout-risk model | 99 ± 24 | 878 ± 175 | 96.3% ± 0.9% | 97.2% ± 0.8% | 89.2% ± 0.6% |
| 100% | 15% | Full system, no weather buffer | 117 ± 23 | 957 ± 156 | 96.1% ± 0.8% | 96.7% ± 0.8% | 88.6% ± 0.5% |
| 100% | 30% | Naive | 268 ± 29 | 2051 ± 188 | 91.2% ± 1.1% | 91.6% ± 1.2% | 82.5% ± 0.8% |
| 100% | 30% | V1 rule-based | 268 ± 29 | 2051 ± 188 | 91.2% ± 1.1% | 91.6% ± 1.2% | 82.5% ± 0.8% |
| 100% | 30% | Full system | 113 ± 21 | 970 ± 159 | 95.5% ± 0.9% | 96.3% ± 0.9% | 89.2% ± 0.5% |
| 100% | 30% | Full system, no stockout-risk model | 113 ± 20 | 964 ± 159 | 95.6% ± 0.9% | 96.3% ± 0.9% | 89.2% ± 0.5% |
| 100% | 30% | Full system, no weather buffer | 126 ± 19 | 1071 ± 138 | 95.1% ± 0.8% | 96.0% ± 0.8% | 88.4% ± 0.4% |
| 80% | 0% | Naive | 505 ± 14 | 3628 ± 64 | 84.3% ± 0.5% | 84.3% ± 1.1% | 94.6% ± 0.7% |
| 80% | 0% | V1 rule-based | 254 ± 15 | 3338 ± 41 | 84.1% ± 0.3% | 93.0% ± 1.0% | 95.0% ± 0.5% |
| 80% | 0% | Full system | 168 ± 19 | 2803 ± 96 | 85.4% ± 0.4% | 95.3% ± 0.7% | 97.3% ± 0.3% |
| 80% | 0% | Full system, no stockout-risk model | 168 ± 18 | 2783 ± 91 | 85.6% ± 0.4% | 95.3% ± 0.6% | 97.3% ± 0.3% |
| 80% | 0% | Full system, no weather buffer | 205 ± 14 | 2958 ± 79 | 85.1% ± 0.4% | 94.2% ± 0.7% | 96.5% ± 0.2% |
| 80% | 15% | Naive | 503 ± 24 | 3533 ± 119 | 84.3% ± 0.7% | 84.1% ± 1.3% | 94.6% ± 0.7% |
| 80% | 15% | V1 rule-based | 254 ± 23 | 3267 ± 105 | 84.3% ± 0.6% | 92.7% ± 1.1% | 95.0% ± 0.5% |
| 80% | 15% | Full system | 183 ± 18 | 2736 ± 108 | 85.6% ± 0.6% | 94.4% ± 0.7% | 97.7% ± 0.2% |
| 80% | 15% | Full system, no stockout-risk model | 183 ± 18 | 2714 ± 93 | 85.8% ± 0.5% | 94.4% ± 0.7% | 97.8% ± 0.2% |
| 80% | 15% | Full system, no weather buffer | 226 ± 18 | 2898 ± 100 | 85.3% ± 0.6% | 93.0% ± 0.8% | 96.9% ± 0.2% |
| 80% | 30% | Naive | 480 ± 35 | 3435 ± 178 | 84.1% ± 0.8% | 84.6% ± 1.7% | 94.6% ± 0.6% |
| 80% | 30% | V1 rule-based | 268 ± 29 | 3165 ± 159 | 84.2% ± 0.9% | 91.6% ± 1.2% | 95.1% ± 0.5% |
| 80% | 30% | Full system | 227 ± 16 | 2693 ± 130 | 85.7% ± 0.9% | 92.2% ± 0.7% | 98.4% ± 0.1% |
| 80% | 30% | Full system, no stockout-risk model | 227 ± 17 | 2672 ± 128 | 85.9% ± 0.9% | 92.2% ± 0.7% | 98.4% ± 0.1% |
| 80% | 30% | Full system, no weather buffer | 268 ± 12 | 2811 ± 92 | 85.6% ± 0.8% | 90.8% ± 0.7% | 97.7% ± 0.1% |
| 60% | 0% | Naive | 960 ± 6 | 6825 ± 42 | 65.8% ± 0.3% | 65.4% ± 0.7% | 96.5% ± 0.3% |
| 60% | 0% | V1 rule-based | 254 ± 15 | 5932 ± 59 | 64.6% ± 0.3% | 93.0% ± 1.0% | 96.5% ± 0.3% |
| 60% | 0% | Full system | 171 ± 18 | 5632 ± 53 | 66.5% ± 0.2% | 95.2% ± 0.6% | 98.6% ± 0.3% |
| 60% | 0% | Full system, no stockout-risk model | 171 ± 18 | 5658 ± 45 | 66.7% ± 0.2% | 95.2% ± 0.6% | 98.6% ± 0.3% |
| 60% | 0% | Full system, no weather buffer | 207 ± 15 | 5723 ± 50 | 66.4% ± 0.2% | 94.2% ± 0.7% | 97.9% ± 0.3% |
| 60% | 15% | Naive | 947 ± 14 | 6770 ± 58 | 65.6% ± 0.4% | 66.1% ± 0.7% | 96.5% ± 0.3% |
| 60% | 15% | V1 rule-based | 254 ± 23 | 5903 ± 75 | 64.6% ± 0.4% | 92.7% ± 1.1% | 96.5% ± 0.3% |
| 60% | 15% | Full system | 195 ± 22 | 5599 ± 56 | 66.7% ± 0.2% | 94.1% ± 0.8% | 98.9% ± 0.2% |
| 60% | 15% | Full system, no stockout-risk model | 195 ± 22 | 5629 ± 70 | 66.9% ± 0.3% | 94.1% ± 0.8% | 98.9% ± 0.2% |
| 60% | 15% | Full system, no weather buffer | 232 ± 19 | 5677 ± 41 | 66.7% ± 0.2% | 92.9% ± 0.9% | 98.5% ± 0.2% |
| 60% | 30% | Naive | 956 ± 15 | 6724 ± 41 | 65.7% ± 0.4% | 65.2% ± 0.3% | 96.5% ± 0.3% |
| 60% | 30% | V1 rule-based | 268 ± 29 | 5902 ± 110 | 64.5% ± 0.5% | 91.6% ± 1.2% | 96.5% ± 0.3% |
| 60% | 30% | Full system | 256 ± 26 | 5574 ± 103 | 67.1% ± 0.5% | 91.3% ± 0.9% | 99.5% ± 0.1% |
| 60% | 30% | Full system, no stockout-risk model | 255 ± 27 | 5607 ± 94 | 67.2% ± 0.5% | 91.3% ± 0.9% | 99.5% ± 0.1% |
| 60% | 30% | Full system, no weather buffer | 294 ± 20 | 5625 ± 66 | 67.3% ± 0.5% | 90.0% ± 0.8% | 99.3% ± 0.1% |

<!-- RESULTS:END -->

## What the results mean

Every number below is from the tables above (run of 2026-11-20). If the script is re-run with different settings,
this section must be re-checked by hand; the "What the numbers support" list updates itself.

**Headline.** Over the 90 held-out days, the full system had fewer vital stockout-days than both the naive and the V1
policy in **all 9 settings and in every seed**. At the SCRUM-45 capacity with no extra noise: 99 ± 19 vital
stockout-days, against 254 ± 15 for both baselines. At 60% capacity: 171 ± 18, against 254 ± 15 for V1 and 960 ± 6
for Naive. Criticality-weighted stockout-days and fill rate were also better than both baselines in every setting and
seed, so the gain on vital supplies did not come at the cost of overall service.

**Where the gain over V1 comes from.** At 100% capacity every policy's shipment fits, so priority order cannot
matter: Naive and V1 give identical results there. The full system still avoids 155 vital stockout-days more than V1
in that setting, so that gain comes from *how much* it ships, not *what goes first*:

- it forecasts with the 7-day moving average, which follows the October-December rise in the synthetic demand,
  while V1 uses the all-history average (as `GET /priorities` does), which lags it;
- it adds safety stock and the weather delay buffer; V1 has neither;
- it uses more of the available space (89.0% vs 83.7% capacity use at 100% capacity, no extra noise).

V1 already protects vital supplies first: its vital stockout-days do not change as capacity drops (254 ± 15 at 100%,
80% and 60%). Its remaining vital stockouts come from its quantities, not its order. As capacity tightens and
noise grows, the full system's lead over V1 narrows: 83 ± 4 fewer at 60% capacity with no extra noise, 12 ± 8 at 60%
with 30% extra noise. In that tightest setting its vital fill rate (91.3%) is about the same as V1's (91.6%). It
still has fewer vital stockout-days and a better weighted score in every seed.

**Naive.** Ignoring criticality is what hurts Naive. Its vital stockout-days roughly double at 80% capacity (505 ± 14)
and nearly quadruple at 60% (960 ± 6), while V1 and the full system stay flat or rise slightly.

**Stockout-risk model: no measurable benefit.** Switching the classifier off (alpha = 0) changed vital stockout-days
by about 1 or less on average in every setting, with no consistent direction. On the weighted score it was consistently better in
2 settings and consistently worse in 3, and it lowered fill rate slightly (by 0.2 percentage points or less) in 7 of
the 9 settings. **This evaluation gives no evidence that the stockout-risk model improves the shipment plan.** That
fits the known limitation that its label is derived from the same stock / usage / lead-time rule the optimizer
already applies directly (formulation doc, section 12). It should not be presented as a source of the improvement.

**Weather buffer: helps, under the assumed delay model.** Removing it raised vital stockout-days in every seed of
every setting, by 13-42. It also improved the weighted score in 7 settings (mixed in the other 2). Because
the delay model is an assumption, not fitted to data (see below), this shows the buffer works *if* bad weather causes
delays roughly as assumed. It does not show how large the effect would be on real routes.

**Claims this evaluation supports**, on synthetic data:

1. The full system had fewer vital stockout-days than the naive and V1 policies in every tested setting.
2. Most of the advantage over V1 comes from forecasting recent demand and holding safety and delay buffers, not
   from prioritization.
3. The stockout-risk classifier did not measurably improve outcomes.
4. The weather buffer reduced vital stockouts, given the assumed relationship between weather and delays.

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

## Assumptions and limitations

- **Synthetic demand.** Usage comes from the project's generator: a seasonal curve, a weekday effect, ~2% demand
  spikes and ~10% noise. Real demand may have trends, outbreaks or reporting gaps that this does not. The 90 held-out
  days are October-December, when the generator's demand is rising, which favours any forecast that tracks recent
  usage over a long-run average.
- **Delays are assumed, not learned.** The synthetic shipments arrive 0.75 days late on average with no link to
  weather, so there is no data to fit a weather-to-delay relationship. The simulation assumes the chance and size of
  a delay rise with the transport-risk level on the departure day (`DELAY_MODEL` in `simulation/scenarios.py`:
  low 10% / 1-2 days, moderate 35% / 1-4, high 60% / 2-6, unknown 20% / 1-3). Only the full system sees the weather,
  so **any benefit from the weather buffer depends on this assumption**; the "no weather buffer" ablation shows how
  much of the result it accounts for.
- **The stockout-risk label comes from a rule.** The classifier learns the V1 buffer rule (stock runs out before
  resupply), trained on synthetic stock levels swept around each item's break-even point, as in production
  (`risk/dataset.py`). It does not learn from observed stockouts, so it carries little information beyond the
  forecast and stock the optimizer already uses.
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
