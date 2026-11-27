---
name: animated-video
description: "Timeline-based motion design"
metadata:
  original-user-invocable: "true"
---

Before using this recipe, read the [parent skill](../../SKILL.md),
[runtime compatibility](../../references/runtime-compatibility.md), and
[stack selection and adaptation](../../references/stacks.md) unless already
loaded. Resolve bundled resources relative to the parent skill. Stack selection
has precedence in every target, including browser frameworks. Use the original
browser/host recipe only where its renderer, tooling and host assumptions match;
HTML, React, CSS, CDN and host-tool requirements are conditional. Keep the
medium-specific design and behavior guidance in the selected implementation.

# Animated video

## Stack selection

Use the selected stack's animation/rendering pipeline. A simple motion piece may
use its native animation tools; use a deterministic authored-time clock when
frame-accurate export, scrubbing, retiming or scene continuity requires it. Keep
scene data separate from rendering when that makes the work easier to tune, and
measure layout for movement that tracks an element. Preserve brand constraints
when the brief calls for them; otherwise choose a direction suited to the piece.
Add native tweak controls when requested; do not require React/Babel or a host
timeline in another stack. A video deliverable
requires an actual frame/audio render and export pipeline in the requested format.

## Original browser / host recipe

For the compatible browser/host path, author the motion piece as an HTML page.
Let the brief and destination determine aspect ratio, pacing and playback
controls. Smooth transitions, direct cuts and held frames are all valid. Use a
user or project palette when it fits the requested direction. When movement must
track a rendered element, measure its actual position in the target layout.

Use `animations_v3.jsx` when the compatible host's timeline editor, scene
retiming or video-export contract is part of the requested deliverable. It is
not a required animation library for other stacks or projects; use their existing
rendering pipeline or the smallest suitable implementation. Do not load multiple
starter versions together, and keep an existing project on its current version.

When using this starter, copy `animations_v3.jsx` with
`kind: "animations_v3.jsx"` and read its usage block. It provides a continuous
composition tree driven by authored time, plus `<CompositionStage>`,
`useComposition()` (`T`, `CUES`), `<Shot>`, `<Captions>`, easing and interpolation
helpers. Elements that cross scene boundaries remain in that tree and are keyed
to the authored clock.

AUTHORING CONTRACT (when using this starter): follow its usage block. Declare `window.OM_SCENES` and `window.OM_PLAYBACK` as minified JSON string literals in plain inline `<script>` tags in the main document, not a Babel script or sibling JSX file. Pass both unchanged to one `<CompositionStage>` wrapping the complete composition. Give each scene a short, accurate `desc`; the host timeline writes timing edits back into the scene list.

CUE-BASED TIMING (when using this starter):
1. Treat `OM_SCENES` as the piece's outline. Get `T` and `CUES` from `useComposition()` and key choreography to authored time, not wall-clock time.
2. Keep shared elements in the single tree across scene boundaries so their motion can straddle cues. Extract section helpers where they make the piece easier to understand or tune; avoid conditional mounting when it would interrupt continuity or asset readiness.
3. Share motion helpers where they make timing easier to tune; choose their
   number and scope from the piece. Use the starter's one-at-a-time `<Captions>`
   behavior when it fits the requested text treatment.

When using the starter's user-editable timeline, timing changes replay the same
authored section over its new duration; key choreography to `T` and `CUES` so it
retimes predictably. Use `<Shot from={CUES.X} to={CUES.Y}>` when an element should
hold readiness across a scene boundary. Match the first and last authored frames
when the brief calls for a seamless loop.

If the compatible host's motion editor is used, wire its visibility toggle through
the documented `motionEditor` tweak so hiding the editor does not change timing
or export. Other stacks should use their existing controls, if controls are part
of the requested experience.

With this starter, the stage renders inside <svg><foreignObject>. A black screenshot may be a capture artifact or a real rendering failure. Compare the live preview with another capture path or exported frame before diagnosing it; do not discard a black result without evidence.

WATCH the video before calling it done: stills at hand-picked timestamps hide exactly the boundary bugs (pops, mistimed motion) that make a piece feel disjointed. Build a filmstrip with ONE multi_screenshot call — in each step's code, seek by dispatching `new CustomEvent('data-om-seek-to-time-frame', {detail: {time: T, sync: true}})` on `document.querySelector('[data-om-exportable-video-with-duration-secs]')`, with T values straddling every scene boundary (boundary ±0.15s; boundaries are the running sums of your OM_SCENES durs) plus a mid-scene anchor or two (12-step cap per call — on long pieces spend the steps on boundaries). Two adjacent captures that don't visually match are a discontinuity to fix.

Extract reusable components when repetition or independent scene responsibilities
make them easier to tune. Keep one-off elements local when that is clearer.

Animation tips:
- For narrative pieces, find an arc that fits the brief; a direct demonstration or
  graphic sequence may need no characters or dramatic setup. When the user has
  delegated creative choices, make them. Ask only about a message or direction
  that remains materially ambiguous.
- Choose motion, cuts and stillness by the purpose of each scene. Use anticipation,
  easing, follow-through or exaggeration when they improve the action's meaning;
  do not add camera moves, zoom, grain or animated text just to demonstrate them.
- Give text and imagery enough time to be read or recognized at the intended
  playback size. If a pointer moves, keep its target understandable; follow or
  zoom only when that helps viewers and does not disrupt context. Use measured
  element positions or the host's supported references for accurate tracking.

For clarity when commenting, update the video root's data-screen-label attr with the current timestamp each second, so you can easily comment on a particular timestamp and know that the agent will be told exactly the timestamp.

To make content the user can export as a video (Share → Export → Video):

IF YOU ARE BUILDING ON AN ANIMATIONS STARTER (`animations_v3.jsx`, or `animations_v2.jsx` in an older project; the normal case): the stage component (`<CompositionStage>` / `<SceneStage>`) ALREADY SATISFIES THIS ENTIRE CONTRACT — it owns the exportable attribute, the seek listener, the svg/foreignObject wrapper, and font inlining (animations_v2 additionally provides a `<VideoSprite>` helper for looped <video> clips). Do NOT add `data-om-exportable-video-with-duration-secs` to any element yourself. Adding it to a wrapper ABOVE the stage creates two nested exportable roots, and the export and timeline transport bind to the wrong (outer) one — playback control and export silently break.

Only for a page built WITHOUT the starter, implement the contract yourself:

- Put `data-om-exportable-video-with-duration-secs="<N>"` on the ONE root element you want exported (N ≤ 300; longer is clamped). Exactly one element in the document may carry this attribute — never nest it.
- That element MUST listen for the custom event `data-om-seek-to-time-frame` (`detail: {time, frame}`): on receipt, pause playback and synchronously render that exact timestamp so every visible child is at that point.
- Nested `<video>` elements that should contribute audio must carry `data-om-exportable-video-play-start`, `data-om-exportable-video-play-end` (seconds into the source), and optionally `data-om-exportable-video-play-speed`; they loop within [start,end] at that speed and their audio is mixed into the export. Keep their visual frame in sync with the timeline yourself (set `video.currentTime` from the seek event / your clock).
- For best results, make the root an `<svg><foreignObject>` wrapper and inline your @font-face rules into it once — the exporter then serializes the svg directly per frame (fast, pixel-perfect). A plain div works too, just slower (full-page snapshot per frame).

A page carrying this contract also gets a live timeline under the preview — the host scrubs and plays it by dispatching the same seek event, so treat every seek as pause-and-hold (don't resume your own clock until seeks stop arriving).
