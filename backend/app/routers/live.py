"""
GET /live/status and POST /live/advance - dynamic daily data (see live_data/daily.py).

status:  how current the data is ("data as of"), so the frontend can show it.
advance: fills in missing days up to today - the same thing the daily scheduled job does,
         as a button for demos. Capped per request so a long catch-up doesn't time out;
         run scripts/advance_days.py for that.
"""

from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from live_data.daily import UpdateInProgress, advance_until, latest_usage_date
from live_data.weather import fetch_real_weather

router = APIRouter()

MAX_DAYS_PER_REQUEST = 14


class LiveStatusResponse(BaseModel):
    data_as_of: date | None
    today: date
    days_behind: int | None


class AdvanceRequest(BaseModel):
    max_days: int = Field(default=MAX_DAYS_PER_REQUEST, ge=1, le=MAX_DAYS_PER_REQUEST)


class DayResult(BaseModel):
    day: date
    usage_rows: int
    stockouts: int
    shipments_arrived: int
    shipments_planned: int
    weather_rows: int


class AdvanceResponse(BaseModel):
    days_added: int
    data_as_of: date | None
    days_behind: int | None
    days: list[DayResult]


def _status(db: Session) -> dict:
    latest = latest_usage_date(db)
    today = date.today()
    return {"data_as_of": latest, "today": today, "days_behind": (today - latest).days if latest else None}


@router.get("/status", response_model=LiveStatusResponse)
def live_status(db: Annotated[Session, Depends(get_db)]):
    return _status(db)


@router.post("/advance", response_model=AdvanceResponse)
def advance(data: AdvanceRequest, db: Annotated[Session, Depends(get_db)]):
    latest = latest_usage_date(db)
    if latest is None:
        return {"days_added": 0, **{k: v for k, v in _status(db).items() if k != "today"}, "days": []}
    start = latest + timedelta(days=1)
    until = min(date.today(), latest + timedelta(days=data.max_days))
    weather = fetch_real_weather(start, until) if start <= until else []
    try:
        summaries = advance_until(db, until, weather) if start <= until else []
    except UpdateInProgress as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error))
    current = _status(db)
    return {
        "days_added": len(summaries),
        "data_as_of": current["data_as_of"],
        "days_behind": current["days_behind"],
        "days": [
            {"day": s.day, "usage_rows": s.usage_rows, "stockouts": s.stockouts,
             "shipments_arrived": s.shipments_arrived, "shipments_planned": s.shipments_planned,
             "weather_rows": s.weather_rows}
            for s in summaries
        ],
    }
