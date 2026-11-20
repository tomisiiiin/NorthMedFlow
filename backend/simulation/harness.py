"""
Simulation harness for comparing shipment policies (SCRUM-53, reusable by SCRUM-52).

Replays a held-out period of daily usage at each facility. Every
`review_period_days` a policy decides how many units of each product go on
that facility's next shipment, within the shipment's weight capacity. The
shipment arrives after the nominal transit time plus that shipment's actual
delay. Each day, actual usage (not any forecast) is served from stock; demand
that can't be served is lost and the day counts as a stockout day for that
item.

Order of events within a day:
    1. shipments due today arrive
    2. on a shipment day, the policy decides (seeing today's arrivals)
    3. the day's actual demand is served from stock

Separation of what a policy may know from what it may not:
    - Policies get a DecisionContext: usage observed *before* today, stock on
      hand, units still in transit, the nominal lead time, capacity, and
      today's weather assessment.
    - Actual future demand and actual transit delays live only in
      FacilityScenario and are never passed to a policy.
    - Before the replay, `policy.prepare(TrainingView)` lets a policy train
      models on history only (e.g. the stockout-risk classifier).

The harness is policy-agnostic: anything with a `name`, an optional
`prepare(views)` and a `decide(context) -> {product: units}` can be run. All
policies given the same Scenario face identical demand, delays, weather and
starting stock, so differences in the metrics come from the decisions alone.
"""

import math
from dataclasses import dataclass, field
from typing import Protocol

TIERS = ("vital", "essential", "non_essential")

# Same 3/2/1 VEN weights as app/scoring.py and optimization/solver.py.
CRITICALITY_WEIGHTS = {"vital": 3, "essential": 2, "non_essential": 1}

CAPACITY_TOLERANCE_KG = 1e-6


class PolicyError(ValueError):
    """A policy returned an invalid decision (negative, non-integer, unknown product, over capacity)."""


@dataclass(frozen=True)
class Item:
    product: str
    criticality: str  # "vital" | "essential" | "non_essential"
    unit_weight_kg: float


@dataclass(frozen=True)
class WeatherAssessment:
    """Transport-risk assessment known on a given day (risk/transportation_features.py output)."""
    risk_level: str  # "low" | "moderate" | "high" | "unknown"
    triggered_factors: tuple[str, ...] = ()


@dataclass(frozen=True)
class FacilityScenario:
    facility: str
    capacity_kg: float  # per shipment
    lead_time_days: int  # nominal transit time, known to planners
    items: tuple[Item, ...]
    history: dict  # product -> tuple of daily usage BEFORE the replay (known)
    demand: dict  # product -> tuple of daily usage DURING the replay (hidden from policies)
    initial_stock: dict  # product -> units on hand on day 0
    transit_delays: tuple[int, ...]  # extra days for shipment n, on top of lead time (hidden)
    weather: tuple = ()  # WeatherAssessment | None per replay day (known on that day)


@dataclass(frozen=True)
class Scenario:
    facilities: tuple[FacilityScenario, ...]
    horizon_days: int
    review_period_days: int
    label: dict = field(default_factory=dict)  # e.g. {"seed": 42, "noise": 0.15, "capacity_scale": 0.8}


@dataclass(frozen=True)
class TrainingView:
    """What a policy may learn from before the replay starts: history only."""
    facility: str
    capacity_kg: float
    lead_time_days: int
    items: tuple[Item, ...]
    history: dict


@dataclass(frozen=True)
class DecisionContext:
    facility: str
    day: int
    review_period_days: int
    capacity_kg: float
    lead_time_days: int
    items: tuple[Item, ...]
    usage_history: dict  # product -> tuple, everything observed before today
    on_hand: dict  # product -> units
    in_transit: dict  # product -> units shipped but not yet arrived
    weather: WeatherAssessment | None


class Policy(Protocol):
    name: str

    def decide(self, context: DecisionContext) -> dict: ...


@dataclass
class FacilityOutcome:
    facility: str
    items: tuple[Item, ...]
    demand: dict  # product -> list of daily demand
    served: dict  # product -> list of daily units served
    shipments: list  # dicts: day, arrival_day, weight_kg, capacity_kg, quantities


@dataclass
class SimulationResult:
    policy: str
    scenario_label: dict
    outcomes: list[FacilityOutcome]
    metrics: dict


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def _validate_scenario(scenario: Scenario):
    if scenario.horizon_days <= 0 or scenario.review_period_days <= 0:
        raise ValueError("horizon_days and review_period_days must be positive.")
    shipments = math.ceil(scenario.horizon_days / scenario.review_period_days)
    for facility in scenario.facilities:
        if facility.capacity_kg < 0 or facility.lead_time_days < 0:
            raise ValueError(f"{facility.facility}: capacity and lead time must be non-negative.")
        for item in facility.items:
            if item.criticality not in TIERS:
                raise ValueError(f"{facility.facility}/{item.product}: unknown criticality {item.criticality!r}.")
            if len(facility.demand.get(item.product, ())) < scenario.horizon_days:
                raise ValueError(f"{facility.facility}/{item.product}: demand shorter than the horizon.")
            if item.product not in facility.initial_stock:
                raise ValueError(f"{facility.facility}/{item.product}: no initial stock.")
        if len(facility.transit_delays) < shipments:
            raise ValueError(f"{facility.facility}: need a transit delay for each of the {shipments} shipments.")
        if facility.weather and len(facility.weather) < scenario.horizon_days:
            raise ValueError(f"{facility.facility}: weather shorter than the horizon.")


def _validate_decision(decision, context: DecisionContext, policy_name: str) -> dict:
    weights = {item.product: item.unit_weight_kg for item in context.items}
    clean = {}
    for product, units in (decision or {}).items():
        if product not in weights:
            raise PolicyError(f"{policy_name}: unknown product {product!r} at {context.facility}.")
        if isinstance(units, bool) or not isinstance(units, (int, float)) or units < 0 or units != int(units):
            raise PolicyError(f"{policy_name}: {product} at {context.facility} got {units!r}; need a whole number >= 0.")
        if units:
            clean[product] = int(units)
    weight = sum(weights[p] * q for p, q in clean.items())
    if weight > context.capacity_kg + CAPACITY_TOLERANCE_KG:
        raise PolicyError(
            f"{policy_name}: shipment to {context.facility} on day {context.day} weighs {weight:.2f} kg, "
            f"over the {context.capacity_kg:.2f} kg capacity."
        )
    return clean


# ---------------------------------------------------------------------------
# Replay
# ---------------------------------------------------------------------------

def training_views(scenario: Scenario) -> list[TrainingView]:
    return [
        TrainingView(f.facility, f.capacity_kg, f.lead_time_days, f.items, f.history)
        for f in scenario.facilities
    ]


def _simulate_facility(facility: FacilityScenario, scenario: Scenario, policy) -> FacilityOutcome:
    products = [item.product for item in facility.items]
    on_hand = {p: float(facility.initial_stock[p]) for p in products}
    observed = {p: list(facility.history.get(p, ())) for p in products}
    pending = []  # (arrival_day, {product: units})
    demand_log = {p: [] for p in products}
    served_log = {p: [] for p in products}
    shipments = []

    for day in range(scenario.horizon_days):
        # 1. arrivals
        still_pending = []
        for arrival_day, quantities in pending:
            if arrival_day <= day:
                for p, q in quantities.items():
                    on_hand[p] += q
            else:
                still_pending.append((arrival_day, quantities))
        pending = still_pending

        # 2. decision on shipment days
        if day % scenario.review_period_days == 0:
            shipment_index = day // scenario.review_period_days
            in_transit = {p: 0.0 for p in products}
            for _, quantities in pending:
                for p, q in quantities.items():
                    in_transit[p] += q
            context = DecisionContext(
                facility=facility.facility,
                day=day,
                review_period_days=scenario.review_period_days,
                capacity_kg=facility.capacity_kg,
                lead_time_days=facility.lead_time_days,
                items=facility.items,
                usage_history={p: tuple(observed[p]) for p in products},
                on_hand=dict(on_hand),
                in_transit=in_transit,
                weather=facility.weather[day] if facility.weather else None,
            )
            quantities = _validate_decision(policy.decide(context), context, policy.name)
            arrival_day = day + facility.lead_time_days + facility.transit_delays[shipment_index]
            weights = {item.product: item.unit_weight_kg for item in facility.items}
            shipments.append({
                "day": day,
                "arrival_day": arrival_day,
                "weight_kg": sum(weights[p] * q for p, q in quantities.items()),
                "capacity_kg": facility.capacity_kg,
                "quantities": quantities,
            })
            if quantities:
                if arrival_day <= day:  # zero transit: usable today
                    for p, q in quantities.items():
                        on_hand[p] += q
                else:
                    pending.append((arrival_day, quantities))

        # 3. serve actual demand
        for p in products:
            wanted = facility.demand[p][day]
            served = min(on_hand[p], wanted)
            on_hand[p] -= served
            demand_log[p].append(wanted)
            served_log[p].append(served)
            observed[p].append(wanted)

    return FacilityOutcome(facility.facility, facility.items, demand_log, served_log, shipments)


def compute_metrics(outcomes: list[FacilityOutcome]) -> dict:
    """
    stockout_days[tier]    item-days in that tier where demand exceeded stock
    vital_stockout_days    headline: stockout_days["vital"]
    weighted_stockout_days sum of 3/2/1 x stockout days by tier
    fill_rate              units served / units demanded, all items
    vital_fill_rate        same, vital items only
    capacity_use           shipped kg / offered kg, over all shipments
    """
    stockout_days = {tier: 0 for tier in TIERS}
    demanded = {tier: 0.0 for tier in TIERS}
    served = {tier: 0.0 for tier in TIERS}
    shipped_kg = offered_kg = 0.0

    for outcome in outcomes:
        for item in outcome.items:
            for wanted, got in zip(outcome.demand[item.product], outcome.served[item.product]):
                demanded[item.criticality] += wanted
                served[item.criticality] += got
                if got < wanted:
                    stockout_days[item.criticality] += 1
        for shipment in outcome.shipments:
            shipped_kg += shipment["weight_kg"]
            offered_kg += shipment["capacity_kg"]

    total_demanded = sum(demanded.values())
    return {
        "vital_stockout_days": stockout_days["vital"],
        "weighted_stockout_days": sum(CRITICALITY_WEIGHTS[t] * stockout_days[t] for t in TIERS),
        "stockout_days": stockout_days,
        "fill_rate": sum(served.values()) / total_demanded if total_demanded else 1.0,
        "vital_fill_rate": served["vital"] / demanded["vital"] if demanded["vital"] else 1.0,
        "capacity_use": shipped_kg / offered_kg if offered_kg else 0.0,
    }


def simulate(scenario: Scenario, policy) -> SimulationResult:
    """Replay one scenario under one policy and return its outcome and metrics."""
    _validate_scenario(scenario)
    if hasattr(policy, "prepare"):
        policy.prepare(training_views(scenario))
    outcomes = [_simulate_facility(f, scenario, policy) for f in scenario.facilities]
    return SimulationResult(policy.name, dict(scenario.label), outcomes, compute_metrics(outcomes))


def run_policies(scenario: Scenario, policies) -> list[SimulationResult]:
    """Run several policies on the identical scenario."""
    return [simulate(scenario, policy) for policy in policies]
