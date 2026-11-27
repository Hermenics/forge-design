---
name: slide-design
description: Create, edit, redesign, and review presentation decks, including PowerPoint (.pptx), live slide artifacts, and PDF exports. Shape audience-specific narrative and art direction, preserve editable objects and source content, and validate exported files.
---

# Slide design

Read the [parent skill](../../SKILL.md), [runtime compatibility](../../references/runtime-compatibility.md), and [stack selection](../../references/stacks.md). Use the available presentation tools and the user's requested format; do not assume an editor, export API, network access, or tool from another host. For creating browser decks, use [Make a deck](../make-a-deck/SKILL.md); for editable PowerPoint output, also use [PPTX export](../export-as-pptx-editable/SKILL.md). This skill applies to both creation and editing, not only browser decks.

A presentation request needs a slide deck in the requested format. Never substitute a generated image or screenshot for the deck. Do not generate image assets by default: use image generation only when the user explicitly requests generated imagery, and keep each result as an individual slide asset.

## Detailed guidance

- When the runtime exposes a presentation/PPTX skill, read and follow it for the actual authoring, live-session and export APIs; this skill provides slide-design and validation guidance but cannot create missing tool capabilities.
- When evaluating this skill against another slide system, use the [benchmark protocol](../../evaluations/slide-design/benchmark-protocol.md); do not infer general parity from one deck or one export.
- For narrative, visual direction, typography and layout, read [Composition](references/composition.md); use [Images and assets](references/images.md) when selecting or placing visual assets, and [Layout recipes](references/layout-recipes.md) for concrete structures.
- For charts, diagrams and data accuracy, read [Data and diagrams](references/data-and-diagrams.md).
- For existing PPTX files and evidence-based delivery, read [Editing and verification](references/editing-and-verification.md).

## Choose the workflow

- **Create:** establish audience, purpose, delivery context, duration or slide count, material, format and meaningful editability needs from the brief. Ask only when an unresolved choice would materially change the result; otherwise state a reasonable assumption. Respect brand assets and explicit slide counts. Plan the narrative and slide purposes before selecting layouts.
- **Live presentation artifact:** when this runtime exposes a viewer-bound presentation session and the requested deliverable is an editable in-app deck, follow the installed presentation skill's Artifact Sessions workflow. Before the first mutation, confirm the session's bound artifact and title. For a new deck, use a documented creation path; never assume a new title or artifact type will detach a session already bound to the user's existing deck. Keep edits on the intended artifact reference and inspect the saved deck through that session. If its live renderer fails or times out, stop repeating the same render attempt; render a supported export separately and label that as export evidence, not live-viewer verification. Treat any exported PPTX as a separate deliverable that needs its own checks. Do not assume an artifact session exists in other runtimes.
- **Unknown authoring or export path:** inspect the tools and controls actually exposed in this runtime. Verify requested object behavior in the exported file when it materially affects the result. Treat third-party descriptions and model self-reports as hypotheses, not runtime guarantees.
- **Live browser review:** when the user names their own browser or open session, inspect that exact session through its available direct UI-control surface; do not substitute Playwright or a separate browser. If the requested session is unavailable, report live review as unverified rather than treating another surface as equivalent.
- **Edit:** inspect the actual presentation and its rendered slides before changing it. Identify the requested changes and what must remain, including slide order, text, image assets, notes, fonts, theme, masters, layouts, links, transitions, embedded media, charts, embedded workbooks and other relevant objects. Prefer a targeted edit of the original when feasible; do not reconstruct the deck merely to change a small element. Save a new copy unless an in-place edit is requested. Do not alter unrelated content.
- **Rebuild or convert:** do so when requested or when direct editing cannot meet the task. A visual reconstruction is not the same as a preserved presentation. Identify expected losses of native objects, workbook links, notes, fonts, animations, masters or accessibility. If a material loss conflicts with the request, seek a supported alternative; if none exists, tell the user and obtain their choice before accepting that loss.

## Establish the target and its capabilities

Keep the authoring surface separate from the requested file. A live slide artifact, a PowerPoint add-in, a local PPTX generator, a browser deck and a PDF are different workflows; do not transfer an editor's capabilities or export behavior from one to another. Before choosing a path, inspect the tools and documentation actually exposed here for the actions the task needs: open/import, create, edit, render, export and inspect. Record each required action as observed, available but untested, or unavailable. A tool listing or a model's self-report is not evidence that the output has the required behavior.

Use the user's specified browser for hosted review. If a chat-embedded preview stalls, open the artifact's own link in that same browser when available; distinguish a failed embedded preview from a failed artifact. If the artifact still cannot be reviewed, state that instead of claiming the render is verified.

## Shape the story and visual system

Develop a meaningful progression suited to the audience and use (presented live versus read independently). Give each slide a clear purpose. Choose concise topic titles or evidence-supported takeaways; don't force every slide into the same title formula. Use speaker notes when requested or useful for the intended presentation; do not discard necessary information merely to make slides sparse.

Choose type, colors, imagery and layout from the brief and brand, not a fixed house palette. Use a coherent hierarchy and projection-readable text. Vary compositions to suit the material: comparisons, timelines, diagrams, charts, images and text each communicate differently. Avoid repetitive card grids and empty space that has no compositional purpose. Do not invent claims, metrics, testimonials or sources; where illustrative data is authorized, label it close to the claim. Verify calculations, units and chart scales, and avoid causal or universal claims unsupported by the evidence. Check that images and diagrams actually explain their subject.

For a time series, compare each adjacent interval before using claims such as
"every month" or "steadily increasing"; a higher final value does not rule out
an intervening decline. Distinguish summed attendance from unique people unless
the data supports deduplication. Check the legibility of chart ticks, labels and
diagram markers at presentation size, not just titles and body text.

## Preserve editability

For an editable `.pptx`, preserve requested native text, shapes, tables and charts with their data and workbook relationships, plus existing media and notes. A screenshot, PNG, SVG or collection of shapes is not a native data chart. A PDF cannot establish PowerPoint editability. Inspect the exported file's actual objects and embedded data; a source editor's capabilities do not prove what export retained. If loss is material, explain it before replacing the object and keep an unchanged source copy. Do not claim application-level editing was tested without performing it.

Before delivery, map every explicitly requested object to what the exported deck actually contains. A requested flow or diagram must render as connected nodes and relationships, not only as a numbered text list; a requested native table or chart must be checked as that object type. If the format cannot meet the request, disclose the specific fallback and its editability trade-off.

Use a format-aware editor or library available in the runtime. For a narrowly scoped OOXML edit, modify only the relevant part when safe, preserving relationships and package contents; avoid raw substitution when text is split across runs or the edit requires richer structure. Check the changed parts against the source and verify package integrity. Do not generalize this technique to complex edits without verifying all affected relationships.

## Verify the actual deliverable

Render the saved/exported deck rather than relying only on source markup, a live canvas, or the authoring model's self-report. Review at two scales: inspect each created slide (and each affected slide after a targeted edit) at readable size for clipping, overlap, contrast, font substitution, alignment, image crops, chart labels and readability; then inspect a deck overview or contact sheet for narrative progression, pacing, visual variety and consistency of recurring anchors. An overview cannot establish small-text legibility. Inspect untouched slides too when global styling, masters, fonts or layouts could affect them. Fix material visual defects and render the corrected output again; repeat the overview after changes that affect multiple slides or the deck's rhythm. Record whether the check was structural, automated, model image inspection or human review; a model inspecting its own render is useful QA, but is not an independent reviewer. Check content, slide order, requested changes and data separately from visual appearance. Compare edited slides with the source and inspect the exported file for required objects, notes and data. If a renderer or target application is unavailable, perform the checks that are possible and disclose exactly what remains unverified; never represent a preview or structural check as proof of editing in PowerPoint.

Deliver the requested file or native artifact, not just a preview. Report substantive limitations, losses or unavailable checks in plain language; do not claim a tool, export, validation, or compatibility that was not exercised.
