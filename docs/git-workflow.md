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

### Worked example: PR #18 (2026-11-06)

First real conflict on this repo, so documenting the actual diagnosis process, not just the
abstract version above.

**What GitHub showed:** PR #18 (`SCRUM-34-...`) marked `CONFLICTING` against `main`, with no
detail on *why* beyond "this branch has conflicts that must be resolved."

**Why it happened, even though Aditi had already pulled `main` locally:** pulling updates your
local `main` branch, not your feature branch. A feature branch stays frozen at whatever commit it
was created from until you specifically `git merge main` (or rebase) *into* it. Aditi's branch was
created before PR #17 (admin auth) merged, and never got `main` merged back into it afterward - so
from GitHub's point of view, her branch and the current `main` both independently added new lines
in the exact same spot of `backend/requirements.txt` (PR #17 added `bcrypt`/`PyJWT`, PR #18 added
`pandas`/`scikit-learn`/`xgboost`), and git can't guess the order you want them combined in.

**How to actually find out what's conflicting, without guessing from the GitHub UI alone:**
```bash
git fetch origin
git checkout -b _scratch-merge-test origin/main
git merge origin/<their-branch-name> --no-commit --no-ff
```
This does a real merge attempt on a disposable branch - safe, nothing real gets touched. It either
completes cleanly (abort/delete the scratch branch, nothing to do) or shows the actual `CONFLICT`
markers in the actual files, which is far more specific than GitHub's one-word status. Clean up
after with `git merge --abort` (if mid-conflict) then `git checkout <your real branch>` and
`git branch -D _scratch-merge-test`.

**Also worth doing:** `git diff --name-status origin/main origin/<their-branch>` lists every file
that actually differs - useful for sanity-checking a PR description against what it really
contains, not just for finding conflicts. In this case it confirmed the conflict was isolated to
one file, and that some files listed as "deleted" in the diff weren't real deletions - they just
never existed yet on the older branch (git's merge handles that correctly on its own, no action
needed for those).

**Resolution:** `backend/requirements.txt` - both additions are independent and compatible (two
different features' dependencies, not competing edits), so "accept both changes" is correct here.
Not every conflict is this simple; this one happened to be, because both sides only *added* lines
rather than editing the same existing line differently.

**Lesson for next time:** a long-lived branch should periodically merge (or rebase onto) `main`
while it's being worked on, not just once at the very end - keeps conflicts small and frequent
instead of large and surprising right before merging.
