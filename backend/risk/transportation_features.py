
"""
Feature preparation for the transportation-disruption risk baseline.

Uses community-level historical ECCC weather observations. This module
does not train on synthetic transport-condition labels or claim to predict
actual route-specific disruptions.

ECCC's wind_speed_kmh field represents maximum daily wind gust, not
sustained wind speed. Missing readings are never treated as zero.
"""

import math
from dataclasses import dataclass
from typing import Any


KNOWN_COMMUNITIES = {
    "Iqaluit",
    "Yellowknife",
    "Whitehorse",
    "Inuvik",
    "Churchill",
}

# Snowfall is excluded because four of the five communities have no
# snowfall observations. Visibility and weather warnings are also absent.
CORE_WEATHER_FIELDS = (
    "temperature_c",
    "precipitation_mm",
)

OPTIONAL_WEATHER_FIELDS = (
    "wind_speed_kmh",  # ECCC maximum daily wind gust
)


def is_missing(value: Any) -> bool:
    """Recognize None, empty strings, and floating-point NaN."""
    if value is None or value == "":
        return True

    if isinstance(value, float) and math.isnan(value):
        return True

    return False


def to_float_or_none(value: Any) -> float | None:
    """Convert a usable numeric value to float; preserve missing values."""
    if is_missing(value):
        return None

    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"Expected a numeric weather value, got {value!r}")

    if not math.isfinite(result):
        return None

    return result


@dataclass(frozen=True)
class TransportationFeatureRow:
    """Cleaned weather inputs for one community observation."""

    community: str
    observed_at: str
    temperature_c: float | None
    precipitation_mm: float | None
    max_wind_gust_kmh: float | None
    missing_fields: tuple[str, ...]
    data_coverage: float


def build_feature_row(row: dict) -> TransportationFeatureRow:
    """
    Prepare one weather observation for transportation-risk assessment.

    Missing weather values remain None. They are not replaced with zero.
    Data coverage measures the proportion of the three supported weather
    fields that have usable observations.
    """
    community = row.get("location")

    if community not in KNOWN_COMMUNITIES:
        raise ValueError(f"Unrecognized community: {community!r}")

    observed_at = row.get("observed_at")
    if is_missing(observed_at):
        raise ValueError("observed_at is required")

    temperature = to_float_or_none(row.get("temperature_c"))
    precipitation = to_float_or_none(row.get("precipitation_mm"))
    wind_gust = to_float_or_none(row.get("wind_speed_kmh"))

    if temperature is not None and not -60 <= temperature <= 40:
        raise ValueError("temperature_c must be between -60 and 40")

    if precipitation is not None and precipitation < 0:
        raise ValueError("precipitation_mm cannot be negative")

    if wind_gust is not None and wind_gust < 0:
        raise ValueError("maximum daily wind gust cannot be negative")

    values = {
        "temperature_c": temperature,
        "precipitation_mm": precipitation,
        "max_wind_gust_kmh": wind_gust,
    }

    missing_fields = tuple(
        field for field, value in values.items() if value is None
    )

    data_coverage = (
        len(values) - len(missing_fields)
    ) / len(values)

    return TransportationFeatureRow(
        community=community,
        observed_at=str(observed_at),
        temperature_c=temperature,
        precipitation_mm=precipitation,
        max_wind_gust_kmh=wind_gust,
        missing_fields=missing_fields,
        data_coverage=data_coverage,
    )


# Provisional heuristic thresholds for the baseline.
# These are scenario assumptions, not validated safety limits.
EXTREME_COLD_THRESHOLD_C = -30.0
HEAVY_PRECIPITATION_THRESHOLD_MM = 10.0
STRONG_WIND_GUST_THRESHOLD_KMH = 60.0


@dataclass(frozen=True)
class TransportationRiskResult:
    """Weather-based transportation disruption risk assessment."""

    risk_level: str
    risk_score: int
    triggered_factors: tuple[str, ...]
    missing_fields: tuple[str, ...]
    data_coverage: float
    explanation: str


def assess_transportation_risk(
    features: TransportationFeatureRow,
) -> TransportationRiskResult:
    """
    Assess weather-related transportation risk using transparent rules.

    Each triggered weather factor contributes one point:
      - Extreme cold: 1
      - Heavy precipitation: 1
      - Strong maximum daily wind gust: 1

    The score is a heuristic indicator, not a probability of disruption.
    """
    triggered_factors = []

    if (
        features.temperature_c is not None
        and features.temperature_c <= EXTREME_COLD_THRESHOLD_C
    ):
        triggered_factors.append("extreme_cold")

    if (
        features.precipitation_mm is not None
        and features.precipitation_mm >= HEAVY_PRECIPITATION_THRESHOLD_MM
    ):
        triggered_factors.append("heavy_precipitation")

    if (
        features.max_wind_gust_kmh is not None
        and features.max_wind_gust_kmh >= STRONG_WIND_GUST_THRESHOLD_KMH
    ):
        triggered_factors.append("strong_wind_gust")

    risk_score = len(triggered_factors)

    core_inputs_complete = (
        features.temperature_c is not None
        and features.precipitation_mm is not None
    )

    if risk_score >= 2:
        risk_level = "high"
        explanation = "Multiple adverse weather indicators were observed."

    elif risk_score == 1:
        risk_level = "moderate"
        explanation = "One adverse weather indicator was observed."

    elif not core_inputs_complete:
        risk_level = "unknown"
        explanation = (
            "Insufficient core weather observations to assess "
            "transportation risk."
        )

    else:
        risk_level = "low"
        explanation = "No configured adverse weather indicators were observed."

    if features.missing_fields:
        explanation += (
            " Assessment is incomplete because some weather readings "
            "are missing."
        )

    return TransportationRiskResult(
        risk_level=risk_level,
        risk_score=risk_score,
        triggered_factors=tuple(triggered_factors),
        missing_fields=features.missing_fields,
        data_coverage=features.data_coverage,
        explanation=explanation,
    )

