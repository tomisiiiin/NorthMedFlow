
import random
from datetime import date

from scripts.generate_usage_data import (
    FACILITIES,
    PRODUCTS,
    date_range,
    seasonal_factor,
    weekday_factor,
    generate_usage,
    generate_records,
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
    weekday = weekday_factor(date(2025, 1, 3))
    weekend = weekday_factor(date(2025, 1, 4))

    assert weekday == 1.00
    assert weekend == 0.90


def test_generate_usage_returns_positive_integer():
    usage = generate_usage(
        facility_multiplier=1.0,
        product_baseline=20,
        current_date=date(2025, 1, 1),
        rng=random.Random(42),
    )

    assert isinstance(usage, int)
    assert usage >= 1


def test_generate_records_returns_expected_count():
    records = generate_records()

    expected_count = (
        len(FACILITIES)
        * len(PRODUCTS)
        * 365
    )

    assert len(records) == expected_count
    assert len(records) == 36500


def test_generate_records_is_reproducible():
    first_run = generate_records(seed=42)
    second_run = generate_records(seed=42)

    assert first_run == second_run


def test_different_seeds_generate_different_records():
    first_run = generate_records(seed=42)
    second_run = generate_records(seed=100)

    assert first_run != second_run


def test_generated_records_have_positive_quantities():
    records = generate_records()

    assert all(
        isinstance(record["quantity_used"], int)
        and record["quantity_used"] > 0
        for record in records
    )


def test_generated_records_have_no_duplicates():
    records = generate_records()

    combinations = [
        (
            record["facility_name"],
            record["product_name"],
            record["usage_date"],
        )
        for record in records
    ]

    assert len(combinations) == len(set(combinations))


def test_generated_records_cover_all_facilities_and_products():
    records = generate_records()

    facilities = {
        record["facility_name"]
        for record in records
    }

    products = {
        record["product_name"]
        for record in records
    }

    assert facilities == set(FACILITIES.keys())
    assert products == set(PRODUCTS.keys())

def test_generated_records_cover_full_date_range():
    records = generate_records()

    dates = {record["usage_date"] for record in records}

    assert min(dates) == "2025-01-01"
    assert max(dates) == "2025-12-31"
    assert len(dates) == 365
