# Dynamic daily data

The original dataset was loaded once: synthetic usage for 2025, one inventory snapshot, one batch of shipments and
real weather up to the end of 2025. Nothing ever added a new day, so every page showed the same numbers forever.

The data is still synthetic, but it is now **dynamic**: every day the system moves forward one day, the same way the
clinics would. The dashboard, risk view, shipment plan and ML predictions change from day to day, and the system's
own shipment plans decide what arrives next.

## What happens each day

`backend/live_data/daily.py`, `advance_day(db, day)`:

| Step | What happens | Real or synthetic |
|---|---|---|
| 1. Weather | Today's observation for each of the five communities is downloaded from Environment and Climate Change Canada and stored (`live_data/weather.py`, reusing `scripts/pull_real_weather_data.py`) | **Real** |
| 2. Arrivals | Shipments due today arrive and their units are added to stock. A shipment can be late: the delay is drawn from the same delay model as the policy evaluation, using the real weather on its departure day | Synthetic delay, real weather |
| 3. Usage | Each clinic's demand for each item, from the same model that generated the 2025 data (season, weekday, ~2% spikes, ~10% noise) | Synthetic |
| 4. Stock | Stock on hand goes down by today's usage, never below zero; any shortfall is a stockout | Follows from 3 |
| 5. Planning | Every Monday the real optimizer (the same logic as `POST /optimize`, including both ML models) plans the next shipment for every facility, and it is booked to depart that day | **The real system** |

The ML models (stockout-risk classifier, safety-stock quantile model) retrain automatically once the data has moved a
week past what they were trained on (`risk/predictor.py`, `RETRAIN_AFTER_NEW_DAYS`), so the running server keeps up
without a restart.

Everything random is seeded by the date (and facility / product / shipment), so simulating the same day from the same
state always gives the same result, and a day is never simulated twice.

## Keeping it current

| How | When to use it |
|---|---|
| **Scheduled job** - `.github/workflows/daily-data.yml` runs every day at 12:00 UTC | Normal operation. Needs the repository secret `DATABASE_URL` (Settings → Secrets and variables → Actions) |
| **Script** - `python -m scripts.advance_days` (from `backend/`) | Catching up a long gap (e.g. the first run), or running it by hand. `--dry-run` shows what it would do; `--until YYYY-MM-DD` stops at a date |
| **Update button** - the "Data as of … · Update" indicator in the site header | Demos, or after the job hasn't run. Fills in up to 14 days per request and reloads the page |
| **API** - `GET /live/status`, `POST /live/advance` | What the button uses |

All of them only add days that are missing, so they can be run any number of times.

**Only one update runs at a time.** Whichever way an update is started, it first takes a database lock (a Postgres
advisory lock, `live_data.daily.update_lock`). If another update already holds it, the second one stops straight away
without writing anything: the website shows "A data update is already running", the script and the scheduled job
print "Skipped" (the job ends as successful, not failed). The lock belongs to the running process's database
connection, so a crashed run releases it automatically. This needs Supabase's session connection (port 5432, what
`.env` uses); the transaction pooler (port 6543) can't hold this kind of lock. Before the lock existed, overlapping
runs were already kept from double-writing a day by the one-row-per-item-per-day rule on `usage_records` and by each
day being one transaction - the second run just crashed instead of stopping cleanly.

**First run:** the data currently ends on 31 Dec 2025, so the first catch-up simulates every day from 1 Jan 2026 to
today (roughly 30-60 minutes against Supabase; afterwards each day takes seconds). It first marks shipments still
"planned" or "in transit" from 2025 as cancelled - delivering a year of leftover synthetic shipments on the first
simulated day would add a year of stock at once.

## Assumptions

- **Usage records hold demand.** On a stockout day the record still holds what the clinic needed, so forecasts keep
  seeing the real need instead of falling to zero while an item is out of stock.
- **New products** that the synthetic demand model doesn't know (e.g. ones added later) use their illness category's
  cold-start demand estimate, the same one the optimizer uses (SCRUM-62).
- **Shipments depart on Mondays** and are expected after the facility's learned delivery time; the actual arrival can
  be later, more often after bad weather.
- **Weather lags a day or so.** Environment Canada publishes each day's observation a day or two later; until then that
  community's transport risk is "unknown" (the existing fallback, which adds a 2-day caution buffer).

## Checking it

- Tests: `backend/app/tests/test_live_data.py` (23 tests: demand model, stock and stockouts, arrivals and delays,
  weekly planning, catch-up and idempotency, model retraining, weather download, endpoints) and
  `frontend/src/components/DataClock.test.jsx`.
- A local 8-week trial on the project's full setup (5 communities x 20 products, from a low starting stock): early
  stockouts while the first shipments are on their way, then a steady 4-5% of item-days short, with every facility
  receiving a weekly shipment planned by the optimizer.
