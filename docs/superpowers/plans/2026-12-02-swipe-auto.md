# Swipe Auto

## Design

Extend the approved Overlay Auto behavior to Swipe with an unchecked **Auto**
checkbox to the right of its slider percentage. Traverse the full range in
500 ms per direction, starting from the current position. Update the split,
complementary clips, thumb and percentage in place; keep the loaded images.
Manual input, switching modes/results, Components, missing graphics and a hidden
document stop the animation and uncheck Auto. Switching between Overlay and
Swipe does not start the other mode's animation automatically.

Use the existing timestamp-based animation loop with a blend/swipe parameter
and track its active mode, instead of duplicating timing and cleanup logic.
Keep the existing Overlay behavior and PCB opacity unchanged.

## Implementation and verification

- [x] Extend `tests/overlay_auto.test.cjs` to cover Swipe timing, clips/divider,
  image identity, PCB opacity, manual input, visibility, missing graphics and
  switching between both animated modes. Confirm missing-handler failure.
- [x] Generalize the existing animation controller in `frontend/src/app.ts`;
  add the checkbox in `frontend/index.html` using the existing styling.
- [x] Run focused tests; update `AGENTS.md` and `KiCadDiffView.md` usage text.
- [x] Run full frontend tests, TypeScript, offline build and diff checks; review.

All frontend tests, strict TypeScript 6.0.3, the offline Babel build and whitespace
checks passed. Read-only review found no issues. No commit was created.
