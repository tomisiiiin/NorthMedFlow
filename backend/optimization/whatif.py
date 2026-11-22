"""
What-if disruption simulator (SCRUM-52).

Takes the same live FacilityInput/SupplyInput the real /optimize endpoint
already builds, applies one or more hypothetical transportation
disruptions to a copy of the facility inputs, and reruns the existing
solver on both the real and the disrupted inputs so they can be compared.

No new solver mechanics: every disruption is just a different starting
value for a field optimize_shipments already reads (capacity_kg,
lead_time_days, transport_risk_level/delay_buffer_days). See
docs/disruption-scenarios.md for why these four, and only these four,
are modeled, and what was deliberately left out.
"""

from dataclasses import dataclass, replace

from optimization.inputs import DELAY_BUFFER_DAYS
from optimization.solver import FacilityInput

SEVERE_WEATHER = "severe_weather"
REDUCED_CAPACITY = "reduced_capacity"
DELAYED_DELIVERY = "delayed_delivery"
RESTRICTED_ROUTE = "restricted_route"

SCENARIO_TYPES = (SEVERE_WEATHER, REDUCED_CAPACITY, DELAYED_DELIVERY, RESTRICTED_ROUTE)

MAX_DISRUPTIONS = 2  # a compound scenario is exactly two at once; this is the documented limit, not an arbitrary cap


class WhatIfInputError(ValueError):
    """Raised before solving for a scenario request that can't be applied (unknown facility,
    wrong/missing magnitude, the same disruption listed twice...)."""


@dataclass(frozen=True)
class Disruption:
    scenario_type: str
    facility_id: str
    magnitude: float | None = None  # percent (0-100) for reduced_capacity, days for delayed_delivery


def _validate(disruptions: list[Disruption], known_facility_ids: set[str]) -> None:
    if not disruptions:
        raise WhatIfInputError("At least one disruption is required.")
    if len(disruptions) > MAX_DISRUPTIONS:
        raise WhatIfInputError(f"At most {MAX_DISRUPTIONS} disruptions can be simulated at once.")

    seen = set()
    for d in disruptions:
        if d.facility_id not in known_facility_ids:
            raise WhatIfInputError(f"Unknown facility: {d.facility_id}.")

        key = (d.facility_id, d.scenario_type)
        if key in seen:
            raise WhatIfInputError(
                f"'{d.scenario_type}' was listed twice for the same facility."
            )
        seen.add(key)

        if d.scenario_type == REDUCED_CAPACITY:
            if d.magnitude is None or not (0 < d.magnitude <= 100):
                raise WhatIfInputError(
                    "reduced_capacity needs a magnitude between 0 and 100 (percent reduced)."
                )
        elif d.scenario_type == DELAYED_DELIVERY:
            if d.magnitude is None or d.magnitude <= 0:
                raise WhatIfInputError("delayed_delivery needs a magnitude greater than 0 (days).")


def _apply_one(facility: FacilityInput, disruption: Disruption) -> FacilityInput:
    if disruption.scenario_type == SEVERE_WEATHER:
        return replace(
            facility,
            transport_risk_level="high",
            delay_buffer_days=DELAY_BUFFER_DAYS["high"],
            transport_risk_factors=("simulated_severe_weather",),
        )

    if disruption.scenario_type == REDUCED_CAPACITY:
        if facility.capacity_kg is None:
            return facility  # already has no capacity; nothing to reduce
        reduced = facility.capacity_kg * (1 - disruption.magnitude / 100)
        return replace(facility, capacity_kg=max(reduced, 0.0))

    if disruption.scenario_type == DELAYED_DELIVERY:
        return replace(facility, lead_time_days=facility.lead_time_days + disruption.magnitude)

    if disruption.scenario_type == RESTRICTED_ROUTE:
        # None, not 0.0: the solver only excludes a facility outright when
        # capacity_kg is None (see optimize_shipments) - 0.0 is a valid,
        # included capacity that just solves to a zero-quantity allocation,
        # not the clean "nothing can ship here" result this scenario means.
        return replace(facility, capacity_kg=None)

    raise WhatIfInputError(f"Unknown scenario type: {disruption.scenario_type}.")


def apply_disruptions(
    facilities: list[FacilityInput], disruptions: list[Disruption]
) -> list[FacilityInput]:
    """A new facility list with every requested disruption applied, in order. Facilities not
    named in any disruption are returned unchanged. Raises WhatIfInputError for an invalid
    request instead of silently doing something else."""
    known_facility_ids = {f.facility for f in facilities}
    _validate(disruptions, known_facility_ids)

    by_facility = {f.facility: f for f in facilities}
    for disruption in disruptions:
        current = by_facility[disruption.facility_id]
        by_facility[disruption.facility_id] = _apply_one(current, disruption)

    return [by_facility[f.facility] for f in facilities]
