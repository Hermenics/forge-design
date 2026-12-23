"""Reproduce a native AAC stall with an original mono cue and a short Canvas export."""

import argparse
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import wave
from pathlib import Path

import numpy as np

from verify import CHROME

SCENE = """<!doctype html><style>body{margin:0}</style><canvas id="stage" width="240" height="128"></canvas>
<script>
window.VIDEO={width:240,height:128,duration:4,fps:6}
const pen=document.querySelector('canvas').getContext('2d')
window.renderAt = t=>{
 pen.fillStyle='#162925'
 pen.fillRect(0,0,240,128)
 pen.fillStyle='#ffc888'
 pen.fillRect(10+48*t,45,38,38)
}
</script>"""


def cue(file):
    # Recreate the two measured tones from the second media assignment.
    rate = 48_000
    samples = np.zeros(4 * rate)
    for offset, pitch, length in [(16_000, 349.228, 0.58), (128_000, 523.251, 0.74)]:
        t = np.arange(round(length * rate)) / rate
        gain = np.sin(np.pi / 2 * np.minimum(t / 0.024, 1)) ** 2
        fade = np.cos(np.pi / 2 * t / length) ** 2 * np.exp(-t / 0.48)
        first = np.sin(2 * np.pi * pitch * t)
        second = 0.14 * np.sin(4 * np.pi * pitch * t) * np.exp(-t / 0.18)
        samples[offset : offset + len(t)] += 0.104 * gain * fade * (first + second)
    with wave.open(str(file), "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", "uncompressed"))
        wav.writeframes(np.rint(samples * 32767).astype("<i2").tobytes())


def invoke(args, cwd, env, timeout=18):
    start = time.monotonic()
    with subprocess.Popen(
        args,
        cwd=cwd,
        env=env,
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as proc:
        try:
            stdout, stderr = proc.communicate(timeout=timeout)
            outcome = "completed" if proc.returncode == 0 else "rejected"
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            stdout, stderr = proc.communicate()
            outcome = "timeout"
        return {
            "status": outcome,
            "returncode": proc.returncode,
            "seconds": round(time.monotonic() - start, 3),
            "args": args,
            "output": stdout[-900:],
            "error": stderr[-900:],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("round", type=Path)
    args = parser.parse_args()
    script = args.snapshot.resolve() / "skills/video-production/scripts/render_html.mjs"
    out = args.round.resolve() / "_regressions"
    out.mkdir(parents=True, exist_ok=True)
    module = args.round.resolve().parent / "node_modules/playwright"
    chrome = os.environ.get("FORGE_CHROME", CHROME)
    results = {}
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        env = {**os.environ, "TMPDIR": str(root), "PLAYWRIGHT_MODULE": str(module)}
        cue(root / "cue.wav")
        (root / "scene.html").write_text(SCENE)
        # Select the installed system browser in older releases which cannot
        # accept an executable path. All rendering, encoding and file checks
        # continue to run in the unmodified script from that round.
        adapter = root / "browser.cjs"
        adapter.write_text(
            "const pw=require(" + json.dumps(str(module)) + ");\n"
            "module.exports={chromium:{launch:opts=>pw.chromium.launch({...opts,executablePath:"
            + json.dumps(chrome)
            + "})}};\n"
        )
        cmd = ["node", str(script), "scene.html", "--out", "probe.mp4", "--audio", "cue.wav"]
        for bitrate in ("128k", "192k"):
            control = [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-i",
                "cue.wav",
                "-c:a",
                "aac",
                "-b:a",
                bitrate,
                "-ar",
                "48000",
                "-f",
                "null",
                "-",
            ]
            results[bitrate] = invoke(control, root, env, 5)
        results["browser"] = invoke([*cmd, "--browser", chrome], root, env)
        results["explicit_browser_pass"] = results["browser"]["status"] == "completed"
        if (
            results["browser"]["status"] == "rejected"
            and "Unknown argument --browser" in results["browser"]["error"]
        ):
            results["legacy_browser_adapter"] = invoke(
                cmd, root, {**env, "PLAYWRIGHT_MODULE": str(adapter)}
            )
        target = root / "probe.mp4"
        good = False
        if target.is_file():
            streams = json.loads(
                subprocess.check_output(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-count_frames",
                        "-show_entries",
                        "stream=codec_name,nb_read_frames,channels,duration,sample_rate",
                        "-of",
                        "json",
                        str(target),
                    ]
                )
            )["streams"]
            results["streams"] = streams
            results["decode"] = invoke(
                ["ffmpeg", "-v", "error", "-xerror", "-i", "probe.mp4", "-f", "null", "-"], root, env
            )
            good = (
                len(streams) == 2
                and streams[0]["codec_name"] == "h264"
                and int(streams[0]["nb_read_frames"]) == 24
                and streams[1]["codec_name"] == "aac"
                and int(streams[1]["sample_rate"]) == 48000
                and streams[1]["channels"] == 1
                and all(abs(float(s["duration"]) - 4) < 0.05 for s in streams)
                and results["decode"]["status"] == "completed"
            )
            shutil.copy2(target, out / "probe.mp4")
        results["mono_export_pass"] = good
    (out / "media.json").write_text(json.dumps(results, indent=2))
    print("Browser selection:", results["explicit_browser_pass"], "Mono export:", good, flush=True)
    raise SystemExit(int(not good or not results["explicit_browser_pass"]))


if __name__ == "__main__":
    main()
