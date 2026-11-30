"""
SCRUM-51: full system integration test - the forecast and risk half.

test_full_pipeline_integration.py covers data -> optimization -> dashboard
(Tomisin's half). This file covers how the three ML outputs flow through the
system (Aditi's half): each one is checked in the same seeded database at
both ends of the chain, so a mismatch between them would show up:

    demand forecast         POST /ml/forecast        ->  the demand POST /optimize planned with
    stockout risk           POST /ml/risk            ->  the probability POST /optimize weighted by
    transport/weather risk  POST /ml/transport-risk  ->  the delay buffer and wording in POST /optimize

The dashboard's ML cards call the /ml endpoints; the Shipment View calls
/optimize. So "the same value at both ends" is what makes the two screens
agree with each other.

Also covers what happens when an input is missing or broken: each ML
endpoint should return a clean 404/422, and the plan should still be built,
with the fallback recorded in its notes and explanation caveats.
"""

from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.models import (
    Facility,
    Inventory,
    MedicalProduct,
    Shipment,
    ShipmentItem,
    UsageRecord,
    WeatherObservation,
)
from risk.predictor import reset_classifier_cache

LEAD_TIME_DAYS = 5
REVIEW_PERIOD_DAYS = 7
BUFFER_DAYS = {"low": 0, "moderate": 2, "high": 5, "unknown": 2}  # optimization/inputs.py
MISSING_ID = "00000000-0000-0000-0000-000000000000"


@pytest.fixture(autouse=True)
def _reset_classifier_cache():
    reset_classifier_cache()
    yield
    reset_classifier_cache()


# ---------------------------------------------------------------------------
# Seeding
# ---------------------------------------------------------------------------

def add_facility(db, community="Iqaluit", capacity_kg=1000.0, deliveries=True):
    facility = Facility(name=f"{community} Health Centre", community=community, province_territory="Nunavut",
                        weekly_shipment_capacity_kg=capacity_kg)
    db.add(facility)
    db.flush()
    if deliveries:
        departure = datetime(2026, 1, 1, tzinfo=timezone.utc)
        db.add(Shipment(facility_id=facility.id, status="delivered", planned_departure=departure,
                        expected_arrival=departure + timedelta(days=LEAD_TIME_DAYS),
                        actual_arrival=departure + timedelta(days=LEAD_TIME_DAYS)))
        db.flush()
    return facility


def add_product(db, name="IV Fluid Bags", criticality="vital", unit_weight_kg=1.0):
    product = MedicalProduct(name=name, category="IV Supplies", criticality=criticality, unit="units",
                             unit_weight_kg=unit_weight_kg)
    db.add(product)
    db.flush()
    return product


def add_pair(db, facility, product, usage, stock=50, delivered=True):
    """Inventory + daily usage history (+ a delivered shipment of this product, which /ml/risk needs)."""
    db.add(Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=stock, reorder_point=10))
    db.add_all([
        UsageRecord(facility_id=facility.id, product_id=product.id,
                    usage_date=date(2026, 1, 1) + timedelta(days=i), quantity_used=q)
        for i, q in enumerate(usage)
    ])
    if delivered:
        shipment = db.query(Shipment).filter_by(facility_id=facility.id).first()
        db.add(ShipmentItem(shipment_id=shipment.id, product_id=product.id, quantity=50))


def add_weather(db, community, day=1, **readings):
    db.add(WeatherObservation(location=community, observed_at=datetime(2026, 1, day, tzinfo=timezone.utc),
                              source="test", **readings))


HIGH_RISK = {"temperature_c": -35.0, "precipitation_mm": 15.0, "wind_speed_kmh": 20.0}  # cold + precipitation
MODERATE_RISK = {"temperature_c": -35.0, "precipitation_mm": 1.0, "wind_speed_kmh": 20.0}  # cold only
LOW_RISK = {"temperature_c": -5.0, "precipitation_mm": 1.0, "wind_speed_kmh": 10.0}


def steady(level=10, days=30):
    """A slightly varying series so usage_std > 0 and the classifier has something to learn from."""
    return [level + (i % 5) - 2 for i in range(days)]


def ids(facility, product):
    return {"facility_id": str(facility.id), "product_id": str(product.id)}


def optimize(client, **overrides):
    response = client.post("/optimize/", json=overrides)
    assert response.status_code == 200, response.text
    return response.json()


def allocation_for(plan, facility, product):
    return next(a for a in plan["allocations"]
                if a["facility_id"] == str(facility.id) and a["product_id"] == str(product.id))


def explanation_for(plan, facility, product):
    return next(e for e in plan["explanations"]
                if e["facility_id"] == str(facility.id) and e["product_id"] == str(product.id))


def reason(explanation, factor):
    return [r for r in explanation["reasons"] if r["factor"] == factor]


# ---------------------------------------------------------------------------
# Demand forecast
# ---------------------------------------------------------------------------

class TestForecastFlowsIntoTheOptimizer:
    def test_dashboard_forecast_is_the_demand_the_optimizer_plans_with(self, client, db_session):
        """The number on the dashboard ML card and the number behind the shipment plan must be the same."""
        facility, product = add_facility(db_session), add_product(db_session)
        add_pair(db_session, facility, product, steady())
        db_session.commit()

        forecast = client.post("/ml/forecast", json=ids(facility, product)).json()["predicted_daily_usage"]
        plan = optimize(client)
        allocation = allocation_for(plan, facility, product)
        demand_facts = reason(explanation_for(plan, facility, product), "demand")[0]["facts"]

        assert demand_facts["daily_demand"] == pytest.approx(forecast)
        assert allocation["protection_target"] == pytest.approx(forecast * allocation["coverage_days"])

    def test_forecast_follows_the_last_7_days_and_drives_a_bigger_shipment(self, client, db_session):
        """Same history except the last week: the item whose use just tripled gets forecast and shipped more."""
        facility = add_facility(db_session)
        flat, spiking = add_product(db_session, "Syringes"), add_product(db_session, "Needles")
        add_pair(db_session, facility, flat, [10] * 30, stock=50)
        add_pair(db_session, facility, spiking, [10] * 23 + [30] * 7, stock=50)
        db_session.commit()

        flat_forecast = client.post("/ml/forecast", json=ids(facility, flat)).json()["predicted_daily_usage"]
        spike_forecast = client.post("/ml/forecast", json=ids(facility, spiking)).json()["predicted_daily_usage"]
        plan = optimize(client)

        assert (flat_forecast, spike_forecast) == (10, 30)
        assert allocation_for(plan, facility, spiking)["quantity"] > allocation_for(plan, facility, flat)["quantity"]

    def test_short_history_has_no_dashboard_forecast_but_the_plan_uses_the_average(self, client, db_session):
        """Under 7 days: /ml/forecast 404s, while the optimizer falls back to the all-time average (documented)."""
        facility, product = add_facility(db_session), add_product(db_session)
        add_pair(db_session, facility, product, [4, 6, 8, 10, 12])
        db_session.commit()

        response = client.post("/ml/forecast", json=ids(facility, product))
        plan = optimize(client)

        assert response.status_code == 404
        assert "At least 7 days" in response.json()["detail"]
        demand = reason(explanation_for(plan, facility, product), "demand")[0]["facts"]["daily_demand"]
        assert demand == pytest.approx(8)

    def test_forecast_drops_when_an_item_stops_being_used(self, client, db_session):
        """
        Defect D3, fixed: a day with no usage record counts as 0 used, so the "last 7 days"
        forecast covers 7 calendar days. Was the last 7 *records* (8.71 here).
        """
        facility, product = add_facility(db_session), add_product(db_session)
        add_pair(db_session, facility, product, [10] * 20)  # used daily for 20 days, then nothing recorded
        db_session.add(UsageRecord(facility_id=facility.id, product_id=product.id,
                                   usage_date=date(2026, 3, 1), quantity_used=1))  # one use 40 days later
        db_session.commit()

        forecast = client.post("/ml/forecast", json=ids(facility, product)).json()["predicted_daily_usage"]

        assert forecast == pytest.approx(1 / 7)  # one unit over the last 7 calendar days

    def test_an_item_that_stopped_being_used_is_not_shipped(self, client, db_session):
        """Used daily, then nothing for the last 10 days of the data: forecast 0, so no shipment."""
        facility = add_facility(db_session)
        stopped, active = add_product(db_session, "Stopped"), add_product(db_session, "Active")
        add_pair(db_session, facility, stopped, [10] * 20)  # Jan 1-20
        add_pair(db_session, facility, active, [10] * 30)  # Jan 1-30: sets the data's last date
        db_session.commit()

        plan = optimize(client)

        assert client.post("/ml/forecast", json=ids(facility, stopped)).json()["predicted_daily_usage"] == 0
        stopped_item = next(e for e in plan["explanations"] if e["product_id"] == str(stopped.id))
        assert stopped_item["status"] == "not_needed"  # D8: nothing missing, so not "excluded" (needs data)
        assert "no use is forecast" in stopped_item["recommendation"]

    def test_item_with_no_usage_history_is_left_out_with_a_note(self, client, db_session):
        facility, product = add_facility(db_session), add_product(db_session)
        add_pair(db_session, facility, product, [])
        db_session.commit()

        assert client.post("/ml/forecast", json=ids(facility, product)).status_code == 404
        plan = optimize(client)
        assert plan["allocations"] == []
        assert any("no usage history, excluded" in note for note in plan["notes"])


# ---------------------------------------------------------------------------
# Stockout risk
# ---------------------------------------------------------------------------

class TestStockoutRiskFlowsIntoTheOptimizer:
    def test_dashboard_risk_is_the_probability_the_optimizer_uses_for_every_item(self, client, db_session):
        """
        /ml/risk predicts one item at a time; /optimize predicts all items in one batch
        (optimization/inputs.py). Both must give the same probability for every item.
        """
        facility = add_facility(db_session)
        products = [add_product(db_session, f"Item {i}") for i in range(4)]
        for product, stock in zip(products, [5, 60, 150, 1000]):
            add_pair(db_session, facility, product, steady(), stock=stock)
        db_session.commit()

        plan = optimize(client)

        for product in products:
            risk = client.post("/ml/risk", json=ids(facility, product)).json()
            assert allocation_for(plan, facility, product)["stockout_probability_used"] == pytest.approx(
                risk["probability"], abs=1e-6)
            risk_facts = reason(explanation_for(plan, facility, product), "stockout_risk")[0]["facts"]
            assert risk_facts["stockout_probability"] == pytest.approx(risk["probability"], abs=1e-6)

    def test_lower_stock_gives_a_higher_predicted_risk(self, client, db_session):
        facility = add_facility(db_session)
        low, high = add_product(db_session, "Low stock"), add_product(db_session, "High stock")
        add_pair(db_session, facility, low, steady(), stock=5)
        add_pair(db_session, facility, high, steady(), stock=1000)
        db_session.commit()

        low_risk = client.post("/ml/risk", json=ids(facility, low)).json()
        high_risk = client.post("/ml/risk", json=ids(facility, high)).json()

        assert low_risk["probability"] > high_risk["probability"]
        assert low_risk["at_risk"] is True and high_risk["at_risk"] is False

    def test_short_history_falls_back_to_no_extra_risk_and_says_so(self, client, db_session):
        """Under 14 days: /ml/risk 404s; the plan uses 0, notes it, and the explanation shows a caveat."""
        facility, product = add_facility(db_session), add_product(db_session)
        add_pair(db_session, facility, product, [10] * 10)
        db_session.commit()

        response = client.post("/ml/risk", json=ids(facility, product))
        plan = optimize(client)

        assert response.status_code == 404
        assert allocation_for(plan, facility, product)["stockout_probability_used"] == 0
        assert any("stockout-risk prediction unavailable" in note for note in plan["notes"])
        explanation = explanation_for(plan, facility, product)
        assert not reason(explanation, "stockout_risk")
        assert any("No stockout-risk prediction was available" in c for c in explanation["caveats"])

    def test_no_delivery_history_for_the_item_falls_back_the_same_way(self, client, db_session):
        facility, product = add_facility(db_session), add_product(db_session)
        add_pair(db_session, facility, product, steady(), delivered=False)
        db_session.commit()

        assert client.post("/ml/risk", json=ids(facility, product)).status_code == 404
        explanation = explanation_for(optimize(client), facility, product)
        assert any("No stockout-risk prediction was available" in c for c in explanation["caveats"])

    def test_turning_risk_weighting_off_still_plans_and_says_risk_was_not_used(self, client, db_session):
        facility, product = add_facility(db_session), add_product(db_session)
        add_pair(db_session, facility, product, steady(), stock=5)
        db_session.commit()

        plan = optimize(client, alpha=0)

        text = reason(explanation_for(plan, facility, product), "stockout_risk")[0]["text"]
        assert "switched off for this run" in text


# ---------------------------------------------------------------------------
# Transportation-disruption (weather) risk
# ---------------------------------------------------------------------------

def coverage(level):
    return REVIEW_PERIOD_DAYS + LEAD_TIME_DAYS + BUFFER_DAYS[level]


class TestTransportRiskFlowsIntoTheOptimizer:
    @pytest.mark.parametrize("readings, level", [(HIGH_RISK, "high"), (MODERATE_RISK, "moderate"), (LOW_RISK, "low")])
    def test_dashboard_risk_level_sets_the_plan_delay_buffer(self, client, db_session, readings, level):
        facility, product = add_facility(db_session, "Churchill"), add_product(db_session)
        add_pair(db_session, facility, product, steady())
        add_weather(db_session, "Churchill", **readings)
        db_session.commit()

        transport = client.post("/ml/transport-risk", json={"facility_id": str(facility.id)}).json()
        plan = optimize(client)

        assert transport["risk_level"] == level
        assert allocation_for(plan, facility, product)["coverage_days"] == pytest.approx(coverage(level))

    def test_high_risk_is_explained_with_its_weather_causes(self, client, db_session):
        facility, product = add_facility(db_session, "Inuvik"), add_product(db_session)
        add_pair(db_session, facility, product, steady())
        add_weather(db_session, "Inuvik", **HIGH_RISK)
        db_session.commit()

        transport = client.post("/ml/transport-risk", json={"facility_id": str(facility.id)}).json()
        plan = optimize(client)

        assert set(transport["triggered_factors"]) == {"extreme_cold", "heavy_precipitation"}
        texts = [r["text"] for r in reason(explanation_for(plan, facility, product), "transport")]
        assert any("high transport risk (extreme cold, heavy precipitation)" in t for t in texts)
        assert "Weather risk is high" in plan["facility_summaries"][0]["text"]

    def test_the_latest_observation_is_used_at_both_ends(self, client, db_session):
        """Old storm, calm today: both the dashboard and the plan must use today's reading."""
        facility, product = add_facility(db_session, "Yellowknife"), add_product(db_session)
        add_pair(db_session, facility, product, steady())
        add_weather(db_session, "Yellowknife", day=1, **HIGH_RISK)
        add_weather(db_session, "Yellowknife", day=2, **LOW_RISK)
        db_session.commit()

        transport = client.post("/ml/transport-risk", json={"facility_id": str(facility.id)}).json()
        plan = optimize(client)

        assert transport["risk_level"] == "low"
        assert transport["observed_at"].startswith("2026-01-02")
        assert allocation_for(plan, facility, product)["coverage_days"] == pytest.approx(coverage("low"))

    def test_incomplete_weather_is_unknown_at_both_ends(self, client, db_session):
        facility, product = add_facility(db_session, "Whitehorse"), add_product(db_session)
        add_pair(db_session, facility, product, steady())
        add_weather(db_session, "Whitehorse", temperature_c=None, precipitation_mm=None, wind_speed_kmh=None)
        db_session.commit()

        transport = client.post("/ml/transport-risk", json={"facility_id": str(facility.id)}).json()
        plan = optimize(client)

        assert transport["risk_level"] == "unknown"
        assert transport["data_coverage"] == 0
        assert allocation_for(plan, facility, product)["coverage_days"] == pytest.approx(coverage("unknown"))

    def test_no_weather_data_404s_on_the_dashboard_and_uses_the_caution_buffer_in_the_plan(self, client, db_session):
        facility, product = add_facility(db_session, "Iqaluit"), add_product(db_session)
        add_pair(db_session, facility, product, steady())
        db_session.commit()

        response = client.post("/ml/transport-risk", json={"facility_id": str(facility.id)})
        plan = optimize(client)

        assert response.status_code == 404
        assert allocation_for(plan, facility, product)["coverage_days"] == pytest.approx(coverage("unknown"))
        assert any("no weather observation" in note for note in plan["notes"])
        assert any("weather readings" in c for c in explanation_for(plan, facility, product)["caveats"])

    def test_implausible_weather_reading_no_longer_crashes_the_plan(self, client, db_session):
        """
        Defect found in SCRUM-51: -70 C is outside the weather model's valid range, and the
        unhandled ValueError made both endpoints return 500. Now: 404 on the dashboard, and
        the plan treats it as unknown weather and says so.
        """
        facility, product = add_facility(db_session, "Churchill"), add_product(db_session)
        add_pair(db_session, facility, product, steady())
        add_weather(db_session, "Churchill", temperature_c=-70.0, precipitation_mm=1.0)
        db_session.commit()

        response = client.post("/ml/transport-risk", json={"facility_id": str(facility.id)})
        plan = optimize(client)

        assert response.status_code == 404
        assert "could not be assessed" in response.json()["detail"]
        assert allocation_for(plan, facility, product)["coverage_days"] == pytest.approx(coverage("unknown"))
        assert any("could not be assessed" in note for note in plan["notes"])

    def test_community_outside_the_weather_model_no_longer_crashes_the_plan(self, client, db_session):
        """
        Defect found in SCRUM-51: a facility added for a new community (e.g. via POST /communities/)
        with weather data for it made both endpoints return 500, because the weather model only
        knows the five original communities.
        """
        facility, product = add_facility(db_session, "Rankin Inlet"), add_product(db_session)
        add_pair(db_session, facility, product, steady())
        add_weather(db_session, "Rankin Inlet", **LOW_RISK)
        db_session.commit()

        response = client.post("/ml/transport-risk", json={"facility_id": str(facility.id)})
        plan = optimize(client)

        assert response.status_code == 404
        assert allocation_for(plan, facility, product)["coverage_days"] == pytest.approx(coverage("unknown"))


# ---------------------------------------------------------------------------
# All three together, and API failures
# ---------------------------------------------------------------------------

class TestAllThreeMlOutputsTogether:
    def test_every_planned_item_matches_all_three_ml_endpoints(self, client, db_session):
        """Two facilities (calm vs storm), three items each: every number has to agree end to end."""
        calm, storm = add_facility(db_session, "Iqaluit"), add_facility(db_session, "Churchill")
        products = [add_product(db_session, name, tier) for name, tier in
                    [("N95 Respirators", "vital"), ("Surgical Masks", "essential"), ("Medical Tape", "non_essential")]]
        for facility in (calm, storm):
            for product, stock in zip(products, [8, 40, 300]):
                add_pair(db_session, facility, product, steady(12), stock=stock)
        add_weather(db_session, "Iqaluit", **LOW_RISK)
        add_weather(db_session, "Churchill", **HIGH_RISK)
        db_session.commit()

        plan = optimize(client)

        assert plan["status"] == "Optimal"
        assert len(plan["allocations"]) == 6
        for facility in (calm, storm):
            level = client.post("/ml/transport-risk", json={"facility_id": str(facility.id)}).json()["risk_level"]
            for product in products:
                allocation = allocation_for(plan, facility, product)
                forecast = client.post("/ml/forecast", json=ids(facility, product)).json()
                risk = client.post("/ml/risk", json=ids(facility, product)).json()
                assert allocation["protection_target"] / allocation["coverage_days"] == pytest.approx(
                    forecast["predicted_daily_usage"])
                assert allocation["stockout_probability_used"] == pytest.approx(risk["probability"], abs=1e-6)
                assert allocation["coverage_days"] == pytest.approx(coverage(level))

    def test_storm_facility_ships_more_of_the_same_item(self, client, db_session):
        """Identical stock and usage, only the weather differs: the bigger buffer must mean a bigger shipment."""
        calm, storm = add_facility(db_session, "Iqaluit"), add_facility(db_session, "Churchill")
        product = add_product(db_session)
        for facility in (calm, storm):
            add_pair(db_session, facility, product, [10] * 30, stock=20)
        add_weather(db_session, "Iqaluit", **LOW_RISK)
        add_weather(db_session, "Churchill", **HIGH_RISK)
        db_session.commit()

        plan = optimize(client)

        assert allocation_for(plan, storm, product)["quantity"] - allocation_for(plan, calm, product)["quantity"] == 50


class TestMlApiFailures:
    @pytest.mark.parametrize("path, body", [
        ("/ml/forecast", {"facility_id": "not-a-uuid", "product_id": MISSING_ID}),
        ("/ml/risk", {"facility_id": MISSING_ID}),
        ("/ml/transport-risk", {}),
    ])
    def test_malformed_requests_are_rejected_with_422(self, client, path, body):
        assert client.post(path, json=body).status_code == 422

    @pytest.mark.parametrize("path, body", [
        ("/ml/forecast", {"facility_id": MISSING_ID, "product_id": MISSING_ID}),
        ("/ml/risk", {"facility_id": MISSING_ID, "product_id": MISSING_ID}),
        ("/ml/transport-risk", {"facility_id": MISSING_ID}),
    ])
    def test_unknown_ids_are_a_404_with_a_message(self, client, db_session, path, body):
        response = client.post(path, json=body)

        assert response.status_code == 404
        assert response.json()["detail"]

    @pytest.mark.parametrize("path", ["/ml/forecast", "/ml/risk", "/ml/transport-risk", "/optimize/"])
    def test_ml_and_plan_endpoints_require_login(self, testing_session_local, path):
        def override_get_db():
            db = testing_session_local()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        try:
            with TestClient(app) as anonymous:
                response = anonymous.post(path, json={"facility_id": MISSING_ID, "product_id": MISSING_ID})
        finally:
            app.dependency_overrides.pop(get_db, None)

        assert response.status_code == 403
