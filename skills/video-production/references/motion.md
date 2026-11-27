# Motion and visual direction

## One system, many compositions

Choose typography, spacing, palette, contrast, material and motion to fit the piece and destination. Establish a readable text hierarchy; related scenes may share a voice while still changing treatment when the story calls for it. Keep backgrounds from obscuring the story. Build safe areas from the actual destination's UI; when unknown, use conservative margins and document that assumption. Review vertical captions above likely player controls and away from faces.

Set a clear hierarchy for the message and viewing size. A dominant subject with a supporting cue can work; a balanced ensemble or deliberately dense composition may suit another piece. Keep real screenshots readable and frame them around the demonstrated action. Animate a process, relationship, transformation or reveal when motion helps explain it; a decorative icon moving beside narration is not automatically informative.

## Motion grammar

Define entrance, travel, settle, hold, and exit separately. Move quickly when the viewer already understands the destination; allow enough hold for new information. A reveal has more value if preceding movement directs attention to it. Use eased movement, deliberate acceleration, and small overshoot where the material permits it. Luxury/product work can be calm; not every object needs bounce.

Motivate transitions through a shared shape, color, direction, camera movement, or action. Plain cuts are valid for pace and editorial clarity. Avoid using a complex wipe merely because it is available. Keep motion blur attached to actual movement; legible static text should remain sharp.

## Deterministic animation

Anchor speech-driven scene events to stable word IDs in the corrected output
transcript. Resolve those anchors into output frames only after picture/audio
edits are settled. Use a clear policy such as `round(seconds * fps)` and clamp
events to `[0, total_frames)`. Preserve word IDs through captions and retiming;
adding a word should not silently repoint an animation to a different word index.
For the caption helper's output, identify each occurrence by `(clip, source, id)`;
the same original word may appear more than once in an intentionally repeated cut.
Textless films can anchor to named beats instead. Do not bind to the original
recording's timestamps after cutting it.

Derive charts, counters and waveforms from supplied/verified data. Time the
counter's final value, reveal or emphasis to its corresponding spoken concept;
background rhythm may follow music. Use an actual audio envelope for a waveform
claimed to represent the speaker. A decorative waveform must not pretend to be
a measurement. A deliberate freeze applies to every intended layer; compare two
decoded frames in that hold if exact freezing is part of the brief.

Write a scene update that derives all visible state from `t`: position, rotation, opacity, scale, camera, particles, character pose, and text. Reset or compute all state on every call. Precompute seeded random values. Capture the same timestamp twice and compare decoded pixels. Seek directly to a late timestamp, then back to an early one, and confirm they match independent renders.

Use real media time for videos and explicit frame selection for textures. Wait for decode and asset readiness. CSS animations driven by the browser clock, requestAnimationFrame loops, ambient random calls, and browser audio playback can look fine in preview yet export incorrectly.

## HyperFrames

Use the installed framework skill and version-specific docs for its seekable timeline, timed clips, video/audio handling, and renderer checks. Register the required timelines and preload dependencies. Keep audio routes explicit. Do not use a web-app framework unless the production route actually supports it. Inspect the exported MP4; the browser preview alone cannot verify capture.

## Remotion

Drive visuals from current frame and fps using the installed version's APIs. Sequence offsets and clip trims must match the edit map. Use deterministic randomness and wait for asynchronous assets through supported render-blocking primitives. Avoid mixing multiple package versions. Test a still at a hard frame, a short chunk, and the complete export.

## Compositing

Match crop, transform, matte, and timing for elements derived from the same person. A head cutout and the underlying video must use the same source frame or they will tear during movement. Test boundary frames and fast gestures, not only a pleasant still. Give depth cues a physical logic: consistent shadows/light, restrained parallax, and intentional focus. Simplify when the composite cannot survive motion.
