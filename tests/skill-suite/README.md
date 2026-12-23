# Forge Design task suite

This is a local, artifact-based evaluation of the main entry point and every bundled recipe. The fixtures are fictional. Keep run outputs outside the package. The scope of a score is the exact brief and observed environment.

See the [three-round score table and findings](RESULTS.md) for the completed evaluation.

## Run

1. Use a clean checkout at `~/forge-design`. The reference host uses macOS, Python 3.12, Node, Chrome, FFmpeg with FFprobe, Blender, LibreOffice (`soffice`) and Poppler (`pdftoppm`). The printable checklist uses Arial, Georgia and Courier New in `/System/Library/Fonts/Supplemental`. See the briefs for exact paths. A different host needs matching tools and updated paths. Do not enable unsupported replication profiles.
2. Freeze the package before each round with `snapshot.py`. It copies the package, including untracked package fixes, into a fresh directory. Use `--existing` to record a snapshot made with `git archive`. Keep the checkout unchanged during execution.
3. Use one new GPT-6.2 Sol executor at medium effort without inherited context per group. Give it only the round directory, `briefs/common.md` and one of the other nine Markdown files in `briefs/`. Each heading assigns one case. Do not disclose earlier results. All source work, QA and repair by the executor belongs to that round. Use the same tasks again after fixing the package.
4. Run `python audit.py SNAPSHOT` and `python verify.py SNAPSHOT ROUND`. A final independent review must inspect the actual renders, source and test evidence. Never run unreviewed submissions on a personal machine. The verifier executes the local terminal demos and opens the local browser artifacts. Extra integration tests requiring Linux Docker remain separate.
5. Record strengths, concrete faults, evidence and changes by skill. Recheck every failed criterion and repeat the full suite. Preserve the earlier evidence. If a verifier assumption proves invalid, correct the verifier, explain why and replay it against all rounds.

## Fixed scoring

Use five binary checks per case, worth 20 points each. Missing evidence earns zero for its check. A failed check cannot be offset by other cases.

- **Package**. Metadata and local references resolve in a relocated checkout. The parent must index all recipes and starters. The selected guidance must be consistent with the supported route.
- **Delivery**. The required artifact, content, data, medium and primary behavior match the brief.
- **Resilience**. The case-specific stress conditions in the brief hold, including relevant fallback, error recovery, narrow rendering, export fidelity or platform refusal. For replication, the offline engine unit suite must pass. A blocked live capture cannot count as a live test.
- **Design**. Inspect actual output independently for readability, composition, hierarchy and fitness for purpose. For a platform decision, inspect clarity and usefulness of the decision and evidence. For a targeted edit, inspect visual preservation.
- **Evidence**. The executable check, captured results and review agree with the delivered artifact. No fabricated or materially overstated verification.

Automated failures veto the corresponding gate. An independent reviewer can identify additional failures even if probes pass. Record the reason. Do not use screenshots alone to infer functionality or technical success alone to infer visual quality. Scores do not establish universal quality, production readiness, human preference, or compatibility outside tested paths.

## Commands

Run these commands from this directory in a new lab. Keep the snapshot and
its run as siblings. The shared brief assumes the default paths. Use a fresh
folder for each new run and leave earlier evidence intact.

```sh
lab="$HOME/forge-design-lab"
mkdir -p "$lab"
python3.12 -m venv "$lab/.venv"
. "$lab/.venv/bin/activate"
python -m pip install -r requirements.txt
cp package.json package-lock.json "$lab/"
(cd "$lab" && npm ci --ignore-scripts)
python -m unittest -v test_suite
node --check starters.cjs
node --check contrast.js
```

Create the snapshot, run nine independent executor sessions and inspect their
outputs before continuing. Keep the logs even when a command returns nonzero.
A failed test contributes to the score and warrants investigation.

```sh
python snapshot.py "$lab/revision-1" "$lab/r1"
python audit.py "$lab/revision-1" > "$lab/r1/audit.json"
# Run the nine groups in separate executor sessions, then inspect the outputs.
node starters.cjs "$lab/revision-1" "$lab/r1"
python deck_notes.py "$lab/revision-1" "$lab/r1/_regressions"
python media_regression.py "$lab/revision-1" "$lab/r1"
python verify.py "$lab/revision-1" "$lab/r1"
python snapshot.py "$lab/revision-1" "$lab/r1" --check
```

For each round, write `review.json` keyed by exact skill name. Each value is
an array containing the observed strength, issue or limitation, follow-up, and
an optional array of failed gate names. The five names are case-sensitive.
The reviewer must inspect the actual renders, interaction results and supporting
files before recording a verdict. The report combines failed automatic and
review gates, counting a failed gate only once. This sample records a visual failure.

```json
{
  "make-a-deck": [
    "The chart values matched the input.",
    "Axis text was invisible on a light background.",
    "Set the foreground with the slide background and check the rendered labels.",
    ["Design"]
  ]
}
```

After review, correct the package and repeat the full run with new paths.
Write `method.md` and `changes.md` in the lab root. Record actual versions,
scope, deviations, corrections and links to the matching evidence. Generate
the report with the round directories in chronological order.

```sh
python report.py "$lab" r1 r2 r3
python checklist.py "$lab"
python check_report.py "$lab"
```

The static report uses relative file links and requires no server. The report
builder rewrites the per-round and combined score files and exits with a failure
if the newest round has a score below 100. The last command compares all scores
across HTML, CSV, JSON and PDF. It checks links, decoded previews, case filters
and layouts at 320, 360 and 1280 CSS pixels. Keep generated work and host logs
outside the repository.

## Regression coverage

- Exercise the live lighthouse at 28 columns by 10 rows, including scene and exit legend. Compare static captures and replay a real terminal stream after resize.
- Check the category and value ranges referenced by the saved PowerPoint chart. Verify both active source ranges and displayed values.
- After a reservation, wait for the confirmed state on the matching tool card before reloading. Check both names, cancel Lathe and verify that only Press stays reserved.
- Check the center and edges of the email link with head styles removed at both widths.
- Load speaker notes both before and after page parsing. Check per-slide overrides, reordering, insertions and removals.
- Test explicit browser selection and an actual four-second mono AAC export. A raw FFmpeg control at 192 kb/s timed out after five seconds on the reference machine for this cue. This diagnostic is recorded separately. The product check requires a complete, decodable single-channel export with the expected sample rate, duration and frame count.

The independent probes test this suite's exact content and selectors. They
are not a generic quality metric. Review mismatches before scoring. The
starter checks cover registration and selected mounts. For capture-related
work, the reference environment is a blocked macOS host. Real-container
validation is a separate Linux workflow in the replication package.
