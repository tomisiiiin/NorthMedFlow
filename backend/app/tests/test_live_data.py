"""
Tests for dynamic daily data (live_data/), its script and the /live endpoints.

All against the in-memory test database; the weather download is replaced with
fake rows, so nothing here touches the network or the real Supabase database.
"""

from datetime import date, datetime, time, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

import live_data.daily as daily
from app.database import get_db
from app.main import app
from app.models import (
    Facility,
    Inventory,
    MedicalProduct,
    Shipment,
    ShipmentItem,
    UsageRecord,
    WeatherObservation,
)
from live_data.daily import (
    DayAlreadySimulated,
    advance_day,
    advance_until,
    close_stale_shipments,
    daily_demand,
    latest_usage_date,
)
from live_data.weather import fetch_real_weather
from risk import predictor
from scripts.generate_usage_data import generate_usage

HISTORY_END = date(2026, 1, 4)  # a Sunday, so the next day is a Monday (shipment day)
MONDAY = HISTORY_END + timedelta(days=1)
TUESDAY = MONDAY + timedelta(days=1)


@pytest.fixture(autouse=True)
def _reset_models():
    predictor.reset_classifier_cache()
    yield
    predictor.reset_classifier_cache()


@pytest.fixture
def no_delays(monkeypatch):
    monkeypatch.setattr(daily, "DELAY_MODEL", {level: (0.0, 0, 0) for level in daily.DELAY_MODEL})


def seed(db, history_days=40, stock=200):
    """Two Iqaluit products from the demand model, one new oncology product, 40 days of history."""
    facility = Facility(name="Iqaluit Health Centre", community="Iqaluit", province_territory="Nunavut",
                        weekly_shipment_capacity_kg=500.0)
    db.add(facility)
    db.flush()
    products = [
        MedicalProduct(name="IV Fluid Bags", category="IV", criticality="vital", unit="bags", unit_weight_kg=1.1),
        MedicalProduct(name="Disposable Surgical Gloves", category="PPE", criticality="essential", unit="boxes",
                       unit_weight_kg=0.6),
        MedicalProduct(name="New Chemo Drug", category="Oncology", criticality="vital", unit="vials",
                       unit_weight_kg=0.1, illness_category="oncology"),
    ]
    db.add_all(products)
    db.flush()
    departure = datetime(2025, 12, 1, 9, tzinfo=timezone.utc)
    delivered = Shipment(facility_id=facility.id, status="delivered", planned_departure=departure,
                         expected_arrival=departure + timedelta(days=5), actual_arrival=departure + timedelta(days=5))
    db.add(delivered)
    db.flush()
    for product in products:
        db.add(Inventory(facility_id=facility.id, product_id=product.id, quantity_on_hand=stock))
        db.add(ShipmentItem(shipment_id=delivered.id, product_id=product.id, quantity=10))
        if product.illness_category != "oncology":
            db.add_all([
                UsageRecord(facility_id=facility.id, product_id=product.id,
                            usage_date=HISTORY_END - timedelta(days=d), quantity_used=8 + d % 5)
                for d in range(history_days)
            ])
    db.commit()
    return facility, products


def stock_of(db, facility, product):
    db.expire_all()
    return db.execute(select(Inventory.quantity_on_hand).where(
        Inventory.facility_id == facility.id, Inventory.product_id == product.id)).scalar_one()


def weather_row(community, day, temperature=-10.0, precipitation=1.0, wind=20.0):
    return {"location": community, "observed_at": f"{day.isoformat()}T00:00:00Z", "temperature_c": temperature,
            "precipitation_mm": precipitation, "snowfall_cm": None, "wind_speed_kmh": wind,
            "visibility_km": None, "weather_warning": None, "source": "test"}


# ---------------------------------------------------------------------------
# Demand
# ---------------------------------------------------------------------------

class TestDailyDemand:
    def test_uses_the_original_synthetic_demand_model(self):
        product = MedicalProduct(name="IV Fluid Bags", criticality="vital")
        import random

        expected = generate_usage(1.00, 8, TUESDAY, random.Random(f"{TUESDAY.isoformat()}:Iqaluit:IV Fluid Bags"))

        assert daily_demand(TUESDAY, "Iqaluit", product) == expected

    def test_same_day_always_gives_the_same_demand(self):
        product = MedicalProduct(name="Syringes", criticality="vital")

        assert daily_demand(TUESDAY, "Churchill", product) == daily_demand(TUESDAY, "Churchill", product)

    def test_new_products_use_their_illness_category_estimate(self):
        product = MedicalProduct(name="New Chemo Drug", criticality="vital", illness_category="oncology")

        assert daily_demand(TUESDAY, "Iqaluit", product) >= 1

    def test_unknown_products_without_a_category_have_no_demand(self):
        assert daily_demand(TUESDAY, "Iqaluit", MedicalProduct(name="Mystery item", criticality="essential")) == 0


# ---------------------------------------------------------------------------
# One day
# ---------------------------------------------------------------------------

class TestAdvanceDay:
    def test_adds_a_usage_row_per_item_and_lowers_stock_by_it(self, db_session):
        facility, products = seed(db_session)

        summary = advance_day(db_session, TUESDAY, plan=False)

        assert summary.usage_rows == 3
        for product in products:
            used = db_session.execute(select(UsageRecord.quantity_used).where(
                UsageRecord.product_id == product.id, UsageRecord.usage_date == TUESDAY)).scalar_one()
            assert stock_of(db_session, facility, product) == 200 - used

    def test_stock_never_goes_below_zero_and_the_shortfall_counts_as_a_stockout(self, db_session):
        facility, products = seed(db_session, stock=0)

        summary = advance_day(db_session, TUESDAY, plan=False)

        assert summary.stockouts == 3  # every item needed at least 1 and had none
        assert all(stock_of(db_session, facility, p) == 0 for p in products)

    def test_a_day_is_only_ever_simulated_once(self, db_session):
        seed(db_session)
        advance_day(db_session, TUESDAY, plan=False)

        with pytest.raises(DayAlreadySimulated):
            advance_day(db_session, TUESDAY, plan=False)
        with pytest.raises(DayAlreadySimulated):
            advance_day(db_session, HISTORY_END, plan=False)

    def test_only_that_days_real_weather_is_stored_and_never_twice(self, db_session):
        seed(db_session)
        rows = [weather_row("Iqaluit", TUESDAY), weather_row("Iqaluit", TUESDAY + timedelta(days=1))]

        first = advance_day(db_session, TUESDAY, rows, plan=False)

        assert first.weather_rows == 1
        count = db_session.execute(select(func.count()).select_from(WeatherObservation)).scalar_one()
        assert count == 1

    def test_shipment_due_today_arrives_and_adds_its_stock(self, db_session, no_delays):
        facility, products = seed(db_session)
        due = Shipment(facility_id=facility.id, status="in_transit",
                       planned_departure=datetime.combine(MONDAY, time(9), tzinfo=timezone.utc),
                       expected_arrival=datetime.combine(TUESDAY, time(17), tzinfo=timezone.utc))
        db_session.add(due)
        db_session.flush()
        db_session.add(ShipmentItem(shipment_id=due.id, product_id=products[0].id, quantity=50))
        db_session.commit()

        summary = advance_day(db_session, TUESDAY, plan=False)

        used = db_session.execute(select(UsageRecord.quantity_used).where(
            UsageRecord.product_id == products[0].id, UsageRecord.usage_date == TUESDAY)).scalar_one()
        assert summary.shipments_arrived == 1
        assert stock_of(db_session, facility, products[0]) == 200 + 50 - used
        db_session.expire_all()
        assert db_session.get(Shipment, due.id).status == "delivered"

    def test_a_delayed_shipment_arrives_later(self, db_session, monkeypatch):
        """Delay model forced to 'always 2 days late': not there on its expected day, there 2 days later."""
        monkeypatch.setattr(daily, "DELAY_MODEL", {level: (1.0, 2, 2) for level in daily.DELAY_MODEL})
        facility, products = seed(db_session)
        late = Shipment(facility_id=facility.id, status="in_transit",
                        planned_departure=datetime.combine(MONDAY, time(9), tzinfo=timezone.utc),
                        expected_arrival=datetime.combine(TUESDAY, time(17), tzinfo=timezone.utc))
        db_session.add(late)
        db_session.flush()
        db_session.add(ShipmentItem(shipment_id=late.id, product_id=products[0].id, quantity=50))
        db_session.commit()

        arrivals = [advance_day(db_session, TUESDAY + timedelta(days=d), plan=False).shipments_arrived
                    for d in range(3)]

        assert arrivals == [0, 0, 1]

    def test_shipment_day_books_the_optimizers_plan(self, db_session, no_delays):
        """Low stock on a Monday: the optimizer's plan is booked as an in-transit shipment within capacity."""
        facility, products = seed(db_session, stock=5)

        summary = advance_day(db_session, MONDAY)

        assert summary.shipments_planned == 1
        shipment = db_session.execute(select(Shipment).where(Shipment.status == "in_transit")).scalar_one()
        items = db_session.execute(select(ShipmentItem).where(ShipmentItem.shipment_id == shipment.id)).scalars().all()
        weights = {p.id: p.unit_weight_kg for p in products}
        assert sum(weights[i.product_id] * i.quantity for i in items) <= 500 + 1e-6
        assert {i.product_id for i in items} == {p.id for p in products}  # incl. the new oncology product
        assert shipment.expected_arrival.date() == MONDAY + timedelta(days=5)  # learned lead time

    def test_no_planning_on_other_days(self, db_session):
        seed(db_session, stock=5)

        assert advance_day(db_session, TUESDAY).shipments_planned == 0


class TestCatchUp:
    def test_fills_every_missing_day_up_to_the_target(self, db_session, no_delays):
        seed(db_session)

        summaries = advance_until(db_session, HISTORY_END + timedelta(days=10), plan=False)

        assert [s.day for s in summaries] == [HISTORY_END + timedelta(days=d) for d in range(1, 11)]
        assert latest_usage_date(db_session) == HISTORY_END + timedelta(days=10)

    def test_running_again_adds_nothing(self, db_session):
        seed(db_session)
        advance_until(db_session, TUESDAY, plan=False)

        assert advance_until(db_session, TUESDAY, plan=False) == []

    def test_stale_open_shipments_from_before_the_catch_up_are_cancelled(self, db_session):
        facility, _ = seed(db_session)
        old = Shipment(facility_id=facility.id, status="in_transit",
                       planned_departure=datetime(2025, 6, 1, tzinfo=timezone.utc),
                       expected_arrival=datetime(2025, 6, 6, tzinfo=timezone.utc))
        db_session.add(old)
        db_session.commit()

        assert close_stale_shipments(db_session, before=MONDAY) == 1
        db_session.expire_all()
        assert db_session.get(Shipment, old.id).status == "cancelled"

    def test_the_dashboard_numbers_change_from_day_to_day(self, client, db_session, no_delays):
        """The point of the feature: the priority list is different after a few days."""
        seed(db_session)
        before = {r["product_name"]: r["quantity_on_hand"] for r in client.get("/priorities/").json()}

        advance_until(db_session, HISTORY_END + timedelta(days=3), plan=False)
        after = {r["product_name"]: r["quantity_on_hand"] for r in client.get("/priorities/").json()}

        assert all(after[name] < before[name] for name in before)


# ---------------------------------------------------------------------------
# Models retrain as the data moves
# ---------------------------------------------------------------------------

def test_cached_models_retrain_once_the_data_moves_a_week(db_session, no_delays):
    seed(db_session, history_days=120)  # enough history for the quantile model to train
    first = predictor.get_quantile_model(db_session)

    advance_until(db_session, HISTORY_END + timedelta(days=6), plan=False)
    assert predictor.get_quantile_model(db_session) is first  # 6 new days: still cached

    advance_until(db_session, HISTORY_END + timedelta(days=7), plan=False)
    assert predictor.get_quantile_model(db_session) is not first  # 7 new days: retrained


# ---------------------------------------------------------------------------
# Real weather download (faked)
# ---------------------------------------------------------------------------

def test_weather_keeps_only_published_days_in_range_and_survives_an_outage():
    def fake_fetch(station_id, year):
        if station_id == 41883:  # Inuvik's station unreachable
            raise OSError("ECCC down")
        return [
            {"Date/Time": "2026-11-27", "Mean Temp (°C)": "-5", "Total Precip (mm)": "1"},
            {"Date/Time": "2026-11-28", "Mean Temp (°C)": "", "Total Precip (mm)": ""},  # not published yet
            {"Date/Time": "2026-12-05", "Mean Temp (°C)": "-9", "Total Precip (mm)": "0"},  # out of range
        ]

    rows = fetch_real_weather(date(2026, 11, 27), date(2026, 11, 30), fetch=fake_fetch)

    assert len(rows) == 4  # 5 communities, minus Inuvik, one published day each
    assert {r["observed_at"] for r in rows} == {"2026-11-27T00:00:00Z"}
    assert "Inuvik" not in {r["location"] for r in rows}


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

class TestLiveEndpoints:
    def test_status_reports_how_current_the_data_is(self, client, db_session):
        seed(db_session)

        body = client.get("/live/status").json()

        assert body["data_as_of"] == HISTORY_END.isoformat()
        assert body["days_behind"] == (date.today() - HISTORY_END).days

    def test_advance_adds_up_to_the_requested_days(self, client, db_session, monkeypatch, no_delays):
        seed(db_session)
        monkeypatch.setattr("app.routers.live.fetch_real_weather", lambda start, end: [])

        body = client.post("/live/advance", json={"max_days": 3}).json()

        assert body["days_added"] == 3
        assert body["data_as_of"] == (HISTORY_END + timedelta(days=3)).isoformat()
        assert [d["day"] for d in body["days"]][0] == MONDAY.isoformat()

    def test_advance_rejects_too_many_days_per_request(self, client, db_session):
        assert client.post("/live/advance", json={"max_days": 100}).status_code == 422

    @pytest.mark.parametrize("method, path", [("get", "/live/status"), ("post", "/live/advance")])
    def test_requires_login(self, testing_session_local, method, path):
        def override_get_db():
            db = testing_session_local()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        try:
            with TestClient(app) as anonymous:
                response = getattr(anonymous, method)(path, **({"json": {}} if method == "post" else {}))
        finally:
            app.dependency_overrides.pop(get_db, None)

        assert response.status_code == 403


# ---------------------------------------------------------------------------
# Only one update at a time (found by Tomisin: script, button and scheduled job could overlap)
# ---------------------------------------------------------------------------

class TestUpdateLock:
    def test_a_second_update_is_refused_while_one_is_running_and_writes_nothing(self, db_session):
        seed(db_session)

        with daily.update_lock(db_session):
            with pytest.raises(daily.UpdateInProgress):
                advance_until(db_session, TUESDAY, plan=False)

        assert latest_usage_date(db_session) == HISTORY_END

    def test_the_lock_is_released_after_a_run_even_if_it_failed(self, db_session, monkeypatch):
        seed(db_session)

        def boom(*args, **kwargs):
            raise RuntimeError("solver crashed")

        monkeypatch.setattr(daily, "advance_day", boom)
        with pytest.raises(RuntimeError):
            advance_until(db_session, TUESDAY, plan=False)
        monkeypatch.undo()

        assert len(advance_until(db_session, TUESDAY, plan=False)) == 2  # not stuck locked

    def test_website_gets_a_clear_409_while_another_update_runs(self, client, db_session, monkeypatch):
        seed(db_session)
        monkeypatch.setattr("app.routers.live.fetch_real_weather", lambda start, end: [])

        with daily.update_lock(db_session):
            response = client.post("/live/advance", json={"max_days": 2})

        assert response.status_code == 409
        assert "already running" in response.json()["detail"]

    def test_script_reports_skipped_instead_of_failing(self, monkeypatch, capsys):
        import scripts.advance_days as script

        class FakeSession:
            def close(self):
                pass

        monkeypatch.setattr(script, "SessionLocal", FakeSession)
        monkeypatch.setattr(script, "latest_usage_date", lambda db: HISTORY_END)
        monkeypatch.setattr(script, "fetch_real_weather", lambda start, end: [])

        def busy(*args, **kwargs):
            raise daily.UpdateInProgress("A data update is already running elsewhere.")

        monkeypatch.setattr(script, "advance_until", busy)
        monkeypatch.setattr("sys.argv", ["advance_days", "--until", TUESDAY.isoformat()])

        script.main()  # must not raise: the scheduled job should end as skipped, not failed

        assert "Skipped: A data update is already running" in capsys.readouterr().out


class FakePostgres:
    """Stands in for a Postgres engine so the advisory-lock path can be tested on the SQLite test database."""

    def __init__(self, lock_free):
        self.lock_free = lock_free
        self.statements = []
        self.closed = False
        self.dialect = type("Dialect", (), {"name": "postgresql"})()

    def get_bind(self):
        return self

    def connect(self):
        return self

    def execute(self, statement):
        sql = str(statement)
        self.statements.append(sql)
        result = self.lock_free if "pg_try_advisory_lock" in sql else True
        return type("Result", (), {"scalar_one": lambda _self: result})()

    def close(self):
        self.closed = True


def test_postgres_advisory_lock_is_taken_and_released():
    fake = FakePostgres(lock_free=True)

    with daily.update_lock(fake):
        assert any("pg_try_advisory_lock" in s for s in fake.statements)

    assert any("pg_advisory_unlock" in s for s in fake.statements)
    assert fake.closed


def test_postgres_lock_held_by_another_process_refuses_the_update():
    fake = FakePostgres(lock_free=False)

    with pytest.raises(daily.UpdateInProgress, match="already running elsewhere"):
        with daily.update_lock(fake):
            pass

    assert fake.closed
    with daily.update_lock(FakePostgres(lock_free=True)):  # and this process isn't left locked
        pass
