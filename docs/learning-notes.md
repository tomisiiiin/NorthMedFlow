# Learning Notes (Tomisin)

Personal notes as I pick up Python, tooling, and eventually ML/AI concepts alongside the project.
Goal per the timeline doc: not to become an expert, just to understand each piece well enough to
build it and defend it in the report/presentation. Write things in my own words here, not just
paste definitions — that's the point of the doc.

---

## Week 1 — concepts from today's setup (2026-09-18)

### What is a virtual environment (venv), really?

Every Python project needs a set of installed packages (libraries). If I install packages
"globally" on my machine, every project shares the same versions — and different projects often
need different, sometimes incompatible, versions of the same package. A venv is just a
self-contained folder (`.venv/`) with its own Python interpreter and its own package installs,
isolated from everything else. `requirements.txt` lists exactly which packages + versions a
project needs, so anyone (me, Aditi, a grader) can recreate the same environment with
`pip install -r requirements.txt`.

Mental model: venv is to Python packages what a separate folder per project is to files — keeps
things from colliding.

### What is FastAPI actually doing?

FastAPI is a Python web framework: it lets me write a normal Python function, and a decorator
(`@app.get("/health")`) turns that function into something reachable over HTTP. Three things it
gives for free that I'd otherwise write by hand:
1. **Validation** — it reads my function's type hints and pydantic models, and automatically
   rejects malformed requests before my code even runs.
2. **Auto-generated docs** — visiting `/docs` on a running server shows an interactive page
   listing every endpoint, generated from the code itself (so it can't go stale the way hand
   -written API docs do).
3. **Async support** — not using this yet, but it's built in for when we need it (e.g. calling
   external weather APIs without blocking).

`uvicorn` is the actual server that runs a FastAPI app (FastAPI itself is just the framework —
it needs something to serve HTTP requests to it, and uvicorn is that thing, an ASGI server).

### What is npm / Vite / "building" a React app?

- **npm** (Node Package Manager) is to JavaScript what pip is to Python: installs packages listed
  in `package.json` (the JS equivalent of `requirements.txt`) into `node_modules/`.
- React components are written in JSX (HTML-looking syntax inside JS) — browsers can't run JSX
  directly, so it has to be *compiled* into plain JS first.
- **Vite** is the tool that does that compiling, both for local development (with instant
  hot-reload — edit a file, see the change without a full page refresh) and for the final
  production build (`npm run build`, which bundles/minifies everything into the `dist/` folder we'd
  actually deploy).
- Chose Vite over the older Create React App (CRA) because CRA is deprecated/no longer maintained
  and has a noticeably slower dev server; Vite is the current default recommendation for new React
  projects.

### Why "trunk-based" branching instead of git-flow?

Git-flow (with long-lived `develop` and `release` branches) exists to manage teams shipping
multiple releases in parallel. We have one team of two, shipping one thing (the demo/report), so
that machinery is pure overhead. Trunk-based — `main` always deployable, short-lived feature
branches merged in frequently — is simpler and matches how most small/fast-moving teams actually
work today.

---

## Learning plan (from `NorthMedFlow_Timeline_and_Learning_Plan.pdf`)

- [ ] **This week — Python fundamentals + pandas basics.** Functions, loops, lists/dicts,
      reading/writing data with pandas. Resource: "Python for Everybody" (Dr. Chuck, free) or
      freeCodeCamp's Python course. Goal: functional, not expert.
- [ ] **Weeks 2–3 — Core ML concepts.** Kaggle's free "Intro to Machine Learning" and "Pandas"
      micro-courses. Vocabulary: training/test data, regression vs. classification, overfitting,
      evaluation metrics.
- [ ] **Weeks 4–6 — Just enough optimization.** Basic linear programming / greedy allocation.
      Google OR-Tools tutorials (knapsack, assignment problem examples are close to our use case).
- [ ] **Weeks 7–9 — Forecasting + classification, hands-on.** Kaggle "Time Series" micro-course +
      scikit-learn classification examples. Understand the 1–2 methods we actually use well
      enough to defend the choice.
- [ ] **Weeks 10–12 — Model evaluation + explaining results.** How to properly compare a model to
      a baseline; practice explaining results in plain language for the presentation.

## Glossary (fill in as terms come up — write my own explanation, not a copy-paste definition)

| Term | My explanation |
|---|---|
| venv | isolated folder of installed Python packages, per-project |
| FastAPI | Python framework that turns functions into HTTP endpoints + validates input |
| ASGI server (uvicorn) | the actual program that runs/serves a FastAPI app |
| Vite | tool that compiles JSX → browser JS, both for dev (hot reload) and production build |
| trunk-based development | `main` branch always working; short feature branches merged in often |

---

<!-- Add new dated sections above as we go through each week. -->
