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

<!-- Add new entries above this line, newest first is fine too - pick one order and stay
consistent. Keep entries short: bullet points, not prose essays. -->
