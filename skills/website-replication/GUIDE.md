# Website Replication — executable workflow

The tools produce evidence, not application code. They are independent of the frontend stack and are not runtime dependencies of the generated site. Run them from the skill's directory or use absolute script paths. Keep evidence outside the app's public directory.

## 1. Tool preflight

Preferred: Python 3.10+ with Playwright and Pillow. Use an existing environment when available; otherwise, when dependency installation is allowed, install in an isolated environment:

```bash
python3 -m venv .wr-venv
# Activate the environment appropriate to your shell, or use its Python directly.
.wr-venv/bin/python -m pip install playwright Pillow
.wr-venv/bin/python -m playwright install chromium
.wr-venv/bin/python scripts/replication.py doctor
```

The commands below use `python3` (choose your installed interpreter). If Chromium is already installed, set `CHROMIUM_PATH=/path/to/chromium` or use `--chromium /path/to/chromium`. `doctor` confirms browser rendering of synthetic content, not access to the target. Do not install or execute unrelated target dependencies without review. Do not attempt to circumvent blocked browser or website access.

## 2. Capture the source before writing the replica

```bash
python3 scripts/replication.py capture 'https://example.org/' evidence/reference
```

Default views: desktop 1440×900, mobile 390×844 and tablet 768×1024. Override when needed, for example `--viewport desktop:1440x1000 --viewport mobile:390x844`. Other options: `--locale pt-BR --timezone America/Fortaleza --theme dark --motion reduce --scale 1 --max-elements 20000`. Use matching conditions for both pages. The default reduced-motion mode and disabled screenshot animations help static comparisons; test real motion separately.

Outputs:

- `run.json`: expected and actual views, conditions, browser version, URL (without query), status and warnings.
- `<view>/fold.png`, `<view>/full.png`, `<view>/inventory.json`: actual capture, text blocks including paragraphs, controls/options, computed geometry/styles, fonts, assets and semantic sections. Inspect each view and use its source links as repository candidates (not a license determination).
- `asset-manifest.json` and `assets/`: hashed files, origins/opaque URL identities and failures. Exact URL variants are tracked per view. Embedded data images and inline SVGs are collected where supported. CSS/SVG evidence uses `.txt` extensions; do not execute it or blindly rename it into the app. Files have unverified reuse rights by default.

Limits: 20 MiB per asset, 180 MiB total, 1,500 unique files; full-page captures and inventory have budgets. Browser network callbacks may miss resources, lazy content or font variants; shadow DOM, iframes, CSSOM, blob URLs, canvas/WebGL, animations and complex generated content may require manual inspection. Missing bytes, capped inventory and unmatched assets are not automatically safe to approximate. A browser may load a challenge with HTTP 200: inspect the screenshot and document title to verify the target.

## 3. Choose source strategy

Use official repositories, public source and assets only if authorization and license allow. Verify the version, license and attribution for code and each relevant asset. Prefer authorized source for hard-to-recreate details (e.g., geometry parameters, icon artwork, typography), but use whatever stack achieves the requested frontend. Do not execute untrusted remote scripts or keep remote service endpoints in the local demo. Preserve literal permitted copy; do not replace it with generated summaries. If permission or access is unclear, capture only as allowed and document the gap.

### If Playwright is unavailable

Use actual browser tools already exposed in the host, or install the Python/Node dependencies if permitted. Do not silently skip the comparison. The static probe is a separate source-only option, using only the Python standard library:

```bash
python3 scripts/source_probe.py 'https://example.org/' evidence/source
# Optional: collect authorized static resources from the target origin.
python3 scripts/source_probe.py 'https://example.org/' evidence/source-collected --collect
# Include an explicitly permitted CDN origin, if needed:
python3 scripts/source_probe.py 'https://example.org/' evidence/source-cdn --collect --allow-origin https://assets.example.org
```

It inventories static HTML text and asset links, official repository candidates and inline CSS URLs; collection follows CSS `url()` references from permitted origins within size/count caps. It does not render the DOM, execute JavaScript, reproduce cookies/login, or provide screenshots. `source_only` means exactly that, not a visual pass. Use ordinary access; stop when blocked. Raw evidence may include sensitive URL parameters or protected text; inspect and redact before sharing, and copy only authorized files into the replica.

If only Node Playwright is available, the older `capture_reference.mjs` and `compare_replica.mjs` remain usable with `visual_diff.py`. They have a different output schema and more limited content/region coverage. Use fresh directories and manually cover the missing checks. Neither schema is interchangeable with the other.

## 4. Build and compare repeatedly

Implement the frontend, start it on a local port, then run:

```bash
python3 scripts/replication.py check evidence/reference http://localhost:5173/ evidence/iteration-01
# After repairs:
python3 scripts/replication.py check evidence/reference http://localhost:5173/ evidence/iteration-02
```

`check` captures the replica using the recorded baseline settings, then compares. For two already captured runs: `python3 scripts/replication.py compare evidence/reference evidence/replica evidence/comparison`. All output directories must be new or empty; keep old evidence. `--threshold` controls the per-channel pixel diagnostic (default 24), not a pass threshold. Codes: 0 = capture completed or no flagged difference in compared diagnostics; 2 = blocked/partial/error; 3 = comparison found candidates requiring review. **Even code 0 is not a fidelity certification.**

Read `triage.md` first, then `comparison-summary.json` for missing/extra text, differing controls, unmatched asset occurrences, placement/crop candidates, unique text-anchor style/geometry differences, font lists and page dimensions. Open the actual screenshots and `side-by-side.png`, `overlay.png`, `heatmap.png`, and section pairs. Different dimensions are not rescaled or assigned a misleading pixel score. Tile rankings locate deviations even when most of a page matches. Section matches are heuristic (unique labels/headings); manually pair any unpaired or shifted regions. Evidence references are relative to the comparison directory. The automated comparison covers the default state only; capture and compare alternate states separately.

Do not treat differing hashes as definitive visual failures: equivalent encodings or sanitized SVGs may differ. Conversely, matching bytes do not prove correct size/crop. Preserve the original and a short record of each material repair, or explain why a difference is acceptable/blocked. For 3D and motion, record equivalent time/camera/scroll/pointer state and compare real movement as well as static frames.

## 5. Exercise local interactions

Choose a few high-risk flows and create a JSON spec using actual selectors, dummy values, actions and assertions. For example (adapt selectors to the real app):

```json
{
  "viewport": [390, 844],
  "steps": [
    {"action": "click", "selector": "#menu-button"},
    {"action": "expect_visible", "selector": "#menu-panel"},
    {"action": "expect_attribute", "selector": "#menu-button", "name": "aria-expanded", "value": "true"},
    {"action": "screenshot", "name": "menu-open"},
    {"action": "press", "key": "Escape"},
    {"action": "expect_hidden", "selector": "#menu-panel"},
    {"action": "expect_no_overflow"}
  ]
}
```

```bash
python3 scripts/exercise.py http://localhost:5173/ evidence/mobile-flow.json evidence/mobile-flow-result
```

This local-only runner blocks ordinary external browser requests and service workers, runs the specified actions and asserts outcomes; it is not a network sandbox and cannot prevent a local server from proxying requests. Use a frontend-only local demo, no live credentials or remote services. Available actions: click, hover, focus, press, fill, select, check, uncheck, scroll, reload; assertions: expect_visible/hidden/text/count/attribute/value/no_overflow; screenshot. It records steps, failure, page errors, and optional captures. Use `value` for expectations, `key` for press and `y` (optional `x`) for scroll. If a flow fails, fix it and rerun into a fresh directory. A passed scripted flow means only that flow was exercised; it is not a complete UX/accessibility test.

## 6. Compare motion when present

The static tool intentionally disables animation for stable layout captures. It cannot prove motion fidelity. Use the new `motion.py` separately on animated targets, with normal motion enabled unless testing the reference's reduced-motion variant. Choose one or more meaningful sequences, rather than making every page run all modes. These tools are optional development dependencies, not the replica's stack.

Create `evidence/animation.json` for a representative active CSS animation or Web Animations API effect (adapt selector names and sample times to the real site):

```json
{
  "mode": "seek",
  "viewport": [1440, 900],
  "samples_ms": [0, 100, 250, 500, 750, 1000, 1500],
  "tracks": {"hero-art": {"reference": ".original-art", "replica": ".local-art"}}
}
```

```bash
python3 scripts/motion.py capture 'https://example.org/' evidence/animation.json evidence/motion-reference
python3 scripts/motion.py check evidence/motion-reference http://localhost:5173/ evidence/motion-01
# After repairs, keep the same reference and a fresh output directory:
python3 scripts/motion.py check evidence/motion-reference http://localhost:5173/ evidence/motion-02
# Or independently capture and compare:
python3 scripts/motion.py capture http://localhost:5173/ evidence/animation.json evidence/motion-replica --side replica
python3 scripts/motion.py compare evidence/motion-reference evidence/motion-replica evidence/motion-comparison
```

Three capture modes:

- `seek`: pause active document-timeline CSS animations, CSS transitions and Web Animations API effects, then seek each sample on a normalized clock. Preserve relative start offsets when observable and record original state and timing, delays, iterations, direction, fill, playback rate, easing and keyframes. It does not replay event callbacks or seek JavaScript timers/rAF, scroll timelines, video, GIFs or GPU scenes. Very short/finished transitions may require live capture. Use real playback as an additional check for orchestration.
- `realtime`: leave animations running, sample at elapsed times after the explicit trigger (or setup if no trigger). Measure the actual screenshot start/end window and flag missed targets or skew between captures. It supports observable playback regardless of animation library, including Canvas/WebGL when the browser can render them. It is not frame-accurate synchronization; for fast or non-deterministic effects, use repeatable controls, shorter/targeted sequences or aligned recordings. If a trigger starts during a browser action, the recorded time zero is after that action returns, not the exact event timestamp.
- `states`: capture named sequential checkpoints for scroll/pointer/hover/drag and other visible states. Actions are cumulative. The report records actual scroll and tracked geometry; it does not infer a continuous motion curve between checkpoints. Use it for scroll-driven motion and 3D camera interaction; combine with real-time playback for transitions/inertia.

`setup` and `trigger` are optional arrays of actions. Available: `scroll` (absolute CSS px `x`,`y`), `wheel` (relative deltas `x`,`y`), `move` (pointer `x`,`y`), `hover` (`selector`), `drag` (`from`, `to`, optional `steps`, `read_only:true`), `click` (`selector`, `read_only:true`), `press` (`key`, non-submitting navigation keys), `wait` (`ms`, ≤5000). Use only authorized, non-mutating UI actions on the source; never submit forms or trigger real transactions. Selectors can be a string or `{ "reference": "...", "replica": "..." }`; the frontend implementation need not share the original DOM. Track exactly one visible element per named selector. The local replica must use a loopback HTTP(S) URL. The runner blocks ordinary non-read HTTP requests and external requests from the replica; this is not a network sandbox. Do not connect the original backend.

Example of scroll/pointer checkpoint capture:

```json
{
  "mode": "states",
  "viewport": [1440, 900],
  "expect_motion": true,
  "checkpoints": [
    {"name": "top"},
    {"name": "scroll-400", "actions": [{"action": "scroll", "y": 400}], "settle_ms": 200},
    {"name": "scroll-800", "actions": [{"action": "scroll", "y": 800}], "settle_ms": 200},
    {"name": "pointer", "actions": [{"action": "move", "x": 850, "y": 350}]}
  ]
}
```

Additional spec fields: `scale` (1–2), `locale`, `timezone`, `theme` (light/dark), `motion` (no-preference/reduce), `max_skew_ms` (default 60), `max_lateness_ms` (default 100), `expect_motion` (true in seek/realtime; false for states unless requested). Choose tolerances in advance according to the effect; do not loosen them simply to get a pass. Use both normal/reduced motion when relevant. Up to 60 samples and a frame pixel budget of 125 million per capture; split longer runs. Capture uses the same viewport/browser settings and rejects mismatched specifications or missing frames. It samples only the main page; iframes, shadow DOM, media autoplay, fonts, dynamic content and GPU support can require other evidence. Use same actual content/theme/consent and camera or phase before comparing. Inspect original to confirm it is not an error/challenge page. Evidence may contain proprietary content or sensitive data: review before sharing.

Outputs: `motion-run.json` with frame times, original animation timing/keyframes, pre/post screenshot measurements, tracked geometry and scroll; `frames/*.png` for actual captures. `motion-comparison.json` and `motion-triage.md` provide per-frame native-size side-by-side, overlay, heatmap, changed pixel fraction, animation metadata differences, track bounds/transform/opacity, and changes between successive frames. The change-map metric compares absolute pixel movement, not optical flow or inferred trajectories; use frames and tracks together. A missing expected movement, missing frame, unsupported timeline or excessive timing skew is incomplete evidence. A metadata mismatch is a candidate, not proof of visual inequality. Exit codes: 0 completed capture/no flagged comparison difference, 2 blocked/partial/error, 3 differences to review. Even code 0 is not a temporal fidelity certificate; inspect motion in real playback and record remaining gaps.

### Optional: compare local recordings instead of live browser samples

When authorized recordings already exist, align them to the same visible trigger, keep matching resolution, frame rate where possible, and use optional FFmpeg (not needed for browser capture):

```bash
python3 scripts/motion_video.py original.webm replica.webm evidence/recording-diff \
  --samples-ms 0 250 500 750 1000 --reference-start-ms 120 --replica-start-ms 80
```

The offsets are relative to the first decoded frame of each recording and must be determined independently. It extracts the first decoded frame at or after each requested time, reports actual decoded timestamps and flags timing drift, missing frames and visual/movement differences. No rescaling, no network fetches, no audio comparison. Use local trusted recordings; differing compression and frame rates can cause discrepancies. Outputs: `video-comparison.json`, `video-triage.md` and frame pair evidence. This is sampled video comparison, not automatic alignment or continuous motion certification.

If Playwright or FFmpeg cannot run, use authorized browser tools/recordings and manual checkpoints. State exactly which motion is unverified. Do not present a static screenshot, a source-only probe or a failed capture as a successful animation match.

## 7. Validate and deliver

See the [verification protocol](../../references/website-replication-verification.md). Include the evidence (not just a README claim), permissions, remaining gaps and actual tested states. The tools cannot grant reuse rights or confirm arbitrary content is authorized. Do not ship unreviewed raw evidence, credentials, scripts or backend code.

### Regression tests for maintainers

```bash
python3 scripts/test_replication.py
RUN_BROWSER_TESTS=1 CHROMIUM_PATH=/path/to/chromium python3 scripts/test_replication.py
python3 scripts/test_motion.py
RUN_BROWSER_TESTS=1 RUN_VIDEO_TESTS=1 CHROMIUM_PATH=/path/to/chromium python3 scripts/test_motion.py
```

The browser regression tests use synthetic pages and verify that exact text, assets, section mismatches and Escape failures are detected. They are not live-site benchmarks.

The motion regression suite checks differing intermediate frames despite equal endpoints, timing/easing and duration, scroll/hover states, JavaScript rAF movement, missing/unsynchronized captures, and optional FFmpeg recordings. These are synthetic fixtures, not proof of replication on live targets.
