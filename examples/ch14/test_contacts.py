"""Standalone Playwright test for contacts.html (fictional offline demo)."""
import re
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

URL = Path(__file__).with_name("contacts.html").resolve().as_uri()
INITIAL_NAMES = ["Jo Park", "Sam Lee"]
INITIAL_EMAILS = ["jo@example.test", "sam@example.test"]


def names(page):
    return page.locator("#contact-list .name").all_text_contents()


def emails(page):
    return page.locator("#contact-list .mail").all_text_contents()


def submit(page, name, email):
    page.fill("#name", name)
    page.fill("#email", email)
    page.click("#submit-btn")


def edit_button(page, name):
    return page.get_by_role("button", name="Edit " + name, exact=True)


def test_initial(page):
    expect(page).to_have_title(re.compile("Contacts"))
    expect(page.locator("html")).to_have_attribute("lang", "en")
    assert names(page) == INITIAL_NAMES
    assert emails(page) == INITIAL_EMAILS
    expect(page.get_by_label("Name", exact=True)).to_be_visible()
    expect(page.get_by_label("Email", exact=True)).to_be_visible()
    expect(page.locator("#undo-btn")).to_be_disabled()
    expect(page.locator("#count")).to_have_text("2 contacts")


def test_add_trims_and_normalizes(page):
    submit(page, "  Ana Ruiz  ", "  Ana.Ruiz@Example.TEST  ")
    assert names(page) == INITIAL_NAMES + ["Ana Ruiz"]
    assert emails(page) == INITIAL_EMAILS + ["ana.ruiz@example.test"]
    expect(page.locator("#status")).to_contain_text("Added Ana Ruiz")
    expect(page.locator("#name")).to_have_value("")
    expect(page.locator("#email")).to_have_value("")
    expect(page.locator("#undo-btn")).to_be_disabled()
    expect(page.locator("#count")).to_have_text("3 contacts")


def test_rejects_duplicates_and_bad_input(page):
    for email in [" JO@EXAMPLE.TEST ", "Sam@Example.Test", "\tsam@example.test  "]:
        submit(page, "Dup Person", email)
        expect(page.locator("#email-error")).to_contain_text("already")
        expect(page.locator("#email")).to_have_attribute("aria-invalid", "true")
        assert emails(page) == INITIAL_EMAILS, email

    bad_emails = [
        "x@example.com", "x@example.test.com", "x@sub.example.test", "x@exampletest",
        "no-at-sign", "x y@example.test", "@example.test", ".x@example.test",
        "a..b@example.test", "", "   ",
    ]
    for email in bad_emails:
        submit(page, "New Person", email)
        expect(page.locator("#email-error")).not_to_be_empty()
        expect(page.locator("#email")).to_have_attribute("aria-invalid", "true")
        assert emails(page) == INITIAL_EMAILS, email

    for name in ["", "    ", "N" * 81]:
        submit(page, name, "new@example.test")
        expect(page.locator("#name-error")).not_to_be_empty()
        expect(page.locator("#name")).to_have_attribute("aria-invalid", "true")
        expect(page.locator("#name")).to_be_focused()
        assert emails(page) == INITIAL_EMAILS

    submit(page, "New Person", "new@example.test")
    expect(page.locator("#name-error")).to_be_empty()
    expect(page.locator("#email-error")).to_be_empty()
    expect(page.locator("#email")).to_have_attribute("aria-invalid", "false")
    assert emails(page) == INITIAL_EMAILS + ["new@example.test"]


def test_edit_and_undo(page):
    undo = page.locator("#undo-btn")
    edit_button(page, "Jo Park").click()
    expect(page.locator("#name")).to_have_value("Jo Park")
    expect(page.locator("#name")).to_be_focused()
    expect(page.locator("#submit-btn")).to_have_text("Save changes")
    submit(page, " Jo Kim ", " JoKim@Example.test ")
    assert names(page) == ["Jo Kim", "Sam Lee"]
    assert emails(page) == ["jokim@example.test", "sam@example.test"]
    expect(page.locator("#submit-btn")).to_have_text("Add contact")
    expect(edit_button(page, "Jo Kim")).to_be_focused()
    expect(undo).to_be_enabled()

    edit_button(page, "Sam Lee").click()
    submit(page, "Sam Lee", " JOKIM@example.test ")
    expect(page.locator("#email-error")).to_contain_text("already")
    submit(page, "Sam Lee", "sam@example.com")
    expect(page.locator("#email-error")).to_contain_text("@example.test")
    page.click("#cancel-btn")
    assert names(page) == ["Jo Kim", "Sam Lee"]
    expect(undo).to_be_enabled()

    undo.click()
    assert names(page) == INITIAL_NAMES
    assert emails(page) == INITIAL_EMAILS
    expect(page.locator("#status")).to_contain_text("Undid last edit")
    expect(undo).to_be_disabled()


def test_self_edit_case_and_no_change(page):
    edit_button(page, "Sam Lee").click()
    submit(page, "Sam Lee", "  SAM@example.test ")
    expect(page.locator("#status")).to_contain_text("No changes")
    expect(page.locator("#undo-btn")).to_be_disabled()

    edit_button(page, "Sam Lee").click()
    submit(page, "Samantha Lee", "SAM@EXAMPLE.TEST")
    assert names(page) == ["Jo Park", "Samantha Lee"]
    assert emails(page) == INITIAL_EMAILS
    expect(page.locator("#undo-btn")).to_be_enabled()


def test_add_clears_undo(page):
    undo = page.locator("#undo-btn")
    edit_button(page, "Jo Park").click()
    submit(page, "Jo Parker", "jo@example.test")
    expect(undo).to_be_enabled()

    submit(page, "Bad Add", "jo@example.test")
    expect(undo).to_be_enabled()

    submit(page, "Kim Diaz", "kim@example.test")
    expect(undo).to_be_disabled()
    undo.dispatch_event("click")
    assert names(page) == ["Jo Parker", "Sam Lee", "Kim Diaz"]
    assert emails(page) == INITIAL_EMAILS + ["kim@example.test"]


def test_cancel_with_escape(page):
    edit_button(page, "Sam Lee").click()
    page.fill("#name", "Changed")
    page.keyboard.press("Escape")
    expect(page.locator("#submit-btn")).to_have_text("Add contact")
    expect(page.locator("#cancel-btn")).to_be_hidden()
    expect(page.locator("#name")).to_have_value("")
    expect(edit_button(page, "Sam Lee")).to_be_focused()
    assert names(page) == INITIAL_NAMES


def test_reload_resets(page):
    submit(page, "Temp User", "temp@example.test")
    edit_button(page, "Jo Park").click()
    submit(page, "Jo Temp", "jotemp@example.test")
    page.reload()
    assert names(page) == INITIAL_NAMES
    assert emails(page) == INITIAL_EMAILS
    expect(page.locator("#undo-btn")).to_be_disabled()
    stored = page.evaluate(
        "() => { try { return localStorage.length + sessionStorage.length; } catch (e) { return 0; } }"
    )
    assert stored == 0


def test_320_layout_and_focus(page):
    long_name = "B" * 80
    submit(page, long_name, "a" * 60 + "@example.test")
    submit(page, "Bad", "x" * 70 + "@example.com")
    edit_button(page, long_name).click()
    widths = page.evaluate(
        "() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]"
    )
    assert widths[0] <= widths[1], widths
    offenders = page.evaluate(
        """() => [...document.querySelectorAll('body *')].filter(e => {
            const r = e.getBoundingClientRect();
            return r.width > 0 && (r.right > innerWidth + 0.5 || r.left < -0.5);
        }).map(e => e.tagName + '#' + e.id + '.' + e.className)"""
    )
    assert not offenders, offenders

    page.reload()
    seen = []
    for _ in range(5):
        page.keyboard.press("Tab")
        info = page.evaluate(
            """() => { const a = document.activeElement, s = getComputedStyle(a);
                return [a.id || a.textContent.trim(), s.outlineStyle, parseFloat(s.outlineWidth)]; }"""
        )
        seen.append(info[0])
        assert info[1] != "none" and info[2] >= 2, info
    assert seen == ["name", "email", "submit-btn", "Edit", "Edit"], seen


def test_shared_name(page):
    submit(page, "Jo Park", "art@example.test")
    for email in ["jo@example.test", "art@example.test"]:
        expect(edit_button(page, "Jo Park, " + email)).to_be_visible()
    edit_button(page, "Jo Park, art@example.test").click()
    expect(page.locator("#email")).to_have_value("art@example.test")


TESTS = [
    (test_shared_name, 320),
    (test_initial, 1024),
    (test_add_trims_and_normalizes, 1024),
    (test_rejects_duplicates_and_bad_input, 1024),
    (test_edit_and_undo, 1024),
    (test_self_edit_case_and_no_change, 1024),
    (test_add_clears_undo, 1024),
    (test_cancel_with_escape, 1024),
    (test_reload_resets, 1024),
    (test_320_layout_and_focus, 320),
]


def main():
    external, page_errors = [], []

    def on_request(request):
        if not request.url.startswith(("file:", "data:", "about:")):
            external.append(request.url)

    def block(route):
        external.append(route.request.url)
        route.abort()

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        try:
            for fn, width in TESTS:
                context = browser.new_context(viewport={"width": width, "height": 700})
                context.route(re.compile(r"^(https?|wss?|ftp)://"), block)
                page = context.new_page()
                page.on("request", on_request)
                page.on("pageerror", lambda err: page_errors.append(str(err)))
                try:
                    page.goto(URL)
                    fn(page)
                finally:
                    context.close()
                print("PASS", fn.__name__)
        finally:
            browser.close()

    assert not page_errors, page_errors
    assert not external, external
    print("PASS no page errors and no external requests")


if __name__ == "__main__":
    main()
