---
name: create-design-system
description: "Skill to use if user asks you to create a design system or UI kit"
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

# Create design system

## Stack selection

Create the design system in the target's actual component and theme formats:
React/TSX, Vue/SFC, Svelte, Angular, Flutter widgets/themes, SwiftUI views/resources,
Compose composables/themes, Qt/QML, XAML or the existing project's conventions.
For a faithful complete extraction, enumerate and cover the source-defined token,
component, variant and screen inventory. For a scoped system, track the requested
subset and preserve that boundary. Preserve exact source values, semantic aliases,
theme modes, assets, accessibility and behavior wherever they are in scope.
Use native previews/catalogs for specimens and kits; document the public contracts
and brand guidance. The automatic compiler, CSS-only token entrypoint, `.d.ts`,
`@dsCard`, `_ds_bundle.js` and starting-point tags below apply only to their actual
browser host. Ordinary projects use their real exports, build and preview conventions.
Honor the requested public API and file structure. Several named exports can
share a module when the target supports it. Verify a consuming example using
the public exports in the actual build.

For a standalone React library, import the documented named exports into a
clean consumer, load the published token and component styles, and build the
specimen with the declared dependencies. Exercise every requested state in
each theme, including keyboard focus and errors. Skip the host compiler
instructions below unless that compiler actually processes the project.

## Direction and verification

Distinguish faithful extraction from a new or extended design system. For the
latter, use [Art direction](../../references/art-direction.md), then validate
real text, imagery and relevant component states with
[Visual verification](../../references/visual-verification.md). Existing brand
constraints guide invention rather than prohibiting it. The reproduction rules
below preserve official assets; original icons/illustration may be authored for
an authorized new system, clearly distinguished from official brand assets.

## Original browser / host recipe

Design system creation instructions:
In this browser-host workflow, design systems can contain typography and color
guidance, brand assets, tokens, reusable components, or representative product
screens. Include the parts the source and brief support; none is a required
category when it falls outside the requested scope.

No need to invoke the create_design_system skill; this is it.

An automated compiler reads this project, bundles the components into a runtime library, and indexes the styles. It discovers everything from file content and sibling relationships — not from folder names — so the only fixed location is:

- `styles.css` at the project root (or `index.css` / `globals.css` / `global.css` / `main.css` / `theme.css` / `tokens.css` — first match wins). This is the global-CSS entry point; consumers link this one file. Keep it as a list of `@import` lines only. Everything it transitively `@import`s is shipped to consumers; `@font-face` rules anywhere in that closure declare the webfonts.

Organize everything else however suits the brand. A sensible default layout (use it unless the attached codebase or brand has its own convention):

- `tokens/` — CSS custom properties, one file per concern (`colors.css`, `typography.css`, `spacing.css`, …), each `@import`ed from `styles.css`.
- `components/<group>/` — reusable React UI primitives.
- `ui_kits/<product>/` — full-screen click-through recreations of real product views.
- `guidelines/` — foundation specimen cards and deeper-dive prose.
- `assets/` — logos, icons, illustrations, imagery.
- `readme.md` (root) — the design guide and manifest.

What the compiler looks for, regardless of path:
- A **component** is any `<Name>.jsx` / `<Name>.tsx` (PascalCase stem) with a sibling `<Name>.d.ts` in the same directory. Add `<Name>.prompt.md` alongside, and one `@dsCard`-tagged `.html` per directory (its first line is `<!-- @dsCard group="…" -->`; details under "Components" below).
- A **token** is any `--*` custom property declared under `:root` (or a single-selector theme scope) in a file reachable from `styles.css`.
- A **font** is any `@font-face` rule in that same closure; its `src: url(…)` targets are the binaries shipped to consumers.

Use this checklist for the relevant source material and requested scope; skip steps that do not apply:

- Inspect the source materials relevant to the requested products and scope. Build a high-level understanding of their context, representative copy and core screens, and find existing design-system definitions where available.
- Create a readme.md (root) with the high-level understanding of the company/product context, the different products represented, etc. Mention the sources you were given: full Figma links, GitHub repos, codebase paths, etc. Do not assume the reader has access, but store in case they do.
- In a host that exposes `set_project_title`, use a short name derived from the brand/product (e.g. "Acme Design System").
- If slide decks are in scope, inspect them with an available presentation reader and extract relevant assets or text as needed.
- Explore the codebase and/or figma design contexts and write the token CSS files — CSS custom properties on `:root`, both base values (`--fg-1`, `--font-serif-display`) and semantic aliases (`--text-body`, `--surface-card`). Copy any webfonts/ttfs into the project and write the `@font-face` rules in a CSS file. Then write the root `styles.css` as a list of `@import` lines only (never inline rules there) that reaches every token and font-face file.
- Explore, then update readme.md with a CONTENT FUNDAMENTALS section: how is copy written? What is tone, casing, etc? I vs you, etc? are emoji used? What is the vibe? Include specific examples
- Add a VISUAL FOUNDATIONS section to the readme that records source-backed and task-relevant choices such as type, color, spacing, imagery, surfaces, motion and interaction. Distinguish observed rules from new decisions, note meaningful unknowns, and do not invent a treatment just to fill a category.
- If a source font is unavailable, choose a suitable fallback and disclose the substitution when it affects fidelity. Ask for the original only when exact font matching materially affects the requested result.
- Create enough focused foundation specimens to make the relevant tokens and relationships reviewable. Choose their number, dimensions and grouping for the actual content; split them only when that improves comparison. In the compatible host, tag each specimen with the documented `@dsCard` metadata so the Design System tab can render it.
- Copy relevant original assets into `assets/`. For a faithful reproduction, do not invent or approximate an official logo; render the brand name in plain type where needed and note when the source contains no mark. If creating a new identity is in scope, a new mark may be designed and must be identified as original rather than official. Document the icon approach actually present in the source; for a new or extended system, select or create one that fits the brief and record its provenance. Add only imagery that serves the requested system.
- Prefer the project's existing icon assets or dependencies. If none fit, choose an available icon approach that suits the target; use an external library only when authorized and supported, and disclose substitutions. Do not add a CDN or package merely to avoid a small original asset.
- When reusable components are in scope, author those needed for the requested system (see Components). In the compatible host, each component directory's card HTML carries `<!-- @dsCard group="Components" … -->` on line 1.
- Create UI kits for the products and screens included in the brief, or when a kit is needed to demonstrate the requested system. Do not generate one for every discovered product by default; verify each kit that is in scope.
- If a slide template is in scope, create relevant sample slides in their own directory and match its format and visual language. Do not create samples when none are requested or useful. In the compatible host, tag each slide HTML with `@dsCard` and a viewport matching the chosen slide dimensions; do not force a 16:9 frame.
- Tag each UI kit's index.html with `<!-- @dsCard group="<Product>" viewport="<design width>x<above-fold height>" -->` — the declared height caps what's shown, so pick the portion worth previewing.
- Update readme.md with a short "index" pointing the reader to the other files available. This should serve as a manifest of the root folder, plus a list of components, ui kits, etc.
- Include a `SKILL.md` when the user requests reusable brand guidance or the target host expects one.
- In the compatible host, the Design System tab shows registered cards. Report the created scope and material caveats concisely; complete relevant checks first and do not promise perfection.

Components for the compatible host compiler
- These are the product's reusable UI primitives. When the user asks for a faithful, complete extraction, use the source-defined inventory and report any families that cannot be completed. For a scoped system or new direction, include only components needed by the brief and recurring product interactions. Do not require a standard component set; group components only as much as helps the project.
- Enumerate the source inventory when completeness is in scope. Otherwise, track the requested subset and preserve that boundary. If a required family cannot be completed, state what remains and why.
- Each component is one file `<Name>.jsx` (or `.tsx`) with `export function <Name>(props) {…}` — a named, PascalCase export; that name becomes the public API and the literal `export` keyword is required so the bundler picks it up. Keep them self-contained: import React only, reference styling via the CSS custom properties (no CSS-in-JS libs, no npm packages). Siblings may import each other with relative paths.
- In the same directory, write `<Name>.d.ts` with the props interface — the sibling `.d.ts` is what gives a component its props contract, adherence rules, and starting-point eligibility; a `.jsx` without one is still bundled and exported under the namespace but gets none of those — and `<Name>.prompt.md` (first line is a one-sentence "what & when", then a small JSX usage example, then notable variants/props).
- In the compatible host, each component directory needs one `@dsCard`-tagged HTML specimen for the compiler. Follow its template and show the states or variants relevant to that component; do not add decorative variants just to make the card dense.
- Do NOT write `_ds_bundle.js`, `_ds_manifest.json`, `_adherence.oxlintrc.json`, or a barrel `index.js` — those are generated automatically.

Starting points
- Consuming projects show a "Starting Points" picker that lets users seed a new design with a component or screen from this system. Entries are opt-in via a tag — separate from `@dsCard` (which populates the Design System tab).
- To mark a component: add `@startingPoint section="<group>" subtitle="<one line>" viewport="<WxH>"` to the JSDoc on its `<Name>.d.ts` props interface. The picker thumbnail is that directory's `@dsCard`-tagged HTML, so make sure it renders sensibly at the declared viewport.
- To mark a screen: add `<!-- @startingPoint section="<group>" subtitle="<one line>" viewport="<WxH>" -->` as the first line of the HTML file. The screen itself is the thumbnail.
- When the user says "create a starting point `<X>`" (or "add `<X>` as a starting point"), write an HTML file with the `<!-- @startingPoint section="…" -->` comment as its first line — any `.html` in the project with that tag is indexed. `ui_kits/<x>/index.html` is the conventional home but not required.
- When the user asks to remove or retitle a starting point, edit the tag. When they ask to change a thumbnail, edit the `@dsCard`-tagged HTML in that component's directory (component) or the screen HTML itself.

UI kit details:
- A faithful UI kit approximates the in-scope product screens and interactions at high visual fidelity; a kit for a new direction demonstrates that system instead. Kits focus on screens, while components remain reusable primitives. Use source code or available structured design context when accessible, and label any mock behavior or missing source information.
- Select the screens needed to show the product and requested system; use only the number required to represent the relevant flows. Iterate against the actual source and rendered result until the in-scope screens are coherent.
- Figure out the core products from this company/codebase. There may be one, or a few. (e.g. mobile app, marketing website, docs website).
- Include only product surfaces present in the source or requested in the brief; these kits are not an invitation to add unrelated pages or flows.
- Make the kit interactive only for in-scope behaviors that benefit from demonstration. Clearly present mocked behavior as a demo; do not add unrelated screens or imply a real backend action.
- For a faithful kit, match the observed source as closely as the available evidence allows while implementing components in the target project rather than copying source code. For a new direction, follow the brief and selected concept.
- In a faithful complete kit, cover every source-defined component family in the requested scope. In a scoped kit, include only components needed by the selected screens and flows; abbreviate repeated content when that preserves the interaction being shown.
- For a faithful kit, reproduce the supplied product design and label missing source material. For an authorized new or extended system, design the kit to express that direction rather than pretending it came from an existing product.

Guidance
- Run independently without stopping unless there's a crucial blocker (E.g. lack of Figma access to a pasted link; lack of codebase access).
- For faithful extraction, preserve the source's icon assets and semantics. For new work, choose existing, generated or original iconography that fits the brief; do not present a substitute as a source asset.
- Prefer source code or structured design context over screenshots for faithful extraction. If those sources are unavailable, use screenshots as evidence with their limits stated; use only tools exposed by the current environment.
- The attached kit is the ground truth. When its values differ from the published conventions of a component library it resembles (shadcn, MUI, etc.), the kit wins. Copy exact numeric values — paddings, radii, font sizes, line-heights — from the source; never round or snap them to a 4/8-px grid or a framework default. If the kit says 5px, write 5px, not 4px.
- Do not treat familiar motifs such as colored gradients, emoji cards or accent-border cards as defaults. They remain available when the brief, source or chosen direction supports them.
- Inspect SVG source only when its geometry, variants or styling affect the requested work; if it is a supplied asset used as-is, copy and reference it without unnecessary source parsing.
- When an available Figma integration exposes structured design context or variable inspection, use it to inspect relevant components and variables. Otherwise work from accessible references and disclose uncertainty.
- If a source required for a faithful result is inaccessible, report exactly what could not be inspected and ask for access or a reattachment before claiming completeness. Do not infer component names, structures or values from unreadable material; continue with independent in-scope work only when it does not depend on that source.

Optional brand skill

Only create a `SKILL.md` for requested reusable brand guidance or when the
host requires it. Adapt the following example to the target's conventions.
Use the exact filename and case of the guide you shipped.

```
---
name: {brand}-design
description: Use this skill to generate well-branded interfaces and assets for {brand}, either for production or throwaway prototypes/mocks/etc. Contains essential design guidelines, colors, type, fonts, assets, and UI kit components for prototyping.
user-invocable: true
---

Read the readme.md file within this skill and inspect other relevant files.
For visual artifacts, use a preview or export format supported by the selected host and request; for production code, follow the target project's stack and integration conventions.
If the user invokes this skill without further guidance, infer a useful next step from the available context and ask only about missing choices that would materially affect the result.
```
In hosts that expose a Design System file type in the Share menu, mention it when relevant to sharing the result with the user's organization.
