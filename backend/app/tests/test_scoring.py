"""
Tests for app/scoring.py - see that module's docstring for the reasoning
behind the formula itself. These tests focus on the edge cases that would
actually break a naive version of this formula: zero usage, zero/negative
buffer, and whether criticality weighting changes the outcome the way it
should.
"""

from app.scoring import (
    PriorityInput,
    calculate_buffer_days,
    calculate_days_remaining,
    calculate_priority_score,
    rank_supplies,
    score_supply,
)


def test_days_remaining_basic_division():
    assert calculate_days_remaining(quantity_on_hand=100, average_daily_usage=5) == 20


def test_days_remaining_is_infinite_when_usage_is_zero():
    # Not "about to run out" - it isn't being consumed at all.
    assert calculate_days_remaining(quantity_on_hand=100, average_daily_usage=0) == float("inf")


def test_days_remaining_is_infinite_when_usage_is_negative():
    # Shouldn't happen with real data, but a bad row shouldn't crash this.
    assert calculate_days_remaining(quantity_on_hand=100, average_daily_usage=-1) == float("inf")


def test_buffer_days_positive_when_resupply_beats_stockout():
    buffer = calculate_buffer_days(days_remaining=20, delivery_time_days=5)
    assert buffer == 15


def test_buffer_days_negative_when_stockout_beats_resupply():
    buffer = calculate_buffer_days(days_remaining=5, delivery_time_days=20)
    assert buffer == -15


def test_buffer_days_propagates_infinite_days_remaining():
    buffer = calculate_buffer_days(days_remaining=float("inf"), delivery_time_days=5)
    assert buffer == float("inf")


def test_priority_score_higher_when_buffer_is_more_negative():
    # More overdue (bigger negative buffer) should score higher (more urgent).
    close_call = calculate_priority_score(buffer_days=-2, criticality="essential")
    already_late = calculate_priority_score(buffer_days=-20, criticality="essential")

    assert already_late > close_call


def test_priority_score_handles_zero_buffer_without_error():
    # The case a division-based formula would choke on.
    score = calculate_priority_score(buffer_days=0, criticality="essential")
    assert score == 20  # essential weight (2) * scale (10) - 0


def test_vital_outranks_essential_at_the_same_buffer():
    vital = calculate_priority_score(buffer_days=-5, criticality="vital")
    essential = calculate_priority_score(buffer_days=-5, criticality="essential")

    assert vital > essential


def test_essential_outranks_non_essential_at_the_same_buffer():
    essential = calculate_priority_score(buffer_days=-5, criticality="essential")
    non_essential = calculate_priority_score(buffer_days=-5, criticality="non_essential")

    assert essential > non_essential


def test_unknown_criticality_falls_back_to_default_instead_of_crashing():
    fallback = calculate_priority_score(buffer_days=-5, criticality="made_up_value")
    default = calculate_priority_score(buffer_days=-5, criticality="essential")

    assert fallback == default


def test_never_used_supply_gets_lowest_possible_priority():
    score = calculate_priority_score(buffer_days=float("inf"), criticality="vital")
    assert score == float("-inf")


def test_score_supply_runs_the_full_pipeline():
    item = PriorityInput(
        facility="Iqaluit",
        product="N95 Respirators",
        quantity_on_hand=10,
        average_daily_usage=2,
        delivery_time_days=10,
        criticality="vital",
    )

    result = score_supply(item)

    assert result.days_remaining == 5
    assert result.buffer_days == -5  # 5 days of stock, 10 days until resupply
    assert result.priority_score == 35  # (3 * 10) - (-5)


def test_rank_supplies_orders_most_urgent_first():
    urgent = PriorityInput(
        facility="Inuvik", product="Insulin",
        quantity_on_hand=2, average_daily_usage=2, delivery_time_days=14,
        criticality="vital",
    )
    comfortable = PriorityInput(
        facility="Churchill", product="Adhesive Bandages",
        quantity_on_hand=500, average_daily_usage=5, delivery_time_days=7,
        criticality="non_essential",
    )

    ranked = rank_supplies([comfortable, urgent])

    assert ranked[0].product == "Insulin"
    assert ranked[1].product == "Adhesive Bandages"


def test_zero_stock_produces_zero_days_remaining():
    assert calculate_days_remaining(
        quantity_on_hand=0,
        average_daily_usage=5,
    ) == 0


def test_longer_delivery_time_increases_priority_score():
    fast_delivery = PriorityInput(
        facility="Iqaluit",
        product="Insulin",
        quantity_on_hand=20,
        average_daily_usage=2,
        delivery_time_days=5,
        criticality="essential",
    )
    slow_delivery = PriorityInput(
        facility="Iqaluit",
        product="Insulin",
        quantity_on_hand=20,
        average_daily_usage=2,
        delivery_time_days=12,
        criticality="essential",
    )

    fast_result = score_supply(fast_delivery)
    slow_result = score_supply(slow_delivery)

    assert slow_result.buffer_days < fast_result.buffer_days
    assert slow_result.priority_score > fast_result.priority_score
    assert slow_result.priority_score - fast_result.priority_score == 7


def test_zero_delivery_time_uses_days_remaining_as_buffer():
    buffer = calculate_buffer_days(
        days_remaining=8,
        delivery_time_days=0,
    )

    assert buffer == 8


def test_default_criticality_matches_essential():
    default_score = calculate_priority_score(buffer_days=5)
    essential_score = calculate_priority_score(
        buffer_days=5,
        criticality="essential",
    )

    assert default_score == essential_score


def test_rank_supplies_returns_empty_list_for_empty_input():
    assert rank_supplies([]) == []


def test_vital_supply_can_outrank_more_urgent_essential_supply():
    vital = PriorityInput(
        facility="Iqaluit",
        product="Vital Supply",
        quantity_on_hand=20,
        average_daily_usage=2,
        delivery_time_days=5,
        criticality="vital",
    )
    essential = PriorityInput(
        facility="Inuvik",
        product="Essential Supply",
        quantity_on_hand=10,
        average_daily_usage=2,
        delivery_time_days=9,
        criticality="essential",
    )

    ranked = rank_supplies([essential, vital])

    assert ranked[0].product == "Vital Supply"
    assert ranked[0].priority_score == 25
    assert ranked[1].product == "Essential Supply"
    assert ranked[1].priority_score == 24
