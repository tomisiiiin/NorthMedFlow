import pandas as pd
import pytest

from forecasting.baselines import (
    create_features,
    moving_average_forecast,
    FEATURE_COLUMNS,
)
from forecasting.evaluation import (
    chronological_split,
    calculate_metrics,
)
from forecasting.models import (
    train_linear_regression,
    train_xgboost,
)


def sample_data(days=40):
    dates = pd.date_range("2025-01-01", periods=days)

    return pd.DataFrame({
        "usage_date": dates,
        "quantity_used": [10 + (i % 5) for i in range(days)],
    })


def test_moving_average_forecast():
    result = moving_average_forecast([10, 20, 30, 40, 50, 60, 70])

    assert result == 40.0


def test_moving_average_requires_enough_history():
    with pytest.raises(ValueError):
        moving_average_forecast([10, 20, 30])


def test_chronological_split():
    data = sample_data(10)

    train, test = chronological_split(data, train_ratio=0.8)

    assert len(train) == 8
    assert len(test) == 2
    assert train["usage_date"].max() < test["usage_date"].min()


def test_calculate_metrics():
    result = calculate_metrics(
        actual=[1, 2, 3],
        predicted=[2, 2, 5],
    )

    assert result["mae"] == pytest.approx(1.0)
    assert result["rmse"] == pytest.approx((5 / 3) ** 0.5)


def test_create_features_uses_previous_observations():
    data = sample_data(15)
    featured = create_features(data)

    first = featured.iloc[0]

    assert first["lag_1"] == data.iloc[6]["quantity_used"]
    assert first["lag_7"] == data.iloc[0]["quantity_used"]

    expected_mean = data.iloc[:7]["quantity_used"].mean()
    assert first["rolling_mean_7"] == pytest.approx(expected_mean)


def test_linear_regression_training():
    featured = create_features(sample_data())
    train = featured.iloc[:25]

    model = train_linear_regression(train)
    predictions = model.predict(train[FEATURE_COLUMNS])

    assert len(predictions) == len(train)


def test_xgboost_training():
    featured = create_features(sample_data())
    train = featured.iloc[:25]

    model = train_xgboost(train)
    predictions = model.predict(train[FEATURE_COLUMNS])

    assert len(predictions) == len(train)