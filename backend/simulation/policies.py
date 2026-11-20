"""
The policies compared in SCRUM-53. Each one decides a facility's next shipment
from a DecisionContext (see harness.py) and nothing else.

    NaivePolicy       restock the items with the lowest stock cover first
    V1RulePolicy      the V1 rule-based priority score (app/scoring.py, Progress Report 1)
    FullSystemPolicy  forecast + stockout-risk classifier + weather risk -> optimizer

The two baselines share one quantity rule (bring each item up to its average
usage x (review period + lead time), greedily, in priority order, until the
shipment is full), so the only difference between them is the order. The full
system uses the production pieces unchanged: the 7-day moving-average forecast
and demand-variability fallbacks from optimization/inputs.py, the XGBoost
stockout-risk classifier and its features (risk/), the weather delay buffer
table, and optimize_shipments. Its ablations switch off one ML input at a time.

"Stock" in every policy means the inventory position: on hand + in transit,
so no policy re-orders what is already on its way.
"""

import math

import pandas as pd

from app.scoring import PriorityInput, score_supply
from forecasting.quantile import MIN_HISTORY_DAYS as QUANTILE_MIN_HISTORY_DAYS
from forecasting.quantile import TIER_QUANTILE, train_quantile_model
from optimization.inputs import DELAY_BUFFER_DAYS, _demand_std, _forecast_demand
from optimization.solver import (
    SERVICE_LEVEL_Z,
    TIERS,
    FacilityInput,
    SolverSettings,
    SupplyInput,
    optimize_shipments,
)
from risk.dataset import SYNTHETIC_STOCK_MULTIPLIERS, WINDOW_STRIDE_DAYS
from risk.features import (
    CRITICALITY_RANK,
    DEFAULT_CRITICALITY_RANK,
    FEATURE_COLUMNS,
    MIN_HISTORY_DAYS,
    build_feature_row,
    compute_usage_statistics,
    to_feature_dict,
)
from risk.models import train_xgboost_classifier

FIT_TOLERANCE_KG = 1e-9


def inventory_position(context, product) -> float:
    return context.on_hand[product] + context.in_transit[product]


def average_usage(history) -> float:
    """All-history mean daily usage - what app/routers/priorities.py feeds the V1 score."""
    return sum(history) / len(history) if history else 0.0


def order_up_to_needs(context) -> dict:
    """Units to bring each item up to average usage x (review period + lead time)."""
    cover = context.review_period_days + context.lead_time_days
    needs = {}
    for item in context.items:
        target = average_usage(context.usage_history[item.product]) * cover
        needs[item.product] = max(0, math.ceil(target - inventory_position(context, item.product)))
    return needs


def greedy_fill(order, needs, weights, capacity_kg) -> dict:
    """Ship each item's full need in `order`, or as many units as still fit; then move on."""
    remaining = capacity_kg
    shipment = {}
    for product in order:
        need = needs.get(product, 0)
        if need <= 0:
            continue
        fit = min(need, math.floor((remaining + FIT_TOLERANCE_KG) / weights[product]))
        if fit > 0:
            shipment[product] = fit
            remaining -= fit * weights[product]
    return shipment


class NaivePolicy:
    """Lowest days of stock cover first, ignoring criticality, risk and transport."""

    name = "Naive"

    def decide(self, context):
        def cover(item):
            usage = average_usage(context.usage_history[item.product])
            return inventory_position(context, item.product) / usage if usage > 0 else math.inf

        order = [item.product for item in sorted(context.items, key=lambda i: (cover(i), i.product))]
        weights = {item.product: item.unit_weight_kg for item in context.items}
        return greedy_fill(order, order_up_to_needs(context), weights, context.capacity_kg)


class V1RulePolicy:
    """V1 priority score (criticality x 10 - buffer days), highest first."""

    name = "V1 rule-based"

    def decide(self, context):
        def score(item):
            usage = average_usage(context.usage_history[item.product])
            if usage <= 0:
                return -math.inf
            return score_supply(PriorityInput(
                facility=context.facility,
                product=item.product,
                quantity_on_hand=inventory_position(context, item.product),
                average_daily_usage=usage,
                delivery_time_days=context.lead_time_days,
                criticality=item.criticality,
            )).priority_score

        order = [item.product for item in sorted(context.items, key=lambda i: (-score(i), i.product))]
        weights = {item.product: item.unit_weight_kg for item in context.items}
        return greedy_fill(order, order_up_to_needs(context), weights, context.capacity_kg)


class BaseStockPolicy:
    """
    Classical periodic-review base-stock (order-up-to) policy - the textbook inventory baseline.

    Order-up-to level per item:  S = forecast x (R + L) + z_tier x sigma x sqrt(R + L)
    using the SAME forecast (7-day moving average), demand variability (std of the last 28 days)
    and service levels z (vital 1.65 / essential 1.28 / non-essential 0.84) as the full system.
    When the shipment can't hold everything, items go in criticality order (vital first), then
    lowest days of cover first, greedily.

    What it lacks compared with the full system: the optimizer (it fills greedily), the stockout-risk
    weighting and the weather delay buffer. So "Full system, no weather buffer" vs this policy isolates
    what the optimizer + risk weighting add on top of a well-tuned classical policy.
    """

    name = "Classical base-stock"

    def __init__(self, service_level_scale=1.0):
        self.service_level_scale = service_level_scale

    def decide(self, context):
        cover = context.review_period_days + context.lead_time_days
        needs, days_of_cover = {}, {}
        for item in context.items:
            history = list(context.usage_history[item.product])
            position = inventory_position(context, item.product)
            if not history:
                needs[item.product], days_of_cover[item.product] = 0, math.inf
                continue
            forecast = _forecast_demand(history)
            sigma = _demand_std(history, [], item.product)
            z = SERVICE_LEVEL_Z[item.criticality] * self.service_level_scale
            order_up_to = forecast * cover + z * sigma * math.sqrt(cover)
            needs[item.product] = max(0, math.ceil(order_up_to - position))
            days_of_cover[item.product] = position / forecast if forecast > 0 else math.inf

        order = [item.product for item in sorted(
            context.items,
            key=lambda i: (TIERS.index(i.criticality), days_of_cover[i.product], i.product),
        )]
        weights = {item.product: item.unit_weight_kg for item in context.items}
        return greedy_fill(order, needs, weights, context.capacity_kg)


# ---------------------------------------------------------------------------
# Full system
# ---------------------------------------------------------------------------

def train_stockout_classifier(views, label="outcome"):
    """
    The production classifier (risk/models.py), trained the way risk/dataset.py
    builds its training set - 28-day-stride windows, stock levels swept around
    each pair's breakeven, outcome labels by default - but on the pre-replay
    history only, so it never sees the days it will be asked about (an outcome
    label's "future" days all come from inside the history too).
    """
    rows = []
    for view in views:
        future_days = math.ceil(view.lead_time_days) if label == "outcome" else 0
        for item in view.items:
            history = list(view.history.get(item.product, ()))
            for window_end in range(MIN_HISTORY_DAYS, len(history) - future_days + 1, WINDOW_STRIDE_DAYS):
                window = history[:window_end]
                future = history[window_end:window_end + future_days] if label == "outcome" else None
                breakeven = compute_usage_statistics(window)["avg_usage"] * view.lead_time_days
                for multiplier in SYNTHETIC_STOCK_MULTIPLIERS:
                    row = build_feature_row(
                        facility=view.facility,
                        product=item.product,
                        quantity_on_hand=breakeven * multiplier,
                        reorder_point=0,
                        delivery_time_days=view.lead_time_days,
                        criticality=item.criticality,
                        daily_quantities=window,
                        quantity_on_hand_is_synthetic=True,
                        future_quantities=future,
                    )
                    rows.append({"at_risk": row.at_risk, **to_feature_dict(row)})
    data = pd.DataFrame(rows)
    if data.empty or data["at_risk"].nunique() < 2:
        return None
    return train_xgboost_classifier(data)


class FullSystemPolicy:
    """
    Forecasts, stockout risk and transport risk feeding optimize_shipments.

    use_risk_model=False  ablation: alpha = 0, the classifier has no effect
    use_weather=False     ablation: no weather delay buffer (B = 0)
    """

    def __init__(self, use_risk_model=True, use_weather=True, name=None, risk_label="outcome",
                 buffer_scale=1.0, service_level_scale=1.0, protect_vital_safety_stock=True,
                 safety_stock="quantile"):
        self.use_risk_model = use_risk_model
        self.use_weather = use_weather
        self.buffer_scale = buffer_scale  # sensitivity: multiplies the 0/2/5/2-day weather buffer table
        self.service_level_scale = service_level_scale  # sensitivity: multiplies the tier z values
        self.protect_vital_safety_stock = protect_vital_safety_stock  # False = original SCRUM-45 stage order
        if safety_stock not in ("normal", "quantile"):
            raise ValueError("safety_stock must be 'normal' or 'quantile'")
        self.safety_stock = safety_stock  # "quantile": learned demand quantiles instead of z x sigma x sqrt(H)
        self.quantile_model = None
        self.risk_label = risk_label  # "outcome" (production) or "rule" (the original label)
        self.name = name or "Full system"
        self.classifier = None

    def prepare(self, views):
        self.classifier = train_stockout_classifier(views, self.risk_label) if self.use_risk_model else None
        if self.safety_stock == "quantile":
            self.quantile_model = train_quantile_model(
                [view.history[item.product] for view in views for item in view.items]
            )

    def _quantile_safety_stock(self, context, histories, delay_buffer) -> dict:
        """Safety stock per item = learned tier quantile of demand over H, minus the point forecast x H."""
        if self.quantile_model is None:
            return {}
        horizon = context.review_period_days + context.lead_time_days + delay_buffer
        requests, products = [], []
        for item in context.items:
            history = histories[item.product]
            if len(history) >= QUANTILE_MIN_HISTORY_DAYS and sum(history[-7:]) > 0:
                requests.append((history, horizon, TIER_QUANTILE[item.criticality]))
                products.append(item.product)
        quantiles = self.quantile_model.total_demand_quantiles(requests)
        return {
            product: max(0.0, q - _forecast_demand(histories[product]) * horizon)
            for product, q in zip(products, quantiles)
        }

    def _probabilities(self, context, histories) -> dict:
        if self.classifier is None:
            return {}
        rows, products = [], []
        for item in context.items:
            history = histories[item.product]
            if len(history) < MIN_HISTORY_DAYS:
                continue
            stats = compute_usage_statistics(history)
            rows.append({
                "quantity_on_hand": inventory_position(context, item.product),
                "reorder_point": 0,
                "delivery_time_days": context.lead_time_days,
                "criticality_rank": CRITICALITY_RANK.get(item.criticality, DEFAULT_CRITICALITY_RANK),
                **stats,
            })
            products.append(item.product)
        if not rows:
            return {}
        probabilities = self.classifier.predict_proba(pd.DataFrame(rows)[FEATURE_COLUMNS])[:, 1]
        return {p: float(prob) for p, prob in zip(products, probabilities)}

    def decide(self, context):
        histories = {p: list(h) for p, h in context.usage_history.items()}
        probabilities = self._probabilities(context, histories)

        if self.use_weather:
            level = context.weather.risk_level if context.weather is not None else "unknown"
            delay_buffer = DELAY_BUFFER_DAYS[level] * self.buffer_scale
        else:
            level, delay_buffer = None, 0.0

        facility = FacilityInput(
            facility=context.facility,
            capacity_kg=context.capacity_kg,
            lead_time_days=context.lead_time_days,
            delay_buffer_days=delay_buffer,
            transport_risk_level=level,
        )
        learned_safety = (self._quantile_safety_stock(context, histories, delay_buffer)
                          if self.safety_stock == "quantile" else {})
        supplies = []
        for item in context.items:
            history = histories[item.product]
            if not history:
                continue
            supplies.append(SupplyInput(
                facility=context.facility,
                product=item.product,
                criticality=item.criticality,
                daily_demand=_forecast_demand(history),
                stock_on_hand=inventory_position(context, item.product),
                unit_weight_kg=item.unit_weight_kg,
                demand_std=_demand_std(history, [], item.product),
                stockout_probability=probabilities.get(item.product),
                safety_stock_units=learned_safety.get(item.product),
            ))

        settings = SolverSettings(
            review_period_days=context.review_period_days,
            alpha=1.0 if self.use_risk_model else 0.0,
            service_level_z={tier: z * self.service_level_scale for tier, z in SERVICE_LEVEL_Z.items()},
            protect_vital_safety_stock=self.protect_vital_safety_stock,
        )
        result = optimize_shipments([facility], supplies, settings)
        return {a.product: a.quantity for a in result.allocations if a.quantity > 0}


def default_policies():
    """The three SCRUM-53 policies, the classical baseline, and the full-system ablations/variants."""
    return [
        NaivePolicy(),
        V1RulePolicy(),
        BaseStockPolicy(),
        FullSystemPolicy(),
        FullSystemPolicy(use_risk_model=False, name="Full system, no stockout-risk model"),
        FullSystemPolicy(risk_label="rule", name="Full system, rule-label risk model"),
        FullSystemPolicy(protect_vital_safety_stock=False, name="Full system, original stage order"),
        FullSystemPolicy(safety_stock="normal", name="Full system, normal safety stock"),
        FullSystemPolicy(use_weather=False, name="Full system, no weather buffer"),
    ]
