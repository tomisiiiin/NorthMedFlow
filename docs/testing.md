# Testing Strategy

How we test NorthMedFlow, and a running log of what's covered. This is the reference doc for
"what kinds of tests do we write and where" — individual test files carry the actual
Arrange-Act-Assert detail; this doc is the map, not the territory.

## Why we bother (especially for a capstone)

Two audiences care about this, for different reasons:
- **Us** — a bug caught by a test today is a 30-second fix. The same bug found by the
  supervisor during a demo, or three weeks from now buried under new code, costs a lot more.
- **The graders** — the course outline expects working, defensible software, not just a demo
  that happens to work once. A visible test suite (and this doc) is evidence the system behaves
  the way we claim it does, not just "trust us."

## Test types in this project, and where each lives

| Type | Tool | Lives in | Tests... |
|---|---|---|---|
| Unit tests | pytest | `backend/app/tests/` | pure logic in isolation — scoring formulas, feature engineering, one function at a time, no network/DB |
| API tests | pytest + `TestClient` | `backend/app/tests/` | FastAPI endpoints end-to-end (request in → response out), in-process, no real server |
| Component tests | Jest + React Testing Library | `frontend/src/**/*.test.jsx` | one React component's rendered output/behavior in isolation |
| Integration tests | pytest (backend) / manual+scripted (full stack) | `backend/app/tests/` or noted manually | multiple pieces working together — e.g. data → API → prioritization → response |

Frontend testing tools (Jest/RTL) aren't scaffolded yet — that's a Week 2 task per the scrum
plan. This doc gets a "Frontend conventions" section filled in once that's set up.

## Backend conventions (pytest)

- **File naming:** `test_<thing being tested>.py`, mirroring the module it covers where
  possible (e.g. a future `app/models/scoring.py` → `app/tests/test_scoring.py`).
- **Test naming:** `test_<condition>_<expected outcome>` — read it like a sentence. A failing
  test name should tell you what broke without opening the file.
- **One docstring per test** explaining *why* the case matters (edge case? regression? core
  behavior?) — not a restatement of the code.
- **Arrange–Act–Assert** inside the test body: set up inputs, call the thing once, assert on the
  result. Keep these three parts visually separate (blank line between them is enough).
- **Edge cases get their own test function**, not crammed into one big test with multiple
  asserts — when one fails, the test name alone should say which case broke.

### Running backend tests

```bash
cd backend
.venv/Scripts/activate          # or: .venv\Scripts\Activate.ps1 on PowerShell
pytest              # run everything
pytest -v           # verbose — lists every test name + result
pytest app/tests/test_health.py   # run one file
pytest -k scoring    # run only tests whose name contains "scoring"
```

## Frontend conventions (Jest + React Testing Library) — TBD, Week 2

Placeholder — fill in once Jest/RTL is scaffolded: naming convention, how to query rendered
components (prefer role/text queries over CSS selectors — mirrors how a real user finds things),
how to run (`npm test`).

## Test log

Every test file added gets a row here — what it covers and which scrum-plan week it maps to.
Keeps this doc in sync with the actual suite without having to read every test file to find out.

| Date | Week | File | Covers |
|---|---|---|---|
| 2026-09-18 | 1 | `backend/app/tests/test_health.py` | `/health` endpoint returns 200 + expected body — smoke test proving the test setup itself works before writing anything that matters |

<!-- Add a row per test file (or per meaningful batch of tests added in one file), not per
individual test function — keep this scannable. -->
