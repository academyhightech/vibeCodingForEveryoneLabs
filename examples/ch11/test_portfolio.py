"""Standalone offline checks for portfolio.html (Playwright sync API, Chrome channel)."""
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = Path(__file__).with_name("portfolio.html").resolve().as_uri()


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print("PASS:", message)


def active_href(page):
    return page.evaluate("() => document.activeElement && document.activeElement.getAttribute('href')")


def focus_ring_visible(page):
    return page.evaluate(
        """() => {
            const s = getComputedStyle(document.activeElement);
            return s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2;
        }"""
    )


def in_viewport(page, selector):
    return page.evaluate(
        """(sel) => {
            const r = document.querySelector(sel).getBoundingClientRect();
            return r.top >= -1 && r.top < window.innerHeight;
        }""",
        selector,
    )


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        try:
            context = browser.new_context(viewport={"width": 1024, "height": 600})
            page = context.new_page()
            requests, errors = [], []
            page.on("request", lambda r: requests.append(r.url))
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(URL)

            # Normal content
            check(page.locator("h1").inner_text() == "Sam Lee", "H1 is Sam Lee")
            links = page.locator("nav a")
            check(links.count() == 2, "Two in-page navigation links")
            check(links.nth(0).inner_text() == "Projects" and links.nth(0).get_attribute("href") == "#projects",
                  "Projects link targets #projects")
            check(links.nth(1).inner_text() == "Checks" and links.nth(1).get_attribute("href") == "#checks",
                  "Checks link targets #checks")
            check(page.locator("#projects").count() == 1 and page.locator("#checks").count() == 1,
                  "Link targets exist")
            body = page.locator("body").inner_text()
            check("practice three questions offline" in body and "explanation after each answer" in body,
                  "Study assistant description present")
            check("Check the answer key and accepted spellings before using a new deck." in body,
                  "Answer key reminder present")
            check("Recovery:" in body, "Recovery step present")

            # Bill split math
            cents = [int(re.sub(r"[^0-9]", "", t)) for t in page.locator("#split .amount").all_inner_texts()]
            check(len(cents) == 3, "Bill split has three shares")
            check(sum(cents) == 10000, "Shares sum to $100.00")
            check(max(cents) - min(cents) <= 1, "Shares differ by at most one cent")
            check(page.locator("#split-total").inner_text() == "$100.00", "Total shows $100.00")

            # Keyboard navigation
            page.keyboard.press("Tab")
            check(active_href(page) == "#projects", "First Tab focuses Projects link")
            check(focus_ring_visible(page), "Projects link has visible focus ring")
            page.keyboard.press("Tab")
            check(active_href(page) == "#checks", "Second Tab focuses Checks link")
            check(focus_ring_visible(page), "Checks link has visible focus ring")
            page.keyboard.press("Enter")
            page.wait_for_function("() => location.hash === '#checks'")
            check(in_viewport(page, "#checks"), "Enter on Checks scrolls to Checks section")
            links.nth(0).focus()
            page.keyboard.press("Enter")
            page.wait_for_function("() => location.hash === '#projects'")
            check(in_viewport(page, "#projects"), "Enter on Projects scrolls to Projects section")

            # Reset on reload: no scripts, no stored state
            page.goto(URL)
            page.reload()
            check(page.locator("script").count() == 0, "No scripts, so nothing persists across reloads")
            check(page.locator("form, input, textarea").count() == 0, "No inputs to retain state")

            page.locator("#long-title").evaluate("el => el.textContent = 'StudyAssistant'.repeat(8)")
            # Edge case: 320px with long unbroken title
            page.set_viewport_size({"width": 320, "height": 640})
            check(page.evaluate("() => document.documentElement.scrollWidth <= document.documentElement.clientWidth"),
                  "No horizontal overflow at 320px")
            box = page.locator("#long-title").bounding_box()
            check(box is not None and box["x"] >= 0 and box["x"] + box["width"] <= 320,
                  "Long title fits inside 320px")
            line_height = page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('#long-title')).lineHeight) || 20")
            check(box["height"] > line_height * 1.5, "Long title wraps onto multiple lines")
            offenders = page.evaluate(
                """() => [...document.body.querySelectorAll('*')]
                    .filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.left < -0.5 || r.right > 320.5); })
                    .map(e => e.tagName + (e.id ? '#' + e.id : ''))"""
            )
            check(offenders == [], "No element extends past 320px")
            page.keyboard.press("Tab")
            check(active_href(page) == "#projects" and focus_ring_visible(page), "Focus ring visible at 320px")

            # Offline
            external = [u for u in requests if not u.startswith("file:")]
            check(external == [], "No external requests")
            check(errors == [], "No console or page errors")
        finally:
            browser.close()
    print("All portfolio checks passed.")


if __name__ == "__main__":
    main()
