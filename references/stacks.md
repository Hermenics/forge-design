# Stack selection and adaptation

Use this guide before applying a recipe to a framework or platform. It governs
stack choices in the parent and every additional skill. The requested output
format and the implementation stack are separate decisions.

## Choose the target

1. Follow the user's explicit stack and platform. If that conflicts with the
   existing project, identify the conflict before migrating anything; permission
   to design a screen does not authorize replacing its framework.
2. Otherwise inspect manifests, source extensions, entrypoints, routes, build
   configuration, themes, and installed dependencies. Extend that stack using
   its existing component, state, styling, and navigation conventions.
3. For a new project, infer the platform from the brief. Ask only when a missing
   choice changes the deliverable. If the user delegates the choice, choose the
   simplest suitable stack and state it. Standalone HTML is appropriate for a
   requested browser artifact; it is not the default for native app requests.
4. Implement the actual target files and integration. A browser mockup is not a
   Flutter, SwiftUI, Compose, or React Native implementation. Offer a separate
   browser preview only when requested or useful and authorized; keep it distinct
   from the requested deliverable.

## Author in the project's idiom

These examples guide adaptation; they do not prescribe new dependencies or
claim that an SDK is installed. Inspect the actual project and toolchain.

| Target | Implementation and integration |
| --- | --- |
| Terminal CLI / TUI | Existing renderer and language (e.g. a project using Ink, Textual, curses or another terminal framework). Layout in display cells, native input, resize and mode cleanup; no DOM/browser starter requirement. Read [Terminal design](../skills/terminal-design/SKILL.md). |
| HTML/CSS/JavaScript | Semantic markup, normal styles/scripts, DOM events; standalone files when requested. |
| React / Next.js | Existing JSX/TSX components, hooks, router and styling. Respect server/client boundaries; browser starters mount only in a client context. |
| Vue / Nuxt | Existing `.vue` components, reactive state, events and router. Browser code runs after mount; clean it up before unmount. |
| Svelte / SvelteKit | Existing `.svelte` components and the project's reactivity conventions. Keep DOM-dependent code out of server execution. |
| Angular | Existing TypeScript components, templates, bindings, services and lifecycle. Configure custom-element integration only when a starter is used. |
| Server-rendered web | Use existing Django/Jinja, Rails ERB, Laravel Blade, Razor, or other templates, routes and assets; add client behavior only where needed. |
| React Native / Expo | Native views, existing navigation and state, platform styles, safe areas, keyboard and touch behavior. DOM tags and web JSX starters do not run as native views. |
| Flutter | Dart widgets, theme and state conventions, native navigation and layout constraints. Use actual platform services for files and persistence. |
| SwiftUI | Swift views and the project's state, navigation, assets and accessibility conventions. Use system controls and safe-area behavior. |
| Jetpack Compose | Kotlin composables, existing state/navigation/theme, platform units and accessibility semantics. |
| Electron / Tauri | Follow the renderer's existing web stack; use the configured desktop bridge for privileged operations. Keep secrets and filesystem privileges out of renderer code. |
| Qt / PySide / QML | Existing widgets or QML components, signals, layout, resources and theme; deliver the appropriate Python/C++/QML files. |
| WPF / WinUI / Avalonia | Existing XAML views, resources, bindings and view models; preserve the project's .NET architecture. |
| Streamlit / Dash / other UI stacks | Use the project's actual widgets, callbacks, state and layout mechanisms. Embed browser code only when the framework supports it and the request warrants it. |

For another stack, apply the same decision process. Do not convert to a listed
framework just because this guide lacks a row for the target.

## Organize by responsibility and complexity

Keep a small self-contained artifact simple. As independent flows, shared state
or domain calculations grow, separate the responsibilities that need independent
reasoning or tests using the project's conventions. Keep calculations testable
apart from rendering and state ownership explicit across dependent views. Extract
components where they clarify a meaningful UI responsibility or actual reuse;
do not fragment every element or require a folder pattern, store library or file
count. Do not compress a multi-flow application into dense one-line handlers to
make it appear small. A requested single-file export does not require single-file
authoring when a build can produce that format.

## Translate design contracts

- Keep the same visual hierarchy, copy, component inventory, behavior, and
  accessibility intent. Express spacing, colors, type and motion in the target's
  theme/resources/style system. CSS variables and DOM attributes are web
  implementations of these contracts, not universal requirements.
- Respect platform units and font scaling. Browser pixels, print points, native
  logical units and physical dimensions are not interchangeable. Preserve touch
  target intent using the target platform's accessibility conventions.
- Implement the actual input model: touch/keyboard/screen reader, focus, safe
  areas, keyboard avoidance, back navigation, loading, empty, error and disabled
  states. Hover is optional on touch devices; essential behavior cannot require it.
- Give state one clear owner. Use the existing router and state mechanism. Avoid
  duplicate navigation or state stores just to resemble an HTML recipe. Clean up
  timers, observers, listeners, media/renderers and other resources on teardown.
- Stable option IDs, screen labels and review anchors remain stable identifiers.
  In native code, express them through supported accessibility/test identifiers
  or a design manifest; arbitrary `data-*` attributes are not native properties.
- Use the platform's actual asset, font, icon and persistence mechanisms.
  `localStorage`, `window`, `document`, `postMessage` and browser print APIs apply
  only where those APIs exist. A web build of a native framework does not make
  its widgets accept DOM custom elements or React browser components directly.

## Reuse starter components by capability

The ten files in `../starter-components/` remain implementation assets with their
original roles. Inspect a matching existing project component before adding one.

- **DOM-based targets:** reuse the vanilla JS custom elements for decks,
  documents, image slots and three.js when compatible. Register each once, mount
  after the DOM exists, and use the target framework's lifecycle for setup and
  cleanup. Respect Shadow DOM, properties versus attributes, and event contracts.
- **React browser targets:** adapt the copied JSX starter's global exports and
  loading convention to the existing build pipeline. Do not load a second React
  runtime or add in-browser Babel to an application that already compiles JSX.
  The packaged source stays unchanged; target-project copies may be adapted.
- **Other browser frameworks:** use compatible JS custom elements directly.
  Prefer existing framework-native counterparts for React-only starters; if one
  must be adapted, implement only the needed behavior in the target framework.
  Do not assume a `.jsx` script can mount in Vue/Svelte/Angular without integration.
- **Native targets:** use the matching native shell/component already in the
  project. Otherwise implement the needed equivalent using the starter's visual
  and behavior contract as a reference. Do not copy web scripts into a native
  build or introduce a WebView merely to satisfy an HTML recipe. Use a WebView
  only when the user/project deliberately requires that architecture.
- **Real devices/windows:** use actual OS safe areas, status bars, keyboards and
  window chrome. Device/window frames are for framed previews, not an extra
  bezel around every running native screen.

Preserve the relevant role: slide navigation/notes, document pagination,
continuous motion clock, model inspection/export, device/window framing,
tweak controls/state, or image replacement. The starter's host editor and export
protocols are available only when a real host implements them. A native
equivalent need not copy browser message names to provide the same user behavior.

## Formats and export boundaries

- **HTML email:** author templates in the selected toolchain if appropriate,
  but deliver email-compatible HTML with inline styles and no client JavaScript.
  React/Vue/native app components themselves are not email output.
- **Standalone HTML:** remains an explicit browser export. Build a framework's
  browser output and inline its dependencies using a real compatible bundler.
  Native projects cannot be made standalone HTML by renaming source files;
  clarify a separate web rendition when the user requests one.
- **PDF and documents:** use the actual document, print or PDF renderer for the
  selected stack. Browser print uses `doc-page`/`deck-stage`; native/document
  generators own their page geometry. Keep selectable text, explicit page sizes,
  current content and fonts. A print-ready source is not an exported PDF.
- **Presentations:** preserve slide structure, notes, aspect ratio and narrative
  in the chosen implementation. A requested `.pptx` still requires a real PPTX
  generator; distinguish editable objects from slides rendered as images.
- **Motion:** retain a deterministic authored-time clock, seek/play/pause and
  continuous elements across scene boundaries in the target's animation system.
  A requested video file needs a real render/export pipeline, not a widget alone.
- **3D/maps:** use the target's existing renderer or SDK and real geometry.
  Preserve units, named parts, attribution, projections and requested formats.
  OBJ/GLB downloads and browser tile capture are capabilities to verify, not
  features every native renderer automatically provides.
- **AI:** use the user's selected provider through the configured backend or
  secure platform client. Any host-provided completion helper is optional and
  specific to that runtime. Never embed secret provider keys in browser code or
  distributable native app binaries.

The original HTML/host sections in additional skills are conditional recipes.
Their mandatory HTML, React, CSS, CDN, compiler and host-tool instructions govern
only the compatible browser path. The stack selection sections take precedence
in every target, including browser frameworks. Keep medium-specific design guidance regardless of implementation.

## Delivery and verification

Deliver source in the chosen stack with the real entrypoint/route integration,
assets and required setup. Preserve the user's distinction between a prototype,
reusable component and production feature. Use the target's actual build,
preview, simulator or emulator when available and authorized; report their
executed scope. Do not report a native app verified merely because an HTML
preview looks correct. Identify missing SDKs or exporters without switching the
requested stack or claiming the file was produced.
