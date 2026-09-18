# Build Log

Running record of what we built, decisions made and why, and anything that broke. Add a new
dated entry per work session. This is raw material for progress reports and the final report —
write entries assuming future-us will need to remember *why*, not just *what*.

---

## 2026-09-18 — Week 1: repo scaffolding

**Who:** Tomisin (solo session)

**Context:** Day 3 of Week 1. Problem definition due Sept 23. Week 1 tasks per the scrum plan:
finalize supervisor, write problem definition, set up GitHub repo + branching convention, Jira
board (Aditi), Supabase project (Aditi), backend skeleton (shared), React app skeleton (Tomisin).

**Done today:**
- Created the `NorthMedFlow/` project folder and initialized a local git repo (`main` branch,
  no remote pushed yet — no GitHub repo created yet, that's still pending).
- Decided on a **branching convention**: trunk-based (`main` + short-lived `feat/`/`fix/`/`chore/`
  branches, squash-merged via PR), not git-flow. Reasoning: git-flow's long-lived
  develop/release branches exist to manage multiple parallel release trains — a 2-person capstone
  with one release ("the demo") doesn't have that problem, so the extra branches would just be
  overhead. Documented in the root `README.md`.
- **Backend skeleton**: FastAPI app (`backend/app/main.py`) with a `/health` endpoint, a venv,
  `requirements.txt` pinned to specific versions (reproducibility — so "works on my machine"
  problems are less likely when Aditi or I set this up on a different computer), and a first
  passing pytest test (`test_health.py`). Verified: `pytest` → 1 passed.
- **Frontend skeleton**: React app scaffolded with Vite (not Create React App — CRA is
  deprecated/unmaintained; Vite is the current default for new React projects, much faster dev
  server startup). Verified: `npm run build` succeeds.
- Wrote `.gitignore` (excludes `.venv/`, `node_modules/`, build output, `.env` files, raw data
  CSVs) and top-level `README.md` describing repo layout and branching convention.

**Not done yet (carries to next session):**
- No GitHub remote created/pushed yet — need to create the repo on github.com and add Aditi as a
  collaborator, then `git remote add origin ...` + push.
- Supervisor not yet finalized, meeting cadence not confirmed (needs Aditi + supervisor).
- Jira board / Supabase project — Aditi's ownership, not started.
- Problem definition (2 pages, due Sept 23) — not started. Have the MVP concept doc
  (`NorthMedFlow.docx`, in the parent folder) as raw material; need to condense to 2 pages and
  add the "why ML, not just optimization" argument the timeline doc calls for.

**Decisions to revisit:** none yet.

---

<!-- Add new entries above this line, newest first is fine too — pick one order and stay
consistent. Keep entries short: bullet points, not prose essays. -->
