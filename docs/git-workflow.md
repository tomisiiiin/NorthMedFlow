# Git Workflow

How we use git/GitHub day to day. Written so either of us can hand this to the other (or to a
future collaborator) without re-explaining it from scratch.

## The mental model

Git is **distributed** - each of us has a full copy of the repo (all history) on our own machine.
GitHub (`origin`) is just the shared copy everyone syncs with. Nothing updates automatically:
you `push` your commits up, and `pull` other people's commits down, both on purpose.

## One-time setup (new collaborator)

1. Repo owner adds you: GitHub repo → Settings → Collaborators → Add people (needs your GitHub
   username or the email your GitHub account uses). You'll get an email invite - accept it.
2. Clone the repo (downloads everything, one time):
   ```bash
   git clone https://github.com/tomisiiiin/NorthMedFlow.git
   cd NorthMedFlow
   ```
3. Set up each half's local environment - see `backend/README.md` and `frontend/README.md`.

## Branching convention (see also root `README.md`)

Trunk-based: `main` is always working, never commit to it directly. One short-lived branch per
task, named `feat/<short-name>` / `fix/<short-name>` / `chore/<short-name>`.

## Day-to-day loop

1. **Start from the latest `main`:**
   ```bash
   git checkout main
   git pull
   ```
2. **Create a branch for your task:**
   ```bash
   git checkout -b feat/db-schema
   ```
3. **Do the work** - edit/add files.
4. **Stage + commit** (saves a snapshot locally - nothing leaves your machine yet):
   ```bash
   git add -A
   git commit -m "Add DB schema for communities and inventory"
   ```
   Fine to repeat steps 3–4 several times with small commits as you go, rather than one giant
   commit at the end.
5. **Push the branch** (first push from a new branch needs `-u` to link it to the remote):
   ```bash
   git push -u origin feat/db-schema
   ```
6. **Open a Pull Request** on github.com - a "Compare & pull request" button appears right after
   a push like that. Base: `main` ← Compare: `feat/db-schema`. Shows a diff of exactly what
   changed. Write the description using this template (Aditi's convention, adopted from PR #2):

   ```markdown
   ## What this includes
   - Bullet list of what actually changed / was added

   ## Validation
   - How you checked it works (tests run, manual check, output verified, etc.)
   ```

   Also add labels - one **type** label, plus **area** label(s) if the PR touches specific parts
   of the codebase:

   - Type (GitHub's default set): `bug` (fixes something broken), `enhancement` (new feature/
     capability), or `documentation` (doc-only changes).
   - Area (custom, matching the project's actual structure): `backend`, `frontend`, `database`,
     `ml`. Skip area labels entirely for cross-cutting/process changes (e.g. a build-log update).

   A PR can have more than one of either - e.g. a PR adding a new backend feature that also
   touches the database gets `enhancement` + `backend` + `database`.

7. **Quick review** - one of us reads through it, comments if needed (2-person team, no formal
   process). Then **squash merge** on GitHub - lands on `main` as one clean commit. **Don't
   delete the branch after merging** - we keep merged branches around so the full set of
   work/branches stays visible and traceable, rather than only living in `main`'s commit log.
8. **Get the merged changes onto your own machine** (merging on GitHub does *not* update your
   local copy automatically):
   ```bash
   git checkout main
   git pull
   ```

## Useful commands along the way

| Command | What it does |
|---|---|
| `git status` | what's changed / staged, right now |
| `git diff` | line-by-line view of unstaged changes |
| `git log --oneline` | short commit history |
| `git fetch` | downloads remote changes but doesn't merge them into your files (safe to run anytime) |
| `git pull` | `fetch` + merge in one step - what actually updates your files |

## Conflicts

If two people edit the *same lines* of the *same file* in separate branches, git can't decide
whose version wins - it marks a `CONFLICT` and leaves both versions in the file for you to
manually resolve, then `git add` the resolved file and commit. Rare for us given the ownership
split (frontend vs. DB) - most likely to happen on shared files like this repo's `README.md`.
If it happens: don't panic, read the conflict markers (`<<<<<<<` / `=======` / `>>>>>>>`), pick/
merge the right content, delete the markers, `git add`, commit.
