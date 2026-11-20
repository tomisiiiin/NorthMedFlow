"""
Tests for backend/risk/features.py - the stockout-risk classifier's
feature engineering and labeling. See that module's docstring for why the
label is deliberately derived from app/scoring.py's existing buffer_days
rule rather than a separate, new definition of "at risk."
"""

import pytest

from risk.features import (
    CRITICALITY_RANK,
    MIN_HISTORY_DAYS,
    build_feature_row,
    compute_usage_statistics,
    outcome_label,
    realized_demand,
    to_feature_dict,
)
from risk.label_evaluation import test_rows as held_out_rows
from risk.label_evaluation import training_rows


class TestOutcomeLabel:
    """SCRUM-53 follow-up: the label is what actually happened, not the buffer rule."""

    def test_realized_demand_sums_the_next_days_with_fractional_days_pro_rata(self):
        assert realized_demand([10, 20, 30, 40], 2.5) == 10 + 20 + 0.5 * 30

    def test_realized_demand_needs_enough_future_days(self):
        with pytest.raises(ValueError, match="Need 3 future days"):
            realized_demand([10, 20], 2.5)

    def test_at_risk_when_realized_usage_uses_up_the_stock(self):
        assert outcome_label(quantity_on_hand=50, future_quantities=[10] * 5, delivery_time_days=5) == 1
        assert outcome_label(quantity_on_hand=51, future_quantities=[10] * 5, delivery_time_days=5) == 0

    def test_outcome_label_can_disagree_with_the_rule(self):
        """Flat 10/day history, 60 in stock, 5-day delivery: the rule says safe (6 days > 5).
        But usage then jumps to 20/day and the stock runs out - only the outcome label sees that."""
        history = [10] * 20
        common = dict(facility="F", product="P", quantity_on_hand=60, reorder_point=0,
                      delivery_time_days=5, criticality="vital", daily_quantities=history)

        rule = build_feature_row(**common)
        outcome = build_feature_row(**common, future_quantities=[20] * 5)

        assert (rule.at_risk, rule.label_source) == (0, "rule")
        assert (outcome.at_risk, outcome.label_source) == (1, "outcome")
        assert to_feature_dict(rule) == to_feature_dict(outcome)  # same features, different truth


class TestChronologicalLabelEvaluation:
    def test_training_never_looks_past_the_split_and_testing_starts_at_it(self):
        """Usage is 1 before day 40 and 100 after: if training saw anything past day 40, a
        breakeven-sized stock would show up as a stockout in its labels."""
        series = {("F", "P"): [1] * 40 + [100] * 40}

        train = training_rows(series, {"P": "vital"}, lead_time_days=5, split_day=40, label="outcome")
        test = held_out_rows(series, {"P": "vital"}, lead_time_days=5, split_day=40, seed=1)

        assert not train.empty and not test.empty
        multiplier_above_one = train[train["quantity_on_hand"] > train["avg_usage"] * 5]
        assert (multiplier_above_one["at_risk"] == 0).all()
        assert test["at_risk"].sum() > 0  # the jump after the split is only in the test labels


class TestComputeUsageStatistics:
    def test_requires_minimum_history(self):
        with pytest.raises(ValueError):
            compute_usage_statistics([10] * (MIN_HISTORY_DAYS - 1))

    def test_avg_usage_is_the_recent_7_day_average(self):
        # 7 older days of 5, then 7 recent days of 10 - avg_usage should
        # reflect only the recent window, not the whole history.
        history = [5] * 7 + [10] * 7
        stats = compute_usage_statistics(history)

        assert stats["avg_usage"] == pytest.approx(10.0)

    def test_positive_trend_when_usage_is_climbing(self):
        history = [5] * 7 + [10] * 7  # recent average (10) > older average (5)
        stats = compute_usage_statistics(history)

        assert stats["usage_trend"] > 0

    def test_negative_trend_when_usage_is_falling(self):
        history = [10] * 7 + [5] * 7  # recent average (5) < older average (10)
        stats = compute_usage_statistics(history)

        assert stats["usage_trend"] < 0

    def test_zero_trend_when_usage_is_flat(self):
        history = [8] * MIN_HISTORY_DAYS
        stats = compute_usage_statistics(history)

        assert stats["usage_trend"] == pytest.approx(0.0)
        assert stats["usage_std"] == pytest.approx(0.0)

    def test_trend_does_not_divide_by_zero_when_older_window_is_all_zero(self):
        # A product with no usage at all in the older window (e.g. newly
        # stocked) shouldn't crash - older_avg == 0 is guarded, not a
        # ZeroDivisionError.
        history = [0] * 7 + [5] * 7

        stats = compute_usage_statistics(history)

        assert stats["usage_trend"] == 0.0

    def test_usage_std_reflects_volatility(self):
        steady = compute_usage_statistics([10] * MIN_HISTORY_DAYS)
        volatile = compute_usage_statistics([0, 20] * (MIN_HISTORY_DAYS // 2))

        assert volatile["usage_std"] > steady["usage_std"]


class TestBuildFeatureRow:
    def _history(self, daily_usage=10):
        return [daily_usage] * MIN_HISTORY_DAYS

    def test_at_risk_when_buffer_is_at_or_below_zero(self):
        # avg_usage=10/day, quantity_on_hand=20 -> 2 days remaining;
        # delivery takes 5 days -> buffer = 2 - 5 = -3 (at risk)
        row = build_feature_row(
            facility="Iqaluit",
            product="N95 Respirators",
            quantity_on_hand=20,
            reorder_point=50,
            delivery_time_days=5,
            criticality="vital",
            daily_quantities=self._history(daily_usage=10),
        )

        assert row.at_risk == 1

    def test_not_at_risk_when_buffer_is_positive(self):
        # avg_usage=10/day, quantity_on_hand=200 -> 20 days remaining;
        # delivery takes 5 days -> buffer = 15 (comfortably covered)
        row = build_feature_row(
            facility="Iqaluit",
            product="N95 Respirators",
            quantity_on_hand=200,
            reorder_point=50,
            delivery_time_days=5,
            criticality="vital",
            daily_quantities=self._history(daily_usage=10),
        )

        assert row.at_risk == 0

    def test_at_risk_at_exactly_zero_buffer(self):
        # avg_usage=10/day, quantity_on_hand=50 -> 5 days remaining;
        # delivery takes exactly 5 days -> buffer = 0, which scoring.py's
        # rule treats as at-risk (stock runs out AT OR BEFORE resupply).
        row = build_feature_row(
            facility="Iqaluit",
            product="N95 Respirators",
            quantity_on_hand=50,
            reorder_point=10,
            delivery_time_days=5,
            criticality="essential",
            daily_quantities=self._history(daily_usage=10),
        )

        assert row.at_risk == 1

    def test_quantity_on_hand_is_synthetic_flag_defaults_to_false(self):
        row = build_feature_row(
            facility="Iqaluit",
            product="N95 Respirators",
            quantity_on_hand=200,
            reorder_point=50,
            delivery_time_days=5,
            criticality="vital",
            daily_quantities=self._history(),
        )

        assert row.quantity_on_hand_is_synthetic is False

    def test_quantity_on_hand_is_synthetic_flag_can_be_set(self):
        row = build_feature_row(
            facility="Iqaluit",
            product="N95 Respirators",
            quantity_on_hand=75,
            reorder_point=50,
            delivery_time_days=5,
            criticality="vital",
            daily_quantities=self._history(),
            quantity_on_hand_is_synthetic=True,
        )

        assert row.quantity_on_hand_is_synthetic is True


class TestToFeatureDict:
    def test_encodes_criticality_as_its_ordinal_rank(self):
        row = build_feature_row(
            facility="Iqaluit",
            product="N95 Respirators",
            quantity_on_hand=200,
            reorder_point=50,
            delivery_time_days=5,
            criticality="vital",
            daily_quantities=[10] * MIN_HISTORY_DAYS,
        )

        features = to_feature_dict(row)

        assert features["criticality_rank"] == CRITICALITY_RANK["vital"]

    def test_vital_essential_non_essential_rank_in_that_order(self):
        assert CRITICALITY_RANK["vital"] > CRITICALITY_RANK["essential"] > CRITICALITY_RANK["non_essential"]

    def test_unrecognized_criticality_falls_back_safely(self):
        row = build_feature_row(
            facility="Iqaluit",
            product="Unlabeled Product",
            quantity_on_hand=200,
            reorder_point=50,
            delivery_time_days=5,
            criticality="not-a-real-value",
            daily_quantities=[10] * MIN_HISTORY_DAYS,
        )

        features = to_feature_dict(row)

        assert features["criticality_rank"] == CRITICALITY_RANK["essential"]

    def test_does_not_leak_facility_product_or_the_synthetic_flag_as_a_feature(self):
        # These are identifying/metadata fields, not something a model
        # should train on - facility/product names have no business being
        # numeric features, and whether a row's stock level is synthetic
        # wouldn't exist as information at real prediction time.
        row = build_feature_row(
            facility="Iqaluit",
            product="N95 Respirators",
            quantity_on_hand=200,
            reorder_point=50,
            delivery_time_days=5,
            criticality="vital",
            daily_quantities=[10] * MIN_HISTORY_DAYS,
        )

        features = to_feature_dict(row)

        assert "facility" not in features
        assert "product" not in features
        assert "quantity_on_hand_is_synthetic" not in features
        assert "at_risk" not in features
