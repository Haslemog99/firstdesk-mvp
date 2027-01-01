"""Shared Chromium steps for the five working days in each role."""
from playwright.sync_api import expect

from test_desktop import open_app, review


def record(page, application, ref):
    open_app(page, application)
    page.locator(f'.desk-row[data-id="{ref}"]').click()
    expect(page.locator(".desk-reading .desk-ref").first).to_have_text(ref)


def click(page, label):
    page.locator("#deskMain").get_by_role("button", name=label, exact=True).click()


def check(page, content):
    expect(page.locator(".desk-reading")).to_contain_text(content, timeout=22500)


def complete(page, day, used_ai=False):
    click(page, "View task")
    click(page, "Submit for review")
    expect(page.locator(".desk-reading .desk-pill").first).to_have_text("Approved")
    check(page, "25 points earned")
    review(page, day, used_ai=used_ai)
    if used_ai:
        expect(page.locator("#eodDims")).to_contain_text("10/10")
    if day == 5:
        expect(page.locator("#eodCoaching")).to_contain_text("AI collaboration")
