# Website Replication — reference comparison protocol

Applies only to reference reproduction. See [Website Replication v5.1](../skills/website-replication/SKILL.md) and its [tool guide](../skills/website-replication/README.md). The unified v5.1 engine is the default. The detailed v4 protocols and helpers are retained as legacy evidence tools, not an alternative to the v5.1 completion gate. This is complementary to [visual verification](visual-verification.md), not a design recipe.

## Evidence matrix

| Target | Evidence required | Compare |
| --- | --- | --- |
| Source | Exact URL, capture date, official repository candidates, reuse permission and version if applicable | Whether source corresponds to the actual reference; distinguish code from asset licenses |
| First fold | Actual reference and replica at same viewport, theme, scale, locale, scroll | Geometry, typography, imagery, UI, copy |
| Full page | Lazy-loaded full captures, inventory and individual sections | Section order, total height, text counts, spacing, missing content |
| Assets | Original usage, hash or other identification, rights, local filename/usage, unresolved items | Exact variant, crop, dimensions, colors, symbols and actual placement |
| Text | Literal body and controls, repeated groups and options | Missing, extra, changed, re-ordered content; preserve case/punctuation |
| Mobile/tablet | Actual paired screenshots, representative open states | Reflow, alignment, wrapping, navigation, scroll |
| Interactions | Same action and observable state, expected vs observed, local tests | Dismissal, selection, filters, validation, focus, state persistence |
| Motion/3D | Equivalent viewpoint/time/seed when possible; aligned sampled sequences, timing metadata, scroll/pointer checkpoints or recordings | Camera, materials, shapes, triggers, duration, delay, easing, intermediate motion, loops, controls and reduced motion; do not compare unmatched frames as exact |

## Baseline and strategy gate

Verify the page is the intended target, not an error or challenge. Seek permitted source and resources before manual approximation. Inspect source links and actual deployment/version; open source code does not automatically license every image, font or logo. Prefer authorized reuse when it improves fidelity; use measured reconstruction for other parts. The implementation stack is independent of the source stack. Record gaps; no guesswork presented as verified.

Collect reference evidence before implementation. The v5 engine records per-view inventories, assets (with opaque URL identities to distinguish variants), inline SVG evidence, text, controls, styles, fonts, and section geometry. Capture caps, unavailable fonts, unsuccessful downloads, iframes, canvas, dynamic content and unsupported resources require manual inspection. The static source probe is not a rendering check. Retain a clean capture per iteration, with no stale screenshots.

Before any capture, run `python engine/forge.py sandbox doctor`. On an eligible Linux host with a missing image profile, run `python engine/forge.py sandbox setup` and repeat `doctor`. On an unsupported platform, report the block and stop before setup or capture. Proceed only when the exact local runtime reports `status: OK` and `supported: true`. Capture automatically creates the per-run sandbox; `--isolated-network` is deprecated and is never proof of isolation. If the runtime is blocked, stop capture rather than disabling browser/runtime controls. Bind a local replica preview to loopback and let the exact-origin relay handle access; do not publish the dev server to the LAN. See [sandbox installation](../skills/website-replication/engine/SANDBOX-INSTALL.md) and [security limits](../skills/website-replication/engine/SECURITY.md), especially the opaque HTTPS CONNECT limitation.

## Comparison and triage

Use equivalent browser/viewport/scale/locale/timezone/theme/scroll/consent/interaction conditions. Wait for images and fonts. Stabilize animation only for static comparisons and inspect real motion separately. Do not scale one screenshot to manufacture equal dimensions. If full heights differ, compare native-size side-by-side and matching sections; report unequal dimensions. Review significant differences even if they occupy few pixels.

The automated reports are candidates, not a fidelity score. Inspect literal text coverage, hash-based asset occurrences (a re-encoded image may still be equivalent), placement/crop, computed styles, and per-section image differences. CSS and DOM selectors may legitimately differ; visually equivalent implementation is acceptable. The v5 spec maps explicit section selectors across implementations; ambiguous/unmatched regions need manual comparison. If a screenshot is blocked, a separate source-only or functional check cannot substitute for it.

For each material mismatch record: view/state, expected, observed, file changed, recheck result and evidence path. Revalidate related viewports and interactions. Fix all material correctable gaps before claiming a match. Explicitly distinguish blocked/unverified from reviewed differences and deliberate exceptions. Review reference and replica screenshots independently of the metric; do not equate small mean error with a perfect result.

## Temporal verification (when motion is present)

Use [the executable motion workflow](../skills/website-replication/legacy-v4-README.md#6-compare-motion-when-present) to record normal playback and reproducible triggers. Compare intermediate frames and time-indexed element positions, scale/rotation/opacity as represented by transforms, timing metadata and the movement between frames. For scroll-driven animation, compare equivalent scroll checkpoints and pointer positions; for 3D, compare the same camera, orientation, interaction and phase or seed when controllable. Compare real playback too: seeking active document-timeline animations normalizes their clock and does not reproduce every browser event or script. Relative start offsets are preserved where observable; timelines that cannot be sought need real-time/state samples. Browser scheduling, encoding and random effects may cause pixel differences; record actual capture windows or decoded video timestamps, flag excessive skew and avoid treating a sampled comparison as an exact continuous-motion certification. If a meaningful animation is absent, mistimed or still unverified, report that separately from spatial fidelity. A match with motion disabled is not a motion pass.

## Functional checks

Test the actual local frontend; choose representative risks. Exercise controls and assert outcomes rather than just checking presence. For menus/drawers, compare open/close behavior, Escape where appropriate, accessible state and focus. For lists and filters, check counts, order, empty states and consistent identifiers; for local state, test reload. Observe original behavior only through authorized, non-mutating interactions; never send real transactions, credentials or backend writes. Document deliberate local mocks and accessibility repairs.

## Evidence handoff

Include original/replica captures if permitted, per-view inventory, comparison summaries and images, local interaction results, temporal evidence and timing/coverage limits for animated targets, source/asset rights and gaps, and a concise repair log. Do not include secrets, protected assets or raw evidence that cannot be shared. If original evidence cannot be redistributed, report the restriction and provide permissible diagnostics. Keep raw source, CSS and SVG evidence inert until reviewed/sanitized. No unsupported “perfect clone”, numerical fidelity percentage or backend equivalence claims.
