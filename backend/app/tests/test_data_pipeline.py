from datetime import date

from backend.scripts.generate_usage_data import (
    date_range,
    seasonal_factor,
    weekday_factor,
    generate_usage,
)


def test_date_range_includes_start_and_end():
    dates = list(
        date_range(
            date(2025, 1, 1),
            date(2025, 1, 3),
        )
    )

    assert dates == [
        date(2025, 1, 1),
        date(2025, 1, 2),
        date(2025, 1, 3),
    ]


def test_seasonal_factor_is_positive():
    value = seasonal_factor(date(2025, 1, 1))

    assert value > 0


def test_weekday_factor_is_lower_on_weekend():
    weekday = weekday_factor(date(2025, 1, 3))  # Friday
    weekend = weekday_factor(date(2025, 1, 4))  # Saturday

    assert weekday == 1.00
    assert weekend == 0.90


def test_generate_usage_returns_positive_integer():
    usage = generate_usage(
        facility_multiplier=1.0,
        product_baseline=20,
        current_date=date(2025, 1, 1),
    )

    assert isinstance(usage, int)
    assert usage >= 1