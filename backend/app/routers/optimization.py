"""POST /optimize - wires the shipment optimizer (SCRUM-46) to live data (SCRUM-48)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import OptimizeRequest, OptimizeResponse
from optimization.inputs import build_optimizer_inputs
from optimization.solver import OptimizationInputError, SolverSettings, optimize_shipments

router = APIRouter()


@router.post("/", response_model=OptimizeResponse)
def optimize(
    data: OptimizeRequest,
    db: Annotated[Session, Depends(get_db)],
):
    facilities, supplies, input_notes = build_optimizer_inputs(db)

    settings_overrides = data.model_dump(exclude_none=True)
    settings = SolverSettings(**settings_overrides)

    try:
        result = optimize_shipments(facilities, supplies, settings)
    except OptimizationInputError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error))

    return {
        "status": result.status,
        "allocations": [
            {
                "facility_id": allocation.facility,
                "product_id": allocation.product,
                "criticality": allocation.criticality,
                "quantity": allocation.quantity,
                "weight_kg": allocation.weight_kg,
                "coverage_days": allocation.coverage_days,
                "protection_target": allocation.protection_target,
                "full_target": allocation.full_target,
                "stockout_days_before": allocation.stockout_days_before,
                "stockout_days_after": allocation.stockout_days_after,
                "below_target_days_after": allocation.below_target_days_after,
                "stockout_probability_used": allocation.stockout_probability_used,
            }
            for allocation in result.allocations
        ],
        "capacity_used_kg": result.capacity_used_kg,
        "excluded": [
            {"facility_id": item["facility"], "product_id": item["product"], "reason": item["reason"]}
            for item in result.excluded
        ],
        "notes": input_notes + result.notes,
    }
