---
name: export-as-pptx-screenshots
description: "Flat images — pixel-perfect but not editable"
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

# Export as PPTX (screenshots)

## Stack selection

Capture each slide from the chosen stack's actual browser, native renderer,
simulator or export pipeline at the intended aspect ratio and resolution. Wait
for its assets and transitions, hide presentation controls, and insert one
full-slide image per slide into a real `.pptx` with the correct notes/order.
Use an available PPTX generator; native views do not use DOM selectors or iframe
navigation. The `gen_pptx` recipe below is only the compatible browser-host path.
Keep this mode explicitly image-based and verify that captures are distinct,
complete and correctly sized.

## Original browser / host recipe

Export an HTML slide deck to a `.pptx` as full-bleed PNG images. Pixel-perfect, not editable. One `gen_pptx` tool call.

### Steps

1. `show_to_user` the deck.
2. Call `gen_pptx`:

```jsonc
{
  "mode": "screenshots",
  "width": 1920, "height": 1080,
  "slides": [
    { "showJs": "goToSlide(0)", "selector": "body" },  // selector unused in screenshot mode but required
    { "showJs": "goToSlide(1)", "selector": "body" }
  ],
  "hideSelectors": [".nav", ".progress"],
  // If the deck wraps slides in a transform:scale() container, name it here so
  // the deck is forced to width × height inside the locked iframe.
  "resetTransformSelector": ".slide-container",
  "filename": "my-deck"
}
```

If — and only if — the user asked for Google Slides, also pass `"offer_google_slides": true`: the export dialog gains a 'Send to Google Slides' button, and the upload happens only if they click it.

`slides[].delay` defaults to 600ms — bump if transitions are slower.

#### If the deck uses the `<deck-stage>` starter component

- `resetTransformSelector: "deck-stage"` — same as editable mode; the component drops its shadow-DOM `transform: scale()` so the slides fill the locked iframe.
- `slides[N].showJs`: `"document.querySelector('deck-stage').goTo(N)"` — 0-indexed, so slide 1 is `goTo(0)`.
- Only omit `hideSelectors` when the exporter actually excludes the shadow
  controls. A browser screenshot includes painted Shadow DOM. In a temporary
  capture context, enable `noscale`, hide the starter's `.export-hidden` controls
  inside its open shadow root, and verify the active slide bounds and pixels.
  Keep the original deck and its normal navigation intact.

### Validation

Same flags as editable mode. Watch for `duplicate_adjacent` (showJs didn't navigate) and `reset_selector_miss` / `slide_size_mismatch` (your `resetTransformSelector` matched nothing or didn't size to width × height).

The host exporter reads notes from `#speaker-notes` and reloads the page.
Other generators must attach the correct notes explicitly. Check every saved
slide for a single full-size picture, zero crop, correct aspect ratio, no UI
and no missing notes. Compare the embedded images to the intended captures,
then render the saved presentation to catch placement errors.
