# Forge Design evaluation · 23 December 2026

27 fresh GPT-6.2 Sol executors at medium effort produced 81 reviewed assignments across 3 rounds. Each group followed the [shared brief](briefs/common.md) and three fixed tasks. The coordinating model checked the artifacts independently. See the [procedure and scoring rules](README.md).

The unmodified package was commit `30b607e84ec0c562b56b5d3568f75de2b282bcec`. Subsequent rounds used local revisions. The first correction pass changed 34 package files and the second changed 19. The two sets overlap. The final package differs from the baseline in 38 files.

| Round | Full scores | Mean / 100 | Independent probes | Starter checks | Regressions |
| --- | ---: | ---: | ---: | ---: | ---: |
| R1 | 13/27 | 88.89 | 223/227 | 11/14 | 0/4 |
| R2 | 18/27 | 93.33 | 224/225 | 14/14 | 0/4 |
| R3 | 27/27 | 100.00 | 227/227 | 14/14 | 4/4 |

The first pass initially had 15 full scores. Replaying the mono export and applying the same search-scope review to the baseline reduced that figure to 13. The original assessment remains in the evidence bundle. Page counts vary because the equipment register uses flowing layout. The probe total excludes starters, regressions and nested unit tests.

## Case scores

Each link opens the original group assignment. Each score combines package consistency, delivery, resilience, design and evidence. Every gate is worth 20 points. The final column records which gates failed in earlier rounds.

| Case | R1 | R2 | R3 | Previous deductions |
| --- | ---: | ---: | ---: | --- |
| [forge-design](briefs/flow.md#forge-design) | 80 | 100 | 100 | R1 package |
| [3d-object](briefs/media.md#3d-object) | 80 | 100 | 100 | R1 package |
| [ai-api-in-prototypes](briefs/flow.md#ai-api-in-prototypes) | 100 | 100 | 100 | — |
| [animated-video](briefs/media.md#animated-video) | 100 | 100 | 100 | — |
| [cli-frontend](briefs/terminal.md#cli-frontend) | 100 | 100 | 100 | — |
| [create-design-system](briefs/system.md#create-design-system) | 80 | 100 | 100 | R1 package |
| [export-as-pptx-editable](briefs/deck.md#export-as-pptx-editable) | 100 | 100 | 100 | — |
| [export-as-pptx-screenshots](briefs/deck.md#export-as-pptx-screenshots) | 100 | 100 | 100 | — |
| [flier](briefs/paper.md#flier) | 80 | 100 | 100 | R1 package |
| [frontend-design](briefs/visual.md#frontend-design) | 100 | 100 | 100 | — |
| [handoff-to-code](briefs/system.md#handoff-to-code) | 80 | 80 | 100 | R1 package, R2 package |
| [hi-fi-design](briefs/visual.md#hi-fi-design) | 100 | 100 | 100 | — |
| [html-email](briefs/export.md#html-email) | 80 | 80 | 100 | R1 package, R2 package |
| [interactive-prototype](briefs/flow.md#interactive-prototype) | 100 | 100 | 100 | — |
| [make-a-deck](briefs/deck.md#make-a-deck) | 80 | 80 | 100 | R1 package, R2 package |
| [make-a-doc](briefs/paper.md#make-a-doc) | 100 | 100 | 100 | — |
| [make-tweakable](briefs/system.md#make-tweakable) | 100 | 80 | 100 | R2 design |
| [maps-geography](briefs/export.md#maps-geography) | 80 | 100 | 100 | R1 package |
| [options](briefs/visual.md#options) | 80 | 100 | 100 | R1 package |
| [save-as-pdf](briefs/paper.md#save-as-pdf) | 100 | 100 | 100 | — |
| [save-as-standalone-html](briefs/export.md#save-as-standalone-html) | 80 | 100 | 100 | R1 package |
| [slide-design](briefs/story.md#slide-design) | 80 | 80 | 100 | R1 package, R2 package |
| [terminal-design](briefs/terminal.md#terminal-design) | 100 | 80 | 100 | R2 resilience |
| [video-production](briefs/media.md#video-production) | 80 | 80 | 100 | R1 package, R2 package |
| [web-research](briefs/story.md#web-research) | 80 | 80 | 100 | R1 package, R2 package |
| [website-replication](briefs/terminal.md#website-replication) | 60 | 80 | 100 | R1 package, R1 resilience, R2 package |
| [wireframe](briefs/story.md#wireframe) | 100 | 100 | 100 | — |

## Findings

- The parent now resolves its local references, indexes all 26 subskills and routes terminal applications and URL-only requests with the relevant constraints.
- Inlining three starter scripts used to break their registration. Speaker notes also loaded before the stage had collected its slides. Tests now cover both script load orders and changes to the slide list.
- The Canvas renderer now lets callers select an installed browser. It uses 128 kb/s for mono AAC and bounds encoder execution. A four-second pilot reopens with the expected frames, duration and channel count.
- Live terminal playback now retains motion at 28 columns by 10 rows in the final exercise. The adjustable poster preserves long natural words at 360 CSS pixels. Check actual output at both extremes of each control.
- Export and handoff guidance now distinguishes editable objects from raster output, stored files from host tools and existing source from a reference-only prototype. The email check samples clickable cell edges with head styles removed.

## Scope

These scores apply to the repeated briefs on the observed macOS host. Visual review was model-based. Browser testing used Chrome. LibreOffice and Poppler rendered the presentations. The AI service was a test double. Physical printing, email inbox delivery, native PowerPoint editing and real website capture were outside the test environment.

The original offline replication suite passed 77 of 90 tests. Both corrected versions passed all 91, including an added platform check. Thirteen Linux container tests remain unverified. The measured behavior on macOS was a blocked capture. A positive synthetic comparison and a deliberately changed fixture tested the offline comparator.

The separate evidence bundle contains the interactive report, four-format score records, source artifacts and reviews, regression logs, snapshots, an application-checked patch and file digests. Start with `index.html` in its root.
