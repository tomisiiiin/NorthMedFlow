from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error
from xgboost import XGBRegressor


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_FILE = PROJECT_ROOT / "data" / "synthetic_usage_records.csv"


def load_usage_data():
    df = pd.read_csv(DATA_FILE)

    df["usage_date"] = pd.to_datetime(df["usage_date"])
    df = df.sort_values("usage_date")

    return df


def prepare_features(df):
    # Use one facility and product combination.
    group = df.groupby(
        ["facility_name", "product_name"], sort=True
    ).size().index[0]

    series = df[
        (df["facility_name"] == group[0])
        & (df["product_name"] == group[1])
    ].copy()

    series = series.sort_values("usage_date")

    # Create forecasting features.
    series["day_of_week"] = series["usage_date"].dt.dayofweek
    series["day_of_year"] = series["usage_date"].dt.dayofyear
    series["month"] = series["usage_date"].dt.month

    series["lag_1"] = series["quantity_used"].shift(1)
    series["lag_7"] = series["quantity_used"].shift(7)

    series["rolling_mean_7"] = (
        series["quantity_used"].shift(1).rolling(7).mean()
    )

    series = series.dropna()

    features = [
        "day_of_week",
        "day_of_year",
        "month",
        "lag_1",
        "lag_7",
        "rolling_mean_7",
    ]

    X = series[features]
    y = series["quantity_used"]

    return X, y


def test_usage_data_loads_successfully():
    df = load_usage_data()

    assert len(df) == 36500
    assert "quantity_used" in df.columns
    assert pd.api.types.is_datetime64_any_dtype(df["usage_date"])


def test_models_train_and_return_metrics():
    df = load_usage_data()
    X, y = prepare_features(df)

    # Keep the data in chronological order.
    split_index = int(len(X) * 0.8)

    X_train = X.iloc[:split_index]
    X_test = X.iloc[split_index:]

    y_train = y.iloc[:split_index]
    y_test = y.iloc[split_index:]

    models = {
        "Linear Regression": LinearRegression(),
        "XGBoost": XGBRegressor(
            n_estimators=30,
            max_depth=3,
            learning_rate=0.1,
            objective="reg:squarederror",
            random_state=42,
            n_jobs=1,
        ),
    }

    for name, model in models.items():
        model.fit(X_train, y_train)
        predictions = model.predict(X_test)

        mae = mean_absolute_error(y_test, predictions)
        rmse = np.sqrt(mean_squared_error(y_test, predictions))

        assert len(predictions) == len(y_test)
        assert np.isfinite(mae)
        assert np.isfinite(rmse)
        assert mae >= 0
        assert rmse >= 0