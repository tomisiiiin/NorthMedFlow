"""
Wires optimize_shipments (SCRUM-46) to live data (SCRUM-48): real forecasts,
the stockout-risk classifier, and weather-based transport risk, per the
Inputs table in docs/optimization-formulation.md section 3.

Only facility/product pairs with both an inventory record and some usage
history are considered - the formulation doc's fallback for a pair missing
either is to exclude it and report why, which the solver already does for
a missing inventory count (stock_on_hand=None) and no-demand pairs
(daily_demand <= 0). This module's job is building the FacilityInput/
SupplyInput lists with the documented fallbacks already applied, so the
solver only ever sees validated numbers or an intentional None.

SCRUM-62 adds one exception to "no usage history -> excluded": a pair with
no usage history at all is still included, using a conservative per-illness-
category demand estimate instead of a forecast, when its product has an
illness_category with a defined fallback (ILLNESS_COLD_START_DAILY_DEMAND
below). This is the case a brand-new need falls into - a facility's first
ever patient needing a product it has never stocked before has, by
definition, no usage history to forecast from, and would otherwise vanish
from the plan entirely rather than simply being deprioritized.
"""

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Facility, Inventory, MedicalProduct, Shipment, WeatherObservation
from forecasting.baselines import moving_average_forecast
from optimization.solver import FacilityInput, SupplyInput
from risk.features import (
    CRITICALITY_RANK,
    DEFAULT_CRITICALITY_RANK,
    FEATURE_COLUMNS,
    MIN_HISTORY_DAYS,
    compute_usage_statistics,
)
from risk.dataset import load_delivery_times, load_usage_series
from forecasting.quantile import MIN_HISTORY_DAYS as QUANTILE_MIN_HISTORY_DAYS
from forecasting.quantile import TIER_QUANTILE
from optimization.solver import DEFAULT_REVIEW_PERIOD_DAYS
from risk.predictor import PredictionNotAvailable, _get_classifier, get_quantile_model
from risk.transportation_features import assess_transportation_risk, build_feature_row

DEMAND_STD_WINDOW_DAYS = 28

# Table 3 of the formulation doc: B(f) by transport-risk level, days.
DELAY_BUFFER_DAYS = {"low": 0.0, "moderate": 2.0, "high": 5.0, "unknown": 2.0}

# Cold-start demand fallback by illness category (SCRUM-62): units/day assumed for a
# facility/product pair with no usage history yet, so it still gets planned instead of
# excluded. A conservative, documented placeholder standing in for standard treatment
# dosing, not real clinical data - reported as a note whenever it's used, and replaced by
# the real forecast as soon as the facility has actual usage history for the product.
ILLNESS_COLD_START_DAILY_DEMAND = {
    "infectious": 3.0,
    "trauma": 1.0,
    "oncology": 1.0,
    "chronic": 2.0,
    "respiratory": 2.0,
}


def _forecast_demand(daily_quantities):
    """d(f,p): 7-day moving average, falling back to the all-time average."""
    if len(daily_quantities) >= 7:
        return moving_average_forecast(daily_quantities, window=7)
    return sum(daily_quantities) / len(daily_quantities)


def _demand_std(daily_quantities, notes, label):
    """sigma(f,p) fallback: std dev of daily usage, last 28 days. <14 days -> 0, flagged."""
    if len(daily_quantities) < MIN_HISTORY_DAYS:
        notes.append(
            f"{label}: fewer than {MIN_HISTORY_DAYS} days of usage history, demand_std set to 0."
        )
        return 0.0
    window = daily_quantities[-DEMAND_STD_WINDOW_DAYS:]
    return compute_usage_statistics(window)["usage_std"]


def load_facility_delivery_times(db: Session) -> dict:
    """Mean transit time (days) per facility, from its own completed shipments (any product)."""
    rows = db.execute(
        select(Shipment.facility_id, Shipment.planned_departure, Shipment.actual_arrival).where(
            Shipment.status == "delivered",
            Shipment.planned_departure.is_not(None),
            Shipment.actual_arrival.is_not(None),
        )
    ).all()

    durations = defaultdict(list)
    for facility_id, departure, arrival in rows:
        duration = (arrival - departure).total_seconds() / 86400
        if duration >= 0:
            durations[facility_id].append(duration)

    return {facility_id: sum(times) / len(times) for facility_id, times in durations.items()}


def _delay_buffer_days(db: Session, facility, notes) -> float:
    """B(f): weather delay buffer from the most recent observation for the facility's community."""
    return DELAY_BUFFER_DAYS[_transport_risk(db, facility, notes)[0]]


def _transport_risk(db: Session, facility, notes) -> tuple[str, tuple[str, ...]]:
    """(risk level, triggered weather factors) from the latest observation for the facility's community.
    The level drives B(f); both are also passed on to the explanation generator (SCRUM-49)."""
    observation = db.execute(
        select(WeatherObservation)
        .where(WeatherObservation.location == facility.community)
        .order_by(WeatherObservation.observed_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    if observation is None:
        notes.append(f"{facility.community}: no weather observation, transport risk treated as unknown.")
        return "unknown", ()

    try:
        features = build_feature_row({
            "location": observation.location,
            "observed_at": observation.observed_at,
            "temperature_c": observation.temperature_c,
            "precipitation_mm": observation.precipitation_mm,
            "wind_speed_kmh": observation.wind_speed_kmh,
        })
    except ValueError as error:
        # SCRUM-51: an implausible reading (e.g. -70 C) or a community the weather model doesn't
        # cover used to crash the whole plan with a 500. One bad weather row shouldn't stop every
        # facility's shipment from being planned - treat it like missing weather instead.
        notes.append(
            f"{facility.community}: latest weather observation could not be assessed ({error}), "
            f"transport risk treated as unknown."
        )
        return "unknown", ()
    risk = assess_transportation_risk(features)
    return risk.risk_level, risk.triggered_factors


def build_facility_inputs(db: Session, notes: list[str]) -> list[FacilityInput]:
    """FacilityInput per facility: L(f) from its own delivered shipments, falling back to the
    average over all facilities when it has none; B(f) from the latest weather for its community."""
    facilities = db.execute(select(Facility)).scalars().all()
    delivery_times = load_facility_delivery_times(db)
    fallback_lead_time = (
        sum(delivery_times.values()) / len(delivery_times) if delivery_times else 0.0
    )

    inputs = []
    for facility in facilities:
        lead_time = delivery_times.get(facility.id)
        if lead_time is None:
            notes.append(
                f"{facility.community}: no delivered shipments yet, lead_time_days set to the "
                f"average across all facilities."
            )
            lead_time = fallback_lead_time

        risk_level, risk_factors = _transport_risk(db, facility, notes)
        inputs.append(FacilityInput(
            facility=str(facility.id),
            capacity_kg=facility.weekly_shipment_capacity_kg,
            lead_time_days=lead_time,
            delay_buffer_days=DELAY_BUFFER_DAYS[risk_level],
            transport_risk_level=risk_level,
            transport_risk_factors=tuple(risk_factors),
        ))
    return inputs


def _stockout_probabilities(db: Session, pairs: list[dict]) -> dict:
    """
    Stockout probability per pair, from the same cached classifier and feature
    definition as risk/predictor.py's predict_stockout_risk - but computed as
    one batched prediction instead of one classifier call per pair.

    predict_stockout_risk also reloads the full usage/delivery/inventory
    history from the database on every call, which is fine for the single-pair
    /ml/risk endpoint but is O(pairs) redundant full-table loads here: with the
    live dataset, calling it once per pair took the plan from a few seconds to
    over two minutes. The feature values themselves are unchanged - only how
    many times the data gets fetched and how many times the classifier runs.
    """
    predictable = [p for p in pairs if p["delivery_time_days"] is not None and len(p["daily_quantities"]) >= MIN_HISTORY_DAYS]
    if not predictable:
        return {}

    import pandas as pd

    feature_rows = []
    for p in predictable:
        stats = compute_usage_statistics(p["daily_quantities"])
        feature_rows.append({
            "quantity_on_hand": p["quantity_on_hand"],
            "reorder_point": p["reorder_point"] or 0,
            "delivery_time_days": p["delivery_time_days"],
            "criticality_rank": CRITICALITY_RANK.get(p["criticality"], DEFAULT_CRITICALITY_RANK),
            "avg_usage": stats["avg_usage"],
            "usage_std": stats["usage_std"],
            "usage_trend": stats["usage_trend"],
        })

    try:
        classifier = _get_classifier(db)
    except PredictionNotAvailable:
        return {}  # every pair then falls back to "no extra risk", with a note per pair
    features_df = pd.DataFrame(feature_rows)[FEATURE_COLUMNS]
    probabilities = classifier.predict_proba(features_df)[:, 1]

    return {p["pair"]: float(prob) for p, prob in zip(predictable, probabilities)}


def _learned_safety_stock(db: Session, pairs: list[dict], horizons: dict, notes: list[str]) -> dict:
    """
    Safety stock per pair from the learned demand quantiles: the tier's quantile of demand over the
    facility's coverage period H, minus the point forecast x H. Pairs with under 28 days of history
    (or no recent use) keep the normal approximation z x sigma x sqrt(H), with a note.
    """
    eligible = []
    for p in pairs:
        horizon = horizons.get(str(p["inventory"].facility_id))
        history = p["daily_quantities"]
        if horizon is None:
            continue
        if len(history) < QUANTILE_MIN_HISTORY_DAYS or sum(history[-7:]) <= 0:
            notes.append(
                f"{p['label']}: under {QUANTILE_MIN_HISTORY_DAYS} days of usage history, safety stock uses the "
                f"normal approximation."
            )
            continue
        eligible.append((p, horizon))
    if not eligible:
        return {}

    try:
        model = get_quantile_model(db)
    except PredictionNotAvailable:
        notes.append("Learned demand quantiles unavailable (not enough usage history yet); safety stock uses "
                     "the normal approximation for every item.")
        return {}

    quantiles = model.total_demand_quantiles([
        (p["daily_quantities"], horizon, TIER_QUANTILE[p["criticality"]]) for p, horizon in eligible
    ])
    return {
        p["pair"]: max(0.0, q - _forecast_demand(p["daily_quantities"]) * horizon)
        for (p, horizon), q in zip(eligible, quantiles)
    }


def build_supply_inputs(db: Session, notes: list[str], horizons: dict | None = None) -> list[SupplyInput]:
    """
    SupplyInput per facility/product pair that has both an inventory record and usage history.
    horizons: {facility id: coverage period H in days}; when given, safety stock comes from the
    learned demand quantiles (see _learned_safety_stock), otherwise from the normal approximation.
    """
    rows = db.execute(
        select(Inventory, Facility, MedicalProduct)
        .join(Facility, Inventory.facility_id == Facility.id)
        .join(MedicalProduct, Inventory.product_id == MedicalProduct.id)
    ).all()

    usage_series = load_usage_series(db)
    delivery_times = load_delivery_times(db)

    pairs = []
    for inventory, facility, product in rows:
        pair = (inventory.facility_id, inventory.product_id)
        label = f"{product.name} at {facility.community}"
        daily_quantities = usage_series.get(pair, [])
        cold_start_demand = None

        if not daily_quantities:
            cold_start_demand = ILLNESS_COLD_START_DAILY_DEMAND.get(product.illness_category)
            if cold_start_demand is None:
                notes.append(f"{label}: no usage history, excluded.")
                continue
            notes.append(
                f"{label}: no usage history yet, used the {product.illness_category} category's standard "
                f"demand estimate of {cold_start_demand} units/day instead of excluding it."
            )

        pairs.append({
            "pair": pair,
            "inventory": inventory,
            "product": product,
            "label": label,
            "daily_quantities": daily_quantities,
            "cold_start_demand": cold_start_demand,
            "delivery_time_days": delivery_times.get(pair),
            "quantity_on_hand": inventory.quantity_on_hand,
            "reorder_point": inventory.reorder_point,
            "criticality": product.criticality,
        })

    probabilities = _stockout_probabilities(db, pairs)
    learned_safety = _learned_safety_stock(db, pairs, horizons, notes) if horizons else {}

    supplies = []
    for p in pairs:
        inventory, product = p["inventory"], p["product"]
        stockout_probability = probabilities.get(p["pair"])
        if stockout_probability is None:
            notes.append(f"{p['label']}: stockout-risk prediction unavailable, used 0.")

        cold_start_demand = p["cold_start_demand"]
        daily_demand = cold_start_demand if cold_start_demand is not None else _forecast_demand(p["daily_quantities"])
        # Cold-start items already got their own note above; _demand_std's "fewer than N
        # days of history" note would just repeat the same fact in different words.
        demand_std = 0.0 if cold_start_demand is not None else _demand_std(p["daily_quantities"], notes, p["label"])

        supplies.append(SupplyInput(
            facility=str(inventory.facility_id),
            product=str(inventory.product_id),
            criticality=product.criticality,
            daily_demand=daily_demand,
            stock_on_hand=float(inventory.quantity_on_hand),
            unit_weight_kg=product.unit_weight_kg,
            demand_std=demand_std,
            stockout_probability=stockout_probability,
            safety_stock_units=learned_safety.get(p["pair"]),
            reorder_point=(
                float(inventory.reorder_point) if inventory.reorder_point is not None else None
            ),
            illness_category=product.illness_category,
            demand_is_cold_start_estimate=cold_start_demand is not None,
        ))
    return supplies


def build_optimizer_inputs(
    db: Session, review_period_days: float = DEFAULT_REVIEW_PERIOD_DAYS
) -> tuple[list[FacilityInput], list[SupplyInput], list[str]]:
    """Everything optimize_shipments needs, built from the live database, plus a note for every
    documented fallback that was actually applied. review_period_days must match the solver's, since
    it sets each facility's coverage period H = R + L + B for the learned safety stock."""
    notes: list[str] = []
    facilities = build_facility_inputs(db, notes)
    horizons = {
        f.facility: review_period_days + f.lead_time_days + f.delay_buffer_days
        for f in facilities if f.capacity_kg is not None
    }
    supplies = build_supply_inputs(db, notes, horizons)
    return facilities, supplies, notes
