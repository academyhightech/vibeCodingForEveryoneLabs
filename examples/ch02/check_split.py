"""Playwright test for split.html (same folder). Run: python check_split.py"""
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = (Path(__file__).resolve().parent / "split.html").as_uri()

VALID = [
    ("100.01", "3", ["$33.34", "$33.34", "$33.33"]),
    ("12.50", "2", ["$6.25", "$6.25"]),
    ("20.02", "4", ["$5.01", "$5.01", "$5.00", "$5.00"]),
    ("100.00", "3", ["$33.34", "$33.33", "$33.33"]),
    ("100", "3", ["$33.34", "$33.33", "$33.33"]),
    ("0.05", "3", ["$0.02", "$0.02", "$0.01"]),
    ("10", "4", ["$2.50"] * 4),
    ("0.01", "2", ["$0.01", "$0.00"]),
    (" 999999.99 ", "1", ["$999,999.99"]),
    ("999999.99", "100", ["$10,000.00"] * 99 + ["$9,999.99"]),
    ("1", "100", ["$0.01"] * 100),
]

INVALID = [
    ("", "3", "bill", "Please enter the bill amount."),
    ("abc", "3", "bill", "Enter the bill as a number, like 42.50."),
    ("1e3", "3", "bill", "Enter the bill as a number, like 42.50."),
    ("-5", "3", "bill", "The bill can't be negative."),
    ("0", "3", "bill", "The bill must be more than $0.00."),
    ("1.234", "3", "bill", "Use at most 2 decimal places for cents."),
    ("1000000", "3", "bill", "The bill can be at most $999,999.99."),
    ("10", "", "people", "Please enter how many people."),
    ("10", "x", "people", "Enter people as a whole number, like 4."),
    ("10", "2.5", "people", "People must be a whole number."),
    ("10", "-2", "people", "People can't be negative."),
    ("10", "0", "people", "People must be between 1 and 100."),
    ("10", "101", "people", "People must be between 1 and 100."),
]


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page()
        external = []
        page.on("request", lambda r: r.url.startswith("file:") or external.append(r.url))
        page.goto(URL)

        def split(bill, people):
            page.fill("#bill", bill)
            page.fill("#people", people)
            page.click("#split")

        def amounts():
            return page.locator("#results .amt").all_inner_texts()

        for bill, people, want in VALID:
            split(bill, people)
            assert amounts() == want, (bill, people, amounts())
            names = page.locator("#results .who").all_inner_texts()
            assert names == [f"Person {i}" for i in range(1, len(want) + 1)]
            assert page.locator(".error:visible").count() == 0

        split("100.00", "3")
        assert page.inner_text("#summary") == "$100.00 split 3 ways. 1 extra cent goes to the first person."
        page.fill("#bill", "100.0")
        assert amounts() == [] and page.inner_text("#summary") == ""
        split("100", "3")
        page.fill("#people", "4")
        assert amounts() == [] and page.inner_text("#summary") == ""

        for bill, people, field, msg in INVALID:
            split(bill, people)
            assert page.inner_text(f"#{field}-error") == msg, (bill, people)
            assert page.get_attribute(f"#{field}", "aria-invalid") == "true"
            assert page.evaluate("document.activeElement.id") == field
            assert amounts() == [] and page.inner_text("#summary") == ""

        split("", "")
        assert page.inner_text("#bill-error") == "Please enter the bill amount."
        assert page.inner_text("#people-error") == "Please enter how many people."
        page.fill("#bill", "5")
        assert page.get_attribute("#bill", "aria-invalid") is None

        assert not external, external
        browser.close()
    print("All tests passed.")


if __name__ == "__main__":
    main()
