# Full system integration testing (SCRUM-51)

End-to-end checks that data flows correctly from the database through demand forecasting, stockout-risk
prediction, transportation-disruption risk and shipment optimization, to the API the Dashboard and Shipment View
read. Unit tests already cover each piece on its own; these tests seed one database and check that the **same
values** show up at both ends of each link, and that a missing or broken input degrades cleanly instead of
crashing.

The work was split in two:

| Half | Owner | Test file |
|---|---|---|
| Data -> optimization -> dashboard endpoints | Tomisin | `backend/app/tests/test_full_pipeline_integration.py` |
| Forecast and risk models -> optimization, ML endpoints, failure handling | Aditi | `backend/app/tests/test_ml_integration.py` |

Both run against an in-memory SQLite database through FastAPI's `TestClient` (real routers, real models, real
solver; only the database and the admin login are swapped), so they run in CI on every PR.

```bash
cd backend
python -m pytest app/tests/test_full_pipeline_integration.py app/tests/test_ml_integration.py -v
```

## What is covered

### Data -> optimization -> dashboard (`test_full_pipeline_integration.py`)

- `/communities/`, `/inventory/` and `/priorities/` reflect the same seeded rows the Dashboard joins together.
- The V1 priority list and the optimizer, built independently, agree on which item is most urgent.
- The optimizer allocates to every seeded pair, and the numbers in its explanations are the live seeded values.
- An empty database gives an empty priority list and a clean 422 from `/optimize`, not a crash.

### Forecast and risk -> optimization (`test_ml_integration.py`)

The Dashboard's ML cards call the `/ml/*` endpoints and the Shipment View calls `/optimize`, so each check
compares the two for the same item.

| Acceptance criterion | What is checked |
|---|---|
| Forecasting outputs are passed to the right components | `/ml/forecast` = the daily demand the plan used (explanation facts and `protection_target / coverage_days`); the forecast follows the last 7 days and a recent spike produces a bigger shipment; under 7 days of history `/ml/forecast` 404s while the plan falls back to the all-time average; an item with no usage is left out with a note |
| Stockout-risk predictions are integrated correctly | `/ml/risk` (one item at a time) = the probability the plan used (all items in one batch) for every item, and the probability quoted in its explanation; lower stock gives a higher risk; with too little history or no delivery history `/ml/risk` 404s and the plan uses 0 with a note and an explanation caveat; `alpha = 0` still plans and says risk was not used |
| Transportation-disruption risk is integrated correctly | `/ml/transport-risk` level (high / moderate / low / unknown) sets the plan's delay buffer (5 / 2 / 0 / 2 days); high risk is explained with its weather causes and in the facility summary; the latest observation is used at both ends; no weather data -> 404 on the dashboard, caution buffer + note + caveat in the plan |
| Optimization uses the available inputs | Two facilities x three tiers with calm vs stormy weather: every planned item matches all three ML endpoints; same stock and usage, stormy facility ships exactly 5 days x usage more |
| API and integration failures are handled | Malformed requests -> 422, unknown ids -> 404 with a message, all ML and plan endpoints require login (403); an unusable weather reading or an unrecognised community -> 404 / unknown weather instead of a 500 (defects D1, D2 below) |

## Results

Run on 2026-11-20 (re-run after the D3 fix), branch `SCRUM-51-Full-System-Integration-Testing` (with `main` merged in):

| Suite | Result |
|---|---|
| `test_ml_integration.py` | 31 passed |
| `test_full_pipeline_integration.py` | 6 passed |
| Full backend suite | 283 passed |

The fixes were confirmed to be what makes their tests pass: with the D1/D2 fix reverted both of its tests fail, and the D3 test was a strict expected-failure before its fix.

## Defects

### Found and fixed

| ID | Severity | Defect | Fix |
|---|---|---|---|
| D1 | High | A weather observation outside the weather model's valid range (e.g. -70 C; the database does not enforce a range) raised an unhandled `ValueError`: `/ml/transport-risk` and **all of `/optimize`** returned 500, so one bad weather row stopped every facility's plan. | `risk/predictor.py` returns a 404 ("could not be assessed"), which the dashboard already shows as unavailable. `optimization/inputs.py` treats the reading as unknown weather (2-day caution buffer) and adds a note. |
| D2 | High | A facility in a community the weather model doesn't know (anything other than the original five, e.g. added through `POST /communities/`) that has weather data caused the same 500s. | Same fix as D1. |
| D3 | Medium | `usage_records.quantity_used` must be positive, so a day with no use has no row, and `load_usage_series` returned one value per record. The "last 7 days" forecast and the risk model's usage features averaged the last 7 *recorded* days, so an item that stopped being used kept its old forecast. | Decision: a missing day means "used none" (the schema can't record 0 any other way). `risk/dataset.py` now returns one value per calendar day from each item's first record to the latest usage date in the table, filling gaps with 0. Regression tests: the forecast falls to 1/7 after a long gap, and an item that stopped being used gets no shipment. The synthetic dataset records every day, so its results are unchanged. |
| D7 | Medium | Shipment View: if **Recalculate** failed, the error replaced the whole page, so the plan already on screen disappeared (found in the PR #34 review). | Fixed 2026-11-30: the full-page error now only shows when no plan has loaded yet; a failed Recalculate keeps the plan on screen with a banner ("Couldn't recalculate the plan: ... Still showing the plan from 14:32"), cleared by the next successful Recalculate. Two component tests; both fail with the old behaviour. |
| D8 | Low | Shipment View: every item in "Left out of this plan" was labelled as needing data, but items with no forecast use were also listed there and need nothing. | Fixed 2026-11-30 at the source: the explanation generator now gives no-forecast-use items the existing `not_needed` status instead of `excluded`, so the "Left out - needs data" list only holds items that really are missing data (capacity, stock count). |
| D9 | Low | Explanation wording used the unit as stored, and units are stored singular (box, pack, bottle), so recommendations read "Ship 104 pack of ..." / "Ship 30 bottle of ...". | Fixed 2026-11-30: amounts and units now agree ("1 box", "104 packs", "30 bottles", "2 batteries"), for both singular and plural stored units. |

### Outstanding

| ID | Severity | Defect | Suggested action |
|---|---|---|---|
| D4 | Low | When an item has no stockout-risk prediction, `/optimize` `notes` contains two messages for it: a readable one from `inputs.py` and one from the solver that names the item and facility by raw UUID ("`<uuid> at <uuid>: no stockout probability, used 0.`"). | Drop the solver's duplicate note in the router, or have the solver note use display names. |
| D5 | Low (by design) | With 7-13 days of history the plan uses a forecast, but the Dashboard's forecast card shows "not available" (`/ml/forecast` needs 7 days; the optimizer falls back to the all-time average below 7). Similarly, `/ml/risk` 404s under 14 days while the plan uses 0. The plan's notes and caveats say so, so nothing is hidden. | Optional: show the fallback value on the dashboard card instead of "not available". |
| D6 | Low (by design) | The stockout-risk classifier is trained once per server process and cached (`risk/predictor.py`), so new usage data only changes risk predictions after a restart. `/ml/risk` and `/optimize` share the cache, so they always agree with each other. | Document for the demo; add a retrain trigger if data is updated live. |
