"""Standalone test: python test_expenses.py (expenses.html in the same folder)."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

URL = (Path(__file__).resolve().parent / "expenses.html").as_uri()


def add(page, date, cat, amount, desc=""):
    page.get_by_label("Amount (USD)", exact=True).fill(amount)
    page.get_by_label("Date", exact=True).fill(date)
    page.get_by_role("combobox", name="Category").select_option(cat)
    page.get_by_label("Description", exact=True).fill(desc)
    page.get_by_role("button", name="Add expense").click()


def month(page, value):
    page.get_by_label("Month", exact=True).fill(value)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    ctx = browser.new_context()
    page = ctx.new_page()
    external = []
    page.on("request", lambda r: r.url.startswith("file:") or external.append(r.url))
    page.goto(URL)
    rows, total = page.locator("#rows tr"), page.locator("#total")

    month(page, "2026-04")
    expect(rows).to_have_count(0)
    expect(total).to_have_text("$0.00")

    add(page, "2026-04-01", "Food", "12.50", "Synthetic lunch")
    add(page, "2026-04-30", "Travel", "7.50", "Synthetic bus")
    add(page, "2026-03-31", "Other", "3", "Synthetic misc")
    expect(rows).to_have_count(2)
    expect(total).to_have_text("$20.00")
    expect(page.locator("#bars")).to_contain_text("Food: $12.50 (62.5%)")
    expect(page.locator("#bars")).to_contain_text("Travel: $7.50 (37.5%)")
    month(page, "2026-03")
    expect(total).to_have_text("$3.00")

    page.reload()
    month(page, "2026-04")
    expect(total).to_have_text("$20.00")

    delete = page.get_by_role("button", name="Delete Travel expense on 2026-04-30")
    page.once("dialog", lambda d: d.dismiss())
    delete.click()
    expect(total).to_have_text("$20.00")
    page.once("dialog", lambda d: d.accept())
    delete.click()
    expect(total).to_have_text("$12.50")
    expect(rows).to_have_count(1)

    for bad in ["0", "-1", "1.234", "abc", "1e3", "0.00"]:
        add(page, "2026-04-02", "Other", bad)
        expect(page.get_by_role("alert")).to_contain_text("positive amount")
    expect(rows).to_have_count(1)

    page.set_viewport_size({"width": 360, "height": 740})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    expect(page.get_by_role("button", name="Add expense")).to_be_visible()

    blocked = browser.new_page()
    blocked.add_init_script(
        "Object.defineProperty(window,'localStorage',{get(){throw new Error('blocked')}})")
    blocked.goto(URL)
    expect(blocked.get_by_role("status")).to_contain_text("Storage unavailable")
    month(blocked, "2026-04")
    add(blocked, "2026-04-05", "Food", "1.00")
    expect(blocked.locator("#total")).to_have_text("$1.00")

    expect(blocked.get_by_role("status")).to_contain_text("Changes are not saved")
    assert page.evaluate("validDate('2024-02-29') && !validDate('2026-02-29')")
    page.evaluate("localStorage.setItem('expenses.v1', 'damaged')")
    add(page, "2026-04-01", "Other", "4")
    expect(page.get_by_role("status")).to_contain_text("Changes are not saved")
    page.reload()
    add(page, "2026-04-01", "Other", "4")
    expect(page.get_by_role("status")).to_contain_text("Changes are not saved")
    assert page.evaluate("localStorage.getItem('expenses.v1')") == "damaged"
    assert not external, external
    browser.close()
    print("All expense tracker checks passed.")
