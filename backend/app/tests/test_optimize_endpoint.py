"""Tests for POST /optimize (SCRUM-48): the live-data-wired optimization endpoint."""

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.models import Facility, Inventory, MedicalProduct, Shipment, ShipmentItem, UsageRecord
from risk.predictor import reset_classifier_cache


@pytest.fixture(autouse=True)
def _reset_classifier_cache():
    reset_classifier_cache()
    yield
    reset_classifier_cache()


def seed_scenario(db_session, capacity_kg=500.0, quantity_on_hand=10):
    facility = Facility(
        name="Iqaluit Health Centre",
        community="Iqaluit",
        province_territory="Nunavut",
        weekly_shipment_capacity_kg=capacity_kg,
    )
    product = MedicalProduct(
        name="N95 Respirators",
        category="PPE",
        criticality="vital",
        unit="boxes",
        unit_weight_kg=1.0,
    )
    db_session.add_all([facility, product])
    db_session.flush()

    db_session.add(
        Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=quantity_on_hand)
    )

    start = date(2026, 1, 1)
    db_session.add_all([
        UsageRecord(
            facility_id=facility.id,
            product_id=product.id,
            usage_date=start + timedelta(days=i),
            quantity_used=10,
        )
        for i in range(20)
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
    db_session.add(ShipmentItem(shipment_id=shipment.id, product_id=product.id, quantity=50))

    db_session.commit()
    return facility, product


class TestOptimizeEndpoint:
    def test_returns_an_allocation_plan_for_a_seeded_scenario(self, client, db_session):
        facility, product = seed_scenario(db_session, quantity_on_hand=10)

        response = client.post("/optimize/", json={})

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "Optimal"
        assert len(body["allocations"]) == 1

        allocation = body["allocations"][0]
        assert allocation["facility_id"] == str(facility.id)
        assert allocation["product_id"] == str(product.id)
        assert allocation["criticality"] == "vital"
        assert allocation["quantity"] > 0

    def test_returns_plain_language_explanations_with_real_names(self, client, db_session):
        """SCRUM-49: each allocation comes with a readable explanation built from live data."""
        seed_scenario(db_session, quantity_on_hand=10)

        body = client.post("/optimize/", json={}).json()

        assert len(body["explanations"]) == 1
        explanation = body["explanations"][0]
        assert explanation["product_name"] == "N95 Respirators"
        assert explanation["facility_name"] == "Iqaluit Health Centre"
        assert explanation["status"] == "urgent"
        assert explanation["rank"] == 1
        assert explanation["recommendation"].startswith("Ship ")
        assert "boxes of N95 Respirators to Iqaluit Health Centre" in explanation["recommendation"]
        factors = {reason["factor"] for reason in explanation["reasons"]}
        assert {"criticality", "inventory", "demand", "transport", "outcome"} <= factors
        # No weather observation was seeded, so the explanation must flag it, not invent a weather reason.
        assert any("weather readings" in caveat for caveat in explanation["caveats"])
        assert len(body["facility_summaries"]) == 1
        assert body["facility_summaries"][0]["text"].startswith("Iqaluit Health Centre:")

    def test_explains_a_facility_excluded_for_missing_capacity(self, client, db_session):
        seed_scenario(db_session, capacity_kg=None)

        body = client.post("/optimize/", json={}).json()

        assert body["facility_summaries"] == []
        assert len(body["explanations"]) == 1
        explanation = body["explanations"][0]
        assert explanation["status"] == "excluded"
        assert explanation["product_id"] is None
        assert "no weekly shipment capacity is recorded" in explanation["recommendation"]

    def test_reports_a_facility_with_no_shipment_capacity(self, client, db_session):
        seed_scenario(db_session, capacity_kg=None)

        response = client.post("/optimize/", json={})

        assert response.status_code == 200
        body = response.json()
        assert body["allocations"] == []
        assert any(
            "No shipment capacity recorded" in item["reason"] for item in body["excluded"]
        )

    def test_422_when_no_facilities_exist(self, client, db_session):
        response = client.post("/optimize/", json={})

        assert response.status_code == 422

    def test_accepts_solver_setting_overrides(self, client, db_session):
        seed_scenario(db_session, quantity_on_hand=10)

        response = client.post("/optimize/", json={"alpha": 0, "review_period_days": 10})

        assert response.status_code == 200

    def test_requires_authentication(self, testing_session_local):
        def override_get_db():
            db = testing_session_local()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        try:
            with TestClient(app) as unauthenticated_client:
                response = unauthenticated_client.post("/optimize/", json={})
        finally:
            app.dependency_overrides.pop(get_db, None)

        assert response.status_code == 403
