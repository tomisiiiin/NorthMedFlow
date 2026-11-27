"""Tests for POST /optimize (SCRUM-48): the live-data-wired optimization endpoint."""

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


def seed_long_history(db_session, products=4, days=120):
    """Several items with 120 days of varying usage - enough to train the demand-quantile model."""
    facility = Facility(name="Churchill Health Centre", community="Churchill", province_territory="Manitoba",
                        weekly_shipment_capacity_kg=5000.0)
    db_session.add(facility)
    db_session.flush()
    departure = datetime(2026, 1, 1, tzinfo=timezone.utc)
    shipment = Shipment(facility_id=facility.id, status="delivered", planned_departure=departure,
                        expected_arrival=departure + timedelta(days=6), actual_arrival=departure + timedelta(days=6))
    db_session.add(shipment)
    db_session.flush()

    seeded = []
    for i in range(products):
        product = MedicalProduct(name=f"Item {i}", category="PPE", criticality="vital", unit="boxes",
                                 unit_weight_kg=1.0)
        db_session.add(product)
        db_session.flush()
        db_session.add(Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=30))
        db_session.add(ShipmentItem(shipment_id=shipment.id, product_id=product.id, quantity=50))
        db_session.add_all([
            UsageRecord(facility_id=facility.id, product_id=product.id, usage_date=date(2026, 1, 1) + timedelta(days=d),
                        quantity_used=10 + (d * (i + 3)) % 9)
            for d in range(days)
        ])
        seeded.append(product)
    db_session.commit()
    return facility, seeded


class TestLearnedSafetyStock:
    def test_plan_uses_the_learned_quantile_safety_stock(self, client, db_session):
        """Full target - expected demand = the model's 95% quantile over H, minus forecast x H."""
        from forecasting.quantile import TIER_QUANTILE
        from risk.dataset import load_usage_series
        from risk.predictor import get_quantile_model

        facility, products = seed_long_history(db_session)

        body = client.post("/optimize/", json={}).json()

        model = get_quantile_model(db_session)
        series = load_usage_series(db_session)
        for allocation in body["allocations"]:
            history = series[(facility.id, uuid.UUID(allocation["product_id"]))]
            horizon = allocation["coverage_days"]
            expected = max(0.0, model.total_demand_quantile(history, horizon, TIER_QUANTILE["vital"])
                           - sum(history[-7:]) / 7 * horizon)
            assert allocation["full_target"] - allocation["protection_target"] == pytest.approx(expected, rel=1e-6)
        assert not any("normal approximation" in note for note in body["notes"])

    def test_review_period_override_changes_the_learned_horizon(self, client, db_session):
        seed_long_history(db_session)

        default = client.post("/optimize/", json={}).json()["allocations"][0]
        longer = client.post("/optimize/", json={"review_period_days": 14}).json()["allocations"][0]

        assert longer["coverage_days"] == default["coverage_days"] + 7
        assert longer["full_target"] > default["full_target"]

    def test_short_history_falls_back_to_the_normal_formula_with_a_note(self, client, db_session):
        """20 days of history (seed_scenario): under 28 days, so z x sigma x sqrt(H) is used and noted."""
        seed_scenario(db_session, quantity_on_hand=10)

        body = client.post("/optimize/", json={}).json()

        assert any("under 28 days of usage history, safety stock uses the normal approximation" in note
                   for note in body["notes"])
        allocation = body["allocations"][0]
        # Constant usage: sigma = 0, so the normal formula adds no safety stock.
        assert allocation["full_target"] == pytest.approx(allocation["protection_target"])


class TestIllnessCategoryWeighting:
    """SCRUM-62: illness-category priority weighting and the cold-start demand fallback,
    wired all the way from the database to the live /optimize/ response."""

    def _seed_two_vital_items(self, db_session, flagged_category):
        facility = Facility(
            name="Iqaluit Health Centre", community="Iqaluit", province_territory="Nunavut",
            weekly_shipment_capacity_kg=2.0,
        )
        flagged = MedicalProduct(name="Antibiotics", category="Medication", criticality="vital",
                                  unit="box", unit_weight_kg=1.0, illness_category=flagged_category)
        unflagged = MedicalProduct(name="Bandages", category="Wound Care", criticality="vital",
                                    unit="box", unit_weight_kg=1.0)
        db_session.add_all([facility, flagged, unflagged])
        db_session.flush()

        start = date(2026, 1, 1)
        for product in (flagged, unflagged):
            db_session.add(Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=0))
            db_session.add_all([
                UsageRecord(facility_id=facility.id, product_id=product.id,
                            usage_date=start + timedelta(days=i), quantity_used=1)
                for i in range(20)
            ])
        db_session.commit()
        return facility, flagged, unflagged

    def test_illness_category_from_the_database_increases_its_share_of_a_tight_shipment(self, db_session, client):
        _, flagged, unflagged = self._seed_two_vital_items(db_session, "infectious")

        body = client.post("/optimize/", json={}).json()

        by_product = {a["product_id"]: a for a in body["allocations"]}
        assert by_product[str(flagged.id)]["quantity"] > by_product[str(unflagged.id)]["quantity"]

    def test_product_with_no_usage_history_is_still_planned_when_its_illness_category_has_a_fallback(
        self, db_session, client,
    ):
        """The actual scenario SCRUM-62 exists for: a facility's first-ever need for a product
        it has never shipped before. Without the fallback this pair would simply be excluded."""
        facility = Facility(
            name="Iqaluit Health Centre", community="Iqaluit", province_territory="Nunavut",
            weekly_shipment_capacity_kg=20.0,
        )
        product = MedicalProduct(name="Chemo Tablets", category="Medication", criticality="vital",
                                  unit="bottle", unit_weight_kg=0.2, illness_category="oncology")
        db_session.add_all([facility, product])
        db_session.flush()
        db_session.add(Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=0))
        db_session.commit()

        body = client.post("/optimize/", json={}).json()

        allocations = {a["product_id"]: a for a in body["allocations"]}
        assert str(product.id) in allocations
        assert allocations[str(product.id)]["quantity"] > 0
        assert any("no usage history yet" in note and "oncology" in note for note in body["notes"])

    def test_product_with_no_usage_history_and_no_illness_category_is_still_excluded(self, db_session, client):
        """Unchanged behaviour (SCRUM-62 is additive): a general supply with no history and no
        illness category must still be excluded, not silently planned."""
        facility = Facility(
            name="Iqaluit Health Centre", community="Iqaluit", province_territory="Nunavut",
            weekly_shipment_capacity_kg=20.0,
        )
        product = MedicalProduct(name="Gauze", category="Wound Care", criticality="essential",
                                  unit="pack", unit_weight_kg=0.1)
        db_session.add_all([facility, product])
        db_session.flush()
        db_session.add(Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=0))
        db_session.commit()

        body = client.post("/optimize/", json={}).json()

        assert all(a["product_id"] != str(product.id) for a in body["allocations"])
        assert any("no usage history, excluded" in note for note in body["notes"])


class TestEquityCoverage:
    """SCRUM-63: equity_coverage is wired all the way from the database to /optimize/."""

    def _seed_facility_with_weather(self, db_session, community, capacity_kg, weather_overrides):
        facility = Facility(
            name=f"{community} Health Centre", community=community, province_territory="Nunavut",
            weekly_shipment_capacity_kg=capacity_kg,
        )
        product = MedicalProduct(name="Gauze", category="Wound Care", criticality="essential",
                                  unit="pack", unit_weight_kg=1.0)
        db_session.add_all([facility, product])
        db_session.flush()
        db_session.add(Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=0))
        start = date(2026, 1, 1)
        db_session.add_all([
            UsageRecord(facility_id=facility.id, product_id=product.id,
                        usage_date=start + timedelta(days=i), quantity_used=5)
            for i in range(20)
        ])
        db_session.add(WeatherObservation(
            location=community, observed_at=datetime(2026, 1, 10, tzinfo=timezone.utc), source="ECCC",
            **weather_overrides,
        ))
        db_session.commit()
        return facility

    def test_equity_coverage_is_present_and_compares_risk_levels(self, db_session, client):
        # Extreme cold and heavy precipitation together push Iqaluit to "high" risk.
        self._seed_facility_with_weather(
            db_session, "Iqaluit", capacity_kg=1.0,
            weather_overrides={"temperature_c": -35.0, "precipitation_mm": 15.0, "wind_speed_kmh": 10.0},
        )
        # Mild weather keeps Churchill at "low" risk, with ample capacity to fully cover it.
        self._seed_facility_with_weather(
            db_session, "Churchill", capacity_kg=1000.0,
            weather_overrides={"temperature_c": -10.0, "precipitation_mm": 1.0, "wind_speed_kmh": 20.0},
        )

        body = client.post("/optimize/", json={}).json()

        equity = body["equity_coverage"]
        assert equity["low_risk_coverage_pct"] == 100.0
        assert equity["high_risk_coverage_pct"] < equity["low_risk_coverage_pct"]
        assert equity["gap_percentage_points"] == pytest.approx(
            equity["low_risk_coverage_pct"] - equity["high_risk_coverage_pct"]
        )
        assert equity["high_risk_facility_count"] == 1
        assert equity["low_risk_facility_count"] == 1
        assert equity["note"] is None

    def test_equity_coverage_notes_insufficient_data_with_one_facility(self, db_session, client):
        seed_scenario(db_session)

        body = client.post("/optimize/", json={}).json()

        equity = body["equity_coverage"]
        assert equity["gap_percentage_points"] is None
        assert equity["note"] is not None
