# Agent frontend candidate and generalization

Three new executors used the frozen Forge snapshot
`849d496374a8a3b3566340ad6cd7cc037f8aff6e`. They received either the
same natural agent-workspace brief as the control or one of two frozen,
unrelated briefs. Each ran GPT-6.2 Sol at medium effort in a fresh
context. The added design guidance consists of a short paragraph and
one verification row. It does not prescribe a visual composition.

## AF-B01 · Signalroom candidate

Signalroom uses HTML, CSS and vanilla JavaScript, a locally generated
orbit image and browser storage. The executor took 10m 56s. The design
allocates a narrower identity panel on mobile and uses an activity
control that includes the selected run's state. In the evaluator's
390×844 view, the initial approval badge started around y=349 and
opened the actual review in one activation. Fieldwork's status badge
was around y=993 in the same viewport. Fieldwork did have a reachable
shortcut to activity. This is a comparison of the two observed
implementations, with one execution per arm.

Signalroom's decision asks whether to proceed with the named simulated
step and identifies the run. Both versions allow stopping a pending
run. Neither separates declining the step from stopping that run.
The named scope and directly signaled pending state address AF-01 and
AF-02 for this pairing. Both designs use orbit-like identity art and
conversation/activity panels. The pairing demonstrates improved state
discovery and explains where the shared product vocabulary persists.
It does not establish aesthetic superiority.

Independent Chromium checks passed in 1440×900 and 390×844. They covered
profile creation and editing, persistence of identity and behavior,
dialog focus and invalid input, chat, approval scope, stop-before-start,
pause/resume, reloading a stopped run, and preventing a late update.
Switching back to another agent revealed its own still-pending decision.
The desktop seed completed and posted the simulated result. The author
also checked redirection, a reload with a paused run, results while
viewing another agent, multiple approval behaviors and touch input.

The first evaluator attempt expected a different label on the completed
seed and timed out waiting for a network-idle state in the second viewport.
The retry asserted the actual simulated result label and waited for the
locally rendered interface, preserving the first run in the evidence.
The final run checked stable source hashes. Both views were free of
page overflow, uncaught JavaScript errors and requests outside loopback.
The demo retains one latest task per agent and uses deterministic
responses. The tests used Chrome. Browser and assistive technology
coverage is bounded by the evidence.

## AF-G01 · Benchshare

An independent workshop product uses a cream, green and ochre lending
desk layout, tool illustrations drawn on Canvas, a filterable inventory
and a durable loan log. It was built as a single HTML file with CSS and
JavaScript and took 6m 21s. Available, on-loan and repair states appear
next to each tool. The checkout and damaged return dialogs identify the
tool and loan. The mobile view moves the due and repair lists lower while
keeping status counts and a filter available near the top.

At 1440×900 and 390×844, the independent browser found a drill, verified
dialog focus and invalid borrower recovery, checked it out, looked up the
loan after reload, returned it as damaged and reopened the saved issue
after a second reload. It verified the tool remained held for repair.
There was no horizontal overflow, browser error or outside request.
An initial harness assertion looked for a custom alert instead of the
actual native validity message. The corrected test exercised that native
message without changing Benchshare. The author additionally tested
two-tab checkout serialization, malformed storage, normal return and
fallback region sizes. Key measured text/status contrast ranged from
6.25:1 to 13.93:1 in the author's evidence.

Loan changes and search operate on one local browser origin. The demo
has no cross-device synchronization or repair-clear workflow. The
benchmarks isolate product details and do not require a chat layout.

## AF-G02 · Airshift

A fresh radio-production run created Airshift with semantic HTML, CSS and
JavaScript in 9m 37s. It gives the studio clock, on-air segment and next cue primary
visual weight. The rundown and hour-clock graphic support editing. The
narrow layout places next-cue state near the top and keeps the late warning and take action
visible as the producer scrolls. The typography, navigation,
status color use and composition differ materially from the agent
workspace and workshop. The dense mobile schedule sometimes places
the cue time and title close together. The execution state remains
legible and the page has no horizontal overflow.

The independent browser observed the late cue around y=273 at 1440×900
and y=458 at 390×844. It advanced the simulation, rejected a zero-duration
edit then added a valid segment, verified the overbooked hour, reopened
the keyboard options, reordered the segment and took the expected
station ID on air. After reload, both live selection and the edited
order were present. The five grouped checks passed at each width. A separate touch check
scrolled 850 CSS pixels and confirmed the sticky warning remained in view.
The tests reported no uncaught app errors and no outside request.
The simulated clock and cue state are the product scope. The author also
checked exact-hour boundaries, drag reorder, midnight rollover, empty
state, and the sticky late warning with touch emulation.

## Resources and convergence

A single local Chromium 147.0.7727.15 sample loaded each app at
1440×900 in reduced-motion mode. Encoded body bytes came from browser
resource timing. Renderer samples measure four idle seconds with the
first stable view visible. They are descriptive samples under one
condition.

| Demo | Local requests | Encoded body bytes | JS heap (MiB) | Renderer task time in sample |
| --- | ---: | ---: | ---: | ---: |
| Fieldwork | 3 | 49,768 | 1.26 | 1.67 ms |
| Signalroom | 5 | 129,078 | 1.26 | 0.67 ms |
| Benchshare | 1 | 34,743 | 1.34 | 1.16 ms |
| Airshift | 4 | 47,407 | 1.34 | 2.60 ms |

The change adds 132 words across the two existing shared references.
The independent pairing gives a concrete difference in mobile decision
visibility. Two fresh domains demonstrated the same principle through
different structures, an inventory status with a targeted return action
and a broadcast cue with visible late state and a direct take action.
These are observed applications rather than a claim that the wording
produces a specific look. Browser engine coverage and the user's own
aesthetic review remain outside the measured sample.
