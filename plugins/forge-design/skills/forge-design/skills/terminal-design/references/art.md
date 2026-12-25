# Art and attention in a cell grid

These are design heuristics to test with the actual audience and terminal, not
universal psychological laws. Start with one focal subject. Contrast, isolation,
density and movement can compete for attention; reserve the strongest treatment
for the current action or requested artwork. Make background chrome quieter.
Do not assume a hue causes an emotion in every culture or user.

## Draw like an artist

Choose a bounding box in columns × rows and draw the silhouette first, without
color. A terminal cell is usually taller than it is wide: inspect font proportions
before drawing circles or rotating forms. Use negative space to separate limbs,
interior holes and overlapping strokes. Keep distinctive features at small sizes.
Use a consistent stroke vocabulary: / \ | _ for contours, . : + # for increasing
texture. Density is an artistic ramp, not a calibrated brightness scale across fonts.

Example original mascot, 11 columns × 5 rows; recognizable eyes and open space:

```text
   /\_/\
  ( o.o )
   > ^ <
  /|   |\
 (_|___|_)
```

Build a larger version only if it adds a readable feature. Compare silhouette,
expression and whitespace at the intended size; do not merely pad the small one.
For shaded art, sketch broad masses before texture. For typography, use a short
wordmark or monogram when a large banner would push the actual task offscreen.

ASCII is a deliberate style and robust fallback. Unicode box drawing can make
panels clean; block characters provide pixel-like masses and Braille provides
fine marks. Neither guarantees correct width or font support. Do not mix stroke
weights randomly. Avoid emoji as precision geometry. If rasterizing artwork,
preserve aspect ratio using measured cell proportions, sample luminance, map to
an inspected density ramp, then refine contours manually. A faithful brand asset
and a stylized terminal interpretation are different deliverables: label the latter.

## Compose interfaces

Group related content through alignment and proximity before drawing borders.
Use a stable left edge, consistent label/value alignment and a visible focus
marker such as >. Whitespace can replace a box. Show the next available action
near the relevant content. Keep errors adjacent to the failed operation with a
concrete recovery action. Distinguish focus from selection, and disabled from empty.

At 80 columns, a compact split view may fit; at 40, stack sections or show only
the active pane. These are example breakpoints, not fixed requirements. Measure
the project's content. Do not crop essential instructions to keep decoration.
For an art installation or explicit creative animation, the artwork can be the
main subject; operational minimalism must not erase the user's creative brief.

## Review the drawing

Before choosing decoration, establish a cell budget: viewport minus essential
headings, controls and status, then allocate the remaining space to the subject.
For line output, preserve intentional reading order and ordinary scroll behavior;
for fullscreen output, keep essential actions reachable when the budget shrinks.
Do not shrink every glyph uniformly: simplify contours, stack groups or reduce
secondary detail while preserving the distinctive feature and negative space.

Review by scale: large occupied masses and holes first, then edges and alignment,
then texture and individual glyphs. Unintended tangencies can join separate forms;
one empty cell may restore the intended separation. A mathematically centered
shape can feel off-center because its mass is asymmetric; adjust optically only
after checking the actual frame, not by adding unexplained offsets.

Choose texture by its job. Dense marks can describe a surface, lighter marks can
describe an edge or atmosphere, and empty cells can establish a cutout. Random
glyph substitution is not material shading. Inspect a real specimen of the
chosen ramp in the target font; punctuation, blocks and Braille have different
stroke weights and cannot be treated as interchangeable pixels.

Inspect at normal zoom and without color. Is the subject identifiable? Is the
focal point where intended? Do contours collapse or characters collide? Compare
at least a compact and intended-size rendition when width matters. Screen-reader
or linear mode needs a textual description and equivalent controls, not repeated
animation frames announced as content. Record visual review as subjective evidence.

Technical grounding: [Unicode East Asian Width](https://www.unicode.org/reports/tr11/)
is useful width background, not a complete terminal layout algorithm. Use the
renderer’s tested display-width implementation and inspect the target font.
CLI output conventions: [CLI Guidelines](https://clig.dev/) concern command-line
programs; their scope does not establish fullscreen TUI behavior.
