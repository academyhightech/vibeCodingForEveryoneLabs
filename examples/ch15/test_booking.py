"""Standalone Playwright test for booking.html (sync API, local Chrome)."""
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

URL = Path(__file__).with_name("booking.html").resolve().as_uri()
LOCAL_PREFIXES = ("file:", "data:", "about:", "blob:")


def book(page, start, end):
    page.select_option("#start", label=start)
    page.select_option("#end", label=end)
    page.click("#book")


def no_overflow(page):
    return page.evaluate(
        "() => document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )


def main():
    external = []
    console_errors = []

    def route(r):
        if r.request.url.startswith(LOCAL_PREFIXES):
            r.continue_()
        else:
            external.append(r.request.url)
            r.abort()

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        try:
            page = browser.new_page(viewport={"width": 320, "height": 640})
            page.route("**/*", route)
            page.on("request", lambda req: None if req.url.startswith(LOCAL_PREFIXES) else external.append(req.url))
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: console_errors.append(str(e)))
            page.goto(URL)

            msg = page.locator("#msg")
            items = page.locator("#list li")

            # Initial state and grid.
            expect(page.locator("#start option")).to_have_text(["09:00", "09:30", "10:00", "10:30", "11:00", "11:30"])
            expect(page.locator("#end option")).to_have_text(["09:30", "10:00", "10:30", "11:00", "11:30", "12:00"])
            expect(page.locator("#start")).to_have_value("600")
            expect(page.locator("#end")).to_have_value("630")
            expect(items).to_have_count(2)
            expect(msg).to_have_text("")
            assert no_overflow(page), "horizontal overflow at 320px (initial)"

            # Visible keyboard focus.
            page.keyboard.press("Tab")
            focus = page.evaluate(
                "() => { const el = document.activeElement, cs = getComputedStyle(el);"
                " return [el.id, cs.outlineStyle, parseFloat(cs.outlineWidth)]; }"
            )
            assert focus[0] == "start" and focus[1] != "none" and focus[2] >= 2, f"focus not visible: {focus}"

            # Normal booking with initial values.
            page.click("#book")
            expect(msg).to_have_text("Booked 10:00 to 10:30.")
            expect(msg).to_have_class("ok")
            expect(items).to_have_count(3)
            expect(items.nth(1)).to_have_text("10:00 to 10:30: Your booking")

            # Exact duplicate is rejected.
            page.click("#book")
            expect(msg).to_contain_text("overlaps Your booking (10:00 to 10:30)")
            expect(msg).to_have_class("err")
            expect(items).to_have_count(3)

            # Feedback clears on input change.
            page.select_option("#start", label="09:30")
            expect(msg).to_have_text("")
            page.click("#book")
            expect(msg).to_contain_text("overlaps")
            page.select_option("#end", label="11:00")
            expect(msg).to_have_text("")

            # End before start and zero-length are rejected.
            book(page, "11:00", "10:00")
            expect(msg).to_have_text("Not booked: end time must be after start time.")
            book(page, "10:30", "10:30")
            expect(msg).to_have_text("Not booked: end time must be after start time.")
            expect(items).to_have_count(3)

            # Partial overlap is rejected.
            book(page, "10:30", "11:30")
            expect(msg).to_contain_text("overlaps Design review (11:00 to 11:30)")
            # Enclosing an existing booking is rejected (both outer edges are only adjacent).
            book(page, "09:30", "11:00")
            expect(msg).to_contain_text("overlaps Your booking (10:00 to 10:30)")
            # Starting inside an existing booking is rejected.
            book(page, "09:00", "10:00")
            expect(msg).to_contain_text("overlaps Team standup")
            expect(items).to_have_count(3)
            assert no_overflow(page), "horizontal overflow at 320px (long error)"

            # Adjacent bookings are allowed, including day edges.
            book(page, "10:30", "11:00")
            expect(msg).to_have_text("Booked 10:30 to 11:00.")
            book(page, "09:30", "10:00")
            expect(msg).to_have_text("Booked 09:30 to 10:00.")
            book(page, "11:30", "12:00")
            expect(msg).to_have_text("Booked 11:30 to 12:00.")
            expect(items).to_have_text([
                "09:00 to 09:30: Team standup",
                "09:30 to 10:00: Your booking",
                "10:00 to 10:30: Your booking",
                "10:30 to 11:00: Your booking",
                "11:00 to 11:30: Design review",
                "11:30 to 12:00: Your booking",
            ])
            # Fully booked day rejects everything.
            book(page, "09:00", "12:00")
            expect(msg).to_contain_text("Not booked")
            assert no_overflow(page), "horizontal overflow at 320px (full schedule)"

            # Reload resets state.
            page.reload()
            expect(items).to_have_count(2)
            expect(page.locator("#start")).to_have_value("600")
            expect(page.locator("#end")).to_have_value("630")
            expect(msg).to_have_text("")
            assert page.evaluate("() => localStorage.length + sessionStorage.length") == 0, "storage used"

            assert not external, f"external requests: {external}"
            assert not console_errors, f"console errors: {console_errors}"
        finally:
            browser.close()
    print("All booking tests passed.")


if __name__ == "__main__":
    main()
