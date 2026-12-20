from pathlib import Path
from playwright.sync_api import sync_playwright, expect

URL = (Path(__file__).resolve().parent / "tasks.html").as_uri()


def add(p, title, due="", pri="Normal"):
    p.fill("#title", title)
    p.fill("#due", due)
    p.select_option("#pri", label=pri)
    p.click("button[type=submit]")


def titles(p, sel):
    return p.locator(f"{sel} li[data-id] .t").all_text_contents()


def ids(p, sel):
    return p.locator(f"{sel} li[data-id]").evaluate_all("e => e.map(x => x.dataset.id)")


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    ctx = browser.new_context(viewport={"width": 360, "height": 740})
    page = ctx.new_page()
    reqs = []
    page.on("request", lambda r: reqs.append(r.url))
    page.goto(URL)
    expect(page.locator("#warn")).to_be_hidden()

    page.click("button[type=submit]")
    expect(page.locator("#err")).to_have_text("Enter a task title.")

    add(page, "B", "2027-01-05", "Normal")
    add(page, "A", "", "High")
    add(page, "C", "2027-01-05", "High")
    add(page, "D", "2027-01-01", "Low")
    add(page, "Dup", "", "High")
    add(page, "Dup", "", "High")
    assert titles(page, "#open") == ["D", "C", "B", "A", "Dup", "Dup"]
    open_ids = ids(page, "#open")
    assert len(set(open_ids)) == 6
    dup = open_ids[4:]

    for i in dup:
        page.click(f'#open li[data-id="{i}"] button')
    assert ids(page, "#done") == dup
    page.click(f'#done li[data-id="{dup[0]}"] button')
    assert ids(page, "#open")[-1] == dup[0]
    assert ids(page, "#done") == [dup[1]]
    expect(page.locator(f'#open li[data-id="{dup[0]}"] button')).to_be_focused()

    page.reload()
    assert titles(page, "#open") == ["D", "C", "B", "A", "Dup"]
    assert ids(page, "#done") == [dup[1]]
    expect(page.locator("#oc")).to_have_text("5")
    assert page.evaluate("document.documentElement.scrollWidth") <= 360
    assert all(u.startswith("file:") for u in reqs), reqs
    ctx.close()

    ctx2 = browser.new_context(viewport={"width": 360, "height": 740})
    ctx2.add_init_script(
        "Object.defineProperty(window,'localStorage',"
        "{get(){throw new DOMException('blocked','SecurityError')}})"
    )
    q = ctx2.new_page()
    q.goto(URL)
    expect(q.locator("#warn")).to_be_visible()
    add(q, "X")
    assert titles(q, "#open") == ["X"]
    expect(q.locator("#warn")).to_be_visible()
    browser.close()

print("All tests passed")
