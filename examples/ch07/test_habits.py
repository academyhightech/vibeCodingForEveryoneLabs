from pathlib import Path
from playwright.sync_api import sync_playwright, expect

URL = (Path(__file__).resolve().parent / "habits.html").as_uri()

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page()
    external = []
    page.on("request", lambda r: None if r.url.startswith("file:") else external.append(r.url))
    page.goto(URL)

    today = page.evaluate("""() => { const d = new Date(), p = n => String(n).padStart(2, '0');
        return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()); }""")
    expect(page.locator("#date")).to_have_value(today)
    expect(page.locator("#month")).to_have_value(today[:7])

    days = page.locator("#grid button")
    page.fill("#month", "2024-02")
    expect(days).to_have_count(29)
    page.click("[data-date='2024-02-28']")
    expect(page.locator("#date")).to_have_value("2024-02-28")
    page.click("#checkin")
    page.click("[data-date='2024-02-29']")
    page.click("#checkin")
    page.click("#checkin")  # duplicate must not toggle
    expect(page.locator("#msg")).to_contain_text("Already checked in")
    expect(page.locator("[data-date='2024-02-29']")).to_have_class("done")
    expect(page.locator("#monthCount")).to_have_text("2")

    page.fill("#date", "2024-03-01")
    page.click("#checkin")
    expect(page.locator("#month")).to_have_value("2024-03")
    expect(days).to_have_count(31)
    expect(page.locator("#monthCount")).to_have_text("1")
    expect(page.locator("#total")).to_have_text("3")

    page.click("#undo")
    expect(page.locator("#monthCount")).to_have_text("0")
    expect(page.locator("#total")).to_have_text("2")
    page.click("#undo")
    expect(page.locator("#msg")).to_contain_text("No check-in to undo")

    page.reload()
    expect(page.locator("#total")).to_have_text("2")
    expect(page.locator("#warn")).to_be_hidden()

    page.set_viewport_size({"width": 360, "height": 740})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "overflow at 360px"

    ctx = browser.new_context()
    ctx.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new Error('blocked')}})")
    blocked = ctx.new_page()
    blocked.goto(URL)
    expect(blocked.locator("#warn")).to_be_visible()
    blocked.click("#checkin")
    expect(blocked.locator("#total")).to_have_text("1")
    expect(blocked.locator("#warn")).to_be_visible()

    assert not external, external
    browser.close()
    print("All habit tests passed")
