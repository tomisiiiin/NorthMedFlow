"""Tests for POST /optimize/what-if (SCRUM-52): the live-data what-if disruption simulator."""

from datetime import date, datetime, timedelta, timezone

import pytest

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


class TestWhatIfEndpoint:
    def test_returns_a_baseline_and_a_simulated_plan(self, client, db_session):
        facility, product = seed_scenario(db_session)

        response = client.post(
            "/optimize/what-if",
            json={"disruptions": [{"scenario_type": "restricted_route", "facility_id": str(facility.id)}]},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["baseline"]["status"] == "Optimal"
        assert body["simulated"]["status"] == "Optimal"
        assert len(body["disruptions_applied"]) == 1

    def test_restricted_route_excludes_the_facility_in_the_simulated_plan_only(self, client, db_session):
        facility, product = seed_scenario(db_session)

        body = client.post(
            "/optimize/what-if",
            json={"disruptions": [{"scenario_type": "restricted_route", "facility_id": str(facility.id)}]},
        ).json()

        assert len(body["baseline"]["allocations"]) == 1
        assert body["simulated"]["allocations"] == []
        assert any(
            "No shipment capacity recorded" in item["reason"]
            for item in body["simulated"]["excluded"]
        )

    def test_reduced_capacity_ships_less_in_the_simulated_plan(self, client, db_session):
        facility, product = seed_scenario(db_session, capacity_kg=500.0)

        body = client.post(
            "/optimize/what-if",
            json={
                "disruptions": [
                    {"scenario_type": "reduced_capacity", "facility_id": str(facility.id), "magnitude": 80}
                ]
            },
        ).json()

        baseline_qty = body["baseline"]["allocations"][0]["quantity"]
        simulated_qty = body["simulated"]["allocations"][0]["quantity"]
        assert simulated_qty < baseline_qty

    def test_delayed_delivery_increases_coverage_days_in_the_simulated_plan(self, client, db_session):
        facility, product = seed_scenario(db_session)

        body = client.post(
            "/optimize/what-if",
            json={
                "disruptions": [
                    {"scenario_type": "delayed_delivery", "facility_id": str(facility.id), "magnitude": 4}
                ]
            },
        ).json()

        baseline_coverage = body["baseline"]["allocations"][0]["coverage_days"]
        simulated_coverage = body["simulated"]["allocations"][0]["coverage_days"]
        assert simulated_coverage == pytest.approx(baseline_coverage + 4)

    def test_severe_weather_is_reflected_in_the_simulated_explanation_text(self, client, db_session):
        facility, product = seed_scenario(db_session)

        body = client.post(
            "/optimize/what-if",
            json={"disruptions": [{"scenario_type": "severe_weather", "facility_id": str(facility.id)}]},
        ).json()

        simulated_explanation = body["simulated"]["explanations"][0]
        assert any(
            "high" in reason["text"].lower() and "transport" in reason["text"].lower()
            for reason in simulated_explanation["reasons"]
        )

    def test_compound_scenario_applies_both_disruptions(self, client, db_session):
        facility, product = seed_scenario(db_session, capacity_kg=500.0)

        body = client.post(
            "/optimize/what-if",
            json={
                "disruptions": [
                    {"scenario_type": "severe_weather", "facility_id": str(facility.id)},
                    {"scenario_type": "reduced_capacity", "facility_id": str(facility.id), "magnitude": 50},
                ]
            },
        ).json()

        assert len(body["disruptions_applied"]) == 2
        simulated_explanation = body["simulated"]["explanations"][0]
        assert any("high" in reason["text"].lower() for reason in simulated_explanation["reasons"])

    def test_422_for_an_unknown_facility(self, client, db_session):
        seed_scenario(db_session)

        response = client.post(
            "/optimize/what-if",
            json={
                "disruptions": [
                    {"scenario_type": "severe_weather", "facility_id": "00000000-0000-0000-0000-000000000000"}
                ]
            },
        )

        assert response.status_code == 422
        assert "Unknown facility" in response.json()["detail"]

    def test_422_for_reduced_capacity_missing_its_magnitude(self, client, db_session):
        facility, product = seed_scenario(db_session)

        response = client.post(
            "/optimize/what-if",
            json={"disruptions": [{"scenario_type": "reduced_capacity", "facility_id": str(facility.id)}]},
        )

        assert response.status_code == 422

    def test_422_when_no_disruptions_are_given(self, client, db_session):
        seed_scenario(db_session)

        response = client.post("/optimize/what-if", json={"disruptions": []})

        assert response.status_code == 422

    def test_requires_authentication(self, testing_session_local):
        from app.database import get_db
        from app.main import app
        from fastapi.testclient import TestClient

        def override_get_db():
            db = testing_session_local()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        try:
            with TestClient(app) as unauthenticated_client:
                response = unauthenticated_client.post("/optimize/what-if", json={"disruptions": []})
        finally:
            app.dependency_overrides.pop(get_db, None)

        assert response.status_code == 403
