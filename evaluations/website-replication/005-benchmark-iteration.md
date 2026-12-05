# Website Replication benchmark iteration

The first hardening batch was published at [07197ba](https://github.com/Hermenics/forge-design/commit/07197baf950d3ace8f2daa6cfd38a143b6a1cb88). The [exact-tree CI run](https://github.com/Hermenics/forge-design/actions/runs/47557662006) passed 99 tests and archived the positive, negative and import smoke. The three-class benchmark iteration continues from that commit.

## WR-BENCH-02 · independent reconstruction

A separate executor authored Alder Reach Field Notes, a fictional weather archive with filters and addressable notes. Its reference SHA-256 was `f10e2f0e5cd328d0875b2bed913c42bc46526ca24b0e82a4a8ffe39280fa4028`. Two fresh executors received the same brief and observed screenshots. They could use the reference UI and literal copy. Each had its own output folder and Forge snapshot. The control arm used `09fe902`. The hardened arm used `07197ba`. Both ran GPT-6.2 Sol at medium effort. Token use was unavailable from the runtime.

Each of the archive, Water-filtered archive and note-detail routes was captured at 1440×900 and 390×844. The cases tested collection links, an addressable note, return to its collection, filter reset, lead-note navigation and keyboard reachability. Both implementations passed their tested route actions and startup checks. One used static HTML, CSS and JavaScript. The other used a dependency-free Node server. Both comparisons were `PARTIAL` under the pinned visual policy.

| Route | Control arm changed pixels, desktop / mobile | Hardened arm changed pixels, desktop / mobile |
| --- | ---: | ---: |
| Archive | 1.2586% / 2.6340% | 1.7649% / 4.6679% |
| Water filter | 1.2660% / 3.8285% | 1.8505% / 4.9392% |
| Note detail | 1.3678% / 2.3590% | 1.5728% / 7.1664% |

The control had 544 passes and 138 failures. The hardened arm had 534 passes and 148 failures. The measurement covers these two artifacts with one observation per arm. Failure analysis identified geometry, font glyph and literal-body differences, plus selector mapping and Chromium audit noise. Some decorative arrows were redrawn in CSS or SVG, which shifts exact body text and actual-font inventory. The default thresholds were preserved.

## WR-BENCH-03 · source-assisted live regression

A fresh executor reproduced the licensed Bootstrap Album demo using the authorized upstream HTML, CSS and scripts, with copyright notices. The builder confirmed the actual local listener. It ran source and replica Chromium captures, theme and navbar interactions, scroll and visual comparisons in the same viewports as Field Notes. Auto followed a dark system preference and persisted. The bottom-to-top link returned to Y=0 at both sizes. [Bootstrap license](https://getbootstrap.com/docs/5.3/about/license/) · [Reference example](https://getbootstrap.com/docs/5.3/examples/album/)

The normal-motion run measured 597/601 passes. Its settled first fold, open navbar, theme menu and sampled scroll landmarks were pixel-identical. Two checkpoints sampled transitions at different times, and two coverage checks included browser-services denials. In reduced-motion mode the timing failures disappeared, leaving 599/601 and the two audit flags. They remain `PARTIAL` unless a fresh measurement clears all checks.

With the browser-services fix, a fresh reduced-motion pair had zero proxy denials and 62 pixel-identical checkpoints. Two literal-text checks sampled the collapsing navbar before its final DOM state. The bounded settled checkpoint cleared the navbar flags on its next run. That run had a source click timeout on the desktop bottom-to-top checkpoint and retained a `PARTIAL` verdict.

## WR-BENCH-04 · archive/import generalization

Two separate executors authored and archived an original seed library guide. The browser confirmed the guide's copy, table semantics, responsive layout and five internal links at desktop and mobile. The original import omitted an intentional empty favicon `data:,`. Restoring that placeholder produced 35 matching screen pairs, each with zero RGB difference. The first complete comparison was `PARTIAL` at 366/368. The two failures came from the Chromium audit noise also observed in other cases.

The fixed importer preserved the placeholder with zero missing resources. A fresh pair with explicit section, anchor and keyboard coverage passed **234/234**, including 21 pixel-identical states and zero proxy denials.

## Engine corrections and retained regressions

- **WR-051-09**: Explicit local-reference source capture through the existing exact-origin loopback relay allows controlled benchmarks to measure real navigation. The manifest and aggregate gate distinguish that scope from public source capture.
- **WR-051-10**: An anchored route may start at the bottom. The wheel probe now chooses a direction that has space and restores the original scroll coordinates. Evidence includes anchored, filtered Field Notes at desktop and mobile. The first focused integration run then exposed a second failure: navigating to the same fragment yielded no network response. Resetting through a blank document gives each case a fresh navigation and restores meaningful action coverage.
- **WR-051-11**: An empty data URL intentionally suppresses a favicon. The importer preserves the exact placeholder while the unsupported nonempty-HTML test remains a rejection.
- **WR-051-12**: Both owned local references and the live Bootstrap demo recorded Chromium browser-service traffic as proxy denials despite the pages having no such request. A diagnostic NetLog isolated Chrome for Testing's address-bar AI Mode eligibility request. The context-level proxy separated global browser requests, and a capture launcher combines Playwright's existing feature disables with the pinned browser's address-bar service disable. Page-origin denials stay in the audit. [Playwright per-context proxies](https://playwright.dev/python/docs/network#http-proxy) · [Chromium eligibility service](https://github.com/chromium/chromium/blob/143.0.7499.4/components/omnibox/browser/aim_eligibility_service.cc)

The first hardened comparison and the subsequent focused regressions are different experimental stages. Preserve both records. Full visual generalization, the independently bounded host storage mounts, and fresh latest-profile smoke remain part of the Phase 1 gate. The CLI Frontend and autonomous-agent interface phases are still open.
