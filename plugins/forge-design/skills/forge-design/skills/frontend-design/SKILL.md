---
name: frontend-design
description: "Intentional interface aesthetics for new visual languages and creative brand extensions"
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

# Frontend design

## Stack selection

Apply the aesthetic guidance to the selected stack's real components and
styles. Use its themes/resources, layout primitives, transitions and accessible
controls; CSS variables and CSS animations are the web implementation, not a
requirement for SwiftUI, Compose, Flutter, React Native, Qt or XAML. Preserve
platform navigation, safe areas, font scaling and input conventions while making
the requested design distinctive. Deliver target-stack code and integration.

## Interface art direction

Read [Art direction](../../references/art-direction.md) for reference analysis,
concept development, composition, typography, color and critique. Apply it to
new designs and brand extensions; preserve fixed brand elements in reproduction.

Choose an aesthetic that serves the content and audience. Minimal, maximal,
editorial, playful, organic or industrial languages are possibilities, not a
requirement to pick an extreme. Express one coherent idea through hierarchy,
proportion, image treatment and interaction. A quiet interface can be memorable.

- Render actual text before fixing typography. Choose by language coverage,
  role, voice and loading constraints; one family or system type can work.
  Check long headings, paragraphs, numbers, small labels and narrow wrapping.
  Try increased text size on the narrowest view. Inspect the actual word
  breaks, including mastheads alongside artwork. Reflow nearby decorations
  before squeezing a title into a clipped or single-letter final line.
- Give colors semantic and expressive roles. Judge distribution alongside real
  imagery; strong accents are useful where attention is warranted, not everywhere.
  Check text contrast, focus, selection, errors and theme variations.
- Establish reading order, alignment, grouping and rhythm before decorative
  detail. Asymmetry, overlap and broken grids need a purpose and responsive
  behavior. Equal cards are appropriate only when equal hierarchy is intended.
- Motion can clarify state or supply a requested artistic moment. Use the stack's
  native animation facilities; preserve focus, interruption and reduced motion.
  Stillness is valid. Do not add entrance choreography by default.
- Texture, gradients, shadows and layered surfaces should support the concept.
  Solid backgrounds can be the strongest choice. Do not add effects simply to
  demonstrate technical capability or avoid repeating an appropriate language.

Maintain consistency across related screens. Explore different coherent systems
when alternatives are requested, then preserve the selected direction. Adjust
implementation complexity to the actual design, reusing the project's components
and dependencies. Deliver a running interface and inspect its real states using
[Visual verification](../../references/visual-verification.md).

For recurring work, give space and emphasis to the active item, its outcome,
and the next meaningful action. A blocking decision or failed step changes
the visual priority. When reflow, navigation or a collapsed panel conceals
details, preserve a concise status and a direct way to reach the relevant
item. Where a decision has consequences, show what it affects and what changes
if the user proceeds before putting the action in front of them.
