---
name: web-research
description: "Findings grounded in live web sources"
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

# Web research

## Stack selection

Keep the research and source trail independent of the UI stack. Present the
findings in the requested document/report format or the selected framework's
actual views with linked citations, dates, takeaways and provenance. For an
existing native dashboard, implement its components and chart/map primitives;
do not replace it with an HTML report. When the request is for a standalone
browser research artifact, the editorial HTML recipe below is appropriate.
Scale searches to the evidence needed and active runtime rules.

## Original browser / host recipe

Use the available search and retrieval tools to inspect the relevant
sources before presenting research findings.

- Break the question into verifiable claims. Vary search terms and source
  types where this can expose missing evidence or disagreement.
- Open primary sources and verify the relevant passage, date, version and
  units. For a narrow official lookup, prioritize the issuing authority.
  For a broad comparison, cover distinct perspectives and check for
  counterexamples. Stop when the relevant claims are supported or clearly
  qualified and further searches add no material evidence.
- Cross-check consequential empirical figures across independent sources.
  For a standard or official definition, verify the exact version, section,
  date, units and exceptions with its issuing authority. Related guidance from
  the same publisher can clarify the text but is not independent corroboration.
  When sources disagree, report the disagreement — don't average it
  away or pick silently.
- Keep the trail: note which source said what as you go, with URLs.

Epistemics in the deliverable:
- Attribute every substantive claim — inline, linked to its source.
- Date what you cite ("as of the 2024 filing…"); stale numbers
  presented as current are worse than no numbers.
- Separate what sources establish from what you infer, and say which
  is which. If the evidence is thin or conflicting, the report says
  so — a confident-sounding gap is the one failure mode to avoid.

Deliverable (unless the user asks for another format): a designed,
single-file HTML research report — headline takeaways up top, then
findings with their evidence, and a linked source list at the end.
Design it like an editorial broadsheet: strong typographic hierarchy,
pull quotes for key numbers, charts only where the data earns them.
