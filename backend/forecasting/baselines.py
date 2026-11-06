import pandas as pd


FEATURE_COLUMNS = [
    "day_of_week",
    "day_of_year",
    "month",
    "lag_1",
    "lag_7",
    "rolling_mean_7",
]


def moving_average_forecast(history, window=7):
    """Predict demand using the average of the previous 7 days."""
    if len(history) < window:
        raise ValueError(f"At least {window} historical values are required.")

    return float(pd.Series(history[-window:]).mean())


def create_features(series):
    """Create forecasting features using only previous observations."""
    df = series.copy()

    dates = pd.to_datetime(df["usage_date"])
    df["day_of_week"] = dates.dt.dayofweek
    df["day_of_year"] = dates.dt.dayofyear
    df["month"] = dates.dt.month

    # Shift before calculating rolling features to avoid using today's demand.
    df["lag_1"] = df["quantity_used"].shift(1)
    df["lag_7"] = df["quantity_used"].shift(7)
    df["rolling_mean_7"] = (
        df["quantity_used"].shift(1).rolling(window=7).mean()
    )

    return df.dropna().reset_index(drop=True)