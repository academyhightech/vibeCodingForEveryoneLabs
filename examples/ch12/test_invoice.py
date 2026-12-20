"""Standalone Playwright test for the chapter 12 sample invoice (fictional, SAMPLE ONLY USD)."""
from pathlib import Path

from playwright.sync_api import sync_playwright

HTML_PATH = Path(__file__).with_name("invoice.html").resolve()
URL = HTML_PATH.as_uri()
NA = "Unavailable"


def txt(page, sel):
    return page.locator(sel).text_content().strip()


def totals(page):
    return txt(page, "#t1"), txt(page, "#t2"), txt(page, "#total")


def set_row(page, q1="3", p1="12.50", q2="2", p2="4.25"):
    page.fill("#q1", q1)
    page.fill("#p1", p1)
    page.fill("#q2", q2)
    page.fill("#p2", p2)


def assert_defaults(page):
    assert page.input_value("#q1") == "3", page.input_value("#q1")
    assert page.input_value("#p1") == "12.50"
    assert page.input_value("#q2") == "2"
    assert page.input_value("#p2") == "4.25"
    assert totals(page) == ("$37.50", "$8.50", "$46.00"), totals(page)


def check_no_overflow(page, label):
    info = page.evaluate(
        """() => {
            const w = document.documentElement.clientWidth;
            const bad = [...document.querySelectorAll('body *')].filter(e => {
                const r = e.getBoundingClientRect();
                if (r.width === 0 && r.height === 0) return false;
                if (e.classList.contains('sr')) return false;
                return r.right > w + 0.5 || r.left < -0.5;
            }).map(e => e.tagName + '#' + e.id);
            return {sw: document.documentElement.scrollWidth, w, bad};
        }"""
    )
    assert info["w"] == 320, f"{label}: viewport {info['w']}"
    assert info["sw"] <= info["w"], f"{label}: horizontal overflow {info}"
    assert not info["bad"], f"{label}: elements outside viewport {info['bad']}"


def test_static_source():
    src = HTML_PATH.read_text(encoding="utf-8")
    for banned in ("http://", "https://", "localStorage", "sessionStorage",
                   "indexedDB", "fetch(", "XMLHttpRequest", "document.cookie", "<link", "src="):
        assert banned not in src, f"banned token in HTML: {banned}"
    assert "SAMPLE ONLY USD" in src


def run():
    test_static_source()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        try:
            context = browser.new_context(viewport={"width": 320, "height": 640})
            external = []

            def guard(route):
                external.append(route.request.url)
                route.abort()

            context.route("http*://**/*", guard)
            page = context.new_page()
            page_errors = []
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.on("console", lambda m: page_errors.append(m.text) if m.type == "error" else None)
            page.on("request", lambda r: None if r.url.startswith(("file:", "data:", "about:"))
                    else external.append(r.url))

            page.goto(URL)

            # Initial state and labeling
            assert "SAMPLE ONLY USD" in page.inner_text("body")
            assert page.locator("h1").inner_text() == "Sample Invoice"
            assert_defaults(page)
            assert page.get_by_label("Posters Quantity").get_attribute("id") == "q1"
            assert page.get_by_label("Cards Unit price (USD)").get_attribute("id") == "p2"
            check_no_overflow(page, "defaults")

            # Normal edits
            page.fill("#q1", "10")
            assert totals(page) == ("$125.00", "$8.50", "$133.50"), totals(page)
            page.fill("#p2", "0.99")
            assert totals(page) == ("$125.00", "$1.98", "$126.98"), totals(page)
            page.fill("#p1", "1.5")
            assert txt(page, "#t1") == "$15.00"
            page.fill("#p1", "7")
            assert txt(page, "#t1") == "$70.00"

            # Valid boundaries
            set_row(page, q1="1", p1="0.01", q2="999", p2="9999.99")
            assert totals(page) == ("$0.01", "$9,989,990.01", "$9,989,990.02"), totals(page)
            check_no_overflow(page, "max values")
            set_row(page, q1="999", p1="0.5")
            assert txt(page, "#t1") == "$499.50"

            # Invalid quantities: stale totals cleared immediately (no waiting)
            for bad in ["", "0", "1000", "-1", "1.5", "abc", " 3", "3 ", "03", "1e2", "+3", "３"]:
                set_row(page)
                assert totals(page) == ("$37.50", "$8.50", "$46.00")
                page.fill("#q1", bad)
                assert totals(page) == (NA, "$8.50", NA), (bad, totals(page))
                assert page.get_attribute("#q1", "aria-invalid") == "true", bad
                assert "Quantity" in txt(page, "#e1"), bad

            # Invalid unit prices
            for bad in ["", "0", "0.00", "-1", "12.505", "1,000", "$5", "10000", ".5",
                        "12.", "1e1", " 4.25", "4.25 ", "012.50", "abc"]:
                set_row(page)
                page.fill("#p2", bad)
                assert totals(page) == ("$37.50", NA, NA), (bad, totals(page))
                assert page.get_attribute("#p2", "aria-invalid") == "true", bad
                assert "Unit price" in txt(page, "#e2"), bad
            check_no_overflow(page, "error state")

            # Keystroke-level: deleting digits clears totals at once
            set_row(page)
            page.click("#q2")
            page.keyboard.press("End")
            page.keyboard.press("Backspace")
            assert totals(page) == ("$37.50", NA, NA), totals(page)
            page.keyboard.type("5")
            assert totals(page) == ("$37.50", "$21.25", "$58.75"), totals(page)
            page.keyboard.type("0")
            assert txt(page, "#t2") == "$212.50"
            page.keyboard.type("0")
            assert txt(page, "#t2") == "$2,125.00"
            page.keyboard.type("0")
            assert totals(page) == ("$37.50", NA, NA), "5000 must be rejected"

            # Recovery after invalid input
            page.fill("#q2", "4")
            assert totals(page) == ("$37.50", "$17.00", "$54.50"), totals(page)
            assert page.get_attribute("#q2", "aria-invalid") == "false"
            assert txt(page, "#e2") == ""

            # Enter does not submit/navigate
            page.press("#q1", "Enter")
            assert page.url == URL

            # Reset button
            page.fill("#p1", "bad")
            page.click("#reset")
            assert_defaults(page)

            # Reload resets
            set_row(page, q1="9", p1="1.00")
            page.reload()
            assert_defaults(page)

            # Visible keyboard focus
            page.keyboard.press("Tab")
            focus = page.evaluate(
                """() => { const a = document.activeElement; const s = getComputedStyle(a);
                   return {id: a.id, style: s.outlineStyle, width: parseFloat(s.outlineWidth)}; }"""
            )
            assert focus["id"] == "q1", focus
            assert focus["style"] != "none" and focus["width"] >= 2, focus

            assert not external, f"external requests: {external}"
            assert not page_errors, f"page errors: {page_errors}"
            context.close()
        finally:
            browser.close()
    print("All invoice tests passed.")


if __name__ == "__main__":
    run()
