from sklearn.linear_model import LinearRegression
from xgboost import XGBRegressor

from .baselines import FEATURE_COLUMNS


def train_linear_regression(train_data):
    """Train a Linear Regression demand forecasting model."""
    model = LinearRegression()

    model.fit(
        train_data[FEATURE_COLUMNS],
        train_data["quantity_used"],
    )

    return model


def train_xgboost(train_data):
    """Train an XGBoost demand forecasting model."""
    model = XGBRegressor(
        n_estimators=100,
        max_depth=3,
        learning_rate=0.05,
        objective="reg:squarederror",
        random_state=42,
        n_jobs=1,
    )

    model.fit(
        train_data[FEATURE_COLUMNS],
        train_data["quantity_used"],
    )

    return model