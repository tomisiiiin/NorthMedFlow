
"""CRUD endpoints for NorthMedFlow communities/facilities."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Facility
from app.schemas import CommunityCreate, CommunityResponse, CommunityUpdate

router = APIRouter()


@router.post(
    "/",
    response_model=CommunityResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_community(
    data: CommunityCreate,
    db: Annotated[Session, Depends(get_db)],
):
    community = Facility(**data.model_dump())
    db.add(community)

    try:
        db.commit()
        db.refresh(community)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Community could not be created due to a database constraint.",
        )

    return community


@router.get("/", response_model=list[CommunityResponse])
def list_communities(
    db: Annotated[Session, Depends(get_db)],
):
    statement = select(Facility).order_by(Facility.community)
    return db.scalars(statement).all()


@router.get("/{community_id}", response_model=CommunityResponse)
def get_community(
    community_id: UUID,
    db: Annotated[Session, Depends(get_db)],
):
    community = db.get(Facility, community_id)

    if community is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Community not found.",
        )

    return community


@router.put("/{community_id}", response_model=CommunityResponse)
def update_community(
    community_id: UUID,
    data: CommunityUpdate,
    db: Annotated[Session, Depends(get_db)],
):
    community = db.get(Facility, community_id)

    if community is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Community not found.",
        )

    changes = data.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at least one field to update.",
        )

    for field, value in changes.items():
        setattr(community, field, value)

    try:
        db.commit()
        db.refresh(community)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Community could not be updated due to a database constraint.",
        )

    return community


@router.delete("/{community_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_community(
    community_id: UUID,
    db: Annotated[Session, Depends(get_db)],
):
    community = db.get(Facility, community_id)

    if community is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Community not found.",
        )

    db.delete(community)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Community cannot be deleted because related records prevent it.",
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)
