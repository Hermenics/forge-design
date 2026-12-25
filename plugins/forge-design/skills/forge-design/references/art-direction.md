# Art direction across media

Read for a new visual language, creative extension of a brand, interpretation of
references or a substantial visual redesign. Skip rediscovery for a targeted
edit. This guide covers design decisions; the deliverable recipe supplies the
medium's implementation. Search: brief, references, concept, composition,
typography, color, material, motion, critique.

## Establish what the work must accomplish

Use the user's brief, actual content and reference first. Distinguish:

- **Reproduction:** preserve the source language and identity accurately.
- **Extension:** preserve brand invariants while inventing a composition,
  narrative or interaction for a new context.
- **New direction:** develop an original language suited to audience and purpose.

An existing brand does not eliminate art direction. Identify its fixed elements
(mark, type, color, component behavior) and the freedoms the request allows.
Do not treat preserving brand as repeating the same layout forever. Do not
invent brand facts, copy, statistics or testimonials to make a layout impressive.

Look for an expressive opportunity even when the user has not named a technique,
if it could clarify a task, orient the audience, deepen the identity or make an
existing interaction more meaningful. Treat that as an invitation to judge, not
a quota: a typographic choice, static composition, unusual interaction, or no
added device may be right. Stay within the requested features and content; do not
add screens, actions or claims under the banner of creativity. Add implementation
complexity only when its benefit justifies the accessibility, performance,
maintenance and compatibility costs and the result can be completed and checked.

Translate adjectives into observable decisions. “Quiet” could mean few visual
weights, long uninterrupted space and stillness; “energetic” could mean strong
diagonal rhythm and compressed spacing. Those are candidate interpretations,
not universal definitions. Choose by the content and audience, state the
interpretation briefly, and allow correction. Ask only for consequential missing
information; delegated decisions should lead to work, not an approval ceremony.

## Calibrate taste without guessing a personality

Use explicit likes, dislikes, approved artifacts and requested references as
evidence. Separate fixed requirements from provisional interpretations. Approval
of a bronze terminal sculpture establishes approval of that artifact; it does
not establish that every future page should be bronze, dense or animated.

Translate feedback into a relationship you can change: “too busy” may concern
too many competing accents, tight spacing or unnecessary movement. Inspect the
artifact before choosing the cause. For “I like this part,” preserve the specific
silhouette, contrast, material or rhythm rather than merely its broad theme.
Keep a short task-local record of approved invariants and the current unresolved
choice. Do not create persistent personal profiles from inferred preferences.

When uncertainty materially affects an original direction, compare a small set
of coherent specimens using equivalent content and scale. Change a consequential
axis, such as material warmth or typographic rhythm, instead of presenting several
random combinations. When the user has delegated taste decisions, choose and
explain the decisive tradeoff briefly; do not require repeated approval.

Treat “more beautiful” as a request to inspect and repair the weakest visible
relationship. Stronger ornament, more colors and longer instructions are not
automatic improvements. Preserve successful work while changing the diagnosed
weakness, and distinguish preference feedback from a broken functional contract.

## Read a reference as a system

Describe what creates its effect, not just the objects it contains:

| Relationship | Questions to answer |
| --- | --- |
| Hierarchy | What dominates? What is read next? What is withheld? |
| Scale and mass | How do large shapes balance small marks and open space? |
| Rhythm | Which intervals repeat, compress or deliberately break? |
| Typography | How do width, weight, case and line breaks shape the voice? |
| Color | Where is chroma concentrated? What is its area and luminance? |
| Image/material | Does crop, texture, light or edge quality carry the identity? |
| Motion | Which change makes the subject legible or the action understandable? |

For each relevant reference, extract a principle to transfer, a feature not to
copy, and a transformation into the requested medium. A poster's giant type may
become a decisive heading and restrained controls in an app; its fixed text
placement cannot simply ignore responsive content. A sculptural logo's material
can become a shaded terminal surface, not a raster screenshot in a fake terminal.
If references conflict, give them different roles or choose by the brief; do not
average everything into an incoherent collage. Preserve distinctive assets only
when supplied or legitimately available; original visual invention remains valid.

## Form a concept, then test alternatives

State a visual thesis: the central idea plus the device that expresses it. For
example, “a field journal organized as annotated specimens” is more actionable
than “premium and modern.” Pick a few relationships to carry it: hierarchy,
typographic voice, color distribution, shape/material and motion vocabulary.

For exploration, compare coherent hypotheses with the same content, scope and
viewing conditions. A restrained typographic concept and a dense illustrated
concept are different; changing the accent hue is usually a variation within
one direction. A chosen concept needs tradeoffs, not invented scores. Preserve
the user's requested style and stable IDs. When mixing options, reconstruct a
coherent system and recheck hierarchy; do not paste unrelated favorite parts.

Make one characteristic memorable when the brief calls for identity, without
forcing every interface to be spectacular. A functional product can be distinctive
through proportion and precision. An artwork can make expressive excess its
purpose. Novelty, restraint and ornament are decisions, not quality rankings.

## Compose before decorating

Define reading order and visual emphasis from the real content; emphasis may be
singular or distributed across an ensemble. Group by relationship; align
deliberate edges; reserve whitespace where it separates meaning. Compare large
masses first, details second. Repeated equal cards can erase hierarchy; use them
when equality is actually appropriate.

Create rhythm through intervals and scale changes. Deliberate asymmetry needs a
counterweight, not arbitrary offsets. Overlap should establish depth or relation
without hiding content, labels or controls. A broken grid still needs underlying
alignment. At narrow sizes, preserve the reading sequence even if geometry changes.

For a fixed artwork, inspect occupied bounds, negative spaces and crop. For an
interface, inspect actual scrolling, long content and interactive states. For a
document, inspect rendered pages, not the screen's approximate pagination.

## Build typography with specimens

Choose type by function, language, rendering, available assets and expressive
fit. A single well-used family can be stronger than a mandatory display/body
pair. System fonts are valid when they fit the brief. Avoid repeated default
choices by judging fit, not by banning individual families.

Before fixing the scale, render a real long heading, paragraph, small label,
numbers/table and the language's accents. Examine line length, line-height,
weight contrast, letter spacing, punctuation, wrapping and optical alignment.
Use tabular numbers when columns need alignment and the font supports them.
Avoid arbitrary tracking on body text. Check actual loaded fonts before export:
a fallback can change every line break. Terminal text uses the user's font;
express hierarchy through cells, spacing and supported styles instead.

## Distribute color with intent

Assign roles (surface, body, secondary, action, state, expressive accent) and
decide relative occupied area. Test luminance and chroma relationships alongside
actual imagery; a highly colored photograph may need quiet interface colors.
An evenly multicolored system or a soft palette can be appropriate; no distribution
universally outperforms another. Separate readability contrast from expressive
contrast and material shading. Hue names do not establish psychological effects.

Check action/focus/selection/error states, theme variations and color-independent
meaning where interaction requires it. Brand colors may need accessible variants.
Gradients, texture and colored light can be structural to an artwork; inspect
whether they serve the concept instead of adding them as decoration by default.

## Material, image and motion are part of the same idea

Select crop, light direction, edge quality and texture deliberately. A repeated
unrelated stock-image style can break the concept more than a modest type choice.
Use a consistent icon vocabulary unless an intentional contrast has a purpose.
Original illustration or generated imagery is permitted when requested or useful
within the authorized brief and supported tools; do not approximate missing
official brand assets as if authentic.

Motion should clarify causality, reveal structure or deliver the requested
artistic event. State what transforms and why; decide anchors, acceleration,
recognition holds, interruption and rest. Stillness is a valid intentional state.
Do not force scroll effects, camera motion or a page-load show onto ordinary
content. Respect reduced motion and keyboard equivalents for essential actions.
For material-rich terminal graphics, use the terminal surface reference rather
than assuming CSS or an image renderer exists.

## Adapt the idea to the medium

| Medium | What carries the concept | What must stay usable |
| --- | --- | --- |
| Editorial page/document | Type, column rhythm, image crop, annotation | Reading order, real text, pagination |
| Presentation | A sequence of clear visual arguments | Audience distance, slide pacing, accurate claims |
| Product interface | Hierarchy, consistent controls, expressive moments | Navigation, content density, state and accessibility |
| Illustration/poster | Silhouette, visual metaphor, figure/ground | Required message, intended scale and crop |
| Chart/diagram/map | Meaningful encoding, grouping, explanatory emphasis | Units, labels, connections, geometry and source fidelity |
| Motion | Timing, continuity, transformation and rest | Comprehension, interruption, accurate export |
| 3D/surface art | Shape, negative space, material and light | Scale, views, topology and requested file fidelity |
| Terminal | Cell rhythm, glyphs, subcell form and native input | Real capabilities, controls, resizing and composability |

For charts and diagrams, art direction must not distort the information to fit
the composition: preserve actual values, denominators, connections and labels.
Decorative area/depth can change the perceived magnitude; inspect the actual
encoding and use standard plotting tools for exportable scientific figures.
For a medium without a bundled recipe, apply the shared method in its real
renderer and file format; verify support rather than inventing a tool or forcing
a web surrogate. A missing recipe does not make the medium an interface.

## Critique the artifact, not the intention

Use [visual verification](visual-verification.md). Critique with four concrete
parts: intended effect → observed artifact → consequence → priority repair.
“The main title and five labels have equal weight, so the entry point is unclear;
reduce label weight before adding decoration” is actionable. “Make it more
premium” is not a diagnosis.

Inspect hierarchy, typography, spacing/rhythm, color, imagery/material and
interaction as they apply to the medium. Distinguish a correctness failure from
a stylistic alternative. Fix the largest consequential weakness first, retain
unaffected choices, and review the affected view/state again. Do not oscillate
between aesthetics without new evidence. Stop when the brief is fulfilled,
applicable functional/export checks pass and the visual review has no known
blocking defect. Subjective preference and untested environments can remain.
