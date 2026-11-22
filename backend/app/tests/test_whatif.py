"""Unit tests for the what-if disruption simulator (SCRUM-52), on plain
FacilityInput objects - no database, no solver. See test_whatif_endpoint.py
for the live, end-to-end version through POST /optimize/what-if."""

import pytest

from optimization.solver import FacilityInput
from optimization.whatif import Disruption, WhatIfInputError, apply_disruptions


def facility(name="f1", capacity_kg=500.0, lead_time_days=5.0):
    return FacilityInput(
        facility=name,
        capacity_kg=capacity_kg,
        lead_time_days=lead_time_days,
        delay_buffer_days=0.0,
        transport_risk_level="low",
        transport_risk_factors=(),
    )


class TestSevereWeather:
    def test_forces_high_transport_risk_and_the_matching_delay_buffer(self):
        [result] = apply_disruptions(
            [facility()], [Disruption("severe_weather", "f1")]
        )
        assert result.transport_risk_level == "high"
        assert result.delay_buffer_days == 5.0
        assert result.transport_risk_factors == ("simulated_severe_weather",)

    def test_does_not_touch_capacity_or_lead_time(self):
        [result] = apply_disruptions(
            [facility(capacity_kg=500.0, lead_time_days=5.0)],
            [Disruption("severe_weather", "f1")],
        )
        assert result.capacity_kg == 500.0
        assert result.lead_time_days == 5.0


class TestReducedCapacity:
    def test_scales_capacity_down_by_the_given_percent(self):
        [result] = apply_disruptions(
            [facility(capacity_kg=500.0)],
            [Disruption("reduced_capacity", "f1", magnitude=50)],
        )
        assert result.capacity_kg == 250.0

    def test_a_100_percent_reduction_reaches_zero_not_negative(self):
        [result] = apply_disruptions(
            [facility(capacity_kg=500.0)],
            [Disruption("reduced_capacity", "f1", magnitude=100)],
        )
        assert result.capacity_kg == 0.0

    def test_a_facility_with_no_recorded_capacity_is_left_alone(self):
        [result] = apply_disruptions(
            [facility(capacity_kg=None)],
            [Disruption("reduced_capacity", "f1", magnitude=50)],
        )
        assert result.capacity_kg is None

    @pytest.mark.parametrize("magnitude", [0, -10, 101, None])
    def test_rejects_a_magnitude_outside_0_to_100(self, magnitude):
        with pytest.raises(WhatIfInputError, match="reduced_capacity"):
            apply_disruptions(
                [facility()], [Disruption("reduced_capacity", "f1", magnitude=magnitude)]
            )


class TestDelayedDelivery:
    def test_adds_the_given_days_to_lead_time(self):
        [result] = apply_disruptions(
            [facility(lead_time_days=5.0)],
            [Disruption("delayed_delivery", "f1", magnitude=3)],
        )
        assert result.lead_time_days == 8.0

    @pytest.mark.parametrize("magnitude", [0, -1, None])
    def test_rejects_a_non_positive_magnitude(self, magnitude):
        with pytest.raises(WhatIfInputError, match="delayed_delivery"):
            apply_disruptions(
                [facility()], [Disruption("delayed_delivery", "f1", magnitude=magnitude)]
            )


class TestRestrictedRoute:
    def test_clears_capacity_entirely_regardless_of_starting_value(self):
        """None, not 0.0 - that's what the solver treats as 'excluded outright'
        rather than 'included with a zero-quantity allocation'."""
        [result] = apply_disruptions(
            [facility(capacity_kg=500.0)], [Disruption("restricted_route", "f1")]
        )
        assert result.capacity_kg is None


class TestValidationAndCompoundScenarios:
    def test_rejects_an_unknown_facility(self):
        with pytest.raises(WhatIfInputError, match="Unknown facility"):
            apply_disruptions([facility()], [Disruption("severe_weather", "does-not-exist")])

    def test_rejects_an_empty_disruption_list(self):
        with pytest.raises(WhatIfInputError):
            apply_disruptions([facility()], [])

    def test_rejects_the_same_disruption_listed_twice(self):
        with pytest.raises(WhatIfInputError, match="listed twice"):
            apply_disruptions(
                [facility()],
                [
                    Disruption("severe_weather", "f1"),
                    Disruption("severe_weather", "f1"),
                ],
            )

    def test_a_facility_named_in_no_disruption_is_returned_unchanged(self):
        untouched = facility(name="f2", capacity_kg=300.0)
        [a, b] = apply_disruptions(
            [facility(name="f1"), untouched],
            [Disruption("restricted_route", "f1")],
        )
        assert a.capacity_kg is None
        assert b.capacity_kg == 300.0

    def test_compound_scenario_applies_both_disruptions_to_the_same_facility(self):
        [result] = apply_disruptions(
            [facility(capacity_kg=500.0, lead_time_days=5.0)],
            [
                Disruption("severe_weather", "f1"),
                Disruption("reduced_capacity", "f1", magnitude=25),
            ],
        )
        assert result.transport_risk_level == "high"
        assert result.capacity_kg == 375.0

    def test_rejects_more_disruptions_than_the_configured_maximum(self):
        with pytest.raises(WhatIfInputError, match="At most"):
            apply_disruptions(
                [facility()],
                [
                    Disruption("severe_weather", "f1"),
                    Disruption("delayed_delivery", "f1", magnitude=1),
                    Disruption("reduced_capacity", "f1", magnitude=10),
                ],
            )
