"""Check report navigation, links, print layout and cross-format score consistency."""

import argparse
import csv
import json
import os
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pymupdf
from bs4 import BeautifulSoup
from playwright.sync_api import expect, sync_playwright

from report import GATES, assignments_from_briefs
from verify import CHROME


def local_target(root, text):
    url = urlsplit(text)
    if url.scheme or url.netloc:
        raise ValueError(f"Expected a local target: {text}")
    file = (root / unquote(url.path)).resolve()
    if not file.is_relative_to(root) or not file.exists():
        raise ValueError(f"Missing target: {text}")
    return file


def validate(lab):
    out = lab / "report-checks"
    out.mkdir(exist_ok=True)
    data = json.loads((lab / "scores.json").read_text())
    with (lab / "scores.csv").open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    assert rows == [{k: str(v) for k, v in item.items()} for item in data]
    rounds = list(dict.fromkeys(r["round"] for r in data))
    latest = [r for r in data if r["round"] == rounds[-1]]
    count = len(latest)
    assignments = assignments_from_briefs(lab)
    assert len(rows) == count * len(rounds)
    for key in rounds:
        assert {r["skill"] for r in data if r["round"] == key} == set(assignments)
    doc = BeautifulSoup((lab / "index.html").read_text(), "html.parser")
    links = [a["href"] for a in doc.select("[href]")] + [img["src"] for img in doc.select("img")]
    for link in links:
        local_target(lab, link)
    review_files = [lab / row["round"] / row["skill"] / "review.md" for row in data]
    references = 0
    for file in [lab / "changes.md", lab / "method.md", *review_files]:
        for link in re.findall(r"\]\(([^ )]+)\)", file.read_text()):
            url = urlsplit(link)
            if url.scheme in {"https", "http"} or not url.path:
                continue
            if url.netloc or url.scheme or Path(url.path).is_absolute():
                raise ValueError(f"Non-portable link in {file}: {link}")
            local_target(lab, (file.parent.relative_to(lab) / url.path).as_posix())
            references += 1
    assert len(doc.select("details")) == count
    for item in data:
        card = doc.select_one(f'details[data-skill="{item["skill"]}"]')
        assert assignments[item["skill"]] in card.aside.get_text()
        section = card.select("section")[rounds.index(item["round"])]
        assert f"{item['score']}/100" in section.h3.text
        assert len(section.select(".tags span")) == len(GATES)
        assert item["score"] == 20 * sum(item[g] == "PASS" for g in GATES)
        assert all(f"{g} · {item[g]}" in section.get_text() for g in GATES)
        assert section.select_one("img[alt]") is not None, item["skill"]
        assert section.select_one(f'a[href="{item["artifact"]}"]')
    with pymupdf.open(lab / "output/pdf/checklist.pdf") as pdf:
        assert len(pdf) == len(rounds)
        for page, key in zip(pdf, rounds):
            assert abs(page.rect.width - 595) < 1 and abs(page.rect.height - 842) < 1
            text = page.get_text()
            assert key.upper() in text
            for item in [row for row in data if row["round"] == key]:
                labels = page.search_for(item["skill"])
                assert len(labels) == 1, (item["skill"], labels)
                band = pymupdf.Rect(32, labels[0].y0 - 2, 566, labels[0].y1 + 2)
                values = page.get_text("text", clip=band, sort=True).split()
                assert values == [item["skill"], *(item[k] for k in GATES), str(item["score"])], values
            assert all(
                23 < word[0] and word[2] < page.rect.width - 23 and word[3] < page.rect.height - 23
                for word in page.get_text("words")
            )
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("FORGE_CHROME", CHROME))
        for width in [320, 360, 1280]:
            with browser.new_context(offline=True, viewport={"width": width, "height": 920}) as ctx:
                p = ctx.new_page()
                p.on("pageerror", lambda e: errors.append(str(e)))
                p.goto((lab / "index.html").as_uri())
                cards = p.locator("details:visible")
                expect(cards).to_have_count(count)
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                p.screenshot(path=out / f"summary-{width}.png")
                p.locator("#search").fill("DeCk")
                expect(cards).to_have_count(1)
                p.locator("summary:visible").press("Enter")
                expect(p.locator("details[open]:visible")).to_have_count(1)
                p.locator("#search").fill("")
                p.locator("#filter").select_option("open")
                expect(cards).to_have_count(sum(item["score"] < 100 for item in latest))
                p.locator("#filter").select_option("changed")
                changed = sum(
                    len({r["score"] for r in data if r["skill"] == case["skill"]}) > 1 for case in latest
                )
                expect(cards).to_have_count(changed)
                p.locator("#filter").select_option("all")
                p.locator("#expand").click()
                expect(p.locator("details[open]")).to_have_count(count)
                p.evaluate(
                    "Promise.all(Array.from(document.images, i=>{i.loading='eager';return i.decode()}))"
                )
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                p.locator('details[data-skill="make-a-deck"]').screenshot(path=out / f"open-{width}.png")
                p.locator("#expand").click()
                expect(p.locator("details[open]")).to_have_count(0)
                p.locator("#search").fill("no-such-case")
                expect(p.locator("#empty")).to_be_visible()
                expect(p.locator("#expand")).to_be_disabled()
        browser.close()
    assert not errors, errors
    summary = {
        "rounds": rounds,
        "reviews": len(rows),
        "skills": count,
        "links_and_images": len(links),
        "local_markdown_references": references,
        "html_csv_json_pdf_agree": True,
        "widths": [320, 360, 1280],
        "errors": errors,
    }
    (out / "verification.json").write_text(json.dumps(summary, indent=2))
    print(summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", type=Path)
    validate(parser.parse_args().lab.resolve())
