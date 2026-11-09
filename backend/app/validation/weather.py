"""
Validation rules for weather_observations rows (real or synthetic).

Why this exists, specifically: we ran backend/scripts/pull_real_weather_data.py,
it completed without errors, and produced a file that parsed fine as CSV -
but 61.6% of the precipitation column was silently empty, because 3 of the
5 stations don't report it at all (see docs/build-log.md). "The script ran"
and "the data is usable" turned out to be two different claims. These
checks exist to catch that second kind of failure automatically - not just
"does the file have the right columns," but "does the data in those columns
actually look like real, usable weather data."

Reused by both the real (ECCC) and synthetic weather data, since they share
the same schema (see backend/scripts/generate_weather_data.py).
"""

import math
from datetime import datetime


def _is_missing(raw) -> bool:
    """
    True for anything that means "no value here" - None, empty string, or
    NaN. Needed because pandas represents a missing numeric cell as
    float('nan'), not None/"" - a plain `raw in (None, "")` check (what
    this module used before) silently lets NaN through into float(raw),
    which then fails the plausible-range check and gets reported as an
    "implausible" value instead of being recognized as the missing
    reading it actually is. Found while re-validating the real ECCC data
    for Week 7 - every one of its ~260 missing temperature readings was
    being misreported this way.
    """
    if raw is None or raw == "":
        return True
    if isinstance(raw, float) and math.isnan(raw):
        return True
    return False


KNOWN_COMMUNITIES = {"Iqaluit", "Yellowknife", "Whitehorse", "Inuvik", "Churchill"}

REQUIRED_FIELDS = [
    "location",
    "observed_at",
    "temperature_c",
    "precipitation_mm",
    "snowfall_cm",
    "wind_speed_kmh",
    "visibility_km",
    "weather_warning",
    "source",
]

# Generous Arctic bounds - anything outside this is almost certainly a unit
# or parsing bug (e.g. Fahrenheit mixed in, or a misread column), not an
# actual temperature reading anywhere in Canada.
PLAUSIBLE_TEMP_RANGE_C = (-60, 40)

NON_NEGATIVE_FIELDS = ["precipitation_mm", "snowfall_cm", "wind_speed_kmh"]

# Why 50%: our actual cleaned data runs 2-13% missing per field, which is
# normal for real sensors (maintenance gaps, icing, etc). A field missing
# more than half its values isn't "a bit gappy," it's a sign the whole
# field isn't being collected for that source - exactly the bug we found
# with precipitation at 3 of the 5 original stations.
MAX_MISSING_RATE = 0.5

# Fields we've already investigated and knowingly accepted as structurally
# sparse in the real ECCC data (see docs/build-log.md, 2026-10-09/10 entry):
#   - snowfall_cm: most automated Northern stations don't report daily new
#     snowfall at all (that traditionally needed a human with a ruler).
#   - wind_speed_kmh: ECCC's daily product only has max-gust, not an
#     average, and gust events aren't recorded every day.
# These are exempted from the missing-rate check below, on purpose, so the
# tests reflect a decision we already made rather than re-flagging it every
# run. If a *new* field starts showing up here, that's not an accepted gap
# yet - it should fail until someone looks at it and decides the same way.
FIELDS_WITH_KNOWN_GAPS = {"snowfall_cm", "wind_speed_kmh"}


def validate_weather_rows(rows: list[dict]) -> list[str]:
    """
    Checks a list of weather_observations-shaped rows (as from csv.DictReader)
    against the rules above. Returns a list of human-readable problems found;
    an empty list means the data passed every check.
    """
    problems: list[str] = []

    if not rows:
        return ["No rows provided - nothing to validate."]

    problems += _check_required_fields(rows)
    problems += _check_known_communities(rows)
    problems += _check_temperature_range(rows)
    problems += _check_non_negative_fields(rows)
    problems += _check_observed_at_parses(rows)
    problems += _check_missing_rate_per_field_per_location(rows)

    return problems


def _check_required_fields(rows: list[dict]) -> list[str]:
    missing_columns = [f for f in REQUIRED_FIELDS if f not in rows[0]]
    if missing_columns:
        return [f"Missing required column(s): {', '.join(missing_columns)}"]
    return []


def _check_known_communities(rows: list[dict]) -> list[str]:
    unknown = {r["location"] for r in rows if r.get("location") not in KNOWN_COMMUNITIES}
    if unknown:
        return [f"Row(s) with unrecognized location(s): {', '.join(sorted(unknown))}"]
    return []


def _check_temperature_range(rows: list[dict]) -> list[str]:
    low, high = PLAUSIBLE_TEMP_RANGE_C
    problems = []
    for row in rows:
        raw = row.get("temperature_c")
        if _is_missing(raw):
            continue
        value = float(raw)
        if not (low <= value <= high):
            problems.append(
                f"Implausible temperature_c={value} at {row.get('location')} "
                f"on {row.get('observed_at')} (expected {low} to {high})"
            )
    return problems


def _check_non_negative_fields(rows: list[dict]) -> list[str]:
    problems = []
    for row in rows:
        for field in NON_NEGATIVE_FIELDS:
            raw = row.get(field)
            if _is_missing(raw):
                continue
            if float(raw) < 0:
                problems.append(
                    f"Negative {field}={raw} at {row.get('location')} "
                    f"on {row.get('observed_at')} (should never be negative)"
                )
    return problems


def _check_observed_at_parses(rows: list[dict]) -> list[str]:
    problems = []
    for row in rows:
        raw = row.get("observed_at")
        try:
            datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            problems.append(f"observed_at does not parse as a date: {raw!r}")
    return problems


def _check_missing_rate_per_field_per_location(rows: list[dict]) -> list[str]:
    """The check that would have caught the original precipitation bug."""
    problems = []
    locations = {r["location"] for r in rows}
    numeric_fields = ["temperature_c", "precipitation_mm", "snowfall_cm", "wind_speed_kmh"]

    for location in locations:
        location_rows = [r for r in rows if r["location"] == location]
        for field in numeric_fields:
            if field in FIELDS_WITH_KNOWN_GAPS:
                continue
            missing = sum(1 for r in location_rows if _is_missing(r.get(field)))
            rate = missing / len(location_rows)
            if rate > MAX_MISSING_RATE:
                problems.append(
                    f"{location}: {field} is {rate:.0%} missing (over the "
                    f"{MAX_MISSING_RATE:.0%} threshold) - likely means this "
                    f"source isn't actually reporting this field, not just "
                    f"normal sensor gaps"
                )
    return problems
