"""Shared Chromium steps for the five working days in each role."""
from contextlib import contextmanager, ExitStack
import os

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Error, expect, sync_playwright

from scripts.check import test_server as local_server
from test_desktop import desktop, open_app, review


class CareerPage:
    """Keep app selectors on the active window as the student switches tools."""

    def __init__(self, page):
        self.page = page
        self.active = page.locator(".os-window.is-front")

    def locator(self, selector, **options):
        root = self.active if selector.startswith(".desk-") else self.page
        return root.locator(selector, **options)

    def __getattr__(self, name):
        return getattr(self.page, name)


@contextmanager
def career_page(monkeypatch, career):
    with ExitStack() as stack, sync_playwright() as p:
        try:
            browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        except Error as exc:
            if "executable doesn't exist" in str(exc).lower() and not os.getenv("CI"):
                pytest.skip("Install Playwright Chromium to run the browser journey")
            raise
        if not os.getenv("TEST_BASE_URL"):
            env = stack.enter_context(local_server())
            monkeypatch.setenv("TEST_BASE_URL", env["TEST_BASE_URL"])
        with desktop(browser, career) as page:
            yield CareerPage(page)
        browser.close()


def audit_screen(page, selector=".is-front .app-content"):
    results = Axe().run(page, context=selector)
    failures = {v["id"]: [(node["target"], node["failureSummary"]) for node in v["nodes"][:3]]
                for v in results.response["violations"]}
    assert not failures, failures


def record(page, application, ref):
    open_app(page, application)
    page.locator(f'.desk-row[data-id="{ref}"]').click()
    expect(page.locator(".is-front .desk-reading .desk-ref").first).to_have_text(ref)


def click(page, label):
    page.locator(".is-front .app-content").get_by_role("button", name=label, exact=True).click()


def check(page, content):
    expect(page.locator(".is-front .desk-reading")).to_contain_text(content, timeout=22500)


def complete(page, day, used_ai=False):
    if day == 1:
        # Compare the current work record with Mail before sending it for review.
        active = page.locator(".os-window.is-front")
        key = active.get_attribute("data-app")
        original = active.bounding_box()
        active.locator(".app-content").press("Control+Alt+ArrowLeft")
        assert active.bounding_box()["x"] == original["x"] - 24
        open_app(page, "inbox")
        page.keyboard.press("Alt+Backquote")
        expect(active).to_have_attribute("data-app", key)
    click(page, "View task")
    click(page, "Submit for review")
    expect(page.locator(".is-front .desk-reading .desk-pill").first).to_have_text("Approved")
    check(page, "25 points earned")
    review(page, day, used_ai=used_ai, open_briefing=day == 1)
    if used_ai:
        expect(page.locator("#eodDims")).to_contain_text("10/10")
    if day == 5:
        expect(page.locator("#eodCoaching")).to_contain_text("AI collaboration")
