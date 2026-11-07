import pandas as pd

from forecasting.baselines import (
    create_features,
    moving_average_forecast,
    FEATURE_COLUMNS,
)
from forecasting.evaluation import (
    calculate_metrics,
)
from forecasting.models import (
    train_linear_regression,
    train_xgboost,
)


DATA_PATH = "../data/synthetic_usage_records.csv"
RESULTS_PATH = "../data/forecasting_results.csv"


def evaluate_forecasting():
    data = pd.read_csv(DATA_PATH)
    data["usage_date"] = pd.to_datetime(data["usage_date"])

    all_results = []

    grouped = data.groupby(["facility_name", "product_name"])

    for (facility, product), series in grouped:
        series = series.sort_values("usage_date").reset_index(drop=True)

        # Reserve the final 20% of dates for testing.
        split_index = int(len(series) * 0.8)
        test_start_date = series.iloc[split_index]["usage_date"]

        # Features use only observations from previous days.
        featured = create_features(series)

        train = featured[featured["usage_date"] < test_start_date]
        test = featured[featured["usage_date"] >= test_start_date]

        if train.empty or test.empty:
            continue

        # Train both machine learning models.
        linear_model = train_linear_regression(train)
        xgb_model = train_xgboost(train)

        linear_predictions = linear_model.predict(
            test[FEATURE_COLUMNS]
        )
        xgb_predictions = xgb_model.predict(
            test[FEATURE_COLUMNS]
        )

        # Moving Average: use the previous 7 actual observations.
        moving_predictions = []

        history = series.iloc[:split_index]["quantity_used"].tolist()

        for actual in series.iloc[split_index:]["quantity_used"]:
            prediction = moving_average_forecast(history, window=7)
            moving_predictions.append(prediction)

            # Actual demand becomes available for the next day's forecast.
            history.append(actual)

        actual_values = test["quantity_used"].tolist()

        predictions = {
            "Moving Average": moving_predictions,
            "Linear Regression": linear_predictions,
            "XGBoost": xgb_predictions,
        }

        for model_name, model_predictions in predictions.items():
            metrics = calculate_metrics(
                actual_values,
                model_predictions,
            )

            all_results.append({
                "facility_name": facility,
                "product_name": product,
                "model": model_name,
                "mae": metrics["mae"],
                "rmse": metrics["rmse"],
                "test_records": len(actual_values),
            })

    results = pd.DataFrame(all_results)

    if results.empty:
        raise ValueError("No forecasting results were generated.")

    results.to_csv(RESULTS_PATH, index=False)

    print("\nForecasting evaluation completed!")
    print(f"Facility-product series evaluated: {grouped.ngroups}")
    print(f"Results saved to: {RESULTS_PATH}")

    print("\nOverall model comparison:")
    summary = (
        results.groupby("model")[["mae", "rmse"]]
        .mean()
        .sort_values("mae")
    )

    print(summary.to_string())


if __name__ == "__main__":
    evaluate_forecasting()