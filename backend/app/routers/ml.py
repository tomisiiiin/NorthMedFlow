"""ML prediction endpoints (Week 8-9) - see backend/risk/predictor.py for the actual logic."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import (
    ForecastResponse,
    MLPredictionRequest,
    StockoutRiskResponse,
    TransportationRiskResponse,
    TransportRiskRequest,
)
from risk.predictor import (
    PredictionNotAvailable,
    predict_demand,
    predict_stockout_risk,
    predict_transportation_risk,
)

router = APIRouter()


@router.post("/forecast", response_model=ForecastResponse)
def forecast(
    data: MLPredictionRequest,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        return predict_demand(db, data.facility_id, data.product_id)
    except PredictionNotAvailable as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error))


@router.post("/risk", response_model=StockoutRiskResponse)
def stockout_risk(
    data: MLPredictionRequest,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        return predict_stockout_risk(db, data.facility_id, data.product_id)
    except PredictionNotAvailable as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error))


@router.post("/transport-risk", response_model=TransportationRiskResponse)
def transport_risk(
    data: TransportRiskRequest,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        return predict_transportation_risk(db, data.facility_id)
    except PredictionNotAvailable as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error))
