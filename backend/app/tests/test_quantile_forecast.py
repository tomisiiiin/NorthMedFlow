"""
Tests for the learned safety-stock quantiles (forecasting/quantile.py) and how
they reach the optimizer and the simulation.
"""

import random

import pytest

from forecasting.quantile import (
    FEATURE_COLUMNS,
    MIN_HISTORY_DAYS,
    QUANTILE_LEVELS,
    TIER_QUANTILE,
    normal_total_demand_quantile,
    quantile_features,
    train_quantile_model,
    training_rows,
)
from optimization.solver import FacilityInput, OptimizationInputError, SupplyInput, optimize_shipments


def noisy_series(seed, days=200, level=10.0, spike_every=9):
    rng = random.Random(seed)
    return [max(0, round(level * rng.gauss(1.0, 0.2) * (2.0 if d % spike_every == 0 else 1.0))) for d in range(days)]


@pytest.fixture(scope="module")
def model():
    return train_quantile_model([noisy_series(s) for s in range(12)])


class TestFeatures:
    def test_features_are_scale_free(self):
        """Pooling items of different volumes only works if features don't depend on the volume."""
        history = noisy_series(1, days=40)

        assert quantile_features(history, 13) == pytest.approx(quantile_features([3 * x for x in history], 13))

    def test_needs_28_days_of_history(self):
        with pytest.raises(ValueError, match=f"At least {MIN_HISTORY_DAYS}"):
            quantile_features([5] * 27, 13)

    def test_training_target_is_future_average_over_recent_average(self):
        """Flat 10/day, then 20/day: a window ending at the jump has target 20 / 10 = 2."""
        rows = training_rows([[10] * 28 + [20] * 13], horizons=(13,), stride=100)

        assert list(rows["target"]) == [2.0]
        assert set(FEATURE_COLUMNS) <= set(rows.columns)


class TestModel:
    def test_higher_service_level_means_more_stock(self, model):
        history = noisy_series(99, days=60)

        q80, q90, q95 = (model.total_demand_quantile(history, 13, q) for q in QUANTILE_LEVELS)

        assert q80 <= q90 <= q95

    def test_quantile_scales_with_the_item_volume(self, model):
        history = noisy_series(98, days=60)

        small = model.total_demand_quantile(history, 13, 0.95)
        large = model.total_demand_quantile([4 * x for x in history], 13, 0.95)

        assert large == pytest.approx(4 * small, rel=1e-6)

    def test_longer_horizon_means_more_total_demand(self, model):
        history = noisy_series(97, days=60)

        assert model.total_demand_quantile(history, 18, 0.95) > model.total_demand_quantile(history, 13, 0.95)

    def test_95th_percentile_covers_most_of_held_out_outcomes(self, model):
        """On series like the training data, the 95% quantile should cover ~95% of real 13-day totals."""
        covered = total = 0
        for seed in range(100, 110):
            values = noisy_series(seed)
            for end in range(MIN_HISTORY_DAYS, len(values) - 13, 5):
                predicted = model.total_demand_quantile(values[:end], 13, 0.95)
                covered += sum(values[end:end + 13]) <= predicted
                total += 1

        assert covered / total >= 0.85

    def test_too_little_history_gives_no_model(self):
        assert train_quantile_model([[5] * 30]) is None

    def test_normal_approximation_matches_the_optimizer_formula(self):
        """7-day average x H + z x population std of the last 28 days x sqrt(H)."""
        history = [2, 6] * 14

        assert normal_total_demand_quantile(history, 9, "vital") == pytest.approx(
            (sum(history[-7:]) / 7) * 9 + 1.65 * 2.0 * 3)

    def test_tier_service_levels_match_the_z_values(self):
        assert TIER_QUANTILE == {"vital": 0.95, "essential": 0.90, "non_essential": 0.80}


class TestSolverSafetyStockOverride:
    facilities = [FacilityInput("Clinic", capacity_kg=1000, lead_time_days=3)]

    def test_learned_safety_stock_replaces_the_normal_formula(self):
        """Coverage 10 days x 4/day = 40 expected; sigma would add more, the override adds exactly 7."""
        supply = SupplyInput("Clinic", "IV", "vital", daily_demand=4, stock_on_hand=0, unit_weight_kg=1,
                             demand_std=3, safety_stock_units=7)

        allocation = optimize_shipments(self.facilities, [supply]).allocations[0]

        assert allocation.full_target == pytest.approx(47)
        assert allocation.quantity == 47

    def test_negative_safety_stock_is_rejected(self):
        supply = SupplyInput("Clinic", "IV", "vital", daily_demand=4, stock_on_hand=0, unit_weight_kg=1,
                             safety_stock_units=-1)

        with pytest.raises(OptimizationInputError, match="safety_stock_units"):
            optimize_shipments(self.facilities, [supply])
