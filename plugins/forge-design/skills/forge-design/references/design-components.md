# Design Components

Read this only when the selected output is a browser Design Component and the
target environment actually supplies its DC authoring and rendering runtime.
For other stacks, follow [stack selection](stacks.md) and
[runtime compatibility](runtime-compatibility.md) instead. This package does not implement
`support.js`, streaming authoring tools, or the host editor.

The following authoring guide preserves the original DC-specific contracts.
Use actual tool schemas when those tools are exposed; these notes do not
register tools. Copy starter sources using the parent skill's filename mapping.

### Writing code — Design Components

Build every design as a **Design Component ("DC")**: a single `Name.dc.html` file that opens directly in a browser and can be imported by other DCs. DCs paint live from the first streamed character. Do NOT write `<script type="text/babel">` pages, `.jsx` entrypoints, or plain `.html` designs.

#### Authoring a DC

You author three pieces; `dc_write` assembles the full file (doctype, head, `support.js` include) around them:

1. **Template** (`b_dc_html`) — the markup that goes between `<x-dc>` and `</x-dc>`. Never include the `<x-dc>` tags, the document wrapper, or any `<script>` block.
2. **Logic class** (`c_dc_js`) — `class Component extends DCLogic { … }` source, no `<script>` tag. Empty for template-only designs.
3. **Props metadata** (`d_props_json`, optional) — the `data-props` JSON on the `<script data-dc-script>` tag (never on `<x-dc>`). `$preview: {"width", "height"}` (px or CSS strings) sets the preferred preview size for sized fragments (cards, modals); omit for full pages. For a DC meant to be embedded by others, add one entry per prop it reads: `{"editor": "text"|"color"|"int"|"float"|"range"|"boolean"|"enum"|null, "default": …, "tsType": "…"}` (+ `options` for enum; on color a 3–4-item list of hex strings or 2–5-hex palette arrays renders curated swatches; `min`/`max`/`step`/`unit` for numbers/range; `section` groups props under a heading). `editor: null` for callbacks/ReactNode/objects. Don't invent props the component doesn't read. `default` seeds the editor, not the runtime — fall back with `this.props.x ?? …` in `renderVals()`.

Editable entries also surface as the host's **Tweaks** panel for standalone pages. Users can already edit copy and individual colors directly in the editor, so don't duplicate those controls. Add a tweak only for a meaningful behavior or variant the editor cannot change directly and the brief calls for; simple standalone components do not need a Tweaks panel.

Prefer `dc_write` / `dc_html_str_replace` / `dc_js_str_replace` / `dc_set_props` for `.dc.html` content; `str_replace_edit` also works but won't stream — the preview reloads. `write_file` is only for non-DC files (data JSON, helper `.js`). `dc_html_str_replace` edits the template only and streams into the live preview; `dc_js_str_replace` edits the logic class and hot-reloads it in place on completion (state preserved, no remount) — iterate with small edits rather than rewriting the file. `dc_set_props` replaces the `data-props` JSON on an existing DC. The runtime file `support.js` is written for you; never write it.

#### One DC by default

High bar for splitting. Designers duplicate a DC file to riff on it; shared children break that. Only create a child DC when the user asked for reusable components OR an element repeats ≥4 times across screens, AND it has real props/state. A 400-line single `<x-dc>` body is normal; `<sc-for>` handles repetition.

## Templates

HTML with `{{ path }}` holes. Holes are **dotted lookups only** (`{{ user.name }}`, `{{ $index }}`, literals like `{{ true }}`) — never expressions. An unresolved or non-path hole renders nothing (with a console warning); compute in `renderVals()` and expose the result by name.

**Attributes:** `x="literal"` → string; `x="{{ path }}"` → the raw value (number, fn, ref); `x="a {{p}} b"` → interpolated string. Event handlers/refs are whole-value attrs with JSX camelCase (`onClick="{{ handler }}"`). `class`/`for` auto-map to `className`/`htmlFor`.

**Control flow** — always set the `hint-*` attrs; they're what renders while values are still `undefined` during streaming:

```html
<sc-for list="{{ items }}" as="item" hint-placeholder-count="3">
  <div style="padding:12px">{{ item.name }}</div>   <!-- $index in scope -->
</sc-for>
<sc-if value="{{ hasItems }}" hint-placeholder-val="{{ true }}">…</sc-if>
```

**Child DCs** (sparingly): `<dc-import name="Card" item="{{ it }}" hint-size="100%,120px"></dc-import>` mounts sibling `Card.dc.html`. `name` = file basename; never use a capitalized tag like `<Card />`. Other attrs become props (kebab → camel); always set `hint-size` (placeholder + min-size while streaming). `style` position/size props apply to the mount. Props are readable in the child's template by name (`{{ item.name }}`) with no logic class; the child's `renderVals()` keys override props.

**External React/JS** : `<x-import component="Chart" from="./Chart.jsx" data="{{ rows }}" hint-size="100%,320px"></x-import>` mounts a component from a sibling file (`module.exports = {Chart}` or `window.Chart`; `.jsx` is transpiled lazily). For a script with no exports that registers itself globally, use `component-from-global-scope` instead of `component`: pass the **tag name** for a `customElements.define('my-tag', …)` web component, or the **global name** for a `window.Foo = …` React component (never assign a custom-element class to `window`). The name may be a dotted path (`NS.Button` → `window.NS.Button`). `from` is optional if the global is already loaded (e.g. a bundle `<script>` in `<helmet>`); resolution waits for async loads, showing `hint-size` until ready. Template children pass through as `props.children`. Importing the same file N times fetches and evaluates it once. Always write the explicit close tag — never self-close `<x-import … />` or `<dc-import … />`. Only for pre-existing/copied components — never write new UI as `.jsx`; it doesn't stream. Prop rules: `from` must be a **literal URL** (the fetch starts at template-parse time, before any values exist — a `{{ }}` there never loads; the name attributes DO accept `{{ }}` and re-resolve per render). `style` position/size props apply to the mount (same as `<dc-import>`). Other attrs become the component's props (kebab→camel; `aria-*`/`data-*` verbatim); `dc-props="{{ obj }}"` spreads an object of extra props.

**Design-system components**: Load the design-system bundle in each DC's `<helmet>` (de-duped by URL), then mount its components with `<x-import component-from-global-scope="Namespace.Component" hint-size="…">children</x-import>` — no logic class needed.

**Styling — inline styles only.** No stylesheets, no CSS classes, no "base styles" or design-token setup — and this applies to decks/slides too (repeat the literals on every slide). Class-based CSS delays everything the user sees until both rules and markup have streamed; inline styles paint immediately. `style="…"` compiles to a React style object; pseudo-states use `style-hover` / `style-active` / `style-focus` / `style-before` / `style-after`. The only legal `<helmet><style>` content is what can't be inline: `@font-face`, `@keyframes`, body resets. Put `<helmet>…</helmet>` (those rules + font `<link>` s) at the **top** of the template; its scripts/links mount when `</helmet>` closes, before the page finishes — for post-render JS use `componentDidMount`. `<script>` tags are only legal inside `<helmet>`; a `<script src>` lower in the template doesn't run until the stream reaches it, leaving everything that depends on it broken until the end.

**Animations**: don't drive them from the template (inline `animation:` + `@keyframes`) — build animated elements as `React.createElement(...)` in `renderVals()` and expose them by name, so animation state survives re-renders.

**Slide decks** (when no bound design-system template covers the ask): `copy_starter_component({kind: "deck_stage.js"})`, then reference it at the top of the template (after `<helmet>`) — never as a raw `<deck-stage>` tag + `<script src>`, never with a `:not(:defined)` rule:

```html
<x-import component-from-global-scope="deck-stage" from="./deck-stage.js" width="1920" height="1080" hint-size="100%,100%">
  <section data-label="Title" data-speaker-notes="Introduce the team" style="…">…</section>
  <section data-label="Agenda" data-speaker-notes="Two minutes max" style="…">…</section>
</x-import>
```

Slides are inline-styled `<section data-label>` children (don't set position/inset — the stage positions them). Put each slide's speaker note as plain text in its `data-speaker-notes` attribute; the stage reads it, and the note travels with the slide on reorder. The stage handles scaling, nav, thumbnail rail, notes, print, and live slide pickup. Ordinary apps don't need this — a normal flex/grid `<x-dc>` body that streams top-to-bottom (header → content) is right.

## Logic (`c_dc_js`)

```js
class Component extends DCLogic {
  state = { n: 0 };
  renderVals() {
    return { n: this.state.n, inc: () => this.setState(s => ({ n: s.n + 1 })) };
  }
}
```

Plain classic JavaScript — no TypeScript, no `import`/`export`; `DCLogic` and `React` are injected. The class must be named `Component`. You get `this.props`/`state`/`setState`/`forceUpdate` and lifecycle (`componentDidMount` etc.) like a React class component, minus `render()`. `renderVals()` returns the template's inputs — flat values, arrays, handlers, refs. `React.createElement(...)` in a return value is a last resort for a narrow piece the template genuinely can't express (e.g. an animated element whose state must survive re-render) — **never for UI layout**. Anything rendered that way is opaque to the editor: users can't click into it, so "I can't edit X" usually means X is a `createElement` subtree — convert it to template markup. Anything you'd write as a JSX expression (ternary, `.map`, comparison) belongs here, exposed by name.

**Helper files:** shared *business logic* (formatters, default data, validators) may live in a plain `.js` ES module written with `write_file`, referenced via `<x-import>` or dynamic `import()` from the logic class. No npm imports, no cycles. Never a `tokens.js` / design-tokens file — styling stays inline.

## Anti-patterns — DO NOT

- Document scaffolding inside a tool arg (`<!DOCTYPE>`, `<html>`, `<x-dc>`, `<script>` in `b_dc_html`/`c_find`/`d_replace`) — nests two documents.
- Class-based stylesheets, or a `<script src>` in the template body (helmet/x-import only).
- JS in template holes (`{{ a + b }}`, `{{ !x }}`, `{{ fn() }}`) — fails silently; compute in `renderVals()`.
- Static styles or text via `{{ }}` holes (`style="{{ cardStyle }}"`, fixed text from `renderVals()`) — holes cannot resolve mid-stream, so the design cannot paint until the call completes. A style hole is acceptable ONLY for a truly live runtime value that cannot exist at parse time (a live percentage, user-typed text) — never for theme or prop-driven tokens: `background: {{ accentColor }}` delays that property's paint just the same.
- UI layout via `React.createElement` exposed through a `{{ hole }}` — the editor can't reach inside it; write it as template markup.
- Capitalized component tags (`<Card />`) — not supported; always `<dc-import name="Card">`.
- Premature componentization; missing `hint-size` on child refs; `write_file` on `.dc.html` content (use `dc_write`).
