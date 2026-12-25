# Late surfaces and browser-service audit noise

## WR-051-14 · False fidelity approval · Fixed

The verifier used the initial manifest to detect Canvas, iframes, shadow
roots and other surfaces that require specialist evidence. An originally
empty DOM could insert a Canvas after a user action and obtain a full PASS.

A real Chromium identity control inserted a 24×24 Canvas on first opening
the fixture menu. Both sides produced matching pixels. Under `b5b199f`
the run returned **PASS, 303 checks**. Replaying the same hash-sealed
captures through the new verifier returned **PARTIAL, 303 passed and two
blocked**. A fresh browser run reproduced this result at desktop and mobile.
Each blocked check identifies the first affected state, `cases/menu/step-00`.
The verifier now checks initial, returned, landmark and tested interaction
states. It still does not infer Canvas/WebGL behavior from pixels alone.

## WR-051-15 · Chromium form prediction audit noise · Fixed

Harbor Signals is an original fictional exhibit with two navigable routes,
local SVG, a runtime stylesheet, keyboard carousel and dialog,
a pinned scroll-driven Canvas 2D gauge, a WebGL current table with SVG
fallback, a focusable internal scroll region and a local visitor form.
Its access is limited to a single exact loopback origin.

The form-bearing visit route under `b5b199f` caused denied CONNECT requests
to `content-autofill.googleapis.com` although the page issued no such
requests. The pinned Chromium source identifies this as Autofill server
communication. The capture launcher disables the associated Chromium
feature while keeping Playwright's feature list and the exact-origin broker
policy. Fresh source and archive captures of both routes recorded **zero
proxy denials**. The real source test also traverses into a form-bearing
view and requires an empty audit. The cross-port and WebSocket negative
cases still pass. [Chromium Autofill crowdsourcing implementation](https://github.com/chromium/chromium/blob/143.0.7499.4/components/autofill/core/browser/crowdsourcing/autofill_crowdsourcing_manager.cc)

## WR-BENCH-05 · Harbor Signals archive/import

The reference and archive were produced by separate GPT-6.2 Sol medium
executions. The archive used the frozen `b5b199f` snapshot and only its
observations. The author used static HTML/CSS/JavaScript, local SVG, native
dialog, Canvas 2D and WebGL. The archive was built with Forge's importer and
served as editable static files. Build verification fetched both paths
from a live loopback listener. Neither version has package dependencies.
Token consumption was unavailable. The archive executor reported about four
minutes including a wait for refreshed source captures.

The importer reported zero missing resources. The archive's 42 browser
assertions passed for preserved navigation, program scrolling and
intentional inertness. The visit route had 14 pixel-identical snapshot
pairs. The exhibit had 8 of 14 pixel checks within the default tolerance.
Below the fold, blank canvases and a frozen gauge label generated 4.1329%
to 20.6316% changed pixels. Record this separately from the independent
rebuild, which is evaluated in its own run.

The initial discovery-based comparison was PARTIAL on both paths. The
subsequent reduced-motion comparison added an interaction spec and removed
proxy audit noise. It returned 238 passed, 4 failed and 2 blocked on
`visit.html`, and 208 passed, 22 failed and 2 blocked on `index.html`.
The visit route links into the exhibit, so it also reaches an unsupported
Canvas surface. Its cross-route controls exposed omissions in the
route-specific control map. The exhibit's original carousel, notes and
tide-direction controls require behavior the archive intentionally lacks.

A separate local Chromium run exercised the source's real form, carousel
and modal, Canvas drawing across three scroll positions, current-direction
switch, WebGL-disabled SVG fallback and keyboard program scroll. It passed
at 1440×900, 390×844 in reduced-motion mode, and 390×844 with WebGL disabled.
That run evaluates behavior of the owned reference. It does not relax the
reproduction gate or certify equivalence between graphics runtimes.

## Runtime regression

Local Docker doctor passed on Linux Mint 22.3. All **103 tests** ran and
passed. Browser smoke verified 303 positive checks, rejected the deliberate
behavior and motion mutant, rejected the new false-positive fixture and
passed static import. The import phase was repeated in isolation after
the first shell session was terminated at the end of its output. No
fidelity thresholds changed. The independent Harbor Signals measurement
is tracked separately from this engine-hardening batch.
