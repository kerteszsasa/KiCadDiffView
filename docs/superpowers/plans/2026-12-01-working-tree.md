# Working Tree Comparisons Implementation Plan

> Execute inline with the executing-plans skill, using test-driven-development
> and verification-before-completion for each task.

**Goal:** Compare a local saved working tree, including untracked files, with
any selectable commit without changing the source repository.

**Architecture:** Capture source files before queueing, hash the immutable
capture for result identity, and reuse existing rendering/component processing.
Expose WORKTREE separately from paginated commits and persist its provenance.

**Tech stack:** Python standard library, existing Git CLI, TypeScript DOM UI.

## Constraints

- English UI; no new dependencies; read-only source access.
- All captures, work files and exports stay below data.
- Tracked plus non-ignored untracked on-disk files; no index-only revision.
- Existing commit comparisons and public repository workflows remain compatible.

## Tasks

- [x] 1. Repository snapshot and discovery
  - Add tests in `tests/test_working_tree.py` using real temporary Git repos.
    Assert disk contents override index, deletions stay absent, new files are
    copied and ignored files/Git metadata are absent; compare source/index bytes.
    Assert the digest changes with content and remains stable otherwise.
    Assert external symlinks, parent symlinks and special files cannot be read.
    Assert local API discovery returns WORKTREE separately from commit pages.
  - Run `python3 -B -m unittest discover -s tests -p test_working_tree.py -v`
    and observe missing-feature failures.
  - Add `app/working_tree.py` with `capture_working_tree(repo, destination, git)`
    returning the digest of copied files. Add repository wrapper and local-only
    revision metadata/project discovery in `app/repositories.py`/`app/engine.py`.
  - Rerun focused tests until they pass.

- [x] 2. Queue integration and persistence
  - Add engine tests with a blocked worker, capture WORKTREE, edit the source,
    release worker and verify the exporter receives the captured version.
    Verify content-based reuse, saved provenance, both sides and failure cleanup.
    Verify managed public repos reject WORKTREE requests.
  - Observe failing tests, then integrate temporary captures and hashed job
    identity into `Application._create`; retain snapshot through worker startup.
    Build working tree revision details from persisted job metadata.
  - Rerun working tree, engine and remote engine tests.

- [x] 3. UI and documentation
  - Add DOM tests in `tests/working_tree_frontend.test.cjs` for a pinned row,
    Old/New selection and WORKTREE payloads; append commit pages without
    duplicating the pinned row. Verify search keeps it visible and remote
    responses clear it. Check readable saved-result/history labels.
  - Observe failing UI tests, then update `frontend/src/app.ts` and
    `frontend/index.html`. Keep commits separate from working tree metadata.
  - Update `README.md`, `AGENTS.md` and `KiCadDiffView.md` with saved-working-tree
    usage, untracked/ignored semantics and the Docker rebuild requirement.
  - Run all Python tests, frontend build, frontend tests, TypeScript checks and
    `git diff --check`. Inspect the final diff against the design.

## Verification record

- 20 focused working tree backend tests pass, including source/index integrity,
  queued capture, untracked hierarchical sheets, ignored/tracked behavior,
  submodules, concurrent edits, symlinks, and directory-to-file replacements.
- Frontend tests, strict TypeScript 6.0.3 and offline Babel build pass.
- Existing real-project integration checks pass for both reference projects.
- Fresh real KiCad export from a disposable repository successfully compares
  HEAD to WORKTREE with a new unstaged PCB, exporting its 24 layers. Checksums
  confirm all source files and Git metadata remain unchanged.
- Read-only code review found one minor directory replacement issue; its
  regression test failed before the fix and passes afterward. Follow-up review
  confirmed the issue resolved, with no remaining findings.
- Changes remain in the requested workspace for review; no commit or push.
