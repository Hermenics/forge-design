# Concrete color direction

Use the existing brand/theme first. The palettes below are authored starting
points for controlled truecolor foreground/background pairs, not psychological
facts or a guarantee for arbitrary terminal themes.

| Role | Dark background #111827 | Light background #F8FAFC | Redundant cue |
| --- | --- | --- | --- |
| Primary text | #E5E7EB | #1F2937 | ordinary readable text |
| Secondary text | #9CA3AF | #475569 | position and label |
| Focus / action | #67E8F9 | #0E7490 | > and action label |
| Success | #86EFAC | #166534 | OK / completed |
| Warning | #FDE68A | #92400E | Warning and explanation |
| Error | #FCA5A5 | #991B1B | Error and recovery action |
| Creative accent | #C4B5FD | #6D28D9 | shape or title |

On selected rows, use the focus color as background and the corresponding page
background as foreground; verify that specific pair. Reuse the same semantic
roles across screens. Limit simultaneous accents so focus stays discoverable.
Use decorative gradients only for an artistic brief and keep labels readable.

Use relative-luminance contrast checks with a 4.5:1 text target as a borrowed
accessibility baseline, not a claim of WCAG certification for a terminal. Terminal
text size belongs to the user: do not invoke a large-text exception just because
an ASCII banner spans multiple rows. Test thin glyphs and dim styles visually.

If background is unknown, retain default foreground/background for body text and
use the project's theme system. Do not assume a black background or synchronously
block on a terminal color query. ANSI named colors are user-configurable; ANSI
indices and RGB hex values are not interchangeable. With limited color, choose
semantic ANSI roles and test in both light and dark themes; do not advertise an
exact RGB match. For 256 colors, quantization can alter contrast: recheck pairs.

Honor nonempty NO_COLOR for automatic coloring. Preserve documented explicit
user overrides in the application's existing precedence. NO_COLOR governs color,
not automatically motion, Unicode or all styling; offer independent controls
when needed. A no-color interface still needs focus, status and error meaning.

Sources: [NO_COLOR convention](https://no-color.org/) and
[W3C contrast rationale](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html).

## Author a palette as a relationship

Specify surface, body, secondary, focus/selection, semantic states and material
shades separately. Pick the dominant colored area before picking more accents.
A bright selection band can dominate a small shaded subject even when every
pair passes contrast. Inspect the full composition, not isolated swatches.
For artwork, decide whether color describes material, illumination or graphic
ink. A light-ground ink interpretation may intentionally darken where a luminous
material would brighten; preserve recognizable geometry and disclose the change
of representation. Do not invert the whole interface mechanically.

Construct material ramps with an intentional progression of luminance and hue.
Reserve highlights for visible edges or light response, rather than coloring
every character differently. In Braille, one foreground color covers all occupied
dots in a cell: judge mixed cells in the actual renderer. A pleasing RGB ramp
may collapse into duplicate shades after quantization. Inspect the realized
indices, ordering and recognizable highlights; accept duplicates deliberately
or adjust the source ramp. More shades do not guarantee more visible depth.

For 256-color output, use the renderer's existing conversion when available.
Otherwise map to the supported table, recheck every realized text pair and
inspect material relationships. Nearest RGB distance is an approximation, not
a perceptual guarantee. Avoid relying on nominal colors in configurable slots
0–15 for a controlled RGB study; even later slots can be customized, so describe
nominal calculations accurately. Advertised capability, terminfo and actual
rendering are separate evidence. A generic TERM=xterm or TTY does not establish
256-color or truecolor support.

Compare alternative palettes with the same figure, content, size and state.
Test selected text against its actual selected background, not just page text.
No-color output must retain a focus marker and semantic labels; color loss must
not merge warning, error, success or selection into indistinguishable states.
Changing the palette must not change geometry to disguise a weak comparison.

## Diagnose the visible problem

| Observation | First relationship to inspect | Possible repair |
| --- | --- | --- |
| Everything competes for attention | Colored area and relative weight | Reserve saturation/bright treatment for the focal role |
| Thin dots disappear | Realized contrast, font weight and occupancy | Raise the weakest material shade or simplify the surface |
| A light theme looks washed out | Figure/ground and material direction | Rebuild its shade relationships rather than swapping only the background |
| The highlight is flat | Quantized duplicates and ramp spacing | Redistribute useful shades around the light response |
| Body text is readable but selection is not | Actual inverted pair | Repair foreground and background as a pair |
| Color works, monochrome does not | Missing markers and labels | Restore non-color meaning before adding new hues |

These are diagnostic hypotheses. Apply a repair only after inspecting the
relevant artifact, then repeat the affected state and compact rendering.
