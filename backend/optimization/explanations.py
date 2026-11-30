"""
Plain-language explanation generator (SCRUM-49).

Turns the shipment optimizer's output (optimization/solver.py) and the inputs
it was given - forecast demand, stock on hand, the ML stockout probability,
and transport/weather conditions - into short recommendations a logistics
coordinator can read without knowing anything about linear programming.

Design rules, so explanations never say more than the data supports:

* Every sentence is built only from values the solver actually used or
  returned. Each Reason carries those values in `facts`, and the tests check
  that every number in a sentence appears in its facts.
* Wording about *why* the plan did something follows the solver's real logic:
  vital supplies are protected first, then essential, then non-essential
  (stages 1-3), each weighted by 1 + alpha x stockout probability, and leftover
  space rebuilds safety stock (stage 4). Nothing is said about factors the
  solver doesn't use.
* A missing input is never guessed at. If the solver fell back to a default
  (no stockout prediction -> 0, unknown weather -> caution buffer) the
  explanation says so as a caveat, instead of presenting the default as a fact.
* If the explanation itself is missing context (e.g. no SupplyInput for an
  allocation), the related reasons are left out and a caveat says why.

Like the solver, this module takes plain inputs, not database rows, so it can
be tested on the hand-checkable sample scenario.
"""

import math
import re
from dataclasses import dataclass, field

from optimization.solver import (
    DEFAULT_ILLNESS_WEIGHT,
    ILLNESS_WEIGHT,
    TIERS,
    Allocation,
    FacilityInput,
    OptimizationResult,
    SolverSettings,
    SupplyInput,
)

# Stockout-probability bands used only for wording. The solver itself uses the
# raw probability; these labels just make "0.9" readable as "high".
HIGH_RISK_THRESHOLD = 0.7
MODERATE_RISK_THRESHOLD = 0.4

# Values this close to zero are treated as zero (solver/float noise).
TOLERANCE = 1e-6

# Safety stock smaller than this many units isn't worth a sentence.
MIN_SAFETY_STOCK_TO_MENTION = 0.5

TIER_LABELS = {"vital": "vital", "essential": "essential", "non_essential": "non-essential"}

TIER_PRIORITY_TEXT = {
    "vital": "so it is protected first, before essential and non-essential supplies, when shipment space is short",
    "essential": "so it is protected after vital supplies but before non-essential ones when shipment space is short",
    "non_essential": "so it only gets shipment space once vital and essential supplies are covered",
}

WEATHER_FACTOR_LABELS = {
    "extreme_cold": "extreme cold",
    "heavy_precipitation": "heavy precipitation",
    "strong_wind_gust": "strong wind gusts",
}

# Status codes, from most to least urgent. Meant for the UI to badge/sort on.
STATUS_URGENT = "urgent"          # ships, and without it stock would run out before the next delivery
STATUS_PARTIAL = "partial"        # ships, but not enough space to close the gap fully
STATUS_NO_SPACE = "no_space"      # needs stock but nothing fit in this shipment
STATUS_TOP_UP = "top_up"          # ships to rebuild safety stock only
STATUS_NOT_NEEDED = "not_needed"  # stock already covers the period, including safety stock
STATUS_EXCLUDED = "excluded"      # left out of the plan because an input is missing


@dataclass(frozen=True)
class Reason:
    factor: str  # criticality | inventory | demand | stockout_risk | transport | outcome
    text: str
    facts: dict  # every value the sentence is built from


@dataclass
class Explanation:
    facility: str
    product: str | None
    facility_name: str
    product_name: str | None
    status: str
    recommendation: str
    reasons: list[Reason] = field(default_factory=list)
    caveats: list[str] = field(default_factory=list)
    rank: int | None = None  # 1 = most urgent need; None for not-needed/excluded


@dataclass
class FacilitySummary:
    facility: str
    facility_name: str
    text: str
    facts: dict


@dataclass
class EquityCoverage:
    """SCRUM-63: how fully covered facilities with elevated transport risk are, compared to
    low-risk facilities, using the same per-item coverage the rest of the plan already
    reports. Not a new metric the solver optimizes for, just a different cut of its output,
    so it can't change what gets shipped - it only reports on what already did."""
    high_risk_coverage_pct: float | None  # average % of planned items fully covered, moderate/high risk facilities
    low_risk_coverage_pct: float | None  # same, low risk facilities
    gap_percentage_points: float | None  # low - high; positive = high-risk facilities are worse served
    high_risk_facility_count: int
    low_risk_facility_count: int
    note: str | None = None  # set when there isn't enough data in both groups to compare


@dataclass
class ExplanationReport:
    explanations: list[Explanation]
    facility_summaries: list[FacilitySummary]


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def format_number(value) -> str:
    """Whole numbers without decimals, everything else to one decimal place."""
    value = float(value)
    if abs(value - round(value)) < 0.05:
        return str(int(round(value)))
    return f"{value:.1f}"


def format_percent(probability) -> str:
    return f"{int(round(probability * 100))}%"


def _plural(unit: str) -> str:
    """box -> boxes, pack -> packs, battery -> batteries; already-plural units are left alone."""
    if unit.endswith("s") and not unit.endswith(("ss", "us")):
        return unit
    if unit.endswith(("x", "ch", "sh", "ss", "z")):
        return unit + "es"
    if unit.endswith("y") and len(unit) > 1 and unit[-2] not in "aeiou":
        return unit[:-1] + "ies"
    return unit + "s"


def _singular(unit: str) -> str:
    """boxes -> box, packs -> pack, batteries -> battery; already-singular units are left alone."""
    if unit.endswith("ies") and len(unit) > 3:
        return unit[:-3] + "y"
    if unit.endswith(("xes", "ches", "shes", "sses", "zes")):
        return unit[:-2]
    if unit.endswith("s") and not unit.endswith(("ss", "us")):
        return unit[:-1]
    return unit


def _quantity(amount, unit) -> str:
    """
    "1 box", "104 packs" (defect D9: units are stored singular - box, pack, bottle - so
    recommendations used to read "Ship 104 pack of ..." / "Ship 30 bottle of ...").
    """
    text = format_number(amount)
    unit = unit or "units"
    return f"{text} {_singular(unit) if text == '1' else _plural(unit)}"


def _days(amount) -> str:
    text = format_number(amount)
    return f"{text} day" if text == "1" else f"{text} days"


def _is_zero(value) -> bool:
    return abs(value) <= TOLERANCE


def _illness_term(supply, settings) -> float:
    """gamma x illness weight for this supply, 0 when there's no supply or no illness
    category - mirrors the same term the solver adds into risk_weight (SCRUM-62)."""
    if supply is None or supply.illness_category is None:
        return 0.0
    weight = (settings.illness_weight or ILLNESS_WEIGHT).get(supply.illness_category, DEFAULT_ILLNESS_WEIGHT)
    return settings.gamma * weight


def risk_band(probability) -> str:
    if probability >= HIGH_RISK_THRESHOLD:
        return "high"
    if probability >= MODERATE_RISK_THRESHOLD:
        return "moderate"
    return "low"


# ---------------------------------------------------------------------------
# Per-allocation reasons
# ---------------------------------------------------------------------------

def _status(allocation: Allocation) -> str:
    shipped = allocation.quantity > 0
    gap_before = not _is_zero(allocation.stockout_days_before)
    gap_after = not _is_zero(allocation.stockout_days_after)
    below_target_after = not _is_zero(allocation.below_target_days_after)

    if shipped and gap_after:
        return STATUS_PARTIAL
    if shipped and gap_before:
        return STATUS_URGENT
    if shipped:
        return STATUS_TOP_UP
    if gap_after or below_target_after:
        return STATUS_NO_SPACE
    return STATUS_NOT_NEEDED


def _criticality_reason(allocation, product_name) -> Reason:
    tier = allocation.criticality
    return Reason(
        factor="criticality",
        text=f"{product_name} is classed as {TIER_LABELS[tier]}, {TIER_PRIORITY_TEXT[tier]}.",
        facts={"criticality": tier},
    )


def _inventory_reason(allocation, supply, unit) -> Reason:
    stock = supply.stock_on_hand
    demand = supply.daily_demand
    coverage = allocation.coverage_days
    days_of_stock = stock / demand
    facts = {
        "stock_on_hand": stock,
        "daily_demand": demand,
        "days_of_stock": days_of_stock,
        "coverage_days": coverage,
    }

    if _is_zero(stock):
        text = (f"There is no stock on hand, and stock has to last {_days(coverage)} "
                f"until the next delivery arrives.")
    elif stock < allocation.protection_target - TOLERANCE:
        text = (f"Only {_quantity(stock, unit)} are on hand, enough for about {_days(days_of_stock)} "
                f"at the forecast rate - less than the {_days(coverage)} until the next delivery arrives.")
    elif stock < allocation.full_target - TOLERANCE:
        facts["full_target"] = allocation.full_target
        text = (f"The {_quantity(stock, unit)} on hand (about {_days(days_of_stock)}) last until the next "
                f"delivery in {_days(coverage)}, but are below the safety-stock target of "
                f"{_quantity(allocation.full_target, unit)}.")
    else:
        text = (f"The {_quantity(stock, unit)} on hand (about {_days(days_of_stock)}) already last until "
                f"the next delivery in {_days(coverage)}, including safety stock.")

    reorder_point = supply.reorder_point
    if reorder_point is not None and reorder_point > 0 and stock <= reorder_point:
        facts["reorder_point"] = reorder_point
        text += f" Stock is at or below its reorder point of {_quantity(reorder_point, unit)}."

    return Reason(factor="inventory", text=text, facts=facts)


def _demand_reason(allocation, supply, unit) -> Reason:
    demand = supply.daily_demand
    facts = {
        "daily_demand": demand,
        "protection_target": allocation.protection_target,
        "coverage_days": allocation.coverage_days,
    }
    text = (f"Forecast use is about {_quantity(demand, unit)} a day, so about "
            f"{_quantity(allocation.protection_target, unit)} are needed to cover the "
            f"{_days(allocation.coverage_days)} until the next delivery.")

    safety = allocation.full_target - allocation.protection_target
    if safety >= MIN_SAFETY_STOCK_TO_MENTION:
        facts["safety_stock"] = safety
        facts["full_target"] = allocation.full_target
        text += (f" Because daily use varies, the plan adds about {_quantity(safety, unit)} of safety "
                 f"stock (target {_quantity(allocation.full_target, unit)}).")

    return Reason(factor="demand", text=text, facts=facts)


def _stockout_risk_reason(allocation, supply, settings) -> Reason:
    probability = allocation.stockout_probability_used
    facts = {"stockout_probability": probability, "alpha": settings.alpha}
    percent = format_percent(probability)
    illness_term = _illness_term(supply, settings)

    if _is_zero(settings.alpha) and _is_zero(illness_term):
        text = (f"The stockout-risk model estimates a {percent} chance of running out, but risk "
                f"weighting was switched off for this run, so it did not affect the plan.")
    else:
        # The solver multiplies this item's stockout-days by 1 + alpha x probability + gamma x illness weight.
        risk_weight = 1 + settings.alpha * probability + illness_term
        facts["risk_weight"] = risk_weight
        if illness_term > TOLERANCE:
            facts["illness_category"] = supply.illness_category
            text = (f"The stockout-risk model estimates a {risk_band(probability)} ({percent}) chance of "
                    f"running out, and this item is in the {supply.illness_category} illness category, so "
                    f"in the plan a shortage of it counts {format_number(risk_weight)} times as much as one "
                    f"with no predicted risk or illness weighting.")
        else:
            text = (f"The stockout-risk model estimates a {risk_band(probability)} ({percent}) chance of running "
                    f"out, so in the plan a shortage of this item counts {format_number(risk_weight)} times as "
                    f"much as one with no predicted risk.")

    return Reason(factor="stockout_risk", text=text, facts=facts)


def _illness_only_reason(supply, settings) -> Reason:
    """Illness-category weight on its own, for when there's no stockout-risk prediction to
    combine it with - never claims a probability the plan doesn't actually have."""
    illness_term = _illness_term(supply, settings)
    risk_weight = 1 + illness_term
    return Reason(
        factor="stockout_risk",
        text=(f"No stockout-risk prediction was available, but this item is in the "
              f"{supply.illness_category} illness category, so in the plan a shortage of it still "
              f"counts {format_number(risk_weight)} times as much as one with no illness weighting."),
        facts={"illness_category": supply.illness_category, "risk_weight": risk_weight},
    )


def _transport_reasons(allocation, facility, settings, facility_name) -> tuple[list[Reason], list[str]]:
    reasons, caveats = [], []
    lead_time = facility.lead_time_days
    buffer_days = facility.delay_buffer_days
    review = settings.review_period_days

    facts = {
        "lead_time_days": lead_time,
        "review_period_days": review,
        "coverage_days": allocation.coverage_days,
    }
    text = (f"Deliveries to {facility_name} take about {_days(lead_time)} and shipments go out every "
            f"{_days(review)}, so this shipment has to last {_days(allocation.coverage_days)}")
    if buffer_days > TOLERANCE:
        facts["delay_buffer_days"] = buffer_days
        text += f", including an extra {_days(buffer_days)} for possible delays"
    reasons.append(Reason(factor="transport", text=text + ".", facts=facts))

    level = facility.transport_risk_level
    if level in ("moderate", "high"):
        weather = [WEATHER_FACTOR_LABELS.get(f, f.replace("_", " ")) for f in facility.transport_risk_factors]
        cause = f" ({', '.join(weather)})" if weather else ""
        reasons.append(Reason(
            factor="transport",
            text=(f"Recent weather near {facility_name} shows {level} transport risk{cause}, which is "
                  f"why the extra {_days(buffer_days)} were added."),
            facts={"transport_risk_level": level, "delay_buffer_days": buffer_days,
                   "weather_factors": list(facility.transport_risk_factors)},
        ))
    elif level == "low":
        reasons.append(Reason(
            factor="transport",
            text=f"Recent weather near {facility_name} shows no adverse conditions, so no delay buffer was needed.",
            facts={"transport_risk_level": level},
        ))
    elif level == "unknown":
        caveats.append(
            f"Recent weather readings for {facility_name} are missing or incomplete, so transport risk is "
            f"unknown and a {format_number(buffer_days)}-day caution buffer was used instead of a weather-based one."
        )

    if _is_zero(lead_time):
        caveats.append(
            f"Delivery time to {facility_name} is recorded as 0 days. If deliveries actually take longer, "
            f"this item may need more than planned."
        )

    return reasons, caveats


def _outcome_reason(allocation, status, unit, capacity_used, capacity) -> Reason:
    before = allocation.stockout_days_before
    after = allocation.stockout_days_after
    quantity = allocation.quantity
    facts = {
        "quantity": quantity,
        "weight_kg": allocation.weight_kg,
        "stockout_days_before": before,
        "stockout_days_after": after,
    }
    capacity_text = ""
    if capacity_used is not None and capacity is not None:
        facts["capacity_used_kg"] = capacity_used
        facts["capacity_kg"] = capacity
        capacity_text = f" This facility's shipment uses {format_number(capacity_used)} of {format_number(capacity)} kg."

    without = f"Without a shipment, the facility would be out of stock for about {_days(before)} before the next delivery."

    if status == STATUS_URGENT:
        text = f"{without} Sending {_quantity(quantity, unit)} closes that gap."
    elif status == STATUS_PARTIAL:
        text = (f"{without} There was not enough shipment space to cover it fully: only "
                f"{_quantity(quantity, unit)} can be sent, leaving a gap of about {_days(after)}.{capacity_text}")
    elif status == STATUS_TOP_UP:
        text = (f"Stock already lasts until the next delivery. Sending {_quantity(quantity, unit)} "
                f"rebuilds safety stock, using space left over after more urgent needs.")
    elif status == STATUS_NO_SPACE and not _is_zero(after):
        text = (f"{without} All available shipment space was used by other supplies, so none is "
                f"sent this cycle.{capacity_text}")
    elif status == STATUS_NO_SPACE:
        facts["below_target_days_after"] = allocation.below_target_days_after
        text = ("Stock lasts until the next delivery but is below its safety-stock target; no shipment "
                f"space was left for a top-up this cycle.{capacity_text}")
    else:
        text = "Stock already covers the time until the next delivery, including safety stock, so nothing needs to be sent."

    return Reason(factor="outcome", text=text, facts=facts)


def _recommendation(allocation, status, product_name, facility_name, unit) -> str:
    quantity = _quantity(allocation.quantity, unit)
    weight = format_number(allocation.weight_kg)
    if status == STATUS_URGENT:
        return f"Ship {quantity} of {product_name} to {facility_name} ({weight} kg) - needed to avoid running out before the next delivery."
    if status == STATUS_PARTIAL:
        return (f"Ship {quantity} of {product_name} to {facility_name} ({weight} kg). This is not enough to fully "
                f"cover the need - look for extra shipment capacity.")
    if status == STATUS_TOP_UP:
        return f"Ship {quantity} of {product_name} to {facility_name} ({weight} kg) to rebuild safety stock."
    if status == STATUS_NO_SPACE and not _is_zero(allocation.stockout_days_after):
        return (f"{product_name} for {facility_name} does not fit in this shipment and is still expected to "
                f"run out - look for extra shipment capacity.")
    if status == STATUS_NO_SPACE:
        return f"{product_name} for {facility_name} does not fit in this shipment; stock still lasts until the next delivery."
    return f"No shipment of {product_name} to {facility_name} is needed this cycle."


def explain_allocation(
    allocation: Allocation,
    supply: SupplyInput | None = None,
    facility: FacilityInput | None = None,
    settings: SolverSettings | None = None,
    capacity_used_kg: float | None = None,
    facility_name: str | None = None,
    product_name: str | None = None,
    unit: str | None = None,
) -> Explanation:
    """
    Explain one line of the plan. `supply` and `facility` are the inputs the
    solver was given for it; when either is missing, the reasons that depend
    on it are left out and a caveat says so, rather than guessing.
    """
    settings = settings or SolverSettings()
    facility_name = facility_name or allocation.facility
    product_name = product_name or allocation.product
    status = _status(allocation)

    reasons = [_criticality_reason(allocation, product_name)]
    caveats = []

    if supply is not None and supply.stock_on_hand is not None and supply.daily_demand > 0:
        reasons.append(_inventory_reason(allocation, supply, unit))
        reasons.append(_demand_reason(allocation, supply, unit))
    else:
        caveats.append("Stock and demand details for this item were not available, so they are not explained here.")

    if supply is not None and supply.demand_is_cold_start_estimate:
        caveats.append(
            f"There is no usage history yet for this item at this facility, so its demand is a standard "
            f"estimate for the {supply.illness_category} illness category rather than a forecast. It will "
            f"switch to a real forecast once usage history builds up."
        )

    if supply is not None and supply.stockout_probability is None:
        caveats.append(
            "No stockout-risk prediction was available for this item, so the plan assumed no extra risk. "
            "Its real risk may be higher than the plan reflects."
        )
        if _illness_term(supply, settings) > TOLERANCE:
            reasons.append(_illness_only_reason(supply, settings))
    else:
        reasons.append(_stockout_risk_reason(allocation, supply, settings))

    if facility is not None:
        transport_reasons, transport_caveats = _transport_reasons(allocation, facility, settings, facility_name)
        reasons.extend(transport_reasons)
        caveats.extend(transport_caveats)
        capacity = facility.capacity_kg
    else:
        caveats.append("Delivery and weather details for this facility were not available, so they are not explained here.")
        capacity = None

    reasons.append(_outcome_reason(allocation, status, unit, capacity_used_kg, capacity))

    return Explanation(
        facility=allocation.facility,
        product=allocation.product,
        facility_name=facility_name,
        product_name=product_name,
        status=status,
        recommendation=_recommendation(allocation, status, product_name, facility_name, unit),
        reasons=reasons,
        caveats=caveats,
    )


# ---------------------------------------------------------------------------
# Excluded items and facility summaries
# ---------------------------------------------------------------------------

def explain_excluded(item: dict, facility_name: str | None = None, product_name: str | None = None) -> Explanation:
    """Explain a pair (or whole facility) the solver left out because an input was missing."""
    facility_name = facility_name or item["facility"]
    reason = item["reason"]

    if item.get("product") is None:
        if "capacity" in reason.lower():
            recommendation = (f"No shipment can be planned for {facility_name}: no weekly shipment capacity is "
                              f"recorded. Add its capacity to include it in the plan.")
        else:
            recommendation = f"No shipment can be planned for {facility_name}: {reason}"
        return Explanation(item["facility"], None, facility_name, None, STATUS_EXCLUDED,
                           recommendation, [], [reason])

    product_name = product_name or item["product"]
    lowered = reason.lower()
    if "no forecast demand" in lowered:
        # Defect D8: nothing is missing here - the item simply isn't being used - so it is "not needed",
        # not "excluded" (the Shipment View lists excluded items as needing data before they can be planned).
        recommendation = f"No shipment of {product_name} to {facility_name}: no use is forecast, so none is needed."
        return Explanation(item["facility"], item["product"], facility_name, product_name, STATUS_NOT_NEEDED,
                           recommendation, [], [reason])
    if "no stock count" in lowered:
        recommendation = (f"No recommendation for {product_name} at {facility_name}: no stock count is recorded, "
                          f"so the need can't be worked out. Record a stock count to include it.")
    else:
        recommendation = f"No recommendation for {product_name} at {facility_name}: {reason}"
    return Explanation(item["facility"], item["product"], facility_name, product_name, STATUS_EXCLUDED,
                       recommendation, [], [reason])


def _summarize_facility(facility, explanations, allocations, capacity_used, facility_name) -> FacilitySummary:
    shipped = [a for a in allocations if a.quantity > 0]
    gaps = [(e, a) for e, a in zip(explanations, allocations) if not _is_zero(a.stockout_days_after)]
    facts = {
        "supplies_shipped": len(shipped),
        "supplies_planned": len(allocations),
        "capacity_used_kg": capacity_used,
        "capacity_kg": facility.capacity_kg,
    }

    text = (f"{facility_name}: {len(shipped)} of {len(allocations)} supplies are in this shipment, using "
            f"{format_number(capacity_used)} of {format_number(facility.capacity_kg)} kg.")

    if gaps:
        items = ", ".join(
            f"{e.product_name} ({TIER_LABELS[a.criticality]}, about {_days(a.stockout_days_after)})" for e, a in gaps
        )
        facts["items_still_short"] = [
            {"product": e.product_name, "criticality": a.criticality, "stockout_days_after": a.stockout_days_after}
            for e, a in gaps
        ]
        text += (f" Shipment space ran out, so these supplies are still expected to be out of stock for part "
                 f"of the time before the next delivery: {items}.")
    elif any(not _is_zero(a.stockout_days_before) for a in allocations):
        text += " Every expected shortage before the next delivery is covered."
    elif allocations:
        text += " No supply here was expected to run out before the next delivery."

    if facility.transport_risk_level in ("moderate", "high"):
        facts["transport_risk_level"] = facility.transport_risk_level
        facts["delay_buffer_days"] = facility.delay_buffer_days
        text += (f" Weather risk is {facility.transport_risk_level}, so plans here cover an extra "
                 f"{_days(facility.delay_buffer_days)} for possible delays.")
    elif facility.transport_risk_level == "unknown":
        text += " Weather data is missing, so transport risk is unknown."

    return FacilitySummary(facility.facility, facility_name, text, facts)


def _facility_coverage_rate(facility, allocations) -> float | None:
    """Fraction of this facility's planned items with no expected shortage left after shipment.
    None when nothing was planned here at all (e.g. the facility was excluded) - there is
    nothing to measure coverage of, so it isn't counted as either fully or poorly covered."""
    items = [a for a in allocations if a.facility == facility.facility]
    if not items:
        return None
    covered = sum(1 for a in items if _is_zero(a.stockout_days_after))
    return covered / len(items)


def compute_equity_coverage(result: OptimizationResult, facilities: list[FacilityInput]) -> EquityCoverage:
    """
    SCRUM-63: compares coverage for facilities with elevated transport risk (moderate or
    high) against facilities with low risk, so the team can see whether remote/high-risk
    communities are being systematically under-served rather than just whether total demand
    is met. Facilities with unknown risk, or with nothing planned to measure, are left out of
    both groups rather than guessed into one.
    """
    high_rates, low_rates = [], []
    for facility in facilities:
        rate = _facility_coverage_rate(facility, result.allocations)
        if rate is None:
            continue
        if facility.transport_risk_level in ("moderate", "high"):
            high_rates.append(rate)
        elif facility.transport_risk_level == "low":
            low_rates.append(rate)

    high_pct = 100 * sum(high_rates) / len(high_rates) if high_rates else None
    low_pct = 100 * sum(low_rates) / len(low_rates) if low_rates else None
    gap = (low_pct - high_pct) if high_pct is not None and low_pct is not None else None

    note = None
    if gap is None:
        note = "Not enough facilities with a known, differing transport-risk level yet to compare."

    return EquityCoverage(
        high_risk_coverage_pct=high_pct,
        low_risk_coverage_pct=low_pct,
        gap_percentage_points=gap,
        high_risk_facility_count=len(high_rates),
        low_risk_facility_count=len(low_rates),
        note=note,
    )


def _priority_key(allocation, supply, settings):
    """Mirrors the solver's order: tier first, then risk-weighted stockout-days, then safety-stock gap."""
    probability = allocation.stockout_probability_used
    risk_weight = 1 + settings.alpha * probability + _illness_term(supply, settings)
    return (
        TIERS.index(allocation.criticality),
        -risk_weight * allocation.stockout_days_before,
        -risk_weight * (allocation.below_target_days_after + allocation.stockout_days_before),
    )


def explain_plan(
    result: OptimizationResult,
    facilities: list[FacilityInput],
    supplies: list[SupplyInput],
    settings: SolverSettings | None = None,
    facility_names: dict | None = None,
    product_names: dict | None = None,
    units: dict | None = None,
) -> ExplanationReport:
    """
    Explain a whole optimization result.

    Explanations come back most urgent first, following the same order the
    solver protects needs in: vital before essential before non-essential,
    then by how long (risk-weighted) the item would be out of stock without
    this shipment. Items that need nothing, then excluded items, come last.
    """
    settings = settings or SolverSettings()
    facility_names = facility_names or {}
    product_names = product_names or {}
    units = units or {}

    facility_by_name = {f.facility: f for f in facilities}
    supply_by_pair = {(s.facility, s.product): s for s in supplies}

    paired = []
    for allocation in result.allocations:
        supply = supply_by_pair.get((allocation.facility, allocation.product))
        explanation = explain_allocation(
            allocation,
            supply=supply,
            facility=facility_by_name.get(allocation.facility),
            settings=settings,
            capacity_used_kg=result.capacity_used_kg.get(allocation.facility),
            facility_name=facility_names.get(allocation.facility),
            product_name=product_names.get(allocation.product),
            unit=units.get(allocation.product),
        )
        paired.append((explanation, allocation, supply))

    needing = [p for p in paired if p[0].status != STATUS_NOT_NEEDED]
    not_needed = [p for p in paired if p[0].status == STATUS_NOT_NEEDED]
    needing.sort(key=lambda p: _priority_key(p[1], p[2], settings))
    for rank, (explanation, _, _) in enumerate(needing, start=1):
        explanation.rank = rank

    excluded = [
        explain_excluded(
            item,
            facility_name=facility_names.get(item["facility"]),
            product_name=product_names.get(item["product"]) if item.get("product") else None,
        )
        for item in result.excluded
    ]

    summaries = []
    for facility in facilities:
        if facility.facility not in result.capacity_used_kg:
            continue  # skipped by the solver; already explained as excluded
        pairs = [(e, a) for e, a, _ in paired if a.facility == facility.facility]
        summaries.append(_summarize_facility(
            facility,
            [e for e, _ in pairs],
            [a for _, a in pairs],
            result.capacity_used_kg[facility.facility],
            facility_names.get(facility.facility, facility.facility),
        ))

    explanations = [p[0] for p in needing] + [p[0] for p in not_needed] + excluded
    return ExplanationReport(explanations=explanations, facility_summaries=summaries)


def numbers_in(text: str) -> list[str]:
    """Every number written in a sentence - used by tests to check claims against facts."""
    return re.findall(r"\d+(?:\.\d+)?", text)


def supported_numbers(facts: dict) -> set[str]:
    """All the ways a fact value may legitimately appear in a sentence."""
    allowed = set()

    def add(value):
        if isinstance(value, bool) or value is None:
            return
        if isinstance(value, (int, float)) and math.isfinite(value):
            allowed.add(format_number(value))
            if 0 <= value <= 1:
                allowed.add(format_percent(value).rstrip("%"))
        elif isinstance(value, dict):
            for inner in value.values():
                add(inner)
        elif isinstance(value, (list, tuple)):
            for inner in value:
                add(inner)

    add(facts)
    return allowed
