# Visual and delivery verification

Use the actual artifact and target renderer. A source read, typecheck or green
unit test does not prove appearance. A good screenshot does not prove input,
state or export behavior. Select checks by the deliverable, not by a ritual count.

## What to inspect

| Medium | Required evidence when claiming the corresponding result |
| --- | --- |
| Web/native interface | Rendered main view and consequential states; primary flow, invalid input/recovery, focus/navigation and supported narrow layout |
| CLI/TUI | Actual terminal rendering and original interaction; narrow size/resize, no-color and noninteractive behavior, cleanup; animation endpoints/intermediates |
| Document/PDF | Actual pages or print preview at requested geometry; wrapping, clipping, page breaks, tables and font loading; exported PDF when one is requested |
| Slides/PPTX | All slide layouts reviewed at presentation size; exported file and notes/count; editable mode verified as native objects where requested |
| Motion/video | Representative frames and continuous timing/audio review where available; real export metadata and relevant beginning/middle/end playback |
| 3D | Representative views of silhouette/material; exported file reimported for geometry, scale, materials and hierarchy when those are claimed |
| Design system | Real content specimens and relevant states; actual component/token use and loaded assets, not only swatches |

For small changes inspect the affected artifact/state and likely regression,
not every possible medium. Keep verification proportional but match its scope to
the claim. When a renderer/exporter is unavailable, deliver what is possible and
state exactly what remains unverified; do not label a source or mockup as a
validated export.

## Select checks before building

Before building, select checks from the brief and implementation risks: what
could prevent the user's task, mislead them or lose their work? Use the relevant
rows below for interactive work; do not run the whole table for a static artifact
or small edit. For each selected risk, keep a compact task-local note of the
action/input, expected result, observed result and any repair/recheck. Existing
test output or working notes suffice; no mandatory report file or ceremony.
Automated checks provide evidence only for the outcomes their assertions and
fixtures cover. If an important behavior is not asserted or exercised, use one
focused probe for it rather than treating a green suite as broader proof.

## Interactive checks by risk

| When relevant | Exercise and observe |
| --- | --- |
| Navigation and in-page destinations | Follow primary links, skip links and section anchors through the actual router. Verify the destination content/scroll and keyboard focus, not just a changed URL; include direct entry and back/forward for routed views. If routing owns the URL fragment, ensure section links do not become route names. Test navigation to the current route when it should close a menu or move focus. |
| Shared state and mutations | Create/edit/delete or cancel as applicable; revisit dependent views and filters. Check that the same change reaches summaries, details and persisted state when persistence is promised. Exercise interruption or repeated submission where it can duplicate work or leave stale state. |
| Work that continues across views | Leave a running or blocked item for another view or narrower layout. Check that its status and route back remain discoverable and that a subsequent decision affects the intended item. When cancellation or recovery is supported, exercise it before revisiting or reloading. Check that late updates cannot undo the outcome. |
| Forms and unavailable actions | Submit representative valid and invalid inputs; verify feedback and recovery. Reach relevant empty, loading and error states, using controlled simulation where necessary. Every enabled control that appears to offer an action must perform it or explain its actual limitation; distinguish demo feedback from a real service outcome. |
| Menus, dialogs and keyboard | At relevant viewport sizes, open, traverse, activate and dismiss each pattern using its supported inputs; observe focus on entry and return. Verify the toggle's accessible name is accurate and its expanded state is exposed (for example, `aria-expanded` on web); if the name changes with state, check both names. Closed content must leave the tab order. Verify Escape and route/selection dismissal where expected. Match behavior to the pattern: a modal contains focus and prevents background interaction; a disclosure need not trap focus. ARIA attributes alone prove none of these behaviors. |
| Narrow layouts and legibility | Inspect rendered text at actual viewing size with realistic content, including labels, dates, units and secondary instructions needed for decisions. Check contrast, wrapping and zoom/font scaling where supported. Confirm essential information remains reachable and understandable, not merely that horizontal overflow is absent. Reflow or reprioritize content before shrinking text to fit; judge by audience and role, not a universal font-size floor. |
| Motion | Exercise reduced-motion preferences and interruption where movement affects comprehension or access; verify content and controls remain usable. A preference rule in source does not establish the resulting behavior. |

## Data and domain checks

When numbers drive decisions, trace a representative displayed value back to
records and recompute it independently. Related totals, charts, tables and exports
should use a coherent source and explicit units, denominators, time windows and
filters; explain intentionally different scopes. Change a filter or record and
verify the dependent outputs together. Check empty data and relevant boundaries
(for example rounding, time-window endpoints or adjacent intervals); use small
automated tests for consequential calculations, not just screenshot comparisons.
Apply consistent boundary conventions across aggregations. Tests must assert the
intended domain meaning: a mathematically correct interval overlap may still
misrepresent flexible attendance. Resolve or state such assumptions before using
them to block an action. Label simulated records and simulated service behavior
in the experience where they could otherwise be mistaken for real information.

## Evidence and repair loop

Capture images or frames before changing a demonstrated visual defect when useful
for comparison. For user review, share actual accessible artifacts rather than
only describing an internal tool preview. Label a synthetic reconstruction as
such; it is not a screenshot of the application. Do not ask the user to perform
routine checks available in the current environment.

Review real content: longest plausible headings, populated and empty states,
overflow, scrolling and navigation. Use representative data rather than inventing
business claims. Do not reduce test content to make a weak layout look acceptable.
Maintain user authorization boundaries for external actions during testing.

Record executed checks, rendered observations, subjective aesthetic judgments
and remaining limitations separately. A black capture is a symptom: compare an
independent capture path, exported frame or live renderer before calling it a
capture artifact. A static pose does not verify the continuous experience.
Do not silently discard diagnostic flags that challenge the delivered result.

In delivery, identify the flows, sizes and states actually inspected and material
gaps, including checks selected earlier that could not run. Distinguish source
inference from reproduced behavior. Tool or environment limitations constrain
the verification claim; they do not turn an untested result into a pass.

Fix a concrete defect at its cause, then repeat the affected check. Stop broadening
testing after the relevant checks pass unless new changes or evidence justify it.
Human taste review can improve the result; it is not a substitute for correcting
known clipping, broken input or failed export. Never assert universal artistry,
perfection or compatibility from a single showcase.
