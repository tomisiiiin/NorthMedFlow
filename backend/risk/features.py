"""
Feature engineering for the stockout-risk classifier (Week 7).

The label reuses the exact buffer_days <= 0 rule already built and tested
in app/scoring.py ("stock runs out at or before the next resupply") - not
a second, separate definition of "at risk." The classifier's job is to
learn to predict that same outcome from the same kind of inputs a real
monitoring system would have (current stock, reorder point, delivery
time, criticality, and recent usage-pattern statistics), rather than
being handed buffer_days itself as an input, which would just be reading
off the answer.

Worth being upfront about: because the label is a deterministic function
of quantity_on_hand/avg_usage/delivery_time_days (the same three numbers
feed both the label and several of the features), a classifier trained on
this can legitimately get very close to 100% precision/recall - it isn't
cheating, it's correctly recovering a known, simple, validated rule. The
usage_std/usage_trend features are what keep this from being a trivial
lookup: they add genuine signal/noise near the threshold where the
"recent average" used for labeling doesn't perfectly represent true
demand (e.g. a volatile or trending-upward product looks safe on average
usage alone but is riskier than a flat one with the same average). Future
real-world data (actual stockout events, not a rule-derived label) would
be the next step to properly test generalization beyond what the rule
already encodes.

Update (SCRUM-53 follow-up): that is exactly what the policy evaluation found -
a classifier trained on the rule label changed no shipment decision. The
production classifier is now trained on an OUTCOME label instead: for a
snapshot at day t with stock S and delivery time L, did the usage that
actually happened over days t..t+L use up S? (outcome_label below). That
depends on future demand the features can't see, so the model has to learn
genuine risk - how likely a recent average is to under-estimate the next
L days given its volatility and trend - and its probability means
"chance of running out before resupply", not a restated rule. The rule label
is still available (no future_quantities) so the two can be compared.
"""

import math
from dataclasses import dataclass

from app.scoring import calculate_buffer_days, calculate_days_remaining

RECENT_WINDOW_DAYS = 7
OLDER_WINDOW_DAYS = 7
MIN_HISTORY_DAYS = RECENT_WINDOW_DAYS + OLDER_WINDOW_DAYS

CRITICALITY_RANK = {"vital": 3, "essential": 2, "non_essential": 1}
DEFAULT_CRITICALITY_RANK = CRITICALITY_RANK["essential"]

FEATURE_COLUMNS = [
    "quantity_on_hand",
    "reorder_point",
    "delivery_time_days",
    "criticality_rank",
    "avg_usage",
    "usage_std",
    "usage_trend",
]


def compute_usage_statistics(daily_quantities: list[float]) -> dict:
    """
    Rolling usage statistics from a sequence of daily usage values, oldest
    first. Needs at least 14 days: 7 to establish "recent" usage, 7 more
    before that to establish a trend to compare it against.
    """
    if len(daily_quantities) < MIN_HISTORY_DAYS:
        raise ValueError(
            f"At least {MIN_HISTORY_DAYS} days of usage history are required."
        )

    recent = daily_quantities[-RECENT_WINDOW_DAYS:]
    older = daily_quantities[-MIN_HISTORY_DAYS:-RECENT_WINDOW_DAYS]

    avg_usage = sum(recent) / len(recent)

    mean_all = sum(daily_quantities) / len(daily_quantities)
    variance = sum((x - mean_all) ** 2 for x in daily_quantities) / len(daily_quantities)
    usage_std = variance**0.5

    older_avg = sum(older) / len(older)
    # Positive -> usage has been climbing recently; negative -> falling.
    # Guarded against older_avg == 0 (not yet used before this window)
    # rather than dividing by zero.
    usage_trend = (avg_usage - older_avg) / older_avg if older_avg > 0 else 0.0

    return {
        "avg_usage": avg_usage,
        "usage_std": usage_std,
        "usage_trend": usage_trend,
    }


def realized_demand(future_quantities: list[float], days: float) -> float:
    """
    Usage that actually happened over the next `days` days (fractional days count
    pro rata), from the daily values that follow the snapshot, oldest first.
    """
    if days < 0:
        raise ValueError("days must be non-negative.")
    whole = int(days)
    needed = math.ceil(days)
    if len(future_quantities) < needed:
        raise ValueError(f"Need {needed} future days of usage, got {len(future_quantities)}.")
    total = float(sum(future_quantities[:whole]))
    if days > whole:
        total += (days - whole) * future_quantities[whole]
    return total


def outcome_label(quantity_on_hand: float, future_quantities: list[float], delivery_time_days: float) -> int:
    """
    Outcome label (SCRUM-53 follow-up): 1 if the usage that ACTUALLY happened before
    resupply arrived used up the stock, else 0. Unlike the rule label, this is not
    a function of the features - it depends on demand the model can't see.
    """
    return 1 if realized_demand(future_quantities, delivery_time_days) >= quantity_on_hand else 0


@dataclass
class StockoutFeatureRow:
    facility: str
    product: str
    quantity_on_hand: float
    reorder_point: float
    delivery_time_days: float
    criticality: str
    avg_usage: float
    usage_std: float
    usage_trend: float
    at_risk: int  # the label - see label_source
    quantity_on_hand_is_synthetic: bool = False
    label_source: str = "rule"  # "rule": buffer_days <= 0 (scoring.py); "outcome": realized usage used up the stock


def build_feature_row(
    facility: str,
    product: str,
    quantity_on_hand: float,
    reorder_point: float,
    delivery_time_days: float,
    criticality: str,
    daily_quantities: list[float],
    quantity_on_hand_is_synthetic: bool = False,
    future_quantities: list[float] | None = None,
) -> StockoutFeatureRow:
    """
    One labeled training example for a single facility/product snapshot.

    quantity_on_hand is normally the real observed stock level, but can be
    a hypothetical value instead (e.g. to balance a training set that has
    no real at-risk examples) - set quantity_on_hand_is_synthetic=True
    when it is, so that's never silently lost.

    Label: with future_quantities (the usage that followed the snapshot), the
    outcome label - did realized usage before resupply use up the stock?
    Without it, the original rule label (buffer_days <= 0), kept for comparison.
    """
    stats = compute_usage_statistics(daily_quantities)

    if future_quantities is not None:
        at_risk = outcome_label(quantity_on_hand, future_quantities, delivery_time_days)
        label_source = "outcome"
    else:
        days_remaining = calculate_days_remaining(quantity_on_hand, stats["avg_usage"])
        buffer_days = calculate_buffer_days(days_remaining, delivery_time_days)
        at_risk = 1 if buffer_days <= 0 else 0
        label_source = "rule"

    return StockoutFeatureRow(
        facility=facility,
        product=product,
        quantity_on_hand=quantity_on_hand,
        reorder_point=reorder_point,
        delivery_time_days=delivery_time_days,
        criticality=criticality,
        avg_usage=stats["avg_usage"],
        usage_std=stats["usage_std"],
        usage_trend=stats["usage_trend"],
        at_risk=at_risk,
        quantity_on_hand_is_synthetic=quantity_on_hand_is_synthetic,
        label_source=label_source,
    )


def to_feature_dict(row: StockoutFeatureRow) -> dict:
    """
    Numeric feature dict ready for a DataFrame/sklearn - criticality
    encoded as an ordinal rank (vital > essential > non_essential), the
    same ordering app/scoring.py already weights by, rather than a
    separate, inconsistent encoding.
    """
    return {
        "quantity_on_hand": row.quantity_on_hand,
        "reorder_point": row.reorder_point,
        "delivery_time_days": row.delivery_time_days,
        "criticality_rank": CRITICALITY_RANK.get(row.criticality, DEFAULT_CRITICALITY_RANK),
        "avg_usage": row.avg_usage,
        "usage_std": row.usage_std,
        "usage_trend": row.usage_trend,
    }
