"""
Tests for optimization/inputs.py (SCRUM-48): building FacilityInput/SupplyInput
from the live database, and applying the documented fallbacks from the Inputs
table in docs/optimization-formulation.md section 3 when real data is missing.
"""

from datetime import date, datetime, timedelta, timezone

import pytest

from app.models import Facility, Inventory, MedicalProduct, Shipment, ShipmentItem, UsageRecord, WeatherObservation
from optimization.inputs import build_facility_inputs, build_optimizer_inputs, build_supply_inputs
from risk.predictor import reset_classifier_cache


@pytest.fixture(autouse=True)
def _reset_classifier_cache():
    """See test_ml.py: the classifier is cached at module level across tests."""
    reset_classifier_cache()
    yield
    reset_classifier_cache()


def seed_facility(db_session, community="Iqaluit", capacity_kg=500.0):
    facility = Facility(
        name=f"{community} Health Centre",
        community=community,
        province_territory="Nunavut",
        weekly_shipment_capacity_kg=capacity_kg,
    )
    db_session.add(facility)
    db_session.flush()
    return facility


def seed_product(db_session, criticality="vital", unit_weight_kg=1.0):
    product = MedicalProduct(
        name="N95 Respirators",
        category="PPE",
        criticality=criticality,
        unit="boxes",
        unit_weight_kg=unit_weight_kg,
    )
    db_session.add(product)
    db_session.flush()
    return product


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


def seed_weather(db_session, community, **overrides):
    defaults = dict(
        location=community,
        observed_at=datetime(2026, 1, 10, tzinfo=timezone.utc),
        temperature_c=-10.0,
        precipitation_mm=1.0,
        wind_speed_kmh=20.0,
        source="ECCC",
    )
    defaults.update(overrides)
    db_session.add(WeatherObservation(**defaults))


class TestBuildSupplyInputs:
    def test_excludes_a_pair_with_no_usage_history(self, db_session):
        facility = seed_facility(db_session)
        product = seed_product(db_session)
        db_session.add(Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=100))
        db_session.commit()
        # Deliberately no UsageRecord rows.

        notes = []
        supplies = build_supply_inputs(db_session, notes)

        assert supplies == []
        assert any("no usage history, excluded" in note for note in notes)

    def test_forecast_falls_back_to_all_time_average_under_7_days(self, db_session):
        facility = seed_facility(db_session)
        product = seed_product(db_session)
        db_session.add(Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=100))
        seed_usage(db_session, facility, product, days=3, quantity_used=9)
        db_session.commit()

        supplies = build_supply_inputs(db_session, [])

        assert len(supplies) == 1
        assert supplies[0].daily_demand == 9.0

    def test_demand_std_falls_back_to_zero_under_14_days(self, db_session):
        facility = seed_facility(db_session)
        product = seed_product(db_session)
        db_session.add(Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=100))
        seed_usage(db_session, facility, product, days=10)
        db_session.commit()

        notes = []
        supplies = build_supply_inputs(db_session, notes)

        assert supplies[0].demand_std == 0.0
        assert any("fewer than 14 days" in note for note in notes)

    def test_demand_std_is_nonzero_once_14_days_of_varying_usage_exist(self, db_session):
        facility = seed_facility(db_session)
        product = seed_product(db_session)
        db_session.add(Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=100))
        start = date(2026, 1, 1)
        db_session.add_all([
            UsageRecord(
                facility_id=facility.id,
                product_id=product.id,
                usage_date=start + timedelta(days=i),
                quantity_used=5 if i % 2 == 0 else 15,
            )
            for i in range(20)
        ])
        db_session.commit()

        notes = []
        supplies = build_supply_inputs(db_session, notes)

        assert supplies[0].demand_std > 0.0
        assert not any("fewer than 14 days" in note for note in notes)

    def test_stockout_probability_is_none_and_flagged_without_delivery_history(self, db_session):
        facility = seed_facility(db_session)
        product = seed_product(db_session)
        db_session.add(Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=100))
        seed_usage(db_session, facility, product, days=20)
        db_session.commit()
        # Deliberately no delivered Shipment, so predict_stockout_risk can't run.

        notes = []
        supplies = build_supply_inputs(db_session, notes)

        assert supplies[0].stockout_probability is None
        assert any("stockout-risk prediction unavailable" in note for note in notes)

    def test_stockout_probability_is_populated_when_available(self, db_session):
        facility = seed_facility(db_session)
        product = seed_product(db_session)
        db_session.add(Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=100))
        seed_usage(db_session, facility, product, days=20, quantity_used=10)
        seed_delivered_shipment(db_session, facility, product)
        db_session.commit()

        supplies = build_supply_inputs(db_session, [])

        assert supplies[0].stockout_probability is not None
        assert 0.0 <= supplies[0].stockout_probability <= 1.0

    def test_uses_product_criticality_and_unit_weight(self, db_session):
        facility = seed_facility(db_session)
        product = seed_product(db_session, criticality="essential", unit_weight_kg=2.5)
        db_session.add(Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=100))
        seed_usage(db_session, facility, product, days=10)
        db_session.commit()

        supplies = build_supply_inputs(db_session, [])

        assert supplies[0].criticality == "essential"
        assert supplies[0].unit_weight_kg == 2.5


class TestBuildFacilityInputs:
    def test_uses_a_facilitys_own_delivery_history_for_lead_time(self, db_session):
        facility = seed_facility(db_session)
        product = seed_product(db_session)
        seed_delivered_shipment(db_session, facility, product, delivery_days=4)
        db_session.commit()

        inputs = build_facility_inputs(db_session, [])

        assert inputs[0].lead_time_days == 4.0

    def test_falls_back_to_the_average_across_facilities_with_no_shipments(self, db_session):
        with_history = seed_facility(db_session, community="Iqaluit")
        without_history = seed_facility(db_session, community="Inuvik")
        product = seed_product(db_session)
        seed_delivered_shipment(db_session, with_history, product, delivery_days=6)
        db_session.commit()

        notes = []
        inputs = build_facility_inputs(db_session, notes)
        by_facility = {i.facility: i for i in inputs}

        assert by_facility[str(without_history.id)].lead_time_days == 6.0
        assert any("no delivered shipments" in note for note in notes)

    def test_missing_capacity_is_passed_through_as_none(self, db_session):
        facility = Facility(name="Churchill Health Centre", community="Churchill", province_territory="Manitoba")
        db_session.add(facility)
        db_session.commit()

        inputs = build_facility_inputs(db_session, [])

        assert inputs[0].capacity_kg is None

    def test_delay_buffer_is_unknown_without_a_weather_observation(self, db_session):
        facility = seed_facility(db_session, community="Whitehorse")
        db_session.commit()

        notes = []
        inputs = build_facility_inputs(db_session, notes)

        assert inputs[0].delay_buffer_days == 2.0
        assert any("no weather observation" in note for note in notes)

    def test_delay_buffer_reflects_a_high_weather_risk(self, db_session):
        facility = seed_facility(db_session, community="Yellowknife")
        seed_weather(db_session, "Yellowknife", temperature_c=-35.0, precipitation_mm=15.0)
        db_session.commit()

        inputs = build_facility_inputs(db_session, [])

        assert inputs[0].delay_buffer_days == 5.0

    def test_delay_buffer_reflects_a_low_weather_risk(self, db_session):
        facility = seed_facility(db_session, community="Yellowknife")
        seed_weather(db_session, "Yellowknife", temperature_c=-5.0, precipitation_mm=1.0, wind_speed_kmh=10.0)
        db_session.commit()

        inputs = build_facility_inputs(db_session, [])

        assert inputs[0].delay_buffer_days == 0.0

    def test_transport_risk_level_and_factors_are_passed_on_for_explanations(self, db_session):
        """SCRUM-49: the explanation generator needs the weather level and its causes, not just B(f)."""
        seed_facility(db_session, community="Yellowknife")
        seed_weather(db_session, "Yellowknife", temperature_c=-35.0, precipitation_mm=15.0)
        db_session.commit()

        inputs = build_facility_inputs(db_session, [])

        assert inputs[0].transport_risk_level == "high"
        assert set(inputs[0].transport_risk_factors) == {"extreme_cold", "heavy_precipitation"}

    def test_transport_risk_level_is_unknown_without_a_weather_observation(self, db_session):
        seed_facility(db_session, community="Whitehorse")
        db_session.commit()

        inputs = build_facility_inputs(db_session, [])

        assert inputs[0].transport_risk_level == "unknown"
        assert inputs[0].transport_risk_factors == ()


def test_build_optimizer_inputs_returns_facilities_supplies_and_notes(db_session):
    facility = seed_facility(db_session)
    product = seed_product(db_session)
    db_session.add(Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=100))
    seed_usage(db_session, facility, product, days=20, quantity_used=10)
    seed_delivered_shipment(db_session, facility, product)
    db_session.commit()

    facilities, supplies, notes = build_optimizer_inputs(db_session)

    assert len(facilities) == 1
    assert len(supplies) == 1
    assert isinstance(notes, list)
