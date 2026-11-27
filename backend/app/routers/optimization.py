"""POST /optimize - wires the shipment optimizer (SCRUM-46) to live data (SCRUM-48)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Facility, MedicalProduct
from app.schemas import OptimizeRequest, OptimizeResponse, WhatIfRequest, WhatIfResponse
from optimization.explanations import compute_equity_coverage, explain_plan
from optimization.inputs import build_optimizer_inputs
from optimization.solver import OptimizationInputError, SolverSettings, optimize_shipments
from optimization.whatif import Disruption, WhatIfInputError, apply_disruptions

router = APIRouter()


def _display_names(db: Session):
    """Readable names for the explanation text - the solver itself only sees ids."""
    facility_names = {
        str(facility.id): facility.name for facility in db.execute(select(Facility)).scalars()
    }
    product_names, units = {}, {}
    for product in db.execute(select(MedicalProduct)).scalars():
        product_names[str(product.id)] = product.name
        units[str(product.id)] = product.unit
    return facility_names, product_names, units


def _explanation_to_dict(explanation):
    return {
        "facility_id": explanation.facility,
        "product_id": explanation.product,
        "facility_name": explanation.facility_name,
        "product_name": explanation.product_name,
        "status": explanation.status,
        "rank": explanation.rank,
        "recommendation": explanation.recommendation,
        "reasons": [
            {"factor": reason.factor, "text": reason.text, "facts": reason.facts}
            for reason in explanation.reasons
        ],
        "caveats": explanation.caveats,
    }


def _optimize_response(result, input_notes, report, facilities) -> dict:
    equity = compute_equity_coverage(result, facilities)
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
        "explanations": [_explanation_to_dict(e) for e in report.explanations],
        "facility_summaries": [
            {
                "facility_id": summary.facility,
                "facility_name": summary.facility_name,
                "text": summary.text,
                "facts": summary.facts,
            }
            for summary in report.facility_summaries
        ],
        "equity_coverage": {
            "high_risk_coverage_pct": equity.high_risk_coverage_pct,
            "low_risk_coverage_pct": equity.low_risk_coverage_pct,
            "gap_percentage_points": equity.gap_percentage_points,
            "high_risk_facility_count": equity.high_risk_facility_count,
            "low_risk_facility_count": equity.low_risk_facility_count,
            "note": equity.note,
        },
    }


@router.post("/", response_model=OptimizeResponse)
def optimize(
    data: OptimizeRequest,
    db: Annotated[Session, Depends(get_db)],
):
    settings_overrides = data.model_dump(exclude_none=True)
    settings = SolverSettings(**settings_overrides)

    facilities, supplies, input_notes = build_optimizer_inputs(db, settings.review_period_days)

    try:
        result = optimize_shipments(facilities, supplies, settings)
    except OptimizationInputError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error))

    facility_names, product_names, units = _display_names(db)
    report = explain_plan(
        result, facilities, supplies, settings,
        facility_names=facility_names, product_names=product_names, units=units,
    )

    return _optimize_response(result, input_notes, report, facilities)


@router.post("/what-if", response_model=WhatIfResponse)
def what_if(
    data: WhatIfRequest,
    db: Annotated[Session, Depends(get_db)],
):
    settings_overrides = data.model_dump(exclude={"disruptions"}, exclude_none=True)
    settings = SolverSettings(**settings_overrides)

    facilities, supplies, input_notes = build_optimizer_inputs(db, settings.review_period_days)

    disruptions = [
        Disruption(
            scenario_type=d.scenario_type,
            facility_id=str(d.facility_id),
            magnitude=d.magnitude,
        )
        for d in data.disruptions
    ]

    try:
        disrupted_facilities = apply_disruptions(facilities, disruptions)
        baseline_result = optimize_shipments(facilities, supplies, settings)
        simulated_result = optimize_shipments(disrupted_facilities, supplies, settings)
    except (OptimizationInputError, WhatIfInputError) as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error))

    facility_names, product_names, units = _display_names(db)
    baseline_report = explain_plan(
        baseline_result, facilities, supplies, settings,
        facility_names=facility_names, product_names=product_names, units=units,
    )
    simulated_report = explain_plan(
        simulated_result, disrupted_facilities, supplies, settings,
        facility_names=facility_names, product_names=product_names, units=units,
    )

    return {
        "baseline": _optimize_response(baseline_result, input_notes, baseline_report, facilities),
        "simulated": _optimize_response(simulated_result, input_notes, simulated_report, disrupted_facilities),
        "disruptions_applied": data.disruptions,
    }
