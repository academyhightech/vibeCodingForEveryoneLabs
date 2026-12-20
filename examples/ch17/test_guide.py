"""Standalone Playwright test for guide.html (simulation demo).

Uses the installed Chrome channel. No installs, no network.
Run: python test_guide.py
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

HTML_PATH = Path(__file__).resolve().with_name("guide.html")

PASSAGE_A = "Return room keys to the desk by 17:00 on Fridays."
PASSAGE_B = "Return books to the blue box by 18:00 on Fridays."

CASES = [
    ("#btn-keys", "keys", "17:00", "A", PASSAGE_A),
    ("#btn-books", "books", "18:00", "B", PASSAGE_B),
    ("#btn-projector", "projector", "Unknown", "None", "No evidence in the notice."),
    # Go back to a known case after "unknown" to confirm evidence is replaced again.
    ("#btn-keys", "keys", "17:00", "A", PASSAGE_A),
]


def text(page, selector):
    return page.locator(selector).inner_text().strip()


def assert_no_overflow(page, context):
    widths = page.evaluate(
        "() => ({doc: document.documentElement.scrollWidth,"
        " body: document.body.scrollWidth, view: window.innerWidth})"
    )
    assert widths["view"] == 320, f"{context}: viewport is {widths['view']}, expected 320"
    assert widths["doc"] <= 320, f"{context}: document overflows ({widths['doc']}px)"
    assert widths["body"] <= 320, f"{context}: body overflows ({widths['body']}px)"


def main():
    assert HTML_PATH.is_file(), f"Missing file: {HTML_PATH}"
    url = HTML_PATH.as_uri()

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width": 320, "height": 640})
        page = context.new_page()

        external_requests = []
        errors = []

        def on_route(route):
            if route.request.url.startswith("file:"):
                route.continue_()
            else:
                external_requests.append(route.request.url)
                route.abort()

        page.route("**/*", on_route)
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        page.goto(url)

        # Static checks
        csp = page.locator('meta[http-equiv="Content-Security-Policy"]').get_attribute("content")
        assert csp and "default-src 'none'" in csp, f"CSP missing or wrong: {csp}"
        assert page.locator("html").get_attribute("lang") == "en"
        assert "Simulation" in text(page, "#sim-label"), "Simulation label missing"
        assert text(page, "#passage-A") == PASSAGE_A, "Notice passage A is not exact"
        assert text(page, "#passage-B") == PASSAGE_B, "Notice passage B is not exact"
        assert page.locator("script[src], link[href], img, iframe").count() == 0, "External resources found"
        assert text(page, "#label") == "None yet"
        assert_no_overflow(page, "initial")

        # Interaction cases
        previous_passage = None
        for selector, state, answer_part, label, passage in CASES:
            page.click(selector)
            assert page.locator("#result").get_attribute("data-state") == state
            assert answer_part in text(page, "#answer"), f"{state}: answer wrong"
            assert text(page, "#label") == label, f"{state}: label wrong"
            current = text(page, "#passage")
            assert current == passage, f"{state}: passage is {current!r}"
            if previous_passage and previous_passage != passage:
                assert previous_passage not in text(page, "#result"), f"{state}: stale evidence remains"
            assert page.locator(selector).get_attribute("aria-pressed") == "true"
            assert page.locator('button[aria-pressed="true"]').count() == 1
            assert_no_overflow(page, state)
            previous_passage = current

        # Projector must show no quoted notice text at all
        page.click("#btn-projector")
        result_text = text(page, "#result")
        assert PASSAGE_A not in result_text and PASSAGE_B not in result_text, "Projector shows evidence"

        # Keyboard access: Tab focus + Enter activates
        page.focus("#btn-books")
        page.keyboard.press("Enter")
        assert text(page, "#label") == "B", "Keyboard activation failed"

        assert not external_requests, f"Network requests attempted: {external_requests}"
        assert not errors, f"Console/page errors: {errors}"

        browser.close()

    print("All checks passed.")


if __name__ == "__main__":
    main()
