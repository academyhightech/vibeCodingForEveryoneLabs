from pathlib import Path
from playwright.sync_api import sync_playwright, expect

URL = Path(__file__).with_name("study.html").resolve().as_uri()

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 360, "height": 740})
    external = []
    page.on("request", lambda r: external.append(r.url) if not r.url.startswith("file:") else None)
    page.goto(URL)

    q, score, fb = page.locator("#question"), page.locator("#score"), page.locator("#feedback")
    expect(q).to_have_text("How many cents are in one US dollar?")
    expect(score).to_have_text("Score: 0 / 3")
    assert "100" not in page.inner_text("body"), "answer leaked"

    page.click("#check")  # blank
    expect(fb).to_contain_text("Please type an answer")
    expect(score).to_have_text("Score: 0 / 3")

    page.fill("#answer", "100")
    page.click("#check")
    expect(fb).to_contain_text("Correct!")
    page.eval_on_selector("#form", "f => f.requestSubmit()")  # double check attempt
    expect(score).to_have_text("Score: 1 / 3")

    page.click("#next")
    expect(q).to_have_text("Which month comes after April?")
    assert "May" not in page.inner_text("body"), "answer leaked"
    page.fill("#answer", "  MAY ")
    page.click("#check")
    expect(score).to_have_text("Score: 2 / 3")

    page.click("#next")
    expect(q).to_have_text("What is 7 times 8?")
    assert "56" not in page.inner_text("body"), "answer leaked"
    page.fill("#answer", "54")
    page.click("#check")
    expect(fb).to_contain_text("Correct answer: 56")
    expect(score).to_have_text("Score: 2 / 3")
    expect(page.locator("#next")).to_be_hidden()

    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    ), "horizontal overflow at 360px"

    page.keyboard.press("Enter")
    expect(score).to_have_text("Score: 2 / 3", timeout=1000)
    expect(fb).to_contain_text("Correct answer: 56")
    page.click("#restart")
    expect(score).to_have_text("Score: 0 / 3")
    expect(q).to_have_text("How many cents are in one US dollar?")

    assert not external, f"network requests: {external}"
    browser.close()
    print("All tests passed: 100, MAY, 54 -> 2/3")
