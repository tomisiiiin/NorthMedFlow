# NorthMedFlow Backend

FastAPI backend with machine learning support for demand forecasting using pandas, scikit-learn, and XGBoost. OR-Tools will be added when optimization work begins.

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
