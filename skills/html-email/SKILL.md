---
name: html-email
description: "Send-ready single-file email"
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

# HTML email

## Stack selection

The output format here remains HTML email even when its authoring toolchain is
React, Vue, a server template or another stack. Render/compile the template into
email-compatible static HTML with inline styles; do not deliver application
components, JavaScript, native widgets or an app shell as the email. Keep the
client-compatibility and accessibility rules below. Use the project's actual
email pipeline when present; required unsubscribe/contact data must come from
the user or real project configuration, not invented addresses.

## Original browser / host recipe

Deliver one HTML file with email-compatible markup. Client rendering and
style filtering differ across Gmail, Outlook and Apple Mail. The following
patterns reduce common layout problems. Only claim client compatibility for
the actual clients and configurations tested.

Layout and styling:
- Structure with nested `<table role="presentation" cellpadding="0"
  cellspacing="0" border="0">` — no flexbox, no grid, no floats, no
  position. One centered wrapper table, max-width 600px, single-column
  flow (stacked rows beat side-by-side columns).
- Inline EVERY style on the element it styles. A `<style>` block in
  `<head>` may additionally carry only what can't inline (media queries,
  dark-mode tweaks) — several clients drop it entirely, so the email
  must read correctly from inline styles alone.
- No JavaScript anywhere (universally stripped). No external
  stylesheets. No web fonts — use email-safe stacks (Arial, Helvetica,
  Georgia, Verdana, Tahoma, 'Courier New') with generic fallbacks.
- Build the visual design out of colored table cells, borders, spacer
  cells, and type — not images. There is nowhere to host project
  images from here: a referenced project file will not exist for
  recipients. If imagery is essential, leave a clearly-marked
  placeholder cell with alt text and tell the user to swap in a hosted
  https URL before sending.
- For a call to action, use a real link inside a presentation-table cell.
  Put inline padding, text color and block display on the link so the visible
  button is clickable to its edges. Set the cell's background color and
  provide a client-specific padding fallback such as `mso-padding-alt` where
  needed. Check the link's actual hit area with head styles removed. Document
  any untested email clients.

Client quirks that matter:
- Outlook (Word engine): give every table/cell explicit widths; set
  line-height with mso-line-height-rule:exactly; wrap Outlook-only
  fixes in `<!--[if mso]> … <![endif]-->` conditionals.
- Gmail clips messages beyond ~100KB of HTML — stay well under.
- Add `<meta name="color-scheme" content="light dark">` and pick colors
  that survive dark-mode inversion (avoid pure `#000/#fff` backgrounds;
  test text on mid-tone fills).

Deliverability and accessibility:
- First element in `<body>`: a hidden preheader span (~85 chars) that
  previews next to the subject line.
- alt text on any image, lang on `<html>`, real `<a href>` links (no
  dead # anchors), and a marketing footer with the supplied unsubscribe URL and postal address.
  When either is missing, identify the draft as incomplete and request the
  missing details before calling it ready to send.

Inspect the template at its intended width and a narrow width with optional
head styles removed. Verify the body, preheader, destination links and footer.
Distinguish browser checks from actual email-client testing. Report missing
configuration, placeholders or unverified clients before delivery.
