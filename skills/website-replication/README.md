# Forge Website Replication v5

The unified local engine is under `engine/`. It orchestrates a real Chromium browser using Playwright and CDP. The application being reproduced is independent of the engine's Python runtime. This is a new implementation integrated with the actual v4 package; the previous scripts remain intact in `scripts/`. `legacy-v4-SKILL.md` and `legacy-v4-README.md` preserve the earlier instructions for audit, **not** as the default workflow.

## Install

Linux/macOS/Windows with Python 3.10+ (tested on Python 3.13, Chromium 144, Playwright 1.57). Run in a clean virtual environment as an unprivileged user. Use a disposable OS/browser sandbox with an enforced network policy; see `engine/SECURITY.md`. No paid service or frontend framework required.

```sh
cd ~/forge-design/skills/website-replication
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r engine/requirements.txt
python -m playwright install chromium
python engine/forge.py --help
```

Use `--chromium /path/to/chromium` or `CHROMIUM_PATH` for an existing compatible Chromium. Playwright's browser is the default. Chromium system dependencies may require `python -m playwright install-deps chromium` on Linux. Dependencies are version-pinned at the direct dependency level, not fully locked transitively. Run the local tests before using on real sites.

## Quick start (authorized live target)

The following are **commands to run on your machine**, not already-executed live tests. All output directories must be empty/new. The project frontend can use any stack. First verify authorization and real external network isolation. The CLI does not create an OS container/firewall automatically; `--isolated-network` is an attestation, not a security switch.

```sh
F=~/forge-design/skills/website-replication/engine/forge.py
# Initial evidence/discovery (pick a provisional strategy; final captures must agree)
python "$F" capture 'https://authorized.example/' --side source --strategy import \
  --authorized --isolated-network --out .forge-replication/discovery
python "$F" inspect .forge-replication/discovery summary
python "$F" inspect .forge-replication/discovery controls --view mobile
python "$F" inspect .forge-replication/discovery sections --view desktop
python "$F" inspect .forge-replication/discovery assets --limit 20
```

Create an observation spec using the captured selectors. See `engine/CONTRACT.md` and `tests/fixtures/spec.json`. For alternate DOM structures use selector maps with `source` and `replica` values. `inspect` uses bounded slices and truncates long strings unless `--full`; `--offset` pages through inventories. `--views desktop,mobile,tablet`, `--theme dark`, `--reduced-motion reduce`, `--deadline 600`, `--memory-mib 2500` are optional. Each capture opens one browser per viewport sequentially. Capture source and replica sequentially as well.

```sh
python "$F" capture 'https://authorized.example/' --side source --strategy import \
  --authorized --isolated-network --spec observations.json --out .forge-replication/source
# Optional; only when all markup/CSS and copied assets are authorized:
python "$F" import .forge-replication/source --out baseline --reuse-authorized
```

The importer is a **static baseline**. Inspect `baseline/import-report.json` for missing assets, unsupported surfaces and sanitized markup. It captures actual CSS rules, imports, document-adopted sheets, data URLs, responsive `srcset`, fonts and safe SVGs when available; it does not regenerate remote server behavior, rehydrate scripts or guarantee shadow/iframe rendering. Reuse only the approved subset when rights differ; the `--reuse-authorized` flag requires scope-wide reuse permission for this automated baseline. Source assets remain private evidence until reuse is authorized. Do not copy an entire minified bundle merely because it is obtainable. For independent benchmarks do not use the imported markup/CSS baseline.

Implement the real frontend in the chosen stack. Run the actual project build or static validation command, and start its local HTTP server separately. Example (replace `npm run build` with the real project's command):

```sh
python "$F" build-check --cwd . --out .forge-replication/build.json -- npm run build
python "$F" capture 'http://127.0.0.1:4173/' --side replica --strategy import \
  --authorized --isolated-network --allow-local --spec observations.json --out .forge-replication/replica
python "$F" verify .forge-replication/source .forge-replication/replica \
  --build-report .forge-replication/build.json --out .forge-replication/comparison
python "$F" inspect .forge-replication/comparison mismatches --limit 15
```

The verifier returns 0 only for PASS, 3 for PARTIAL and 2 for BLOCKED/errors. Capture returns 0 for acquired evidence (`captured`), **not** for fidelity. Import returns 0 for a generated static baseline, **not** for fidelity. Read `report.json`, inspect the side-by-side screenshots, overlay and heatmap. `--policy` can tighten default tolerances, but relaxation is explicitly a failed check. The two captures must have the same spec, strategy and environment. Changes to source or spec require a new matching capture. No resizing to hide differences. The final human visual assessment remains separate from automated checks.

### Multiple routes or conditions

Run the same workflow for every requested authorized route and condition. No fixed page count is imposed; explicit scope and resource limits apply. Keep each route/condition in its own evidence directory. Write a reviewed plan, paths relative to the plan file:

```json
{"reviewed":true,"fixture":false,"routes":[
  {"url":"https://authorized.example/","report":"home/comparison/report.json"},
  {"url":"https://authorized.example/about","report":"about/comparison/report.json"},
  {"url":"https://authorized.example/","condition":"reduced-motion","report":"home-reduced/comparison/report.json"}
]}
```

`python "$F" aggregate route-plan.json --out .forge-replication/final` combines reports. Missing/mismatched routes or fixture reports used for live scope cannot pass. Route discovery is agent-directed, not an unbounded crawler. Internal links in imported HTML preserve source paths/query/fragment on the local origin; actual multi-route serving and behavior are implementation tasks.

## Offline regression tests

```sh
python -m unittest discover -s tests -p 'test_engine.py' -v
python -m unittest discover -s scripts -p 'test_*.py' -v
python tests/smoke.py --out /tmp/forge-v5-smoke
# If running the trusted bundled fixture as root in a disposable test container only:
python tests/smoke.py --out /tmp/forge-v5-smoke-root --chromium /usr/bin/chromium --allow-unsandboxed
```

The smoke test runs positive and deliberately broken replica cases in real Chromium using `set_content` on `about:blank`, with all network routes blocked; it is not an HTTP or external-site benchmark. It also imports four real fixture resources, tests the rendered static baseline using a test-only offline asset inliner, and verifies that the negative result is not accepted. Do not use the offline mode to claim a live URL was captured. The original synthetic font is embedded in the fixture and was generated by `tests/fixtures/make_font.py` (optional fontTools for regeneration only).

## What's in the package

| File | Role |
| --- | --- |
| `engine/forge.py` | Unified CLI, process/RSS watchdog, inspection, route aggregation, build evidence |
| `engine/core.py` | Browser capture, actual DOM/CSS/assets, responsive/scroll states, interaction and motion ledger |
| `engine/probe.js` | Rendered page probe and semantic control candidates |
| `engine/egress.py` | Bounded local HTTP/CONNECT proxy, checked numeric endpoints |
| `engine/importer.py` | Editable static HTML/CSS baseline, asset URL rewriting and sanitization |
| `engine/verify.py` | Evidence integrity, literal, layout, asset, actual font, visual, functional and temporal gate |
| `scripts/` | Preserved v4 scripts; `replication.visual_pair` is reused by v5 |
| `tests/` | Deterministic fixtures, unit tests and browser smoke harness |

The v5 engine is deliberately conservative: shadow DOM, iframes, WebGL/Canvas and media surfaces are identified and preserved as evidence but cannot obtain full automatic PASS in the current gate. CDP's flattened snapshot and MHTML are reference artifacts, not executable reconstruction. Live HTTP/HTTPS browser navigation was blocked in the authoring environment; no real website was tested there. Network metadata is not full HAR replay. No third-party experimental clone engines were vendored; the research-informed architecture uses mature primitives instead. For detailed limitations see `engine/CONTRACT.md`, `engine/SECURITY.md` and the release evaluation.
