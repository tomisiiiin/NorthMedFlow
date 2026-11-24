"""SQLAlchemy models for NorthMedFlow's existing Supabase tables."""

import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Facility(Base):
    __tablename__ = "facilities"
    __table_args__ = (
        CheckConstraint(
            "weekly_shipment_capacity_kg IS NULL OR weekly_shipment_capacity_kg > 0",
            name="facilities_capacity_positive",
        ),
        {"schema": "public"},
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    community: Mapped[str] = mapped_column(Text, nullable=False)
    province_territory: Mapped[str] = mapped_column(Text, nullable=False)
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    # Optimization input (SCRUM-45). Synthetic until capacity_is_synthetic is
    # false. Nullable: a facility without a capacity is reported by the
    # optimizer as missing an input instead of being given a silent default.
    weekly_shipment_capacity_kg: Mapped[float | None] = mapped_column(Float)
    capacity_is_synthetic: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class MedicalProduct(Base):
    __tablename__ = "medical_products"
    __table_args__ = (
        CheckConstraint(
            "criticality IN ('vital', 'essential', 'non_essential')",
            name="medical_products_criticality_check",
        ),
        CheckConstraint(
            "illness_category IN ('infectious', 'trauma', 'oncology', 'chronic', 'respiratory') "
            "OR illness_category IS NULL",
            name="medical_products_illness_category_check",
        ),
        CheckConstraint(
            "unit_weight_kg > 0",
            name="medical_products_unit_weight_positive",
        ),
        {"schema": "public"},
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    criticality: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="essential",
        server_default=text("'essential'"),
    )
    # Which illness this product treats (SCRUM-62), separate from the VEN
    # criticality tier above. NULL for general supplies that aren't tied to
    # one illness (gloves, masks, gauze, and most of the rest of the catalog).
    illness_category: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit: Mapped[str] = mapped_column(Text, nullable=False)
    # Optimization input (SCRUM-45): shipping weight of one stocked unit.
    # Synthetic until unit_weight_is_synthetic is false.
    unit_weight_kg: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=1.0,
        server_default=text("1.0"),
    )
    unit_weight_is_synthetic: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class Inventory(Base):
    __tablename__ = "inventory"
    __table_args__ = (
    CheckConstraint(
        "quantity_on_hand >= 0", name="inventory_quantity_non_negative"
    ),
    CheckConstraint(
        "reorder_point >= 0", name="inventory_reorder_point_non_negative"
    ),
    UniqueConstraint(
        "facility_id",
        "product_id",
        name="inventory_facility_product_unique",
    ),
    Index("inventory_facility_id_idx", "facility_id"),
    Index("inventory_product_id_idx", "product_id"),
    {"schema": "public"},
)

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("public.facilities.id", ondelete="CASCADE"),
        nullable=False,
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("public.medical_products.id", ondelete="CASCADE"),
        nullable=False,
    )
    quantity_on_hand: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )
    reorder_point: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )
    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class UsageRecord(Base):
    __tablename__ = "usage_records"
    __table_args__ = (
        CheckConstraint(
            "quantity_used > 0",
            name="usage_quantity_positive",
        ),
        UniqueConstraint(
            "facility_id",
            "product_id",
            "usage_date",
            name="usage_records_facility_product_date_unique",
        ),
        Index(
            "usage_records_facility_product_date_idx",
            "facility_id",
            "product_id",
            "usage_date",
        ),
        {"schema": "public"},
    )


    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("public.facilities.id", ondelete="CASCADE"),
        nullable=False,
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("public.medical_products.id", ondelete="CASCADE"),
        nullable=False,
    )
    usage_date: Mapped[object] = mapped_column(Date, nullable=False)
    quantity_used: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class Shipment(Base):
    __tablename__ = "shipments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('planned', 'in_transit', 'delivered', 'cancelled')",
            name="shipments_status_check",
        ),
        Index("shipments_facility_id_idx", "facility_id"),
        {"schema": "public"},
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("public.facilities.id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        server_default=text("'planned'"),
    )
    planned_departure: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    expected_arrival: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    actual_arrival: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class ShipmentItem(Base):
    __tablename__ = "shipment_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="shipment_items_quantity_positive"),
        UniqueConstraint("shipment_id", "product_id", name="shipment_product_unique"),
        Index("shipment_items_shipment_id_idx", "shipment_id"),
        Index("shipment_items_product_id_idx", "product_id"),
        {"schema": "public"},
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    shipment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("public.shipments.id", ondelete="CASCADE"),
        nullable=False,
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("public.medical_products.id", ondelete="CASCADE"),
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)


class WeatherObservation(Base):
    __tablename__ = "weather_observations"
    __table_args__ = (
        CheckConstraint(
            "precipitation_mm IS NULL OR precipitation_mm >= 0",
            name="weather_precipitation_non_negative",
        ),
        CheckConstraint(
            "snowfall_cm IS NULL OR snowfall_cm >= 0",
            name="weather_snowfall_non_negative",
        ),
        CheckConstraint(
            "wind_speed_kmh IS NULL OR wind_speed_kmh >= 0",
            name="weather_wind_non_negative",
        ),
        CheckConstraint(
            "visibility_km IS NULL OR visibility_km >= 0",
            name="weather_visibility_non_negative",
        ),
        Index("weather_observations_location_time_idx", "location", "observed_at"),
        {"schema": "public"},
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    location: Mapped[str] = mapped_column(Text, nullable=False)
    observed_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    temperature_c: Mapped[float | None] = mapped_column(Float)
    precipitation_mm: Mapped[float | None] = mapped_column(Float)
    snowfall_cm: Mapped[float | None] = mapped_column(Float)
    wind_speed_kmh: Mapped[float | None] = mapped_column(Float)
    visibility_km: Mapped[float | None] = mapped_column(Float)
    weather_warning: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text, nullable=False)


class TransportCondition(Base):
    __tablename__ = "transport_conditions"
    __table_args__ = (
        CheckConstraint("delay_hours >= 0", name="transport_delay_non_negative"),
        CheckConstraint(
            "transport_mode IN ('air', 'ferry', 'road', 'other')",
            name="transport_mode_check",
        ),
        Index("transport_conditions_shipment_id_idx", "shipment_id"),
        Index("transport_conditions_observed_at_idx", "observed_at"),
        {"schema": "public"},
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    shipment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("public.shipments.id", ondelete="CASCADE"),
        nullable=False,
    )
    transport_mode: Mapped[str] = mapped_column(Text, nullable=False)
    route: Mapped[str] = mapped_column(Text, nullable=False)
    scheduled_departure: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    scheduled_arrival: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    available: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("true"),
    )
    delay_hours: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default=text("0"),
    )
    disruption_reason: Mapped[str | None] = mapped_column(Text)
    observed_at: Mapped[object] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


__all__ = [
    "Facility",
    "MedicalProduct",
    "Inventory",
    "UsageRecord",
    "Shipment",
    "ShipmentItem",
    "WeatherObservation",
    "TransportCondition",
]
