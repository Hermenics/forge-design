# Terminal art studio: construction and critique

Read this for original artwork or expressive motion. More instructions do not
guarantee artistry: build alternatives, inspect the actual rendition and revise
specific defects. A passing program can still be a weak drawing.

## Establish a visual thesis

State the subject, its distinctive feature and the intended visual gesture in
one sentence. For example: a tiny insect carries one bright point into a night
sky; the point becomes the center of a flower. This gives a transformation an
identity rather than merely switching between arbitrary icons.

Choose a vocabulary suited to the brief:

| Direction | Construction | What to inspect |
| --- | --- | --- |
| Delicate line art | Sparse contours, open interiors, restrained punctuation | Are gaps intentional or broken outlines? |
| Graphic silhouette | Dense masses, large internal holes, few details | Is the subject recognizable without its label? |
| Mechanical / schematic | Repeated stroke weights, joints, precise alignments | Does ornament compete with controls? |
| Playful character | Exaggerated distinctive features and expressive poses | Do the features survive compact size? |
| Atmospheric field | Uneven density, isolated focal marks, quiet surroundings | Is there a readable focal subject rather than random noise? |

These are starting directions, not a mandatory style menu. Use the user's
reference or brand when provided. For explorations, change composition or
construction mechanism, not just the color of the same picture.

## Construct at the final size

1. Mark the occupied bounding box and protected negative spaces.
2. Draw the outer masses. Remove labels and verify that the subject reads.
3. Add only the features that improve recognition or expression.
4. Inspect stroke continuity, accidental tangencies and crowded intersections.
5. For line/silhouette art, apply color after checking the monochrome geometry.
   For luminous or material-based work, develop form and light together; inspect
   primary recognition without labels and the no-color fallback separately.

At small sizes, redesign rather than uniformly scaling coordinates. Several
points rounding into one cell destroy eyes, holes and contours. Author a compact
silhouette with fewer features; choose it by measured space. If animated shapes
need a compact variant, preserve their identifying features and transition
anchors across variants. Test intermediate poses too, not only endpoints.

For a flower, preserve center, petal silhouette and stem; an indistinct cluster
of punctuation with a “FLOWER” label is not evidence of recognition. For a
constellation, place a coherent star pattern with intentional gaps; arbitrary
scattered dots are a different artistic direction. Avoid declaring a drawing
successful solely because source coordinates are finite or in bounds.

## Choreograph relationships

Choose an anchor that survives the transformation: a light, center, contour or
gesture. Match meaningful features before other points. Naive scan-order point
matching may be stable in code yet visually tangle unrelated contours. Review
quarter, half and three-quarter poses; change correspondence or introduce a
deliberate bridge if the subject becomes an accidental dense knot.

For rotation, inspect silhouette width, height and occupancy throughout the
turn. Antialiasing is limited in cells: removing detail at intermediate poses
may be clearer than colliding all original marks. Preserve authored endpoint
drawings and recognition holds. Avoid a rapid sequence that reveals each subject
only in its caption. A pause must freeze the visual state as well as the clock.

## Protect essential information

Allocate rows for controls before allocating the art region. At narrower widths,
shorten whole phrases, wrap them or use a compact key legend. Never slice a key
instruction mid-word and call it responsive. Keep exit and the primary action
discoverable. On very small screens, explicitly request a minimum size while
retaining a visible exit instruction. Optional poetic captions can disappear
before required controls. A disabled control should not look available in static
mode; adapt the legend to actual behavior.

## Review and revise with evidence

Capture intended-size and compact poses, plus transition frames. Show actual
image artifacts when available; a text capture is useful geometry evidence but
does not prove glyph appearance. Inspect at normal viewing size. Document:

- Recognition without headings and the strongest identifying feature.
- Focal hierarchy with and without color; decorative and interactive focus.
- Negative-space integrity and overlaps at intermediate poses.
- Legibility of every available control at the smallest supported geometry.
- Continuity, timing, pause and replay in the running terminal.

Classify results separately: executed behavior, rendered observation, subjective
artistic judgment and unverified conditions. Preserve a baseline before repairs.
Fix demonstrated defects and rerun the affected conditions. Do not expand a skill
by codifying the exact mascot or color from a single successful demo; teach the
general construction principle. One agent following a skill shows one case of
transfer, not causality, universal competence or independent repeated validation.
