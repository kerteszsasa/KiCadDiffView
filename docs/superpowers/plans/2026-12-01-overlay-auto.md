# Overlay Auto Implementation Plan

**Goal:** Add the requested Auto checkbox with a 500 ms one-way blend animation.
**Architecture:** Keep existing SVG nodes, update their opacity, and drive the
existing slider from one cancellable animation-frame loop.
**Tech stack:** Existing TypeScript DOM UI, CSS, Node/Babel VM tests.
**Constraints:** English UI, no dependencies, no backend changes, preserve
existing working tree comparison changes in this checkout.

- [x] Add `tests/overlay_auto.test.cjs` with a fake DOM and controllable animation
  timestamps, exercising the real UI event handlers and rendered image nodes.
  Run `node tests/overlay_auto.test.cjs` and observe missing-feature failure.
- [x] Add `blend-auto` in `frontend/index.html`; constrain `.range-control` range
  width rules to range inputs so the checkbox retains its normal width.
- [x] In `frontend/src/app.ts`, mark before/after overlay images, share in-place
  opacity updates between manual/automatic blending, and add elapsed-time
  animation plus cancellation on view/result/manual/visibility changes.
- [x] Include the new test in `tests/frontend.test.cjs`, update usage in
  `AGENTS.md` and `KiCadDiffView.md`, then run frontend tests, strict TypeScript,
  build and `git diff --check`. Review the feature's final diff.

## Verification

The focused test first failed because the Auto change handler was absent.
It now passes, as do the full frontend suite, strict TypeScript 6.0.3, the
offline Babel build and diff whitespace check. Read-only code review found no
important issues. Image identity assertions verify that blending updates the
existing SVG images instead of rebuilding the viewer. No backend changes were
needed for this feature, and the earlier working tree changes remain intact.
