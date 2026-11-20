"""
Builds the labeled training dataset for the stockout-risk classifier from
the live database - the same inventory/criticality/delivery-time data
app/routers/priorities.py already joins, plus the full daily usage
history per facility/product (not just a current snapshot).

Pulled out of scripts/build_stockout_risk_dataset.py so both the
standalone script (writes a CSV for offline evaluation) and the live API
(trains the production classifier at startup - see risk/predictor.py) use
the exact same dataset-building logic, not two copies that could drift.

For each facility/product pair with enough usage history, slides a
28-day-stride window across the year so each pair contributes several
training rows. See risk/features.py for what each row/label means.

Important, found while first building this: the live inventory data can
have few or no real at-risk cases (every product's stock comfortably
covers usage). A classifier can't learn anything from a dataset where
every label is the same value. So alongside each pair's real, observed
quantity_on_hand, this also sweeps a handful of synthetic stock levels
around that pair's breakeven point (avg_usage * delivery_time_days) -
same real usage pattern, different hypothetical stock level - so there's
always both classes to learn from. Every row is flagged with
quantity_on_hand_is_synthetic so this is never hidden or confused with
real inventory data.
"""

import math
from collections import defaultdict
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Facility, Inventory, MedicalProduct, Shipment, ShipmentItem, UsageRecord
from .features import MIN_HISTORY_DAYS, build_feature_row, compute_usage_statistics, to_feature_dict

WINDOW_STRIDE_DAYS = 28

# Multiples of a pair's breakeven stock level to sweep, alongside the real
# observed quantity_on_hand - spans clearly at-risk (well under breakeven)
# through clearly safe (well over), so the dataset has both classes to
# actually learn from. See the module docstring for why this is necessary.
SYNTHETIC_STOCK_MULTIPLIERS = [0.3, 0.6, 0.9, 1.2, 1.8, 2.5]


def load_usage_series(db: Session):
    """
    {(facility_id, product_id): [daily usage, ...]} - one value per CALENDAR day, oldest first.

    Each pair's series runs from its first usage record to the latest usage date in the
    whole table. A day with no record counts as 0 used: usage_records can't hold 0
    (usage_quantity_positive), so a missing row is the only way "nothing used" can be
    recorded. (There is at most one row per pair per day - usage_records_facility_product_date_unique.)

    Before SCRUM-51 (defect D3) this returned one value per RECORD, so the "last 7 days"
    forecast and the risk features averaged the last 7 recorded days: an item that stopped
    being used kept its old forecast forever.
    """
    rows = db.execute(
        select(
            UsageRecord.facility_id,
            UsageRecord.product_id,
            UsageRecord.usage_date,
            UsageRecord.quantity_used,
        ).order_by(UsageRecord.facility_id, UsageRecord.product_id, UsageRecord.usage_date)
    ).all()
    if not rows:
        return defaultdict(list)

    by_day = defaultdict(dict)
    for facility_id, product_id, usage_date, quantity_used in rows:
        by_day[(facility_id, product_id)][usage_date] = quantity_used
    last_date = max(usage_date for _, _, usage_date, _ in rows)

    series = defaultdict(list)
    for pair, days in by_day.items():
        day = min(days)
        while day <= last_date:
            series[pair].append(days.get(day, 0))
            day += timedelta(days=1)
    return series


def load_delivery_times(db: Session):
    """Same logic as app/routers/priorities.py: average historical delivery
    time (days) per facility/product, from completed shipments only."""
    rows = db.execute(
        select(
            Shipment.facility_id,
            ShipmentItem.product_id,
            Shipment.planned_departure,
            Shipment.actual_arrival,
        )
        .join(ShipmentItem, Shipment.id == ShipmentItem.shipment_id)
        .where(
            Shipment.status == "delivered",
            Shipment.planned_departure.is_not(None),
            Shipment.actual_arrival.is_not(None),
        )
    ).all()

    durations = defaultdict(list)
    for facility_id, product_id, departure, arrival in rows:
        duration = (arrival - departure).total_seconds() / 86400
        if duration >= 0:
            durations[(facility_id, product_id)].append(duration)

    return {pair: sum(times) / len(times) for pair, times in durations.items()}


def load_snapshots(db: Session):
    """{(facility_id, product_id): (facility_name, product_name, quantity_on_hand, reorder_point, criticality)}"""
    rows = db.execute(
        select(Inventory, Facility, MedicalProduct)
        .join(Facility, Inventory.facility_id == Facility.id)
        .join(MedicalProduct, Inventory.product_id == MedicalProduct.id)
    ).all()

    snapshots = {}
    for inventory, facility, product in rows:
        snapshots[(inventory.facility_id, inventory.product_id)] = (
            facility.community,
            product.name,
            inventory.quantity_on_hand,
            inventory.reorder_point,
            product.criticality,
        )
    return snapshots


def build_dataset_rows(db: Session, label: str = "outcome") -> list[dict]:
    """
    Builds the full list of labeled training rows from the live database.
    Returns plain dicts (facility, product, at_risk, quantity_on_hand_is_synthetic,
    + the numeric FEATURE_COLUMNS) - the caller decides what to do with
    them (write to CSV, build a DataFrame and train a model, etc).

    label="outcome" (default, SCRUM-53 follow-up): each window is labelled by
    whether the usage that actually followed it, over the pair's delivery
    time, used up the stock - so a window needs that many days after it.
    label="rule": the original buffer_days <= 0 label, kept for comparison.
    """
    if label not in ("outcome", "rule"):
        raise ValueError(f"label must be 'outcome' or 'rule', got {label!r}")
    usage_series = load_usage_series(db)
    delivery_times = load_delivery_times(db)
    snapshots = load_snapshots(db)

    rows = []

    for pair, snapshot in snapshots.items():
        facility, product, quantity_on_hand, reorder_point, criticality = snapshot

        delivery_time_days = delivery_times.get(pair)
        if delivery_time_days is None:
            continue

        daily_quantities = usage_series.get(pair, [])
        if len(daily_quantities) < MIN_HISTORY_DAYS:
            continue

        future_days = math.ceil(delivery_time_days) if label == "outcome" else 0
        last_window_end = len(daily_quantities) - future_days
        for window_end in range(MIN_HISTORY_DAYS, last_window_end + 1, WINDOW_STRIDE_DAYS):
            window = daily_quantities[:window_end]
            future = daily_quantities[window_end:window_end + future_days] if label == "outcome" else None
            stats = compute_usage_statistics(window)
            breakeven_stock = stats["avg_usage"] * delivery_time_days

            stock_levels = [(quantity_on_hand, False)] + [
                (breakeven_stock * multiplier, True) for multiplier in SYNTHETIC_STOCK_MULTIPLIERS
            ]

            for stock_level, is_synthetic in stock_levels:
                feature_row = build_feature_row(
                    facility=facility,
                    product=product,
                    quantity_on_hand=stock_level,
                    reorder_point=reorder_point,
                    delivery_time_days=delivery_time_days,
                    criticality=criticality,
                    daily_quantities=window,
                    quantity_on_hand_is_synthetic=is_synthetic,
                    future_quantities=future,
                )
                rows.append({
                    "facility": feature_row.facility,
                    "product": feature_row.product,
                    "at_risk": feature_row.at_risk,
                    "label_source": feature_row.label_source,
                    "quantity_on_hand_is_synthetic": feature_row.quantity_on_hand_is_synthetic,
                    **to_feature_dict(feature_row),
                })

    if not rows:
        raise ValueError(
            "No training rows were generated - check that the database has "
            "usage records, inventory, and completed shipments."
        )

    return rows
