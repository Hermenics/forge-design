# Interactive motion and transformations

## Creative construction

Start with a narrative verb: unfold, orbit, assemble, breathe, spin or dissolve.
Tie movement to the artwork or operation. An original mechanism is more memorable
than applying the same spinner everywhere. Sketch key poses and their negative
space before writing animation code. If the brief names real logos, use provided
assets or clearly labeled stylizations; do not claim a stylized glyph is official.

For the requested clickable-logo example, design this storyboard:

| State | Visual and behavior |
| --- | --- |
| Idle | first logo, visible focus marker and “Enter: animate” |
| Spin | choose 2D graphic turn or actual 3D volume; fixed center |
| Morph B | corresponding contour points move into second logo |
| Hold B | recognizable second logo remains briefly |
| Morph C | contours move into third logo |
| Done | third logo; “Enter: replay”, Esc returns to idle |

Click inside the visible logo bounds starts the same action as Enter/Space when
focused. Implement mouse events only through a supported reporting/input API;
a terminal glyph has no DOM click handler. During playback, activation should
follow an explicit policy, e.g. ignore repeated starts. Pause preserves authored
time; resume continues it. Cancel resets predictably. Resize recomputes layout
and hit bounds without spawning another animation.

## Methods to choose between

For small marks, author fixed-size keyframes: easiest to control recognizability.
For related contours, resample corresponding paths and interpolate positions;
keep correspondence stable or the shape will tangle. For unrelated logos, use
an intentional bridge (fold into a seed, then unfold) instead of a noisy random
crossfade. For a geometric spin, rotate coordinates around the center, compensate
for cell aspect ratio and rasterize into a fixed buffer. Glyph substitution alone
can suggest turning but is not an actual geometric rotation: label the technique.

Use normalized time t in [0,1] and a simple ease such as t*t*(3-2*t).
Choose durations from the composition; examples might start at 300–600 ms per
transition with a longer recognition hold. These are tuning seeds, not proven
perceptual thresholds. Do not delay command results to complete decoration.

## Rendering and accessibility

Use a monotonic elapsed-time clock rather than counting timer ticks. Render
only changed cells or a bounded region through the existing renderer; avoid a
whole-screen clear every frame. Start around 12–20 fps for cell animation, then
measure responsiveness and CPU before raising it. Skip obsolete frames when
late; do not let a queue prolong playback. Stop at rest and on teardown.

Offer a static/reduced-motion path with the same states and controls. No flashing
or rapid full-screen luminance changes. Decorative motion should be initiated
or readily stopped; it must not steal focus from the command being typed.
Do not infer an OS reduced-motion preference unless the framework exposes it.

Check: trigger → each recognizable mark → completion → replay; repeated input;
pause/resume; cancel; resize during morph; exit during playback; unsupported mouse;
no-color and static mode. Visual review must assess both silhouette and timing.
A PTY test can prove control flow and cleanup, not whether the animation looks good.

Compare full cell state (glyph, foreground, background, attributes), including
spaces that erase vacated content and style-only changes. Resize invalidates the
previous region as well as the new one. Test large → narrow → empty poses and a
stationary glyph whose shading changes. Reuse the renderer's buffer/diff facility.

Keep accessibility modes distinct: static mode switches between authored poses;
reduced motion simplifies or removes spatial motion; linear mode emits useful
text and discrete state changes without cursor redraw or frame announcements.
Reuse documented existing controls or provide explicit mode selection when the
brief needs it. Adapt the key legend to actions actually available in that mode.

For volume and material rather than a planar turn, use
[surface graphics](surface-graphics.md): thickness, normals, projection and depth
are required to claim a 3D effect. Do not describe compressed 2D poses as 3D.
For path morphs, align orientation and sample by arc length within corresponding
components; match meaningful anchors and holes before interpolating. If components
or topology differ, choose a bridge or a field representation deliberately.
For closed paths, align cyclic start indices as well as orientation. Use anchors
or minimize sample displacement over cyclic shifts; two identical contours with
different start points should remain identical at the midpoint, not collapse.
For a periodic animation, check position, silhouette, lighting and velocity at
the wrap boundary. A replayable one-shot sequence need not be a seamless loop;
label and implement the intended behavior explicitly.

Sources: [xterm input/control reference](https://invisible-island.net/xterm/ctlseqs/ctlseqs.html)
and [W3C interaction-animation guidance](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html).
