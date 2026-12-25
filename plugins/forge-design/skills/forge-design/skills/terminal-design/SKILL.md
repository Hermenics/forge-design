---
name: terminal-design
description: Design and implement expressive CLI output, terminal interfaces, ASCII or Unicode artwork, and interactive terminal animations in the existing stack.
---

# Terminal design

Treat the terminal as an artistic medium with a cell grid and real input events.
Read the parent [Forge Design](../../SKILL.md), [stack guide](../../references/stacks.md)
and [runtime guide](../../references/runtime-compatibility.md). This route replaces
browser Hi-fi/Frontend discovery for terminal work; do not require HTML starters.
For a working terminal application, begin with [CLI Frontend](../cli-frontend/SKILL.md)
and use this recipe for the visual medium.

## Choose and construct

1. Inspect the current renderer, theme, commands and input handling. Separate
   line-oriented CLI output, inline interaction and fullscreen TUI. Preserve the
   requested medium and existing framework. Discover actual color, Unicode,
   mouse and screen-size capabilities; a TTY alone does not prove all of them.
2. Identify the focal subject and desired feeling. For creative work, sketch
   materially different ideas (silhouette, mechanical motion, playful character)
   when useful, then choose by recognizability, fit and interaction. Do not turn
   every ordinary command into an animated dashboard.
3. Read [art and composition](references/art.md) for drawing or layout,
   [color](references/color.md) for themes and semantic states, and
   [motion](references/motion.md) for interactive animation. Read only needed parts.
   For original expressive artwork, also read [art studio](references/studio.md)
   for construction, compact redraws and evidence-based visual critique.
   For fine Braille drawing, volumetric forms, lighting or continuous contour
   morphs, read [surface graphics](references/surface-graphics.md). Match the
   requested sophistication; a coarse ASCII demo is not a substitute for a
   detailed Unicode surface when that is the brief.
4. Implement real behavior in the existing renderer. Measure display cells,
   handle resize and preserve focus. Use keyboard equivalents for mouse actions.
   Keep machine-readable stdout clean; route diagnostics appropriately. In pipes
   and unsupported terminals, provide useful linear output without cursor escapes.
5. Validate the original trigger, narrow layout, no-color mode, interrupted exit
   and fallback. For art, inspect the rendered silhouette in the actual font;
   source text and a PTY transcript cannot establish visual quality. Report the
   executed checks separately from aesthetic judgments and unavailable checks.

## Runtime invariants

Reuse the framework's width, event, clipping and cleanup facilities. String length
is not display width; ANSI sequences occupy no cells and Unicode sequences may
occupy zero, one or several cells. Sanitize untrusted content before it reaches
terminal control sequences. Do not invent a generic parser for a renderer that
already has one. Never split a grapheme or escape sequence while truncating.

Segmentation alone does not measure cells. For example, JavaScript's
`Intl.Segmenter` finds grapheme boundaries. Pair it with the active renderer's
cell-width function, then check actual fit with combining marks, wide glyphs
and the fallback font. In a small animated view, reserve a row for essential
keys before laying out the art. A compact still that fits a requested grid
should also have a working live variant in that same grid. Fit the legend
inside the height budget by reducing decorative rows or overlaying a short
hint in unused space. Preserve the subject and its motion.

Drive a real resize to the smallest requested columns and rows together.
Sample two or more distinct animation phases there. Check the subject, moving
part and essential keys after each resize. Go below the supported minimum,
show a useful size hint if it fits, then expand again. Clear stale cells
when the geometry changes. Check that animation and input resume.

Keep log writes and redraws under one rendering owner. Restore any modes changed
by the feature (cursor, mouse reporting, raw mode, alternate screen) on normal
exit, errors and catchable interrupts. Do not promise cleanup after SIGKILL.
Stop timers and listeners; idle artwork should not repaint continuously.

Deliver actual terminal files and integration, not a browser imitation. A design
brief should specify grid size, glyph vocabulary, palette roles, focal hierarchy,
interaction states, fallbacks and verification. A requested animation must include
its transition logic, not just static keyframes or prose.
