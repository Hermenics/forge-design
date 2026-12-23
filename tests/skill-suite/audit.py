"""Check the checkout as a relocatable package using the shipped entry points."""

import argparse
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml


def inventory(root):
    return {
        "forge-design": root / "SKILL.md",
        **{path.parent.name: path for path in sorted((root / "skills").glob("*/SKILL.md"))},
    }


def audit(root, briefs):
    cases = inventory(root)
    issues = {key: [] for key in cases}
    for folder in sorted((root / "skills").iterdir()):
        if folder.is_dir() and not folder.name.startswith((".", "_")) and folder.name not in cases:
            issues["forge-design"].append(f"Missing entry point for skills/{folder.name}")
    entry = cases["forge-design"].read_text()
    catalog = re.findall(
        r"\]\(skills/([^/]+)/SKILL.md\)",
        entry.split("## Additional skills")[-1].split("## Starter components")[0],
    )
    assigned = [
        name
        for brief in sorted(briefs.glob("*.md"))
        for name in re.findall(r"^## ([a-z0-9-]+)$", brief.read_text(), re.MULTILINE)
    ]
    if sorted(cases) != sorted(assigned):
        issues["forge-design"].append(
            f"Brief inventory mismatch. Expected {sorted(cases)}, got {sorted(assigned)}"
        )
    if sorted(catalog) != sorted(set(cases) - {"forge-design"}):
        issues["forge-design"].append(
            "The relative recipe catalog must link each bundled skill exactly once."
        )
    for name, path in cases.items():
        raw = path.read_text()
        try:
            header, meta, _ = raw.split("---", 2)
            data = yaml.safe_load(meta)
            if (
                header
                or data.get("name") != name
                or not isinstance(data.get("description"), str)
                or not data["description"].strip()
            ):
                raise ValueError("missing or mismatched metadata")
        except (ValueError, AttributeError, yaml.YAMLError) as error:
            issues[name].append(f"Invalid front matter in {path.name}: {error}")
    for file in [
        root / "SKILL.md",
        root / "README.md",
        *(root / "skills").rglob("*.md"),
        *(root / "references").rglob("*.md"),
    ]:
        owner = file.relative_to(root).parts
        name = owner[1] if owner[0] == "skills" and owner[1] in issues else "forge-design"
        code = False
        for line_no, line in enumerate(file.read_text().splitlines(), 1):
            if line.lstrip().startswith("```"):
                code = not code
            if code:
                continue
            for ref in re.findall(r"\]\(([^\s)]+)\)", line):
                url = urlsplit(ref)
                if url.scheme or url.netloc:
                    continue
                location = f"{file.relative_to(root)}:{line_no}"
                target = (file.parent / unquote(url.path)).resolve() if url.path else file
                if not target.is_relative_to(root) or not target.is_file():
                    issues[name].append(f"{location} unresolved local target {ref}")
                elif url.fragment and target.suffix == ".md":
                    headings = re.findall(r"^#+\s+(.+)$", target.read_text(), re.MULTILINE)
                    anchors = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
                    if unquote(url.fragment) not in anchors:
                        issues[name].append(f"{location} missing section {ref}")
    for file in sorted((root / "starter-components").glob("*.js*")):
        if f"](starter-components/{file.name})" not in entry or "BEGIN USAGE" not in file.read_text():
            issues["forge-design"].append(f"Missing starter mapping or usage for {file.name}")
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    results = audit(args.root.resolve(), Path(__file__).resolve().parent / "briefs")
    print(json.dumps(results, indent=2))
    raise SystemExit(int(any(results.values())))
