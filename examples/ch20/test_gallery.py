"""Standalone Playwright test for gallery.html (local simulation).

Run:  python test_gallery.py
Needs: Python Playwright and Google Chrome already present (channel="chrome").
Installs nothing. Uses only file:// URLs. Link-opening checks run in a temporary
sandbox with stub target pages, so the real project tree is never modified.
"""
import shutil
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

HERE = Path(__file__).resolve().parent
GALLERY = HERE / "gallery.html"

LINKS = {
    "link-split": "../ch02/split.html",
    "link-booking": "../ch15/booking.html",
    "link-faq": "../ch16/faq.html",
}
UNAVAILABLE_TEXT = "Booking demo unavailable"
WIDTH = 320

OVERFLOW_JS = """() => {
  const d = document.documentElement;
  const limit = d.clientWidth + 0.5;
  const bad = [...document.querySelectorAll('body *')]
    .filter(e => e.getClientRects().length && e.getBoundingClientRect().right > limit)
    .map(e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : ''));
  return { scrollWidth: d.scrollWidth, clientWidth: d.clientWidth, bad };
}"""

results = []


def check(name, fn):
    try:
        fn()
        results.append((name, True, ""))
        print(f"PASS  {name}")
    except Exception as exc:  # noqa: BLE001 - report every failure
        results.append((name, False, str(exc)))
        print(f"FAIL  {name}\n      {exc}")


def assert_no_overflow(page, label):
    info = page.evaluate(OVERFLOW_JS)
    assert info["clientWidth"] == WIDTH, f"{label}: viewport is {info['clientWidth']}px, not {WIDTH}px"
    assert info["scrollWidth"] <= info["clientWidth"], f"{label}: horizontal overflow {info}"
    assert not info["bad"], f"{label}: elements past right edge: {info['bad']}"


def build_sandbox(root: Path) -> Path:
    """Copy gallery.html into root/ch99 and create stub target pages."""
    gal_dir = root / "ch99"
    gal_dir.mkdir(parents=True)
    shutil.copy2(GALLERY, gal_dir / "gallery.html")
    for rel in LINKS.values():
        target = (gal_dir / rel).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            f"<title>Stub {target.name}</title></head>"
            f"<body><h1>Stub {target.name}</h1></body></html>",
            encoding="utf-8",
            newline="\n",
        )
    return gal_dir / "gallery.html"


def main() -> int:
    if not GALLERY.is_file():
        print(f"FAIL  gallery.html not found next to test: {GALLERY}")
        return 1

    source = GALLERY.read_text(encoding="utf-8")
    url = GALLERY.as_uri()

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width": WIDTH, "height": 640})
        page = context.new_page()

        requests, errors = [], []
        page.on("request", lambda r: requests.append(r.url))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        page.goto(url)

        def t_static_rules():
            assert "<!DOCTYPE html>" in source[:50], "missing doctype"
            assert '<html lang="en">' in source, "lang must be en"
            for banned in ("http://", "https://", "localStorage", "sessionStorage",
                           "indexedDB", "document.cookie", "fetch(", "XMLHttpRequest",
                           "<link", "src=\"", "@import"):
                assert banned not in source, f"forbidden token in source: {banned}"
            assert "\r\n" not in source, "file must use LF line endings"

        def t_csp():
            csp = page.locator('meta[http-equiv="Content-Security-Policy"]').get_attribute("content")
            assert csp, "CSP meta missing"
            assert "default-src 'none'" in csp, csp
            assert "style-src 'unsafe-inline'" in csp, csp
            assert "script-src 'unsafe-inline'" in csp, csp

        def t_simulation_label_and_explanation():
            assert "Simulation" in page.title(), page.title()
            expect(page.locator("#sim-label")).to_have_text("Simulation")
            expect(page.locator("#sim-label")).to_be_visible()
            expect(page.locator("#explain")).to_contain_text("local simulation only")
            expect(page.locator("#explain")).to_contain_text("network")
            expect(page.locator("#recovery")).to_be_visible()

        def t_initial_state():
            box = page.get_by_label("Show booking demo")
            expect(box).to_be_checked()
            expect(page.locator("#demo-list a")).to_have_count(3)
            expect(page.locator("#booking-status")).to_be_hidden()

        def t_link_hrefs_relative_and_resolved():
            for link_id, rel in LINKS.items():
                a = page.locator(f"#{link_id}")
                assert a.get_attribute("href") == rel, f"{link_id} href {a.get_attribute('href')!r}"
                resolved = a.evaluate("el => el.href")
                expected = (HERE / rel).resolve().as_uri()
                assert resolved.lower() == expected.lower(), f"{link_id}: {resolved} != {expected}"
                exists = (HERE / rel).resolve().is_file()
                print(f"      info: {rel} {'exists' if exists else 'not present yet'} in real tree")

        def t_overflow_checked():
            assert_no_overflow(page, "checked state")

        def t_uncheck_removes_link():
            page.get_by_label("Show booking demo").uncheck()
            expect(page.locator("#link-booking")).to_have_count(0)
            assert page.evaluate("document.getElementById('link-booking') === null")
            assert page.evaluate("document.getElementById('booking-item') === null")
            expect(page.locator("#demo-list a")).to_have_count(2)
            expect(page.locator("#booking-status")).to_be_visible()
            expect(page.locator("#booking-status")).to_contain_text(UNAVAILABLE_TEXT)
            expect(page.locator("#link-split")).to_have_count(1)
            expect(page.locator("#link-faq")).to_have_count(1)

        def t_overflow_unchecked():
            assert_no_overflow(page, "unchecked state")

        def t_reload_restores():
            page.reload()
            expect(page.get_by_label("Show booking demo")).to_be_checked()
            expect(page.locator("#link-booking")).to_have_count(1)
            assert page.locator("#link-booking").get_attribute("href") == LINKS["link-booking"]
            expect(page.locator("#booking-status")).to_be_hidden()

        def t_keyboard_toggle():
            page.focus("#show-booking")
            page.keyboard.press("Space")
            expect(page.locator("#link-booking")).to_have_count(0)
            page.keyboard.press("Space")
            expect(page.locator("#link-booking")).to_have_count(1)
            ids = page.locator("#demo-list a").evaluate_all("els => els.map(e => e.id)")
            assert ids == ["link-split", "link-booking", "link-faq"], ids

        def t_open_each_link():
            with tempfile.TemporaryDirectory() as tmp:
                sandbox_gallery = build_sandbox(Path(tmp))
                for link_id, rel in LINKS.items():
                    page.goto(sandbox_gallery.as_uri())
                    page.click(f"#{link_id}")
                    page.wait_for_load_state("load")
                    target = (sandbox_gallery.parent / rel).resolve()
                    assert page.url.lower() == target.as_uri().lower(), f"{link_id}: opened {page.url}"
                    expect(page.locator("h1")).to_have_text(f"Stub {target.name}")
                    page.go_back()
                    page.wait_for_load_state("load")
                    expect(page.get_by_label("Show booking demo")).to_be_checked()
                    expect(page.locator("#link-booking")).to_have_count(1)

        def t_no_network_no_errors():
            remote = [u for u in requests if not u.startswith(("file:", "about:", "data:"))]
            assert not remote, f"network requests made: {remote}"
            assert not errors, f"console/page errors (CSP?): {errors}"

        check("static rules: no network, storage or libraries; LF", t_static_rules)
        check("CSP meta default-src 'none' with inline style/script", t_csp)
        check("labeled simulation with local-only explanation", t_simulation_label_and_explanation)
        check("initial: checkbox checked, three links", t_initial_state)
        check("links relative and resolve to sibling chapters", t_link_hrefs_relative_and_resolved)
        check("320px no horizontal overflow (checked)", t_overflow_checked)
        check("uncheck removes booking link from DOM, shows unavailable", t_uncheck_removes_link)
        check("320px no horizontal overflow (unchecked)", t_overflow_unchecked)
        check("reload restores default", t_reload_restores)
        check("keyboard toggles checkbox, order preserved", t_keyboard_toggle)
        check("opening each link reaches its page", t_open_each_link)
        check("no remote requests, no console or CSP errors", t_no_network_no_errors)

        context.close()
        browser.close()

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
