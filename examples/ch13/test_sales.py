"""Standalone Playwright test for sales.html (fictional demo data)."""
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = Path(__file__).with_name("sales.html").resolve().as_uri()
LOCAL_SCHEMES = ("file:", "data:", "about:", "blob:")

EXPECTED = {
    "All": [["Posters", "$45", "56.25%"], ["Cards", "$35", "43.75%"], ["Total", "$80", "100%"]],
    "May": [["Posters", "$30", "75%"], ["Cards", "$10", "25%"], ["Total", "$40", "100%"]],
    "June": [["Posters", "$15", "37.5%"], ["Cards", "$25", "62.5%"], ["Total", "$40", "100%"]],
}

BARS_JS = """els => els.map(e => [e.dataset.name,
    e.querySelector('.val').textContent,
    e.querySelector('.bar').style.width])"""


def bars(page):
    return page.eval_on_selector_all("#chart li", BARS_JS)


def no_overflow(page):
    return page.evaluate(
        "() => document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )


def main():
    external, errors = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        context = browser.new_context(viewport={"width": 320, "height": 640})

        def guard(route):
            if route.request.url.startswith(LOCAL_SCHEMES):
                route.continue_()
            else:
                external.append(route.request.url)
                route.abort()

        context.route("**/*", guard)
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(URL)

        assert page.title() == "Demo Sales by Month"
        assert page.locator("html").get_attribute("lang") == "en"
        cells = page.locator("tbody td").all_text_contents()
        assert cells == ["May", "Posters", "$30", "May", "Cards", "$10",
                         "June", "Posters", "$15", "June", "Cards", "$25"], cells

        select = page.get_by_label("Month")
        assert select.input_value() == "All"
        options = select.locator("option").all_text_contents()
        assert options == ["All", "May", "June", "July"], options

        # Normal cases
        for month, expected in EXPECTED.items():
            select.select_option(month)
            assert bars(page) == expected, (month, bars(page))
            assert page.locator(".empty").count() == 0
            assert "total " + expected[-1][1] in page.locator("#status").text_content()
            assert no_overflow(page), f"overflow at 320px for {month}"

        # Edge case: month without data
        select.select_option("July")
        assert page.locator("#chart li").count() == 0
        assert page.locator(".empty").text_content() == "No sales recorded for July."
        assert page.locator("#status").text_content() == "No sales recorded for July."
        assert no_overflow(page), "overflow at 320px for July"

        # Recovery from empty state
        select.select_option("All")
        assert bars(page) == EXPECTED["All"]

        # Reset on reload
        select.select_option("June")
        page.reload()
        assert page.get_by_label("Month").input_value() == "All"
        assert bars(page) == EXPECTED["All"]

        # Visible keyboard focus
        page.keyboard.press("Tab")
        focus = page.evaluate("""() => {
            const a = document.activeElement, s = getComputedStyle(a);
            return [a.id, s.outlineStyle, parseFloat(s.outlineWidth)];
        }""")
        assert focus[0] == "month" and focus[1] != "none" and focus[2] >= 2, focus

        # Keyboard change works
        page.keyboard.press("ArrowDown")
        assert page.get_by_label("Month").input_value() == "May"
        assert bars(page) == EXPECTED["May"]

        # No storage use
        storage = page.evaluate("() => [localStorage.length, sessionStorage.length]")
        assert storage == [0, 0], storage

        assert no_overflow(page)
        assert not external, f"external requests: {external}"
        assert not errors, f"page errors: {errors}"
        browser.close()
    print("All sales.html tests passed.")


if __name__ == "__main__":
    main()
