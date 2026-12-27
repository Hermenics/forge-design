"""Build a compact printable score matrix from the independent review data."""

import argparse
import json
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from report import GATES, regressions

W, H = A4
M = 33
INK, GREEN, RED, PALE = "#172925", "#10624b", "#973520", "#e9eee9"
FONTS = Path("/System/Library/Fonts/Supplemental")


def build(lab):
    rows = json.loads((lab / "scores.json").read_text())
    by_round = {}
    for row in rows:
        by_round.setdefault(row["round"], []).append(row)
    out = lab / "output/pdf/checklist.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    for key, name in (
        ("Body", "Arial"),
        ("Bold", "Arial Bold"),
        ("Title", "Georgia"),
        ("Mono", "Courier New Bold"),
    ):
        pdfmetrics.registerFont(TTFont(key, str(FONTS / (name + ".ttf"))))
    pdf = Canvas(str(out), pagesize=A4, pageCompression=1)
    pdf.setTitle("Forge Design | Test checklist")
    pdf.setAuthor("Forge Design local evaluation")

    def label(x, y, value, size=10, face="Body", color=INK, align="left", limit=None):
        if limit and pdfmetrics.stringWidth(value, face, size) > limit:
            raise ValueError(f"Label too wide: {value}")
        pdf.setFillColor(HexColor(color))
        pdf.setFont(face, size)
        render = {"left": pdf.drawString, "center": pdf.drawCentredString, "right": pdf.drawRightString}
        render[align](x, H - y, value)

    def rule(y, color=INK, width=1):
        pdf.setLineWidth(width)
        pdf.setStrokeColor(HexColor(color))
        pdf.line(M, H - y, W - M, H - y)

    for index, (key, cases) in enumerate(by_round.items(), 1):
        if len(cases) > 28:
            raise ValueError("Paginate cases before printing more than 28 per round")
        full = sum(r["score"] == 100 for r in cases)
        starter = json.loads((lab / key / "_starters/checks.json").read_text())
        rule(29, width=3.4)
        label(M, 46, "FORGE DESIGN / LOCAL QA", 10, "Mono")
        label(W - M, 46, "GPT-6.2 SOL   /   MEDIUM", 10, "Mono", align="right")
        label(M, 86, "Skill checklist", 32, "Title")
        label(W - M, 85, key.upper(), 24, "Title", GREEN, "right")
        total = sum(r["checks"] for r in cases)
        passed = sum(r["passed"] for r in cases)
        checks = regressions(lab / key)
        counts = [
            (f"{full} / {len(cases)}", "cases scored 100"),
            (f"{passed} / {total}", "automated probes"),
            (f"{sum(s['passed'] for s in starter)} / {len(starter)}", "starter checks"),
            (f"{sum(sum(v) for v in checks.values())} / 4", "regression checks"),
        ]
        for i, (result, name) in enumerate(counts):
            x = M + i * 137
            label(x, 119, result, 18, "Bold", GREEN if len(set(result.split(" / "))) == 1 else INK)
            label(x, 134, name, 10)
        x_positions = [241, 300, 364, 421, 478, 540]
        rule(150, width=1.3)
        label(M + 4, 164, "Skill", 9.5, "Bold")
        for x, name in zip(x_positions, [*GATES, "Score"]):
            label(x, 164, name, 9.5, "Bold", align="center", limit=58)
        rule(171)
        row_height = min(18.5, 500 / len(cases))
        for i, item in enumerate(cases):
            y = 184 + row_height * i
            if i % 2 == 0:
                pdf.setFillColor(HexColor("#f6f7f4"))
                pdf.rect(M, H - y - 5.5, W - 2 * M, row_height, fill=1, stroke=0)
            label(M + 4, y, item["skill"], 9.2, "Mono", limit=170)
            for x, gate in zip(x_positions, GATES):
                ok = item[gate] == "PASS"
                if not ok:
                    pdf.setFillColor(HexColor("#fbe1d7"))
                    pdf.roundRect(x - 20, H - y - 3.4, 40, 13.3, 2, fill=1, stroke=0)
                label(x, y, item[gate], 8.3, "Body" if ok else "Bold", GREEN if ok else RED, "center")
            label(
                x_positions[-1],
                y,
                str(item["score"]),
                10,
                "Bold",
                GREEN if item["score"] == 100 else RED,
                "center",
            )
        rule(672, width=1.3)
        label(M, 692, "How to read the scores", 11, "Bold")
        lines = [
            "Each gate is worth 20 points. A failed probe or an independent review can veto its gate.",
            "The HTML report links each score to strengths, defects, corrections, limits and original evidence.",
            "Website capture was blocked on macOS. The offline case excludes 13 Linux container tests.",
            "AI responses were simulated. Email used Chrome. LibreOffice rendered the PowerPoint files.",
            "Scores apply to these briefs and the observed environment. Visual inspection was model-based.",
        ]
        for i, line in enumerate(lines):
            label(M, 709 + i * 13, line, 9.8, limit=W - 2 * M)
        rule(783, PALE)
        label(M, 801, f"FORGE DESIGN   /   1 MAIN SKILL + {len(cases) - 1} RECIPES", 9, "Mono")
        label(W - M, 801, f"{index:02d} / {len(by_round):02d}", 9, "Mono", align="right")
        pdf.showPage()
    pdf.save()
    print(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", type=Path)
    build(parser.parse_args().lab.resolve())
