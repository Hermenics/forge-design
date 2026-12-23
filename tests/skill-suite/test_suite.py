"""Regression checks for the evaluator itself, including intentionally bad fixtures."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from audit import audit
from file_checks import linked_values, native_text
from pty_checks import narrow_motion
from report import EXPECTED_STARTERS, collect, regressions
from snapshot import digest

HERE = Path(__file__).resolve().parent


class PackageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = self.root = Path(temp.name).resolve()
        (root / "skills" / "case").mkdir(parents=True)
        (root / "README.md").touch()
        (root / "SKILL.md").write_text(
            "---\nname: forge-design\ndescription: Parent\n---\n## Additional skills\n[Case](skills/case/SKILL.md)"
        )
        (root / "skills/case/SKILL.md").write_text(
            "---\nname: case\ndescription: Child\n---\n[Parent](../../SKILL.md#additional-skills)"
        )
        (root / "briefs").mkdir()
        (root / "briefs/cases.md").write_text("## forge-design\n## case\n")

    def results(self):
        return audit(self.root, self.root / "briefs")

    def test_relative_references(self):
        self.assertFalse(any(self.results().values()))

    def test_bad_anchor_and_home_path(self):
        file = self.root / "skills/case/SKILL.md"
        file.write_text(
            file.read_text().replace("#additional-skills", "#missing")
            + "\n[Broken](~/forge-design/SKILL.md)"
        )
        self.assertEqual(len(self.results()["case"]), 2)

    def test_recipe_needs_a_brief(self):
        (self.root / "briefs/cases.md").write_text("## forge-design\n")
        self.assertIn("Brief inventory", self.results()["forge-design"][0])

    def test_missing_child_reference(self):
        file = self.root / "SKILL.md"
        file.write_text(file.read_text().replace("case/SKILL.md", "missing/SKILL.md"))
        self.assertEqual(len(self.results()["forge-design"]), 2)

    def test_missing_entry_point(self):
        (self.root / "skills/case/SKILL.md").unlink()
        (self.root / "skills/case/intro.md").write_text("[Broken](missing.md)")
        self.assertIn("Missing entry point", self.results()["forge-design"][0])

    def test_snapshot_rejects_directory_links(self):
        (self.root / "skills/case/link").symlink_to(self.root / "briefs", target_is_directory=True)
        with self.assertRaises(ValueError):
            digest(self.root, ["skills"])

    def test_wrong_name(self):
        file = self.root / "skills/case/SKILL.md"
        file.write_text(file.read_text().replace("name: case", "name: broken"))
        self.assertIn("Invalid front matter", self.results()["case"][0])


class TerminalTests(unittest.TestCase):
    def test_only_the_legend_changes(self):
        self.assertFalse(narrow_motion("q Quit", "q Quit  Ctrl+C"))
        self.assertFalse(narrow_motion(" /|\n  |\nq Quit", " /|\n  |\nq Quit  Ctrl+C"))

    def test_moving_scene(self):
        self.assertTrue(narrow_motion(" /|\n  |\nq Quit", " -|\n  |\nq Quit"))


class PowerPointTests(unittest.TestCase):
    def test_chart_source_uses_the_referenced_cells(self):
        from openpyxl import Workbook

        workbook = Workbook()
        self.addCleanup(workbook.close)
        sheet = workbook.active
        sheet.title = "Workshop jobs"
        for day, value, stale in [("Mon", 7, 7), ("Tue", 11, 9), ("Wed", 9, 11)]:
            sheet.append([day, value, stale])
        self.assertEqual(linked_values(workbook, "'Workshop jobs'!$A$1:$A$3"), ["Mon", "Tue", "Wed"])
        self.assertEqual(linked_values(workbook, "'Workshop jobs'!B1:B3"), [7, 11, 9])
        self.assertNotEqual(linked_values(workbook, "'Workshop jobs'!C1:C3"), [7, 11, 9])
        self.assertEqual(linked_values(workbook, "'Workshop jobs'!A1:C1"), ["Mon", 7, 7])
        with self.assertRaises(ValueError):
            linked_values(workbook, "'Workshop jobs'!A1:C3")

    def test_bitmap_cannot_replace_a_native_chart(self):
        import io

        from PIL import Image
        from pptx import Presentation
        from pptx.util import Inches

        picture = io.BytesIO()
        Image.new("RGB", (160, 90), "navy").save(picture, format="PNG")
        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.shapes.add_picture(picture, 0, 0, width=Inches(10))
        self.assertFalse(any(shape.has_chart for shape in slide.shapes))
        self.assertEqual(native_text(slide), [])

    def test_title_can_wrap(self):
        slide = SimpleNamespace(shapes=[SimpleNamespace(has_text_frame=True, text="Repair \vnight")])
        self.assertIn("Repair night", native_text(slide))

    def test_wrong_or_flattened_title_still_fails(self):
        slide = SimpleNamespace(
            shapes=[
                SimpleNamespace(has_text_frame=False, text="Repair night"),
                SimpleNamespace(has_text_frame=True, text="Repair nights postponed"),
            ]
        )
        self.assertNotIn("Repair night", native_text(slide))


class ScoringTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = self.path = Path(temp.name)
        (path / "_starters").mkdir()
        (path / "_starters/checks.json").write_text(
            json.dumps([{"name": name, "passed": True} for name in sorted(EXPECTED_STARTERS)])
        )
        (path / "case").mkdir()
        (path / "case/index.html").write_text("<h1>Example</h1>")
        (path / "_checks/case").mkdir(parents=True)
        self.checks = [
            {"gate": k, "passed": True} for k in ["Package", "Delivery", "Resilience", "Evidence"]
        ]
        (path / "review.json").write_text(json.dumps({"case": ["Strength", "Limit", "Next"]}))

    def score(self):
        (self.path / "_checks/case/checks.json").write_text(json.dumps(self.checks))
        return collect(self.path, ["case"])[0]["score"]

    def test_complete_fixture(self):
        self.assertEqual(self.score(), 100)

    def test_invalid_starter_name(self):
        source = self.path / "_starters/checks.json"
        source.write_text(source.read_text().replace("ios-frame", "other-frame"))
        with self.assertRaises(ValueError):
            self.score()

    def test_repeated_failures_use_one_gate(self):
        self.checks.extend([{"gate": "Delivery", "passed": False}] * 2)
        (self.path / "review.json").write_text(json.dumps({"case": ["Good", "Bad", "Fix", ["Delivery"]]}))
        self.assertEqual(self.score(), 80)

    def test_non_boolean_result(self):
        self.checks[1]["passed"] = "false"
        with self.assertRaises(ValueError):
            self.score()

    def test_empty_artifact(self):
        (self.path / "case/index.html").write_bytes(b"")
        self.assertEqual(self.score(), 80)

    def test_unknown_gate(self):
        self.checks.append({"gate": "Bonus", "passed": True})
        with self.assertRaises(ValueError):
            self.score()

    def test_both_load_orders_are_required(self):
        folder = self.path / "_regressions"
        folder.mkdir()
        (folder / "media.json").write_text('{"explicit_browser_pass":true,"mono_export_pass":true}')
        (folder / "deck-notes.json").write_text('[{"mode":"early","passed":true}]')
        with self.assertRaises(ValueError):
            regressions(self.path)

    def test_failed_notes_veto_package(self):
        folder = self.path / "_regressions"
        folder.mkdir()
        (folder / "media.json").write_text('{"explicit_browser_pass":true,"mono_export_pass":true}')
        (folder / "deck-notes.json").write_text(
            '[{"mode":"early","passed":true},{"mode":"late","passed":false}]'
        )
        self.score()
        (self.path / "case").rename(self.path / "make-a-deck")
        (self.path / "_checks/case").rename(self.path / "_checks/make-a-deck")
        (self.path / "review.json").write_text(json.dumps({"make-a-deck": ["Good", "Bad", "Fix"]}))
        row = collect(self.path, ["make-a-deck"])[0]
        self.assertEqual(row["Package"], "FAIL")
        self.assertEqual(row["score"], 80)

    def test_missing_evidence(self):
        self.checks.pop()
        self.assertEqual(self.score(), 80)

    def test_manual_and_automatic_failures_combine(self):
        (self.path / "review.json").write_text(json.dumps({"case": ["Good", "Bad", "Fix", ["Design"]]}))
        self.checks.append({"gate": "Delivery", "passed": False})
        self.assertEqual(self.score(), 60)

    def test_missing_artifact(self):
        (self.path / "case/index.html").unlink()
        self.assertEqual(self.score(), 80)

    def test_no_review_cannot_pass(self):
        (self.path / "review.json").write_text("{}")
        with self.assertRaises(ValueError):
            self.score()
