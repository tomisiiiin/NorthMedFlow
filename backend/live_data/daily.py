"""
Dynamic daily data: advances the whole system one day at a time.

The original data was loaded once (usage for 2025, one stock snapshot, one
batch of weather), so every page showed the same numbers forever. Each call to
advance_day(db, day) does what would happen at the clinics on that day, so the
dashboard, risk view and shipment plan change from day to day:

    1. weather     today's REAL Environment Canada observation for each community
                   (passed in by the caller - see weather.py - so tests never hit the network)
    2. arrivals    shipments due today arrive and are added to stock; a shipment can
                   arrive late, more often when the weather on its departure day was bad
    3. usage       each clinic's usage of each item today, from the same synthetic demand
                   model as the original 2025 data (season, weekday, spikes, noise)
    4. stock       stock on hand goes down by today's usage (never below zero)
    5. planning    on the weekly shipment day, the real optimizer (POST /optimize's logic)
                   plans the next shipment for every facility, and it is booked to depart

So usage and stock are synthetic but evolve every day, weather is real, and the
system's own shipment plans decide what arrives next - the plan has consequences.

Everything random is seeded by the date (and facility/product/shipment), so
advancing the same day from the same state always gives the same result. A day
is simulated at most once: advance_day refuses a day on or before the latest
usage date already in the database.

Assumptions (documented in docs/dynamic-data.md):
  * usage_records hold each day's DEMAND, including any part that couldn't be
    served from stock, so the forecast keeps seeing real need during a stockout.
  * products the synthetic demand model doesn't know (e.g. ones added later) use
    their illness category's cold-start demand estimate, like the optimizer does.
"""

import random
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import Facility, Inventory, MedicalProduct, Shipment, ShipmentItem, UsageRecord, WeatherObservation
from optimization.inputs import ILLNESS_COLD_START_DAILY_DEMAND, build_optimizer_inputs
from optimization.solver import SolverSettings, optimize_shipments
from risk.transportation_features import assess_transportation_risk, build_feature_row
from scripts.generate_usage_data import FACILITIES as FACILITY_MULTIPLIERS
from scripts.generate_usage_data import PRODUCTS as PRODUCT_BASELINES
from scripts.generate_usage_data import generate_usage
from simulation.scenarios import DELAY_MODEL

SHIPMENT_WEEKDAY = 0  # Monday: the weekly shipment departs and the next one is planned
DEPARTURE_TIME = time(9, 0, tzinfo=timezone.utc)
ARRIVAL_TIME = time(17, 0, tzinfo=timezone.utc)
OPEN_STATUSES = ("planned", "in_transit")


class DayAlreadySimulated(ValueError):
    """Raised when asked to simulate a day that already has usage data."""


class UpdateInProgress(RuntimeError):
    """Raised when another process (script, website button or scheduled job) is already updating the data."""


# Only one update may write at a time, whichever way it was started (terminal script, the website's Update
# button, the scheduled GitHub Action). On Postgres this is a session-level advisory lock held on a dedicated
# connection for the whole catch-up: it is visible to every process using the database, and it is released
# automatically if the process dies, because it belongs to that connection. Within one process (e.g. two
# clicks on the button reaching the same server) a thread lock does the same job, and is all the SQLite
# test database needs.
UPDATE_LOCK_KEY = 4_812_607_355  # arbitrary, fixed id for "NorthMedFlow daily data update"
_process_lock = threading.Lock()


@contextmanager
def update_lock(db: Session):
    if not _process_lock.acquire(blocking=False):
        raise UpdateInProgress("A data update is already running. Try again when it has finished.")
    connection = None
    try:
        engine = db.get_bind()
        if engine.dialect.name == "postgresql":
            connection = engine.connect()
            acquired = connection.execute(select(func.pg_try_advisory_lock(UPDATE_LOCK_KEY))).scalar_one()
            if not acquired:
                raise UpdateInProgress(
                    "A data update is already running elsewhere (the update script, the website or the "
                    "scheduled job). Try again when it has finished."
                )
        yield
    finally:
        if connection is not None:
            try:
                connection.execute(select(func.pg_advisory_unlock(UPDATE_LOCK_KEY)))
            finally:
                connection.close()
        _process_lock.release()


@dataclass
class DaySummary:
    day: date
    weather_rows: int = 0
    usage_rows: int = 0
    units_demanded: int = 0
    stockouts: int = 0  # item-days where demand exceeded stock on hand
    shipments_arrived: int = 0
    units_arrived: int = 0
    shipments_planned: int = 0
    units_planned: int = 0
    notes: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def latest_usage_date(db: Session) -> date | None:
    """The last day the data covers - the system's 'today'."""
    return db.execute(select(func.max(UsageRecord.usage_date))).scalar_one_or_none()


def daily_demand(day: date, community: str, product: MedicalProduct) -> int:
    """
    Synthetic demand for one item at one clinic on one day, from the same model that
    generated the 2025 data (scripts/generate_usage_data.py). Seeded by date, community
    and product, so the same day always produces the same number.
    """
    baseline = PRODUCT_BASELINES.get(product.name)
    if baseline is None:
        baseline = ILLNESS_COLD_START_DAILY_DEMAND.get(product.illness_category)
    if baseline is None:
        return 0
    multiplier = FACILITY_MULTIPLIERS.get(community, 1.0)
    rng = random.Random(f"{day.isoformat()}:{community}:{product.name}")
    return generate_usage(multiplier, baseline, day, rng)


def _risk_level_on(db: Session, community: str, day: date) -> str:
    """Transport risk from the real weather observation for that community and day."""
    start = datetime.combine(day, time(0, 0), tzinfo=timezone.utc)
    observation = db.execute(
        select(WeatherObservation)
        .where(WeatherObservation.location == community,
               WeatherObservation.observed_at >= start,
               WeatherObservation.observed_at < start + timedelta(days=1))
        .limit(1)
    ).scalar_one_or_none()
    if observation is None:
        return "unknown"
    try:
        features = build_feature_row({
            "location": observation.location,
            "observed_at": observation.observed_at,
            "temperature_c": observation.temperature_c,
            "precipitation_mm": observation.precipitation_mm,
            "wind_speed_kmh": observation.wind_speed_kmh,
        })
    except ValueError:
        return "unknown"
    return assess_transportation_risk(features).risk_level


def transit_delay_days(db: Session, shipment: Shipment, community: str) -> int:
    """
    Extra days a shipment takes beyond its expected arrival. Drawn once per shipment from
    the same delay model as the policy evaluation (simulation/scenarios.py), using the real
    weather on its departure day, and seeded by the shipment id so it never changes.
    """
    departure = shipment.planned_departure.date() if shipment.planned_departure else None
    level = _risk_level_on(db, community, departure) if departure else "unknown"
    probability, low, high = DELAY_MODEL[level]
    rng = random.Random(f"delay:{shipment.id}")
    draw, size = rng.random(), rng.randint(low, high)
    return size if draw < probability else 0


def _as_date(value) -> date | None:
    if value is None:
        return None
    return value.date() if isinstance(value, datetime) else value


# ---------------------------------------------------------------------------
# One day
# ---------------------------------------------------------------------------

def _insert_weather(db: Session, day: date, weather_rows: list[dict], summary: DaySummary):
    for row in weather_rows:
        observed_at = datetime.fromisoformat(row["observed_at"].replace("Z", "+00:00"))
        if _as_date(observed_at) != day:
            continue
        exists = db.execute(
            select(WeatherObservation.id).where(WeatherObservation.location == row["location"],
                                                WeatherObservation.observed_at == observed_at)
        ).first()
        if exists:
            continue
        db.add(WeatherObservation(**{**row, "observed_at": observed_at}))
        summary.weather_rows += 1


def _receive_arrivals(db: Session, day: date, communities: dict, summary: DaySummary):
    open_shipments = db.execute(
        select(Shipment).where(Shipment.status.in_(OPEN_STATUSES), Shipment.expected_arrival.is_not(None))
    ).scalars().all()
    for shipment in open_shipments:
        community = communities.get(shipment.facility_id)
        arrives = _as_date(shipment.expected_arrival) + timedelta(days=transit_delay_days(db, shipment, community))
        if arrives > day:
            continue
        shipment.status = "delivered"
        shipment.actual_arrival = datetime.combine(day, ARRIVAL_TIME)
        items = db.execute(select(ShipmentItem).where(ShipmentItem.shipment_id == shipment.id)).scalars().all()
        for item in items:
            inventory = db.execute(
                select(Inventory).where(Inventory.facility_id == shipment.facility_id,
                                        Inventory.product_id == item.product_id)
            ).scalar_one_or_none()
            if inventory is None:
                db.add(Inventory(facility_id=shipment.facility_id, product_id=item.product_id,
                                 quantity_on_hand=item.quantity))
            else:
                inventory.quantity_on_hand += item.quantity
            summary.units_arrived += item.quantity
        summary.shipments_arrived += 1


def _record_usage(db: Session, day: date, summary: DaySummary):
    rows = db.execute(
        select(Inventory, Facility.community, MedicalProduct)
        .join(Facility, Inventory.facility_id == Facility.id)
        .join(MedicalProduct, Inventory.product_id == MedicalProduct.id)
    ).all()
    usage, stock_updates = [], []
    for inventory, community, product in rows:
        demand = daily_demand(day, community, product)
        if demand <= 0:
            continue
        usage.append({"facility_id": inventory.facility_id, "product_id": inventory.product_id,
                      "usage_date": day, "quantity_used": demand})
        if demand > inventory.quantity_on_hand:
            summary.stockouts += 1
        stock_updates.append({"id": inventory.id, "quantity_on_hand": max(0, inventory.quantity_on_hand - demand)})
        summary.units_demanded += demand
    if usage:
        db.execute(UsageRecord.__table__.insert(), usage)
    if stock_updates:
        db.execute(update(Inventory), stock_updates)
    summary.usage_rows = len(usage)


def _plan_next_shipments(db: Session, day: date, summary: DaySummary):
    """Run the production optimizer on today's data and book each facility's shipment."""
    facilities, supplies, notes = build_optimizer_inputs(db)
    if not facilities:
        return
    result = optimize_shipments(facilities, supplies, SolverSettings())
    lead_times = {f.facility: f.lead_time_days for f in facilities}
    by_facility = {}
    for allocation in result.allocations:
        if allocation.quantity > 0:
            by_facility.setdefault(allocation.facility, []).append(allocation)
    for facility_id, allocations in by_facility.items():
        departure = datetime.combine(day, DEPARTURE_TIME)
        shipment = Shipment(
            facility_id=_uuid(facility_id),
            status="in_transit",
            planned_departure=departure,
            expected_arrival=datetime.combine(day + timedelta(days=round(lead_times[facility_id])), ARRIVAL_TIME),
        )
        db.add(shipment)
        db.flush()
        for allocation in allocations:
            db.add(ShipmentItem(shipment_id=shipment.id, product_id=_uuid(allocation.product),
                                quantity=allocation.quantity))
            summary.units_planned += allocation.quantity
        summary.shipments_planned += 1


def _uuid(value):
    import uuid

    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def advance_day(db: Session, day: date, weather_rows: list[dict] | None = None, plan: bool = True) -> DaySummary:
    """
    Simulate one day and commit it. weather_rows: cleaned ECCC rows (any dates - only
    this day's are used). plan=False skips the weekly shipment planning (for tests).
    """
    latest = latest_usage_date(db)
    if latest is not None and day <= latest:
        raise DayAlreadySimulated(f"{day} is on or before the latest simulated day ({latest}).")

    summary = DaySummary(day=day)
    communities = dict(db.execute(select(Facility.id, Facility.community)).all())
    try:
        _insert_weather(db, day, weather_rows or [], summary)
        db.flush()
        _receive_arrivals(db, day, communities, summary)
        db.flush()
        _record_usage(db, day, summary)
        db.flush()
        # The bulk stock update bypasses already-loaded objects; reload them before planning reads stock.
        db.expire_all()
        if plan and day.weekday() == SHIPMENT_WEEKDAY:
            _plan_next_shipments(db, day, summary)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return summary


def close_stale_shipments(db: Session, before: date) -> int:
    """
    One-time clean-up before the first catch-up: the original synthetic data left shipments
    'planned' or 'in transit' with arrival dates long past. Delivering them all on the first
    simulated day would dump a year of stock at once, so they are marked cancelled instead.
    """
    start = datetime.combine(before, time(0, 0), tzinfo=timezone.utc)
    stale = db.execute(
        select(Shipment).where(Shipment.status.in_(OPEN_STATUSES), Shipment.expected_arrival < start)
    ).scalars().all()
    for shipment in stale:
        shipment.status = "cancelled"
    db.commit()
    return len(stale)


def advance_until(db: Session, until: date, weather_rows: list[dict] | None = None, plan: bool = True,
                  on_day=None) -> list[DaySummary]:
    """
    Simulate every missing day from the day after the latest usage date up to `until`
    (inclusive). Safe to run repeatedly - it only ever fills in days that are missing.
    Raises UpdateInProgress if another update is already running (see update_lock).
    """
    with update_lock(db):
        # Read the latest day only after taking the lock, so a run that waited on another
        # starts from where that one finished.
        latest = latest_usage_date(db)
        if latest is None:
            raise ValueError("No usage data yet - load the base dataset first (scripts/load_usage_data.py).")
        day = latest + timedelta(days=1)
        if day <= until:
            close_stale_shipments(db, before=day)
        summaries = []
        while day <= until:
            summary = advance_day(db, day, weather_rows, plan)
            summaries.append(summary)
            if on_day:
                on_day(summary)
            day += timedelta(days=1)
        return summaries
