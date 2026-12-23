---
name: flier
description: "Print-ready single page"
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

# Flier

## Stack selection

Keep the single-page print brief independent of the authoring stack. Use the
chosen document/vector/native print renderer to build exactly one sheet with
physical size, typography, margins and safe content bounds. For a browser flier,
reuse `doc-page.js` and its print ownership as described below. A Flutter, native
desktop, or direct-document renderer uses its own pagination/export facility;
do not force it into an HTML wrapper. Preserve the headline, five Ws, call to
action, grayscale contrast and one-page requirement in the actual output.

For local Chrome proofs of an explicitly paginated flier, set the live
`doc-page` element's `size` to the target paper on a disposable print copy.
Wait for layout and fonts, honor the component's CSS page size during print,
and inspect the PDF's physical box and content insets. Repeat for each
requested paper size. Keep the source file unchanged.

## Original browser / host recipe

Design a print-ready, single-page flier as one self-contained HTML
file: exactly one fixed-size page. Use the [standalone export
guide](../save-as-standalone-html/SKILL.md) to bundle the local starter.
Open the final file alone, confirm `customElements.get("doc-page")` and
check print output with network access disabled. A linked local script
works in a project folder but will be missing from a single-file delivery.

Sheet setup:
- START by calling copy_starter_component with kind: "doc_page.js",
  then build the flier as ONE explicitly paginated page:
  <doc-page><section class="page" id="flier">…</section></doc-page>.
  The component owns the page box, the desk background that
  disappears at print, the page break discipline, and all print
  geometry — do NOT write your own @page rule, body background, or
  hard-coded paper dimensions, and never add an omelette-owns-print
  meta. The print dialog must show exactly 1 page.
- The flier prints as a FIXED full-bleed page box with overflow
  hidden — letter by default, the user's chosen paper (letter, A4, …)
  when they export — so content that misses the box is clipped, never
  reflowed. Design the flier to FILL the page box and fit letter and
  A4 alike without overlap.
- The page is full-bleed: the flier owns its own inset — keep a
  visual margin of at least 4% of the page on every edge, and keep
  everything inside it.
- Never viewport units (vh/vw) — they track the window, not the page.

A flier is read at a distance, in passing, in under three seconds:
- One dominant element — usually a headline under ~6 words — sized so
  it reads across a room (think 8cqh+), everything else clearly
  subordinate.
- The five Ws grouped tight and scannable: what, when, where, cost,
  and one way to act (QR-sized URL, phone number, or tear-off) — not
  scattered through prose.
- Strong flat color blocks and vector shapes over photos and
  gradients; high contrast; body text in near-black on light stock.
- Generous whitespace beats more words — cut copy until the hierarchy
  is unmissable.
- Optional: a tear-off fringe along the bottom edge (a row of
  narrow cells with dashed left borders and rotated contact text) when
  the user wants phone-number slips.

Check the print preview: nothing clipped, nothing spilling to page
two, colors that still work in grayscale.
