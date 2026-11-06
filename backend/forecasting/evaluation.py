import pandas as pd


def chronological_split(series, train_ratio=0.8):
    """Split a time series into chronological training and testing periods."""
    if not 0 < train_ratio < 1:
        raise ValueError("train_ratio must be between 0 and 1.")

    series = series.sort_values("usage_date").reset_index(drop=True)

    split_index = int(len(series) * train_ratio)

    train = series.iloc[:split_index].copy()
    test = series.iloc[split_index:].copy()

    return train, test


def calculate_metrics(actual, predicted):
    """Calculate Mean Absolute Error and Root Mean Squared Error."""
    actual = pd.Series(actual, dtype=float)
    predicted = pd.Series(predicted, dtype=float)

    if len(actual) != len(predicted):
        raise ValueError("Actual and predicted values must have equal lengths.")

    if len(actual) == 0:
        raise ValueError("Cannot calculate metrics for empty values.")

    errors = actual - predicted

    mae = errors.abs().mean()
    rmse = (errors.pow(2).mean()) ** 0.5

    return {
        "mae": float(mae),
        "rmse": float(rmse),
    }