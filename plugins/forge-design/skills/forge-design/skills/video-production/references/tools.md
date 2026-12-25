# Toolchain and executable contracts

## Discovery

Check `ffmpeg -version`, `ffprobe -version`, `python3 --version`, `node --version`, relevant Python imports, and the project's package manifest/lockfile. Install Python dependencies into a project virtual environment and JavaScript dependencies into the project. Do not modify a user's working dependency lockfile casually.

Use argument arrays instead of shell interpolation for paths and titles. Treat metadata/captions as untrusted strings. Keep downloaded references and originals separate from generated outputs. Check process return codes; do not call a render successful because a filename exists from an earlier run.

## HyperFrames route

Official documentation is versioned and changes over time. The repository and
the target runtime's installed CLI are the authority if tutorials disagree.
Check whether the target agent supports a plugin manager; if it does, follow
that runtime's current installation instructions. Otherwise, check
`npx hyperframes skills update --help` and the repository's current standalone
skill instructions. Install only the needed workflows, then discover which
skills and commands actually loaded instead of assuming a universal invocation.

Create a project, confirm the available non-interactive initialization flags, run the installed authoring skill, and verify lint/runtime validation/render commands through `--help`. Record version and dependency lockfile. Do not hard-code commands from a different release. Official routes: https://github.com/heygen-com/hyperframes and https://hyperframes.app/docs/1-startup/2-quickstart .

## Remotion route

Load official agent skills if installed; consult https://www.remotion.dev/docs/ai/skills . Preserve existing React composition structure and use the project's package manager. Verify compositions, dimensions, durationInFrames, fps, installed media APIs, and render options. For 3D read https://www.remotion.dev/docs/three .

## Baseline EDL assembler

Run:

```bash
python3 SKILL_DIR/scripts/render_edl.py edit.json --out edit/draft.mp4
```

Schema example:

```json
{
  "width": 1080,
  "height": 1920,
  "fps": 30,
  "fit": "cover",
  "clips": [
    {"source": "media/camera.mp4", "in": 1.0, "out": 4.0,
     "audio": "media/microphone.wav", "audio_offset": 0.25,
     "note": "Best complete opening take"},
    {"source": "media/camera.mp4", "in": 8.0, "out": 11.0}
  ]
}
```

Paths are relative to the JSON location unless absolute. `audio_offset` means external_audio_time = camera_time + offset. `fit` accepts `cover` (center crop) or `contain` (letterbox); neither tracks subjects. Set `silent:true` only for intentionally silent source segments. Missing audio otherwise fails. Every clip must have an available complete video/audio interval; invalid intervals are rejected.

This script re-encodes each clip at consistent geometry/fps/audio settings and concatenates it. It quantizes duration to output frames and records the map in a sibling `.timeline.json`. It does not choose takes, transcribe, add graphics/captions, synchronize by correlation, apply drift correction, or make J/L edits. Use its output as a reliable rough cut, then composite/finish in the selected route. Do not call a rough cut finished if the requested creative work is missing.

## Deterministic HTML fallback

Copy `assets/starter.html` into the project; make original scene content. The page must expose:

```js
window.VIDEO = {width: 1920, height: 1080, duration: 18, fps: 30};
window.renderAt = async (seconds) => { /* set all scene state, render, await readiness */ };
```

Load assets before resolving `renderAt`. Do not use browser-clock animation or cumulative physics. Put a `<canvas id="stage">` in the page with the declared intrinsic dimensions; the helper captures that canvas. For DOM/SVG-heavy compositions use HyperFrames/Remotion or adapt this helper deliberately.

```bash
node SKILL_DIR/scripts/render_html.mjs scene.html --out edit/final.mp4 --audio audio/mix.wav
```

Use an available Playwright installation. Set `PLAYWRIGHT_MODULE` to its absolute module path when the helper is outside the project's module tree. By default Playwright starts its managed Chromium. To use an existing compatible Chrome or Chromium binary, append `--browser "/absolute/path/to/executable"`. Supply the executable itself, including the path inside an app bundle on macOS. The helper starts a fresh browser and does not attach to an existing session. Verify a short pilot with the selected version before a full render. The helper uses local file access, disallows HTTP(S) dependencies during rendering, records browser exceptions, captures every frame at `frame/fps`, then encodes/muxes using FFmpeg. It requires duration×fps to be integral and fails if supplied audio is shorter than the film. Longer audio is trimmed intentionally to the film length. The AAC target is 128 kb/s for mono or 192 kb/s otherwise. If the encoder times out, preserve the input and diagnose the audio and video streams separately. It preserves captured frames only with `--keep-frames`.

## Media review

```bash
python3 SKILL_DIR/scripts/media_review.py final.mp4 --out edit/review --analyze --times 0,1,2,5
```

Give each run a fresh review directory. A previous `report.json` is preserved and the command will reject reuse. Choose timestamps strictly before the source duration or omit `--times` for short videos.

Creates `probe.json`, `report.json`, actual decoded PNG frames, and `contact-sheet.jpg`. By default samples 12 timestamps across the playable interval. `--times` accepts explicit seconds and rejects out-of-range values. `--analyze` adds full-decode black/silence and EBU R128 logs; inspect them and interpret against the story. The report deliberately leaves subjective visual quality, lip sync, and listening unverified. Open the images and perform those checks separately.

## Caption map for the baseline cut

Provide a normalized JSON transcript, with word times in seconds on each camera
source's original timebase. Paths are relative to this transcript file:

```json
{"sources":[{"source":"media/camera.mp4","words":[
  {"id":"w001","text":"Hello","start":1.15,"end":1.48},
  {"id":"w002","text":"world.","start":1.55,"end":1.95}
]}]}
```

```bash
python3 SKILL_DIR/scripts/map_captions.py words.json edit/draft.timeline.json --out edit/captions
```

Writes `words.json` and `captions.srt` in a fresh directory. Matches source
identity, uses each clip's actual `start`, `length` and `output_start_frame`,
preserves source word IDs and groups readable cues without bridging hard cuts.
Source word IDs are unique within each source; use `(clip, source, id)` as an
output occurrence key when multiple sources or reused passages share IDs.
Words completely removed by the edit are absent. Partial-word intersections fail
with an actionable boundary diagnostic; move the cut or correct a demonstrably
wrong ASR boundary before proceeding. Do not change the transcript just to silence
the check. The helper does not burn captions into the video; composite the
verified cues in the chosen renderer. It maps normal-speed straight cuts only.

Check it without media dependencies:

```bash
python3 SKILL_DIR/scripts/map_captions.py --self-check
```

## Failures

Missing renderer: try the lightest feasible available route. Missing ASR: keep rough transcript/cut decisions unverified, or explain why automatic semantic cutting cannot be completed. Missing font: choose a licensed installed substitute and document it. Broken matte: use a clean inset. Browser blank frames: check dependencies/readiness and renderAt before expanding capture. Never conceal an unsupported tool with invented API calls.
