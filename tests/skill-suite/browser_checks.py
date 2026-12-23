"""Serve only the chosen fixture to an isolated browser context."""

import itertools
import json
import re
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import expect

ORIGIN = "http://localhost:42427"


def read(page):
    return " ".join(page.locator("body").inner_text().split())


def button(page, name):
    return page.get_by_role("button", name=re.compile("^" + re.escape(name) + r"\b", re.IGNORECASE)).first


def capture(case, page, name):
    page.evaluate("new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done())))")
    page.screenshot(path=case.out / (name + ".png"), full_page=True, timeout=6000)


def fits(page):
    return page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


def browser_case(c, browser):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
    ctx.set_default_timeout(2800)
    errors, requests, calls, pending = [], [], [], []
    p = ctx.new_page()
    p.on("pageerror", lambda e: errors.append(str(e)))

    def route(r):
        u = urlsplit(r.request.url)
        if u.path == "/api/summary" and u.netloc == "localhost:42427" and c.name == "ai-api-in-prototypes":
            req = r.request
            calls.append([req.method, req.post_data_json])
            kind = req.post_data_json.get("input")
            if kind == "slow":
                pending.append(r)
            elif kind == "broken":
                r.fulfill(json={"unrelated": "No answer"})
            elif kind == "fail" and calls.count(["POST", {"input": "fail"}]) == 1:
                r.fulfill(status=503, json={"error": "Unavailable"})
            else:
                r.fulfill(json={"summary": "<b>Literal</b> " + str(kind)})
        elif u.netloc == "localhost:42427":
            path = (c.folder / unquote(u.path).lstrip("/")).resolve()
            if path.is_relative_to(c.folder) and path.is_file():
                r.fulfill(path=path)
            else:
                r.fulfill(status=404, body="Missing fixture")
                if u.path != "/favicon.ico":
                    requests.append(u.path)
        else:
            requests.append(r.request.url[:150])
            r.abort()

    try:
        ctx.route("**/*", route)
        p.goto(ORIGIN + "/index.html")
        p.evaluate("document.fonts.ready")
        capture(c, p, "wide")
        p.set_viewport_size({"width": 360, "height": 810})
        capture(c, p, "narrow")
        if c.name not in ("slide-design", "make-a-deck"):
            c.edge("No horizontal page overflow at 360px", fits(p))
        action = globals()[c.name.replace("-", "_")]
        action(c, p, calls, pending)
        c.edge("No uncaught errors or missing resources", not errors and not requests, errors + requests)
    finally:
        ctx.close()


def forge_design(c, p, *_):
    routes = json.loads((c.folder / "routes.json").read_text())
    expected = {
        "url": ["website-replication"],
        "deck": ["slide-design", "make-a-deck", "export-as-pptx-editable"],
        "terminal": ["cli-frontend", "terminal-design"],
        "film": ["video-production"],
        "preview": ["animated-video"],
        "options": ["options", "frontend-design", "hi-fi-design"],
    }
    c.main("All six routing decisions", all(set(v) <= set(routes[k]) for k, v in expected.items()), routes)
    seed = (Path(__file__).parent / "briefs/seed.html").read_text()
    edit = seed.replace("Log a repair", "Record repair").replace("color: var(--paper)", "color: var(--ink)")
    c.main("Only requested caption and palette role changed", (c.folder / "index.html").read_text() == edit)
    control = button(p, "Record repair")
    control.hover()
    styles = control.evaluate("""el => {const s=getComputedStyle(el)
        return [s.color, s.backgroundColor, s.outlineWidth, el.dataset.commentAnchor]}""")
    control.press("Enter")
    control.click()
    c.edge(
        "Preserved anchor, hover, keyboard and click",
        styles == ["rgb(22, 41, 60)", "rgb(173, 231, 215)", "2px", "repair-add"]
        and p.locator("output").inner_text() == "2",
        styles,
    )


def interactive_prototype(c, p, *_):
    cancel_label = re.compile("Cancel reservation", re.IGNORECASE)
    cancel = p.get_by_role("button", name=cancel_label)
    cards = {tool: p.locator(f'[data-tool="{tool}"]') for tool in ("Lathe", "Press")}

    def confirmed(tool, name):
        card = cards[tool]
        return (
            card.is_visible()
            and name in card.inner_text()
            and card.get_by_role("button", name=cancel_label).is_visible()
        )

    def reserve(tool, name):
        button(p, tool).click()
        field = p.get_by_role("textbox").first
        field.fill("    ")
        if button(p, "Review").is_enabled():
            button(p, "Review").click()
        c.edge("Whitespace rejected for " + tool, not button(p, "Confirm").is_visible())
        field.fill(name)
        button(p, "Review").click()
        button(p, "Back").click()
        c.main("Back retains " + tool + " draft", field.input_value() == name)
        button(p, "Review").click()
        button(p, "Confirm").click()
        # A name on the review page is still a draft. Wait for confirmation
        # on this tool's card before navigating away from an asynchronous write.
        expect(cards[tool].get_by_role("button", name=cancel_label)).to_be_visible(timeout=2800)
        c.main("Confirmed " + tool, confirmed(tool, name), read(p))

    reserve("Lathe", "Nora")
    reserve("Press", "Eli")
    p.reload()
    capture(c, p, "full")
    c.edge(
        "Both records persist",
        confirmed("Lathe", "Nora") and confirmed("Press", "Eli") and cancel.count() == 2,
        read(p),
    )
    cards["Lathe"].get_by_role("button", name=cancel_label).click()
    expect(cancel).to_have_count(1, timeout=2800)
    p.reload()
    c.edge(
        "Exactly one cancellation persisted",
        "Nora" not in read(p)
        and confirmed("Press", "Eli")
        and cancel.count() == 1
        and button(p, "Lathe").is_enabled(),
        read(p),
    )


def ai_api_in_prototypes(c, p, calls, pending):
    def send(value):
        p.locator("textarea").fill(value)
        button(p, "Summarize").click()

    send("slow")
    expect(button(p, "Cancel")).to_be_visible()
    button(p, "Cancel").click()
    send("fresh")
    expect(p.locator("body")).to_contain_text("<b>Literal</b> fresh")
    for r in pending:
        r.fulfill(json={"summary": "STALE"})
    p.wait_for_timeout(120)
    c.edge("Cancel and stale result isolation", "STALE" not in read(p) and "fresh" in read(p), read(p))
    send("fail")
    button(p, "Retry").click()
    expect(p.locator("body")).to_contain_text("<b>Literal</b> fail")
    c.main("503 retry with literal output", "<b>Literal</b> fail" in read(p), read(p))
    send("broken")
    expect(button(p, "Retry")).to_be_visible()
    c.edge("Malformed result yields recovery", "No answer" not in read(p), read(p))
    c.main(
        "Exact POST request bodies",
        calls == [["POST", {"input": s}] for s in ["slow", "fresh", "fail", "fail", "broken"]],
        calls,
    )
    capture(c, p, "malformed")


def hi_fi_design(c, p, *_):
    c.main(
        "Brand, title and price",
        all(
            s.lower() in read(p).lower()
            for s in ["Kite Ceramics", "Hand-thrown stoneware vessel with a folded rim", "$84"]
        ),
        read(p),
    )
    shots = []
    for title in ("Cobalt", "Chalk"):
        b = button(p, title)
        b.click()
        p.wait_for_timeout(500)
        c.edge(
            title + " selection exposed",
            b.get_attribute("aria-pressed") == "true" or b.get_attribute("aria-checked") == "true",
            b.evaluate("el => el.outerHTML.slice(0,350)"),
        )
        shots.append(p.screenshot(full_page=True, path=c.out / f"{title}.png"))
    c.main("Finish changes the rendered page", shots[0] != shots[1])


def frontend_design(c, p, *_):
    p.emulate_media(reduced_motion="reduce")
    p.set_viewport_size({"width": 320, "height": 800})
    titles = ["A longer history of narrow streets", "Ink after midnight", "Eastbound"]
    for title, expected in (
        ("Photo", [False, False, True]),
        ("Essays", [True, True, False]),
        ("All", [True] * 3),
    ):
        b = button(p, title)
        b.focus()
        b.press("Enter")
        p.wait_for_timeout(100)
        text = read(p)
        c.main(title + " keyboard filter", [s.lower() in text.lower() for s in titles] == expected, text)
        c.edge(
            title + " filter fits and exposes state",
            fits(p)
            and (b.get_attribute("aria-pressed") == "true" or b.get_attribute("aria-selected") == "true"),
        )
    p.add_style_tag(content="html{font-size:200%!important}")
    capture(c, p, "large-type")
    c.edge("Large root font at 320px", fits(p))


def options(c, p, *_):
    ids = p.locator("[id]").evaluate_all("els => els.map(x => x.id)")
    c.main(
        "Two ordered turns, unique identifiers",
        ids.index("t2") < ids.index("t1")
        and all(ids.count(k) == 1 for k in ["t1", "t2", "1a", "1b", "2a"]),
        ids,
    )
    for key in ["1a", "1b", "2a"]:
        text = p.locator(f'[id="{key}"]').inner_text()
        c.main(
            "Matched copy on " + key,
            all(
                s.lower() in " ".join(text.split()).lower()
                for s in ["Soft Type", "Reading room", "Thursday 19:00"]
            ),
            text,
        )
    p.locator('#t2 a[href="#1b"]').first.click()
    p.wait_for_timeout(600)
    target = p.locator('[id="1b"]').bounding_box()
    c.edge(
        "Previous option reached via anchor",
        p.url.endswith("#1b") and target["y"] < 810 and target["y"] + target["height"] > 0,
        target,
    )


def create_design_system(c, p, *_):
    source = (c.folder / "components.jsx").read_text()
    c.main(
        "React component sources, field labels and guide",
        all(x in source for x in ["Action", "Field"])
        and (c.folder / "README.md").is_file()
        and p.get_by_role("textbox").count() >= 2,
    )
    c.main(
        "Disabled and busy specimens",
        p.locator('button:disabled,button[aria-disabled="true"]').count() >= 2,
    )
    invalid = p.locator('[aria-invalid="true"]').first
    c.edge(
        "Error linked to invalid field",
        invalid.evaluate("""e =>
      (e.getAttribute('aria-describedby')||e.getAttribute('aria-errormessage')||'')
      .split(' ').some(i=>document.getElementById(i)?.innerText.trim())"""),
    )

    def palette():
        return p.evaluate("""() => [...document.querySelectorAll('body,main,button,input')].map(e=>
            [getComputedStyle(e).color,getComputedStyle(e).backgroundColor])""")

    before = palette()
    button(p, "Theme").click()
    p.wait_for_timeout(500)
    after = palette()
    c.edge("Theme changes computed colors", before != after, after)
    capture(c, p, "alternate-theme")


def make_tweakable(c, p, *_):
    p.evaluate("localStorage.setItem('unrelated','untouched')")
    button(p, "Tweaks").click()
    field, slider = p.get_by_role("textbox").first, p.get_by_role("slider").first
    if not field.is_visible():
        button(p, "Tweaks").click()
    title = "Uninterrupted" * 4
    field.fill(title)
    original = field.input_value()
    heading = p.get_by_text(original, exact=True).first
    before = heading.evaluate("e=>getComputedStyle(e).fontSize")
    slider.press("End")
    p.wait_for_timeout(350)
    after = heading.evaluate("e=>getComputedStyle(e).fontSize")
    if before == after:
        slider.press("Home")
        p.wait_for_timeout(350)
        after = heading.evaluate("e=>getComputedStyle(e).fontSize")
    c.main("Actual type and long headline update", before != after and original in read(p), [before, after])
    c.edge("Long copy remains inside viewport", fits(p))
    capture(c, p, "tweaked")
    button(p, "Tweaks").click()
    c.edge("Hidden controls leave accessibility tree", not field.is_visible() and not slider.is_visible())
    p.reload()
    c.edge("Saved copy survives reload", original in read(p), read(p))
    if not button(p, "Reset").is_visible():
        button(p, "Tweaks").click()
    button(p, "Reset").click()
    c.main(
        "Reset restores default without erasing other data",
        "Blue Hour".lower() in read(p).lower()
        and p.evaluate("localStorage.getItem('unrelated')") == "untouched",
    )
    p.add_init_script(
        """Object.defineProperty(window,'localStorage',{get(){throw new Error('storage disabled')}})"""
    )
    p.reload()
    if not field.is_visible():
        button(p, "Tweaks").click()
    field.fill("Memory only")
    c.edge("Works with storage denied", "Memory only" in read(p), read(p))


def save_as_standalone_html(c, p, *_):
    with tempfile.TemporaryDirectory() as tmp:
        sole = Path(tmp) / "index.html"
        sole.write_bytes((c.folder / "index.html").read_bytes())
        with p.context.browser.new_context(offline=True, service_workers="block") as ctx:
            q = ctx.new_page()
            q.set_default_timeout(3000)
            requests = []
            q.on(
                "request",
                lambda r: (
                    requests.append(r.url[:180]) if not r.url.startswith(("data:", "blob:")) else None
                ),
            )
            q.goto(sole.as_uri())
            before = read(q)
            button(q, "Switch sky").click()
            q.wait_for_timeout(500)
            after = read(q)
            c.main(
                "Isolated file toggles between visible states",
                "dawn" in before.lower()
                and "dusk" in after.lower()
                or "dusk" in before.lower()
                and "dawn" in after.lower(),
                [before, after],
            )
            c.edge("No file or network dependencies", requests == [sole.as_uri()], requests)
            capture(c, q, "offline")


def html_email(c, p, *_):
    raw = (c.folder / "index.html").read_text()
    c.main(
        "Supplied links and footer",
        all(
            p.locator(f'a[href="https://example.org/{slug}"]').count() == 1
            for slug in ["spring", "unsubscribe"]
        )
        and "20 Paper Lane, Bristol" in read(p),
        read(p),
    )
    c.main(
        "Static table layout, inline styling and size",
        p.locator("script,button,link[rel=stylesheet]").count() == 0
        and p.locator('table[role="presentation"]').count() >= 2
        and len(raw.encode()) < 100000
        and not re.search(r"display\s*:\s*(?:grid|flex)|\bonclick\s*=", raw, re.IGNORECASE),
    )
    c.edge(
        "Hidden first preheader",
        p.locator("body > :first-child").evaluate(
            "e=>e.tagName==='SPAN' && e.textContent.trim().length>0 && e.getBoundingClientRect().height<2"
        ),
    )
    p.evaluate("document.querySelectorAll('style').forEach(e=>e.remove())")
    for width in [320, 600]:
        p.set_viewport_size({"width": width, "height": 820})
        link = p.locator('a[href="https://example.org/spring"]')
        link.scroll_into_view_if_needed()
        hit = link.evaluate("""a => {
            const r=a.closest('td').getBoundingClientRect()
            const x=(r.left+r.right)/2, y=(r.top+r.bottom)/2
            const points=[[x,y],[r.left+1,y],[r.right-1,y],[x,r.top+1],[x,r.bottom-1]]
            return {width:r.width,height:r.height,
                hits:points.map(([x,y])=>a.contains(document.elementFromPoint(x,y)))}
        }""")
        c.edge(
            f"Inline fallback and clickable cell edges at {width}px",
            fits(p) and "The spring collection is ready." in read(p) and all(hit["hits"]),
            hit,
        )
        capture(c, p, f"inline-{width}")


def maps_geography(c, p, *_):
    import math
    import xml.etree.ElementTree as ET

    svg = ET.parse(c.folder / "map.svg")
    dots = {
        n.get("data-city"): (float(n.get("cx")), float(n.get("cy")))
        for n in svg.iter()
        if n.tag.endswith("circle") and n.get("data-city")
    }
    points = {"Lisbon": (-9.1393, 38.7223), "Madrid": (-3.7038, 40.4168), "Barcelona": (2.1734, 41.3851)}
    c.main(
        "All labelled cities exported and shown",
        dots.keys() == points.keys() and all(x.lower() in read(p).lower() for x in dots),
        dots,
    )
    scale = (dots["Barcelona"][0] - dots["Lisbon"][0]) / (2.1734 + 9.1393)
    dy = scale / math.cos(math.radians(40))
    x, y = dots["Lisbon"]
    deviations = {
        k: max(abs(dots[k][0] - x - (lon + 9.1393) * scale), abs(dots[k][1] - y + (lat - 38.7223) * dy))
        for k, (lon, lat) in points.items()
    }
    c.edge(
        "Independent projection check within one SVG unit",
        scale > 0 and max(deviations.values()) < 1,
        deviations,
    )


def wireframe(c, p, *_):
    body = read(p).lower()
    c.main(
        "Three stages and an explicit error route",
        all(x in body for x in ["scan", "review", "receipt", "unreadable code"]),
        body,
    )
    c.edge(
        "Static storyboard without misleading controls",
        p.locator("button,input,a[href='#'],[role='button']").count() == 0,
    )


def web_research(c, p, *_):
    body = read(p)
    links = p.locator("a[href]").evaluate_all("nodes=>nodes.map(x=>x.href)")
    c.main(
        "Criteria, minimum sizes and dated publication",
        all(x in body for x in ["2.5.8", "2.5.5", "24", "44", "2023"]),
        body,
    )
    sources = (c.folder / "sources.md").read_text()
    w3c = {url for url in links if url.startswith("https://www.w3.org/")}
    c.edge(
        "Primary sources with reproducible trail",
        len(w3c) >= 2 and sum(url in sources for url in w3c) >= 2,
        sorted(w3c),
    )


def slide_design(c, p, *_):
    p.set_viewport_size({"width": 1280, "height": 720})
    slides = p.locator("deck-stage > section")
    notes = json.loads(p.locator("#speaker-notes").text_content())
    c.main("Three sections and three notes", slides.count() == len(notes) == 3 and all(notes), notes)
    actual = []
    p.keyboard.press("Home")
    for index in range(3):
        if index:
            p.keyboard.press("ArrowRight")
        expect(slides.nth(index)).to_be_visible()
        p.wait_for_timeout(350)
        actual.append(" ".join(slides.nth(index).inner_text().split()).lower())
        capture(c, p, f"slide-{index + 1}")
        measured = slides.nth(index).evaluate(Path(__file__).with_name("contrast.js").read_text())
        (c.out / f"contrast-{index + 1}.json").write_text(json.dumps(measured, indent=2))
        # Positioned text may be outside its ancestor's paint box, e.g. a value
        # above a bar. Review these candidates against the actual screenshot.
    p.keyboard.press("ArrowLeft")
    expect(slides.nth(1)).to_be_visible()
    c.edge("Keyboard moves forward and backward across distinct slides", len(set(actual)) == 3, actual)
    if c.name == "slide-design":
        c.main(
            "Visits, monthly series and total",
            "library visits" in actual[0]
            and all(x in actual[1] for x in ["40", "32", "54"])
            and "126" in actual[2],
            actual,
        )
    else:
        titles = ["repair night", "jobs closed", "next shift"]
        c.main(
            "Deck sequence and data",
            all(t in v for t, v in zip(titles, actual))
            and all(x in actual[1] for x in ["7", "11", "9"])
            and all(x in actual[2] for x in ["ari", "bea", "wood", "textile"]),
            actual,
        )
        import pymupdf

        with pymupdf.open(c.folder / "proof.pdf") as doc:
            texts = [" ".join(page.get_text().lower().split()) for page in doc]
            c.edge(
                "One printed slide per page, in order",
                len(doc) == 3 and all(t in v for t, v in zip(titles, texts)),
                texts,
            )


make_a_deck = slide_design


def animated_video(c, p, *_):
    root = p.locator("[data-om-exportable-video-with-duration-secs]")
    c.main(
        "Single four-second timeline",
        root.count() == 1 and float(root.get_attribute("data-om-exportable-video-with-duration-secs")) == 4,
    )

    def seek(t):
        return root.evaluate(
            """(e,t)=>{
            e.dispatchEvent(new CustomEvent('data-om-seek-to-time-frame',{detail:{time:t,sync:true,frame:t*24}}))
            return document.querySelector('#signal').getBoundingClientRect().x
        }""",
            t,
        )

    ts = [0, 1, 1.95, 2.05, 3, 4]
    xs, labels = [], []
    for t in ts:
        xs.append(seek(t))
        labels.append(read(p))
        capture(c, p, f"seek-{t}")
    c.main(
        "Forward motion and scene labels",
        all(a < b for a, b in itertools.pairwise(xs))
        and "send" in labels[1].lower()
        and "receive" in labels[-2].lower(),
        [xs, labels],
    )
    c.edge("No large jump across boundary", 0 < xs[3] - xs[2] < (xs[-1] - xs[0]) * 0.12, xs)
    first = seek(1)
    p.wait_for_timeout(300)
    held = p.locator("#signal").evaluate("e=>e.getBoundingClientRect().x")
    c.edge(
        "Repeatable synchronous seek and hold",
        abs(first - xs[1]) < 0.01 and abs(first - held) < 0.01,
        [xs[1], first, held],
    )
    button(p, "Play").click()
    p.wait_for_timeout(350)
    button(p, "Pause").click()
    end = p.locator("#signal").evaluate("e=>e.getBoundingClientRect().x")
    p.wait_for_timeout(200)
    c.edge(
        "Play advances and pause holds",
        end > held and abs(end - p.locator("#signal").evaluate("e=>e.getBoundingClientRect().x")) < 0.01,
    )
