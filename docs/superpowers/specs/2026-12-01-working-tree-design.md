# Working tree comparisons

Approved behavior: the local, on-disk working tree is selectable beside Git
commits, including staged and unstaged edits, deletions, and untracked files
that Git does not ignore. KiCad files must be saved before generating a diff.

## Interface

Pin `Working tree (uncommitted changes)` above local repository history, with
Old and New selectors. Use the reserved revision value `WORKTREE`. Search and
pagination affect commits only. Imported public repositories retain their
commit-only interface. Local project discovery also includes untracked,
non-ignored `.kicad_pro` files. Keep English UI text.

## Capture and processing

Before enqueueing a comparison, capture the working tree into a temporary
directory below data. Enumerate tracked and non-ignored untracked paths using
read-only Git commands; read actual file contents rather than the index.
Omit missing files, Git metadata and submodule directories. Preserve safe
internal symlinks without reading through them; reject paths escaping the repo,
symlinked parent directories and special files. Detect files changing while
being copied and report an English retry message. No source or index writes.

Hash copied paths, executable bits, link targets and contents. Include this
digest and the captured HEAD SHA in comparison identity, excluding capture
time, so identical snapshots reuse results and later edits get fresh results.
Move the captured directory under `data/work/<id>/working-tree` before submitting
the worker. Either comparison side may point to this immutable directory.
Normal commit archive/export/component code remains in use for other sides.
Both WORKTREE sides use the same capture. Store digest, parent SHA and capture
time with the job and result. Result tooltips display these details; history
uses a readable working-tree label. Existing commit comparisons remain valid.

## Lifecycle and verification

Temporary captures are removed on failure or cache reuse. Successful processing
removes work files as before; failed captures/exports are deletable through the
existing comparison lifecycle. Retrying an error with WORKTREE captures the
current saved files again. Saved results never read live working tree content.

Test actual Git repositories for staged/unstaged/untracked/deleted/ignored
files, safe paths and symlinks, source and index immutability, content-sensitive
reuse, capture before queue execution, saved metadata, both sides, untracked
projects, and remote exclusion. Test browser rendering, selection, pagination,
labels and request payloads. Run the existing backend/frontend/build/type checks.
