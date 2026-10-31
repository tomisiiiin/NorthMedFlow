"""Backend endpoint for ranking medical supplies by urgency."""

from collections import defaultdict
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Facility,
    Inventory,
    MedicalProduct,
    Shipment,
    ShipmentItem,
    UsageRecord,
)
from app.schemas import PriorityResponse
from app.scoring import PriorityInput, score_supply

router = APIRouter()


@router.get("/", response_model=list[PriorityResponse])
def list_priorities(
    db: Annotated[Session, Depends(get_db)],
):
    # Average recorded daily usage for each facility/product pair.
    usage_statement = (
        select(
            UsageRecord.facility_id,
            UsageRecord.product_id,
            func.avg(UsageRecord.quantity_used),
        )
        .group_by(
            UsageRecord.facility_id,
            UsageRecord.product_id,
        )
    )

    usage_rows = db.execute(usage_statement).all()

    usage_by_pair = {
        (facility_id, product_id): float(average_usage)
        for facility_id, product_id, average_usage in usage_rows
    }

    # Use completed shipments to calculate actual historical delivery time.
    shipment_statement = (
        select(
            Shipment.facility_id,
            ShipmentItem.product_id,
            Shipment.planned_departure,
            Shipment.actual_arrival,
        )
        .join(
            ShipmentItem,
            Shipment.id == ShipmentItem.shipment_id,
        )
        .where(
            Shipment.status == "delivered",
            Shipment.planned_departure.is_not(None),
            Shipment.actual_arrival.is_not(None),
        )
    )

    shipment_rows = db.execute(shipment_statement).all()

    delivery_times = defaultdict(list)

    for facility_id, product_id, departure, arrival in shipment_rows:
        duration = (arrival - departure).total_seconds() / 86400

        if duration >= 0:
            delivery_times[(facility_id, product_id)].append(duration)

    average_delivery_by_pair = {
        pair: sum(times) / len(times)
        for pair, times in delivery_times.items()
    }

    # Join inventory to its facility and product names.
    inventory_statement = (
        select(Inventory, Facility, MedicalProduct)
        .join(Facility, Inventory.facility_id == Facility.id)
        .join(MedicalProduct, Inventory.product_id == MedicalProduct.id)
    )

    inventory_rows = db.execute(inventory_statement).all()

    results = []

    for inventory, facility, product in inventory_rows:
        pair = (inventory.facility_id, inventory.product_id)

        average_usage = usage_by_pair.get(pair)
        delivery_time = average_delivery_by_pair.get(pair)

        days_remaining = None
        buffer_days = None
        priority_score = None

        # A score is only meaningful when both usage and delivery
        # history are available.
        if (
            average_usage is not None
            and average_usage > 0
            and delivery_time is not None
        ):
            scored = score_supply(
                PriorityInput(
                    facility=facility.community,
                    product=product.name,
                    quantity_on_hand=inventory.quantity_on_hand,
                    average_daily_usage=average_usage,
                    delivery_time_days=delivery_time,
                    criticality=product.criticality,
                )
            )

            days_remaining = scored.days_remaining
            buffer_days = scored.buffer_days
            priority_score = scored.priority_score

        results.append({
            "facility_id": facility.id,
            "facility_name": facility.name,
            "community": facility.community,
            "product_id": product.id,
            "product_name": product.name,
            "category": product.category,
            "criticality": product.criticality,
            "quantity_on_hand": inventory.quantity_on_hand,
            "reorder_point": inventory.reorder_point,
            "average_daily_usage": average_usage,
            "delivery_time_days": delivery_time,
            "days_remaining": days_remaining,
            "buffer_days": buffer_days,
            "priority_score": priority_score,
            "priority_rank": None,
        })

    # Put scored records first, highest priority score at the top.
    results.sort(
        key=lambda item: (
            item["priority_score"] is not None,
            item["priority_score"] if item["priority_score"] is not None else 0,
        ),
        reverse=True,
    )

    # Only records with a calculated score receive a rank.
    rank = 1

    for item in results:
        if item["priority_score"] is not None:
            item["priority_rank"] = rank
            rank += 1

    return results