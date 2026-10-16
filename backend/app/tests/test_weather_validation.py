"""
Tests for app/validation/weather.py - see that module's docstring for why
these checks exist (short version: a script can run successfully and still
produce broken data, as happened with our first real-weather-data pull).

Uses small hand-written sample rows rather than the actual pulled CSV, so
these tests run the same way for anyone - they don't depend on having run
pull_real_weather_data.py locally (data/ is gitignored, Aditi and any
grader wouldn't have that file). A separate test at the bottom checks the
real file too, but skips rather than fails if it isn't present.
"""

import csv
from pathlib import Path

from app.validation.weather import validate_weather_rows


def make_row(**overrides) -> dict:
    """A single known-good row, with any fields overridden for a specific test."""
    row = {
        "location": "Iqaluit",
        "observed_at": "2025-01-01T00:00:00Z",
        "temperature_c": "-26.3",
        "precipitation_mm": "0.5",
        "snowfall_cm": "1.0",
        "wind_speed_kmh": "20",
        "visibility_km": "",
        "weather_warning": "",
        "source": "Environment and Climate Change Canada (ECCC) Historical Climate Data",
    }
    row.update(overrides)
    return row


def test_clean_data_passes_with_no_problems():
    rows = [make_row(), make_row(observed_at="2025-01-02T00:00:00Z")]

    problems = validate_weather_rows(rows)

    assert problems == []


def test_empty_row_list_is_flagged_rather_than_silently_passing():
    # An empty result set "passing" validation would hide a pipeline that
    # ran but produced nothing - that should be loud, not silent.
    problems = validate_weather_rows([])

    assert problems != []


def test_missing_required_column_is_caught():
    row = make_row()
    del row["source"]

    problems = validate_weather_rows([row])

    assert any("source" in p for p in problems)


def test_unrecognized_location_is_caught():
    rows = [make_row(location="Gander")]

    problems = validate_weather_rows(rows)

    assert any("Gander" in p for p in problems)


def test_implausible_temperature_is_caught():
    # e.g. a Fahrenheit value accidentally left unconverted
    rows = [make_row(temperature_c="98.6")]

    problems = validate_weather_rows(rows)

    assert any("temperature_c" in p for p in problems)


def test_negative_precipitation_is_caught():
    rows = [make_row(precipitation_mm="-2.0")]

    problems = validate_weather_rows(rows)

    assert any("precipitation_mm" in p for p in problems)


def test_unparseable_date_is_caught():
    rows = [make_row(observed_at="not-a-date")]

    problems = validate_weather_rows(rows)

    assert any("observed_at" in p for p in problems)


def test_field_missing_over_threshold_is_caught():
    """
    This reproduces the actual bug found in pull_real_weather_data.py's
    first run: a field that's technically present in the schema but empty
    for almost every row at a given location, because that data source
    doesn't report it - not random sensor gaps, a structural gap.
    """
    rows = [
        make_row(precipitation_mm="" if i % 10 != 0 else "0.5")  # 90% missing
        for i in range(20)
    ]

    problems = validate_weather_rows(rows)

    assert any("precipitation_mm" in p and "missing" in p for p in problems)


def test_known_gap_fields_are_exempt_from_missing_rate_check():
    # snowfall_cm and wind_speed_kmh are documented, already-accepted gaps
    # (see docs/build-log.md) - 100% missing shouldn't fail the suite.
    rows = [make_row(snowfall_cm="", wind_speed_kmh="") for _ in range(20)]

    problems = validate_weather_rows(rows)

    assert problems == []


def test_a_new_unexpected_field_gap_still_fails():
    # Confirms the exemption above is specific to the 2 known fields, not a
    # blanket "missing data is fine" - a field NOT on the known-gaps list
    # (e.g. temperature_c) should still trip the check if it goes missing
    # at this rate, since that would be a new, unreviewed problem.
    rows = [
        make_row(temperature_c="" if i % 10 != 0 else "-20")  # 90% missing
        for i in range(20)
    ]

    problems = validate_weather_rows(rows)

    assert any("temperature_c" in p and "missing" in p for p in problems)


def test_missing_rate_under_threshold_is_not_flagged():
    # A couple of gaps out of many rows is normal for real sensors and
    # shouldn't trip the check - only a structural gap should.
    rows = [
        make_row(precipitation_mm="" if i == 0 else "0.5")  # 1/20 = 5% missing
        for i in range(20)
    ]

    problems = validate_weather_rows(rows)

    assert problems == []


def test_real_pulled_data_passes_validation_if_present():
    """
    Checks the actual file produced by pull_real_weather_data.py, if it
    exists locally. Skips (doesn't fail) when it's absent, since data/ is
    gitignored and most people running this suite won't have pulled it.
    """
    real_file = (
        Path(__file__).resolve().parents[3]
        / "data"
        / "real_weather_observations_2023_2025.csv"
    )

    if not real_file.exists():
        import pytest

        pytest.skip(f"{real_file} not present locally - run pull_real_weather_data.py first")

    with open(real_file, newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))

    problems = validate_weather_rows(rows)

    assert problems == [], "Problems found in the real weather data:\n" + "\n".join(problems)
