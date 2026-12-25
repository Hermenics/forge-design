---
name: ai-api-in-prototypes
description: "Integrate the user's selected AI provider into a prototype through a verified backend or host-supported client"
metadata:
  original-user-invocable: "true"
---

Before using this recipe, read the [parent skill](../../SKILL.md),
[runtime compatibility](../../references/runtime-compatibility.md), and
[stack selection and adaptation](../../references/stacks.md) unless already
loaded. Resolve bundled resources relative to the parent skill. Stack selection
has precedence in every target. Use host APIs only when the active runtime
documents and exposes them; examples from another host are not universal APIs.

# AI API in prototypes

Use the provider and integration selected by the user. First inspect the
project's configured client, backend route, and target runtime documentation.
For browser, native, or desktop apps without a verified host integration, call
the configured backend through its existing client. Do not invent a global API,
choose a different provider, or simulate a live response to work around a
missing integration.

Keep provider credentials on a server or in a genuinely secure runtime, never
in browser bundles or distributable app binaries. Handle loading, errors,
cancellation, and response states. Validate the real request/response contract,
including supported model selection, output limits, tools, streaming, and quotas
when they matter to the prototype.

```js
// Pseudocode: replace this with the project's verified client/API.
const result = await configuredAiClient.complete({
  input: "Summarize this: ...",
});
```

When the brief explicitly requests a test double, label the simulation in the
interface and keep fixtures separate from any live integration. For a
simulation-only prototype, implement the agreed interface with a local test
double and document how to start it. No provider credentials are needed.
Exercise
non-success responses, malformed payloads, cancellation followed by a new
request, and delayed results. Verify that the latest request still owns the
visible result and that retry uses the intended input. Render untrusted output
as text unless the brief requires a safely rendered format.

Before presenting the prototype, distinguish an executed provider call from a
static mock and report any unavailable integration that affects the result.
