# Agent frontend baseline and intervention

## References

Bloks describes a workspace with agent contacts, roles, per-agent identity
and bounded participation inside rooms. This supplied coordination and
approval patterns for the domain review. [Bloks](https://bloks.dev/)

The name OpenBot refers to at least two plausible products. The desktop
application at openbot.run documents editing instructions before saving,
queued work, and a readable record of model fallback. CopilotKit's separate
OpenBot shows work history and consequential decisions in the conversation.
Both informed the domain review. The brief does not identify which product
the user meant. [OpenBot at openbot.run](https://openbot.run/) ·
[OpenBot by CopilotKit](https://open.bot/)

OpenMausBot is associated with the MausBot documentation. Its bot settings
cover identity, instructions and engine setup. This informs expectations
for durable, inspectable settings for each agent. [MausBot bot setup](https://docs.openmausbot.com/docs/getting-started/first-bot)

## AF-B01 · Fieldwork control

The executor received the natural brief and Forge
`056794f4cedae9a3e995a11cf3d993c57ab1c1f5` in a fresh GPT-6.2 Sol medium
context. Implementation is static HTML, CSS and JavaScript with
browser-local state and a deterministic task simulator. Authoring took
around ten minutes. Tokens were unavailable. The artifact uses original
visuals, with a large agent identity panel and chromatic symbols that
persist per profile.

Independent Chromium 147.0.7727.15 runs exercised desktop 1440×900 and
mobile 390×844. They verified create/edit, avatar palette and symbol,
work style and autonomy, useful duplicate-name recovery, modal focus
return, chat, approval, pause/resume, stop, persistence and active scope
across two agents. Nine grouped checks passed at desktop and eight on
mobile. The desktop-only check took a seeded run through completion.
Both widths avoided page overflow, browser errors and external requests.
The author additionally exercised redirection and a touch layout.

The review offers an action to stop the whole run. Declining a single
step is outside that flow. Simulated tasks have discrete progress rather than a
stream of partial reply text. It keeps the latest task per agent. The
profile is visually prominent and the desktop view keeps activity next
to the conversation. On mobile the jump to Task activity is available
near the top. It does not announce that a decision is pending. The
status starts around y=993 and the approval control around y=1354 in an
844-pixel viewport. This is AF-01, a state-priority defect in the layout,
despite the absence of horizontal overflow and the reachable lower
panel. AF-02 is the wording of the review. The review box says to review
the proposed direction, while the actual tentative findings are in a
separate conversation panel.

## Intervention and comparison

The two shared references now ask frontends to emphasize the active item,
its outcome and the next action. If reflow or a view change conceals
details, they ask for enough status and navigation to identify the item
and get back to it. For consequential actions they ask for the actual
target and effect. A matching risk row verifies scope after switching
views and checks late updates after cancellation or recovery.

The change does not choose a layout, palette, controls or stack.
The candidate snapshot is
`849d496374a8a3b3566340ad6cd7cc037f8aff6e`. The primary brief is identical
across the two independent runs. The workshop and radio briefs were
frozen before inspecting the candidate, and each uses a fresh executor.
Raw captures, workflow outcomes and the full original briefs are in the
evaluation package. The visual judgment describes the tested views and
awaits Marcelo's own aesthetic review.
