---
name: make-a-doc
description: "Page-style document, printable out of the box"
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

# Make a doc

## Stack selection

Create the requested flowing document or fixed sheet through the selected
stack's actual document/print renderer. For browser output, use `doc-page.js` for
flowing and explicitly paginated print designs and follow the parent print rules.
For native or direct document output, use its page model, fonts, running
headers/footers and file generation; CSS columns and DOM wrappers do not apply.
Choose paper dimensions/pagination before layout, keep selectable text and avoid
clipped or orphaned content. An on-screen document viewer is not an exported
PDF/DOCX. Preserve typography, tables, captions and hierarchy in the actual format.

In a local browser, the flowing `doc-page` preview size does not pin the
printed sheet. Select the actual paper in the print engine. For explicit
pages, respect the component's fixed page box. Inspect the resulting PDF
dimensions, repeated table headers and row boundaries on every sheet.

## Original browser / host recipe

Create a document (resume, one-pager, memo, letter, report, guide,
paper). First decide which of two shapes the user wants — they export
completely differently:

**Flowing pages** — text that pours onto standard sheets (Letter/A4)
and breaks wherever needed: reports, memos, letters, papers, guides.
START by calling `copy_starter_component` with
`kind: "doc_page.js"`, then write the whole document as normal
flowing HTML inside `<doc-page size="letter" margin="0.75in">`.
The component owns the sheet, the desk background, and all print
geometry — do NOT write your own `@page` rule, body background,
page-card divs, `break-after: page` fake sheets, or
`break-inside: avoid` on items inside multi-column grids (a grid only
breaks between rows, so a kept row that doesn't fit leaves a blank band).

Print rules for flowing pages: multi-column text uses CSS columns
(`column-count` + `column-gap`; `column-span: all` on a heading
that spans; `hyphens: auto` in narrow columns — it needs `lang`
on the html element), never side-by-side
flex/grid columns — only real CSS columns flow and break across pages.
Use `break-before: page` on anything that must start a new page (a
chapter, an appendix); add custom kept-together blocks (callouts, stat
tiles, cards) to a `break-inside: avoid` rule and keep each shorter
than a page — the component already keeps headings with their content,
keeps figures/code/table rows whole, and suppresses orphans and widows
(extend `orphans: 3; widows: 3` to custom text blocks). Long tables
get a `<thead>` so the header repeats on every page. No
`position: fixed`/`sticky` and no viewport units in content —
fixed elements stamp every printed page (running headers/footers go in
the component's slots) and `100vh` mis-sizes at print.

**Explicitly paginated pages** — a design with a fixed page count or
one designed sheet per page: one-page resume, certificate, poster,
infographic, brochure. Use `doc-page` with one `<section class="page">`
per page. Each page is a full-bleed fixed page box, letter by default
or `size="a4"` for a clearly metric user; use `orientation="landscape"`
for landscape. Set physical `width` and `height` only when the user gives
or clearly implies a real print size. The component owns page sizing and
breaks: don't size `.page`, add manual page breaks, use viewport units,
or write `@page` rules. Content outside the page box is clipped, so make
each page fill and fit its box. For a fixed-size graphic that is not being
printed through the document renderer, use a pixel-sized canvas instead.

Styling (both shapes): printed body type at least 12pt (16 CSS px), with generous line-height
(1.55–1.7); clear heading hierarchy; restrained palette. Tables get a
header row and hairline borders; figures and code blocks each carry a
short caption. Open with the document's own h1 as the first body
element (use any header-shaped first line of pasted content as that h1
rather than rendering it as a separate masthead).
