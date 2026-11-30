"""
Live predictions for the three ML models wired into the API (Week 8-9).

Forecasting needs no training at all - Moving Average just needs the
most recent real usage history, computed fresh on every call.

The stockout-risk classifier (XGBoost - see MODEL_CHOICE.md) can't be
retrained on every request, but training on ~9000 rows takes a fraction
of a second, so rather than ship a persisted model file that could go
stale against the live database, it's trained once per backend process
(first request that needs it) and cached in memory for the rest of the
process's life. Restarting the server (e.g. after new usage/inventory
data lands) picks up fresh data automatically.

Transportation-disruption risk (SCRUM-39/42) is a transparent rule-based
assessment, not a trained model, so there's nothing to cache - it just
reads the most recent real weather observation for the facility's
community and runs it through risk/transportation_features.py.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Facility, MedicalProduct, WeatherObservation
from forecasting.baselines import moving_average_forecast
from .dataset import build_dataset_rows, load_delivery_times, load_snapshots, load_usage_series
from .features import FEATURE_COLUMNS, MIN_HISTORY_DAYS, compute_usage_statistics, to_feature_dict, CRITICALITY_RANK, DEFAULT_CRITICALITY_RANK
from .models import train_xgboost_classifier
from .transportation_features import assess_transportation_risk, build_feature_row

_cached_classifier = None
_classifier_data_date = None

# Dynamic data (live_data/daily.py) adds a day of usage every day. Models are retrained once
# the data has moved this many days past the data they were trained on - often enough to keep
# up, without retraining on every request.
RETRAIN_AFTER_NEW_DAYS = 7


def _latest_usage_date(db: Session):
    from sqlalchemy import func

    from app.models import UsageRecord

    return db.execute(select(func.max(UsageRecord.usage_date))).scalar_one_or_none()


def _is_stale(trained_on, db: Session) -> bool:
    """True when the data has moved RETRAIN_AFTER_NEW_DAYS or more past what a model was trained on."""
    latest = _latest_usage_date(db)
    if trained_on is None or latest is None:
        return False
    return (latest - trained_on).days >= RETRAIN_AFTER_NEW_DAYS


def _get_classifier(db: Session):
    """Trains the production stockout-risk classifier on first use, then reuses it until the data moves on."""
    global _cached_classifier, _classifier_data_date
    if _cached_classifier is not None and _is_stale(_classifier_data_date, db):
        _cached_classifier = None
    if _cached_classifier is None:
        import pandas as pd

        try:
            rows = build_dataset_rows(db)
        except ValueError:
            rows = []
        train_data = pd.DataFrame(rows)
        # The outcome label needs usage AFTER each training window, so a very young database can
        # have no training rows, or only one class. Not cached, so it retries once more data lands.
        if train_data.empty or train_data["at_risk"].nunique() < 2:
            raise PredictionNotAvailable(
                "Not enough usage history yet to train the stockout-risk model."
            )
        _cached_classifier = train_xgboost_classifier(train_data)
        _classifier_data_date = _latest_usage_date(db)
    return _cached_classifier


_cached_quantile_model = None
_quantile_data_date = None


def get_quantile_model(db: Session):
    """
    The learned demand-quantile model (forecasting/quantile.py) behind the optimizer's safety
    stock, trained on every item's usage history on first use and then reused - same caching as
    the classifier. Raises PredictionNotAvailable when there isn't enough history yet.
    """
    global _cached_quantile_model, _quantile_data_date
    if _cached_quantile_model is not None and _is_stale(_quantile_data_date, db):
        _cached_quantile_model = None
    if _cached_quantile_model is None:
        from forecasting.quantile import train_quantile_model

        model = train_quantile_model(list(load_usage_series(db).values()))
        if model is None:
            raise PredictionNotAvailable("Not enough usage history yet to learn demand quantiles.")
        _cached_quantile_model = model
        _quantile_data_date = _latest_usage_date(db)
    return _cached_quantile_model


def reset_classifier_cache():
    """For tests, and for picking up fresh data without a full server restart. Resets every cached model."""
    global _cached_classifier, _cached_quantile_model, _classifier_data_date, _quantile_data_date
    _cached_classifier = None
    _cached_quantile_model = None
    _classifier_data_date = None
    _quantile_data_date = None


class PredictionNotAvailable(Exception):
    """Raised when there isn't enough data to predict for a facility/product pair."""


def _find_facility_product_names(db: Session, facility_id, product_id):
    facility = db.get(Facility, facility_id)
    product = db.get(MedicalProduct, product_id)
    if facility is None or product is None:
        raise PredictionNotAvailable("Unknown facility or product.")
    return facility, product


def predict_demand(db: Session, facility_id, product_id) -> dict:
    """Moving-average forecast of next-day usage, from real recent history."""
    _find_facility_product_names(db, facility_id, product_id)

    usage_series = load_usage_series(db)
    daily_quantities = usage_series.get((facility_id, product_id), [])

    if len(daily_quantities) < 7:
        raise PredictionNotAvailable(
            "At least 7 days of usage history are required to forecast."
        )

    predicted = moving_average_forecast(daily_quantities, window=7)

    return {
        "facility_id": str(facility_id),
        "product_id": str(product_id),
        "predicted_daily_usage": predicted,
        "model": "Moving Average (7-day)",
    }


def predict_stockout_risk(db: Session, facility_id, product_id) -> dict:
    """XGBoost stockout-risk prediction for one facility/product pair, using its current, real snapshot."""
    import pandas as pd

    facility, product = _find_facility_product_names(db, facility_id, product_id)

    snapshots = load_snapshots(db)
    snapshot = snapshots.get((facility_id, product_id))
    if snapshot is None:
        raise PredictionNotAvailable("No inventory record for this facility/product.")
    _facility_name, _product_name, quantity_on_hand, reorder_point, criticality = snapshot

    delivery_times = load_delivery_times(db)
    delivery_time_days = delivery_times.get((facility_id, product_id))
    if delivery_time_days is None:
        raise PredictionNotAvailable("No delivery-time history for this facility/product.")

    usage_series = load_usage_series(db)
    daily_quantities = usage_series.get((facility_id, product_id), [])
    if len(daily_quantities) < MIN_HISTORY_DAYS:
        raise PredictionNotAvailable(
            f"At least {MIN_HISTORY_DAYS} days of usage history are required."
        )

    stats = compute_usage_statistics(daily_quantities)
    feature_dict = {
        "quantity_on_hand": quantity_on_hand,
        "reorder_point": reorder_point,
        "delivery_time_days": delivery_time_days,
        "criticality_rank": CRITICALITY_RANK.get(criticality, DEFAULT_CRITICALITY_RANK),
        "avg_usage": stats["avg_usage"],
        "usage_std": stats["usage_std"],
        "usage_trend": stats["usage_trend"],
    }

    classifier = _get_classifier(db)
    features_df = pd.DataFrame([feature_dict])[FEATURE_COLUMNS]
    at_risk = bool(classifier.predict(features_df)[0])
    probability = float(classifier.predict_proba(features_df)[0][1])

    return {
        "facility_id": str(facility_id),
        "product_id": str(product_id),
        "at_risk": at_risk,
        "probability": probability,
        "model": "XGBoost",
    }


def predict_transportation_risk(db: Session, facility_id) -> dict:
    """Weather-based transportation-disruption-risk assessment for a facility's community, from the latest real observation."""
    facility = db.get(Facility, facility_id)
    if facility is None:
        raise PredictionNotAvailable("Unknown facility.")

    observation = db.execute(
        select(WeatherObservation)
        .where(WeatherObservation.location == facility.community)
        .order_by(WeatherObservation.observed_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    if observation is None:
        raise PredictionNotAvailable(
            f"No weather data available for {facility.community}."
        )

    try:
        features = build_feature_row({
            "location": observation.location,
            "observed_at": observation.observed_at,
            "temperature_c": observation.temperature_c,
            "precipitation_mm": observation.precipitation_mm,
            "wind_speed_kmh": observation.wind_speed_kmh,
        })
    except ValueError as error:
        # SCRUM-51: was an unhandled 500. Same 404 the frontend already handles for "no weather data".
        raise PredictionNotAvailable(
            f"The latest weather observation for {facility.community} could not be assessed: {error}"
        )
    result = assess_transportation_risk(features)

    return {
        "facility_id": str(facility_id),
        "community": facility.community,
        "observed_at": str(observation.observed_at),
        "risk_level": result.risk_level,
        "risk_score": result.risk_score,
        "triggered_factors": list(result.triggered_factors),
        "missing_fields": list(result.missing_fields),
        "data_coverage": result.data_coverage,
        "explanation": result.explanation,
    }
