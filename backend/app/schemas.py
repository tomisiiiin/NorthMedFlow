
"""Pydantic schemas for NorthMedFlow API requests and responses."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from typing import Literal

class CommunityCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    community: str = Field(min_length=1, max_length=200)
    province_territory: str = Field(min_length=1, max_length=100)
    latitude: float | None = None
    longitude: float | None = None


class CommunityUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    community: str | None = Field(default=None, min_length=1, max_length=200)
    province_territory: str | None = Field(
        default=None, min_length=1, max_length=100
    )
    latitude: float | None = None
    longitude: float | None = None


class CommunityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    community: str
    province_territory: str
    latitude: float | None
    longitude: float | None
    created_at: datetime

class SupplyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=100)
    unit: str = Field(min_length=1, max_length=50)
    illness_category: Literal["infectious", "trauma", "oncology", "chronic", "respiratory"] | None = None


class SupplyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, min_length=1, max_length=100)
    unit: str | None = Field(default=None, min_length=1, max_length=50)
    illness_category: Literal["infectious", "trauma", "oncology", "chronic", "respiratory"] | None = None


class SupplyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    category: str
    unit: str
    illness_category: str | None
    created_at: datetime

class InventoryCreate(BaseModel):
    facility_id: UUID
    product_id: UUID
    quantity_on_hand: int = Field(default=0, ge=0)
    reorder_point: int = Field(default=0, ge=0)


class InventoryUpdate(BaseModel):
    facility_id: UUID | None = None
    product_id: UUID | None = None
    quantity_on_hand: int | None = Field(default=None, ge=0)
    reorder_point: int | None = Field(default=None, ge=0)


class InventoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    facility_id: UUID
    product_id: UUID
    quantity_on_hand: int
    reorder_point: int
    updated_at: datetime


class TransportConditionCreate(BaseModel):
    shipment_id: UUID
    transport_mode: Literal["air", "ferry", "road", "other"]
    route: str = Field(min_length=1, max_length=500)
    scheduled_departure: datetime | None = None
    scheduled_arrival: datetime | None = None
    available: bool = True
    delay_hours: float = Field(default=0, ge=0)
    disruption_reason: str | None = None


class TransportConditionUpdate(BaseModel):
    shipment_id: UUID | None = None
    transport_mode: Literal["air", "ferry", "road", "other"] | None = None
    route: str | None = Field(default=None, min_length=1, max_length=500)
    scheduled_departure: datetime | None = None
    scheduled_arrival: datetime | None = None
    available: bool | None = None
    delay_hours: float | None = Field(default=None, ge=0)
    disruption_reason: str | None = None


class TransportConditionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    shipment_id: UUID
    transport_mode: str
    route: str
    scheduled_departure: datetime | None
    scheduled_arrival: datetime | None
    available: bool
    delay_hours: float
    disruption_reason: str | None
    observed_at: datetime

class PriorityResponse(BaseModel):
    facility_id: UUID
    facility_name: str
    community: str

    product_id: UUID
    product_name: str
    category: str
    criticality: str

    quantity_on_hand: int
    reorder_point: int

    average_daily_usage: float | None
    delivery_time_days: float | None

    days_remaining: float | None
    buffer_days: float | None
    priority_score: float | None
    priority_rank: int | None


class LoginRequest(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class MLPredictionRequest(BaseModel):
    facility_id: UUID
    product_id: UUID


class ForecastResponse(BaseModel):
    facility_id: UUID
    product_id: UUID
    predicted_daily_usage: float
    model: str


class StockoutRiskResponse(BaseModel):
    facility_id: UUID
    product_id: UUID
    at_risk: bool
    probability: float
    model: str


class TransportRiskRequest(BaseModel):
    facility_id: UUID


class TransportationRiskResponse(BaseModel):
    facility_id: UUID
    community: str
    observed_at: str
    risk_level: Literal["low", "moderate", "high", "unknown"]
    risk_score: int
    triggered_factors: list[str]
    missing_fields: list[str]
    data_coverage: float
    explanation: str
class OptimizeRequest(BaseModel):
    review_period_days: float | None = Field(default=None, ge=0)
    alpha: float | None = Field(default=None, ge=0)
    fleet_capacity_kg: float | None = Field(default=None, ge=0)


class AllocationResponse(BaseModel):
    facility_id: UUID
    product_id: UUID
    criticality: str
    quantity: int
    weight_kg: float
    coverage_days: float
    protection_target: float
    full_target: float
    stockout_days_before: float
    stockout_days_after: float
    below_target_days_after: float
    stockout_probability_used: float


class ExcludedPairResponse(BaseModel):
    facility_id: UUID
    product_id: UUID | None
    reason: str


class ExplanationReasonResponse(BaseModel):
    factor: str
    text: str
    facts: dict


class ExplanationResponse(BaseModel):
    facility_id: UUID
    product_id: UUID | None
    facility_name: str
    product_name: str | None
    status: str
    rank: int | None
    recommendation: str
    reasons: list[ExplanationReasonResponse]
    caveats: list[str]


class FacilitySummaryResponse(BaseModel):
    facility_id: UUID
    facility_name: str
    text: str
    facts: dict


class EquityCoverageResponse(BaseModel):
    high_risk_coverage_pct: float | None
    low_risk_coverage_pct: float | None
    gap_percentage_points: float | None
    high_risk_facility_count: int
    low_risk_facility_count: int
    note: str | None


class OptimizeResponse(BaseModel):
    status: str
    allocations: list[AllocationResponse]
    capacity_used_kg: dict[str, float]
    excluded: list[ExcludedPairResponse]
    notes: list[str]
    explanations: list[ExplanationResponse]
    facility_summaries: list[FacilitySummaryResponse]
    equity_coverage: EquityCoverageResponse


class DisruptionRequest(BaseModel):
    scenario_type: Literal["severe_weather", "reduced_capacity", "delayed_delivery", "restricted_route"]
    facility_id: UUID
    # Percent reduced (0-100) for reduced_capacity, extra days for delayed_delivery; unused
    # (and ignored) for severe_weather/restricted_route, which have no magnitude to set.
    magnitude: float | None = Field(default=None, gt=0)


class WhatIfRequest(BaseModel):
    disruptions: list[DisruptionRequest] = Field(min_length=1, max_length=2)
    review_period_days: float | None = Field(default=None, ge=0)
    alpha: float | None = Field(default=None, ge=0)
    fleet_capacity_kg: float | None = Field(default=None, ge=0)


class WhatIfResponse(BaseModel):
    baseline: OptimizeResponse
    simulated: OptimizeResponse
    disruptions_applied: list[DisruptionRequest]
