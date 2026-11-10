"""
Builds the labeled training dataset for the stockout-risk classifier
(Week 7) from the live database - the same inventory/criticality/delivery-
time data app/routers/priorities.py already joins, plus the full daily
usage history per facility/product (not just a current snapshot).

For each facility/product pair with enough usage history, slides a
28-day-stride window across the year so each pair contributes several
training rows (different points in the year => different usage patterns),
not just one. See backend/risk/features.py for what each row/label means.

Important, found while building this: the live inventory data currently
has NO at-risk cases at all (every product's stock comfortably covers
usage - minimum quantity_on_hand across all 99 facility/product pairs is
41 units, against usage rates of a few units/day). A classifier can't
learn anything from a dataset where every label is the same value, and
precision/recall/F1/ROC-AUC are undefined with only one class present. So
alongside each pair's real, observed quantity_on_hand, this script also
sweeps a handful of synthetic stock levels around that pair's real
breakeven point (avg_usage * delivery_time_days) - same real usage
pattern (avg_usage/usage_std/usage_trend), different hypothetical stock
level - to produce a properly balanced training set. Every row is flagged
with quantity_on_hand_is_synthetic so this is never hidden or confused
with real inventory data. The real fix for the actual demo/dashboard data
being unrealistically well-stocked is a separate, non-ML task - lowering
some synthetic inventory records to realistic levels - flagged in the
build log, not something this script should do on its own.

Run from the backend/ folder (venv activated):
    python -m scripts.build_stockout_risk_dataset
Writes data/stockout_risk_dataset.csv (gitignored, like the other
synthetic/pulled data files - regenerate locally, don't commit it).
"""

from collections import defaultdict
from pathlib import Path

import pandas as pd
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Facility, Inventory, MedicalProduct, Shipment, ShipmentItem, UsageRecord
from risk.features import (
    MIN_HISTORY_DAYS,
    build_feature_row,
    compute_usage_statistics,
    to_feature_dict,
)

WINDOW_STRIDE_DAYS = 28

# Multiples of a pair's breakeven stock level (avg_usage * delivery_time_days)
# to sweep, alongside the real observed quantity_on_hand - spans clearly
# at-risk (well under breakeven) through clearly safe (well over), so the
# dataset has both classes to actually learn from. See the module docstring
# for why this is necessary.
SYNTHETIC_STOCK_MULTIPLIERS = [0.3, 0.6, 0.9, 1.2, 1.8, 2.5]

OUTPUT_PATH = Path(__file__).resolve().parents[2] / "data" / "stockout_risk_dataset.csv"


def load_usage_series(db):
    """{(facility_id, product_id): [quantity_used, ...] sorted by date}"""
    rows = db.execute(
        select(
            UsageRecord.facility_id,
            UsageRecord.product_id,
            UsageRecord.usage_date,
            UsageRecord.quantity_used,
        ).order_by(UsageRecord.facility_id, UsageRecord.product_id, UsageRecord.usage_date)
    ).all()

    series = defaultdict(list)
    for facility_id, product_id, _usage_date, quantity_used in rows:
        series[(facility_id, product_id)].append(quantity_used)
    return series


def load_delivery_times(db):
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


def load_snapshots(db):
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


def build_dataset():
    db = SessionLocal()
    try:
        usage_series = load_usage_series(db)
        delivery_times = load_delivery_times(db)
        snapshots = load_snapshots(db)
    finally:
        db.close()

    rows = []
    skipped_no_delivery_time = 0
    skipped_insufficient_history = 0

    for pair, snapshot in snapshots.items():
        facility, product, quantity_on_hand, reorder_point, criticality = snapshot

        delivery_time_days = delivery_times.get(pair)
        if delivery_time_days is None:
            skipped_no_delivery_time += 1
            continue

        daily_quantities = usage_series.get(pair, [])
        if len(daily_quantities) < MIN_HISTORY_DAYS:
            skipped_insufficient_history += 1
            continue

        for window_end in range(MIN_HISTORY_DAYS, len(daily_quantities) + 1, WINDOW_STRIDE_DAYS):
            window = daily_quantities[:window_end]
            stats = compute_usage_statistics(window)
            breakeven_stock = stats["avg_usage"] * delivery_time_days

            # The real observed stock level, plus a sweep of hypothetical
            # ones around this window's breakeven point (see
            # SYNTHETIC_STOCK_MULTIPLIERS above for why).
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
                )
                rows.append({
                    "facility": feature_row.facility,
                    "product": feature_row.product,
                    "at_risk": feature_row.at_risk,
                    "quantity_on_hand_is_synthetic": feature_row.quantity_on_hand_is_synthetic,
                    **to_feature_dict(feature_row),
                })

    if not rows:
        raise ValueError(
            "No training rows were generated - check that the database has "
            "usage records, inventory, and completed shipments."
        )

    df = pd.DataFrame(rows)
    df.to_csv(OUTPUT_PATH, index=False)

    print(f"Built {len(df)} training rows from {len(snapshots)} facility/product pairs.")
    print(f"  Skipped (no delivery-time history): {skipped_no_delivery_time}")
    print(f"  Skipped (insufficient usage history): {skipped_insufficient_history}")
    print(f"  Label balance: {df['at_risk'].value_counts().to_dict()}")
    print(f"Saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    build_dataset()
