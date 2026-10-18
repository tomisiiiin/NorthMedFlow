"""
V1 prioritization scoring formula - decides which supply, at which
facility, should ship first when transport capacity is limited.

Why this design: "days remaining" alone doesn't capture real urgency - 20
days of stock sounds fine until you learn the next shipment is 25 days
out. The actual risk signal is buffer_days: the gap between how long
inventory will last and how long until resupply arrives. Criticality then
weights that risk by how severe a stockout of this specific supply is.

Known limitation (2026-10-17): criticality classification (VEN - Vital /
Essential / Non-essential) doesn't exist anywhere in the current schema.
medical_products.category is a product-TYPE label (PPE, Wound Care, IV
Supplies, ...), not a criticality rating - confirmed by checking the
actual seeded data, not assumed. Every supply defaults to "essential"
until real VEN data is added (flagged to Aditi - not blocking this work,
since the formula itself already takes criticality as a parameter and
needs no changes once real data exists, just a real value instead of the
default).

Also deferred: transport-capacity-aware allocation (fitting the priority
list into an actual shipment's weight/volume limit) - that's the Week 9
optimization engine's job. V1 only produces a priority ORDER, not a
capacity-constrained shipment plan.
"""

from dataclasses import dataclass


CRITICALITY_WEIGHTS = {
    "vital": 3,
    "essential": 2,
    "non_essential": 1,
}

# Placeholder until medical_products has a real criticality column - see
# module docstring. Using "essential" (the middle weight) rather than the
# highest or lowest, so an unclassified supply doesn't silently dominate
# or get buried in the priority list.
DEFAULT_CRITICALITY = "essential"

# Multiplies the criticality weight so it meaningfully shifts the score
# against buffer_days, which is typically in the tens of days. Without
# this, criticality (1-3) would barely matter next to buffer_days (-30 to
# +60 or so).
CRITICALITY_SCALE = 10


def calculate_days_remaining(quantity_on_hand: float, average_daily_usage: float) -> float:
    """
    How many days current stock will last at the recent usage rate.

    A supply with no recorded usage isn't "about to run out" - it isn't
    being consumed at all, so it's treated as effectively infinite days
    remaining (lowest possible priority) rather than dividing by zero.
    """
    if average_daily_usage <= 0:
        return float("inf")
    return quantity_on_hand / average_daily_usage


def calculate_buffer_days(days_remaining: float, delivery_time_days: float) -> float:
    """
    The actual risk signal: will stock run out before the next shipment
    arrives?
        buffer_days > 0  -> resupply beats the stockout
        buffer_days <= 0 -> stockout expected before/at resupply arrival
    """
    if days_remaining == float("inf"):
        return float("inf")
    return days_remaining - delivery_time_days


def calculate_priority_score(buffer_days: float, criticality: str = DEFAULT_CRITICALITY) -> float:
    """
    Higher score = ship this first.

    Subtracting buffer_days (rather than dividing by it) keeps the formula
    well-behaved exactly where it matters most: when buffer_days is zero
    or negative, a division would blow up or need special-casing, but
    subtraction just makes the score climb smoothly as the margin shrinks
    or goes negative.
    """
    if buffer_days == float("inf"):
        return float("-inf")  # never-used supply - lowest possible priority
    weight = CRITICALITY_WEIGHTS.get(criticality, CRITICALITY_WEIGHTS[DEFAULT_CRITICALITY])
    return (weight * CRITICALITY_SCALE) - buffer_days


@dataclass
class PriorityInput:
    facility: str
    product: str
    quantity_on_hand: float
    average_daily_usage: float
    delivery_time_days: float
    criticality: str = DEFAULT_CRITICALITY


@dataclass
class PriorityResult:
    facility: str
    product: str
    days_remaining: float
    buffer_days: float
    priority_score: float


def score_supply(item: PriorityInput) -> PriorityResult:
    """Runs one supply through the full formula, step by step."""
    days_remaining = calculate_days_remaining(item.quantity_on_hand, item.average_daily_usage)
    buffer_days = calculate_buffer_days(days_remaining, item.delivery_time_days)
    priority_score = calculate_priority_score(buffer_days, item.criticality)

    return PriorityResult(
        facility=item.facility,
        product=item.product,
        days_remaining=days_remaining,
        buffer_days=buffer_days,
        priority_score=priority_score,
    )


def rank_supplies(items: list[PriorityInput]) -> list[PriorityResult]:
    """Scores every supply and sorts most urgent (highest score) first."""
    results = [score_supply(item) for item in items]
    return sorted(results, key=lambda r: r.priority_score, reverse=True)
