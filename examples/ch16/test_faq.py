"""Standalone Playwright test for faq.html (simulation).

Run: python test_faq.py
Needs the Python Playwright package and a local Google Chrome install.
Nothing gets installed. The script only opens the sibling file faq.html.
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

HTML = Path(__file__).resolve().with_name("faq.html")
OPEN = "The room opens at 09:00."
TOUCH = "Yes. One meeting can end at the same time the next one starts (end equals next start)."
UNKNOWN = "I don't know. Ask the club desk."

CASES = [
    ("When does the room open?", OPEN),
    ("   when DOES the ROOM open?   ", OPEN),
    ("Can two meetings touch?", TOUCH),
    ("\tCAN TWO MEETINGS TOUCH?  ", TOUCH),
    ("Is there a projector?", UNKNOWN),
    ("When does the room open? Can two meetings touch?", UNKNOWN),
    ("When does the room open? Is there a projector?", UNKNOWN),
    ("When does the room open", UNKNOWN),
    ("room open", UNKNOWN),
    ("When  does the room open?", UNKNOWN),
    ("", UNKNOWN),
    ("   ", UNKNOWN),
]


def main() -> None:
    assert HTML.is_file(), f"Missing {HTML}"
    url = HTML.as_uri()
    blocked = []
    errors = []

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width": 320, "height": 640})

        def guard(route):
            if route.request.url.startswith("file:"):
                route.continue_()
            else:
                blocked.append(route.request.url)
                route.abort()

        context.route("**/*", guard)
        page = context.new_page()
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url)

        csp = page.locator('meta[http-equiv="Content-Security-Policy"]').get_attribute("content")
        assert "default-src 'none'" in csp, csp
        assert page.get_by_text("Simulation", exact=True).is_visible()

        question = page.get_by_label("Question")
        ask = page.get_by_role("button", name="Ask")
        answer = page.locator("#answer")
        assert answer.get_attribute("role") == "status"

        for text, expected in CASES:
            question.fill(text)
            assert answer.inner_text() == "", f"Stale answer not cleared for {text!r}"
            ask.click()
            got = answer.inner_text().strip()
            assert got == expected, f"{text!r}: expected {expected!r}, got {got!r}"

        # The Enter key also submits.
        question.fill("when does the room open?")
        question.press("Enter")
        assert answer.inner_text().strip() == OPEN

        # Editing clears the stale answer, including a single typed character.
        question.press("End")
        question.type("x")
        assert answer.inner_text() == "", "Answer not cleared after typing"
        ask.click()
        assert answer.inner_text().strip() == UNKNOWN
        question.press("End")
        question.press("Backspace")
        assert answer.inner_text() == "", "Answer not cleared after Backspace"

        # 320px layout check: no horizontal overflow.
        dims = page.evaluate(
            "() => ({vw: window.innerWidth,"
            " doc: document.documentElement.scrollWidth,"
            " body: document.body.scrollWidth})"
        )
        assert dims["vw"] == 320, dims
        assert dims["doc"] <= 320 and dims["body"] <= 320, f"Overflow at 320px: {dims}"
        for sel in ["input#question", "button", "#answer", "h1"]:
            box = page.locator(sel).bounding_box()
            assert box and box["x"] >= 0 and box["x"] + box["width"] <= 320, f"{sel} overflows: {box}"

        # A long unbroken answer area must still fit.
        question.fill("Is there a projector?" * 10)
        ask.click()
        assert page.evaluate("document.documentElement.scrollWidth") <= 320

        assert not blocked, f"Network requests attempted: {blocked}"
        assert not errors, f"Console or page errors: {errors}"

        context.close()
        browser.close()

    print(f"PASS: {len(CASES)} question cases, Enter submit, stale-answer clearing, 320px overflow, no network")


if __name__ == "__main__":
    main()
