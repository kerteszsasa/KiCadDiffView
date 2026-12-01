# Overlay Auto

Add an unchecked checkbox labelled **Auto** to the right of the Overlay blend
slider and percentage, using the existing checkbox styling. Keep it within the
Overlay-only controls, with a tooltip explaining 500 ms per direction.

When enabled, animate the slider continuously between 0 and 100 at constant
speed: 500 ms for a full one-way traversal, 1000 ms per round trip. Begin at the
current slider position toward New; reverse at each endpoint. Keep the thumb,
percentage and displayed blend synchronized. Use elapsed animation timestamps
rather than counting frames so timing does not depend on refresh rate.

Use requestAnimationFrame and update existing image opacities in place, keeping
PCB layer opacity unchanged. Rebuilding the viewer on every tick would reload
images and disrupt pointer gestures. The same in-place update handles manual
blend changes. Checking Auto twice must not create concurrent loops.

Unchecking Auto or manually moving the slider stops the animation at its current
position. Leaving Overlay, opening Components or another result, losing the
current graphic, or hiding the browser document also stops and unchecks Auto.
It is a transient control and is not saved across page loads.

Verify with deterministic frame timestamps: endpoints, full cycle, intermediate
start, delayed frames, checkbox stop, manual override, lifecycle cleanup, and
schematic/PCB image opacity. Assert image nodes remain identical during updates.
Run the full frontend tests, TypeScript check, offline build and diff check.
