# NorthMedFlow

Logistics decision-support tool for essential medical supply delivery to remote Northern
communities. Prioritizes and optimizes shipments under limited transportation capacity, using
demand forecasting, stockout-risk prediction, and transportation-disruption-risk prediction (ML)
on top of a rule-based prioritization baseline.

ENGI 9837 Capstone, Fall 2026 - Tomisin & Aditi.

## Repo layout

```
NorthMedFlow/
  backend/    FastAPI + ML + optimization (Python) - shared
  frontend/   React app - mostly Tomisin; Aditi built the first Dashboard and Risk View,
              the Canada map and shared status colours, and the data-freshness indicator
  supabase/   database schema and migrations - started by Aditi, extended by both
  docs/       build log, testing, evaluation and design docs (see below)
```

## Branching convention

We're a 2-person team on a tight deadline, so we're using **trunk-based development**, not
`git-flow`. Reasoning: git-flow's long-lived `develop`/`release` branches solve problems (multiple
release trains, larger teams) we don't have, and they add merge overhead we can't afford.

- `main` is always in a working state. Never commit straight to it.
- One short-lived branch per task: `feat/<short-name>`, `fix/<short-name>`, `chore/<short-name>`.
  Example: `feat/react-app-skeleton`, `fix/scoring-formula-edge-case`.
- Open a PR into `main` when a branch is ready. Since it's just the two of us, a quick read-through
  by the other person (or self-review if the other is unavailable and the deadline is close) is
  enough - no formal review process needed.
- Merge with squash-merge to keep `main`'s history one commit per feature/task.
- Delete the branch after merging.

## Getting started

See `backend/README.md` and `frontend/README.md` for how to run each half.

## Docs

- `docs/build-log.md` - running log of what we built, what broke, and why we made each choice.
  Doubles as material for progress reports and the final report.
- `docs/learning-notes.md` - Tomisin's personal learning notes as we pick up Python, pandas, and
  ML concepts alongside the project (see the Learning Path in
  `NorthMedFlow_Timeline_and_Learning_Plan.pdf` in the parent folder).
- `docs/testing.md` - test strategy: what we test, with what tools, conventions, how to run, and
  a running log of test coverage per week.
- `docs/git-workflow.md` - step-by-step: cloning, branching, committing, pushing, PRs, pulling
  each other's changes, and resolving conflicts.
- `docs/optimization-formulation.md` - the shipment optimization model: inputs, staged objective,
  constraints and the decisions behind them (Aditi).
- `docs/policy-evaluation.md` - the simulation comparing the full system with naive, V1 and
  classical baselines, sensitivity analysis, and the ML model evaluations (Aditi).
- `docs/integration-testing.md` - full-system integration tests and the defects found and fixed
  (both).
- `docs/dynamic-data.md` - how the data moves forward one day at a time (Aditi).
- `docs/e2e-testing.md` - manual end-to-end verification of the V1 flow (Tomisin).
- `docs/disruption-scenarios.md` - how the what-if disruption scenarios were chosen (Tomisin).
