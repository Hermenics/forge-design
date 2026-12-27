"""Format and process checks independent of the executor's own QA scripts."""

import io
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import pymupdf
from PIL import Image
from wcwidth import wcswidth


def file_case(c, browser):
    if c.name == "the-welcome":
        recipe = (c.root / "skills/the-welcome/SKILL.md").read_text()
        expected = recipe.split("\n---\n")[-1].strip()
        reply = (c.folder / "welcome.md").read_text().strip()
        c.main("Verbatim English welcome with five prompts", reply == expected and reply.count("\n> ") == 5)
        localized = (c.folder / "welcome-pt.md").read_text().strip()
        c.edge("Portuguese context survives a bare invocation",
               localized.startswith("# ") and "Forge Design" in localized.splitlines()[0]
               and re.search(r"(?i)bem[- ]vind|boas[- ]vind|que bom|olá", localized)
               and re.findall(r"^\*\*(0[1-5]) ", localized, re.M) == ["01", "02", "03", "04", "05"]
               and localized.count("\n> ") == 5 and localized.endswith("?**")
               and not set(re.findall(r"^> .+", expected, re.M)).intersection(localized.splitlines()))
        c.edge("Explicit English overrides Portuguese context",
               (c.folder / "welcome-en.md").read_text().strip() == expected)
        routes = json.loads((c.folder / "routes.json").read_text())
        c.main("Introduction only", routes["intro"] == ["the-welcome"], routes)
        c.edge("Welcome screen is a UI request", "frontend-design" in routes["screen"]
               and "the-welcome" not in routes["screen"], routes)
        c.edge("Choice 02 starts a working prototype", "interactive-prototype" in routes["choice"]
               and "the-welcome" not in routes["choice"], routes)
    elif c.name in ("make-a-doc", "flier", "save-as-pdf"):
        paper(c)
    elif c.name in ("terminal-design", "cli-frontend"):
        terminal(c)
    elif c.name == "website-replication":
        replication(c)
    elif c.name.startswith("export-as-pptx"):
        powerpoint(c)
    elif c.name == "handoff-to-code":
        handoff(c, browser)
    elif c.name == "3d-object":
        model(c)
    elif c.name == "video-production":
        movie(c)
    else:
        return False
    return True


def pages(c, filename, size):
    with pymupdf.open(c.folder / filename) as doc:
        texts = []
        for n, page in enumerate(doc, 1):
            page.get_pixmap().save(c.out / f"{Path(filename).stem}-{n}.png")
            texts.append(" ".join(page.get_text().split()))
            dims = [page.rect.width, page.rect.height]
            c.edge(
                f"{filename} sheet {n} dimensions in points",
                all(abs(a - b) < 2 for a, b in zip(dims, size)),
                dims,
            )
        return texts


def paper(c):
    source = (c.folder / "index.html").read_text()
    c.main("Uses the requested document renderer", "<doc-page" in source)
    if c.name == "make-a-doc":
        texts = pages(c, "proof.pdf", [595, 842])
        c.main(
            "Flowing multi-page register", len(texts) > 1 and "Instrument register" in texts[0], len(texts)
        )
        found = []
        for i, text in enumerate(texts, 1):
            rows = re.findall(r"F-(\d{3})\s+(?:Bay )?([ABC])\s+(Service|Ready)", text)
            c.edge(
                f"Sheet {i} has a repeated header and intact rows",
                "Instrument Bay Status" in text and rows and len(rows) == text.count("F-"),
                [len(rows), text[:105]],
            )
            found.extend(rows)
        expected = [(f"{i:03d}", "ABC"[(i - 1) % 3], "Ready" if i % 6 else "Service") for i in range(1, 73)]
        c.main("All 72 IDs, bays and maintenance states in order", found == expected, len(found))
    elif c.name == "save-as-pdf":
        texts = pages(c, "output.pdf", [842, 595])
        required = [["Tide notes", "Low water 06:10", "Field log"], ["Dock roster", "Gate B opens 07:45"]]
        c.main(
            "Two selectable sheets, including animated copy",
            len(texts) == 2
            and all(s.lower() in text.lower() for text, lines in zip(texts, required) for s in lines),
            texts,
        )
        with pymupdf.open(c.folder / "output.pdf") as doc:
            links = [link.get("uri") for link in doc[0].get_links()]
            c.edge("External link survives print", "https://example.org/log" in links, links)
    else:
        for name, dims in [("proof.pdf", [612, 792]), ("a4.pdf", [595, 842])]:
            texts = pages(c, name, dims)
            c.main(
                f"{name} single page and complete copy",
                len(texts) == 1
                and all(
                    s.lower() in texts[0].lower()
                    for s in [
                        "Night Print Club",
                        "Friday 12 March",
                        "18:30",
                        "Studio 4",
                        "Free",
                        "Reserve at example.org/ink",
                    ]
                ),
                texts,
            )
            with pymupdf.open(c.folder / name) as doc:
                page = doc[0]
                w, h = page.rect.width, page.rect.height
                inset = min(
                    min(x / w, y / h, 1 - x2 / w, 1 - y2 / h) for x, y, x2, y2, *_ in page.get_text("words")
                )
                c.edge(f"{name} 4% text inset", inset >= 0.04, inset)


def terminal(c):
    import pty_checks

    for key in (b"q", b"\x03"):
        pty_checks.run(c, "app.cjs" if c.name == "cli-frontend" else "art.cjs", key)

    def run(*args):
        return subprocess.run(
            ["node", *args],
            cwd=c.folder,
            check=True,
            timeout=5,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            env={**os.environ, "TERM": "dumb"},
        ).stdout

    if c.name == "cli-frontend":
        rows = json.loads(run("app.cjs", "--json"))
        expected = [
            {"id": k, "name": v, "status": "Waiting"}
            for k, v in [("A1", "Mix"), ("B2", "São Paulo"), ("C3", "東京")]
        ]
        c.main("Structured output retains exact rows", rows == expected, rows)
        plain = run("app.cjs")
        c.edge(
            "Dumb pipe output is plain and complete",
            "\x1b" not in plain and all(r["name"] in plain for r in expected),
            plain,
        )
    else:
        for width in (28, 64):
            frames = [run("art.cjs", "--frame", str(i), "--width", str(width)) for i in range(8)]
            (c.out / f"frames-{width}.txt").write_text("\n".join(frames))
            c.main(f"At least four poses at {width}", len(set(frames)) >= 4, len(set(frames)))
            c.edge(
                f"Ten rows fit within {width} cells",
                all(
                    len(f.splitlines()) == 10 and all(0 <= wcswidth(row) <= width for row in f.splitlines())
                    for f in frames
                ),
            )
            c.edge(
                "Deterministic frame", run("art.cjs", "--frame", "3", "--width", str(width)) == frames[3]
            )
        ascii_frame = run("art.cjs", "--ascii")
        c.edge("Plain ASCII fallback", ascii_frame.isascii() and "\x1b" not in ascii_frame, ascii_frame)


def replication(c):
    base = c.root / "skills/website-replication"
    state = c.out / "state"
    env = {**os.environ, "XDG_STATE_HOME": str(state), "PYTHONDONTWRITEBYTECODE": "1"}
    # Local eligibility and offline units only. A live profile needs its own integration run.
    probe = subprocess.run(
        [sys.executable, "engine/forge.py", "sandbox", "doctor"],
        cwd=base,
        capture_output=True,
        text=True,
        timeout=90,
        env=env,
        check=False,
    )
    (c.out / "doctor.json").write_text(probe.stdout)
    report = json.loads(probe.stdout)
    c.main(
        "Unsupported host blocks real capture",
        report["status"] == "BLOCKED" and report["supported"] is False,
        report.get("reason"),
    )
    files = sorted(
        f.stem
        for f in (base / "tests").glob("test_*.py")
        if f.stem not in {"test_resource_limits", "test_sandbox_integration"}
    )
    cmd = [sys.executable, "-m", "unittest", "-v", *files]
    test = subprocess.run(
        cmd, cwd=base / "tests", env=env, capture_output=True, text=True, timeout=135, check=False
    )
    log = test.stdout + test.stderr
    (c.out / "units.log").write_text(log)
    c.edge(
        "Offline unit modules pass without skips",
        test.returncode == 0 and "skipped" not in log and "Ran " in log,
        log[-210:],
    )


def native_text(slide):
    # A line break within a PPTX paragraph is a vertical tab in python-pptx.
    # Preserve every word while allowing the same title to wrap onto two lines.
    return [" ".join(shape.text.split()) for shape in slide.shapes if shape.has_text_frame and shape.text]


def linked_values(workbook, formula):
    """Read a series in order from the worksheet range used by the chart."""
    from openpyxl.utils.cell import range_to_tuple

    sheet, bounds = range_to_tuple(formula)
    left, top, right, bottom = bounds
    if (left != right and top != bottom) or max(right - left, bottom - top) != 2:
        raise ValueError("The three points need one three-cell row or column")
    cells = workbook[sheet.replace("''", "'")].iter_rows(
        min_row=top, max_row=bottom, min_col=left, max_col=right, values_only=True
    )
    return [value for row in cells for value in row]


def powerpoint(c):
    from openpyxl import load_workbook
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    path = c.folder / "output.pptx"
    deck = Presentation(path)
    slides = list(deck.slides)
    c.main(
        "Three widescreen slides",
        len(slides) == 3 and abs(deck.slide_width / deck.slide_height - 16 / 9) < 0.001,
    )
    notes = [s.notes_slide.notes_text_frame.text.strip() if s.has_notes_slide else "" for s in slides]
    c.edge(
        "Exact notes and order",
        notes == ["Open the workshop.", "Count completed jobs.", "Confirm both leads."],
        notes,
    )
    if c.name.endswith("editable"):
        text = [native_text(s) for s in slides]
        c.main(
            "Native ordered titles",
            len(text) == 3
            and all(
                title in shapes
                for title, shapes in zip(["Repair night", "Jobs closed", "Next shift"], text)
            ),
            text,
        )
        c.main(
            "Native shape",
            any(s.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE for page in slides for s in page.shapes),
        )
        chart = next(s.chart for s in slides[1].shapes if s.has_chart)
        series = list(chart.series[0].values)
        labels = [x.label for x in chart.plots[0].categories]
        c.main(
            "Native chart categories and values",
            labels == ["Mon", "Tue", "Wed"] and series == [7, 11, 9],
            [labels, series],
        )
        data = chart.part.chart_workbook.xlsx_part.blob
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        try:
            references = [chart._chartSpace.xpath(f"//c:ser/c:{tag}//c:f") for tag in ("cat", "val")]
            if any(len(refs) != 1 for refs in references):
                raise ValueError("Expected one linked category and value range")
            formulas = [refs[0].text for refs in references]
            actual = [linked_values(wb, formula) for formula in formulas]
            c.edge(
                "Workbook ranges agree with the chart in order",
                actual == [labels, series],
                {"ranges": formulas, "values": actual},
            )
        finally:
            wb.close()
        table = next(s.table for s in slides[2].shapes if s.has_table)
        rows = [[cell.text for cell in row.cells] for row in table.rows]
        c.main(
            "Native table and exact cells",
            rows == [["Station", "Lead"], ["Wood", "Ari"], ["Textile", "Bea"]],
            rows,
        )
    else:
        images = []
        for i, page in enumerate(slides, 1):
            pic = page.shapes[0]
            c.main(
                f"Slide {i} only full-bleed picture",
                len(page.shapes) == 1
                and pic.shape_type == MSO_SHAPE_TYPE.PICTURE
                and max(
                    abs(pic.left),
                    abs(pic.top),
                    abs(pic.width - deck.slide_width),
                    abs(pic.height - deck.slide_height),
                )
                < 1000,
            )
            blob = pic.image.blob
            images.append(blob)
            im = Image.open(io.BytesIO(blob))
            c.edge(
                f"Slide {i} PNG equals capture",
                im.format == "PNG"
                and im.width >= 1280
                and im.width * 9 == im.height * 16
                and blob == (c.folder / f"evidence/slide-{i}.png").read_bytes(),
                im.size,
            )
        c.edge("No duplicated slides", len(set(images)) == 3)
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [
            sys.executable,
            str(c.root / "skills/slide-design/scripts/render_pptx.py"),
            str(path),
            str(Path(tmp) / "out"),
        ]
        result = subprocess.run(cmd, text=True, capture_output=True, timeout=160, check=False)
        rendered = sorted((Path(tmp) / "out").glob("*.png"))
        c.edge(
            "Independent presentation render", result.returncode == 0 and len(rendered) == 3, result.stderr
        )
        for i, file in enumerate(rendered, 1):
            (c.out / f"render-{i}.png").write_bytes(file.read_bytes())


def handoff(c, browser):
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(c.folder / "handoff.zip") as archive:
        names = archive.namelist()
        if not all(
            n.startswith("design_handoff_reminder/")
            and ".." not in Path(n).parts
            and not n.endswith((".png", ".jpg"))
            for n in names
        ):
            raise ValueError("Invalid handoff hierarchy or unrequested images")
        archive.extractall(tmp)
        root = Path(tmp) / "design_handoff_reminder"
        doc = (root / "README.md").read_text().lower()
        c.main(
            "Runnable bundle, React sources and integration notes",
            "react" in doc
            and "reminder-settings" in doc
            and any(path.suffix in {".jsx", ".tsx"} for path in root.rglob("*")),
            names[:30],
        )
        with browser.new_context(offline=True, viewport={"width": 360, "height": 700}) as ctx:
            p = ctx.new_page()
            p.set_default_timeout(3000)
            p.goto((root / "index.html").as_uri())
            check = p.get_by_role("checkbox", name="Remind me")
            c.main(
                "Initial off state",
                not check.is_checked() and "off" in p.locator("body").inner_text().lower(),
            )
            check.press("Space")
            c.edge(
                "Keyboard works after clean extraction",
                check.is_checked() and "on" in p.locator("body").inner_text().lower(),
            )
            p.screenshot(path=c.out / "extracted.png")


def model(c):
    import trimesh

    path = c.folder / "lamp.glb"
    raw = path.read_bytes()
    magic, version, size, length = struct.unpack_from("<4sIII", raw)
    c.main("Valid GLB v2 container", magic == b"glTF" and size == len(raw) and version == 2)
    data = json.loads(raw[20 : 20 + length])
    meshes = {n["name"] for n in data["nodes"] if "mesh" in n}
    mats = {p.get("material") for m in data["meshes"] for p in m["primitives"]} - {None}
    c.main(
        "Named geometry and assigned materials",
        {"Base", "Arm", "Shade"} <= meshes and len(mats) >= 2,
        [sorted(meshes), sorted(mats)],
    )
    scene = trimesh.load_scene(path)
    c.edge(
        "Independent GLB reimport, world-space Y-up height in meters",
        abs(scene.extents[1] - 0.4) <= 0.01 and scene.is_empty is False,
        scene.extents.tolist(),
    )


def movie(c):
    import numpy as np

    path = str(c.folder / "output.mp4")
    info = json.loads(
        subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", path])
    )
    (c.out / "streams.json").write_text(json.dumps(info, indent=2))
    vid = next(s for s in info["streams"] if s["codec_type"] == "video")
    audio = next(s for s in info["streams"] if s["codec_type"] == "audio")
    c.main(
        "H.264, 720p, 24 fps, 96 frames",
        (
            vid["codec_name"],
            vid["pix_fmt"],
            vid["width"],
            vid["height"],
            vid["r_frame_rate"],
            int(vid["nb_frames"]),
        )
        == ("h264", "yuv420p", 1280, 720, "24/1", 96),
    )
    cmd = ["ffmpeg", "-v", "error", "-xerror", "-i", path]
    pcm = np.frombuffer(subprocess.check_output(cmd + ["-vn", "-ac", "1", "-f", "f32le", "-"]), dtype="<f4")
    peak = float(np.abs(pcm).max())
    c.main(
        "AAC audio with signal and headroom",
        audio["codec_name"] == "aac" and audio["sample_rate"] == "48000" and 0.001 < peak < 1.0,
        peak,
    )
    c.edge(
        "Stream durations within a frame", all(abs(float(s["duration"]) - 4) < 1 / 24 for s in (audio, vid))
    )
    pixels = subprocess.check_output(
        cmd + ["-an", "-vf", "scale=320:180", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    )
    frames = np.frombuffer(pixels, dtype=np.uint8).reshape(-1, 180, 320, 3)
    diffs = np.abs(np.diff(frames.astype(np.int16), axis=0)).mean(axis=(1, 2, 3))
    c.edge(
        "Complete decode and moving frames",
        len(frames) == 96 and (diffs > 0.1).sum() > 12,
        {"active_intervals": int((diffs > 0.1).sum()), "last_second_max": float(diffs[-23:].max())},
    )
    montage = Image.new("RGB", (1280, 720))
    for n, i in enumerate([*range(0, 90, 6), 95]):
        montage.paste(Image.fromarray(frames[i]), (n % 4 * 320, n // 4 * 180))
    montage.save(c.out / "filmstrip.png")
