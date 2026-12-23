"""Independent task checks. Run only on trusted local benchmark artifacts."""

import argparse
import json
import os
import re
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from audit import audit
from browser_checks import browser_case
from file_checks import file_case

HERE = Path(__file__).resolve().parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


class Case:
    def __init__(self, name, folder, issues, root):
        self.name, self.folder, self.root = name, folder, root
        self.out = folder.parent / "_checks" / name
        self.out.mkdir(parents=True, exist_ok=True)
        self.results = []
        self.record("Package", "Metadata, routing and local references", not issues, issues)

    def record(self, gate, label, passed, observed=None):
        self.results.append({"gate": gate, "label": label, "passed": bool(passed), "observed": observed})

    def main(self, label, passed, observed=None):
        self.record("Delivery", label, passed, observed)

    def edge(self, label, passed, observed=None):
        self.record("Resilience", label, passed, observed)

    def evidence(self):
        review = self.folder / "review.md"
        proofs = [f.name for f in (self.folder / "evidence").rglob("*") if f.is_file() and f.stat().st_size]
        scripts = [
            f.name
            for f in self.folder.iterdir()
            if f.is_file()
            and f.stat().st_size
            and re.search("check|test|verify|audit|qa", f.stem, re.IGNORECASE)
            and f.suffix in (".py", ".sh", ".mjs", ".cjs", ".js", ".ts")
        ]
        self.record(
            "Evidence",
            "Review, script and nonempty evidence",
            review.is_file() and review.stat().st_size and proofs and scripts,
            {"files": len(proofs), "scripts": sorted(scripts)},
        )

    def save(self):
        for gate in ["Delivery", "Resilience", "Evidence"]:
            if not any(r["gate"] == gate for r in self.results):
                self.record(gate, "No check was completed", False)
        (self.out / "checks.json").write_text(
            json.dumps(self.results, indent=2, ensure_ascii=False, default=str)
        )
        failures = [r["label"] for r in self.results if not r["passed"]]
        print(self.name, len(self.results), "probes", failures or "OK", flush=True)
        return not failures


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("round", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    root, folder = args.snapshot.resolve(), args.round.resolve()
    issues = audit(root, HERE / "briefs")
    success = True
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("FORGE_CHROME", CHROME))
        for name in args.cases or issues:
            case = Case(name, folder / name, issues[name], root)
            try:
                case.evidence()
                if not file_case(case, browser):
                    browser_case(case, browser)
            except Exception as error:  # noqa: BLE001 - retain the full trace and fail the case
                case.record(
                    "Delivery", "Incomplete probe: " + str(error)[:220], False, traceback.format_exc()
                )
            success = case.save() and success
        browser.close()
    raise SystemExit(int(not success))


if __name__ == "__main__":
    run()
