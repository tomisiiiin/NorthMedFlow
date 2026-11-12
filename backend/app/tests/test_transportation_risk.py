from risk.transportation_features import assess_transportation_risk

import math

import pytest

from risk.transportation_features import (
    build_feature_row,
    is_missing,
    to_float_or_none,
)


def make_weather_row(**overrides):
    """A valid weather observation with optional overridden values."""
    row = {
        "location": "Iqaluit",
        "observed_at": "2025-01-01T00:00:00Z",
        "temperature_c": -26.3,
        "precipitation_mm": 0.5,
        "wind_speed_kmh": 40.0,
    }
    row.update(overrides)
    return row


class TestMissingValues:
    def test_none_is_missing(self):
        assert is_missing(None) is True

    def test_empty_string_is_missing(self):
        assert is_missing("") is True

    def test_nan_is_missing(self):
        assert is_missing(float("nan")) is True

    def test_zero_is_not_missing(self):
        assert is_missing(0) is False

    def test_missing_numeric_value_remains_none(self):
        assert to_float_or_none(None) is None

    def test_numeric_string_is_converted(self):
        assert to_float_or_none("12.5") == pytest.approx(12.5)


class TestBuildFeatureRow:
    def test_builds_feature_row_with_valid_values(self):
        row = build_feature_row(make_weather_row())

        assert row.community == "Iqaluit"
        assert row.temperature_c == pytest.approx(-26.3)
        assert row.precipitation_mm == pytest.approx(0.5)
        assert row.max_wind_gust_kmh == pytest.approx(40.0)
        assert row.missing_fields == ()
        assert row.data_coverage == pytest.approx(1.0)

    def test_missing_wind_gust_is_not_replaced_with_zero(self):
        row = build_feature_row(
            make_weather_row(wind_speed_kmh=None)
        )

        assert row.max_wind_gust_kmh is None
        assert "max_wind_gust_kmh" in row.missing_fields

    def test_missing_values_reduce_data_coverage(self):
        row = build_feature_row(
            make_weather_row(
                temperature_c=None,
                wind_speed_kmh=None,
            )
        )

        assert row.data_coverage == pytest.approx(1 / 3)
        assert len(row.missing_fields) == 2

    def test_all_missing_weather_values_have_zero_coverage(self):
        row = build_feature_row(
            make_weather_row(
                temperature_c=None,
                precipitation_mm=None,
                wind_speed_kmh=None,
            )
        )

        assert row.data_coverage == 0.0
        assert len(row.missing_fields) == 3

    def test_pandas_nan_is_treated_as_missing(self):
        row = build_feature_row(
            make_weather_row(
                temperature_c=float("nan")
            )
        )

        assert row.temperature_c is None
        assert "temperature_c" in row.missing_fields

    def test_unknown_community_is_rejected(self):
        with pytest.raises(ValueError, match="Unrecognized community"):
            build_feature_row(make_weather_row(location="Gander"))

    def test_missing_observation_time_is_rejected(self):
        with pytest.raises(ValueError, match="observed_at is required"):
            build_feature_row(make_weather_row(observed_at=None))

    def test_temperature_outside_plausible_range_is_rejected(self):
        with pytest.raises(ValueError, match="temperature_c"):
            build_feature_row(make_weather_row(temperature_c=98.6))

    def test_negative_precipitation_is_rejected(self):
        with pytest.raises(ValueError, match="precipitation_mm"):
            build_feature_row(make_weather_row(precipitation_mm=-2))

    def test_negative_wind_gust_is_rejected(self):
        with pytest.raises(ValueError, match="wind gust"):
            build_feature_row(make_weather_row(wind_speed_kmh=-5))

class TestTransportationRiskAssessment:
    def test_all_adverse_indicators_produce_high_risk(self):
        features = build_feature_row(
            make_weather_row(
                temperature_c=-35,
                precipitation_mm=15,
                wind_speed_kmh=75,
            )
        )

        result = assess_transportation_risk(features)

        assert result.risk_level == "high"
        assert result.risk_score == 3

    def test_one_adverse_indicator_produces_moderate_risk(self):
        features = build_feature_row(
            make_weather_row(
                temperature_c=-35,
                precipitation_mm=0,
                wind_speed_kmh=40,
            )
        )

        result = assess_transportation_risk(features)

        assert result.risk_level == "moderate"
        assert result.risk_score == 1

    def test_no_adverse_indicators_produce_low_risk(self):
        features = build_feature_row(
            make_weather_row(
                temperature_c=5,
                precipitation_mm=0,
                wind_speed_kmh=30,
            )
        )

        result = assess_transportation_risk(features)

        assert result.risk_level == "low"
        assert result.risk_score == 0

    def test_missing_core_weather_data_produces_unknown_risk(self):
        features = build_feature_row(
            make_weather_row(
                temperature_c=None,
                precipitation_mm=0,
                wind_speed_kmh=None,
            )
        )

        result = assess_transportation_risk(features)

        assert result.risk_level == "unknown"
        assert result.risk_score == 0
