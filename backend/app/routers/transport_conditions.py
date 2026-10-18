
"""CRUD endpoints for transport conditions."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import TransportCondition
from app.schemas import (
    TransportConditionCreate,
    TransportConditionResponse,
    TransportConditionUpdate,
)

router = APIRouter()


@router.post(
    "/",
    response_model=TransportConditionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_transport_condition(
    data: TransportConditionCreate,
    db: Annotated[Session, Depends(get_db)],
):
    condition = TransportCondition(**data.model_dump())
    db.add(condition)

    try:
        db.commit()
        db.refresh(condition)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Transport condition could not be created. Check that the shipment exists and the data satisfies database constraints.",
        )

    return condition


@router.get("/", response_model=list[TransportConditionResponse])
def list_transport_conditions(
    db: Annotated[Session, Depends(get_db)],
):
    statement = select(TransportCondition).order_by(
        TransportCondition.observed_at.desc()
    )
    return db.scalars(statement).all()


@router.get("/{condition_id}", response_model=TransportConditionResponse)
def get_transport_condition(
    condition_id: UUID,
    db: Annotated[Session, Depends(get_db)],
):
    condition = db.get(TransportCondition, condition_id)

    if condition is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transport condition not found.",
        )

    return condition


@router.put("/{condition_id}", response_model=TransportConditionResponse)
def update_transport_condition(
    condition_id: UUID,
    data: TransportConditionUpdate,
    db: Annotated[Session, Depends(get_db)],
):
    condition = db.get(TransportCondition, condition_id)

    if condition is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transport condition not found.",
        )

    changes = data.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at least one field to update.",
        )

    non_nullable_fields = {
        "shipment_id",
        "transport_mode",
        "route",
        "available",
        "delay_hours",
    }

    for field, value in changes.items():
        if value is None and field in non_nullable_fields:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{field} cannot be null.",
            )
        setattr(condition, field, value)

    try:
        db.commit()
        db.refresh(condition)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Transport condition could not be updated. Check the shipment reference and database constraints.",
        )

    return condition


@router.delete(
    "/{condition_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_transport_condition(
    condition_id: UUID,
    db: Annotated[Session, Depends(get_db)],
):
    condition = db.get(TransportCondition, condition_id)

    if condition is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transport condition not found.",
        )

    db.delete(condition)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Transport condition could not be deleted.",
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)
