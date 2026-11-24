"""
Tests for the first shipment optimization solver (SCRUM-46).

The sample scenario and the SCRUM-45 worked example both have answers worked
out by hand (see optimization/sample_data.py and section 9 of
docs/optimization-formulation.md), so these tests check real expected numbers,
not just "it ran".
"""

import math
from dataclasses import replace

import pytest

from optimization.sample_data import EXPECTED_QUANTITIES, SAMPLE_FACILITIES, SAMPLE_SUPPLIES
from optimization.solver import (
    FacilityInput,
    OptimizationInputError,
    SolverSettings,
    SupplyInput,
    coverage_days,
    optimize_shipments,
    safety_stock,
)


def _by_pair(result):
    return {(a.facility, a.product): a for a in result.allocations}


def _worked_example(capacity_kg):
    """The SCRUM-45 worked example: one facility, H = 7 + 6 + 2 = 15 days."""
    facilities = [FacilityInput("Clinic", capacity_kg=capacity_kg, lead_time_days=6, delay_buffer_days=2)]
    supplies = [
        SupplyInput("Clinic", "IV Fluid Bags", "vital", daily_demand=8, stock_on_hand=40,
                    unit_weight_kg=1.1, demand_std=2.5, stockout_probability=0.85),
        SupplyInput("Clinic", "N95 Respirators", "vital", daily_demand=5, stock_on_hand=30,
                    unit_weight_kg=0.4, demand_std=1.5, stockout_probability=0.20),
        SupplyInput("Clinic", "Gloves", "essential", daily_demand=20, stock_on_hand=60,
                    unit_weight_kg=0.6, demand_std=5.0, stockout_probability=0.40),
        SupplyInput("Clinic", "Bandages", "non_essential", daily_demand=6, stock_on_hand=10,
                    unit_weight_kg=0.2, demand_std=1.5, stockout_probability=0.10),
    ]
    return facilities, supplies


# ---------------------------------------------------------------------------
# Derived quantities
# ---------------------------------------------------------------------------

def test_coverage_period_adds_review_lead_time_and_delay_buffer():
    """H = R + L + B: a shipment must last until the next one arrives, plus any weather delay."""
    assert coverage_days(7, 3, 2) == 12


def test_safety_stock_service_level_is_highest_for_vital_items():
    """Same uncertainty, higher service level for vital items: z = 1.65 / 1.28 / 0.84."""
    vital = safety_stock("vital", demand_std=2.0, coverage=16)
    essential = safety_stock("essential", demand_std=2.0, coverage=16)
    non_essential = safety_stock("non_essential", demand_std=2.0, coverage=16)

    assert vital == pytest.approx(1.65 * 2.0 * 4)
    assert vital > essential > non_essential


def test_zero_demand_uncertainty_means_no_safety_stock():
    assert safety_stock("vital", demand_std=0.0, coverage=10) == 0


# ---------------------------------------------------------------------------
# Sample scenario (hand-checkable)
# ---------------------------------------------------------------------------

def test_sample_scenario_is_solved_to_optimality():
    result = optimize_shipments(SAMPLE_FACILITIES, SAMPLE_SUPPLIES)

    assert result.status == "Optimal"
    assert len(result.allocations) == len(SAMPLE_SUPPLIES)


def test_sample_scenario_matches_hand_calculation():
    """Every quantity matches the answer worked out by hand in sample_data.py."""
    result = optimize_shipments(SAMPLE_FACILITIES, SAMPLE_SUPPLIES)

    quantities = {pair: a.quantity for pair, a in _by_pair(result).items()}

    assert quantities == EXPECTED_QUANTITIES


def test_tight_capacity_allocates_vital_before_non_essential():
    """Facility A can't fit everything: the vital item takes the capacity, the non-essential item only the scraps."""
    result = optimize_shipments(SAMPLE_FACILITIES, SAMPLE_SUPPLIES)
    plan = _by_pair(result)

    vital = plan[("Facility A", "IV Fluid Bags")]
    non_essential = plan[("Facility A", "Bandages")]

    assert vital.weight_kg > 25
    assert non_essential.weight_kg < 0.5
    assert vital.stockout_days_after < non_essential.stockout_days_after


def test_ample_capacity_meets_every_target():
    """Facility B has room for everything, so no stockout or shortfall should remain."""
    result = optimize_shipments(SAMPLE_FACILITIES, SAMPLE_SUPPLIES)

    for a in result.allocations:
        if a.facility == "Facility B":
            assert a.stockout_days_after == 0
            assert a.below_target_days_after == 0


@pytest.mark.parametrize("capacity_kg", [0, 1, 5, 12.5, 30, 33, 55, 200])
def test_capacity_is_never_exceeded(capacity_kg):
    facilities = [replace(SAMPLE_FACILITIES[0], capacity_kg=capacity_kg)]
    supplies = [s for s in SAMPLE_SUPPLIES if s.facility == "Facility A"]

    result = optimize_shipments(facilities, supplies)

    shipped = sum(a.quantity * s.unit_weight_kg
                  for a, s in zip(result.allocations, supplies))
    assert shipped <= capacity_kg + 1e-9
    assert result.capacity_used_kg["Facility A"] <= capacity_kg + 1e-9


def test_never_ships_beyond_the_target():
    """With huge capacity, quantities stop at the target instead of filling the hold."""
    facilities = [replace(f, capacity_kg=10_000) for f in SAMPLE_FACILITIES]

    result = optimize_shipments(facilities, SAMPLE_SUPPLIES)

    for a in result.allocations:
        supply = next(s for s in SAMPLE_SUPPLIES if (s.facility, s.product) == (a.facility, a.product))
        assert a.quantity <= max(0, math.ceil(a.full_target - supply.stock_on_hand))


def test_zero_capacity_ships_nothing_but_still_solves():
    facilities = [replace(f, capacity_kg=0) for f in SAMPLE_FACILITIES]

    result = optimize_shipments(facilities, SAMPLE_SUPPLIES)

    assert result.status == "Optimal"
    assert all(a.quantity == 0 for a in result.allocations)


def test_shared_fleet_capacity_is_respected():
    settings = SolverSettings(fleet_capacity_kg=40)

    result = optimize_shipments(SAMPLE_FACILITIES, SAMPLE_SUPPLIES, settings)

    assert sum(result.capacity_used_kg.values()) <= 40 + 1e-9


def test_same_inputs_give_the_same_plan():
    first = optimize_shipments(SAMPLE_FACILITIES, SAMPLE_SUPPLIES)
    second = optimize_shipments(SAMPLE_FACILITIES, SAMPLE_SUPPLIES)

    assert [a.quantity for a in first.allocations] == [a.quantity for a in second.allocations]


# ---------------------------------------------------------------------------
# SCRUM-45 worked example: tiers and the ML risk weight
# ---------------------------------------------------------------------------

def test_worked_example_protects_vital_tier_before_essential():
    """At 60 kg the vital items share the capacity; essential gloves get nothing."""
    facilities, supplies = _worked_example(capacity_kg=60)

    plan = _by_pair(optimize_shipments(facilities, supplies))

    assert plan[("Clinic", "Gloves")].quantity == 0
    assert plan[("Clinic", "IV Fluid Bags")].stockout_days_after == pytest.approx(3.9, abs=0.15)
    assert plan[("Clinic", "N95 Respirators")].stockout_days_after == pytest.approx(6.0, abs=0.15)


def test_ml_risk_weight_shifts_protection_to_higher_risk_item():
    """Ablation: with alpha = 1 the high-risk IV bags (pi 0.85) are protected more than with alpha = 0."""
    facilities, supplies = _worked_example(capacity_kg=60)

    with_ml = _by_pair(optimize_shipments(facilities, supplies, SolverSettings(alpha=1.0)))
    without_ml = _by_pair(optimize_shipments(facilities, supplies, SolverSettings(alpha=0.0)))

    iv = ("Clinic", "IV Fluid Bags")
    n95 = ("Clinic", "N95 Respirators")
    assert with_ml[iv].stockout_days_after < without_ml[iv].stockout_days_after
    assert with_ml[n95].stockout_days_after > without_ml[n95].stockout_days_after


def test_illness_category_shifts_protection_to_the_flagged_item():
    """SCRUM-62: with gamma > 0, an infectious-category item outranks an unflagged item in
    the same tier that would otherwise be identical, the same way the ML risk weight does."""
    facilities = [FacilityInput("Clinic", capacity_kg=60, lead_time_days=6, delay_buffer_days=2)]
    supplies = [
        SupplyInput("Clinic", "Antibiotics", "vital", daily_demand=8, stock_on_hand=40,
                    unit_weight_kg=1.1, stockout_probability=0.3, illness_category="infectious"),
        SupplyInput("Clinic", "Bandages", "vital", daily_demand=8, stock_on_hand=40,
                    unit_weight_kg=1.1, stockout_probability=0.3),
    ]

    with_illness = _by_pair(optimize_shipments(facilities, supplies, SolverSettings(gamma=1.0)))
    without_illness = _by_pair(optimize_shipments(facilities, supplies, SolverSettings(gamma=0.0)))

    flagged = ("Clinic", "Antibiotics")
    unflagged = ("Clinic", "Bandages")
    assert with_illness[flagged].stockout_days_after < without_illness[flagged].stockout_days_after
    assert with_illness[unflagged].stockout_days_after > without_illness[unflagged].stockout_days_after


def test_illness_category_defaults_to_no_effect():
    """A product with no illness_category (the default, and most of the real catalog) must
    produce exactly the same plan with or without gamma - this is purely additive."""
    facilities, supplies = _worked_example(capacity_kg=60)

    with_gamma = optimize_shipments(facilities, supplies, SolverSettings(gamma=1.0))
    without_gamma = optimize_shipments(facilities, supplies, SolverSettings(gamma=0.0))

    assert _by_pair(with_gamma) == _by_pair(without_gamma)


def test_illness_weight_override_is_respected():
    facilities = [FacilityInput("Clinic", capacity_kg=60, lead_time_days=6, delay_buffer_days=2)]
    supplies = [
        SupplyInput("Clinic", "Antibiotics", "vital", daily_demand=8, stock_on_hand=40,
                    unit_weight_kg=1.1, stockout_probability=0.3, illness_category="chronic"),
        SupplyInput("Clinic", "Bandages", "vital", daily_demand=8, stock_on_hand=40,
                    unit_weight_kg=1.1, stockout_probability=0.3),
    ]
    settings = SolverSettings(gamma=1.0, illness_weight={"chronic": 5.0})

    result = _by_pair(optimize_shipments(facilities, supplies, settings))

    assert result[("Clinic", "Antibiotics")].stockout_days_after < result[("Clinic", "Bandages")].stockout_days_after


def test_negative_gamma_is_rejected():
    with pytest.raises(OptimizationInputError, match="gamma"):
        optimize_shipments(SAMPLE_FACILITIES, SAMPLE_SUPPLIES, SolverSettings(gamma=-1.0))


def test_worked_example_ample_capacity_meets_all_targets():
    facilities, supplies = _worked_example(capacity_kg=1000)

    result = optimize_shipments(facilities, supplies)

    assert all(a.below_target_days_after == 0 for a in result.allocations)


# ---------------------------------------------------------------------------
# Missing inputs: documented fallbacks, reported in the result
# ---------------------------------------------------------------------------

def test_missing_stockout_probability_uses_zero_and_is_flagged():
    supplies = [replace(SAMPLE_SUPPLIES[0], stockout_probability=None)] + SAMPLE_SUPPLIES[1:]

    result = optimize_shipments(SAMPLE_FACILITIES, supplies)

    assert _by_pair(result)[("Facility A", "IV Fluid Bags")].stockout_probability_used == 0
    assert any("IV Fluid Bags" in note and "stockout probability" in note for note in result.notes)


def test_missing_capacity_skips_the_facility_and_reports_it():
    facilities = [replace(SAMPLE_FACILITIES[0], capacity_kg=None), SAMPLE_FACILITIES[1]]

    result = optimize_shipments(facilities, SAMPLE_SUPPLIES)

    assert all(a.facility == "Facility B" for a in result.allocations)
    assert any(e["facility"] == "Facility A" and "capacity" in e["reason"] for e in result.excluded)


def test_missing_stock_count_excludes_the_pair_and_reports_it():
    supplies = [replace(SAMPLE_SUPPLIES[1], stock_on_hand=None)] + [s for i, s in enumerate(SAMPLE_SUPPLIES) if i != 1]

    result = optimize_shipments(SAMPLE_FACILITIES, supplies)

    assert ("Facility A", "Gloves") not in _by_pair(result)
    assert any(e["product"] == "Gloves" and "stock count" in e["reason"] for e in result.excluded)


def test_zero_demand_pair_is_excluded_and_reported():
    supplies = [replace(SAMPLE_SUPPLIES[3], daily_demand=0)] + [s for i, s in enumerate(SAMPLE_SUPPLIES) if i != 3]

    result = optimize_shipments(SAMPLE_FACILITIES, supplies)

    assert ("Facility B", "IV Fluid Bags") not in _by_pair(result)
    assert any(e["product"] == "IV Fluid Bags" and "demand" in e["reason"] for e in result.excluded)


# ---------------------------------------------------------------------------
# Invalid inputs: clear errors before solving
# ---------------------------------------------------------------------------

def test_negative_capacity_is_rejected():
    facilities = [replace(SAMPLE_FACILITIES[0], capacity_kg=-5), SAMPLE_FACILITIES[1]]

    with pytest.raises(OptimizationInputError, match="capacity_kg must be >= 0"):
        optimize_shipments(facilities, SAMPLE_SUPPLIES)


def test_negative_stock_is_rejected():
    supplies = [replace(SAMPLE_SUPPLIES[0], stock_on_hand=-1)] + SAMPLE_SUPPLIES[1:]

    with pytest.raises(OptimizationInputError, match="stock_on_hand must be >= 0"):
        optimize_shipments(SAMPLE_FACILITIES, supplies)


def test_unknown_criticality_is_rejected():
    supplies = [replace(SAMPLE_SUPPLIES[0], criticality="urgent")] + SAMPLE_SUPPLIES[1:]

    with pytest.raises(OptimizationInputError, match="criticality must be one of"):
        optimize_shipments(SAMPLE_FACILITIES, supplies)


def test_probability_above_one_is_rejected():
    supplies = [replace(SAMPLE_SUPPLIES[0], stockout_probability=1.5)] + SAMPLE_SUPPLIES[1:]

    with pytest.raises(OptimizationInputError, match="between 0 and 1"):
        optimize_shipments(SAMPLE_FACILITIES, supplies)


def test_nan_demand_is_rejected():
    supplies = [replace(SAMPLE_SUPPLIES[0], daily_demand=float("nan"))] + SAMPLE_SUPPLIES[1:]

    with pytest.raises(OptimizationInputError, match="finite number"):
        optimize_shipments(SAMPLE_FACILITIES, supplies)


def test_non_positive_unit_weight_is_rejected():
    supplies = [replace(SAMPLE_SUPPLIES[0], unit_weight_kg=0)] + SAMPLE_SUPPLIES[1:]

    with pytest.raises(OptimizationInputError, match="unit_weight_kg must be > 0"):
        optimize_shipments(SAMPLE_FACILITIES, supplies)


def test_supply_for_unknown_facility_is_rejected():
    supplies = SAMPLE_SUPPLIES + [SupplyInput("Nowhere", "Gloves", "essential", 1, 1, 0.6)]

    with pytest.raises(OptimizationInputError, match="not in the facility list"):
        optimize_shipments(SAMPLE_FACILITIES, supplies)


def test_duplicate_supply_is_rejected():
    supplies = SAMPLE_SUPPLIES + [SAMPLE_SUPPLIES[0]]

    with pytest.raises(OptimizationInputError, match="listed twice"):
        optimize_shipments(SAMPLE_FACILITIES, supplies)


def test_no_facilities_is_rejected():
    with pytest.raises(OptimizationInputError, match="At least one facility"):
        optimize_shipments([], SAMPLE_SUPPLIES)


class TestVitalSafetyStockStage:
    """
    Stage 1b (added after the SCRUM-53 evaluation): vital safety stock is covered before
    any lower tier's expected demand. Hand-checkable: 10 kg, coverage 7 + 3 = 10 days.

        IV bags (vital):   1/day, sigma 2, 10 in stock -> expected demand covered (10),
                           full target 10 + 1.65 x 2 x sqrt(10) = 20.4 -> wants 11 more
        Gloves (essential): 1/day, sigma 0, 0 in stock  -> 10 short of expected demand
    Original order: gloves' expected demand (stage 2) beats IV safety stock (stage 4) -> 0 IV, 10 gloves.
    New order: IV safety stock (stage 1b) comes first -> 10 IV, 0 gloves.
    """

    facilities = [FacilityInput("Clinic", capacity_kg=10, lead_time_days=3)]
    supplies = [
        SupplyInput("Clinic", "IV bags", "vital", daily_demand=1, stock_on_hand=10, unit_weight_kg=1,
                    demand_std=2, stockout_probability=0.5),
        SupplyInput("Clinic", "Gloves", "essential", daily_demand=1, stock_on_hand=0, unit_weight_kg=1,
                    stockout_probability=0.5),
    ]

    def _quantities(self, **settings):
        result = optimize_shipments(self.facilities, self.supplies, SolverSettings(**settings))
        return {a.product: a.quantity for a in result.allocations}

    def test_vital_safety_stock_comes_before_lower_tiers_expected_demand(self):
        assert self._quantities() == {"IV bags": 10, "Gloves": 0}

    def test_original_order_is_still_available_for_comparison(self):
        assert self._quantities(protect_vital_safety_stock=False) == {"IV bags": 0, "Gloves": 10}

    def test_vital_expected_demand_still_comes_before_vital_safety_stock(self):
        """With a vital item short of its expected demand too, that shortfall is covered first."""
        supplies = [
            SupplyInput("Clinic", "IV bags", "vital", daily_demand=1, stock_on_hand=10, unit_weight_kg=1, demand_std=2),
            SupplyInput("Clinic", "Saline", "vital", daily_demand=1, stock_on_hand=0, unit_weight_kg=1),
        ]
        result = optimize_shipments(self.facilities, supplies, SolverSettings())
        quantities = {a.product: a.quantity for a in result.allocations}

        assert quantities == {"IV bags": 0, "Saline": 10}
