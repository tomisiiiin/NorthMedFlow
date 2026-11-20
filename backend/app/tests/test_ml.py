import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.models import Facility, Inventory, MedicalProduct, Shipment, ShipmentItem, UsageRecord, WeatherObservation
from risk.predictor import reset_classifier_cache


@pytest.fixture(autouse=True)
def _reset_classifier_cache():
    """
    The stockout-risk classifier is cached at module level in
    risk/predictor.py (intentional - see its docstring - avoids retraining
    on every request). Each test here gets a fresh in-memory database, but
    the cache doesn't know that, so without this a classifier trained
    against one test's seeded data would silently leak into a later test
    that expects its own. Reset before AND after, so a classifier trained
    during one of these tests doesn't leak into a real request afterward
    either.
    """
    reset_classifier_cache()
    yield
    reset_classifier_cache()


def seed_facility_and_product(db_session, criticality="vital"):
    facility = Facility(
        name="Iqaluit Health Centre",
        community="Iqaluit",
        province_territory="Nunavut",
    )
    product = MedicalProduct(
        name="N95 Respirators",
        category="PPE",
        criticality=criticality,
        unit="boxes",
    )
    db_session.add_all([facility, product])
    db_session.flush()
    return facility, product


def seed_usage(db_session, facility, product, days, quantity_used=5):
    start = date(2026, 1, 1)
    db_session.add_all([
        UsageRecord(
            facility_id=facility.id,
            product_id=product.id,
            usage_date=start + timedelta(days=i),
            quantity_used=quantity_used,
        )
        for i in range(days)
    ])


def seed_delivered_shipment(db_session, facility, product, delivery_days=5):
    departure = datetime(2026, 1, 1, tzinfo=timezone.utc)
    shipment = Shipment(
        facility_id=facility.id,
        status="delivered",
        planned_departure=departure,
        expected_arrival=departure + timedelta(days=delivery_days + 1),
        actual_arrival=departure + timedelta(days=delivery_days),
    )
    db_session.add(shipment)
    db_session.flush()
    db_session.add(ShipmentItem(shipment_id=shipment.id, product_id=product.id, quantity=50))


class TestForecastEndpoint:
    def test_returns_a_prediction_from_real_usage_history(self, client, db_session):
        facility, product = seed_facility_and_product(db_session)
        seed_usage(db_session, facility, product, days=7, quantity_used=10)
        db_session.commit()

        response = client.post(
            "/ml/forecast",
            json={"facility_id": str(facility.id), "product_id": str(product.id)},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["predicted_daily_usage"] == 10.0
        assert body["model"] == "Moving Average (7-day)"

    def test_404_when_not_enough_usage_history(self, client, db_session):
        facility, product = seed_facility_and_product(db_session)
        seed_usage(db_session, facility, product, days=3)
        db_session.commit()

        response = client.post(
            "/ml/forecast",
            json={"facility_id": str(facility.id), "product_id": str(product.id)},
        )

        assert response.status_code == 404

    def test_404_for_an_unknown_facility_or_product(self, client):
        response = client.post(
            "/ml/forecast",
            json={"facility_id": str(uuid.uuid4()), "product_id": str(uuid.uuid4())},
        )

        assert response.status_code == 404


class TestStockoutRiskEndpoint:
    def test_returns_a_prediction_with_a_valid_probability(self, client, db_session):
        facility, product = seed_facility_and_product(db_session)
        seed_usage(db_session, facility, product, days=20, quantity_used=10)
        db_session.add(
            Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=200, reorder_point=50)
        )
        seed_delivered_shipment(db_session, facility, product, delivery_days=5)
        db_session.commit()

        response = client.post(
            "/ml/risk",
            json={"facility_id": str(facility.id), "product_id": str(product.id)},
        )

        assert response.status_code == 200
        body = response.json()
        assert isinstance(body["at_risk"], bool)
        assert 0.0 <= body["probability"] <= 1.0
        assert body["model"] == "XGBoost"

    def test_404_when_no_inventory_record_exists(self, client, db_session):
        facility, product = seed_facility_and_product(db_session)
        seed_usage(db_session, facility, product, days=20)
        seed_delivered_shipment(db_session, facility, product)
        db_session.commit()
        # Deliberately no Inventory row added.

        response = client.post(
            "/ml/risk",
            json={"facility_id": str(facility.id), "product_id": str(product.id)},
        )

        assert response.status_code == 404

    def test_404_when_no_delivery_time_history_exists(self, client, db_session):
        facility, product = seed_facility_and_product(db_session)
        seed_usage(db_session, facility, product, days=20)
        db_session.add(
            Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=200, reorder_point=50)
        )
        db_session.commit()
        # Deliberately no delivered Shipment added.

        response = client.post(
            "/ml/risk",
            json={"facility_id": str(facility.id), "product_id": str(product.id)},
        )

        assert response.status_code == 404

    def test_404_not_500_when_history_is_too_short_to_train_on_outcomes(self, client, db_session):
        """
        Outcome labels need usage AFTER each training window: 16 days of history with a 5-day
        delivery time leaves no window (14 + 5 > 16). That must be a clean 404, and the plan must
        still be built, falling back to "no extra risk" with a note.
        """
        facility, product = seed_facility_and_product(db_session)
        facility.weekly_shipment_capacity_kg = 500.0
        seed_usage(db_session, facility, product, days=16, quantity_used=10)
        db_session.add(
            Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=20, reorder_point=50)
        )
        seed_delivered_shipment(db_session, facility, product, delivery_days=5)
        db_session.commit()

        response = client.post(
            "/ml/risk",
            json={"facility_id": str(facility.id), "product_id": str(product.id)},
        )
        plan = client.post("/optimize/", json={})

        assert response.status_code == 404
        assert "Not enough usage history" in response.json()["detail"]
        assert plan.status_code == 200
        assert any("stockout-risk prediction unavailable" in note for note in plan.json()["notes"])


class TestTransportRiskEndpoint:
    def test_returns_a_risk_level_from_the_latest_real_observation(self, client, db_session):
        facility, _product = seed_facility_and_product(db_session)
        db_session.add_all([
            WeatherObservation(
                location="Iqaluit",
                observed_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
                temperature_c=-10.0,
                precipitation_mm=0.0,
                wind_speed_kmh=15.0,
                source="test",
            ),
            # Latest observation - this is the one that should be used.
            WeatherObservation(
                location="Iqaluit",
                observed_at=datetime(2026, 1, 2, tzinfo=timezone.utc),
                temperature_c=-35.0,
                precipitation_mm=0.0,
                wind_speed_kmh=15.0,
                source="test",
            ),
        ])
        db_session.commit()

        response = client.post("/ml/transport-risk", json={"facility_id": str(facility.id)})

        assert response.status_code == 200
        body = response.json()
        assert body["community"] == "Iqaluit"
        assert body["risk_level"] == "moderate"
        assert body["triggered_factors"] == ["extreme_cold"]

    def test_404_when_no_weather_data_for_the_community(self, client, db_session):
        facility, _product = seed_facility_and_product(db_session)
        db_session.commit()
        # Deliberately no WeatherObservation added.

        response = client.post("/ml/transport-risk", json={"facility_id": str(facility.id)})

        assert response.status_code == 404

    def test_404_for_an_unknown_facility(self, client):
        response = client.post("/ml/transport-risk", json={"facility_id": str(uuid.uuid4())})

        assert response.status_code == 404


def test_ml_routes_require_authentication(testing_session_local):
    """
    The shared `client` fixture bypasses auth for the tests above (they're
    about ML logic, not auth) - this one only overrides get_db (same as
    test_auth.py's pattern) and leaves the real get_current_admin in
    place, to confirm /ml/* is actually protected like every other
    router.
    """
    def override_get_db():
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as unauthenticated_client:
            response = unauthenticated_client.post(
                "/ml/forecast",
                json={"facility_id": str(uuid.uuid4()), "product_id": str(uuid.uuid4())},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 403
