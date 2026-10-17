
"""CRUD endpoints for medical supplies."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import MedicalProduct
from app.schemas import SupplyCreate, SupplyResponse, SupplyUpdate

router = APIRouter()


@router.post("/", response_model=SupplyResponse, status_code=status.HTTP_201_CREATED)
def create_supply(
    data: SupplyCreate,
    db: Annotated[Session, Depends(get_db)],
):
    supply = MedicalProduct(**data.model_dump())
    db.add(supply)

    try:
        db.commit()
        db.refresh(supply)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Supply could not be created due to a database constraint.",
        )

    return supply


@router.get("/", response_model=list[SupplyResponse])
def list_supplies(db: Annotated[Session, Depends(get_db)]):
    statement = select(MedicalProduct).order_by(MedicalProduct.name)
    return db.scalars(statement).all()


@router.get("/{supply_id}", response_model=SupplyResponse)
def get_supply(supply_id: UUID, db: Annotated[Session, Depends(get_db)]):
    supply = db.get(MedicalProduct, supply_id)

    if supply is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supply not found.",
        )

    return supply


@router.put("/{supply_id}", response_model=SupplyResponse)
def update_supply(
    supply_id: UUID,
    data: SupplyUpdate,
    db: Annotated[Session, Depends(get_db)],
):
    supply = db.get(MedicalProduct, supply_id)

    if supply is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supply not found.",
        )

    changes = data.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at least one field to update.",
        )

    for field, value in changes.items():
        setattr(supply, field, value)

    try:
        db.commit()
        db.refresh(supply)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Supply could not be updated due to a database constraint.",
        )

    return supply


@router.delete("/{supply_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_supply(supply_id: UUID, db: Annotated[Session, Depends(get_db)]):
    supply = db.get(MedicalProduct, supply_id)

    if supply is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supply not found.",
        )

    db.delete(supply)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Supply cannot be deleted because related records depend on it.",
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)
