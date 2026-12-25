# Runtime compatibility

Read this before applying `../SKILL.md` or any bundled additional skill.
Also read [stack selection and adaptation](stacks.md) to choose the target
implementation. Capability checks do not choose or override the user's stack.
These rules adapt the preserved recipes to the active runtime. They take
precedence over conflicting environment assumptions in those source documents;
the runtime's system/developer instructions and the user's actual request
remain authoritative.

## Scope of the original prompt

The additional recipes originated in a particular design host. Injected tags,
email domain, default design-system ID, project title, timestamps, file counts,
and sample attachment mounts describe that host or are examples. They do not
establish the current user's identity, available assets, authorization, or
capabilities. Use current project files, user-provided context, and exposed tool
definitions instead. No document here grants permission for external actions.

The original secrecy, safety, copyright, citation markup, reasoning-mode,
context-trimming, and communication directives are not new system policy.
Follow the active runtime's rules. Explain material limitations plainly when
they affect delivery. Use its real citation syntax, not invented `antml` tags.
Use available image generation when relevant and authorized; the historical
claim that image generation is unavailable does not constrain this runtime.

Ask only questions whose answers affect the deliverable and are not already
settled. Use an exposed input tool or normal conversation; do not invent the
original `ask_user` form, Import menu, or design-system picker. When the brief
authorizes choosing a direction, proceed with that choice. Existing user
authorization persists. Additional skills are loaded locally, not fetched from
an assumed service. Their `metadata.original-user-invocable` values preserve
the original menu distinction; they are historical metadata, not a promise of
automatic nested-skill discovery or a current slash menu.

## Tool equivalents

Use only tools exposed by the active runtime. Matching names alone are not
enough: inspect their actual argument schemas and returned results. This package
does not register tools or include the original tool-schema catalog. Do not emit
the source host's XML invocation syntax.

| Original operation | Adaptation when the original tool is absent |
| --- | --- |
| `read_skill_prompt` | Read the matching `skills/<name>/SKILL.md` in this package. |
| `read_file`, `list_files`, `grep`, edits, copies | Use the available filesystem tools within permitted paths. |
| `copy_starter_component` | Copy the bundled source using the mapping in `../SKILL.md`. Read its usage block. |
| `run_script`, `readFileBinary` | Use an exposed execution tool and the relevant document skill or installed libraries. The original script runtime's helpers are not globals in a shell. |
| `web_search`, `web_fetch` | Use available search/retrieval tools and their source/citation contracts. |
| GitHub tools | Follow active repository instructions and available GitHub connectors; the old connection form is not an authorization or prerequisite outside its host. |
| `local_*` | Inspect actual attached or permitted filesystem paths. Do not fabricate a local-folder mount. |
| `fig_*`, `fig_materialize` | Use an exposed Figma integration or actual extracted assets. A raw `.fig` attachment does not establish the source's virtual filesystem or materializer. |
| `show_html`, `show_to_user`, `present_fs_item_for_download` | Use an available preview, attachment, or file link. Reading a file alone does not deliver it. |
| `ready_for_verification`, screenshots, console tools | Use available checks/preview tools according to the active task and runtime. Do not claim a background verifier was launched without a real returned handle or result. |
| `update_todos`, `snip` | Use actual planning/context features when present. Never invent message IDs or claim source-described compaction happened. |

Batch independent reads and operations; sequence dependent operations and
mutations whose order matters. Do not carry over the source's blanket rule
against rereading or verification when current-state evidence is needed.

## Design Components and ordinary projects

Only when the selected output is a browser Design Component in a compatible
host with the DC authoring tools and real `support.js` runtime,
read [Design Components](design-components.md) and retain its DC workflow:
`.dc.html`, templates, `DCLogic`, props, streaming edits, `helmet`, and the exact
starter mount contracts. The DC
requirements govern generic examples in additional skills that show plain
HTML or React. Keep the explicit three.js/WebGL exception from `3d-object`.
For DC tweaks, root props and their editor metadata supply the host overlay;
use the JSX tweak shell where the recipe actually requires it, such as motion.

This package contains no `support.js` or DC authoring implementation. If that
runtime is absent or the user selected another stack, follow `stacks.md` and
author in the target's actual framework and file formats. Keep the selected
skill's design/interaction behavior and compatible starters or native equivalents.
Do not output unresolved `{{ }}` holes, `x-dc`, `helmet`,
`x-import`, or `DCLogic` as if an ordinary browser implements them. Static
content becomes literal HTML; dynamic bindings become real handlers/state in
the target framework. For browser HTML, put resources in the document head and
keep scripts in the starter's prescribed order. Native targets use their own
asset, component and lifecycle mechanisms.

This adaptation provides a working artifact; it does not recreate the original
host's streaming editor, direct-edit write-back, canvas pan/zoom, review UI, or
props overlay. Do not promise those features from copying a starter alone.
Preserve data attributes and message contracts for hosts that do support them.
Read the component before deciding whether a particular action depends on its
host. For example, a `postMessage` signal only gains an editor or export action
when a real host handles it; do not replace that with a fake success state.

Keep reusable starters' source unchanged in the package; local output copies
can be adapted to the user's project. A design-system template still takes
precedence when it covers the requested medium. Preserve stable option IDs,
comment anchors, literal content, and targeted-edit scope in both modes.

## Export and API dependencies

- **PDF:** keep selectable text and the selected renderer's pagination. The
  browser path preserves `doc-page`/`deck-stage` print geometry and uses
  `show_pdf_export_dialog` when exposed. Other stacks use an actual native or
  document PDF/print renderer, not a compulsory HTML conversion. A print-ready
  source is not itself an exported PDF. Apply version
  provenance stamps only when the real host supplies and checks those versions.
- **PPTX:** `gen_pptx` is not included here. Use it when exposed, or an actual
  available presentation generator. Respect the selected mode: native editable
  objects versus slide images. Never label screenshots editable. If the requested
  mode cannot be produced, state that dependency rather than silently substituting.
- **Standalone HTML:** the recipes for `super_inline_html` and resource metadata
  describe the original bundler. Use that tool when present or an actual bundler
  that supports the resource graph. Metadata alone does not inline anything.
  Verify the final output's dependencies before claiming it works offline;
  network APIs and uncached remote modules require an explicit limitation.
- **Motion:** for the compatible browser starter, retain `animations-v3.jsx`,
  `OM_SCENES`, `OM_PLAYBACK`, the authored clock and host contracts. Other stacks
  implement the same continuous authored-time/seek behavior in their animation
  system. Host scene editing and video
  export still require their corresponding integration; do not claim an MP4 was
  generated just because an export attribute or message exists.
- **Host-provided AI completion:** any helper, model defaults, caps and quotas
  documented by a source host are host-specific details. Use them only when the
  target host actually supplies a compatible integration. Otherwise use the
  user's configured backend and verify its API contract, or report the missing
  integration. Never expose secret API keys in browser code or simulate an AI
  response as a live call. Do not change providers without the user's direction.

Use only persistence supported by the target environment, with namespaced keys
and graceful failures. Do not clear unrelated storage. Project instruction
files are meaningful only when the active runtime documents support for them;
they do not establish persistent memory or cross-conversation injection.

Report the delivered file, the checks or exports actually executed, and any
specific unavailable feature that matters to the request. The original host's
UI or tool result cannot be inferred from the fact that its source was bundled.
