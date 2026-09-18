# Learning Notes (Tomisin)

Personal notes as I pick up Python, tooling, and eventually ML/AI concepts alongside the project.
Goal per the timeline doc: not to become an expert, just to understand each piece well enough to
build it and defend it in the report/presentation. Write things in my own words here, not just
paste definitions - that's the point of the doc.

---

## Week 1, Session 1 (2026-09-18) - repo scaffolding, walked through step by step

Format below: **Before** (what I was about to do, and why) → **Ran / changed** (the actual
commands and code) → **Result** (what happened, verified). This is the format going forward for
any real implementation step, not just a summary after the fact.

### Step 1 - git init, and why trunk-based branching over git-flow

**Before:** Every real codebase needs version control from the start, not bolted on later. Before
creating any code, decide the branching convention, since it shapes how we work from commit #1.
Git-flow (long-lived `develop`/`release` branches) exists to manage teams shipping multiple
releases in parallel - we're 2 people shipping one thing (the demo/report), so that machinery is
pure overhead. Going with **trunk-based**: `main` always working, short-lived `feat/`/`fix/`
branches merged in often.

**Ran:**
```bash
mkdir -p NorthMedFlow/docs
cd NorthMedFlow
git init -b main
```

**Changed:** created `NorthMedFlow/.git/` (empty repo, no commits yet), and documented the
convention in the root `README.md` under "Branching convention".

**Result:** `Initialized empty Git repository in .../NorthMedFlow/.git/`

### Step 2 - backend skeleton: what a venv is, and why

**Before:** Every Python project needs its own set of installed packages (libraries). Installing
packages "globally" means every project on the machine shares one set of versions - and different
projects often need different, sometimes incompatible, versions of the same package. A **venv**
is just a self-contained folder (`.venv/`) holding its own Python interpreter + package installs,
isolated from everything else and from other projects. `requirements.txt` pins exact versions so
anyone (me, Aditi, a grader) can recreate the identical environment later.

Mental model: venv is to Python packages what a separate folder per project is to files - keeps
things from colliding.

**Ran:**
```bash
mkdir -p backend/app/routers backend/app/models backend/app/tests
cd backend
python3 -m venv .venv
.venv/Scripts/python.exe -m pip install --upgrade pip
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

**Changed:** `backend/requirements.txt` (pinned versions):
```
fastapi==0.115.0
uvicorn[standard]==0.30.6
pydantic==2.9.2
pytest==8.3.3
httpx==0.27.2
```

### Step 3 - the FastAPI app itself

**Before:** FastAPI is a Python web framework: write a normal Python function, decorate it, and it
becomes reachable over HTTP. Three things it gives for free vs. writing raw HTTP handling by hand:
1. **Validation** - reads type hints/pydantic models and rejects malformed requests automatically.
2. **Auto-generated docs** at `/docs`, generated from the code itself (can't go stale).
3. **Async support**, built in for later (e.g. calling external weather APIs without blocking).

`uvicorn` is the actual server that *runs* a FastAPI app - FastAPI is just the framework, it needs
something to serve HTTP requests to it (an "ASGI server").

**Changed:** `backend/app/main.py` (the entire file):
```python
from fastapi import FastAPI

app = FastAPI(
    title="NorthMedFlow API",
    description="Decision-support API for prioritizing medical supply shipments "
    "to remote Northern communities.",
    version="0.1.0",
)


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok", "service": "northmedflow-backend"}
```
Plus empty `__init__.py` files in `app/`, `app/routers/`, `app/models/`, `app/tests/` - these mark
each folder as a Python *package* so files in them can `import` each other.

And a first test, `backend/app/tests/test_health.py`:
```python
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_check_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "northmedflow-backend"}
```
`TestClient` calls the API in-process (no real network/server needed) - fast, reliable for CI.

**Ran:**
```bash
.venv/Scripts/python.exe -m pytest -q
```

**Result:** `1 passed, 1 warning in 2.27s` (the one warning was a deprecation notice from inside
a library dependency, not our code - harmless).

### Step 4 - frontend skeleton: npm, Vite, and why Vite over CRA

**Before:** React components are written in JSX (HTML-looking syntax inside JS) - browsers can't
run JSX directly, it has to be *compiled* into plain JS first. **npm** (Node Package Manager) is
to JavaScript what pip is to Python: installs packages listed in `package.json` into
`node_modules/`. **Vite** is the tool that compiles JSX, both for local dev (instant hot-reload —
edit a file, see the change with no full page refresh) and for the final production build
(bundled/minified into `dist/`). Chose Vite over the older Create React App because CRA is
deprecated/unmaintained and has a much slower dev server; Vite is the current default for new
React projects.

**Ran:**
```bash
npm create vite@latest frontend -- --template react -y
cd frontend
npm install
npm run build
```

**Changed:** scaffolded `frontend/` (React + Vite starter - `src/App.jsx`, `src/main.jsx`,
`vite.config.js`, `package.json`, etc. - generated by the `create vite` tool, not hand-written).

**Result:**
```
✓ 20 modules transformed.
dist/index.html                   0.45 kB
dist/assets/index-CyBHeG3D.js   222.52 kB │ gzip: 69.26 kB
✓ built in 469ms
```

### Step 5 - commit everything

**Ran:**
```bash
git add -A
git commit -m "Scaffold backend (FastAPI) and frontend (React/Vite) skeletons"
```
(`.venv/` and `node_modules/` were excluded via `.gitignore` - never commit installed
packages/dependencies, only the source files needed to *recreate* them.)

---

## Week 1, Session 2 (2026-09-18) - swapping in Tailwind CSS

Vite and Tailwind are not alternatives - **Vite** is the build tool (compiles JSX → browser JS,
runs the dev server); **Tailwind** is a styling library (utility classes like `flex`, `p-4`,
`bg-blue-500` written directly in JSX instead of separate `.css` files). They're normally used
together, which is what this session does.

### Step 1 - install Tailwind + its Vite plugin

**Before:** Tailwind v4 wires into Vite via a dedicated plugin (`@tailwindcss/vite`) rather than
the old PostCSS-config setup earlier versions needed - much less config.

**Ran:**
```bash
cd frontend
npm install tailwindcss @tailwindcss/vite
```

**Changed:** added both packages to `frontend/package.json` dependencies.

**Result:** `added 17 packages ... found 0 vulnerabilities`

### Step 2 - register the plugin in `vite.config.js`

**Before:** need to tell Vite to actually run Tailwind's processing on every file - one plugin
entry, same place the React plugin is registered.

**Changed** `frontend/vite.config.js` - added an import and one array entry:
```diff
 import react from '@vitejs/plugin-react'
+import tailwindcss from '@tailwindcss/vite'
 import { defineConfig } from 'vite'

 export default defineConfig({
-  plugins: [react()],
+  plugins: [react(), tailwindcss()],
 })
```

### Step 3 - replace the CSS entry point

**Before:** Tailwind v4 needs exactly one import line in the main stylesheet to make every
utility class available anywhere in the app's JSX.

**Changed** `frontend/src/index.css` - replaced ~110 lines of Vite-starter boilerplate CSS
(demo page colors, layout for the spinning-logo page) with:
```css
@import "tailwindcss";
```

### Step 4 - clean up the Vite demo page

**Before:** `App.jsx`/`App.css` were still the Vite starter's demo content (spinning React/Vite
logos, a click counter) - not part of our project, and now visually broken since we removed the
CSS variables (`--accent`, `--border`, etc.) it depended on. Replacing with a minimal placeholder
that actually uses Tailwind classes, so the setup is provably working, not just installed.

**Changed** `frontend/src/App.jsx` (entire file, replacing the demo markup):
```jsx
function App() {
  return (
    <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center gap-2 text-slate-800">
      <h1 className="text-3xl font-semibold">NorthMedFlow</h1>
      <p className="text-slate-500">Frontend skeleton - Tailwind CSS is wired up.</p>
    </div>
  )
}

export default App
```
Class-by-class: `min-h-screen` = at least full viewport height; `flex flex-col items-center
justify-center` = center content both ways in a column; `bg-slate-50`/`text-slate-800`/
`text-slate-500` = background/text colors from Tailwind's built-in gray-blue scale; `gap-2` =
spacing between children; `text-3xl font-semibold` = heading size/weight.

**Ran:**
```bash
rm frontend/src/App.css     # no longer needed - no separate stylesheet, styles live in the JSX
npm run build
```

**Result:**
```
✓ 16 modules transformed.
dist/assets/index-BkBqZbu_.css    6.90 kB │ gzip:  2.10 kB
✓ built in 147ms
```
The 6.9 kB CSS file in the output is the real signal Tailwind worked - it's the generated
utility-class styles for exactly the classes used in `App.jsx`, not the old boilerplate.

---

## Week 1, Session 3 (2026-09-18) - running tests + a testing strategy doc

### What pytest actually does when I run it

**Before:** pytest is a *test runner* - it doesn't know about my tests until it scans for them.
It looks for files matching `test_*.py`/`*_test.py`, and inside those, functions named `test_*`.
No test needs registering by hand; naming it correctly is enough for pytest to find and run it.

**Ran** (from `backend/`, venv already set up):
```bash
.venv/Scripts/python.exe -m pytest -v
```

**Result:**
```
app/tests/test_health.py::test_health_check_returns_ok PASSED            [100%]
1 passed, 1 warning in 0.41s
```

Two equivalent ways to invoke it day to day: activate the venv once per terminal
(`.venv/Scripts/activate`, then just `pytest`), or call the venv's python directly
(`.venv/Scripts/python.exe -m pytest`) without activating - same result, the second just doesn't
need the activation step first.

### Setting up `docs/testing.md`

**Before:** the scrum plan has a testing task almost every week (unit tests, API tests, component
tests, integration tests), using different tools for backend vs frontend. Rather than that
knowledge living only inside individual test files, added one reference doc answering: what test
types exist, which tool/folder each uses, naming conventions, how to run them, and a table
logging every test file added and which week it maps to (so it doubles as progress-report
material later without re-reading the whole suite).

**Changed:** created `docs/testing.md` - see that file for the full content. Key conventions
recorded there:
- Test file naming mirrors the source file it covers (`test_<thing>.py`)
- Test function naming reads as a sentence: `test_<condition>_<expected outcome>`
- One test = one case; don't cram multiple edge cases into one function with several asserts
- Arrange–Act–Assert structure inside each test body

---

## Week 1, Session 4 (2026-09-18) - connecting the GitHub remote

**Before:** so far the repo only existed locally (`git init` back in Session 1) - nothing was
backed up off this machine, and Aditi had no way to see or pull the code. Connecting a **remote**
(GitHub's copy of the repo, conventionally named `origin`) fixes both: it's the shared source of
truth the whole team pushes to and pulls from.

**Ran:**
```bash
git remote add origin https://github.com/tomisiiiin/NorthMedFlow.git
git push -u origin main
```

`git remote add origin <url>` just records *where* the remote lives - doesn't transfer anything
yet. `git push -u origin main` is the actual upload; `-u` (short for `--set-upstream`) links the
local `main` branch to `origin/main`, so from now on a plain `git push`/`git pull` (no arguments)
knows where to go without repeating the remote/branch name every time.

**Result:**
```
branch 'main' set up to track 'origin/main'.
 * [new branch]      main -> main
```
No manual login prompt appeared - Windows' Git Credential Manager (installed alongside Git for
Windows) already had cached GitHub credentials from a prior login.

---

## Learning plan (from `NorthMedFlow_Timeline_and_Learning_Plan.pdf`)

- [ ] **This week - Python fundamentals + pandas basics.** Functions, loops, lists/dicts,
      reading/writing data with pandas. Resource: "Python for Everybody" (Dr. Chuck, free) or
      freeCodeCamp's Python course. Goal: functional, not expert.
- [ ] **Weeks 2–3 - Core ML concepts.** Kaggle's free "Intro to Machine Learning" and "Pandas"
      micro-courses. Vocabulary: training/test data, regression vs. classification, overfitting,
      evaluation metrics.
- [ ] **Weeks 4–6 - Just enough optimization.** Basic linear programming / greedy allocation.
      Google OR-Tools tutorials (knapsack, assignment problem examples are close to our use case).
- [ ] **Weeks 7–9 - Forecasting + classification, hands-on.** Kaggle "Time Series" micro-course +
      scikit-learn classification examples. Understand the 1–2 methods we actually use well
      enough to defend the choice.
- [ ] **Weeks 10–12 - Model evaluation + explaining results.** How to properly compare a model to
      a baseline; practice explaining results in plain language for the presentation.

## Glossary (fill in as terms come up - write my own explanation, not a copy-paste definition)

| Term | My explanation |
|---|---|
| venv | isolated folder of installed Python packages, per-project |
| FastAPI | Python framework that turns functions into HTTP endpoints + validates input |
| ASGI server (uvicorn) | the actual program that runs/serves a FastAPI app |
| Vite | tool that compiles JSX → browser JS, both for dev (hot reload) and production build |
| trunk-based development | `main` branch always working; short feature branches merged in often |
| Tailwind CSS | utility-class styling library (`flex`, `p-4`, ...) used directly in JSX, in place of separate `.css` files |

---

<!-- Add new dated sections above as we go through each week. -->
