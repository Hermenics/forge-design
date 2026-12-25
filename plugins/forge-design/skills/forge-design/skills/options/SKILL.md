---
name: options
description: "Present multiple design options as a vertical stack of anchored turns"
metadata:
  original-user-invocable: "false"
---

Before using this recipe, read the [parent skill](../../SKILL.md),
[runtime compatibility](../../references/runtime-compatibility.md), and
[stack selection and adaptation](../../references/stacks.md) unless already
loaded. Resolve bundled resources relative to the parent skill. Stack selection
has precedence in every target, including browser frameworks. Use the original
browser/host recipe only where its renderer, tooling and host assumptions match;
HTML, React, CSS, CDN and host-tool requirements are conditional. Keep the
medium-specific design and behavior guidance in the selected implementation.

# Options

## Stack selection

Keep stable turn and option IDs, newest exploration first, prior turns intact,
visible labels and references between options in every stack. Implement the
comparison view with the target's components, list/grid layouts and actual
navigation or scroll behavior. In ordinary HTML, keep native fragment links to the
outer option elements and verify that each link reaches its intended content.
Only a compatible editor supplies the `helmet` wrapper and canvas metadata.
Use supported identifiers and navigation on native platforms. Do not introduce a WebView or browser canvas solely to
show options. Preserve the brief's fidelity and actionable follow-ups.

## Compare directions

Use [Art direction](../../references/art-direction.md) to develop alternatives
as coherent hypotheses. Compare the same content and supported size/state so
one option is not favored by a shorter title or missing error state. State the
concept and tradeoff of each. Mixing parts requires a new coherence check, not
literal concatenation. The number of options follows the brief and meaningful
alternatives, not an arbitrary quota. Preserve identifiers and prior rounds.

## Original browser / host recipe

Present multiple design options as a vertical stack of turns — each turn of options is its own `<section>`, newest turn at the **top**, and every option gets a stable `{turn}{letter}` id (`1a`, `1b`, `2a`…) that the user references back in chat and you cross-link between turns. In an editor that implements this canvas mode, include `<meta name="design_doc_mode" content="canvas">` in `<helmet>` to enable host pan and zoom. For ordinary HTML, use semantic sections, native links and a responsive layout. The wrapper and direct-child rules below are specific to the editor.

**How to write it** — put one `<style>` block in `<helmet>`, then one `<section class="dv-turn">` per turn as a **direct child of the root** (right after `</helmet>`, no wrapper). When the user asks for another round, **insert the new section ABOVE the existing ones** so the latest work sits at the top; never reorder, renumber, or delete earlier turns.

```html
<helmet data-dc-atomics><meta name="design_doc_mode" content="canvas"><style>
body{margin:0;background:#f0eee9;font-family:system-ui,sans-serif}
.dv-turn{padding:40px 44px 32px;border-bottom:1px solid rgba(0,0,0,.08);scroll-margin-top:16px}
.dv-thd{display:flex;align-items:baseline;gap:10px;margin:0 0 20px}
.dv-tid{font:600 10px ui-monospace,Menlo,monospace;padding:3px 7px;background:#1a1a1a;color:#fff;border-radius:4px;text-decoration:none}
.dv-tname{font:600 13px/1.2 system-ui,sans-serif;color:#1a1a1a}
.dv-opts{display:flex;flex-wrap:wrap;gap:28px;align-items:flex-start}
.dv-opt{flex:none;display:flex;flex-direction:column;gap:9px;scroll-margin-top:16px}
.dv-oid{font:600 10.5px ui-monospace,Menlo,monospace;padding:3px 7px;background:rgba(0,0,0,.08);color:#1a1a1a;border-radius:5px;text-decoration:none}
.dv-olabel{display:flex;align-items:baseline;gap:8px;font:400 11px/1.3 system-ui,sans-serif;color:rgba(0,0,0,.55)}
.dv-card{max-width:100%;background:#fff;border:1px solid rgba(0,0,0,.08);border-radius:8px;box-shadow:0 1px 3px rgba(0,0,0,.06);overflow:hidden}
.dv-opt:target .dv-oid{background:#2a78d6;color:#fff}
.dv-next{margin:22px 0 0;font:12px/1.5 system-ui,sans-serif;color:rgba(0,0,0,.5)}
</style></helmet>
<section class="dv-turn" id="t2">
<div class="dv-thd"><a class="dv-tid" href="#t2">2</a><span class="dv-tname">Riffs on <a class="dv-oid" href="#1b">1b</a></span></div>
<div class="dv-opts">
<div class="dv-opt" id="2a"><div class="dv-olabel"><a class="dv-oid" href="#2a">2a</a>Tighter spacing</div><div class="dv-card" style="width:360px">…design…</div></div>
<div class="dv-opt" id="2b">…</div>
</div>
<p class="dv-next">Try next: "more like <a class="dv-oid" href="#2a">2a</a> but with the serif from <a class="dv-oid" href="#1c">1c</a>" · "make <a class="dv-oid" href="#2b">2b</a> full-bleed" · "new directions"</p>
</section>
<section class="dv-turn" id="t1">…turn 1, unchanged…</section>
```

**Rules:** turn section ids are `t1`, `t2`, `t3`…; option ids are `1a`, `1b`, `2a`… and go on the option's **outermost** element (`.dv-opt`), never on the badge — so `#1b` scrolls the whole option into view. Ids are stable forever, never reused or renumbered. Options within a turn sit side-by-side in a wrapping row; don't hand-roll your own pan/zoom — the host canvas provides it. **Every** option-id reference in the file — turn heading, option label, `.dv-next` line, any prose — is an `<a class="dv-oid" href="#1b">1b</a>` link, never a bare `1b`; in your chat replies, just write `1b`. End each turn with a one-line `.dv-next` of 2–3 plain-English follow-ups the user could paste into chat. Size each `.dv-card` to its content (explicit width is fine); don't use `height:100%`.
