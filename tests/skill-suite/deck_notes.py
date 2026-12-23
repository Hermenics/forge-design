"""Exercise speaker notes on the real starter in both script-loading orders."""

import argparse
import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

from verify import CHROME

BODY = """<deck-stage width="640" height="360" no-rail>
<section>One</section><section data-speaker-notes="Per slide">Two</section>
<section data-speaker-notes="">Three</section></deck-stage>"""
NOTES = '<script type="application/json" id="speaker-notes">["First","Second","Third","Fourth"]</script>'


def exercise(browser, code, mode):
    with browser.new_context() as ctx:
        page = ctx.new_page()
        page.set_default_timeout(4000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def serve(route):
            if route.request.url.endswith("/stage.js"):
                route.fulfill(content_type="text/javascript", body=code)
            elif route.request.url.endswith("/index.html"):
                tag = '<script src="stage.js"></script>'
                html = BODY + NOTES + tag if mode == "late" else tag + BODY + NOTES
                route.fulfill(content_type="text/html", body="<!doctype html>" + html)
            else:
                route.abort()

        page.route("**/*", serve)
        page.goto("http://localhost:42428/index.html")
        stage = page.locator("deck-stage")
        page.wait_for_function("document.querySelector('deck-stage')?._slides?.length === 3")
        before = stage.evaluate("s=>s._notes")
        stage.evaluate("""s => {
          const slide=document.createElement('section')
          slide.textContent='Four'
          s.append(slide)
        }""")
        page.wait_for_function("document.querySelector('deck-stage')._slides.length === 4")
        added = stage.evaluate("s=>s._notes")
        stage.evaluate("s=>s.prepend(s.querySelectorAll('section')[1])")
        page.wait_for_function("document.querySelector('deck-stage')._slides[0].textContent === 'Two'")
        moved = stage.evaluate("s=>s._notes")
        stage.evaluate("s=>s.querySelector('section').remove()")
        page.wait_for_function("document.querySelector('deck-stage')._slides.length === 3")
        removed = stage.evaluate("s=>s._notes")
        return {
            "mode": mode,
            "initial": before,
            "inserted": added,
            "reordered": moved,
            "removed": removed,
            "errors": errors,
            "passed": not errors
            and before == ["First", "Per slide", ""]
            and added == ["First", "Per slide", "", "Fourth"]
            and moved == ["Per slide", "Second", "", "Fourth"]
            and removed == ["First", "", "Third"],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    code = (args.snapshot / "starter-components/deck-stage.js").read_text()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("FORGE_CHROME", CHROME))
        rows = [exercise(browser, code, mode) for mode in ["early", "late"]]
        browser.close()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "deck-notes.json").write_text(json.dumps(rows, indent=2))
    print(rows)
    raise SystemExit(int(not all(r["passed"] for r in rows)))


if __name__ == "__main__":
    main()
