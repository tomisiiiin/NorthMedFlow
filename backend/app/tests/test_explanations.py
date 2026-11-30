"""
Tests for the plain-language explanation generator (SCRUM-49).

Most tests run on the hand-checkable SCRUM-46 sample scenario, whose answers
were worked out by hand in optimization/sample_data.py, so the expected
explanation text can be checked against known numbers.
"""

import re

import pytest

from optimization.explanations import (
    STATUS_EXCLUDED,
    STATUS_NO_SPACE,
    STATUS_NOT_NEEDED,
    STATUS_PARTIAL,
    STATUS_TOP_UP,
    STATUS_URGENT,
    compute_equity_coverage,
    explain_allocation,
    explain_excluded,
    explain_plan,
    format_number,
    numbers_in,
    supported_numbers,
)
from optimization.sample_data import SAMPLE_FACILITIES, SAMPLE_SUPPLIES
from optimization.solver import FacilityInput, SolverSettings, SupplyInput, optimize_shipments


def run(facilities, supplies, settings=None, **names):
    settings = settings or SolverSettings()
    result = optimize_shipments(facilities, supplies, settings)
    return explain_plan(result, facilities, supplies, settings, **names)


def by_pair(report):
    return {(e.facility, e.product): e for e in report.explanations}


def reason(explanation, factor):
    matches = [r for r in explanation.reasons if r.factor == factor]
    assert matches, f"no {factor!r} reason in {explanation.recommendation!r}"
    return matches[0]


def all_text(explanation):
    return " ".join([explanation.recommendation, *[r.text for r in explanation.reasons], *explanation.caveats])


def strip_names(text, *names):
    for name in names:
        if name:
            text = text.replace(name, "")
    return text


@pytest.fixture
def sample_report():
    return run(SAMPLE_FACILITIES, SAMPLE_SUPPLIES)


# ---------------------------------------------------------------------------
# Example recommendations, verified against the hand-checked sample
# ---------------------------------------------------------------------------

class TestSampleScenarioExamples:
    def test_recommendations_quote_the_hand_checked_quantities(self, sample_report):
        """Recommendations must match the plan: 27 IV bags / 0 gloves / 1 bandage at A, 0 / 70 / 40 at B."""
        explanations = by_pair(sample_report)

        assert explanations[("Facility A", "IV Fluid Bags")].recommendation.startswith(
            "Ship 27 units of IV Fluid Bags to Facility A (29.7 kg)."
        )
        assert explanations[("Facility A", "Bandages")].recommendation.startswith(
            "Ship 1 unit of Bandages to Facility A (0.2 kg)."
        )
        assert explanations[("Facility B", "Gloves")].recommendation.startswith(
            "Ship 70 units of Gloves to Facility B (42 kg)"
        )
        assert explanations[("Facility B", "Bandages")].recommendation.startswith(
            "Ship 40 units of Bandages to Facility B (8 kg)"
        )
        assert "does not fit in this shipment" in explanations[("Facility A", "Gloves")].recommendation
        assert explanations[("Facility B", "IV Fluid Bags")].recommendation == (
            "No shipment of IV Fluid Bags to Facility B is needed this cycle."
        )

    def test_status_reflects_each_outcome(self, sample_report):
        explanations = by_pair(sample_report)

        assert explanations[("Facility A", "IV Fluid Bags")].status == STATUS_PARTIAL
        assert explanations[("Facility A", "Gloves")].status == STATUS_NO_SPACE
        assert explanations[("Facility A", "Bandages")].status == STATUS_PARTIAL
        assert explanations[("Facility B", "IV Fluid Bags")].status == STATUS_NOT_NEEDED
        assert explanations[("Facility B", "Gloves")].status == STATUS_URGENT
        assert explanations[("Facility B", "Bandages")].status == STATUS_URGENT

    def test_iv_bags_at_facility_a_full_example(self, sample_report):
        """The headline example, checked word for word: 10 in stock, 4/day, 10-day cover, 90% risk, 30 kg."""
        explanation = by_pair(sample_report)[("Facility A", "IV Fluid Bags")]

        assert reason(explanation, "criticality").text == (
            "IV Fluid Bags is classed as vital, so it is protected first, before essential and "
            "non-essential supplies, when shipment space is short."
        )
        assert reason(explanation, "inventory").text == (
            "Only 10 units are on hand, enough for about 2.5 days at the forecast rate - less than the "
            "10 days until the next delivery arrives."
        )
        assert reason(explanation, "demand").text == (
            "Forecast use is about 4 units a day, so about 40 units are needed to cover the 10 days "
            "until the next delivery."
        )
        assert reason(explanation, "stockout_risk").text == (
            "The stockout-risk model estimates a high (90%) chance of running out, so in the plan a "
            "shortage of this item counts 1.9 times as much as one with no predicted risk."
        )
        assert reason(explanation, "transport").text == (
            "Deliveries to Facility A take about 3 days and shipments go out every 7 days, so this "
            "shipment has to last 10 days."
        )
        assert reason(explanation, "outcome").text == (
            "Without a shipment, the facility would be out of stock for about 7.5 days before the next "
            "delivery. There was not enough shipment space to cover it fully: only 27 units can be sent, "
            "leaving a gap of about 0.8 days. This facility's shipment uses 29.9 of 30 kg."
        )
        assert explanation.caveats == []

    def test_delay_buffer_is_mentioned_where_one_was_applied(self, sample_report):
        """Facility B has a 2-day delay buffer, Facility A has none."""
        b_gloves = by_pair(sample_report)[("Facility B", "Gloves")]
        a_gloves = by_pair(sample_report)[("Facility A", "Gloves")]

        assert "including an extra 2 days for possible delays" in reason(b_gloves, "transport").text
        assert "delays" not in reason(a_gloves, "transport").text

    def test_facility_summaries(self, sample_report):
        summaries = {s.facility: s.text for s in sample_report.facility_summaries}

        assert summaries["Facility A"] == (
            "Facility A: 2 of 3 supplies are in this shipment, using 29.9 of 30 kg. Shipment space ran out, "
            "so these supplies are still expected to be out of stock for part of the time before the next "
            "delivery: IV Fluid Bags (vital, about 0.8 days), Gloves (essential, about 6 days), "
            "Bandages (non-essential, about 6.3 days)."
        )
        assert summaries["Facility B"] == (
            "Facility B: 2 of 3 supplies are in this shipment, using 50 of 100 kg. "
            "Every expected shortage before the next delivery is covered."
        )


# ---------------------------------------------------------------------------
# Reasons for prioritization
# ---------------------------------------------------------------------------

class TestPrioritizationReasons:
    def test_every_planned_item_covers_all_prioritization_factors(self, sample_report):
        """Criticality, inventory, forecast demand, stockout risk, transport and the outcome are all explained."""
        expected = {"criticality", "inventory", "demand", "stockout_risk", "transport", "outcome"}
        for explanation in sample_report.explanations:
            assert {r.factor for r in explanation.reasons} == expected

    def test_ranked_most_urgent_first_vital_before_essential_before_non_essential(self, sample_report):
        """Ranking follows the solver's order: tier, then risk-weighted stockout days."""
        ranked = [e for e in sample_report.explanations if e.rank is not None]
        tiers = [reason(e, "criticality").facts["criticality"] for e in ranked]

        assert [e.rank for e in ranked] == list(range(1, len(ranked) + 1))
        assert tiers == sorted(tiers, key=["vital", "essential", "non_essential"].index)
        assert (ranked[0].facility, ranked[0].product) == ("Facility A", "IV Fluid Bags")
        # Essential tier: B gloves (7 days x 1.6) outranks A gloves (6 days x 1.5).
        assert [(e.facility, e.product) for e in ranked[1:3]] == [
            ("Facility B", "Gloves"), ("Facility A", "Gloves"),
        ]

    def test_items_that_need_nothing_are_unranked_and_listed_last(self, sample_report):
        last = sample_report.explanations[-1]

        assert last.status == STATUS_NOT_NEEDED
        assert last.rank is None

    def test_higher_stockout_risk_gives_a_higher_rank_within_a_tier(self):
        """Two identical vital items, one with a higher ML risk, must be ranked by that risk."""
        facilities = [FacilityInput("Clinic", capacity_kg=1000, lead_time_days=3)]
        supplies = [
            SupplyInput("Clinic", "Low-risk item", "vital", daily_demand=5, stock_on_hand=10,
                        unit_weight_kg=1, stockout_probability=0.1),
            SupplyInput("Clinic", "High-risk item", "vital", daily_demand=5, stock_on_hand=10,
                        unit_weight_kg=1, stockout_probability=0.8),
        ]

        report = run(facilities, supplies)

        assert [e.product for e in report.explanations] == ["High-risk item", "Low-risk item"]

    def test_reorder_point_is_mentioned_when_stock_is_at_or_below_it(self):
        facilities = [FacilityInput("Clinic", capacity_kg=1000, lead_time_days=3)]
        supplies = [SupplyInput("Clinic", "Gauze", "essential", daily_demand=2, stock_on_hand=8,
                                unit_weight_kg=0.1, stockout_probability=0.2, reorder_point=15)]

        explanation = run(facilities, supplies).explanations[0]

        assert "Stock is at or below its reorder point of 15 units." in reason(explanation, "inventory").text

    def test_reorder_point_is_not_mentioned_when_unset_or_not_reached(self):
        facilities = [FacilityInput("Clinic", capacity_kg=1000, lead_time_days=3)]
        supplies = [
            SupplyInput("Clinic", "Unset", "essential", daily_demand=2, stock_on_hand=8,
                        unit_weight_kg=0.1, stockout_probability=0.2, reorder_point=0),
            SupplyInput("Clinic", "Above", "essential", daily_demand=2, stock_on_hand=8,
                        unit_weight_kg=0.1, stockout_probability=0.2, reorder_point=5),
        ]

        for explanation in run(facilities, supplies).explanations:
            assert "reorder point" not in reason(explanation, "inventory").text

    def test_top_up_explains_safety_stock(self):
        """Stock covers the coverage period but not the safety-stock target -> ships a top-up."""
        facilities = [FacilityInput("Clinic", capacity_kg=1000, lead_time_days=3)]
        supplies = [SupplyInput("Clinic", "Gauze", "vital", daily_demand=2, stock_on_hand=21,
                                unit_weight_kg=0.1, demand_std=2, stockout_probability=0.2)]

        explanation = run(facilities, supplies).explanations[0]

        assert explanation.status == STATUS_TOP_UP
        assert "rebuild safety stock" in explanation.recommendation
        assert "safety-stock target" in reason(explanation, "inventory").text
        assert "of safety stock" in reason(explanation, "demand").text

    def test_no_space_when_only_the_safety_stock_target_is_missed(self):
        """A vital item takes the space; an essential one already lasts but can't get its top-up."""
        facilities = [FacilityInput("Clinic", capacity_kg=2.0, lead_time_days=3)]
        supplies = [
            SupplyInput("Clinic", "IV bags", "vital", daily_demand=1, stock_on_hand=9,
                        unit_weight_kg=1.1, stockout_probability=0.5),
            SupplyInput("Clinic", "Gloves", "essential", daily_demand=1, stock_on_hand=12,
                        unit_weight_kg=1.0, demand_std=1, stockout_probability=0.5),
        ]

        gloves = by_pair(run(facilities, supplies))[("Clinic", "Gloves")]

        assert gloves.status == STATUS_NO_SPACE
        assert gloves.recommendation == (
            "Gloves for Clinic does not fit in this shipment; stock still lasts until the next delivery."
        )

    def test_higher_illness_weight_gives_a_higher_rank_within_a_tier(self):
        """SCRUM-62: two identical vital items, one flagged infectious, must rank by that weight."""
        facilities = [FacilityInput("Clinic", capacity_kg=1000, lead_time_days=3)]
        supplies = [
            SupplyInput("Clinic", "Bandages", "vital", daily_demand=5, stock_on_hand=10,
                        unit_weight_kg=1, stockout_probability=0.2),
            SupplyInput("Clinic", "Antibiotics", "vital", daily_demand=5, stock_on_hand=10,
                        unit_weight_kg=1, stockout_probability=0.2, illness_category="infectious"),
        ]

        report = run(facilities, supplies, SolverSettings(gamma=1.0))

        assert [e.product for e in report.explanations] == ["Antibiotics", "Bandages"]

    def test_illness_category_is_named_in_the_stockout_risk_reason(self):
        facilities = [FacilityInput("Clinic", capacity_kg=1000, lead_time_days=3)]
        supplies = [SupplyInput("Clinic", "Antibiotics", "vital", daily_demand=5, stock_on_hand=10,
                                unit_weight_kg=1, stockout_probability=0.2, illness_category="infectious")]

        explanation = run(facilities, supplies, SolverSettings(gamma=1.0)).explanations[0]
        text = reason(explanation, "stockout_risk").text

        assert "infectious illness category" in text

    def test_illness_weight_is_still_named_without_a_stockout_prediction(self):
        """No ML prediction to combine with, but the illness weight is real and still used -
        it must say so without claiming a probability the plan doesn't have."""
        facilities = [FacilityInput("Clinic", capacity_kg=1000, lead_time_days=3)]
        supplies = [SupplyInput("Clinic", "Antibiotics", "vital", daily_demand=5, stock_on_hand=10,
                                unit_weight_kg=1, stockout_probability=None, illness_category="infectious")]

        explanation = run(facilities, supplies, SolverSettings(gamma=1.0)).explanations[0]
        text = reason(explanation, "stockout_risk").text

        assert "infectious illness category" in text
        assert "chance of running out" not in text

    def test_cold_start_demand_is_disclosed_as_a_caveat(self):
        facilities = [FacilityInput("Clinic", capacity_kg=1000, lead_time_days=3)]
        supplies = [SupplyInput("Clinic", "Chemo Tablets", "vital", daily_demand=1, stock_on_hand=0,
                                unit_weight_kg=0.2, illness_category="oncology",
                                demand_is_cold_start_estimate=True)]

        explanation = run(facilities, supplies).explanations[0]

        assert any("no usage history yet" in c and "oncology" in c for c in explanation.caveats)


# ---------------------------------------------------------------------------
# No unsupported claims
# ---------------------------------------------------------------------------

def _scenarios():
    yield "sample", SAMPLE_FACILITIES, SAMPLE_SUPPLIES, SolverSettings()
    yield "weather and gaps", [
        FacilityInput("North", capacity_kg=5, lead_time_days=4.4, delay_buffer_days=5,
                      transport_risk_level="high", transport_risk_factors=("extreme_cold", "strong_wind_gust")),
        FacilityInput("South", capacity_kg=500, lead_time_days=2, transport_risk_level="low"),
    ], [
        SupplyInput("North", "Insulin", "vital", daily_demand=3.3, stock_on_hand=4, unit_weight_kg=0.4,
                    demand_std=1.2, stockout_probability=0.83, reorder_point=10),
        SupplyInput("North", "Masks", "essential", daily_demand=12, stock_on_hand=0, unit_weight_kg=0.05,
                    stockout_probability=None),
        SupplyInput("South", "Saline", "essential", daily_demand=6.25, stock_on_hand=200, unit_weight_kg=1,
                    demand_std=3, stockout_probability=0.05),
    ], SolverSettings(alpha=2.0)
    yield "illness weighting and cold start", [
        FacilityInput("Clinic", capacity_kg=50, lead_time_days=3),
    ], [
        SupplyInput("Clinic", "Antibiotics", "vital", daily_demand=5, stock_on_hand=10, unit_weight_kg=1,
                    stockout_probability=0.4, illness_category="infectious"),
        SupplyInput("Clinic", "Chemo Tablets", "vital", daily_demand=1, stock_on_hand=0, unit_weight_kg=0.2,
                    stockout_probability=None, illness_category="oncology", demand_is_cold_start_estimate=True),
    ], SolverSettings(gamma=1.0)


@pytest.mark.parametrize("name, facilities, supplies, settings", list(_scenarios()), ids=lambda v: v if isinstance(v, str) else "")
def test_every_number_in_a_reason_is_backed_by_its_facts(name, facilities, supplies, settings):
    """
    The core "no unsupported claims" guarantee: each sentence may only quote
    numbers that are in the facts it was built from (which come straight from
    the solver's inputs and outputs).
    """
    report = run(facilities, supplies, settings)

    for explanation in report.explanations:
        for item in explanation.reasons:
            text = strip_names(item.text, explanation.product_name, explanation.facility_name)
            allowed = supported_numbers(item.facts)
            for number in numbers_in(text):
                assert number in allowed, f"{number!r} in {item.text!r} is not in facts {item.facts}"


@pytest.mark.parametrize("name, facilities, supplies, settings", list(_scenarios()), ids=lambda v: v if isinstance(v, str) else "")
def test_recommendation_numbers_match_the_allocation(name, facilities, supplies, settings):
    result = optimize_shipments(facilities, supplies, settings)
    report = explain_plan(result, facilities, supplies, settings)
    allocations = {(a.facility, a.product): a for a in result.allocations}

    for explanation in report.explanations:
        allocation = allocations[(explanation.facility, explanation.product)]
        allowed = {format_number(allocation.quantity), format_number(allocation.weight_kg)}
        text = strip_names(explanation.recommendation, explanation.product_name, explanation.facility_name)
        for number in numbers_in(text):
            assert number in allowed


@pytest.mark.parametrize("name, facilities, supplies, settings", list(_scenarios()), ids=lambda v: v if isinstance(v, str) else "")
def test_facility_summary_numbers_are_backed_by_facts(name, facilities, supplies, settings):
    report = run(facilities, supplies, settings)

    for summary in report.facility_summaries:
        allowed = supported_numbers(summary.facts)
        for number in numbers_in(strip_names(summary.text, summary.facility_name)):
            assert number in allowed, f"{number!r} in {summary.text!r} is not in facts {summary.facts}"


def test_weather_is_not_mentioned_when_no_weather_assessment_was_given():
    """Sample facilities carry no transport_risk_level - so no sentence may claim anything about weather."""
    report = run(SAMPLE_FACILITIES, SAMPLE_SUPPLIES)

    for explanation in report.explanations:
        assert "weather" not in all_text(explanation).lower()


def test_risk_weighting_switched_off_is_not_claimed_to_affect_the_plan():
    """With alpha = 0 (the SCRUM-53 ablation) the ML risk changes nothing, and the text must say so."""
    report = run(SAMPLE_FACILITIES, SAMPLE_SUPPLIES, SolverSettings(alpha=0))

    for explanation in report.explanations:
        text = reason(explanation, "stockout_risk").text
        assert "switched off for this run, so it did not affect the plan" in text
        assert "times as much" not in text


def test_high_weather_risk_names_its_causes():
    facilities = [FacilityInput("Inuvik clinic", capacity_kg=100, lead_time_days=4, delay_buffer_days=5,
                                transport_risk_level="high",
                                transport_risk_factors=("extreme_cold", "heavy_precipitation"))]
    supplies = [SupplyInput("Inuvik clinic", "Gauze", "vital", daily_demand=2, stock_on_hand=5,
                            unit_weight_kg=0.1, stockout_probability=0.4)]

    report = run(facilities, supplies)
    texts = [r.text for r in report.explanations[0].reasons if r.factor == "transport"]

    assert texts[1] == (
        "Recent weather near Inuvik clinic shows high transport risk (extreme cold, heavy precipitation), "
        "which is why the extra 5 days were added."
    )
    assert "Weather risk is high, so plans here cover an extra 5 days" in report.facility_summaries[0].text


def test_low_weather_risk_says_no_buffer_was_needed():
    facilities = [FacilityInput("Clinic", capacity_kg=100, lead_time_days=4, transport_risk_level="low")]
    supplies = [SupplyInput("Clinic", "Gauze", "vital", daily_demand=2, stock_on_hand=5,
                            unit_weight_kg=0.1, stockout_probability=0.4)]

    explanation = run(facilities, supplies).explanations[0]

    assert any("no adverse conditions" in r.text for r in explanation.reasons)


def test_language_is_plain_with_no_solver_jargon(sample_report):
    jargon = {"lexicographic", "epsilon", "alpha", "objective", "variable", "stage", "constraint",
              "lp", "milp", "pulp", "cbc", "sigma", "pi", "infeasible", "optimal"}
    for explanation in sample_report.explanations:
        words = set(re.findall(r"[a-z]+", all_text(explanation).lower()))
        assert not words & jargon, words & jargon


# ---------------------------------------------------------------------------
# Missing inputs
# ---------------------------------------------------------------------------

class TestMissingInputs:
    def test_missing_stockout_prediction_is_a_caveat_not_a_reason(self):
        facilities = [FacilityInput("Clinic", capacity_kg=100, lead_time_days=3)]
        supplies = [SupplyInput("Clinic", "Gauze", "vital", daily_demand=2, stock_on_hand=5,
                                unit_weight_kg=0.1, stockout_probability=None)]

        explanation = run(facilities, supplies).explanations[0]

        assert "stockout_risk" not in {r.factor for r in explanation.reasons}
        assert any("No stockout-risk prediction was available" in c for c in explanation.caveats)
        assert "%" not in all_text(explanation)

    def test_unknown_weather_is_a_caveat_not_a_weather_reason(self):
        facilities = [FacilityInput("Whitehorse clinic", capacity_kg=100, lead_time_days=3,
                                    delay_buffer_days=2, transport_risk_level="unknown")]
        supplies = [SupplyInput("Whitehorse clinic", "Gauze", "vital", daily_demand=2, stock_on_hand=5,
                                unit_weight_kg=0.1, stockout_probability=0.3)]

        report = run(facilities, supplies)
        explanation = report.explanations[0]

        assert len([r for r in explanation.reasons if r.factor == "transport"]) == 1
        assert explanation.caveats == [
            "Recent weather readings for Whitehorse clinic are missing or incomplete, so transport risk is "
            "unknown and a 2-day caution buffer was used instead of a weather-based one."
        ]
        assert "Weather data is missing" in report.facility_summaries[0].text

    def test_zero_lead_time_is_flagged(self):
        facilities = [FacilityInput("Clinic", capacity_kg=100, lead_time_days=0)]
        supplies = [SupplyInput("Clinic", "Gauze", "vital", daily_demand=2, stock_on_hand=5,
                                unit_weight_kg=0.1, stockout_probability=0.3)]

        explanation = run(facilities, supplies).explanations[0]

        assert any("recorded as 0 days" in c for c in explanation.caveats)

    def test_allocation_without_its_inputs_still_explains_what_it_can(self):
        """No SupplyInput / FacilityInput: no stock, demand or transport claims, and a caveat for each."""
        result = optimize_shipments(SAMPLE_FACILITIES, SAMPLE_SUPPLIES)
        allocation = result.allocations[0]

        explanation = explain_allocation(allocation)

        assert {r.factor for r in explanation.reasons} == {"criticality", "stockout_risk", "outcome"}
        assert len(explanation.caveats) == 2
        assert explanation.recommendation.startswith("Ship 27 units of IV Fluid Bags")

    def test_facility_without_capacity_is_explained_as_excluded(self):
        facilities = [*SAMPLE_FACILITIES, FacilityInput("Facility C", capacity_kg=None, lead_time_days=3)]
        supplies = [*SAMPLE_SUPPLIES, SupplyInput("Facility C", "Gauze", "vital", daily_demand=2,
                                                  stock_on_hand=5, unit_weight_kg=0.1)]

        report = run(facilities, supplies)
        excluded = [e for e in report.explanations if e.status == STATUS_EXCLUDED]

        assert len(excluded) == 1
        assert excluded[0].recommendation == (
            "No shipment can be planned for Facility C: no weekly shipment capacity is recorded. "
            "Add its capacity to include it in the plan."
        )
        assert excluded[0].rank is None
        assert report.explanations[-1] is excluded[0]
        assert "Facility C" not in {s.facility for s in report.facility_summaries}

    def test_missing_stock_count_is_explained(self):
        facilities = [FacilityInput("Clinic", capacity_kg=100, lead_time_days=3)]
        supplies = [SupplyInput("Clinic", "Gauze", "vital", daily_demand=2, stock_on_hand=None,
                                unit_weight_kg=0.1)]

        explanation = run(facilities, supplies).explanations[0]

        assert explanation.status == STATUS_EXCLUDED
        assert "Record a stock count to include it" in explanation.recommendation
        assert explanation.reasons == []

    def test_no_forecast_demand_is_explained(self):
        explanation = explain_excluded(
            {"facility": "Clinic", "product": "Gauze", "reason": "No forecast demand, so no shipment is needed."}
        )

        assert explanation.recommendation == "No shipment of Gauze to Clinic: no use is forecast, so none is needed."

    def test_unrecognised_exclusion_reason_is_passed_through_verbatim(self):
        explanation = explain_excluded({"facility": "Clinic", "product": "Gauze", "reason": "Something new."})

        assert explanation.recommendation == "No recommendation for Gauze at Clinic: Something new."
        assert explanation.caveats == ["Something new."]

    def test_display_names_and_units_are_used_when_given(self):
        report = run(
            SAMPLE_FACILITIES, SAMPLE_SUPPLIES,
            facility_names={"Facility A": "Iqaluit Health Centre"},
            product_names={"IV Fluid Bags": "IV fluid bags (1 L)"},
            units={"IV Fluid Bags": "bags"},
        )

        first = report.explanations[0]
        assert first.recommendation.startswith("Ship 27 bags of IV fluid bags (1 L) to Iqaluit Health Centre")


class TestEquityCoverage:
    """SCRUM-63: the dashboard's equity metric, computed from the plan the solver already produced."""

    def test_a_worse_served_high_risk_facility_shows_a_positive_gap(self):
        """One high-risk facility can't fully cover its need, one low-risk facility can -
        the gap must say so, with the high-risk side's coverage lower than the low-risk side's."""
        facilities = [
            FacilityInput("North", capacity_kg=1, lead_time_days=3, transport_risk_level="high"),
            FacilityInput("South", capacity_kg=1000, lead_time_days=3, transport_risk_level="low"),
        ]
        supplies = [
            SupplyInput("North", "Gauze", "vital", daily_demand=5, stock_on_hand=0, unit_weight_kg=1),
            SupplyInput("South", "Gauze", "vital", daily_demand=5, stock_on_hand=0, unit_weight_kg=1),
        ]
        result = optimize_shipments(facilities, supplies)

        equity = compute_equity_coverage(result, facilities)

        assert equity.low_risk_coverage_pct == 100.0
        assert equity.high_risk_coverage_pct < equity.low_risk_coverage_pct
        assert equity.gap_percentage_points == pytest.approx(
            equity.low_risk_coverage_pct - equity.high_risk_coverage_pct
        )
        assert equity.gap_percentage_points > 0
        assert equity.high_risk_facility_count == 1
        assert equity.low_risk_facility_count == 1
        assert equity.note is None

    def test_equally_served_facilities_show_no_gap(self):
        facilities = [
            FacilityInput("North", capacity_kg=1000, lead_time_days=3, transport_risk_level="high"),
            FacilityInput("South", capacity_kg=1000, lead_time_days=3, transport_risk_level="low"),
        ]
        supplies = [
            SupplyInput("North", "Gauze", "vital", daily_demand=5, stock_on_hand=0, unit_weight_kg=1),
            SupplyInput("South", "Gauze", "vital", daily_demand=5, stock_on_hand=0, unit_weight_kg=1),
        ]
        result = optimize_shipments(facilities, supplies)

        equity = compute_equity_coverage(result, facilities)

        assert equity.high_risk_coverage_pct == equity.low_risk_coverage_pct == 100.0
        assert equity.gap_percentage_points == 0.0

    def test_unknown_risk_facility_is_excluded_from_both_groups(self):
        facilities = [
            FacilityInput("North", capacity_kg=1000, lead_time_days=3, transport_risk_level="unknown"),
            FacilityInput("South", capacity_kg=1000, lead_time_days=3, transport_risk_level="low"),
        ]
        supplies = [
            SupplyInput("North", "Gauze", "vital", daily_demand=5, stock_on_hand=0, unit_weight_kg=1),
            SupplyInput("South", "Gauze", "vital", daily_demand=5, stock_on_hand=0, unit_weight_kg=1),
        ]
        result = optimize_shipments(facilities, supplies)

        equity = compute_equity_coverage(result, facilities)

        assert equity.high_risk_facility_count == 0
        assert equity.low_risk_facility_count == 1
        assert equity.high_risk_coverage_pct is None
        assert equity.gap_percentage_points is None
        assert "Not enough facilities" in equity.note

    def test_facility_with_nothing_planned_is_not_counted(self):
        """A facility with no capacity has nothing allocated to it at all - there's nothing to
        measure coverage of, so it must not be silently counted as 0% or 100% covered."""
        facilities = [
            FacilityInput("North", capacity_kg=None, lead_time_days=3, transport_risk_level="high"),
            FacilityInput("South", capacity_kg=1000, lead_time_days=3, transport_risk_level="low"),
        ]
        supplies = [
            SupplyInput("South", "Gauze", "vital", daily_demand=5, stock_on_hand=0, unit_weight_kg=1),
        ]
        result = optimize_shipments(facilities, supplies)

        equity = compute_equity_coverage(result, facilities)

        assert equity.high_risk_facility_count == 0
        assert equity.low_risk_facility_count == 1

    def test_both_groups_empty_gives_a_note_and_no_numbers(self):
        equity = compute_equity_coverage(
            optimize_shipments([FacilityInput("North", capacity_kg=1000, lead_time_days=3)], []),
            [FacilityInput("North", capacity_kg=1000, lead_time_days=3)],
        )

        assert equity.high_risk_coverage_pct is None
        assert equity.low_risk_coverage_pct is None
        assert equity.gap_percentage_points is None
        assert equity.note is not None


class TestUnitWording:
    """D9: units are stored singular (box, pack, bottle), so plurals have to be made, not assumed."""

    @pytest.mark.parametrize("amount, unit, expected", [
        (104, "pack", "104 packs"),
        (30, "bottle", "30 bottles"),
        (12, "box", "12 boxes"),
        (2, "battery", "2 batteries"),
        (5, "units", "5 units"),
        (1, "box", "1 box"),
        (1, "boxes", "1 box"),
        (1, "units", "1 unit"),
        (1, "batteries", "1 battery"),
        (3, None, "3 units"),
    ])
    def test_amount_and_unit_agree(self, amount, unit, expected):
        from optimization.explanations import _quantity

        assert _quantity(amount, unit) == expected

    def test_recommendation_uses_the_plural_of_a_stored_singular_unit(self):
        report = run(SAMPLE_FACILITIES, SAMPLE_SUPPLIES, units={"IV Fluid Bags": "bag"})

        first = report.explanations[0]
        assert first.recommendation.startswith("Ship 27 bags of IV Fluid Bags")


class TestNoForecastUseIsNotNeeded:
    """D8: an item with no forecast use isn't missing data - it just isn't needed this cycle."""

    def test_is_reported_as_not_needed_not_excluded(self):
        explanation = explain_excluded(
            {"facility": "Clinic", "product": "Gauze", "reason": "No forecast demand, so no shipment is needed."}
        )

        assert explanation.status == STATUS_NOT_NEEDED
        assert explanation.rank is None
        assert explanation.recommendation == "No shipment of Gauze to Clinic: no use is forecast, so none is needed."

    def test_genuinely_missing_data_is_still_excluded(self):
        missing_stock = explain_excluded(
            {"facility": "Clinic", "product": "Gauze", "reason": "No stock count recorded; cannot plan without one."}
        )
        no_capacity = explain_excluded(
            {"facility": "Clinic", "product": None, "reason": "No shipment capacity recorded for this facility."}
        )

        assert missing_stock.status == STATUS_EXCLUDED
        assert no_capacity.status == STATUS_EXCLUDED

    def test_plan_puts_no_demand_items_in_not_needed(self):
        facilities = [FacilityInput("Clinic", capacity_kg=100, lead_time_days=3)]
        supplies = [
            SupplyInput("Clinic", "Gauze", "vital", daily_demand=2, stock_on_hand=5, unit_weight_kg=0.1),
            SupplyInput("Clinic", "Old item", "essential", daily_demand=0, stock_on_hand=5, unit_weight_kg=0.1),
        ]

        report = run(facilities, supplies)
        statuses = {e.product: e.status for e in report.explanations}

        assert statuses["Old item"] == STATUS_NOT_NEEDED
        assert STATUS_EXCLUDED not in statuses.values()
