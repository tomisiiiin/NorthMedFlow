# NorthMedFlow Backend

FastAPI backend with machine learning support for demand forecasting using pandas, scikit-learn, and XGBoost, and shipment optimization using PuLP.

## Setup (First Time)

Make sure Python 3.12 is installed.

```bash
# From the project root
cd backend

# Create virtual environment
python -m venv .venv

# Activate environment (Windows)
.venv\Scripts\activate

# Mac/Linux activation
# source .venv/bin/activate

# Install project dependencies
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

A virtual environment (`.venv`) is an isolated folder holding this project's Python packages, separate from system Python. This prevents dependency conflicts between projects.

The `.venv/` folder is git-ignored and should never be committed. Each developer creates their own environment using `requirements.txt`.

## Machine Learning Environment (SCRUM-33)

The following libraries are configured for demand-forecasting experiments:

| Library | Version | Purpose |
|---|---|---|
| pandas | 2.2.3 | Data loading and processing |
| scikit-learn | 1.6.1 | Machine learning models and evaluation |
| XGBoost | 2.1.4 | Gradient boosting model comparison |
| NumPy | Installed dependency | Numerical operations |

### Dataset

The initial forecasting experiments use:

`data/synthetic_usage_records.csv`

This dataset contains 36,500 daily synthetic usage records across five facilities and twenty products for 2025.

### Run ML Environment Test

From the `backend` directory, activate the virtual environment and run:

```bash
python -m pytest app/tests/test_ml_environment.py -v
```

The test verifies that:

- The synthetic usage dataset loads successfully.
- Date columns are converted correctly.
- Linear Regression and XGBoost models can train.
- MAE and RMSE evaluation metrics are calculated successfully.

This is an environment smoke test, not a production forecasting pipeline.

## Shipment Optimization (SCRUM-46)

The solver in `optimization/solver.py` implements the formulation in `docs/optimization-formulation.md`.

| Library | Version | Purpose |
|---|---|---|
| PuLP | 2.9.0 | Builds the optimization model; includes the CBC solver, so nothing else needs installing |

PuLP is pinned to 2.9.0 because PuLP 4.x changed its variable API.

### Run the sample scenario

From the `backend` directory, with the virtual environment activated:

```bash
python -m scripts.run_sample_optimization
```

This solves the hand-checkable sample in `optimization/sample_data.py` (2 facilities, 3 products, one facility with tight capacity) and prints the plan. The expected answer is worked out in that file's docstring.

### Run the solver tests

```bash
python -m pytest app/tests/test_optimization.py -v
```

This is the first working solver on plain inputs. Connecting it to live forecasts, the stockout classifier and the transport-risk model is SCRUM-48.

## Plain-Language Explanations (SCRUM-49)

`optimization/explanations.py` turns the optimizer's plan into recommendations a coordinator can read, e.g.:

> **Ship 27 units of IV Fluid Bags to Facility A (29.7 kg).** This is not enough to fully cover the need - look for extra shipment capacity.
> - IV Fluid Bags is classed as vital, so it is protected first, before essential and non-essential supplies, when shipment space is short.
> - Only 10 units are on hand, enough for about 2.5 days at the forecast rate - less than the 10 days until the next delivery arrives.
> - The stockout-risk model estimates a high (90%) chance of running out, so in the plan a shortage of this item counts 1.9 times as much as one with no predicted risk.

Each explanation has a `status` (`urgent`, `partial`, `no_space`, `top_up`, `not_needed`, `excluded`), a `rank` (most urgent first, in the same order the solver protects needs), a one-line `recommendation`, `reasons` (criticality, inventory, demand, stockout risk, transport/weather, outcome) and `caveats` for any missing input. Every reason carries the `facts` it was built from, and the tests check that no sentence quotes a number that isn't in them. A missing input (no stockout prediction, no weather data, no stock count, no capacity) is reported as a caveat rather than guessed at.

`POST /optimize` returns these as `explanations` and `facility_summaries` alongside the allocations.

```bash
python -m scripts.run_sample_explanations      # explanations for the hand-checked sample
python -m pytest app/tests/test_explanations.py -v
```

## Policy Evaluation (SCRUM-53)

`simulation/` is a reusable harness that replays 90 held-out days of synthetic usage and compares shipment policies on
identical scenarios: Naive, V1 rule-based, and the full ML-driven system (plus ablations). Method, metrics, results
and limitations: [`docs/policy-evaluation.md`](../docs/policy-evaluation.md).

```bash
python -m scripts.evaluate_policies                # full grid (~6 min on 12 cores), rewrites the results doc + chart
python -m scripts.evaluate_policies --from-json    # rebuild the doc + chart from saved results
python -m pytest app/tests/test_simulation.py -v
```

## Dynamic Daily Data

The data moves forward one day at a time: real Environment Canada weather, synthetic usage and stock, shipment
arrivals, and the optimizer's weekly shipment. Details: [`docs/dynamic-data.md`](../docs/dynamic-data.md).

```bash
python -m scripts.advance_days --dry-run   # how many days are missing
python -m scripts.advance_days             # catch up to today (writes to the database in .env)
```

## Run the Development Server

```bash
uvicorn app.main:app --reload
```

Then visit:

- http://127.0.0.1:8000/health — health check endpoint.
- http://127.0.0.1:8000/docs — interactive FastAPI documentation.

## Run Tests

Run the complete backend test suite:

```bash
python -m pytest app/tests -v
```

Run a specific test file:

```bash
python -m pytest app/tests/test_ml_environment.py -v
```

## Folder Structure

```text
backend/
  app/
    main.py
    routers/
    models/
    tests/
  scripts/
  requirements.txt
  README.md
  .venv/          (local environment, not committed)
```

## Demand Forecasting Baselines (SCRUM-34)

### Overview

Implemented and compared three demand forecasting approaches using the synthetic historical usage dataset:

- Moving Average (7-day window)
- Linear Regression
- XGBoost

The evaluation covers 100 facility-product time series, with 365 daily records per series.

### Methodology

- Data was sorted chronologically for each facility-product combination.
- First 80% (292 days) was used for training.
- Final 20% (73 days) was reserved for testing.
- Linear Regression and XGBoost used the following features:
  - Day of week
  - Day of year
  - Month
  - Previous day's usage (lag 1)
  - Usage from seven days earlier (lag 7)
  - Previous seven-day rolling average
- The rolling average uses only previous observations.
- Evaluation used rolling one-day-ahead predictions. Actual demand from a completed test day could be used to forecast the following day.
- Performance was measured using Mean Absolute Error (MAE) and Root Mean Squared Error (RMSE).

### Results

Average metrics across the 100 facility-product series:

| Model | MAE | RMSE |
|---|---:|---:|
| Moving Average | 1.2457 | 1.9328 |
| Linear Regression | 1.3187 | 2.0853 |
| XGBoost | 1.3437 | 2.0890 |

The Moving Average baseline achieved the lowest MAE and RMSE.

### Evaluation Output

Results are saved to:

`data/forecasting_results.csv`

The output contains 300 rows:
- 100 facility-product combinations
- 3 model results per combination
- 73 test observations per combination

### Limitations

- The dataset is synthetic and does not represent actual healthcare demand.
- Only one year of historical data is available.
- Each individual model is trained on approximately 292 observations, limiting the amount of training data.
- The final 73-day test period represents only part of the annual seasonal cycle.
- Results may differ when real-world demand, stockouts, supply disruptions, and unusual events are considered.
- XGBoost has not demonstrated an improvement over the simpler baseline.

### Recommended Next Steps

1. Obtain additional historical usage data covering multiple years.
2. Compare the models against seasonal baselines.
3. Tune model parameters using chronological validation.
4. Evaluate forecasts using real operational data when available.
5. Consider incorporating weather, inventory, and transportation factors.

### Automated Tests

Seven forecasting tests cover:
- Moving Average predictions
- Insufficient historical data
- Chronological train/test splitting
- MAE and RMSE calculations
- Leakage-safe feature generation
- Linear Regression training
- XGBoost training

Test command:

`python -m pytest app/tests/test_forecasting.py -v`

Result: **7 passed**.
