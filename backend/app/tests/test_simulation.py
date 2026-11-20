"""
Tests for the SCRUM-53 simulation harness, its policies, scenarios and report.

Harness tests use tiny hand-built scenarios whose outcome can be worked out on
paper. Nothing here needs the gitignored data/ CSVs, so it runs in CI.
"""

import math
import statistics
import xml.etree.ElementTree as ET

import pytest

from simulation.harness import (
    DecisionContext,
    FacilityScenario,
    Item,
    PolicyError,
    Scenario,
    TrainingView,
    WeatherAssessment,
    run_policies,
    simulate,
)
from simulation.policies import (
    BaseStockPolicy,
    FullSystemPolicy,
    NaivePolicy,
    V1RulePolicy,
    greedy_fill,
    order_up_to_needs,
    train_stockout_classifier,
)
from simulation.report import findings, paired_difference, svg_chart
from simulation.scenarios import DELAY_MODELS, build_scenario, load_weather


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class FixedPolicy:
    """Ships the same quantities on every shipment day and records what it was shown."""

    def __init__(self, quantities=None, name="Fixed"):
        self.quantities = quantities or {}
        self.name = name
        self.contexts = []

    def decide(self, context):
        self.contexts.append(context)
        return dict(self.quantities)


def facility(items, demand, stock, capacity=100.0, lead=2, delays=None, history=None, horizon=None, review=7,
             weather=()):
    horizon = horizon or len(next(iter(demand.values())))
    shipments = math.ceil(horizon / review)
    return FacilityScenario(
        facility="Clinic",
        capacity_kg=capacity,
        lead_time_days=lead,
        items=tuple(items),
        history=history or {item.product: (5,) * 20 for item in items},
        demand=demand,
        initial_stock=stock,
        transit_delays=tuple(delays if delays is not None else [0] * shipments),
        weather=weather,
    )


def scenario(facilities, horizon, review=7):
    return Scenario(tuple(facilities), horizon, review, {"seed": 1, "noise": 0.0, "capacity_scale": 1.0})


IV = Item("IV bags", "vital", 1.0)
GLOVES = Item("Gloves", "essential", 1.0)
TAPE = Item("Tape", "non_essential", 1.0)


# ---------------------------------------------------------------------------
# Harness mechanics
# ---------------------------------------------------------------------------

class TestReplay:
    def test_demand_is_served_from_stock_and_shortfalls_count_as_stockout_days(self):
        """10 in stock, 4/day, no shipments: served 4, 4, 2, 0, 0 -> 3 stockout days (a partial day counts)."""
        sc = scenario([facility([IV], {"IV bags": (4,) * 5}, {"IV bags": 10})], horizon=5)

        result = simulate(sc, FixedPolicy())

        assert result.outcomes[0].served["IV bags"] == [4, 4, 2, 0, 0]
        assert result.metrics["vital_stockout_days"] == 3
        assert result.metrics["fill_rate"] == pytest.approx(10 / 20)

    def test_shipment_arrives_after_lead_time_plus_its_delay(self):
        """Shipped day 0, lead 2 + delay 1 -> usable from day 3, so only days 1 and 2 run short."""
        sc = scenario([facility([IV], {"IV bags": (5,) * 5}, {"IV bags": 5}, lead=2, delays=[1])], horizon=5)

        result = simulate(sc, FixedPolicy({"IV bags": 20}))

        assert result.outcomes[0].served["IV bags"] == [5, 0, 0, 5, 5]
        assert result.outcomes[0].shipments[0]["arrival_day"] == 3

    def test_zero_transit_shipment_is_usable_the_same_day(self):
        sc = scenario([facility([IV], {"IV bags": (5,)}, {"IV bags": 0}, lead=0)], horizon=1)

        result = simulate(sc, FixedPolicy({"IV bags": 5}))

        assert result.outcomes[0].served["IV bags"] == [5]

    def test_policy_decides_only_on_review_days(self):
        policy = FixedPolicy()
        sc = scenario([facility([IV], {"IV bags": (1,) * 20}, {"IV bags": 100})], horizon=20, review=7)

        simulate(sc, policy)

        assert [c.day for c in policy.contexts] == [0, 7, 14]

    def test_policy_sees_past_usage_but_never_future_demand(self):
        """At day d the policy has history + the first d replay days - nothing from day d onward."""
        demand = tuple(range(1, 15))
        policy = FixedPolicy()
        sc = scenario([facility([IV], {"IV bags": demand}, {"IV bags": 1000}, history={"IV bags": (9, 9)})],
                      horizon=14)

        simulate(sc, policy)

        assert policy.contexts[0].usage_history["IV bags"] == (9, 9)
        assert policy.contexts[1].usage_history["IV bags"] == (9, 9) + demand[:7]

    def test_policy_sees_stock_in_transit_separately_from_on_hand(self):
        """Shipped day 0 with a 10-day transit: still in transit at the day-7 decision."""
        policy = FixedPolicy({"IV bags": 3})
        sc = scenario([facility([IV], {"IV bags": (1,) * 14}, {"IV bags": 50}, lead=10)], horizon=14)

        simulate(sc, policy)

        day7 = policy.contexts[1]
        assert day7.in_transit["IV bags"] == 3
        assert day7.on_hand["IV bags"] == 50 - 7

    def test_training_view_contains_history_only(self):
        """prepare() must not be able to reach the replay's demand or delays."""
        assert not hasattr(TrainingView, "demand")
        seen = []

        class Spy(FixedPolicy):
            def prepare(self, views):
                seen.extend(views)

        sc = scenario([facility([IV], {"IV bags": (1,) * 7}, {"IV bags": 5})], horizon=7)
        simulate(sc, Spy())

        assert len(seen) == 1
        assert not hasattr(seen[0], "demand") and not hasattr(seen[0], "transit_delays")

    def test_running_twice_gives_identical_results(self):
        sc = scenario([facility([IV, GLOVES], {"IV bags": (4,) * 14, "Gloves": (6,) * 14},
                                {"IV bags": 10, "Gloves": 10}, capacity=30)], horizon=14)

        first, second = simulate(sc, NaivePolicy()), simulate(sc, NaivePolicy())

        assert first.metrics == second.metrics


class TestDecisionValidation:
    @pytest.mark.parametrize("decision", [{"IV bags": -1}, {"IV bags": 1.5}, {"Unknown": 1}, {"IV bags": True}])
    def test_invalid_quantities_are_rejected(self, decision):
        sc = scenario([facility([IV], {"IV bags": (1,)}, {"IV bags": 5})], horizon=1)

        with pytest.raises(PolicyError):
            simulate(sc, FixedPolicy(decision))

    def test_over_capacity_is_rejected(self):
        sc = scenario([facility([IV], {"IV bags": (1,)}, {"IV bags": 5}, capacity=10)], horizon=1)

        with pytest.raises(PolicyError, match="over the 10.00 kg capacity"):
            simulate(sc, FixedPolicy({"IV bags": 11}))

    def test_scenario_with_too_little_demand_is_rejected(self):
        sc = scenario([facility([IV], {"IV bags": (1,) * 3}, {"IV bags": 5}, horizon=5)], horizon=5)

        with pytest.raises(ValueError, match="demand shorter than the horizon"):
            simulate(sc, FixedPolicy())


class TestMetrics:
    def test_weighted_stockout_days_use_3_2_1(self):
        """One stockout day each for vital, essential, non-essential -> 3 + 2 + 1 = 6."""
        items = [IV, GLOVES, TAPE]
        demand = {i.product: (1, 1) for i in items}
        sc = scenario([facility(items, demand, {i.product: 1 for i in items})], horizon=2)

        metrics = simulate(sc, FixedPolicy()).metrics

        assert metrics["stockout_days"] == {"vital": 1, "essential": 1, "non_essential": 1}
        assert metrics["weighted_stockout_days"] == 6
        assert metrics["vital_fill_rate"] == pytest.approx(0.5)

    def test_capacity_use_is_shipped_over_offered_weight(self):
        """Two shipments of 4 kg out of 10 kg each -> 40%."""
        sc = scenario([facility([IV], {"IV bags": (0,) * 14}, {"IV bags": 0}, capacity=10)], horizon=14)

        metrics = simulate(sc, FixedPolicy({"IV bags": 4})).metrics

        assert metrics["capacity_use"] == pytest.approx(0.4)


# ---------------------------------------------------------------------------
# Policies
# ---------------------------------------------------------------------------

def context(items, on_hand, history, capacity, lead=2, in_transit=None, weather=None):
    return DecisionContext(
        facility="Clinic", day=0, review_period_days=7, capacity_kg=capacity, lead_time_days=lead,
        items=tuple(items), usage_history=history, on_hand=on_hand,
        in_transit=in_transit or {i.product: 0 for i in items}, weather=weather,
    )


class TestBaselinePolicies:
    def test_greedy_fill_ships_partial_units_then_keeps_filling_lighter_items(self):
        weights = {"Heavy": 3.0, "Light": 1.0}

        shipment = greedy_fill(["Heavy", "Light"], {"Heavy": 5, "Light": 2}, weights, capacity_kg=10)

        assert shipment == {"Heavy": 3, "Light": 1}

    def test_order_up_to_counts_stock_in_transit(self):
        """Average 2/day x (7 + 2) = 18 target; 5 on hand + 10 on the way -> needs 3."""
        ctx = context([IV], {"IV bags": 5}, {"IV bags": (2,) * 10}, 100, in_transit={"IV bags": 10})

        assert order_up_to_needs(ctx) == {"IV bags": 3}

    def test_naive_restocks_lowest_cover_first_regardless_of_criticality(self):
        """Tape has 1 day of cover, IV bags 3 - with room for one item, naive picks tape."""
        items = [IV, TAPE]
        ctx = context(items, {"IV bags": 6, "Tape": 2}, {"IV bags": (2,) * 10, "Tape": (2,) * 10}, capacity=16)

        assert NaivePolicy().decide(ctx) == {"Tape": 16}

    def test_v1_restocks_vital_first(self):
        """Same situation: V1's criticality weight puts IV bags first."""
        items = [IV, TAPE]
        ctx = context(items, {"IV bags": 6, "Tape": 2}, {"IV bags": (2,) * 10, "Tape": (2,) * 10}, capacity=16)

        assert V1RulePolicy().decide(ctx) == {"IV bags": 12, "Tape": 4}

    def test_base_stock_orders_up_to_forecast_cover_plus_safety_stock(self):
        """Forecast 4/day x (7 + 2) = 36, sigma 0 -> no safety stock; 6 on hand -> 30."""
        ctx = context([IV], {"IV bags": 6}, {"IV bags": (4,) * 30}, capacity=100)

        assert BaseStockPolicy().decide(ctx) == {"IV bags": 30}

    def test_base_stock_adds_tier_safety_stock_from_demand_variability(self):
        """Alternating 2/6 usage: S = mean(last 7) x 9 + 1.65 x std(last 28) x sqrt(9)."""
        history = (2, 6) * 15
        ctx = context([IV], {"IV bags": 0}, {"IV bags": history}, capacity=1000)
        forecast = sum(history[-7:]) / 7  # 30 / 7
        sigma = statistics.pstdev(history[-28:])  # 2.0

        shipped = BaseStockPolicy().decide(ctx)["IV bags"]
        plain = BaseStockPolicy(service_level_scale=0).decide(ctx)["IV bags"]

        assert plain == math.ceil(forecast * 9)
        assert shipped == math.ceil(forecast * 9 + 1.65 * sigma * 3)
        assert shipped - plain >= 9

    def test_base_stock_fills_vital_before_lower_tiers_even_with_more_cover(self):
        """Tape has less cover, but base-stock ships by criticality first."""
        items = [IV, TAPE]
        ctx = context(items, {"IV bags": 6, "Tape": 2}, {"IV bags": (2,) * 30, "Tape": (2,) * 30}, capacity=14)

        assert BaseStockPolicy().decide(ctx) == {"IV bags": 12, "Tape": 2}

    def test_baselines_ship_nothing_when_stock_covers_the_cycle(self):
        ctx = context([IV], {"IV bags": 100}, {"IV bags": (2,) * 10}, 100)

        assert NaivePolicy().decide(ctx) == {} and V1RulePolicy().decide(ctx) == {}


class TestFullSystemPolicy:
    @pytest.fixture
    def small(self):
        items = [IV, GLOVES, TAPE]
        history = {i.product: tuple(5 + (d % 3) for d in range(60)) for i in items}
        demand = {i.product: (6,) * 14 for i in items}
        fac = facility(items, demand, {i.product: 20 for i in items}, capacity=40, lead=3,
                       history=history, weather=(WeatherAssessment("moderate", ("strong_wind_gust",)),) * 14)
        return scenario([fac], horizon=14)

    def test_runs_end_to_end_within_capacity(self, small):
        result = simulate(small, FullSystemPolicy())

        assert all(s["weight_kg"] <= 40 + 1e-6 for s in result.outcomes[0].shipments)
        assert result.outcomes[0].shipments[0]["quantities"]

    def test_protects_vital_first_when_capacity_is_tight(self, small):
        result = simulate(small, FullSystemPolicy())

        assert result.metrics["stockout_days"]["vital"] <= result.metrics["stockout_days"]["non_essential"]

    def test_classifier_is_trained_on_history_only(self, small):
        views = [TrainingView("Clinic", 40, 3, small.facilities[0].items, small.facilities[0].history)]

        classifier = train_stockout_classifier(views)

        assert classifier is not None
        assert hasattr(classifier, "predict_proba")

    def test_weather_buffer_raises_the_shipment_and_the_ablation_removes_it(self):
        """Same state, moderate weather: with the 2-day buffer the plan ships more than without it."""
        items = [IV]
        weather = WeatherAssessment("moderate")
        ctx = context(items, {"IV bags": 0}, {"IV bags": (4,) * 30}, capacity=1000, weather=weather)

        with_buffer = FullSystemPolicy(use_risk_model=False).decide(ctx)
        without = FullSystemPolicy(use_risk_model=False, use_weather=False).decide(ctx)

        assert with_buffer["IV bags"] == without["IV bags"] + 8  # 2 extra days x 4/day

    def test_buffer_scale_doubles_the_weather_buffer(self):
        """Moderate weather = 2 days; x2 -> 4 days -> 2 x 4/day = 8 more units than x1."""
        ctx = context([IV], {"IV bags": 0}, {"IV bags": (4,) * 30}, capacity=1000, weather=WeatherAssessment("moderate"))

        normal = FullSystemPolicy(use_risk_model=False).decide(ctx)["IV bags"]
        doubled = FullSystemPolicy(use_risk_model=False, buffer_scale=2).decide(ctx)["IV bags"]

        assert doubled == normal + 8

    def test_service_level_scale_zero_removes_safety_stock(self):
        """Alternating usage has sigma > 0, so z x 0 must ship less than the default z."""
        ctx = context([IV], {"IV bags": 0}, {"IV bags": (2, 6) * 15}, capacity=1000)

        default = FullSystemPolicy(use_risk_model=False, use_weather=False).decide(ctx)["IV bags"]
        no_safety = FullSystemPolicy(use_risk_model=False, use_weather=False,
                                     service_level_scale=0).decide(ctx)["IV bags"]

        assert no_safety == math.ceil(30 / 7 * 9)  # forecast (last 7 days sum to 30) x (7 + 2), nothing extra
        assert default > no_safety

    def test_all_policies_run_on_the_identical_scenario(self, small):
        results = run_policies(small, [NaivePolicy(), V1RulePolicy(), FullSystemPolicy()])

        demands = [r.outcomes[0].demand for r in results]
        assert demands[0] == demands[1] == demands[2]
        assert {r.policy for r in results} == {"Naive", "V1 rule-based", "Full system"}


# ---------------------------------------------------------------------------
# Scenarios from the project's synthetic data
# ---------------------------------------------------------------------------

class TestScenarios:
    def test_same_inputs_build_the_same_scenario(self):
        assert build_scenario(7, 0.15, 0.8) == build_scenario(7, 0.15, 0.8)

    def test_noise_and_capacity_levels_share_stock_and_delays_for_a_seed(self):
        """Paired comparisons across settings need the same starting point."""
        a, b = build_scenario(7, 0.0, 1.0), build_scenario(7, 0.3, 0.6)

        for fa, fb in zip(a.facilities, b.facilities):
            assert fa.transit_delays == fb.transit_delays
            assert fa.capacity_kg * 0.6 == pytest.approx(fb.capacity_kg)

    def test_holds_out_the_last_90_days(self):
        sc = build_scenario(42)
        fac = sc.facilities[0]

        assert sc.horizon_days == 90
        assert all(len(fac.history[i.product]) == 275 for i in fac.items)
        assert all(len(fac.demand[i.product]) == 90 for i in fac.items)

    def test_seed_42_without_noise_is_the_project_dataset(self):
        from scripts.generate_usage_data import generate_records

        first_row = generate_records(42)[0]
        sc = build_scenario(42)

        assert sc.facilities[0].facility == first_row["facility_name"]
        assert sc.facilities[0].history[first_row["product_name"]][0] == first_row["quantity_used"]

    def test_scenario_uses_the_migration_criticality_and_capacity(self):
        fac = {f.facility: f for f in build_scenario(42).facilities}["Iqaluit"]

        assert fac.capacity_kg == 950
        assert sum(1 for i in fac.items if i.criticality == "vital") == 6

    def test_no_delay_model_means_shipments_arrive_on_time(self):
        sc = build_scenario(7, delay_model=DELAY_MODELS["No delays"])

        assert all(d == 0 for f in sc.facilities for d in f.transit_delays)

    def test_systematic_lateness_adds_to_every_shipment_and_keeps_the_random_part_paired(self):
        base = build_scenario(7)
        late = build_scenario(7, extra_transit_days=2)

        for fb, fl in zip(base.facilities, late.facilities):
            assert [d + 2 for d in fb.transit_delays] == list(fl.transit_delays)

    def test_missing_weather_file_is_handled(self, tmp_path):
        assert load_weather(tmp_path / "missing.csv") is None
        assert build_scenario(42).facilities[0].weather[0] is None


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def rows_for(values):
    """values: {policy: [vital stockout-days per seed]} at one setting."""
    rows = []
    for policy, per_seed in values.items():
        for seed, v in enumerate(per_seed):
            rows.append({"seed": seed, "noise": 0.0, "capacity_scale": 1.0, "policy": policy,
                         "vital_stockout_days": v, "weighted_stockout_days": v, "fill_rate": 0.9,
                         "vital_fill_rate": 0.9, "capacity_use": 0.8})
    return rows


class TestReport:
    def test_consistent_improvement_is_reported_as_better(self):
        rows = rows_for({"Full system": [10, 12, 11], "Naive": [20, 25, 30]})

        d = paired_difference(rows, "vital_stockout_days", 1.0, 0.0, "Full system", "Naive")

        assert d["direction"] == "better"
        assert d["mean"] == pytest.approx(14)
        assert d["better"] == 3

    def test_disagreeing_seeds_are_reported_as_mixed_not_better(self):
        """The full system wins on average here, but not in every seed - no improvement may be claimed."""
        rows = rows_for({"Full system": [10, 30, 11], "Naive": [20, 25, 30]})

        d = paired_difference(rows, "vital_stockout_days", 1.0, 0.0, "Full system", "Naive")
        text = findings(rows, [("Full vs Naive", "Full system", "Naive")], metrics=("vital_stockout_days",))[0]

        assert d["direction"] == "mixed"
        assert "better in every seed in 0 of 1 settings" in text
        assert "Largest consistent gain" not in text

    def test_identical_results_are_reported_as_identical_not_mixed(self):
        rows = rows_for({"Full system": [10, 12], "Naive": [10, 12]})

        text = findings(rows, [("Full vs Naive", "Full system", "Naive")], metrics=("vital_stockout_days",))[0]

        assert "identical in 1 and mixed in 0" in text

    def test_higher_fill_rate_counts_as_better(self):
        rows = rows_for({"Full system": [1, 1], "Naive": [1, 1]})
        for r in rows:
            r["fill_rate"] = 0.95 if r["policy"] == "Full system" else 0.90

        d = paired_difference(rows, "fill_rate", 1.0, 0.0, "Full system", "Naive")

        assert d["direction"] == "better"

    def test_chart_is_valid_svg(self):
        rows = rows_for({"Full system": [10, 12], "Naive": [20, 25]})

        root = ET.fromstring(svg_chart(rows))

        assert root.tag.endswith("svg")
        assert len(root.findall("{http://www.w3.org/2000/svg}rect")) >= 4
