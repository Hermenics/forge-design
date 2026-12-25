"""Build the shared plugin from tracked public files and check release consistency."""

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/forge-design"


def package(destination):
    files = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "README.md", "LICENSE", "SKILL.md",
         "skills", "references", "starter-components", "evaluations/website-replication"],
        cwd=ROOT,
    )
    for name in files.decode().split("\0"):
        if name:
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    manifests = [
        json.loads((PLUGIN / f".{client}-plugin/plugin.json").read_text())
        for client in ("codex", "claude")
    ]
    if manifests[0]["version"] != manifests[1]["version"]:
        raise SystemExit("Plugin versions must match")
    destination = PLUGIN / "skills/forge-design"
    with tempfile.TemporaryDirectory(dir=PLUGIN) as directory:
        expected = Path(directory) / "forge-design"
        package(expected)
        if args.check:
            for root in (expected, destination):
                for file in root.rglob("*"):
                    if not file.is_file():
                        continue
                    relative = file.relative_to(root)
                    actual = destination / relative
                    source = expected / relative
                    if (not source.is_file() or not actual.is_file()
                            or source.read_bytes() != actual.read_bytes()
                            or source.stat().st_mode != actual.stat().st_mode):
                        raise SystemExit(f"Package mismatch: {relative}")
            return
        if destination.exists():
            shutil.rmtree(destination)
        destination.parent.mkdir(exist_ok=True)
        expected.rename(destination)


if __name__ == "__main__":
    main()
