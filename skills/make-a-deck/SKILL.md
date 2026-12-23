---
name: make-a-deck
description: "Slide presentations in the selected stack or presentation format, preserving narrative, notes and projection readability"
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

# Make a deck

For presentation narrative, editing, preservation and final verification, also
follow [Slide design](../slide-design/SKILL.md). Its targeted-edit workflow takes
precedence over the creation-only planning instructions below.

## Stack selection

Author the presentation in the chosen stack or requested presentation format,
keeping slide order, titles, speaker notes, aspect ratio, navigation and projection
readability. Reuse `deck-stage.js` for compatible browser output; use existing
framework/native presentation components or the selected presentation generator
otherwise. Static literal HTML and direct-edit write-back below are preferences
for their specific editor, not a ban on React/Vue/Svelte/native slide components.
Express type/spacing in the target theme or document units. A requested PPTX or
PDF is a separate real export, not satisfied by delivering only an app preview.

## Original browser / host recipe

Use a single HTML entry point. During authoring, keep the local
`deck-stage.js` beside it. When a single standalone file is requested, follow
[standalone HTML export](../save-as-standalone-html/SKILL.md) and exercise
navigation on the isolated final file. A folder with a sibling script is an
offline bundle, not a single file.

For notes, use a JSON array in `<script type="application/json"
id="speaker-notes">` with one string per slide in order. A normal browser
can store these notes without displaying a presenter panel. When validating
the bundled stage, wait for slide collection and compare the loaded notes
to the authored strings. A slide's `data-speaker-notes` attribute takes
priority, including an intentional empty value. Update the JSON order when
reordering slides that rely on positional notes. Check exported notes
separately and only promise a presenter view when one exists.

Design for the actual audience, purpose and viewing context. A presentation is
not a website: account for pacing, projection or independent reading as the brief
requires, without assuming a business or boardroom audience.

Layout and copy work together. For a substantive deck, outline the narrative
before layout; use a lighter plan when the brief is small or the sequence is
already established.

Use the brief and available context to infer duration and visual direction. Ask only when a missing choice would materially change the result; ground one focused question in the brief and offer useful options when they help. Otherwise make a reasonable, disclosed assumption. The absence of a supplied design system alone does not require a question.

Choose the slide dimensions and aspect ratio from the requested format, supplied template, and viewing context; 1920×1080 is a usable default for an unspecified 16:9 browser deck, not a design rule. In a compatible `deck-stage` host, use its stage/navigation/scaling contract instead of rebuilding it: copy the bundled `deck-stage.js` (host tool kind `deck_stage.js`), set the element's width and height to the chosen design size, and provide one `<section data-label="…">` per slide. The component handles letterboxing, keyboard + tap navigation, slide count, speaker notes, validation tags, and print-to-PDF. Load it with a plain `<script src="deck-stage.js"></script>` — it is vanilla JS, not JSX. For PPTX export through the compatible host, pass `resetTransformSelector: "deck-stage"` to `gen_pptx`; the component's `noscale` attribute disables shadow-DOM scaling for capture.

In a compatible browser editor, prefer literal HTML for content users are expected to edit directly; use framework-rendered or generated content when the chosen stack, data, or interaction calls for it. Keep leaf text and repeated markup separate when that enables the host's direct-edit path. Add the `tweaks-panel.jsx` only when the brief or host workflow benefits from editable controls for meaningful parameters; it is optional and is not a requirement for a deck.

Two details keep static slides directly editable: each piece of text lives in its own leaf element (put "Revenue" in its own `<span>` inside the `<h2>` rather than writing `<h2>Revenue <span class="sub">2025</span></h2>` with text and a child mixed in the same parent), and repeated structure is written out, not generated — three bullet `<li>`s in the markup, not one `<li>` rendered three times from an array. The repetition is the point; it's what lets the user edit bullet two without touching bullet one.

Choose type sizes for the slide format, viewing distance, content, and renderer, then inspect the actual output for legibility and fit. If the user specifies points for a CSS-pixel target, convert with `px = pt × 1.333`; otherwise use the requested unit and the selected format's conventions.

Image usage is optional, not a quota. When an image helps the brief, prefer supplied assets and follow [Slide design's image guidance](../slide-design/references/images.md) for sourcing, generation, cropping and editability. A request for slides alone does not authorize image generation. Full-bleed photos can be aspect-filled; screenshots, diagrams and documents should fit without distortion or loss of important content. Keep overlaid text readable against the chosen image.

Use transitions only when the target format supports them and motion helps the story. Build a coherent visual system with clear type hierarchy and purposeful space. Use native shapes, charts, tables and diagrams when they explain the material; add sourced imagery only when it contributes meaning, not to fill space.

Use emoji when they suit the voice or carry meaning. Do not use them as the sole
icon for an interactive control. Native marks, icons and logos are options when
they fit; preserve supplied official marks instead of approximating them.

Vary composition to suit the slide's purpose: typographic statements, evidence, tables, diagrams, data and imagery can each lead when appropriate. Use image-led slides only when the selected asset carries the message. Balance text and negative space without forcing a fixed layout or adding empty decoration.

Critical: AVOID PUTTING TOO MUCH TEXT ON SLIDES! This is a common failure mode. In your plan or thinking, discuss which parts of the story would be best as tables, diagrams, quotes, or images.

Keep recurring slide roles and elements consistent when that helps comparison or orientation; vary them when the content or narrative purpose benefits from a different treatment.

Set a foreground color alongside each slide's background. The starter's
shadow host defaults to white text and sets its own font, so a body color
or font alone may not reach the slides. Inspect the computed contrast of
labels, ticks and notes controls on each distinct surface.

The deck-stage component absolutely positions every slotted child for you — do NOT set position/inset/width/height on the slide `<section>` elements yourself.

### Slide writing guidelines

When the deck is meant to carry a narrative in sequence, its titles should help
the audience follow that progression. Visual or modular presentations may use
another organizing structure.
There are generally a few types of title structures that are used in slide decks:
- Short textbook-title-style, all capitalized (e.g., Market Research, Engagement Overview, Team Structure)
- Action titles, which are more like short phrases (e.g., "Asia is our largest market….", "...but Eastern Europe has the highest potential for growth")
Choose title forms that suit the material and audience. A deck can use more than one form when the story calls for it; keep wording clear and coherent.

Avoid forcing each title into one rhetorical formula or adding unsupported
verdicts, artificial tension or drama. Use playful, persuasive or suspenseful
language when the brief and audience call for it.

### Planning steps

In addition to your normal planning, make sure to do these things:

1. Identify audience, purpose and duration from the brief. Ask only about missing details whose different answers would materially change the deck; otherwise make and disclose a reasonable assumption.
2. Write out the full title sequence and read only the titles to check whether a person could follow the progression. Keep a coherent voice, but do not force every title into one grammatical style. Revise titles that obscure the story; keep the outline in a scratchpad only when the active authoring workflow calls for one.
3. Choose a useful type and spacing system for the selected format. In CSS, custom properties can make repeated values and global adjustments easier; use them where they help, without requiring every measurement to use a token. Scale from the actual design dimensions rather than a fixed canvas recipe. Do not rely on a minimum-size rule: inspect projected or exported output, account for viewing distance, and adjust for readability and content fit.
4. Build the slides with the layout, text and tone appropriate to each role. Give each slide enough context to communicate its purpose to the intended audience without forcing every slide to repeat the whole story.

### Verification tips for slide decks
During review, inspect the rendered slides in context. Judge alignment, negative space, type size, density, recurring anchors and repeated treatments against the story, audience and target format; none has one universally correct placement or style. Check both screen/projection output and requested exports when available, and verify edits or navigation in the actual host when those behaviors are in scope.
