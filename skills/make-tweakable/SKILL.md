---
name: make-tweakable
description: "Add in-design tweak controls"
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

# Make tweakable

## Stack selection

Implement a small set of requested/high-impact controls with the target stack's
state, bindings and form primitives. Reuse the host props overlay or compatible
browser `tweaks-panel.jsx` when available; for native or another framework, use
existing controls and the same value/variant/feature-flag behavior. Update one
source of state, persist only where supported, and hide controls completely when
tweaks are off. Do not promise host source write-back or import React/Babel solely
to obtain a panel in another stack.

## Original browser / host recipe

Make sure your design supports Tweaks. If the user tells you what to make tweakable, do that. If not, pick a few high-impact values — key colors, a layout variant, a feature flag, headline copy. Keep the Tweaks panel small and tasteful; hide it completely when Tweaks is off.
