from pathlib import Path
from playwright.sync_api import sync_playwright, expect

URL = (Path(__file__).resolve().parent / "meals.html").as_uri()


def add(p, day, meal, ing, qty, unit):
    p.select_option("#day", day)
    p.fill("#meal", meal)
    p.fill("#ing", ing)
    p.fill("#qty", qty)
    p.select_option("#unit", unit)
    p.click("#add")


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page()
    external = []
    page.on("request", lambda r: None if r.url.startswith("file:") else external.append(r.url))
    page.goto(URL)
    expect(page.locator("#notice")).to_contain_text("reset")

    add(page, "Monday", "Lunch", "Rice", "150", "g")
    add(page, "Tuesday", "Dinner", "  rice ", "200", "g")
    add(page, "Wednesday", "Lunch", "RICE", "1", "cup")
    add(page, "Thursday", "Bake", "Flour", "0.1", "kg")
    add(page, "Friday", "Bake", "flour", "0.25", "kg")
    shop = page.locator("#shop li")
    expect(shop).to_have_text(["Flour: 0.35 kg", "Rice: 1 cup", "Rice: 350 g"])

    for bad in ["0", "1.2345", "-2", "abc"]:
        add(page, "Sunday", "Snack", "Nuts", bad, "g")
        expect(page.locator("#err")).not_to_be_empty()
    expect(page.locator("#week li")).to_have_count(5)

    page.locator("#week li").filter(has_text="Tuesday").get_by_role("button", name="Remove").click()
    expect(shop).to_have_text(["Flour: 0.35 kg", "Rice: 1 cup", "Rice: 150 g"])

    add(page, "Sunday", "Snack", "Nuts", "0,125", "kg")
    expect(shop).to_contain_text(["Nuts: 0.125 kg"], timeout=1000)
    page.set_viewport_size({"width": 360, "height": 740})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "overflow at 360px"

    page.reload()
    expect(page.locator("#week li")).to_have_count(0)
    expect(shop).to_have_count(0)
    assert not external, external
    browser.close()
    print("All meals.html tests passed")
