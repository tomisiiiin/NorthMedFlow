from sklearn.linear_model import LogisticRegression
from xgboost import XGBClassifier

from .features import FEATURE_COLUMNS


def train_logistic_regression(train_data):
    """Train a Logistic Regression stockout-risk classifier."""
    model = LogisticRegression(max_iter=1000)

    model.fit(
        train_data[FEATURE_COLUMNS],
        train_data["at_risk"],
    )

    return model


def train_xgboost_classifier(train_data):
    """Train an XGBoost stockout-risk classifier."""
    model = XGBClassifier(
        n_estimators=100,
        max_depth=3,
        learning_rate=0.05,
        objective="binary:logistic",
        eval_metric="logloss",
        random_state=42,
        n_jobs=1,
    )

    model.fit(
        train_data[FEATURE_COLUMNS],
        train_data["at_risk"],
    )

    return model
