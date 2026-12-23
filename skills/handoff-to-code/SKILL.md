---
name: handoff-to-code
description: "Developer handoff package"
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

# Handoff to a developer or coding agent

## Stack selection

Package the files actually created in the chosen stack, including native or
framework components, themes, routes, assets and any separate previews. State the
implementation language/platform and whether each file is a design reference,
prototype or production change. Reuse matching target components when appropriate;
do not instruct the developer to recreate existing target-stack implementation
from HTML. Include integration/build steps, state ownership, screen IDs, native
units, platform behavior and known gaps. An HTML preview is optional and clearly
labeled when it exists.

Verify the package after extracting it into a clean directory. Check that
documented entry points and relative imports resolve there. Build with the
declared dependencies and exercise a representative state change. Identify
any dependency on a local environment, network service or excluded asset.

## Original browser / host recipe

Create a comprehensive handoff package so a developer or coding agent can implement this design in a real codebase.

### Steps

1. **Create a handoff folder** in the project directory:
   ```
   mkdir -p <project-folder>/design_handoff_<feature-name>/
   ```
   Use a descriptive feature name derived from the design (e.g., `design_handoff_onboarding_flow`, `design_handoff_settings_redesign`).

2. **Create a README.md** in the handoff folder with the following sections:

#### README.md Structure

```markdown
# Handoff: <Feature Name>

## Overview
Brief description of what this design is for and what it accomplishes.

## About the Design Files
Describe each file by its intended use. For reference-only HTML, explain
how to reproduce the behavior in the target project's framework. For existing
target-stack code, document its exports, dependencies, integration and remaining
work. Distinguish compiled previews from the components that produce them.

## Fidelity
State clearly whether the mocks/prototypes created in this conversation are:
- **High-fidelity (hifi)**: Detailed visuals and interaction states. Document any differences from production and the fidelity actually checked.
- **Low-fidelity (lofi)**: Wireframes or rough layouts showing structure and flow. The developer should use these as a guide for layout and functionality but apply the codebase's existing design system for styling.

## Screens / Views
For each screen or view in the design:
- **Name**: What this screen is called
- **Purpose**: What the user does here
- **Layout**: Detailed description of the layout (grid structure, flex directions, widths, heights, margins, padding)
- **Components**: List each UI component with:
  - Position and size
  - Colors (exact hex values if hifi)
  - Typography (font family, size, weight, line-height, letter-spacing)
  - Border radius, shadows, borders
  - Hover/active/focus states
  - Content/copy (exact text used)

## Interactions & Behavior
- Click handlers and navigation flows
- Animations and transitions (duration, easing, properties)
- Hover states
- Loading states
- Error states
- Form validation rules
- Responsive behavior (if applicable)

## State Management
- What state variables are needed
- State transitions and their triggers
- Any data fetching requirements

## Design Tokens
List all design values used:
- Colors (with hex values)
- Spacing scale
- Typography scale
- Border radius values
- Shadow values

## Assets
List any images, icons, or other assets used in the design and where they came from.

## Files
List the HTML/CSS/JS files in the project that contain the design, so the developer can reference them.
```

3. **Copy relevant design files** into the handoff folder (the HTML prototypes, any component files, etc.)

4. **Deliver the verified handoff** as a folder or ZIP using the available file delivery path and the requested format.

### Important Notes

- Be extremely precise about measurements, colors, and typography — the developer will rely on this documentation
- Identify the source of truth and distinguish reference files, prototypes and reusable implementation.
- If the design uses third-party brand assets, mention that implementation should follow the existing brand system and usage requirements.
- Include screenshots only when requested. Keep QA captures separate by default.
- Write for someone who did not see the conversation. For reference-only designs, explain what to implement. For working target-stack code, identify the reusable source, integration steps, verified behavior and remaining production work.
