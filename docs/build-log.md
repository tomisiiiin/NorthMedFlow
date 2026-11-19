# Build Log

Running record of what we built, decisions made and why, and anything that broke. Add a new
dated entry per work session. This is raw material for progress reports and the final report -
write entries assuming future-us will need to remember *why*, not just *what*.

---

## 2026-09-18 - Week 1: repo scaffolding

**Who:** Tomisin (solo session)

**Context:** Day 3 of Week 1. Problem definition due Sept 23. Week 1 tasks per the scrum plan:
finalize supervisor, write problem definition, set up GitHub repo + branching convention, Jira
board (Aditi), Supabase project (Aditi), backend skeleton (shared), React app skeleton (Tomisin).

**Done today:**
- Created the `NorthMedFlow/` project folder and initialized a local git repo (`main` branch,
  no remote pushed yet - no GitHub repo created yet, that's still pending).
- Decided on a **branching convention**: trunk-based (`main` + short-lived `feat/`/`fix/`/`chore/`
  branches, squash-merged via PR), not git-flow. Reasoning: git-flow's long-lived
  develop/release branches exist to manage multiple parallel release trains - a 2-person capstone
  with one release ("the demo") doesn't have that problem, so the extra branches would just be
  overhead. Documented in the root `README.md`.
- **Backend skeleton**: FastAPI app (`backend/app/main.py`) with a `/health` endpoint, a venv,
  `requirements.txt` pinned to specific versions (reproducibility - so "works on my machine"
  problems are less likely when Aditi or I set this up on a different computer), and a first
  passing pytest test (`test_health.py`). Verified: `pytest` → 1 passed.
- **Frontend skeleton**: React app scaffolded with Vite (not Create React App - CRA is
  deprecated/unmaintained; Vite is the current default for new React projects, much faster dev
  server startup). Verified: `npm run build` succeeds.
- Wrote `.gitignore` (excludes `.venv/`, `node_modules/`, build output, `.env` files, raw data
  CSVs) and top-level `README.md` describing repo layout and branching convention.

**Not done yet (carries to next session):**
- No GitHub remote created/pushed yet - need to create the repo on github.com and add Aditi as a
  collaborator, then `git remote add origin ...` + push.
- Supervisor not yet finalized, meeting cadence not confirmed (needs Aditi + supervisor).
- Jira board / Supabase project - Aditi's ownership, not started.
- Problem definition (2 pages, due Sept 23) - not started. Have the MVP concept doc
  (`NorthMedFlow.docx`, in the parent folder) as raw material; need to condense to 2 pages and
  add the "why ML, not just optimization" argument the timeline doc calls for.

**Decisions to revisit:** none yet.

---

## 2026-09-18 - Week 1: Tailwind CSS added, docs restructured

**Who:** Tomisin (solo session)

**Done:**
- Swapped the frontend's plain CSS for **Tailwind CSS** (`@tailwindcss/vite` plugin) per Tomisin's
  preference. Removed the Vite starter's demo page (spinning logo/counter) and `App.css`;
  `App.jsx` is now a minimal placeholder styled with Tailwind utility classes. Verified with
  `npm run build` - output includes a generated Tailwind CSS bundle.
- Restructured `docs/learning-notes.md` into a "before → command/code → result" walkthrough
  format per Tomisin's feedback: he wants to see the reasoning *before* each step, and wants the
  exact commands/code logged, not just a conceptual summary after the fact. Backfilled Session 1
  (repo/backend/frontend scaffolding) into this format.

**Not done yet (carries to next session):** same as previous entry - GitHub remote, supervisor/
meeting cadence, Jira/Supabase (Aditi), problem definition draft.

---

## 2026-09-18 - Week 1: testing strategy doc

**Who:** Tomisin (solo session)

**Done:**
- Added `docs/testing.md`: test types/tools table (unit + API via pytest, component via Jest/RTL
  once scaffolded, integration via pytest or manual), backend test naming/structure conventions,
  how-to-run commands, and a test log table (one row per test file, what it covers, which scrum
  week it maps to) - logged the existing `test_health.py` as the first row.
- Frontend (Jest/RTL) conventions section left as a placeholder - that tooling isn't scaffolded
  yet (Week 2 task), so nothing concrete to document there yet.

**Not done yet (carries to next session):** GitHub remote, supervisor/meeting cadence,
Jira/Supabase (Aditi), problem definition draft, Jest/RTL scaffolding (Week 2).

---

## 2026-09-18 - Week 1: GitHub remote connected

**Who:** Tomisin (solo session)

**Done:**
- Created a private GitHub repo (`github.com/tomisiiiin/NorthMedFlow`), connected it as `origin`,
  and pushed `main` (3 commits so far: initial scaffold, Tailwind swap, testing doc). `main` now
  tracks `origin/main`.

**Not done yet (carries to next session):** add Aditi as a collaborator on the GitHub repo,
supervisor/meeting cadence, Jira/Supabase (Aditi), problem definition draft, Jest/RTL scaffolding
(Week 2).

---

## 2026-09-18 - Week 1: task-tracking decision, PR workflow gap noted

**Who:** Tomisin (solo session)

**Done:**
- Confirmed: sticking with **Jira** (per the scrum plan) as the single source of truth for
  backlog/roadmap/user stories, not GitHub Issues/Projects - avoids maintaining the same task
  list in two places. Aditi's ownership per the scrum plan; still to be set up.
- Noted a gap: every commit so far this session was pushed straight to `main`, not through the
  `feat/`-branch-then-PR flow documented in `git-workflow.md` - which is why the GitHub PR tab
  showed zero. Low-risk so far (docs/scaffolding only), but going forward, changes made here
  will actually go through a branch + PR, matching what we're asking Aditi to do.

**Not done yet (carries to next session):** add Aditi as a collaborator, supervisor/meeting
cadence, Jira board setup (Aditi), problem definition draft, Jest/RTL scaffolding (Week 2).

---

## 2026-09-22 - Week 1: supervisor confirmed, problem definition drafted

**Who:** Tomisin (solo session)

**Done:**
- Supervisor confirmed: **Thumeera Wanasinghe Arachchige**. Guidance received: be explicit in
  the problem definition/lit review about which data is synthetic (community inventory/usage -
  not accessible for privacy reasons) vs. real (flight/ferry schedules, weather - public), and
  differentiate NorthMedFlow from existing Canadian drone-delivery research (adjacent problem,
  not competing - optimizing decisions on infrastructure that already exists vs. building new
  delivery infrastructure).
- Drafted the 2-page problem definition (due Sept 23), merging Aditi's cited academic framing
  with the project's concrete architecture (rule-based baseline + 3 ML components + OR-Tools
  optimizer + React dashboard/simulator) and both of Thumeera's points above. Formatted to the
  course spec (cover page, 11pt, 1.5 spacing, 0.75" margins). Kept as a local `.docx` outside
  this repo (`ENGI 9837+/Problem Definition - NorthMedFlow.docx`) since it's a personal
  Brightspace submission, not project code/docs.
- Note: couldn't render the docx to PDF locally to verify the exact page count (no LibreOffice/
  pandoc on this machine) - word count estimate suggests it lands at ~2 pages, but needs a visual
  check in Word before submission.

**Not done yet (carries to next session):** add Aditi as a GitHub collaborator, confirm meeting
cadence with Thumeera, Jira board setup (Aditi), Jest/RTL scaffolding (Week 2).

---

## 2026-09-25 to 09-27 - Week 2: database setup reviewed, Supabase linked, frontend testing scaffolded

**Who:** Tomisin (solo session)

**Done:**
- Reviewed Aditi's `feat/database-setup` PR (#2, already merged by the time of review): schema
  covers facilities, medical_products, inventory, usage_records, shipments, shipment_items,
  weather_observations, transport_conditions - matches the Community/Supply/Inventory/
  Transportation scope well. No secrets committed (env vars used correctly). Adopted her PR
  description convention ("What this includes" / "Validation") into `git-workflow.md` for future
  PRs.
- Found and fixed a real gap: her `test_data_pipeline.py` only passes when pytest is run from the
  repo root, not from inside `backend/` as `testing.md` previously documented (import style
  mismatch, not a bug in her logic - verified both ways). Updated the documented run instructions
  accordingly.
- Found and fixed a second gap: `backend/requirements.txt` was missing `supabase` and
  `python-dotenv`, needed by the `load_*.py` scripts. Adding `supabase==2.31.0` also required
  bumping `pydantic` from 2.9.2 to 2.11.7 (a sub-dependency, `realtime`, requires >=2.11.7) -
  verified the full existing test suite still passes at the bumped version before locking it in.
- Flagged for discussion with Aditi (not yet resolved): `generate_weather_data.py` and
  `generate_transport_data.py` are currently fully synthetic, rather than pulling any real
  weather/transport data as the scrum plan and supervisor guidance call for. Correction to an
  earlier note here: the project's scope is remote Northern communities generally (per the MVP
  doc), not Newfoundland-and-Labrador-specific - the scrum plan's "NL flight/ferry schedule data"
  line is just one accessible real-data source to pull from (convenient for a Memorial University
  team), not a requirement that the simulated communities be NL-only. Aditi's community choices
  (Iqaluit, Yellowknife, Whitehorse, Inuvik, Churchill) are consistent with the project's actual
  scope. The real open question is just real vs. synthetic for weather/transport, not geography.
  Only inventory/usage data was meant to be synthetic.
- Linked local repo to the shared Supabase project via the CLI (`npx supabase login` +
  `npx supabase link --project-ref <ref>`) - Aditi added Tomisin as a project member first. No
  GitHub-Supabase integration needed; this uses the CLI + migrations-as-code approach instead,
  which sidesteps the personal-repo-vs-org visibility issue that prompted the original "recreate
  the repo under an org" suggestion. Org move is now optional, parked unless the Jira-GitHub link
  is wanted later.
- Scaffolded frontend testing: **Vitest** + React Testing Library, not literally "Jest" as the
  scrum plan names it - Vitest is the natural fit since the frontend is already a Vite project
  (reuses the same config, no separate setup). Added `test` config in `vite.config.js`,
  `src/test/setup.js` (loads `jest-dom` matchers), `npm test` script, and a first test
  (`App.test.jsx`) proving the setup works. Walked through step by step in chat so Tomisin did
  the actual file creation/edits himself, per his request to learn the mechanics, not just have
  it done.

**Not done yet (carries to next session):** add Aditi as a GitHub collaborator (if not already),
confirm meeting cadence with Thumeera, Jira board setup (Aditi), resolve the real-vs-synthetic weather/transport-data
question with Aditi, literature review (due Oct 7).

---

## 2026-09-27 - Week 2: Jira board and supervisor meeting cadence confirmed done (Aditi)

**Who:** Tomisin (solo session)

**Done:**
- Aditi confirms the Jira board is set up and meeting cadence with Thumeera is confirmed. Tomisin
  hasn't used Jira yet and will get a walkthrough from Aditi directly, since she built the board
  structure. No GitHub-Jira app link (per the earlier org-vs-personal-repo decision), so ticket
  status updates are manual - ticket keys in branch names/commits (per `git-workflow.md`) are the
  practical way to keep them traceable without the automatic link.

**Not done yet (carries to next session):** get Jira walkthrough from Aditi, resolve the
real-vs-synthetic weather/transport-data question with her, literature review (due Oct 7).

---

## 2026-10-09 to 10-10 - Week 3: real weather data pulled and cleaned

**Who:** Tomisin (solo session)

**Done:**
- Confirmed the 5 communities are consistent everywhere: all 5 synthetic-data generator scripts
  and the actual seeded database migration (`seed_base_data.sql`) agree. All 3 Northern
  territories are represented:
  - Iqaluit (Nunavut)
  - Yellowknife (Northwest Territories)
  - Whitehorse (Yukon)
  - Inuvik (Northwest Territories)
  - Churchill (Manitoba)
- Decided scope: 3 full calendar years (2023-2025), not just 1 - a single year can't show a model
  what a bad winter vs. a mild one looks like. 2026 deliberately excluded since it's not a
  complete year yet.
- Found real ECCC station IDs via their official Station Inventory CSV (not guessed, not trusted
  from search snippets) - cross-checked every station's coordinates against known airport
  locations before using it.
- New script: `backend/scripts/pull_real_weather_data.py`. Pulls daily data from ECCC's bulk CSV
  endpoint, caches raw downloads under `data/raw/eccc_weather/` (gitignored), cleans into the
  same schema as `synthetic_weather_observations.csv` (so either file loads the same way), writes
  `data/real_weather_observations_2023_2025.csv`.
- **Bug found and fixed:** the first run showed 61.6% missing precipitation - investigated rather
  than accepted. Root cause: the obvious "A" (main airport) station for Iqaluit (Nunavut),
  Whitehorse (Yukon), and Inuvik (NWT) each report precipitation as ECCC-flagged `'M'` (Missing)
  for all 3 years - a real ECCC limitation, not a parsing bug (many Northern automated stations
  lack a working precip gauge, since gauges ice over). Fixed by swapping each for a co-located
  alternate station (verified by coordinates, within 1-3km of the original) that does report
  precipitation: Iqaluit -> IQALUIT CLIMATE (42503), Whitehorse -> WHITEHORSE AUTO (48168),
  Inuvik -> INUVIK CLIMATE (41883). Yellowknife (NWT) and Churchill (Manitoba)'s original stations
  were fine. After the fix: 6.6% missing precipitation, 4.7% missing temperature - realistic rates
  for real sensor data, not a red flag.
- **Known gap, not yet resolved:** `snowfall_cm` (ECCC's "Total Snow" field) is ~100% missing for
  4 of 5 communities (Yellowknife is the exception, 2% missing) - automated stations generally
  don't report new daily snowfall, that traditionally needed a human with a ruler. Checked "Snow
  on Ground" (depth) as an alternative - 61%+ populated - but it measures something different
  (standing snow depth, not that day's new snowfall), so substituting it would change what the
  `snowfall_cm` column means. Since that's Aditi's schema, left as-is (null, documented) rather
  than silently redefining it - flagging to her async rather than blocking on a full discussion,
  given the team size. Default for now: leave null, revisit if the ML models (Week 7-8 transport-
  disruption risk) need it.
- **Also noted:** `wind_speed_kmh` (mapped from ECCC's max-gust field, since there's no average-
  wind column in the daily product) is missing 26-71% depending on station - present but sparse,
  not a blocker, just a known limitation of this specific data product.
- Citation for the report: Environment and Climate Change Canada, Historical Climate Data
  (climate.weather.gc.ca), Open Government Licence - Canada. Full citation + station list in the
  script's module docstring.

**Not done yet (carries to next session):** unit tests for schema/data validation (the other half
of this Week 3 item - should explicitly test for the missing-data patterns found here, not just
happy-path schema shape), SQLAlchemy models / Supabase client (Aditi), resolving the snowfall_cm
question with Aditi, loading this CSV into the actual `weather_observations` table.

---

## 2026-10-16 - Week 3: schema/data validation tests for weather data

**Who:** Tomisin (solo session)

**Why this approach** (vs. a plain "does the CSV have the right columns" test): the real-weather-
data pull last session showed that a script can run cleanly and still produce broken data - the
precipitation bug wasn't a crash or a parse error, it was 61.6% of a column silently empty. A
shape-only test would have passed that file without noticing. So these tests check the *content*
is plausible, not just that the file *parses*: value ranges, non-negativity, and - the check that
matters most - missing-data rate per field per community, since a structural reporting gap (a
whole field unreported by a source) looks statistically different from normal sensor noise
(2-13% in our real data) and that difference is exactly what the threshold check is built to
catch automatically next time, instead of needing another manual investigation.

**Done:**
- New `backend/app/validation/weather.py`: reusable validator (`validate_weather_rows`), not
  pytest-specific - usable by both real and synthetic weather data since they share a schema.
  Checks: required columns, known communities only, plausible temperature range, non-negative
  precip/snow/wind, parseable dates, and missing-rate-per-field-per-location over 50%.
- Deliberately exempted `snowfall_cm` and `wind_speed_kmh` from the missing-rate check, with the
  reasoning written directly into the code: these are gaps we already investigated and accepted
  (see the 10-09/10-10 entry below), not something that should keep failing the suite every run.
  Picked 50% as the threshold because it's well above our real data's normal 2-13% gap rate, so
  it only trips for a genuine structural problem.
- New `backend/app/tests/test_weather_validation.py`, 11 tests, using small hand-written sample
  rows rather than the real pulled CSV - so the suite runs the same way for Aditi or a grader who
  hasn't run the pull script (`data/` is gitignored). One additional test checks the real file
  too, but skips rather than fails if it's absent locally.
- Caught a live example of exactly the failure mode these tests exist for: running them against
  the real file initially failed on `snowfall_cm`/`wind_speed_kmh` (the already-known gaps) before
  the exemption was added - confirmed the check actually works before trusting it.
- All 17 backend tests pass (4 existing + 2 health/pipeline + 11 new), including live against
  `data/real_weather_observations_2023_2025.csv`.

**Not done yet (carries to next session):** SQLAlchemy models / Supabase client (Aditi), loading
the cleaned weather CSV into the actual `weather_observations` table, equivalent validation for
Aditi's own data (her own responsibility per-PR going forward, not this ticket).

---

## 2026-10-17 - Week 4: V1 prioritization scoring formula

**Who:** Tomisin (solo session)

**Why this approach:** "days remaining" alone doesn't capture real urgency - 20 days of stock
sounds fine until the next shipment is 25 days out. The real risk signal is the gap between the
two (`buffer_days`). Checked the actual schema before building this (not just the scrum plan's
wording): `medical_products.category` turned out to be a product-type label (PPE, Wound Care,
etc.), not a VEN criticality rating as assumed - confirmed by looking at the real seeded data, not
guessed. Same for transport capacity: no weight/volume field exists anywhere in `medical_products`,
`shipments`, or `transport_conditions`.

Given it's a weekend with Week 4 due Sunday, decided not to block on adding those columns (that's
real domain work - deciding "is N95 Respirators Vital or Essential" for 20 products takes
judgment, not just a migration) or rush a guess at it either. Instead: built the formula as a pure
function that already takes `criticality` as a parameter, fully tested, so it needs zero code
changes once real VEN data exists - only the value changes, not the logic. Defaults to
"essential" (the middle weight) as an explicit, documented placeholder in the meantime. Capacity-
constrained allocation (fitting the ranked list into an actual shipment's limit) is left for the
Week 9 optimization engine, as originally scoped - V1 only produces a priority order.

**Done:**
- New `backend/app/scoring.py`: `calculate_days_remaining`, `calculate_buffer_days`,
  `calculate_priority_score`, `score_supply`, `rank_supplies`. Subtracts buffer_days from a scaled
  criticality weight rather than dividing by it, specifically so zero/negative buffer (the cases
  that matter most) don't need special-casing.
- New `backend/app/tests/test_scoring.py`, 14 tests covering the edge cases that would break a
  naive version: zero/negative usage, zero and negative buffer, criticality ordering (vital >
  essential > non_essential at the same buffer), unknown criticality falling back safely, and a
  full ranking test.
- All 31 backend tests pass (17 existing + 14 new).

**Not done yet (carries to next session):** flag the criticality/weight schema gap to Aditi async
(not blocking); React routing/layout + Community & Inventory views; component tests; Dashboard +
placeholder Risk View; wiring prioritization output into the UI; the end-to-end manual test;
Progress Report 1 draft (due Oct 23).

## 2026-10-22 - Week 4: React routing/layout, Community & Inventory views wired to real endpoints

**Who:** Tomisin (solo session)

**Why this approach:** the frontend was still a static placeholder page with nothing connected to
the database. Checked the actual backend before building: `GET /inventory/` only returns
`facility_id`/`product_id` as raw UUIDs (`InventoryResponse` has no joined names), so the
Inventory view fetches communities and supplies too and matches them up by id client-side -
normal frontend pattern, no backend change needed. Also found the backend had no CORS middleware
at all - without it the browser silently blocks every request from the frontend dev server
(localhost:5173) to the API (localhost:8000), since different ports count as different origins.
Added `react-router-dom` for page navigation instead of static text, since the app now has more
than one real page.

**Done:**
- CORS middleware on `backend/app/main.py`, scoped to `localhost:5173` for now.
- `frontend/src/api/client.js`: fetch functions for communities/supplies/inventory, backend URL
  read from `VITE_API_URL` with `localhost:8000` as the local-dev fallback.
- `frontend/src/components/Layout.jsx`: shared nav/header, routes render into it via `<Outlet />`.
- `frontend/src/views/CommunityView.jsx` and `InventoryView.jsx`, wired to real endpoints.
  Inventory view does the facility/product id-to-name join described above, with a fallback
  label ("Unknown facility/product") instead of crashing on an unmatched id.
- Routing set up in `App.jsx`/`main.jsx` (`/communities`, `/inventory`, `/` redirects to
  `/communities` - no dashboard yet, that's Week 5).
- Rewrote `App.test.jsx`: the old test checked for a static heading that no longer renders now
  that `App` renders routes - not a new feature test, just fixing one the routing change broke.
- Component tests for the two new views (`CommunityView.test.jsx`, `InventoryView.test.jsx`)
  written locally but held out of this push on purpose - Jira has them as a separate ticket from
  this one, so they go in their own PR instead of getting bundled in.
- 83 backend tests + 7 frontend tests passing on this branch before push.

**Checked, not a bug:** Aditi's `criticality` column (PR #10) is real and fully populated for all
20 products, but nothing reads it yet - `SupplyResponse` in `backend/app/schemas.py` still doesn't
expose `criticality`, and nothing calls `backend/app/scoring.py` from a router. The formula itself
was never affected by this (it already took criticality as a parameter and is tested against all
three values); what's missing is the wiring from real per-product data into it, which is Week 5's
"wire prioritization output into UI" task, not this one.

**Not done yet (carries to next session):** component tests PR for Community/Inventory views
(next Jira ticket); exposing `criticality` through `SupplyResponse` and wiring `scoring.py` into
an endpoint; Dashboard + placeholder Risk View; the end-to-end manual test; Progress Report 1
draft (due Oct 23).

---

## 2026-10-31 - SCRUM-32: synthetic historical usage time series

**Who:** Aditi

**Why this approach:** Historical daily usage data is needed to support demand analysis and future forecasting. Since real community-level medical supply usage data is not available, this ticket uses reproducible synthetic data. A fixed random seed makes the dataset repeatable, while facility multipliers, seasonal and weekday patterns, occasional spikes, and random variation make usage more realistic.

**Done:**
- Updated `backend/scripts/generate_usage_data.py` to generate **36,500 daily records** covering January 1–December 31, 2025, across 5 facilities and 20 products.
- Added `generate_records(seed=42)` using a local random-number generator, avoiding global random-state changes and ensuring reproducibility.
- Generated `data/synthetic_usage_records.csv` with columns `facility_name`, `product_name`, `usage_date`, and `quantity_used`.
- Updated `backend/scripts/load_usage_data.py` to validate facility/product mappings and load records in batches of 500 using an upsert on `(facility_id, product_id, usage_date)`, preventing duplicate records on reruns.
- Added a unique facility-product-date constraint and a positive-quantity check to the `UsageRecord` model.
- Verified the database contains 36,500 records, with 365 records for each of the 100 facility-product combinations, no duplicate combinations, and no non-positive quantities. Checked the date range and compared a sample of database records against the generated CSV.
- Expanded `test_data_pipeline.py` to cover record count, reproducibility, different seeds, positive quantities, uniqueness, facility/product coverage, and the full date range.
- Full backend test suite: **91 passed, 1 skipped, 1 warning**. The usage-data pipeline tests also pass.

**Not done yet:** Final Git review and commit for this ticket.

---

## 2026-10-31 to 11-02 - Week 5 wrap: Dashboard, ship-first callout, e2e test docs

**Who:** Tomisin (SCRUM-29, SCRUM-30), Aditi (SCRUM-28)

**Done:**
- SCRUM-28 (Aditi): `/priorities/` endpoint joining inventory/product/facility/usage/delivery
  history into `scoring.py`, a Dashboard view rendering the ranked table, and a placeholder
  Risk View. Component tests for both.
- SCRUM-29: added a "Ship first: {product} to {community}" callout above the ranked table,
  driven by whichever row the backend already marks `priority_rank === 1` - the ranking itself
  was already correct, this just makes the top recommendation read as a sentence instead of
  requiring the viewer to notice it's row one of a table.
- SCRUM-30: wrote `docs/e2e-testing.md` - a documented procedure (pull `/priorities/` directly,
  check all three criticality tiers, recompute the formula by hand, confirm the Dashboard
  renders those fields with no transformation) plus a test log with 9 runs across 5 communities
  and all three criticality tiers, hand-verified to full floating-point precision against
  `scoring.py`'s actual formula.
- All three PRs (#15, #16; #14 for SCRUM-28) merged into `main`. 92 backend + 15 frontend tests
  passing on `main` after merge.

**Not done yet (carries to next session):** ML environment setup and demand forecasting
baselines (Week 6 scrum-plan tasks, not yet started by anyone); Progress Report 2 draft (due
Nov 13).

---

## 2026-11-02 - Admin authentication (supervisor-requested, not in original scrum plan)

**Who:** Tomisin (solo session)

**Why this exists:** Not on the original 12-week plan - Thumeera asked for it directly in the
Week 5 supervisor meeting, specifically so the dashboard isn't reachable by anyone with the
link. Scoped deliberately small: a single shared admin credential, not a per-user account
system, since the actual need is "keep randoms out," not multi-tenant access control. Skipped a
password-strength meter (nothing to grade - it's a fixed pre-chosen credential, not a
create-account flow) and two-factor auth (disproportionate for an internal demo gate, not a
production system with real patient data) - both discussed and deliberately cut from scope
rather than overlooked.

**Done:**
- `backend/app/auth.py`: bcrypt password check against `ADMIN_USERNAME`/`ADMIN_PASSWORD_HASH`
  in `.env` (used directly, not via `passlib` - its bcrypt backend breaks on `bcrypt>=4.1`), JWT
  issuing/verification (`PyJWT`), and a `get_current_admin` dependency that 401s on a
  missing/invalid/expired token.
- `POST /auth/login` endpoint; every other router protected via a router-level dependency in
  `main.py` (one line per router, not per endpoint function).
- `backend/scripts/generate_admin_credentials.py`: prompts for a password locally and prints
  the bcrypt hash + a random JWT secret to paste into `.env` - deliberately not something I
  generate myself, so I never see the real admin password. `.env.example` added (first one in
  this repo) documenting the three new required vars.
- Frontend: `LoginView.jsx`, `ProtectedRoute.jsx` (redirects to `/login` when there's no stored
  token), `client.js` now attaches the token to every request and clears it on a 401/403,
  working logout button in `Layout.jsx`.
- 98 backend tests (92 existing + 6 new, using their own monkeypatched test credentials, not
  real `.env` values) + 18 frontend tests (15 existing + 3 new) passing.
- Manually tested live end-to-end after generating real credentials: login works, logout
  actually kills the session (confirmed cross-tab - logging out in one tab blocks a fresh
  `/dashboard` visit in another, not just hides it in the tab that logged out), direct-URL
  access to `/dashboard` while logged out redirects to `/login`.
- PR #17 open, pending Aditi's review.

**Not done yet (carries to next session):** nothing blocking - Aditi needs her own
`ADMIN_PASSWORD_HASH`/`JWT_SECRET_KEY` in her local `.env` (shared credential, same value,
generated once) before she can log in once this merges.

---

## 2026-11-11 - Design/V&V self-audit: duplicated `buffer_days <= 0` threshold

**Who:** Tomisin (solo session)

**Context:** With course content loaded for ENGI 9874 (Design and Specification) and ENGI 9839
(Verification and Validation), did a self-audit of the codebase against what those courses
actually grade on - not "does it run," but whether we followed real software engineering
discipline (relevant since graders will assume AI involvement either way; the differentiator is
process). ENGI 9839's contracts-based-testing lecture makes the relevant principle explicit:
Design by Contract exists specifically to avoid the same condition being re-checked
independently in multiple places ("defensive programming... redundant checks... maintenance
becomes difficult" vs. a single place owning the rule). That's a Design and Specification
concern too - single source of truth / DRY.

**Finding:** the rule "stock runs out before the next delivery" (`buffer_days <= 0`) was
independently re-implemented in four places instead of being defined once and reused:
1. `backend/app/scoring.py` - the original rule-based V1 formula (source of truth for the
   backend).
2. `backend/risk/features.py` - `at_risk = 1 if buffer_days <= 0 else 0`, a separate literal
   when building the stockout-risk training labels.
3. `frontend/src/lib/supplyStatus.js` - `getItemStatus`'s own `buffer <= 0` check (already the
   intended single source of truth for the frontend, criticality-aware).
4. `frontend/src/views/DashboardView.jsx` - a local `describeBuffer()` helper with its own
   `buffer <= 0` check, used only to decide "days short" vs. "days to spare" wording, duplicating
   the same condition a fourth time in the same codebase even though this file already imports
   the shared helpers for everything else (status colour, filtering).

Items 1-2 are a backend/ML-pipeline duplication (same rule, two codebases/layers) that's
lower-risk to fully unify right now without touching Milestone 4 ML work already in review;
flagged for a follow-up ticket rather than rewritten under this fix. Item 4 was the one with
the clearest, safest fix: `DashboardView.jsx` already depends on `supplyStatus.js` for the exact
same number, so there was no reason for it to keep its own copy of the sign check.

**Done:**
- Moved `describeBuffer()` out of `DashboardView.jsx` and into `frontend/src/lib/supplyStatus.js`
  (exported, documented as sharing the `buffer <= 0` reading with `getItemStatus` so every view
  describes the same number the same way). `DashboardView.jsx` now imports it instead of defining
  its own copy.
- No behavior change - same wording, same thresholds. 23 existing tests
  (`DashboardView.test.jsx` + `supplyStatus.test.js`) pass unchanged, confirming the move was a
  pure refactor.
- Branched as `fix/dashboard-buffer-days-duplication` off `main` (no Jira ticket - this came out
  of a self-audit, not a planned scrum item, and inserting one would disturb Aditi's continuous
  ticket numbering through Milestone 6, same reasoning as the earlier admin-auth and
  feature-pipeline-tests branches).

**Not done yet (carries to next session):** backend duplication (items 1-2 above) - unifying
`risk/features.py`'s label derivation to import the threshold from `scoring.py` instead of
re-stating it, without disturbing the already-in-review ML work on that branch.

---

## 2026-11-06 to 11-07 - Merged SCRUM-33/34, found and fixed a merge-broken Dashboard

**Who:** Tomisin (solo session), Aditi (PR #18/#19 author)

**What happened:** PR #17 (admin auth) merged first. Aditi's PR #18 (SCRUM-34, demand forecasting
baselines) had been branched before that and never re-synced with `main`, so GitHub flagged it
`CONFLICTING` - the first real merge conflict on this repo. Diagnosed it properly instead of
guessing from the GitHub UI: ran the merge on a disposable local branch
(`git merge origin/<branch> --no-commit --no-ff`) to see the actual conflict markers, rather than
trusting GitHub's one-word status. Real git-level conflict was isolated to one file,
`backend/requirements.txt` - both PR #17 and #18 had independently added new dependency lines in
the same spot (bcrypt/PyJWT vs. pandas/scikit-learn/xgboost). "Accept both changes" was the
correct resolution there, since both additions are independent, not competing edits. Full
diagnosis process written up in `docs/git-workflow.md`'s Conflicts section as a worked example.

**Bug found after merging:** "accept both changes" is only safe for a file like
`requirements.txt` where both sides just append independent lines. Somewhere in resolving the
frontend side of these PRs, the same blanket approach got applied to `DashboardView.jsx` (which
Aditi had substantially redesigned - community roster, filter chips, a richer ship-first callout,
gauge bars), leaving a stray extra `</div>` with no matching opening tag. This broke the Vite
parser outright - `npm test`/`npm run dev` would fail immediately with a parse error, not a
runtime bug. Caught by running the full test suite right after pulling the merge, before assuming
everything was fine just because GitHub showed no conflicts.

**Done:**
- Removed the stray `</div>` in `DashboardView.jsx` (one line).
- Updated two of my own older tests (`DashboardView.test.jsx`) that were checking for
  `"Ship first: {product} to {community}"` as one combined sentence - not a regression, just
  stale against Aditi's redesign, which now renders "Ship first" as a label and the
  product/community as separate text. Switched to querying by the component's `region` role
  (`aria-label="Ship first"`) instead of exact sentence text, so the test tracks the actual
  callout rather than one specific wording of it.
- Also had to locally regenerate `data/synthetic_usage_records.csv` (gitignored, Aditi's new
  `test_ml_environment.py` needs it) and `pip install -r requirements.txt` to pick up the new
  pandas/scikit-learn/xgboost dependencies - neither is a bug, just first-time-after-merge setup,
  same pattern as the real weather CSV before.
- 107 backend tests + 36 frontend tests pass, production build succeeds, after the fix.

**Lesson:** after merging a PR (yours or a partner's), always run the full test suite and a
production build before assuming it's fine - GitHub showing "no conflicts" only means git could
mechanically combine the files, not that the result is syntactically or logically correct.


## 2026-11-12 - Week 8: real weather data loaded into database

**Who:** Aditi

**Done:**
- Replaced the 43,800 synthetic records in `public.weather_observations` with 5,480 cleaned real-weather observations from Environment and Climate Change Canada (ECCC), covering 2023-01-01 to 2025-12-31 across all 5 project communities (1,096 records each).
- Created and verified `public.weather_observations_backup_20261112` before replacement. All 43,800 original synthetic records remain preserved in the backup.
- Updated `backend/scripts/load_weather_data.py` to load the structured real-weather CSV using the existing SQLAlchemy database connection, validate records, preserve missing measurements as NULL, and replace records within a transaction.
- Confirmed that all 5,480 real records were inserted, no synthetic records remain in the live table, and the backup still contains 43,800 records.
- Ran the existing weather validator against the structured dataset: **0 validation problems**.

**Known limitations relevant to transportation-risk modelling:**
- The dataset contains daily observations, not hourly weather measurements. Timestamps are recorded at midnight UTC.
- `visibility_km` is entirely unavailable (5,480 missing values); it cannot currently be used as a model feature.
- `snowfall_cm` is missing in 4,407 records and `wind_speed_kmh` in 2,658 records. Missing values are retained as NULL rather than treated as zero.
- Transportation disruption labels are not established by this weather-data replacement. A transparent rule-based baseline may be more appropriate than supervised ML until labelled disruption data is available.

**Not done yet:** Develop and evaluate the transportation disruption-risk baseline, including missing-data handling, scenario tests, and documentation of assumptions and limitations.

## SCRUM-39 – Transportation Disruption Risk Baseline

### Objective
Develop a transparent, rule-based baseline to assess potential transportation disruption risk using historical weather observations from the five NorthMedFlow communities.

### Implementation
Created `backend/risk/transportation_features.py` with:

- Weather feature preparation for temperature, precipitation, and maximum daily wind gust.
- Missing-value handling without replacing missing observations with zero.
- Validation of community names and plausible weather values.
- A rule-based risk score using three provisional indicators:
  - Extreme cold: temperature <= -30°C.
  - Heavy precipitation: daily precipitation >= 10 mm.
  - Strong wind gust: maximum daily gust >= 60 km/h.
- Risk levels:
  - 0 triggered indicators: Low.
  - 1 triggered indicator: Moderate.
  - 2 or more triggered indicators: High.
  - Insufficient core weather observations with no triggered indicators: Unknown.

### Data and Limitations
- Uses historical daily ECCC weather observations.
- The wind field represents maximum daily wind gust, not sustained wind speed.
- Snowfall was excluded because observations are unavailable for four of the five communities.
- Visibility and weather warnings were excluded because these fields have no usable observations.
- Missing values are preserved rather than imputed as zero.
- Thresholds are provisional heuristic assumptions, not validated transportation safety limits.
- The score is an indicator, not a probability of disruption.
- The baseline does not provide real-time, forecast-based, or route-specific risk predictions.
- Synthetic transport-condition records were not used as ground-truth weather-disruption labels.

### Testing
Created `backend/app/tests/test_transportation_risk.py`.

Test coverage includes:
- Missing-value handling.
- Feature preparation and data coverage.
- Input validation.
- High, moderate, low, and unknown risk assessments.

**Result:** 20 tests passed.

### Git
- Branch: `SCRUM-39-Develop-Transportation-Disruption-Risk-Model`
- Commit: `4d7eab1`
- Commit message: `SCRUM-39 Add transportation disruption risk baseline`
- Pushed successfully to GitHub

## 2026-11-12 - Week 8: transportation dataset integration and exploratory evaluation

**Who:** Aditi

**Done:**
- Updated `backend/scripts/generate_transport_data.py` to retain the shipment ID and shipment status in generated transport-condition records, allowing transport outcomes to be linked to individual shipments.
- Updated `backend/scripts/create_transport_ml_dataset.py` to combine unique shipment records, synthetic transport outcomes, and real ECCC weather observations. Weather is matched by facility to the latest observation at or before each planned departure.
- Used the real 2023–2025 weather dataset rather than synthetic weather. Preserved missing weather measurements as NULL.
- Added two evaluation targets: `disruption_target` (based on disruption reason) and `cancellation_target` (based on shipment status).
- Retained the matched `observed_at` timestamp in `data/transport_ml_dataset.csv` to make weather matching auditable.
- Generated a dataset containing **400 unique shipments** across all five communities. All shipments matched a weather observation; the oldest matched observation was 18 hours before departure, with an average age of 12.03 hours.
- Created `backend/scripts/evaluate_transportation_risk.py` to assess the existing rule-based weather-risk levels against the synthetic disruption and cancellation records.
- Exploratory results: 336 low-risk, 30 moderate-risk, 2 high-risk, and 32 unknown shipments. The evaluation reported 122 disruptions and 71 cancellations.

**Important evaluation limitation:**
- Synthetic transport outcomes were generated independently of actual weather observations, using seasonal and transport-mode factors. They are not real-world weather-related disruption labels.
- Evaluation results are descriptive pipeline checks only. They do not establish predictive accuracy or a relationship between weather risk and actual transportation disruptions. The high-risk group also contains only two shipments, too few for meaningful conclusions.

**Not done yet:** Final review of Week 8 changes, regression testing, build-log completion, and Git commit/PR.

Build Log
Running record of what we built, decisions made and why, and anything that broke. Add a new
dated entry per work session. This is raw material for progress reports and the final report -
write entries assuming future-us will need to remember why, not just what.
---
2026-09-18 - Week 1: repo scaffolding
Who: Tomisin (solo session)
Context: Day 3 of Week 1. Problem definition due Sept 23. Week 1 tasks per the scrum plan:
finalize supervisor, write problem definition, set up GitHub repo + branching convention, Jira
board (Aditi), Supabase project (Aditi), backend skeleton (shared), React app skeleton (Tomisin).
Done today:
Created the `NorthMedFlow/` project folder and initialized a local git repo (`main` branch,
no remote pushed yet - no GitHub repo created yet, that's still pending).
Decided on a branching convention: trunk-based (`main` + short-lived `feat/`/`fix/`/`chore/`
branches, squash-merged via PR), not git-flow. Reasoning: git-flow's long-lived
develop/release branches exist to manage multiple parallel release trains - a 2-person capstone
with one release ("the demo") doesn't have that problem, so the extra branches would just be
overhead. Documented in the root `README.md`.
Backend skeleton: FastAPI app (`backend/app/main.py`) with a `/health` endpoint, a venv,
`requirements.txt` pinned to specific versions (reproducibility - so "works on my machine"
problems are less likely when Aditi or I set this up on a different computer), and a first
passing pytest test (`test_health.py`). Verified: `pytest` → 1 passed.
Frontend skeleton: React app scaffolded with Vite (not Create React App - CRA is
deprecated/unmaintained; Vite is the current default for new React projects, much faster dev
server startup). Verified: `npm run build` succeeds.
Wrote `.gitignore` (excludes `.venv/`, `node_modules/`, build output, `.env` files, raw data
CSVs) and top-level `README.md` describing repo layout and branching convention.
Not done yet (carries to next session):
No GitHub remote created/pushed yet - need to create the repo on github.com and add Aditi as a
collaborator, then `git remote add origin ...` + push.
Supervisor not yet finalized, meeting cadence not confirmed (needs Aditi + supervisor).
Jira board / Supabase project - Aditi's ownership, not started.
Problem definition (2 pages, due Sept 23) - not started. Have the MVP concept doc
(`NorthMedFlow.docx`, in the parent folder) as raw material; need to condense to 2 pages and
add the "why ML, not just optimization" argument the timeline doc calls for.
Decisions to revisit: none yet.
---
2026-09-18 - Week 1: Tailwind CSS added, docs restructured
Who: Tomisin (solo session)
Done:
Swapped the frontend's plain CSS for Tailwind CSS (`@tailwindcss/vite` plugin) per Tomisin's
preference. Removed the Vite starter's demo page (spinning logo/counter) and `App.css`;
`App.jsx` is now a minimal placeholder styled with Tailwind utility classes. Verified with
`npm run build` - output includes a generated Tailwind CSS bundle.
Restructured `docs/learning-notes.md` into a "before → command/code → result" walkthrough
format per Tomisin's feedback: he wants to see the reasoning before each step, and wants the
exact commands/code logged, not just a conceptual summary after the fact. Backfilled Session 1
(repo/backend/frontend scaffolding) into this format.
Not done yet (carries to next session): same as previous entry - GitHub remote, supervisor/
meeting cadence, Jira/Supabase (Aditi), problem definition draft.
---
2026-09-18 - Week 1: testing strategy doc
Who: Tomisin (solo session)
Done:
Added `docs/testing.md`: test types/tools table (unit + API via pytest, component via Jest/RTL
once scaffolded, integration via pytest or manual), backend test naming/structure conventions,
how-to-run commands, and a test log table (one row per test file, what it covers, which scrum
week it maps to) - logged the existing `test_health.py` as the first row.
Frontend (Jest/RTL) conventions section left as a placeholder - that tooling isn't scaffolded
yet (Week 2 task), so nothing concrete to document there yet.
Not done yet (carries to next session): GitHub remote, supervisor/meeting cadence,
Jira/Supabase (Aditi), problem definition draft, Jest/RTL scaffolding (Week 2).
---
2026-09-18 - Week 1: GitHub remote connected
Who: Tomisin (solo session)
Done:
Created a private GitHub repo (`github.com/tomisiiiin/NorthMedFlow`), connected it as `origin`,
and pushed `main` (3 commits so far: initial scaffold, Tailwind swap, testing doc). `main` now
tracks `origin/main`.
Not done yet (carries to next session): add Aditi as a collaborator on the GitHub repo,
supervisor/meeting cadence, Jira/Supabase (Aditi), problem definition draft, Jest/RTL scaffolding
(Week 2).
---
2026-09-18 - Week 1: task-tracking decision, PR workflow gap noted
Who: Tomisin (solo session)
Done:
Confirmed: sticking with Jira (per the scrum plan) as the single source of truth for
backlog/roadmap/user stories, not GitHub Issues/Projects - avoids maintaining the same task
list in two places. Aditi's ownership per the scrum plan; still to be set up.
Noted a gap: every commit so far this session was pushed straight to `main`, not through the
`feat/`-branch-then-PR flow documented in `git-workflow.md` - which is why the GitHub PR tab
showed zero. Low-risk so far (docs/scaffolding only), but going forward, changes made here
will actually go through a branch + PR, matching what we're asking Aditi to do.
Not done yet (carries to next session): add Aditi as a collaborator, supervisor/meeting
cadence, Jira board setup (Aditi), problem definition draft, Jest/RTL scaffolding (Week 2).
---
2026-09-22 - Week 1: supervisor confirmed, problem definition drafted
Who: Tomisin (solo session)
Done:
Supervisor confirmed: Thumeera Wanasinghe Arachchige. Guidance received: be explicit in
the problem definition/lit review about which data is synthetic (community inventory/usage -
not accessible for privacy reasons) vs. real (flight/ferry schedules, weather - public), and
differentiate NorthMedFlow from existing Canadian drone-delivery research (adjacent problem,
not competing - optimizing decisions on infrastructure that already exists vs. building new
delivery infrastructure).
Drafted the 2-page problem definition (due Sept 23), merging Aditi's cited academic framing
with the project's concrete architecture (rule-based baseline + 3 ML components + OR-Tools
optimizer + React dashboard/simulator) and both of Thumeera's points above. Formatted to the
course spec (cover page, 11pt, 1.5 spacing, 0.75" margins). Kept as a local `.docx` outside
this repo (`ENGI 9837+/Problem Definition - NorthMedFlow.docx`) since it's a personal
Brightspace submission, not project code/docs.
Note: couldn't render the docx to PDF locally to verify the exact page count (no LibreOffice/
pandoc on this machine) - word count estimate suggests it lands at ~2 pages, but needs a visual
check in Word before submission.
Not done yet (carries to next session): add Aditi as a GitHub collaborator, confirm meeting
cadence with Thumeera, Jira board setup (Aditi), Jest/RTL scaffolding (Week 2).
---
2026-09-25 to 09-27 - Week 2: database setup reviewed, Supabase linked, frontend testing scaffolded
Who: Tomisin (solo session)
Done:
Reviewed Aditi's `feat/database-setup` PR (#2, already merged by the time of review): schema
covers facilities, medical_products, inventory, usage_records, shipments, shipment_items,
weather_observations, transport_conditions - matches the Community/Supply/Inventory/
Transportation scope well. No secrets committed (env vars used correctly). Adopted her PR
description convention ("What this includes" / "Validation") into `git-workflow.md` for future
PRs.
Found and fixed a real gap: her `test_data_pipeline.py` only passes when pytest is run from the
repo root, not from inside `backend/` as `testing.md` previously documented (import style
mismatch, not a bug in her logic - verified both ways). Updated the documented run instructions
accordingly.
Found and fixed a second gap: `backend/requirements.txt` was missing `supabase` and
`python-dotenv`, needed by the `load_*.py` scripts. Adding `supabase==2.31.0` also required
bumping `pydantic` from 2.9.2 to 2.11.7 (a sub-dependency, `realtime`, requires >=2.11.7) -
verified the full existing test suite still passes at the bumped version before locking it in.
Flagged for discussion with Aditi (not yet resolved): `generate_weather_data.py` and
`generate_transport_data.py` are currently fully synthetic, rather than pulling any real
weather/transport data as the scrum plan and supervisor guidance call for. Correction to an
earlier note here: the project's scope is remote Northern communities generally (per the MVP
doc), not Newfoundland-and-Labrador-specific - the scrum plan's "NL flight/ferry schedule data"
line is just one accessible real-data source to pull from (convenient for a Memorial University
team), not a requirement that the simulated communities be NL-only. Aditi's community choices
(Iqaluit, Yellowknife, Whitehorse, Inuvik, Churchill) are consistent with the project's actual
scope. The real open question is just real vs. synthetic for weather/transport, not geography.
Only inventory/usage data was meant to be synthetic.
Linked local repo to the shared Supabase project via the CLI (`npx supabase login` +
`npx supabase link --project-ref <ref>`) - Aditi added Tomisin as a project member first. No
GitHub-Supabase integration needed; this uses the CLI + migrations-as-code approach instead,
which sidesteps the personal-repo-vs-org visibility issue that prompted the original "recreate
the repo under an org" suggestion. Org move is now optional, parked unless the Jira-GitHub link
is wanted later.
Scaffolded frontend testing: Vitest + React Testing Library, not literally "Jest" as the
scrum plan names it - Vitest is the natural fit since the frontend is already a Vite project
(reuses the same config, no separate setup). Added `test` config in `vite.config.js`,
`src/test/setup.js` (loads `jest-dom` matchers), `npm test` script, and a first test
(`App.test.jsx`) proving the setup works. Walked through step by step in chat so Tomisin did
the actual file creation/edits himself, per his request to learn the mechanics, not just have
it done.
Not done yet (carries to next session): add Aditi as a GitHub collaborator (if not already),
confirm meeting cadence with Thumeera, Jira board setup (Aditi), resolve the real-vs-synthetic weather/transport-data
question with Aditi, literature review (due Oct 7).
---
2026-09-27 - Week 2: Jira board and supervisor meeting cadence confirmed done (Aditi)
Who: Tomisin (solo session)
Done:
Aditi confirms the Jira board is set up and meeting cadence with Thumeera is confirmed. Tomisin
hasn't used Jira yet and will get a walkthrough from Aditi directly, since she built the board
structure. No GitHub-Jira app link (per the earlier org-vs-personal-repo decision), so ticket
status updates are manual - ticket keys in branch names/commits (per `git-workflow.md`) are the
practical way to keep them traceable without the automatic link.
Not done yet (carries to next session): get Jira walkthrough from Aditi, resolve the
real-vs-synthetic weather/transport-data question with her, literature review (due Oct 7).
---
2026-10-09 to 10-10 - Week 3: real weather data pulled and cleaned
Who: Tomisin (solo session)
Done:
Confirmed the 5 communities are consistent everywhere: all 5 synthetic-data generator scripts
and the actual seeded database migration (`seed_base_data.sql`) agree. All 3 Northern
territories are represented:
Iqaluit (Nunavut)
Yellowknife (Northwest Territories)
Whitehorse (Yukon)
Inuvik (Northwest Territories)
Churchill (Manitoba)
Decided scope: 3 full calendar years (2023-2025), not just 1 - a single year can't show a model
what a bad winter vs. a mild one looks like. 2026 deliberately excluded since it's not a
complete year yet.
Found real ECCC station IDs via their official Station Inventory CSV (not guessed, not trusted
from search snippets) - cross-checked every station's coordinates against known airport
locations before using it.
New script: `backend/scripts/pull_real_weather_data.py`. Pulls daily data from ECCC's bulk CSV
endpoint, caches raw downloads under `data/raw/eccc_weather/` (gitignored), cleans into the
same schema as `synthetic_weather_observations.csv` (so either file loads the same way), writes
`data/real_weather_observations_2023_2025.csv`.
Bug found and fixed: the first run showed 61.6% missing precipitation - investigated rather
than accepted. Root cause: the obvious "A" (main airport) station for Iqaluit (Nunavut),
Whitehorse (Yukon), and Inuvik (NWT) each report precipitation as ECCC-flagged `'M'` (Missing)
for all 3 years - a real ECCC limitation, not a parsing bug (many Northern automated stations
lack a working precip gauge, since gauges ice over). Fixed by swapping each for a co-located
alternate station (verified by coordinates, within 1-3km of the original) that does report
precipitation: Iqaluit -> IQALUIT CLIMATE (42503), Whitehorse -> WHITEHORSE AUTO (48168),
Inuvik -> INUVIK CLIMATE (41883). Yellowknife (NWT) and Churchill (Manitoba)'s original stations
were fine. After the fix: 6.6% missing precipitation, 4.7% missing temperature - realistic rates
for real sensor data, not a red flag.
Known gap, not yet resolved: `snowfall_cm` (ECCC's "Total Snow" field) is ~100% missing for
4 of 5 communities (Yellowknife is the exception, 2% missing) - automated stations generally
don't report new daily snowfall, that traditionally needed a human with a ruler. Checked "Snow
on Ground" (depth) as an alternative - 61%+ populated - but it measures something different
(standing snow depth, not that day's new snowfall), so substituting it would change what the
`snowfall_cm` column means. Since that's Aditi's schema, left as-is (null, documented) rather
than silently redefining it - flagging to her async rather than blocking on a full discussion,
given the team size. Default for now: leave null, revisit if the ML models (Week 7-8 transport-
disruption risk) need it.
Also noted: `wind_speed_kmh` (mapped from ECCC's max-gust field, since there's no average-
wind column in the daily product) is missing 26-71% depending on station - present but sparse,
not a blocker, just a known limitation of this specific data product.
Citation for the report: Environment and Climate Change Canada, Historical Climate Data
(climate.weather.gc.ca), Open Government Licence - Canada. Full citation + station list in the
script's module docstring.
Not done yet (carries to next session): unit tests for schema/data validation (the other half
of this Week 3 item - should explicitly test for the missing-data patterns found here, not just
happy-path schema shape), SQLAlchemy models / Supabase client (Aditi), resolving the snowfall_cm
question with Aditi, loading this CSV into the actual `weather_observations` table.
---
2026-10-16 - Week 3: schema/data validation tests for weather data
Who: Tomisin (solo session)
Why this approach (vs. a plain "does the CSV have the right columns" test): the real-weather-
data pull last session showed that a script can run cleanly and still produce broken data - the
precipitation bug wasn't a crash or a parse error, it was 61.6% of a column silently empty. A
shape-only test would have passed that file without noticing. So these tests check the content
is plausible, not just that the file parses: value ranges, non-negativity, and - the check that
matters most - missing-data rate per field per community, since a structural reporting gap (a
whole field unreported by a source) looks statistically different from normal sensor noise
(2-13% in our real data) and that difference is exactly what the threshold check is built to
catch automatically next time, instead of needing another manual investigation.
Done:
New `backend/app/validation/weather.py`: reusable validator (`validate_weather_rows`), not
pytest-specific - usable by both real and synthetic weather data since they share a schema.
Checks: required columns, known communities only, plausible temperature range, non-negative
precip/snow/wind, parseable dates, and missing-rate-per-field-per-location over 50%.
Deliberately exempted `snowfall_cm` and `wind_speed_kmh` from the missing-rate check, with the
reasoning written directly into the code: these are gaps we already investigated and accepted
(see the 10-09/10-10 entry below), not something that should keep failing the suite every run.
Picked 50% as the threshold because it's well above our real data's normal 2-13% gap rate, so
it only trips for a genuine structural problem.
New `backend/app/tests/test_weather_validation.py`, 11 tests, using small hand-written sample
rows rather than the real pulled CSV - so the suite runs the same way for Aditi or a grader who
hasn't run the pull script (`data/` is gitignored). One additional test checks the real file
too, but skips rather than fails if it's absent locally.
Caught a live example of exactly the failure mode these tests exist for: running them against
the real file initially failed on `snowfall_cm`/`wind_speed_kmh` (the already-known gaps) before
the exemption was added - confirmed the check actually works before trusting it.
All 17 backend tests pass (4 existing + 2 health/pipeline + 11 new), including live against
`data/real_weather_observations_2023_2025.csv`.
Not done yet (carries to next session): SQLAlchemy models / Supabase client (Aditi), loading
the cleaned weather CSV into the actual `weather_observations` table, equivalent validation for
Aditi's own data (her own responsibility per-PR going forward, not this ticket).
---
2026-10-17 - Week 4: V1 prioritization scoring formula
Who: Tomisin (solo session)
Why this approach: "days remaining" alone doesn't capture real urgency - 20 days of stock
sounds fine until the next shipment is 25 days out. The real risk signal is the gap between the
two (`buffer_days`). Checked the actual schema before building this (not just the scrum plan's
wording): `medical_products.category` turned out to be a product-type label (PPE, Wound Care,
etc.), not a VEN criticality rating as assumed - confirmed by looking at the real seeded data, not
guessed. Same for transport capacity: no weight/volume field exists anywhere in `medical_products`,
`shipments`, or `transport_conditions`.
Given it's a weekend with Week 4 due Sunday, decided not to block on adding those columns (that's
real domain work - deciding "is N95 Respirators Vital or Essential" for 20 products takes
judgment, not just a migration) or rush a guess at it either. Instead: built the formula as a pure
function that already takes `criticality` as a parameter, fully tested, so it needs zero code
changes once real VEN data exists - only the value changes, not the logic. Defaults to
"essential" (the middle weight) as an explicit, documented placeholder in the meantime. Capacity-
constrained allocation (fitting the ranked list into an actual shipment's limit) is left for the
Week 9 optimization engine, as originally scoped - V1 only produces a priority order.
Done:
New `backend/app/scoring.py`: `calculate_days_remaining`, `calculate_buffer_days`,
`calculate_priority_score`, `score_supply`, `rank_supplies`. Subtracts buffer_days from a scaled
criticality weight rather than dividing by it, specifically so zero/negative buffer (the cases
that matter most) don't need special-casing.
New `backend/app/tests/test_scoring.py`, 14 tests covering the edge cases that would break a
naive version: zero/negative usage, zero and negative buffer, criticality ordering (vital >
essential > non_essential at the same buffer), unknown criticality falling back safely, and a
full ranking test.
All 31 backend tests pass (17 existing + 14 new).
Not done yet (carries to next session): flag the criticality/weight schema gap to Aditi async
(not blocking); React routing/layout + Community & Inventory views; component tests; Dashboard +
placeholder Risk View; wiring prioritization output into the UI; the end-to-end manual test;
Progress Report 1 draft (due Oct 23).
2026-10-22 - Week 4: React routing/layout, Community & Inventory views wired to real endpoints
Who: Tomisin (solo session)
Why this approach: the frontend was still a static placeholder page with nothing connected to
the database. Checked the actual backend before building: `GET /inventory/` only returns
`facility_id`/`product_id` as raw UUIDs (`InventoryResponse` has no joined names), so the
Inventory view fetches communities and supplies too and matches them up by id client-side -
normal frontend pattern, no backend change needed. Also found the backend had no CORS middleware
at all - without it the browser silently blocks every request from the frontend dev server
(localhost:5173) to the API (localhost:8000), since different ports count as different origins.
Added `react-router-dom` for page navigation instead of static text, since the app now has more
than one real page.
Done:
CORS middleware on `backend/app/main.py`, scoped to `localhost:5173` for now.
`frontend/src/api/client.js`: fetch functions for communities/supplies/inventory, backend URL
read from `VITE_API_URL` with `localhost:8000` as the local-dev fallback.
`frontend/src/components/Layout.jsx`: shared nav/header, routes render into it via `<Outlet />`.
`frontend/src/views/CommunityView.jsx` and `InventoryView.jsx`, wired to real endpoints.
Inventory view does the facility/product id-to-name join described above, with a fallback
label ("Unknown facility/product") instead of crashing on an unmatched id.
Routing set up in `App.jsx`/`main.jsx` (`/communities`, `/inventory`, `/` redirects to
`/communities` - no dashboard yet, that's Week 5).
Rewrote `App.test.jsx`: the old test checked for a static heading that no longer renders now
that `App` renders routes - not a new feature test, just fixing one the routing change broke.
Component tests for the two new views (`CommunityView.test.jsx`, `InventoryView.test.jsx`)
written locally but held out of this push on purpose - Jira has them as a separate ticket from
this one, so they go in their own PR instead of getting bundled in.
83 backend tests + 7 frontend tests passing on this branch before push.
Checked, not a bug: Aditi's `criticality` column (PR #10) is real and fully populated for all
20 products, but nothing reads it yet - `SupplyResponse` in `backend/app/schemas.py` still doesn't
expose `criticality`, and nothing calls `backend/app/scoring.py` from a router. The formula itself
was never affected by this (it already took criticality as a parameter and is tested against all
three values); what's missing is the wiring from real per-product data into it, which is Week 5's
"wire prioritization output into UI" task, not this one.
Not done yet (carries to next session): component tests PR for Community/Inventory views
(next Jira ticket); exposing `criticality` through `SupplyResponse` and wiring `scoring.py` into
an endpoint; Dashboard + placeholder Risk View; the end-to-end manual test; Progress Report 1
draft (due Oct 23).
---
2026-10-31 - SCRUM-32: synthetic historical usage time series
Who: Aditi
Why this approach: Historical daily usage data is needed to support demand analysis and future forecasting. Since real community-level medical supply usage data is not available, this ticket uses reproducible synthetic data. A fixed random seed makes the dataset repeatable, while facility multipliers, seasonal and weekday patterns, occasional spikes, and random variation make usage more realistic.
Done:
Updated `backend/scripts/generate_usage_data.py` to generate 36,500 daily records covering January 1–December 31, 2025, across 5 facilities and 20 products.
Added `generate_records(seed=42)` using a local random-number generator, avoiding global random-state changes and ensuring reproducibility.
Generated `data/synthetic_usage_records.csv` with columns `facility_name`, `product_name`, `usage_date`, and `quantity_used`.
Updated `backend/scripts/load_usage_data.py` to validate facility/product mappings and load records in batches of 500 using an upsert on `(facility_id, product_id, usage_date)`, preventing duplicate records on reruns.
Added a unique facility-product-date constraint and a positive-quantity check to the `UsageRecord` model.
Verified the database contains 36,500 records, with 365 records for each of the 100 facility-product combinations, no duplicate combinations, and no non-positive quantities. Checked the date range and compared a sample of database records against the generated CSV.
Expanded `test_data_pipeline.py` to cover record count, reproducibility, different seeds, positive quantities, uniqueness, facility/product coverage, and the full date range.
Full backend test suite: 91 passed, 1 skipped, 1 warning. The usage-data pipeline tests also pass.
Not done yet: Final Git review and commit for this ticket.
---
2026-10-31 to 11-02 - Week 5 wrap: Dashboard, ship-first callout, e2e test docs
Who: Tomisin (SCRUM-29, SCRUM-30), Aditi (SCRUM-28)
Done:
SCRUM-28 (Aditi): `/priorities/` endpoint joining inventory/product/facility/usage/delivery
history into `scoring.py`, a Dashboard view rendering the ranked table, and a placeholder
Risk View. Component tests for both.
SCRUM-29: added a "Ship first: {product} to {community}" callout above the ranked table,
driven by whichever row the backend already marks `priority_rank === 1` - the ranking itself
was already correct, this just makes the top recommendation read as a sentence instead of
requiring the viewer to notice it's row one of a table.
SCRUM-30: wrote `docs/e2e-testing.md` - a documented procedure (pull `/priorities/` directly,
check all three criticality tiers, recompute the formula by hand, confirm the Dashboard
renders those fields with no transformation) plus a test log with 9 runs across 5 communities
and all three criticality tiers, hand-verified to full floating-point precision against
`scoring.py`'s actual formula.
All three PRs (#15, #16; #14 for SCRUM-28) merged into `main`. 92 backend + 15 frontend tests
passing on `main` after merge.
Not done yet (carries to next session): ML environment setup and demand forecasting
baselines (Week 6 scrum-plan tasks, not yet started by anyone); Progress Report 2 draft (due
Nov 13).
---
2026-11-02 - Admin authentication (supervisor-requested, not in original scrum plan)
Who: Tomisin (solo session)
Why this exists: Not on the original 12-week plan - Thumeera asked for it directly in the
Week 5 supervisor meeting, specifically so the dashboard isn't reachable by anyone with the
link. Scoped deliberately small: a single shared admin credential, not a per-user account
system, since the actual need is "keep randoms out," not multi-tenant access control. Skipped a
password-strength meter (nothing to grade - it's a fixed pre-chosen credential, not a
create-account flow) and two-factor auth (disproportionate for an internal demo gate, not a
production system with real patient data) - both discussed and deliberately cut from scope
rather than overlooked.
Done:
`backend/app/auth.py`: bcrypt password check against `ADMIN_USERNAME`/`ADMIN_PASSWORD_HASH`
in `.env` (used directly, not via `passlib` - its bcrypt backend breaks on `bcrypt>=4.1`), JWT
issuing/verification (`PyJWT`), and a `get_current_admin` dependency that 401s on a
missing/invalid/expired token.
`POST /auth/login` endpoint; every other router protected via a router-level dependency in
`main.py` (one line per router, not per endpoint function).
`backend/scripts/generate_admin_credentials.py`: prompts for a password locally and prints
the bcrypt hash + a random JWT secret to paste into `.env` - deliberately not something I
generate myself, so I never see the real admin password. `.env.example` added (first one in
this repo) documenting the three new required vars.
Frontend: `LoginView.jsx`, `ProtectedRoute.jsx` (redirects to `/login` when there's no stored
token), `client.js` now attaches the token to every request and clears it on a 401/403,
working logout button in `Layout.jsx`.
98 backend tests (92 existing + 6 new, using their own monkeypatched test credentials, not
real `.env` values) + 18 frontend tests (15 existing + 3 new) passing.
Manually tested live end-to-end after generating real credentials: login works, logout
actually kills the session (confirmed cross-tab - logging out in one tab blocks a fresh
`/dashboard` visit in another, not just hides it in the tab that logged out), direct-URL
access to `/dashboard` while logged out redirects to `/login`.
PR #17 open, pending Aditi's review.
Not done yet (carries to next session): nothing blocking - Aditi needs her own
`ADMIN_PASSWORD_HASH`/`JWT_SECRET_KEY` in her local `.env` (shared credential, same value,
generated once) before she can log in once this merges.
---
2026-11-11 - Design/V&V self-audit: duplicated `buffer_days <= 0` threshold
Who: Tomisin (solo session)
Context: With course content loaded for ENGI 9874 (Design and Specification) and ENGI 9839
(Verification and Validation), did a self-audit of the codebase against what those courses
actually grade on - not "does it run," but whether we followed real software engineering
discipline (relevant since graders will assume AI involvement either way; the differentiator is
process). ENGI 9839's contracts-based-testing lecture makes the relevant principle explicit:
Design by Contract exists specifically to avoid the same condition being re-checked
independently in multiple places ("defensive programming... redundant checks... maintenance
becomes difficult" vs. a single place owning the rule). That's a Design and Specification
concern too - single source of truth / DRY.
Finding: the rule "stock runs out before the next delivery" (`buffer_days <= 0`) was
independently re-implemented in four places instead of being defined once and reused:
`backend/app/scoring.py` - the original rule-based V1 formula (source of truth for the
backend).
`backend/risk/features.py` - `at_risk = 1 if buffer_days <= 0 else 0`, a separate literal
when building the stockout-risk training labels.
`frontend/src/lib/supplyStatus.js` - `getItemStatus`'s own `buffer <= 0` check (already the
intended single source of truth for the frontend, criticality-aware).
`frontend/src/views/DashboardView.jsx` - a local `describeBuffer()` helper with its own
`buffer <= 0` check, used only to decide "days short" vs. "days to spare" wording, duplicating
the same condition a fourth time in the same codebase even though this file already imports
the shared helpers for everything else (status colour, filtering).
Items 1-2 are a backend/ML-pipeline duplication (same rule, two codebases/layers) that's
lower-risk to fully unify right now without touching Milestone 4 ML work already in review;
flagged for a follow-up ticket rather than rewritten under this fix. Item 4 was the one with
the clearest, safest fix: `DashboardView.jsx` already depends on `supplyStatus.js` for the exact
same number, so there was no reason for it to keep its own copy of the sign check.
Done:
Moved `describeBuffer()` out of `DashboardView.jsx` and into `frontend/src/lib/supplyStatus.js`
(exported, documented as sharing the `buffer <= 0` reading with `getItemStatus` so every view
describes the same number the same way). `DashboardView.jsx` now imports it instead of defining
its own copy.
No behavior change - same wording, same thresholds. 23 existing tests
(`DashboardView.test.jsx` + `supplyStatus.test.js`) pass unchanged, confirming the move was a
pure refactor.
Branched as `fix/dashboard-buffer-days-duplication` off `main` (no Jira ticket - this came out
of a self-audit, not a planned scrum item, and inserting one would disturb Aditi's continuous
ticket numbering through Milestone 6, same reasoning as the earlier admin-auth and
feature-pipeline-tests branches).
Not done yet (carries to next session): backend duplication (items 1-2 above) - unifying
`risk/features.py`'s label derivation to import the threshold from `scoring.py` instead of
re-stating it, without disturbing the already-in-review ML work on that branch.
---
2026-11-06 to 11-07 - Merged SCRUM-33/34, found and fixed a merge-broken Dashboard
Who: Tomisin (solo session), Aditi (PR #18/#19 author)
What happened: PR #17 (admin auth) merged first. Aditi's PR #18 (SCRUM-34, demand forecasting
baselines) had been branched before that and never re-synced with `main`, so GitHub flagged it
`CONFLICTING` - the first real merge conflict on this repo. Diagnosed it properly instead of
guessing from the GitHub UI: ran the merge on a disposable local branch
(`git merge origin/<branch> --no-commit --no-ff`) to see the actual conflict markers, rather than
trusting GitHub's one-word status. Real git-level conflict was isolated to one file,
`backend/requirements.txt` - both PR #17 and #18 had independently added new dependency lines in
the same spot (bcrypt/PyJWT vs. pandas/scikit-learn/xgboost). "Accept both changes" was the
correct resolution there, since both additions are independent, not competing edits. Full
diagnosis process written up in `docs/git-workflow.md`'s Conflicts section as a worked example.
Bug found after merging: "accept both changes" is only safe for a file like
`requirements.txt` where both sides just append independent lines. Somewhere in resolving the
frontend side of these PRs, the same blanket approach got applied to `DashboardView.jsx` (which
Aditi had substantially redesigned - community roster, filter chips, a richer ship-first callout,
gauge bars), leaving a stray extra `</div>` with no matching opening tag. This broke the Vite
parser outright - `npm test`/`npm run dev` would fail immediately with a parse error, not a
runtime bug. Caught by running the full test suite right after pulling the merge, before assuming
everything was fine just because GitHub showed no conflicts.
Done:
Removed the stray `</div>` in `DashboardView.jsx` (one line).
Updated two of my own older tests (`DashboardView.test.jsx`) that were checking for
`"Ship first: {product} to {community}"` as one combined sentence - not a regression, just
stale against Aditi's redesign, which now renders "Ship first" as a label and the
product/community as separate text. Switched to querying by the component's `region` role
(`aria-label="Ship first"`) instead of exact sentence text, so the test tracks the actual
callout rather than one specific wording of it.
Also had to locally regenerate `data/synthetic_usage_records.csv` (gitignored, Aditi's new
`test_ml_environment.py` needs it) and `pip install -r requirements.txt` to pick up the new
pandas/scikit-learn/xgboost dependencies - neither is a bug, just first-time-after-merge setup,
same pattern as the real weather CSV before.
107 backend tests + 36 frontend tests pass, production build succeeds, after the fix.
Lesson: after merging a PR (yours or a partner's), always run the full test suite and a
production build before assuming it's fine - GitHub showing "no conflicts" only means git could
mechanically combine the files, not that the result is syntactically or logically correct.

2026-11-12 - Week 8: real weather data loaded into database
Who: Aditi
Done:
Replaced the 43,800 synthetic records in `public.weather_observations` with 5,480 cleaned real-weather observations from Environment and Climate Change Canada (ECCC), covering 2023-01-01 to 2025-12-31 across all 5 project communities (1,096 records each).
Created and verified `public.weather_observations_backup_20261112` before replacement. All 43,800 original synthetic records remain preserved in the backup.
Updated `backend/scripts/load_weather_data.py` to load the structured real-weather CSV using the existing SQLAlchemy database connection, validate records, preserve missing measurements as NULL, and replace records within a transaction.
Confirmed that all 5,480 real records were inserted, no synthetic records remain in the live table, and the backup still contains 43,800 records.
Ran the existing weather validator against the structured dataset: 0 validation problems.
Known limitations relevant to transportation-risk modelling:
The dataset contains daily observations, not hourly weather measurements. Timestamps are recorded at midnight UTC.
`visibility_km` is entirely unavailable (5,480 missing values); it cannot currently be used as a model feature.
`snowfall_cm` is missing in 4,407 records and `wind_speed_kmh` in 2,658 records. Missing values are retained as NULL rather than treated as zero.
Transportation disruption labels are not established by this weather-data replacement. A transparent rule-based baseline may be more appropriate than supervised ML until labelled disruption data is available.
Not done yet: Develop and evaluate the transportation disruption-risk baseline, including missing-data handling, scenario tests, and documentation of assumptions and limitations.
SCRUM-39 – Transportation Disruption Risk Baseline
Objective
Develop a transparent, rule-based baseline to assess potential transportation disruption risk using historical weather observations from the five NorthMedFlow communities.
Implementation
Created `backend/risk/transportation_features.py` with:
Weather feature preparation for temperature, precipitation, and maximum daily wind gust.
Missing-value handling without replacing missing observations with zero.
Validation of community names and plausible weather values.
A rule-based risk score using three provisional indicators:
Extreme cold: temperature <= -30°C.
Heavy precipitation: daily precipitation >= 10 mm.
Strong wind gust: maximum daily gust >= 60 km/h.
Risk levels:
0 triggered indicators: Low.
1 triggered indicator: Moderate.
2 or more triggered indicators: High.
Insufficient core weather observations with no triggered indicators: Unknown.
Data and Limitations
Uses historical daily ECCC weather observations.
The wind field represents maximum daily wind gust, not sustained wind speed.
Snowfall was excluded because observations are unavailable for four of the five communities.
Visibility and weather warnings were excluded because these fields have no usable observations.
Missing values are preserved rather than imputed as zero.
Thresholds are provisional heuristic assumptions, not validated transportation safety limits.
The score is an indicator, not a probability of disruption.
The baseline does not provide real-time, forecast-based, or route-specific risk predictions.
Synthetic transport-condition records were not used as ground-truth weather-disruption labels.
Testing
Created `backend/app/tests/test_transportation_risk.py`.
Test coverage includes:
Missing-value handling.
Feature preparation and data coverage.
Input validation.
High, moderate, low, and unknown risk assessments.
Result: 20 tests passed.
Git
Branch: `SCRUM-39-Develop-Transportation-Disruption-Risk-Model`
Commit: `4d7eab1`
Commit message: `SCRUM-39 Add transportation disruption risk baseline`
Pushed successfully to GitHub
2026-11-12 - Week 8: transportation dataset integration and exploratory evaluation
Who: Aditi
Done:
Updated `backend/scripts/generate_transport_data.py` to retain the shipment ID and shipment status in generated transport-condition records, allowing transport outcomes to be linked to individual shipments.
Updated `backend/scripts/create_transport_ml_dataset.py` to combine unique shipment records, synthetic transport outcomes, and real ECCC weather observations. Weather is matched by facility to the latest observation at or before each planned departure.
Used the real 2023–2025 weather dataset rather than synthetic weather. Preserved missing weather measurements as NULL.
Added two evaluation targets: `disruption_target` (based on disruption reason) and `cancellation_target` (based on shipment status).
Retained the matched `observed_at` timestamp in `data/transport_ml_dataset.csv` to make weather matching auditable.
Generated a dataset containing 400 unique shipments across all five communities. All shipments matched a weather observation; the oldest matched observation was 18 hours before departure, with an average age of 12.03 hours.
Created `backend/scripts/evaluate_transportation_risk.py` to assess the existing rule-based weather-risk levels against the synthetic disruption and cancellation records.
Exploratory results: 336 low-risk, 30 moderate-risk, 2 high-risk, and 32 unknown shipments. The evaluation reported 122 disruptions and 71 cancellations.
Important evaluation limitation:
Synthetic transport outcomes were generated independently of actual weather observations, using seasonal and transport-mode factors. They are not real-world weather-related disruption labels.
Evaluation results are descriptive pipeline checks only. They do not establish predictive accuracy or a relationship between weather risk and actual transportation disruptions. The high-risk group also contains only two shipments, too few for meaningful conclusions.
Not done yet: Final review of Week 8 changes, regression testing, build-log completion, and Git commit/PR.
2026-11-12 - SCRUM-45: shipment optimization formulation
Who: (assignee - fill in)
Done:
Wrote `docs/optimization-formulation.md`: decision variables, inputs mapped to the component that produces each
(forecast, XGBoost classifier, transport-risk model, database), constraints, missing-input fallbacks, and a worked
example with expected results for the SCRUM-46 solver tests.
Scratch-solved the first draft (single weighted sum) with PuLP and found two flaws: a light non-essential item
(bandages) beat a vital one (IV fluid bags) under tight capacity, and the ML risk weight changed no decision.
Replaced it with a staged (lexicographic) objective: worst risk-weighted stockout per criticality tier, vital first,
then safety stock with leftover capacity. Re-checked: vital items always protected first, and the ML risk weight
now visibly shifts protection toward higher-risk items (ablation alpha=1 vs alpha=0).
Added migration `20261112190000_add_optimization_inputs.sql`: synthetic `unit_weight_kg` per product and
`weekly_shipment_capacity_kg` per facility, each with an `*_is_synthetic` flag (default true). Capacities sized at
1.10 x expected weekly demand weight so the constraint binds when prioritization matters.
Added the new columns to the ORM models with defaults. Backend suite unchanged: 148 passed, 1 skipped; the same
2 `test_ml_environment.py` failures as on `main` (they need the gitignored local usage CSV).
Not done yet: team review of the formulation (checklist in section 14 of the doc); apply the migration to
Supabase; SCRUM-46 implements the solver (pin `pulp==2.9.0` - PuLP 4.x changed its variable API).
---

## 2026-11-12 - SCRUM-46: first working optimization solver

**Who:** Aditi

**Done:**
- Implemented the SCRUM-45 formulation in `backend/optimization/solver.py` with PuLP + CBC: four locked stages
  (vital, essential, non-essential worst-case stockout, then safety stock), capacity per facility, optional shared
  fleet capacity, and no shipping beyond the target.
- Added a hand-checkable sample (`optimization/sample_data.py`: 2 facilities, 3 products, one facility with tight
  capacity) and `scripts/run_sample_optimization.py`. The solver reproduces the hand calculation exactly
  (Facility A: 27 IV bags, 0 gloves, 1 bandage pack in 29.9 of 30 kg).
- Invalid inputs (negative capacity or stock, NaN, unknown criticality, probability outside 0-1, unknown facility,
  duplicates) raise `OptimizationInputError` with a clear message; missing values use the documented fallbacks
  and are reported in the result.
- 35 tests in `app/tests/test_optimization.py`, including the SCRUM-45 worked example and the ML risk-weight
  ablation. Mutation-checked: reversing the tier order fails 4 tests, ignoring the risk weight fails 2.
- `pulp==2.9.0` added to `requirements.txt` (PuLP 4.x changed its variable API); backend README updated.

**Not done yet:** SCRUM-48 connects the solver to live forecasts, the stockout classifier and transport risk, and
adds `POST /optimize`.

---

## 2026-11-16 - SCRUM-48: wire the optimizer to live data, add POST /optimize

**Who:** Tomisin

**Done:**
- Added `backend/optimization/inputs.py`, building `FacilityInput`/`SupplyInput` lists straight from the live
  database per the Inputs table in `docs/optimization-formulation.md` section 3:
  - demand `d(f,p)`: 7-day moving average (`forecasting/baselines.py`), falling back to the all-time average
    under 7 days of history; a pair with no usage at all is excluded and reported.
  - demand uncertainty `sigma(f,p)`: the documented fallback definition (std dev of daily usage, last 28 days),
    not the more sophisticated forecast-error version - that one needs a proper backtest to implement correctly
    and isn't specified precisely enough yet; flagged as a future refinement. Falls back to 0 (flagged) under 14
    days of history.
  - stockout probability `pi(f,p)`: live XGBoost prediction (`risk/predictor.py`), falling back to the solver's
    own None -> 0 handling (flagged) when there isn't enough history or delivery data yet.
  - lead time `L(f)`: mean delivery time from the facility's own delivered shipments, falling back to the
    average across all facilities for one with none yet.
  - weather delay buffer `B(f)`: most recent `weather_observations` row for the facility's community, run
    through the existing `risk/transportation_features.py` rule-based model and mapped low/moderate/high/unknown
    -> 0/2/5/2 days. No observation at all is also treated as unknown (2 days).
  - capacity `C(f)` and unit weight `u(p)`: read straight from the SCRUM-45 columns; a facility with no capacity
    is skipped by the solver and reported, same as before.
- Added `POST /optimize` (`backend/app/routers/optimization.py`), admin-protected like every other router.
  Builds inputs from the database, runs `optimize_shipments`, and returns the allocation plan plus every
  fallback actually applied (not just the solver's own notes). Accepts optional overrides for
  `review_period_days`, `alpha` (the SCRUM-53 ablation knob), and `fleet_capacity_kg`; a 422 on invalid solver
  input (e.g. no facilities at all).
- New response schemas in `app/schemas.py` (`OptimizeRequest`/`OptimizeResponse`/`AllocationResponse`/
  `ExcludedPairResponse`).
- 24 new tests across `app/tests/test_optimization_inputs.py` (each documented fallback, individually) and
  `app/tests/test_optimize_endpoint.py` (a seeded end-to-end scenario, missing capacity, no facilities, setting
  overrides, auth). Full backend suite: 205 passed.

**Not done yet:** SCRUM-49 (explanation generator) consumes this endpoint's output next; SCRUM-50 builds the
React Shipment View on top of that. The forecast-error version of `sigma(f,p)` is still open - worth a proper
backtest before switching to it.

---

## 2026-11-18 - SCRUM-49: plain-language explanation generator

**Who:** Aditi

**Done:**
- Added `backend/optimization/explanations.py`: turns the optimizer's result plus the inputs it actually used
  (forecast demand, stock, ML stockout probability, lead time, weather risk, capacity) into a one-line
  recommendation, a status (`urgent` / `partial` / `no_space` / `top_up` / `not_needed` / `excluded`), a rank,
  reasons per factor (criticality, inventory, demand, stockout risk, transport/weather, outcome) and caveats.
  Also one summary per facility (supplies shipped, capacity used, anything still short, weather risk).
- No unsupported claims: every reason carries the `facts` it was built from, and a test checks every number in
  every sentence against them. Wording follows the solver's real logic (vital -> essential -> non-essential,
  shortage weighted by `1 + alpha x risk`); with `alpha = 0` the text says risk did not affect the plan. Ranking
  uses the same order the solver protects needs in.
- Missing inputs are caveats, never guessed: no stockout prediction, unknown weather (caution buffer), 0-day
  lead time, missing capacity / stock count / demand (excluded, with what to fix), and an allocation explained
  without its inputs (only what can be said is said).
- `optimization/inputs.py` now passes the weather risk level + triggered factors and the reorder point through
  (new optional fields on `FacilityInput`/`SupplyInput`; the solver ignores them).
- `POST /optimize` now also returns `explanations` and `facility_summaries`, with real facility/product names and
  units. `scripts/run_sample_explanations.py` prints them for the hand-checked sample.
- 33 tests in `app/tests/test_explanations.py` (sample examples checked word for word, ranking, every factor,
  missing inputs, no jargon) + 2 endpoint and 2 inputs tests. Mutation-checked: dropping a fact, inventing a
  number, or hiding a missing prediction each make tests fail. Full backend suite: 242 passed.

**Not done yet:** SCRUM-50 shows these explanations in the React Shipment View. Risk-band wording thresholds
(70% high, 40% moderate) are wording-only choices - worth a quick team check.

---

## 2026-11-19 - SCRUM-50: Shipment View, plus two real bugs found testing it live

**Who:** Tomisin

**Done:**
- Added the Shipment View (`frontend/src/views/ShipmentView.jsx`, route `/shipments`): the plan from
  `POST /optimize` grouped by facility, each item showing Aditi's plain-language reasoning behind it
  (collapsed by default, since 99 items fully expanded is unreadable - a detail element opens it).
  Defaults to a "Needs action" filter so routine, nothing-to-do items don't bury the ones that matter;
  "Show all" reveals everything including excluded pairs and why they're excluded.
- 11 new component tests in `ShipmentView.test.jsx` (loading, rendering, expand/collapse, caveats,
  filters, excluded items, empty state, error/retry, recalculate, facility ordering, rank-gap display).
- **Performance bug found testing against the real database, not synthetic/test data**: `/optimize`
  took 2m42s against the live Supabase database - too slow to be a usable page. Cause:
  `build_supply_inputs` (SCRUM-48) called the stockout-risk predictor once per facility/product pair
  (99 times), and each call reloaded the *entire* usage/delivery/inventory history from the database
  from scratch. Fixed by loading that data once and batching all 99 predictions through the cached
  classifier in a single `predict_proba` call instead of 99 separate ones. Same feature values, same
  classifier, same results - just not redundantly refetched 99 times. 2m42s -> 2.8s on the same data.
  All 242 backend tests still pass.
- **UX bug found by inspecting the real output, not just "it rendered"**: priority numbers rank the
  whole plan together (not per facility), so a facility's cards can jump across ranks (e.g. `#22` to `#27`)
  when another facility holds the numbers in between. Two fixes: facility sections are now ordered by
  their own most urgent item (so the facility holding the single most urgent item in the plan is shown
  first, not whatever order the backend happened to list facilities in - this was backwards before),
  and a jump inside a facility's list now shows what's actually sitting at the skipped ranks and where,
  instead of looking like a silent gap. Both covered by regression tests that fail without the fix.
- Cosmetic cleanup: the Week 1 seed data had "(Synthetic)" baked directly into every facility's name,
  which meant it repeated in every sentence that mentioned a facility across the whole site. Moved that
  notice to one "Demo data" badge in the site header (with a tooltip explaining what's synthetic) and
  trimmed the suffix from the five facility names in Supabase
  (`20261119160000_drop_synthetic_suffix_from_facility_names.sql` - text-only, no schema change).

**Not done yet:** SCRUM-51+ (full system integration test, what-if disruption simulator, ML-vs-naive
evaluation) per Milestone 5. The "pack"/"box" pluralization gap in the explanation generator's wording
("Ship 104 pack of...") is a known small issue, not fixed here - low priority, cosmetic only.

---



<!-- Add new entries above this line, newest first is fine too - pick one order and stay
consistent. Keep entries short: bullet points, not prose essays. -->