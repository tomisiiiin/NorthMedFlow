"""
Builds SCRUM-53 evaluation scenarios from the project's synthetic data.

Everything here is SYNTHETIC or an assumption; see docs/policy-evaluation.md,
"Assumptions and limitations", for the reasoning behind each value.

A scenario is fully determined by (seed, noise, capacity_scale, weather):
    usage           scripts/generate_usage_data.generate_records(seed) - the same
                    generator as the project dataset (seed 42 IS the project dataset)
    extra noise     each daily value x Normal(1, noise), on the whole year, so the
                    history a policy learns from is as noisy as the replay
    held-out days   the last 90 days of the year; the first 275 are history
    initial stock   average of the last 28 history days x Uniform(7, 14) days, per item
    capacity        weekly capacity from the SCRUM-45 migration x capacity_scale
    delays          per shipment, drawn from DELAY_MODEL by the weather risk level on
                    the departure day (real 2025 ECCC weather when available)

Each random ingredient uses its own seeded stream, so for a given seed the
initial stock and delays are identical across noise and capacity levels, and
every policy faces exactly the same scenario.
"""

import csv
import random
from datetime import timedelta
from pathlib import Path

from risk.transportation_features import assess_transportation_risk, build_feature_row
from scripts.generate_usage_data import START_DATE, generate_records
from simulation.harness import FacilityScenario, Item, Scenario, WeatherAssessment

REPLAY_DAYS = 90
REVIEW_PERIOD_DAYS = 7
DAYS_PER_YEAR = 365
# One to two weeks of stock: the first shipment (day 0 + 6-day transit) normally
# lands before an item runs out, so early stockouts reflect the policies rather
# than an arbitrary starting point.
INITIAL_COVER_DAYS = (7.0, 14.0)

# Mean planned transit in data/synthetic_shipments.csv is 6.0-6.6 days for every facility.
NOMINAL_LEAD_TIME_DAYS = 6

# Weekly cargo capacity, kg - supabase/migrations/20261112190000_add_optimization_inputs.sql.
WEEKLY_CAPACITY_KG = {
    "Iqaluit": 950,
    "Yellowknife": 1050,
    "Whitehorse": 1100,
    "Inuvik": 725,
    "Churchill": 775,
}

# Criticality - supabase/migrations/20261020040433_add_medical_product_criticality.sql.
# Unit weight, kg - supabase/migrations/20261112190000_add_optimization_inputs.sql.
PRODUCTS = {
    "N95 Respirators": ("vital", 0.4),
    "IV Fluid Bags": ("vital", 1.1),
    "IV Administration Sets": ("vital", 0.9),
    "Syringes": ("vital", 0.8),
    "Needles": ("vital", 0.4),
    "Sharps Disposal Containers": ("vital", 1.0),
    "Disposable Surgical Gloves": ("essential", 0.6),
    "Nitrile Examination Gloves": ("essential", 0.6),
    "Surgical Masks": ("essential", 0.3),
    "Disposable Gowns": ("essential", 1.5),
    "Alcohol Prep Pads": ("essential", 0.5),
    "Hand Sanitizer": ("essential", 0.6),
    "Sterile Gauze": ("essential", 0.3),
    "Saline Flushes": ("essential", 0.5),
    "Disposable Face Shields": ("essential", 1.0),
    "Specimen Collection Tubes": ("essential", 0.7),
    "Adhesive Bandages": ("non_essential", 0.2),
    "Medical Tape": ("non_essential", 0.1),
    "Thermometer Covers": ("non_essential", 0.3),
    "Disposable Underpads": ("non_essential", 1.2),
}

# Actual transit delay per shipment, by weather risk on the departure day:
# (probability of a delay, min extra days, max extra days). An ASSUMPTION - the
# synthetic shipments arrive 0.75 days late on average with no weather link, so
# there is no data to fit this to. Documented and ablated in the evaluation doc.
DELAY_MODEL = {
    "low": (0.10, 1, 2),
    "moderate": (0.35, 1, 4),
    "high": (0.60, 2, 6),
    "unknown": (0.20, 1, 3),
}

# Alternative delay models for the sensitivity analysis (scripts/sensitivity_analysis.py).
DELAY_MODELS = {
    "No delays": {level: (0.0, 0, 0) for level in DELAY_MODEL},
    "Assumed (default)": DELAY_MODEL,
    # Same chance and size whatever the weather: is the weather buffer's value the weather signal,
    # or just the extra days it adds?
    "Weather-independent": {level: (0.20, 1, 3) for level in DELAY_MODEL},
    "Severe": {level: (min(0.9, p * 2), low + 2, high + 2) for level, (p, low, high) in DELAY_MODEL.items()},
}

DEFAULT_WEATHER_FILE = Path(__file__).resolve().parents[2] / "data" / "real_weather_observations_structured.csv"


def load_weather(path=DEFAULT_WEATHER_FILE) -> dict | None:
    """{(community, "YYYY-MM-DD"): WeatherAssessment} from the structured ECCC file, or None if absent."""
    path = Path(path)
    if not path.exists():
        return None
    weather = {}
    with path.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            try:
                risk = assess_transportation_risk(build_feature_row(row))
            except ValueError:
                continue  # unrecognised community or an implausible reading -> treated as unknown
            weather[(row["location"], row["date"])] = WeatherAssessment(risk.risk_level, risk.triggered_factors)
    return weather


def _usage_by_pair(seed, noise):
    rng = random.Random(f"{seed}:noise")
    series = {}
    for row in generate_records(seed):  # already ordered by facility, product, date
        value = row["quantity_used"]
        if noise > 0:
            value = max(0, round(value * max(0.0, rng.gauss(1.0, noise))))
        series.setdefault((row["facility_name"], row["product_name"]), []).append(value)
    return series


def build_scenario(seed, noise=0.0, capacity_scale=1.0, weather=None,
                   replay_days=REPLAY_DAYS, review_period_days=REVIEW_PERIOD_DAYS,
                   delay_model=None, extra_transit_days=0) -> Scenario:
    """
    delay_model: one of DELAY_MODELS (default DELAY_MODEL).
    extra_transit_days: every shipment takes this many days longer than planners
    assume (a systematically under-estimated lead time) - sensitivity analysis.
    """
    delay_model = delay_model or DELAY_MODEL
    usage = _usage_by_pair(seed, noise)
    history_days = DAYS_PER_YEAR - replay_days
    stock_rng = random.Random(f"{seed}:stock")
    delay_rng = random.Random(f"{seed}:delay")
    shipments = -(-replay_days // review_period_days)

    facilities = []
    for community, weekly_capacity in WEEKLY_CAPACITY_KG.items():
        items, history, demand, initial_stock = [], {}, {}, {}
        for product, (criticality, weight) in PRODUCTS.items():
            series = usage[(community, product)]
            items.append(Item(product, criticality, weight))
            history[product] = tuple(series[:history_days])
            demand[product] = tuple(series[history_days:history_days + replay_days])
            recent = history[product][-28:]
            initial_stock[product] = round(sum(recent) / len(recent) * stock_rng.uniform(*INITIAL_COVER_DAYS))

        days = []
        for day in range(replay_days):
            date = (START_DATE + timedelta(days=history_days + day)).isoformat()
            days.append(weather.get((community, date), WeatherAssessment("unknown")) if weather else None)

        delays = []
        for n in range(shipments):
            today = days[n * review_period_days]
            probability, low, high = delay_model[today.risk_level if today else "unknown"]
            # Both numbers are always drawn, so every delay model consumes the same random stream and
            # the sensitivity comparison stays paired shipment by shipment.
            draw, size = delay_rng.random(), delay_rng.randint(low, high)
            extra = size if draw < probability else 0
            delays.append(extra + extra_transit_days)

        facilities.append(FacilityScenario(
            facility=community,
            capacity_kg=weekly_capacity * capacity_scale * review_period_days / 7,
            lead_time_days=NOMINAL_LEAD_TIME_DAYS,
            items=tuple(items),
            history=history,
            demand=demand,
            initial_stock=initial_stock,
            transit_delays=tuple(delays),
            weather=tuple(days),
        ))

    return Scenario(
        facilities=tuple(facilities),
        horizon_days=replay_days,
        review_period_days=review_period_days,
        label={"seed": seed, "noise": noise, "capacity_scale": capacity_scale},
    )
