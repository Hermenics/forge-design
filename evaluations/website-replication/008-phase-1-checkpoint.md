# Website Replication v5.1 phase checkpoint

## Published runtime

- [07197ba](https://github.com/Hermenics/forge-design/commit/07197baf950d3ace8f2daa6cfd38a143b6a1cb88) introduced scoped host egress brokerage, two networkless worker namespaces, restricted Chromium seccomp, independent process deadlines, bounded evidence and exact-tree CI. [CI](https://github.com/Hermenics/forge-design/actions/runs/47557662006)
- [b5b199f](https://github.com/Hermenics/forge-design/commit/b5b199f742740b72c15cb75077125710468512e1) added bounded proxy socket storage, read-only host binds, a private audit filesystem and validation before evidence publication. It also incorporates local-reference capture, settled visibility checkpoints and importer fixes. GitHub CI ran the exact commit and tree, passing 103 tests. [CI](https://github.com/Hermenics/forge-design/actions/runs/48158479786)
- [e7922c9](https://github.com/Hermenics/forge-design/commit/e7922c9e61f38205c05c5ece36c7a166f1a04797) extends verification to surfaces introduced during interaction and isolates Chromium Autofill requests. Local Docker doctor passed. The fixture with a dynamic Canvas changed from a false PASS to 303 passes and two blocked surfaces. [CI](https://github.com/Hermenics/forge-design/actions/runs/48160852510)

Runtime support remains scoped to an attested local rootful Docker Engine on
Linux. The validation host used Linux Mint 22.3, kernel 7.0.0-44, Docker
29.10.1, cgroup v2 and enforcing AppArmor. Read the
[bounded storage report](006-bounded-proxy-storage.md) and
[late-surface report](007-late-surfaces-and-browser-services.md) for exact
quotas, lifecycle and the fresh smoke. Rootless Docker, Podman and Desktop
profiles were outside the accepted boundary. The architecture assumes a
trusted runtime/kernel and host broker, and does not inspect TLS tunnel
payloads. Worker deadlines stop processes after supervisor loss and exact
run recovery removes containers and volume objects.

## WR-BENCH-06 · Harbor Signals independent holdout

A fresh GPT-6.2 Sol medium executor rebuilt both original museum routes from
visible observations using the `b5b199f` Forge snapshot. The reference was
authored independently. The replica used HTML, CSS, JavaScript and original
SVG redraws. Source code and original illustrations were excluded from the
rebuild's inputs. The executor took about 11 minutes. Token consumption was
unavailable. Its default Docker profile did not match the new engine, so
the executor used ordinary Chromium for observer checks. The evaluator
used a fresh approved Docker profile and the shipped `e7922c9` engine for
the formal evidence.

Both servers answered real HTTP preview requests. The reduced-motion
capture used the same reviewed case spec on both sides, separately mapped
for rewritten controls. The default visual policy stayed at 1% changed
pixels and 1.5 mean absolute RGB difference. Paired images and heatmaps are
in the ZIP.

| Route | Desktop initial changed pixels / MAE | Mobile initial changed pixels / MAE | Scope verdict |
| --- | ---: | ---: | --- |
| Exhibit | 3.9695% / 2.8612 | 7.1363% / 5.4594 | PARTIAL, 193 passed, 127 failed, 2 blocked |
| Visit | 4.6103% / 4.2311 | 10.1273% / 9.1870 | PARTIAL, 191 passed, 51 failed, 2 blocked |

The first fold on both screens preserves the hierarchy, headings, overall
palette and dimensions. The redrawn harbor chart approximates the surface
and gradients. The visit page shifts the hours and program rows vertically
by a few pixels, which accounts for some of the high changed-pixel rate
alongside differences in wording and decoration. Lower-page findings
include gauge geometry, static versus moving graphics in the reduced-motion
scope, headings and different asset hashes. Side-by-side visual review
confirms these are material differences for a strict reproduction.

The formal visit flow passed all eight viewport action cases. The exhibit
passed its routes, notes dialog, focus return and current-direction
switch. The carousel buttons worked, including keyboard activation, but
the carousel region itself was not focusable, unlike the source. Both
formal focus assertions failed. The later action in those two sequences is
unverified by the formal gate. The executor separately tested arrow keys
with focus on a carousel control. The captured exhibit pair also recorded
a connection reset from the exact local replica origin, retained in the
audit. Both routes reached Canvas content and retained a blocked
special-surface check in each viewport. The independent replica's graphics
and timing are approximations.

## Convergence and limits

The three classes remain distinct. [The prior iteration](005-benchmark-iteration.md)
compares independent Field Notes runs, the licensed Bootstrap source-assisted
case and the Seed Library import. Seed Library passed 234 checks. Bootstrap
matched 62 settled screenshots exactly, with diagnosed timing and action
limitations in its different runs. The fresh Harbor archive preserved
static markup, navigation and program scroll while leaving application
behavior and Canvas reconstruction partial. The fresh independent build
preserved the central workflow with lower strict fidelity.

The hardening and evidence changes passed positive and negative engine
tests. The remaining limits are concentrated in independent visual fidelity,
unsupported graphics, intentionally inert archives and hosts outside the
attested profile. A green runtime does not stand in for a design or
interaction pass. The next skill iteration concerns terminal applications.
