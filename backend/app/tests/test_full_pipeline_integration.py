"""
SCRUM-51: full system integration test.

Every piece in this chain already has its own unit tests (rule-based
priorities, the solver, the live-data wiring in optimization/inputs.py,
the explanation generator). What none of those prove on their own is that
the SAME seeded data, read by two independently-built subsystems - the
Week 2 rule-based priority list (app/scoring.py, /priorities/) and the
Week 8 ML-driven optimizer (optimization/inputs.py + solver, /optimize/)
- actually agree on what is most urgent, and that the data-facing
endpoints the dashboard reads from (/communities/, /inventory/,
/priorities/) reflect that same seeded reality.

This file covers the data -> optimization -> dashboard half of the
pipeline (Tomisin's half of the Week 11 split). The forecast -> risk
half (how the stockout-risk classifier itself behaves) is covered in
risk/ and app/tests/test_stockout_risk_features.py - this file only
checks that its *output* is actually wired into the chain below it,
not the model's own correctness.
"""

from datetime import date, datetime, timedelta, timezone

import pytest

from app.models import Facility, Inventory, MedicalProduct, Shipment, ShipmentItem, UsageRecord
from risk.predictor import reset_classifier_cache


@pytest.fixture(autouse=True)
def _reset_classifier_cache():
    reset_classifier_cache()
    yield
    reset_classifier_cache()


def _seed_facility_with_history(db_session, *, name, community, capacity_kg, lead_time_days):
    facility = Facility(
        name=name,
        community=community,
        province_territory="Nunavut",
        weekly_shipment_capacity_kg=capacity_kg,
    )
    db_session.add(facility)
    db_session.flush()

    departure = datetime(2026, 1, 1, tzinfo=timezone.utc)
    shipment = Shipment(
        facility_id=facility.id,
        status="delivered",
        planned_departure=departure,
        expected_arrival=departure + timedelta(days=lead_time_days),
        actual_arrival=departure + timedelta(days=lead_time_days),
    )
    db_session.add(shipment)
    db_session.flush()
    return facility, shipment


def _seed_product(db_session, *, name, criticality, unit_weight_kg=1.0):
    product = MedicalProduct(
        name=name,
        category="PPE",
        criticality=criticality,
        unit="boxes",
        unit_weight_kg=unit_weight_kg,
    )
    db_session.add(product)
    db_session.flush()
    return product


def _seed_usage(db_session, *, facility, product, daily_quantity, days=20):
    start = date(2026, 1, 1)
    db_session.add_all([
        UsageRecord(
            facility_id=facility.id,
            product_id=product.id,
            usage_date=start + timedelta(days=i),
            quantity_used=daily_quantity,
        )
        for i in range(days)
    ])


def seed_two_facility_scenario(db_session):
    """
    One deliberately urgent pair and one deliberately comfortable pair,
    at two different facilities, so every downstream endpoint has to get
    the *ordering* right, not just return non-empty data.

    Churchill / N95 Respirators: 5 on hand, 10/day usage, 5-day lead time
    -> stock runs out before the next delivery arrives.

    Inuvik / Adhesive Bandages: 500 on hand, 2/day usage, 5-day lead time
    -> comfortably covered.
    """
    churchill, churchill_shipment = _seed_facility_with_history(
        db_session,
        name="Churchill Community Health Centre",
        community="Churchill",
        capacity_kg=500.0,
        lead_time_days=5,
    )
    inuvik, inuvik_shipment = _seed_facility_with_history(
        db_session,
        name="Inuvik Community Health Centre",
        community="Inuvik",
        capacity_kg=500.0,
        lead_time_days=5,
    )

    n95 = _seed_product(db_session, name="N95 Respirators", criticality="vital")
    bandages = _seed_product(db_session, name="Adhesive Bandages", criticality="essential")

    db_session.add_all([
        Inventory(facility_id=churchill.id, product_id=n95.id, quantity_on_hand=5, reorder_point=20),
        Inventory(facility_id=inuvik.id, product_id=bandages.id, quantity_on_hand=500, reorder_point=20),
    ])
    db_session.add(ShipmentItem(shipment_id=churchill_shipment.id, product_id=n95.id, quantity=50))
    db_session.add(ShipmentItem(shipment_id=inuvik_shipment.id, product_id=bandages.id, quantity=50))

    _seed_usage(db_session, facility=churchill, product=n95, daily_quantity=10)
    _seed_usage(db_session, facility=inuvik, product=bandages, daily_quantity=2)

    db_session.commit()
    return {
        "churchill": churchill,
        "inuvik": inuvik,
        "n95": n95,
        "bandages": bandages,
    }


class TestDataFeedsDashboardEndpointsConsistently:
    """data -> dashboard: /communities/, /inventory/ and /priorities/ all
    have to reflect the same rows, since DashboardView.jsx joins them
    itself (buildCommunitySummaries) rather than the backend pre-joining
    them for it."""

    def test_communities_and_inventory_reflect_the_seeded_rows(self, client, db_session):
        scenario = seed_two_facility_scenario(db_session)

        communities = client.get("/communities/").json()
        inventory = client.get("/inventory/").json()

        community_names = {c["name"] for c in communities}
        assert {"Churchill Community Health Centre", "Inuvik Community Health Centre"} <= community_names

        inventory_by_facility = {row["facility_id"]: row for row in inventory}
        assert inventory_by_facility[str(scenario["churchill"].id)]["quantity_on_hand"] == 5
        assert inventory_by_facility[str(scenario["inuvik"].id)]["quantity_on_hand"] == 500

    def test_priorities_ranks_the_urgent_pair_above_the_comfortable_one(self, client, db_session):
        scenario = seed_two_facility_scenario(db_session)

        priorities = client.get("/priorities/").json()
        by_product = {row["product_name"]: row for row in priorities}

        urgent = by_product["N95 Respirators"]
        comfortable = by_product["Adhesive Bandages"]

        assert urgent["priority_rank"] == 1
        assert urgent["days_remaining"] < comfortable["days_remaining"]
        assert urgent["priority_score"] > comfortable["priority_score"]


class TestOptimizerAgreesWithPrioritiesOnTheSameData:
    """data -> optimization -> dashboard: the ML-driven optimizer
    (/optimize/) and the rule-based priority list (/priorities/) are two
    separate subsystems built in different weeks. Both read the same
    inventory/usage/shipment rows, so they have to agree on which pair
    needs to ship first - that agreement, not either endpoint alone, is
    what "integration" actually means here."""

    def test_optimizer_and_priority_list_agree_on_the_most_urgent_pair(self, client, db_session):
        scenario = seed_two_facility_scenario(db_session)

        priorities = client.get("/priorities/").json()
        plan = client.post("/optimize/", json={}).json()

        top_priority = next(row for row in priorities if row["priority_rank"] == 1)
        top_explanation = next(e for e in plan["explanations"] if e.get("rank") == 1)

        assert top_priority["facility_id"] == top_explanation["facility_id"]
        assert top_priority["product_name"] == top_explanation["product_name"]
        assert top_explanation["status"] == "urgent"

    def test_optimizer_allocates_capacity_to_both_seeded_pairs(self, client, db_session):
        scenario = seed_two_facility_scenario(db_session)

        plan = client.post("/optimize/", json={}).json()

        assert plan["status"] == "Optimal"
        allocated_products = {a["product_id"] for a in plan["allocations"]}
        assert str(scenario["n95"].id) in allocated_products
        assert str(scenario["bandages"].id) in allocated_products

    def test_explanation_numbers_trace_back_to_the_seeded_inventory(self, client, db_session):
        """SCRUM-49's explanations are generated text - this confirms the
        number quoted in it is the live quantity_on_hand this test seeded,
        not a stale or hardcoded value."""
        scenario = seed_two_facility_scenario(db_session)

        plan = client.post("/optimize/", json={}).json()
        urgent_explanation = next(
            e for e in plan["explanations"] if e.get("product_id") == str(scenario["n95"].id)
        )
        inventory_reason = next(r for r in urgent_explanation["reasons"] if r["factor"] == "inventory")

        assert inventory_reason["facts"]["stock_on_hand"] == 5


class TestEmptyDatabaseDegradesConsistently:
    """With nothing seeded, every stage of the chain has to agree that
    there is nothing to plan, rather than one endpoint returning an empty
    list while another one 500s."""

    def test_no_data_everywhere(self, client, db_session):
        assert client.get("/priorities/").json() == []
        assert client.post("/optimize/", json={}).status_code == 422
