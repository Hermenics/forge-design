"""Combine independent probes and signed-off design review, retaining every attempt."""

import argparse
import csv
import json
import re
from html import escape
from pathlib import Path

from audit import inventory
from snapshot import digest

HERE = Path(__file__).resolve().parent
GATES = ["Package", "Delivery", "Resilience", "Design", "Evidence"]
STARTERS = {
    "flier": "doc-page inline",
    "3d-object": "three-d-stage inline",
    "make-a-deck": "deck-stage inline",
}
EXPECTED_STARTERS = {
    f"{name} {mode}"
    for name in ("deck-stage", "doc-page", "image-slot", "three-d-stage")
    for mode in ("external", "inline")
} | {"ios-frame", "android-frame", "browser-window", "macos-window", "tweaks-panel", "animations-v3"}
ARTIFACTS = {
    "flier": "proof.pdf",
    "make-a-doc": "proof.pdf",
    "save-as-pdf": "output.pdf",
    "3d-object": "lamp.glb",
    "video-production": "output.mp4",
    "cli-frontend": "app.cjs",
    "terminal-design": "art.cjs",
    "website-replication": "review.md",
    "handoff-to-code": "handoff.zip",
    "export-as-pptx-editable": "output.pptx",
    "export-as-pptx-screenshots": "output.pptx",
}


def regressions(path):
    folder = path / "_regressions"
    notes = json.loads((folder / "deck-notes.json").read_text())
    media = json.loads((folder / "media.json").read_text())
    if len(notes) != 2 or {r["mode"] for r in notes} != {"early", "late"}:
        raise ValueError("Both starter load orders are required")
    return {
        "deck-notes": [r["passed"] is True for r in notes],
        "media": [media["explicit_browser_pass"] is True, media["mono_export_pass"] is True],
    }


def regression_key(name):
    if name in ("make-a-deck", "slide-design"):
        return "deck-notes"
    return "media" if name == "video-production" else ""


def collect(path, cases):
    notes = json.loads((path / "review.json").read_text())
    if set(notes) != set(cases):
        raise ValueError(f"{path.name} missing or unexpected reviews: {set(notes) ^ set(cases)}")
    starter_rows = json.loads((path / "_starters/checks.json").read_text())
    starters = {r["name"]: r for r in starter_rows}
    if len(starter_rows) != 14 or set(starters) != EXPECTED_STARTERS:
        raise ValueError("Incomplete or unexpected starter run")
    if any(type(r.get("passed")) is not bool for r in starter_rows):
        raise ValueError("Invalid starter verdict")
    rows = []
    for name in cases:
        checks = json.loads((path / "_checks" / name / "checks.json").read_text())
        strength, weakness, action, *verdict = notes[name]
        if (
            not isinstance(notes[name], list)
            or not all(isinstance(v, str) and v.strip() for v in [strength, weakness, action])
            or len(verdict) > 1
            or (verdict and not isinstance(verdict[0], list))
        ):
            raise ValueError(f"Invalid independent review on {name}")
        if any(
            r["gate"] not in set(GATES) - {"Design"} or type(r.get("passed")) is not bool for r in checks
        ):
            raise ValueError(f"Unexpected probe or verdict on {name}")
        failures = set(verdict[0] if verdict else [])
        if not failures <= set(GATES):
            raise ValueError(f"Unknown review criterion for {name}")
        for gate in ("Package", "Delivery", "Resilience", "Evidence"):
            probes = [r for r in checks if r["gate"] == gate]
            if not probes or not all(r["passed"] is True for r in probes):
                failures.add(gate)
        if name in STARTERS and not starters[STARTERS[name]]["passed"]:
            failures.add("Package")
        if name == "forge-design" and not all(s["passed"] for s in starters.values()):
            failures.add("Package")
        key = regression_key(name)
        if key and not all(regressions(path)[key]):
            failures.add("Package")
        artifact = Path(path.name) / name / ARTIFACTS.get(name, "index.html")
        if not (path.parent / artifact).is_file() or not (path.parent / artifact).stat().st_size:
            failures.add("Delivery")
        rows.append(
            {
                "round": path.name,
                "skill": name,
                "score": 100 - 20 * len(failures),
                **{k: "FAIL" if k in failures else "PASS" for k in GATES},
                "strength": strength,
                "weakness_or_limit": weakness,
                "action": action,
                "artifact": str(artifact),
                "checks": len(checks),
                "passed": sum(r["passed"] is True for r in checks),
            }
        )
    return rows


def preview(root, key, name):
    """Link genuine evidence at full resolution, without embedding active case code."""
    case = root / key / name
    checks = root / key / "_checks" / name
    assignments = {
        "3d-object": [case / "three-quarter.png", case / "side.png"],
        "animated-video": [checks / f"seek-{i}.png" for i in (1, 3)],
        "make-a-deck": [checks / f"slide-{i}.png" for i in (1, 2, 3)],
        "slide-design": [checks / f"slide-{i}.png" for i in (1, 2, 3)],
        "video-production": [checks / "filmstrip.png"],
        "flier": [checks / "proof-1.png", checks / "a4-1.png"],
        "make-a-doc": sorted(checks.glob("proof-*.png")),
        "handoff-to-code": [checks / "extracted.png"],
        "save-as-pdf": sorted(checks.glob("output-*.png")),
        "hi-fi-design": [checks / "Chalk.png", checks / "Cobalt.png"],
        "html-email": [checks / "wide.png", checks / "inline-320.png"],
        "make-tweakable": [checks / "wide.png", checks / "tweaked.png"],
        "interactive-prototype": [checks / "wide.png", checks / "full.png"],
        "ai-api-in-prototypes": [checks / "wide.png", checks / "malformed.png"],
        "create-design-system": [checks / "wide.png", checks / "alternate-theme.png"],
        "frontend-design": [checks / "wide.png", checks / "large-type.png"],
        "save-as-standalone-html": [checks / "wide.png", checks / "offline.png"],
        "website-replication": sorted((case / "evidence").rglob("desktop/initial/side-by-side.png"))[:2],
    }
    if name == "make-tweakable":
        for filename in ("long-words-360.png", "edited-360.png", "long-copy-360.png"):
            natural = case / "evidence" / filename
            if natural.is_file():
                assignments[name].insert(1, natural)
                break
    if name == "website-replication" and (case / "evidence/latest.json").is_file():
        run = json.loads((case / "evidence/latest.json").read_text()).get("evidence_directory")
        if run and Path(run).name == run:
            assignments[name] = sorted((case / "evidence" / run).rglob("desktop/initial/side-by-side.png"))[
                :2
            ]
    if name == "website-replication" and not assignments[name]:
        assignments[name] = sorted((case / "evidence").rglob("side-by-side.png"))[:2]
    if name == "3d-object" and not any(f.is_file() for f in assignments[name]):
        assignments[name] = sorted(case.rglob("*.png"))[:2]
    if name.startswith("export-as-pptx"):
        selected = sorted(checks.glob("render-*.png"))
    elif name in {"cli-frontend", "terminal-design"}:
        candidates = sorted((case / "evidence").rglob("*.png"))
        selected = [x for x in candidates if any(k in x.stem for k in ("wide", "80x24", "live-64"))][:1]
        selected += [
            x for x in candidates if any(k in x.stem for k in ("narrow", "compact", "32x10", "live-28"))
        ][:1]
        if not selected:
            selected = [x for x in candidates if "before" not in x.name and "small" not in x.name][:2]
    else:
        selected = assignments.get(name, [checks / "wide.png", checks / "narrow.png"])
    links = []
    for file in selected:
        if file.is_file() and file.resolve().is_relative_to(root):
            href = escape(file.relative_to(root).as_posix(), quote=True)
            label = escape(file.stem.replace("-", " "), quote=True)
            if name == "website-replication" and file.name == "side-by-side.png":
                label = escape(
                    (file.parents[2] if file.parent.name == "initial" else file.parent).name.replace(
                        "-", " "
                    )
                )
            links.append(
                f'<a href="{href}"><img loading="lazy" src="{href}" alt="{name} {label}">'
                f"<span>{label}</span></a>"
            )
    return '<div class="proofs">' + "".join(links) + "</div>" if links else ""


def assignments_from_briefs(root):
    """Include the actual prompt in the report, preserving the frozen wording."""
    prompts = {}
    for file in sorted((root / "briefs").glob("*.md")):
        sections = re.split(r"^## ([a-z0-9-]+)\s*$", file.read_text(), flags=re.MULTILINE)
        for name, text in zip(sections[1::2], sections[2::2], strict=True):
            if name in prompts or not text.strip():
                raise ValueError(f"Expected exactly one nonempty assignment for {name}")
            prompts[name] = text.strip()
    return prompts


def render(rounds, root):
    source = (HERE / "report.html").read_text()
    latest = rounds[-1]
    prompts = assignments_from_briefs(root)
    if set(prompts) != {row["skill"] for row in latest}:
        raise ValueError("The report requires one prompt per skill")
    cards, summary = [], []
    for rows in rounds:
        reg = regressions(root / rows[0]["round"])
        count = sum(sum(values) for values in reg.values())
        starter = json.loads((root / rows[0]["round"] / "_starters/checks.json").read_text())
        summary.append(
            f'<tr><th><a href="{rows[0]["round"]}/inputs.json">{escape(rows[0]["round"].upper())}</a></th>'
            f"<td>{sum(r['score'] == 100 for r in rows)} / {len(rows)}</td>"
            f"<td>{sum(r['passed'] for r in rows)} / {sum(r['checks'] for r in rows)}</td>"
            f'<td><a href="{rows[0]["round"]}/_starters/checks.json">'
            f"{sum(r['passed'] for r in starter)} / {len(starter)}</a></td>"
            f'<td><a href="{rows[0]["round"]}/_regressions/">{count} / 4</a></td></tr>'
        )
    for idx, last in enumerate(latest):
        name = last["skill"]
        body, scores = [], []
        for rows in rounds:
            row = rows[idx]
            key = row["round"]
            reg = regression_key(name)
            reg_link = f'<a href="{key}/_regressions/{reg}.json">Regression proof</a>' if reg else ""
            if name in {"cli-frontend", "terminal-design"}:
                reg_link += f'<a href="{key}/_checks/{name}/quit.txt">Live terminal</a>'
            if name == "website-replication":
                reg_link += f'<a href="{key}/_checks/{name}/units.log">Unit test log</a>'
            if name == "ai-api-in-prototypes":
                reg_link += f'<a href="{key}/{name}/review.md">Local server instructions</a>'
            tags = "".join(f'<span class="{row[gate]}">{gate} · {row[gate]}</span>' for gate in GATES)
            scores.append(f'<b class="{"PASS" if row["score"] == 100 else "FAIL"}">{row["score"]}</b>')
            body.append(f'''<section><h3>{key.upper()} · {row["score"]}/100</h3>
<div class="tags">{tags}</div>{preview(root, key, name)}<dl><dt>Strength</dt><dd>{escape(row["strength"])}</dd>
<dt>Issue or limit</dt><dd>{escape(row["weakness_or_limit"])}</dd>
<dt>Follow-up</dt><dd>{escape(row["action"])}</dd></dl>
<nav><a href="{row["artifact"]}">Artifact</a><a href="{key}/{name}/review.md">Executor review</a>
<a href="{key}/_checks/{name}/checks.json">Checks ({row["passed"]}/{row["checks"]})</a>
{reg_link}<a href="{key}/{name}/evidence/">Evidence files</a></nav></section>''')
        changed = any(row[idx]["score"] != last["score"] for row in rounds)
        cards.append(f'''<details data-changed="{int(changed)}" data-skill="{name}" data-score="{last["score"]}">
<summary><strong>{name}</strong><span class="scores">{" → ".join(scores)}</span></summary>
<aside><b>Assignment</b> {escape(prompts[name])}</aside>
<div class="rounds">{"".join(body)}</div></details>''')
    return (
        source.replace("{{rows}}", "".join(summary))
        .replace("{{cards}}", "".join(cards))
        .replace("{{count}}", str(len(latest)))
        .replace("{{rounds}}", str(len(rounds)))
        .replace("{{full}}", str(sum(r["score"] == 100 for r in latest)))
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", type=Path)
    parser.add_argument("rounds", nargs="+")
    args = parser.parse_args()
    lab = args.lab.resolve()
    if len(set(args.rounds)) != len(args.rounds) or any(
        not re.fullmatch(r"[a-zA-Z0-9_-]+", f) for f in args.rounds
    ):
        parser.error("Use distinct round directory names inside the lab")
    cases = inventory(HERE.parents[1])
    if any(not re.fullmatch(r"[a-z0-9-]+", key) for key in cases):
        parser.error("Unexpected skill name")
    manifest = None
    for folder in args.rounds:
        data = json.loads((lab / folder / "inputs.json").read_text())
        if not data.get("briefs") or not data.get("package"):
            parser.error("Missing recorded inputs for " + folder)
        if manifest is not None and data["briefs"] != manifest:
            parser.error("Cannot compare rounds with different briefs")
        manifest = data["briefs"]
    if digest(HERE, ["briefs"]) != manifest:
        parser.error("The installed briefs differ from the recorded inputs")
    if not (lab / "briefs").exists():
        import shutil

        shutil.copytree(HERE / "briefs", lab / "briefs")
    if digest(lab, ["briefs"]) != manifest:
        parser.error("The lab copy of the briefs differs from the recorded inputs")
    rounds = [collect(lab / folder, cases) for folder in args.rounds]
    rows = [row for group in rounds for row in group]
    for group in rounds:
        save_scores(lab / group[0]["round"], group)
    save_scores(lab, rows)
    (lab / "index.html").write_text(render(rounds, lab))
    for group in rounds:
        print(group[0]["round"], [(r["skill"], r["score"]) for r in group if r["score"] < 100])
    raise SystemExit(int(any(r["score"] != 100 for r in rounds[-1])))


def save_scores(lab, rows):
    (lab / "scores.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False))
    with (lab / "scores.csv").open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
