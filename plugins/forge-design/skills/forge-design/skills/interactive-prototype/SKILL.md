---
name: interactive-prototype
description: "Working app with real interactions"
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

# Interactive prototype

## Stack selection

Implement the interactions the brief calls for as working components/screens in
the selected stack, with clear state ownership and feedback. Add loading, empty,
validation, error or disabled states when the corresponding flow exists; include
focus, back navigation and multiple steps where the flow uses them. Use the
stack's real state, event and navigation primitives; use its animation facilities
when motion serves the requested flow or design. On touch targets,
provide reachable press/gesture feedback and keyboard/safe-area behavior rather
than relying on hover. Integrate a real entrypoint or route; an HTML mockup alone
does not fulfill a framework/native request.

## Original browser / host recipe

Build a usable prototype with working actions, coherent state and honest
feedback. Use the project's existing stack; in React, use its established state
conventions. Implement validation for forms that exist and feedback for the
inputs the target supports. Add hover affordances, animation or multiple
navigation steps only when they fit the requested flow and improve it. Do not
invent actions or screens to make the prototype feel more complete.


## Verify the working flow

Use the risk-selected [verification checks](../../references/visual-verification.md#interactive-checks-by-risk)
for the actual flows and shared data. Exercise the primary flow and relevant
recovery/navigation, inspect the rendered states, repair defects and repeat the
affected checks. Report the executed scope and gaps; click-looking controls alone
are not a working prototype.
