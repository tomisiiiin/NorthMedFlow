"""
Trains and evaluates the stockout-risk classifiers against the dataset
built by build_stockout_risk_dataset.py.

Run from the backend/ folder (venv activated), after running
build_stockout_risk_dataset.py at least once:
    python -m scripts.evaluate_stockout_risk
"""

from pathlib import Path

import pandas as pd

from risk.evaluation import calculate_classification_metrics, stratified_split
from risk.features import FEATURE_COLUMNS
from risk.models import train_logistic_regression, train_xgboost_classifier

DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "stockout_risk_dataset.csv"


def evaluate_stockout_risk():
    data = pd.read_csv(DATA_PATH)

    train, test = stratified_split(data, test_ratio=0.2)

    models = {
        "Logistic Regression": train_logistic_regression(train),
        "XGBoost": train_xgboost_classifier(train),
    }

    actual = test["at_risk"]
    results = []

    for name, model in models.items():
        predicted_labels = model.predict(test[FEATURE_COLUMNS])
        predicted_probabilities = model.predict_proba(test[FEATURE_COLUMNS])[:, 1]

        metrics = calculate_classification_metrics(
            actual, predicted_labels, predicted_probabilities
        )
        results.append({"model": name, **metrics})

    results_df = pd.DataFrame(results).set_index("model")

    print(f"Training rows: {len(train)}, test rows: {len(test)}")
    print(f"Test set label balance: {actual.value_counts().to_dict()}")
    print("\nModel comparison:")
    print(results_df.to_string())


if __name__ == "__main__":
    evaluate_stockout_risk()
