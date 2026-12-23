"""Freeze the local instruction package separately from fixtures and deliverables."""

import argparse
import json
import shutil
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONTENT = ["LICENSE", "README.md", "SKILL.md", "skills", "references", "starter-components", "evaluations"]


def files(root, names):
    for name in names:
        base = root / name
        for path in sorted(base.rglob("*")) if base.is_dir() else [base]:
            if path.is_symlink():
                raise ValueError(f"Unexpected link in input: {path}")
            if (
                not path.is_file()
                or any(
                    i in {"__pycache__", ".DS_Store", "node_modules", ".venv"}
                    for i in path.relative_to(root).parts
                )
                or path.suffix == ".pyc"
            ):
                continue
            if not path.resolve().is_relative_to(root):
                raise ValueError(f"Unexpected link in input: {path}")
            yield path.relative_to(root)


def digest(root, names):
    return {str(i): sha256((root / i).read_bytes()).hexdigest() for i in files(root, names)}


def freeze(root, target):
    before = digest(root, CONTENT)
    target.mkdir(parents=True, exist_ok=False)
    for item in before:
        dest = target / item
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / item, dest)
    if before != digest(target, CONTENT):
        raise RuntimeError("Snapshot does not match the package")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("round", type=Path)
    parser.add_argument(
        "--existing", action="store_true", help="Record an existing snapshot without rewriting it"
    )
    parser.add_argument("--check", action="store_true", help="Check a recorded snapshot and its briefs")
    args = parser.parse_args()
    snapshot, run = args.snapshot.resolve(), args.round.resolve()
    if not args.existing and not args.check:
        freeze(ROOT, snapshot)
    record = {"package": digest(snapshot, CONTENT), "briefs": digest(HERE, ["briefs"])}
    path = run / "inputs.json"
    if args.check:
        if json.loads(path.read_text()) != record:
            raise RuntimeError("Recorded inputs changed")
    else:
        run.mkdir(parents=True, exist_ok=True)
        with path.open("x") as f:
            json.dump(record, f, indent=2)
    print(f"{run.name}: {len(record['package'])} package files, {len(record['briefs'])} inputs")


if __name__ == "__main__":
    main()
