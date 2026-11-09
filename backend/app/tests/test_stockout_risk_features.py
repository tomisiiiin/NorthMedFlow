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
    to_feature_dict,
)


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
