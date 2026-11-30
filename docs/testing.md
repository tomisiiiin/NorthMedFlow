# Testing Strategy

How we test NorthMedFlow, and a running log of what's covered. This is the reference doc for
"what kinds of tests do we write and where" - individual test files carry the actual
Arrange-Act-Assert detail; this doc is the map, not the territory.

## Why we bother (especially for a capstone)

Two audiences care about this, for different reasons:
- **Us** - a bug caught by a test today is a 30-second fix. The same bug found by the
  supervisor during a demo, or three weeks from now buried under new code, costs a lot more.
- **The graders** - the course outline expects working, defensible software, not just a demo
  that happens to work once. A visible test suite (and this doc) is evidence the system behaves
  the way we claim it does, not just "trust us."

## Test types in this project, and where each lives

| Type | Tool | Lives in | Tests... |
|---|---|---|---|
| Unit tests | pytest | `backend/app/tests/` | pure logic in isolation - scoring formulas, feature engineering, one function at a time, no network/DB |
| API tests | pytest + `TestClient` | `backend/app/tests/` | FastAPI endpoints end-to-end (request in → response out), in-process, no real server |
| Component tests | Vitest + React Testing Library | `frontend/src/**/*.test.jsx` | one React component's rendered output/behavior in isolation |
| Integration tests | pytest (backend) / manual+scripted (full stack) | `backend/app/tests/` or noted manually | multiple pieces working together - e.g. data → API → prioritization → response |

Note: the scrum plan names "Jest" for component tests; we used **Vitest** instead since the
frontend is a Vite project - Vitest plugs directly into the existing `vite.config.js` (no
separate config to maintain) and is faster, while keeping the same Jest-compatible API
(`describe`/`it`/`expect`) so the testing conventions below are unaffected either way.

## Backend conventions (pytest)

- **File naming:** `test_<thing being tested>.py`, mirroring the module it covers where
  possible (e.g. a future `app/models/scoring.py` → `app/tests/test_scoring.py`).
- **Test naming:** `test_<condition>_<expected outcome>` - read it like a sentence. A failing
  test name should tell you what broke without opening the file.
- **One docstring per test** explaining *why* the case matters (edge case? regression? core
  behavior?) - not a restatement of the code.
- **Arrange–Act–Assert** inside the test body: set up inputs, call the thing once, assert on the
  result. Keep these three parts visually separate (blank line between them is enough).
- **Edge cases get their own test function**, not crammed into one big test with multiple
  asserts - when one fails, the test name alone should say which case broke.

### Running backend tests

Run from the **repo root** (`NorthMedFlow/`), not from inside `backend/`. Some tests (e.g.
`test_data_pipeline.py`) import scripts as `backend.scripts.<module>`, which only resolves when
the repo root is on the Python path - that happens automatically when `pytest`/`python -m pytest`
is invoked from there, but not when run from inside `backend/` itself.

```bash
# activate the venv from backend/, then cd back to the repo root before running pytest
cd backend
.venv/Scripts/activate          # or: .venv\Scripts\Activate.ps1 on PowerShell
cd ..

pytest backend/app/tests                       # run everything
pytest backend/app/tests -v                    # verbose - lists every test name + result
pytest backend/app/tests/test_health.py        # run one file
pytest backend/app/tests -k scoring            # run only tests whose name contains "scoring"
```

## Frontend conventions (Vitest + React Testing Library)

- **File naming:** `<Component>.test.jsx`, co-located next to the component it covers (e.g.
  `App.jsx` → `App.test.jsx` in the same folder) - unlike the backend's separate `tests/` folder,
  since this is the common RTL/Vitest convention.
- **Query by role/text, not CSS selectors:** `screen.getByRole('heading', { name: '...' })`
  rather than `container.querySelector('.some-class')` - queries the way a real user or screen
  reader identifies elements, and doesn't break just because a class name changes.
- **`render()` + `screen`** from `@testing-library/react` mounts a component into a fake DOM
  (`jsdom`) and lets you query/assert against it, same Arrange-Act-Assert shape as backend tests.
- **`@testing-library/jest-dom`** (loaded once via `src/test/setup.js`) adds matchers like
  `toBeInTheDocument()` - configured in `vite.config.js`'s `test.setupFiles`, so every test file
  gets it automatically.

### Running frontend tests

```bash
cd frontend
npm test              # runs Vitest in watch mode - reruns on file save, press q to quit
```

## Test log

Every test file added gets a row here - what it covers and which scrum-plan week it maps to.
Keeps this doc in sync with the actual suite without having to read every test file to find out.

| Date | Week | File | Covers |
|---|---|---|---|
| 2026-09-18 | 1 | `backend/app/tests/test_health.py` | `/health` endpoint returns 200 + expected body - smoke test proving the test setup itself works before writing anything that matters |
| 2026-09-25 | 2 | `backend/app/tests/test_data_pipeline.py` | Synthetic usage-data generator functions (`date_range`, `seasonal_factor`, `weekday_factor`, `generate_usage`) - Aditi's data pipeline |
| 2026-09-27 | 2 | `frontend/src/App.test.jsx` | `App` renders the NorthMedFlow heading - first frontend test, proving Vitest/RTL setup works |
| 2026-10-16 | 3 | `backend/app/tests/test_weather_validation.py` | Validates weather_observations-shaped data: required columns, known communities, plausible temperature range, non-negative fields, parseable dates, and missing-data rate per field/location (the check that would've auto-caught the precipitation bug from the real-weather-data pull). Runs against hand-written sample rows plus, if present locally, the real pulled CSV. |
| 2026-10-17 | 4 | `backend/app/tests/test_scoring.py` | V1 prioritization formula (`app/scoring.py`): days-remaining/buffer-days math, zero and negative usage/buffer edge cases, criticality ordering (vital > essential > non_essential), unknown-criticality fallback, and full ranking of multiple supplies. |
| 2026-10-20 | 4 | `backend/app/tests/conftest.py`, `test_communities.py`, `test_supplies.py`, `test_inventory.py`, `test_transport_conditions.py` | CRUD endpoints (SCRUM-25, Aditi): 46 tests - create / list / get / update / delete for communities, supplies, inventory and transport conditions, 404s for missing records, invalid input (e.g. negative quantities, empty updates), duplicates and missing linked facilities. `conftest.py` is the shared setup every API test uses: in-memory SQLite with the Postgres functions the schema needs, and a `TestClient` with the database dependency overridden. Also extended `test_scoring.py` (14 -> 20 tests) when criticality was added to products. |
| 2026-10-31 | 5 | `backend/app/tests/test_priorities.py`, `frontend/src/views/DashboardView.test.jsx`, `frontend/src/views/RiskView.test.jsx` | First Dashboard (SCRUM-28, Aditi): `/priorities/` calculates and ranks supplies and returns a null score when usage or delivery history is missing; Dashboard loading, summary + ranked table, API error and empty states; Risk View placeholder. |
| 2026-11-06 | 6 | `frontend/src/lib/supplyStatus.test.js` | Shared traffic-light status (SCRUM-28 follow-up, Aditi): critical / at risk / stable / no data from buffer days, deriving the buffer when the API omits it, more-severe status wins, each community rolled up to its worst supply, facilities that only appear in priorities kept. |
| 2026-11-06 | 6 | `backend/app/tests/test_ml_environment.py`, `backend/app/tests/test_forecasting.py` | ML environment and forecasting baselines (SCRUM-33/34, Aditi): the usage data loads and the models train and return metrics; moving-average predictions, insufficient-history errors, chronological train/test split, MAE / RMSE, leakage-safe feature generation, linear regression and XGBoost training. |
| 2026-11-12 | 8 | `backend/app/tests/test_transportation_risk.py` | Transportation-disruption risk baseline (SCRUM-39, Aditi): 20 tests - missing weather values (None, empty, NaN) never treated as zero, data coverage, unknown communities / missing timestamps / implausible readings rejected, and high / moderate / low / unknown risk from the adverse-weather indicators. |
| 2026-11-12 | 9 | `backend/app/tests/test_optimization.py` | Shipment optimization solver (SCRUM-46): hand-checked sample allocations, vital-before-non-essential under tight capacity, capacity never exceeded (capacity sweep), no over-shipping, shared fleet capacity, reproducibility, the SCRUM-45 worked example incl. the ML risk-weight ablation, missing-input fallbacks, and clear errors for invalid inputs. Mutation-checked: reversing the tier order or ignoring the risk weight makes tests fail. |
| 2026-11-18 | 10 | `backend/app/tests/test_explanations.py` | Plain-language explanation generator (SCRUM-49): sample-scenario recommendations and reasons checked word for word against the hand-checked plan, a reason for every prioritization factor, ranking (tier, then risk-weighted stockout days), "no unsupported claims" (every number in every sentence must appear in that reason's facts), no solver jargon, and missing inputs (no stockout prediction, unknown weather, 0-day lead time, no capacity, no stock count, no demand, allocation without its inputs). Also new cases in `test_optimize_endpoint.py` and `test_optimization_inputs.py`. Mutation-checked. |
| 2026-11-20 | 11 | `backend/app/tests/test_simulation.py` | Policy-evaluation simulation harness (SCRUM-53): hand-checkable replays (stock served, partial-day stockouts, arrival = lead time + delay, same-day zero-transit), decisions only on review days, policies never see future demand or delays (incl. what `prepare()` gets), invalid/over-capacity decisions rejected, metric definitions (3/2/1 weighting, fill rate, capacity use), Naive vs V1 ordering, full-system run + weather-buffer ablation, identical scenarios for all policies and across settings, and the report's "every seed must agree" claim rule. Follow-up: classical base-stock policy, weather-buffer and service-level scaling, alternative delay models. Plus `test_stockout_risk_features.py` (outcome label, chronological label evaluation) and `test_ml.py` (a database too young to train on outcomes gives a 404, not a 500). Runs without the gitignored data CSVs. Mutation-checked. |
| 2026-11-20 | 11 | `backend/app/tests/test_ml_integration.py` | Full system integration, forecast and risk half (SCRUM-51): for the same seeded database, `/ml/forecast`, `/ml/risk` and `/ml/transport-risk` match the demand, stockout probability and delay buffer `/optimize` plans with (per item, incl. two facilities x three tiers together); fallbacks for short history, no delivery history, no/incomplete/unusable weather; 422/404/403 handling. Regression tests for two 500s (D1, D2) and for D3 (forecast over calendar days, not records), all fixed here. Results and defects: `docs/integration-testing.md`. |
| 2026-11-29 | 12 | `backend/app/tests/test_live_data.py`, `frontend/src/components/DataClock.test.jsx` | Dynamic daily data: synthetic demand matches the original model and is reproducible per day, new products use their illness-category estimate, stock falls by usage and never below zero (shortfalls counted), a day is never simulated twice, only that day's real weather is stored, shipments arrive on time or late per the delay model, Monday planning books the optimizer's plan within capacity (incl. a cold-start product), catch-up fills every missing day and is idempotent, stale 2025 shipments are cancelled, the dashboard's numbers change day to day, models retrain after a week of new data, the weather download skips unpublished days and survives an outage, and the /live endpoints (status, capped advance, login). Frontend: data-freshness indicator, stepwise catch-up then reload, error handling. All without network or the real database. |

<!-- Add a row per test file (or per meaningful batch of tests added in one file), not per
individual test function - keep this scannable. -->
