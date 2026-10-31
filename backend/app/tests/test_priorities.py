from datetime import date, datetime, timedelta, timezone

from app.models import (
    Facility,
    Inventory,
    MedicalProduct,
    Shipment,
    ShipmentItem,
    UsageRecord,
)


def test_priorities_calculates_and_ranks_supply(client, db_session):
    facility = Facility(
        name="Iqaluit Health Centre",
        community="Iqaluit",
        province_territory="Nunavut",
    )

    product = MedicalProduct(
        name="Medical Gloves",
        category="PPE",
        criticality="vital",
        unit="boxes",
    )

    db_session.add_all([facility, product])
    db_session.flush()

    inventory = Inventory(
        facility_id=facility.id,
        product_id=product.id,
        quantity_on_hand=20,
        reorder_point=10,
    )

    db_session.add(inventory)

    db_session.add_all([
        UsageRecord(
            facility_id=facility.id,
            product_id=product.id,
            usage_date=date(2026, 1, 1),
            quantity_used=4,
        ),
        UsageRecord(
            facility_id=facility.id,
            product_id=product.id,
            usage_date=date(2026, 1, 2),
            quantity_used=6,
        ),
    ])

    departure = datetime(2026, 1, 1, tzinfo=timezone.utc)

    shipment = Shipment(
        facility_id=facility.id,
        status="delivered",
        planned_departure=departure,
        expected_arrival=departure + timedelta(days=6),
        actual_arrival=departure + timedelta(days=5),
    )

    db_session.add(shipment)
    db_session.flush()

    db_session.add(
        ShipmentItem(
            shipment_id=shipment.id,
            product_id=product.id,
            quantity=20,
        )
    )

    db_session.commit()

    response = client.get("/priorities/")

    assert response.status_code == 200

    results = response.json()

    assert len(results) == 1

    result = results[0]

    assert result["facility_name"] == "Iqaluit Health Centre"
    assert result["product_name"] == "Medical Gloves"
    assert result["criticality"] == "vital"

    assert result["average_daily_usage"] == 5
    assert result["delivery_time_days"] == 5
    assert result["days_remaining"] == 4
    assert result["buffer_days"] == -1
    assert result["priority_score"] == 31
    assert result["priority_rank"] == 1


def test_priorities_returns_null_score_when_history_is_missing(
    client,
    db_session,
):
    facility = Facility(
        name="Health Centre",
        community="Churchill",
        province_territory="Manitoba",
    )

    product = MedicalProduct(
        name="Bandages",
        category="Wound Care",
        criticality="essential",
        unit="packs",
    )

    db_session.add_all([facility, product])
    db_session.flush()

    db_session.add(
        Inventory(
            facility_id=facility.id,
            product_id=product.id,
            quantity_on_hand=50,
            reorder_point=10,
        )
    )

    db_session.commit()

    response = client.get("/priorities/")

    assert response.status_code == 200

    result = response.json()[0]

    assert result["average_daily_usage"] is None
    assert result["delivery_time_days"] is None
    assert result["priority_score"] is None
    assert result["priority_rank"] is None