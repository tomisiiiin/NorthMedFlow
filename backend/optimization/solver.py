"""
First working shipment optimization solver (SCRUM-46).

Implements the SCRUM-45 formulation in docs/optimization-formulation.md with
PuLP and its bundled CBC solver. Given each facility's capacity and each
supply's forecast demand, stock and stockout risk, it decides how many units
of each product go on each facility's next weekly shipment.

The objective is solved in four stages (lexicographic optimization), each
locked before the next is solved, so a later stage can never undo an earlier
one:

    1.  vital tier:          minimize the worst risk-weighted stockout-days
    1b. vital safety stock:  minimize the worst risk-weighted shortfall below the
                             FULL target (incl. safety stock), vital items only
    2.  essential tier:      minimize the worst risk-weighted stockout-days
    3.  non-essential tier:  same
    4.  safety stock:        minimize criticality- and risk-weighted shortfall
                             below the full target, with leftover capacity

Stage 1b was added after the SCRUM-53 evaluation: without it, vital safety
stock only came in stage 4, after the lower tiers' expected demand, so under
tight capacity it was the first thing given up and vital items ran out whenever
demand beat the forecast - a classical base-stock policy had fewer vital
stockouts. SolverSettings(protect_vital_safety_stock=False) restores the
original order (used to compare the two in the evaluation).

SCRUM-62 added a second tie-break weight alongside the ML stockout-risk
weight: an illness-category weight, so a product treating something like an
active infectious outbreak outranks another product in the same criticality
tier. Both weights combine into one risk_weight per item (1 + alpha x
stockout probability + gamma x illness weight) and are used identically
everywhere risk_weight already was - this is an additional tie-break input,
not a new stage.

Why staged rather than one weighted sum: a scratch solve during SCRUM-45 showed
a single weighted sum fully stocking light non-essential bandages while vital
IV fluid bags stayed short, and the ML risk weight changing no decision. See
section 8 of the formulation doc.

This module takes plain inputs (dataclasses), not database rows, so it can be
tested on hand-checkable sample data. Wiring it to live forecasts, the
classifier and the transport-risk model is SCRUM-48.
"""

import math
from dataclasses import dataclass, field

import pulp


TIERS = ("vital", "essential", "non_essential")

# Stage-4 weight per tier (the same 3/2/1 VEN weights as app/scoring.py).
CRITICALITY_WEIGHTS = {"vital": 3, "essential": 2, "non_essential": 1}

# Illness-category priority weight (SCRUM-62). A documented judgment call about relative
# clinical urgency, not a clinically validated scale, used to break ties within a
# criticality tier the same way the ML stockout-risk weight below already does. A product
# with no illness category (most of the catalog - gloves, masks, gauze, and the rest of
# the general supplies) gets DEFAULT_ILLNESS_WEIGHT, so it never contributes anything.
ILLNESS_WEIGHT = {
    "infectious": 1.0,  # outbreak and public-health risk, spreads if under-supplied
    "trauma": 0.75,  # acute and time-critical, but a single, contained case
    "oncology": 0.75,  # ongoing treatment, interrupting it has lasting harm
    "chronic": 0.4,  # steady, ongoing need but more bufferable day to day
    "respiratory": 0.4,
}
DEFAULT_ILLNESS_WEIGHT = 0.0

# Safety-stock service levels: roughly 95%, 90% and 80% cycle service.
SERVICE_LEVEL_Z = {"vital": 1.65, "essential": 1.28, "non_essential": 0.84}

DEFAULT_REVIEW_PERIOD_DAYS = 7  # weekly scheduled shipments
DEFAULT_ALPHA = 1.0  # weight on the ML stockout probability; 0 = ablation
DEFAULT_GAMMA = 0.5  # weight on illness-category priority (SCRUM-62); 0 = no effect
DEFAULT_EPSILON = 1e-3  # small tie-break weight on total stockout-days per tier

# Slack added when locking a stage's optimum, so floating-point noise in the
# solver's reported value can't make the next stage infeasible.
LOCK_TOLERANCE = 1e-6


class OptimizationInputError(ValueError):
    """Raised before solving when an input is invalid (negative, NaN, unknown name...)."""


@dataclass(frozen=True)
class FacilityInput:
    facility: str
    capacity_kg: float | None  # None -> facility skipped and reported
    lead_time_days: float  # normal transit time L(f)
    delay_buffer_days: float = 0.0  # weather delay buffer B(f) from transport risk
    # Context for the explanation generator (SCRUM-49); the solver ignores these.
    transport_risk_level: str | None = None  # "low" | "moderate" | "high" | "unknown"
    transport_risk_factors: tuple[str, ...] = ()  # e.g. ("strong_wind_gust",)


@dataclass(frozen=True)
class SupplyInput:
    facility: str
    product: str
    criticality: str  # "vital" | "essential" | "non_essential"
    daily_demand: float  # forecast d(f,p), units/day; <= 0 -> pair excluded
    stock_on_hand: float | None  # I(f,p); None -> pair excluded and reported
    unit_weight_kg: float
    demand_std: float = 0.0  # sigma(f,p), units/day
    stockout_probability: float | None = None  # pi(f,p); None -> 0, flagged
    reorder_point: float | None = None  # explanation context only (SCRUM-49); solver ignores it
    # Safety stock in units, from a learned demand quantile (forecasting/quantile.py). None = the
    # normal approximation z_tier x sigma x sqrt(H). Must be >= 0.
    safety_stock_units: float | None = None
    # SCRUM-62: which illness this product treats, if any; drives the illness-weight term
    # below and the cold-start demand fallback in optimization/inputs.py. None for a
    # general supply not tied to one illness.
    illness_category: str | None = None
    # True when daily_demand came from the illness category's standard estimate rather than
    # real usage history (SCRUM-62 cold start). Context for the explanation generator only;
    # the solver treats it the same as any other demand figure.
    demand_is_cold_start_estimate: bool = False


@dataclass(frozen=True)
class SolverSettings:
    review_period_days: float = DEFAULT_REVIEW_PERIOD_DAYS
    alpha: float = DEFAULT_ALPHA
    epsilon: float = DEFAULT_EPSILON
    fleet_capacity_kg: float | None = None  # optional shared capacity C_total
    time_limit_seconds: int = 30
    # Optional override of SERVICE_LEVEL_Z per tier (sensitivity analysis, SCRUM-53); None = defaults.
    service_level_z: dict | None = None
    # Stage 1b: cover vital safety stock before any lower tier's expected demand. False = original SCRUM-45 order.
    protect_vital_safety_stock: bool = True
    gamma: float = DEFAULT_GAMMA  # weight on illness-category priority (SCRUM-62); 0 = no effect
    # Optional override of ILLNESS_WEIGHT per category (sensitivity analysis); None = defaults.
    illness_weight: dict | None = None


@dataclass
class Allocation:
    facility: str
    product: str
    criticality: str
    quantity: int
    weight_kg: float
    coverage_days: float  # H(f)
    protection_target: float  # D = d * H
    full_target: float  # T = D + safety stock
    stockout_days_before: float
    stockout_days_after: float
    below_target_days_after: float
    stockout_probability_used: float


@dataclass
class OptimizationResult:
    status: str  # "Optimal"
    allocations: list[Allocation]
    capacity_used_kg: dict[str, float]
    excluded: list[dict] = field(default_factory=list)  # pairs left out, with reason
    notes: list[str] = field(default_factory=list)  # fallbacks applied


# ---------------------------------------------------------------------------
# Derived quantities (section 4 of the formulation)
# ---------------------------------------------------------------------------

def coverage_days(review_period_days, lead_time_days, delay_buffer_days):
    """H = R + L + B: how long this shipment must last, until the next one arrives."""
    return review_period_days + lead_time_days + delay_buffer_days


def safety_stock(criticality, demand_std, coverage, service_level_z=None):
    """SS = z * sigma * sqrt(H), with the service level z set by criticality."""
    z = (service_level_z or SERVICE_LEVEL_Z)[criticality]
    return z * demand_std * math.sqrt(coverage)


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def _require_number(value, label, allow_none=False, minimum=None):
    if value is None:
        if allow_none:
            return
        raise OptimizationInputError(f"{label} is required.")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or math.isnan(value) or math.isinf(value):
        raise OptimizationInputError(f"{label} must be a finite number, got {value!r}.")
    if minimum is not None and value < minimum:
        raise OptimizationInputError(f"{label} must be >= {minimum}, got {value}.")


def _validate(facilities, supplies, settings):
    if not facilities:
        raise OptimizationInputError("At least one facility is required.")

    _require_number(settings.review_period_days, "review_period_days", minimum=0)
    _require_number(settings.alpha, "alpha", minimum=0)
    _require_number(settings.gamma, "gamma", minimum=0)
    _require_number(settings.epsilon, "epsilon", minimum=0)
    _require_number(settings.fleet_capacity_kg, "fleet_capacity_kg", allow_none=True, minimum=0)
    if settings.service_level_z is not None:
        for tier in TIERS:
            _require_number(settings.service_level_z.get(tier), f"service_level_z[{tier!r}]", minimum=0)
    if settings.illness_weight is not None:
        for category, weight in settings.illness_weight.items():
            _require_number(weight, f"illness_weight[{category!r}]", minimum=0)

    names = set()
    for facility in facilities:
        if facility.facility in names:
            raise OptimizationInputError(f"Facility {facility.facility!r} is listed twice.")
        names.add(facility.facility)
        label = f"Facility {facility.facility!r}"
        _require_number(facility.capacity_kg, f"{label}: capacity_kg", allow_none=True, minimum=0)
        _require_number(facility.lead_time_days, f"{label}: lead_time_days", minimum=0)
        _require_number(facility.delay_buffer_days, f"{label}: delay_buffer_days", minimum=0)

    pairs = set()
    for supply in supplies:
        label = f"Supply {supply.product!r} at {supply.facility!r}"
        if supply.facility not in names:
            raise OptimizationInputError(f"{label}: facility is not in the facility list.")
        if (supply.facility, supply.product) in pairs:
            raise OptimizationInputError(f"{label} is listed twice.")
        pairs.add((supply.facility, supply.product))
        if supply.criticality not in TIERS:
            raise OptimizationInputError(
                f"{label}: criticality must be one of {', '.join(TIERS)}, got {supply.criticality!r}."
            )
        _require_number(supply.daily_demand, f"{label}: daily_demand")
        _require_number(supply.stock_on_hand, f"{label}: stock_on_hand", allow_none=True, minimum=0)
        _require_number(supply.demand_std, f"{label}: demand_std", minimum=0)
        _require_number(supply.unit_weight_kg, f"{label}: unit_weight_kg")
        if supply.unit_weight_kg <= 0:
            raise OptimizationInputError(f"{label}: unit_weight_kg must be > 0, got {supply.unit_weight_kg}.")
        _require_number(supply.stockout_probability, f"{label}: stockout_probability", allow_none=True, minimum=0)
        _require_number(supply.safety_stock_units, f"{label}: safety_stock_units", allow_none=True, minimum=0)
        if supply.stockout_probability is not None and supply.stockout_probability > 1:
            raise OptimizationInputError(
                f"{label}: stockout_probability must be between 0 and 1, got {supply.stockout_probability}."
            )


# ---------------------------------------------------------------------------
# Solver
# ---------------------------------------------------------------------------

def _solve_stage(model, objective, settings, stage_name):
    model.setObjective(objective)
    status = model.solve(
        pulp.PULP_CBC_CMD(msg=False, timeLimit=settings.time_limit_seconds, gapRel=0)
    )
    status_name = pulp.LpStatus[status]
    if status_name != "Optimal":
        # x = 0 is always feasible for validated inputs, so this indicates a
        # solver problem (e.g. time limit), not a bad scenario.
        raise RuntimeError(f"Solver did not find an optimal solution in stage {stage_name!r}: {status_name}.")
    optimum = pulp.value(objective) or 0.0
    model += objective <= optimum + LOCK_TOLERANCE * max(1.0, abs(optimum)), f"lock_{stage_name}"


def optimize_shipments(facilities, supplies, settings=None):
    """
    Decide units per facility/product for the next weekly shipment.

    Raises OptimizationInputError for invalid inputs. Missing (None) values
    follow the documented fallbacks and are reported in the result instead.
    """
    settings = settings or SolverSettings()
    _validate(facilities, supplies, settings)

    excluded, notes = [], []
    facility_by_name = {}
    for facility in facilities:
        if facility.capacity_kg is None:
            excluded.append({"facility": facility.facility, "product": None,
                             "reason": "No shipment capacity recorded for this facility."})
        else:
            facility_by_name[facility.facility] = facility

    # Build the per-pair data the model needs; apply fallbacks for missing values.
    rows = []
    for supply in supplies:
        if supply.facility not in facility_by_name:
            continue  # facility skipped above
        if supply.daily_demand <= 0:
            excluded.append({"facility": supply.facility, "product": supply.product,
                             "reason": "No forecast demand, so no shipment is needed."})
            continue
        if supply.stock_on_hand is None:
            excluded.append({"facility": supply.facility, "product": supply.product,
                             "reason": "No stock count recorded; cannot plan without one."})
            continue

        pi = supply.stockout_probability
        if pi is None:
            pi = 0.0
            notes.append(f"{supply.product} at {supply.facility}: no stockout probability, used 0.")

        facility = facility_by_name[supply.facility]
        coverage = coverage_days(settings.review_period_days, facility.lead_time_days, facility.delay_buffer_days)
        protection = supply.daily_demand * coverage
        if supply.safety_stock_units is not None:
            target = protection + supply.safety_stock_units
        else:
            target = protection + safety_stock(supply.criticality, supply.demand_std, coverage, settings.service_level_z)
        illness_weight = (settings.illness_weight or ILLNESS_WEIGHT).get(supply.illness_category, DEFAULT_ILLNESS_WEIGHT)
        rows.append({
            "supply": supply,
            "pi": pi,
            "risk_weight": 1 + settings.alpha * pi + settings.gamma * illness_weight,
            "coverage": coverage,
            "protection": protection,
            "target": target,
            "max_units": max(0, math.ceil(target - supply.stock_on_hand)),
        })

    model = pulp.LpProblem("northmedflow_shipments", pulp.LpMinimize)
    for index, row in enumerate(rows):
        supply = row["supply"]
        row["x"] = pulp.LpVariable(f"x_{index}", lowBound=0, upBound=row["max_units"], cat="Integer")
        row["o"] = pulp.LpVariable(f"o_{index}", lowBound=0)  # stockout shortfall, units
        row["t"] = pulp.LpVariable(f"t_{index}", lowBound=0)  # shortfall below full target, units
        model += row["o"] >= row["protection"] - supply.stock_on_hand - row["x"], f"stockout_{index}"
        model += row["t"] >= row["target"] - supply.stock_on_hand - row["x"], f"target_{index}"

    for facility_index, (name, facility) in enumerate(facility_by_name.items()):
        facility_rows = [r for r in rows if r["supply"].facility == name]
        if facility_rows:
            model += (
                pulp.lpSum(r["supply"].unit_weight_kg * r["x"] for r in facility_rows) <= facility.capacity_kg,
                f"capacity_{facility_index}",
            )
    if settings.fleet_capacity_kg is not None and rows:
        model += pulp.lpSum(r["supply"].unit_weight_kg * r["x"] for r in rows) <= settings.fleet_capacity_kg, "fleet"

    if rows:
        # Stages 1-3: worst risk-weighted stockout-days per tier, vital first.
        for tier in TIERS:
            tier_rows = [r for r in rows if r["supply"].criticality == tier]
            if not tier_rows:
                continue
            worst = pulp.LpVariable(f"worst_{tier}", lowBound=0)
            for r in tier_rows:
                model += worst >= r["risk_weight"] * r["o"] / r["supply"].daily_demand
            total = pulp.lpSum(r["risk_weight"] * r["o"] / r["supply"].daily_demand for r in tier_rows)
            _solve_stage(model, worst + settings.epsilon * total, settings, tier)

            if tier == "vital" and settings.protect_vital_safety_stock:
                # Stage 1b: same min-max form, on the shortfall below the full target (t, not o).
                worst_ss = pulp.LpVariable("worst_vital_safety_stock", lowBound=0)
                for r in tier_rows:
                    model += worst_ss >= r["risk_weight"] * r["t"] / r["supply"].daily_demand
                total_ss = pulp.lpSum(r["risk_weight"] * r["t"] / r["supply"].daily_demand for r in tier_rows)
                _solve_stage(model, worst_ss + settings.epsilon * total_ss, settings, "vital_safety_stock")

        # Stage 4: rebuild safety stock with whatever capacity is left.
        safety = pulp.lpSum(
            CRITICALITY_WEIGHTS[r["supply"].criticality] * r["risk_weight"] * r["t"] / r["supply"].daily_demand
            for r in rows
        )
        _solve_stage(model, safety, settings, "safety_stock")

    allocations, capacity_used = [], {name: 0.0 for name in facility_by_name}
    for r in rows:
        supply = r["supply"]
        quantity = int(round(r["x"].value() or 0))
        weight = quantity * supply.unit_weight_kg
        capacity_used[supply.facility] += weight
        stock = supply.stock_on_hand
        allocations.append(Allocation(
            facility=supply.facility,
            product=supply.product,
            criticality=supply.criticality,
            quantity=quantity,
            weight_kg=round(weight, 4),
            coverage_days=r["coverage"],
            protection_target=r["protection"],
            full_target=r["target"],
            # Shortfalls recomputed from the rounded quantity, not read back from
            # the solver, so the reported numbers always match what ships.
            stockout_days_before=max(0.0, r["protection"] - stock) / supply.daily_demand,
            stockout_days_after=max(0.0, r["protection"] - stock - quantity) / supply.daily_demand,
            below_target_days_after=max(0.0, r["target"] - stock - quantity) / supply.daily_demand,
            stockout_probability_used=r["pi"],
        ))

    return OptimizationResult(
        status="Optimal",
        allocations=allocations,
        capacity_used_kg={k: round(v, 4) for k, v in capacity_used.items()},
        excluded=excluded,
        notes=notes,
    )
