"""Standalone Playwright test for trial.html (simulation).

Uses the installed Google Chrome through channel="chrome".
Needs the playwright Python package that is already installed. Installs nothing.
Run: python test_trial.py
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HTML_PATH = Path(__file__).resolve().with_name("trial.html")
URL = HTML_PATH.as_uri()

FORBIDDEN_TOKENS = (
    "http://", "https://", "localstorage", "sessionstorage", "indexeddb",
    "document.cookie", "fetch(", "xmlhttprequest", "websocket", "<link",
    "src=", "@import", "navigator.sendbeacon",
)

OVERFLOW_JS = """
() => {
  const vw = document.documentElement.clientWidth;
  const bad = [];
  for (const el of document.body.querySelectorAll('*')) {
    const r = el.getBoundingClientRect();
    if (r.width > 0 && (r.right > vw + 0.5 || r.left < -0.5)) {
      bad.push(el.tagName + (el.id ? '#' + el.id : ''));
    }
  }
  return {
    inner: window.innerWidth,
    vw: vw,
    sw: document.documentElement.scrollWidth,
    bad: bad
  };
}
"""

STORAGE_JS = """
() => {
  let count = 0;
  try { count += localStorage.length + sessionStorage.length; } catch (e) {}
  return { count: count, cookie: document.cookie };
}
"""


def text(page, selector):
    return (page.text_content(selector) or "").strip()


def uses_text(name, left):
    return f"Uses left for {name}: {left} of 2."


def case_static_source():
    assert HTML_PATH.is_file(), f"missing file: {HTML_PATH}"
    src = HTML_PATH.read_text(encoding="utf-8")
    lowered = src.lower()
    for token in FORBIDDEN_TOKENS:
        assert token not in lowered, f"forbidden token in source: {token}"
    assert "simulation" in lowered, "page must be labeled as a simulation"
    assert "\r\n" not in src, "file should use LF line endings"


def case_csp_and_label(page):
    csp = page.get_attribute('meta[http-equiv="Content-Security-Policy"]', "content") or ""
    assert "default-src 'none'" in csp, csp
    assert "script-src 'unsafe-inline'" in csp, csp
    assert "style-src 'unsafe-inline'" in csp, csp
    assert "Simulation" in text(page, "h1"), text(page, "h1")
    assert page.get_attribute("html", "lang") == "en"
    select = page.get_by_label("Account")
    assert select.evaluate("el => el.id") == "account"
    assert page.get_attribute("#output", "aria-live") == "polite"
    assert page.get_attribute("#uses", "role") == "status"


def case_initial_state(page):
    assert page.input_value("#account") == "jo"
    assert text(page, "#uses") == uses_text("Jo", 2), text(page, "#uses")
    assert page.is_hidden("#output")
    assert page.is_hidden("#quote")


def case_jo_two_uses_then_blocked(page):
    page.select_option("#account", "jo")
    page.click("#summarize")
    assert "Simulated summary for Jo" in text(page, "#output")
    assert text(page, "#uses") == uses_text("Jo", 1)

    page.click("#summarize")
    assert "Simulated summary for Jo" in text(page, "#output")
    assert text(page, "#uses") == uses_text("Jo", 0)

    page.click("#summarize")
    out = text(page, "#output")
    assert out.startswith("Blocked:"), out
    assert "Simulated summary" not in out
    assert "blocked" in (page.get_attribute("#output", "class") or "")
    assert text(page, "#uses") == uses_text("Jo", 0)


def case_sam_is_independent(page):
    page.select_option("#account", "sam")
    assert text(page, "#uses") == uses_text("Sam", 2)
    assert page.is_hidden("#output")
    page.click("#summarize")
    assert "Simulated summary for Sam" in text(page, "#output")
    assert text(page, "#uses") == uses_text("Sam", 1)


def case_plan_quote_does_not_unlock(page):
    page.select_option("#account", "jo")
    page.click("#plan")
    assert page.is_visible("#quote")
    quote = text(page, "#quote")
    assert "Simulated quote" in quote, quote
    assert "$5/month" in quote, quote
    assert "No payment" in quote and "no uses are unlocked" in quote, quote
    assert text(page, "#uses") == uses_text("Jo", 0)
    page.click("#summarize")
    assert text(page, "#output").startswith("Blocked:")
    assert text(page, "#uses") == uses_text("Jo", 0)


def case_no_overflow_320(page):
    assert page.is_visible("#output") and page.is_visible("#quote")
    m = page.evaluate(OVERFLOW_JS)
    assert m["inner"] == 320, m
    assert m["sw"] <= m["vw"], f"horizontal overflow: {m}"
    assert not m["bad"], f"elements past 320px edge: {m['bad']}"


def case_no_storage(page):
    s = page.evaluate(STORAGE_JS)
    assert s["count"] == 0, s
    assert s["cookie"] == "", s


def case_reload_resets(page):
    page.reload()
    assert text(page, "#uses") == uses_text("Jo", 2)
    assert page.is_hidden("#output") and page.is_hidden("#quote")
    page.select_option("#account", "sam")
    assert text(page, "#uses") == uses_text("Sam", 2)


def main():
    results = []

    def run(name, fn, *args):
        fn(*args)
        results.append(name)
        print(f"PASS {name}")

    try:
        run("static source: no network, no storage, LF", case_static_source)
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            try:
                context = browser.new_context(viewport={"width": 320, "height": 640})
                page = context.new_page()
                requests, errors = [], []
                page.on("request", lambda r: requests.append(r.url))
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(URL)

                run("CSP, simulation label, accessible names", case_csp_and_label, page)
                run("initial state", case_initial_state, page)
                run("Jo: two uses then third blocked", case_jo_two_uses_then_blocked, page)
                run("Sam: separate counter", case_sam_is_independent, page)
                run("plan: $5/month quote, no unlock", case_plan_quote_does_not_unlock, page)
                run("320px: no horizontal overflow", case_no_overflow_320, page)
                run("no web storage or cookies", case_no_storage, page)
                run("reload resets counts", case_reload_resets, page)

                external = [u for u in requests if not u.startswith("file:")]
                assert not external, f"network requests: {external}"
                assert not errors, f"console/page errors: {errors}"
                results.append("no network requests, no errors")
                print("PASS no network requests, no console errors")
            finally:
                browser.close()
    except AssertionError as exc:
        print(f"FAIL after {len(results)} passed: {exc}")
        return 1
    print(f"ALL {len(results)} CASES PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
