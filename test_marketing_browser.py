"""Five days in Fieldnote through the same keyboard and controls as the student."""
from playwright.sync_api import expect

from career_browser import audit_screen, career_page, check, click, complete, record
from test_assistants import verify_suggestion
from test_desktop import open_app, screenshot, submit
from test_marketing import (AUDIENCE, BALANCE, CORRECTION, EMAIL, FAULT, MEDIA_CORRECTION, MEDIA_QUESTION,
                            PAUSE, QUESTION, REPLY, REVISION, RULE, SEARCH, STEPS)
from workplace import marketing


def pilot(page):
    open_app(page, "campaigns")
    page.locator('.is-front .desk-row[data-id="EM-41"]').press("Space")
    verify_suggestion(page, "Lumen", QUESTION, CORRECTION, shot="lumen", audit=audit_screen)
    record(page, "contacts", "LIST-41")
    check(page, "Opted out")
    audit_screen(page)
    submit(page, "Save segment", **AUDIENCE)
    record(page, "campaigns", "EM-41")
    submit(page, "Build preview", **EMAIL)
    click(page, "Send test")
    check(page, "demo form loaded")
    audit_screen(page)
    screenshot(page, "preview")
    click(page, "Request design approval")
    check(page, "Schedule dispatch")
    submit(page, "Schedule dispatch", slot=marketing.SLOTS[1])
    expect(page.locator(".is-front .desk-reading .desk-pill").first).to_have_text("Sent", timeout=22000)
    record(page, "insights", "RPT-41")
    submit(page, "Send pilot report", rate=50)
    record(page, "campaigns", "EM-41")
    check(page, "consented demo pilot")
    complete(page, 1, used_ai=True)


def form(page):
    record(page, "insights", "FORM-42")
    click(page, "Inspect submission")
    check(page, "company_size required")
    audit_screen(page)
    screenshot(page, "form")
    submit(page, "Raise Web ticket", **FAULT)
    page.locator(".is-front .desk-reading .desk-record").filter(has_text="WEB-42").press("Enter")
    check(page, "Web engineering")
    submit(page, "Add update", message=STEPS)
    check(page, "Confirm & close")
    record(page, "insights", "FORM-42")
    submit(page, "Run test submission", size="1–10")
    record(page, "contacts", "CRM-421")
    check(page, "Initial rule")
    record(page, "it", "WEB-42")
    click(page, "Confirm & close")
    check(page, "Closed")
    record(page, "insights", "FORM-42")
    click(page, "Confirm recovery")
    check(page, "Verified")
    complete(page, 2)


def qualification(page):
    record(page, "contacts", "CRM-413")
    check(page, "Verified unsubscribe request")
    submit(page, "Update consent", scope=marketing.SUPPRESS)
    check(page, "All marketing emails suppressed")
    screenshot(page, "consent")
    record(page, "contacts", "FLOW-43")
    check(page, "Rejected by Sales")
    submit(page, "Test routing rule", **RULE)
    check(page, "Activate rule")
    click(page, "Activate rule")
    check(page, "Opportunity")
    audit_screen(page)
    screenshot(page, "routing")
    record(page, "insights", "DEAL-43")
    check(page, "240")
    record(page, "contacts", "FLOW-43")
    submit(page, "Report pipeline", value=3600)
    check(page, "qualified pipeline")
    complete(page, 3)


def spend(page):
    record(page, "insights", "MEDIA-44")
    check(page, "£250.00")
    verify_suggestion(page, "Lumen", MEDIA_QUESTION, MEDIA_CORRECTION, audit=audit_screen)
    record(page, "insights", "MEDIA-44")
    submit(page, "Request a pause", **PAUSE)
    check(page, "Pause approved set")
    click(page, "Pause approved set")
    check(page, "Paused")
    audit_screen(page)
    screenshot(page, "budget")
    record(page, "insights", "COST-44")
    submit(page, "Send to Finance", **BALANCE)
    record(page, "insights", "MEDIA-44")
    check(page, "reconciled actual spend")
    complete(page, 4, used_ai=True)


def release(page):
    record(page, "publisher", "CMS-45")
    submit(page, "Edit post", **REVISION)
    submit(page, "Edit search preview", **SEARCH)
    check(page, SEARCH["title"])
    audit_screen(page)
    screenshot(page, "search")
    record(page, "publisher", "POST-45")
    submit(page, "Edit post", **REVISION)
    record(page, "publisher", "PUB-45")
    click(page, "Request release")
    check(page, "Confirm both slots")
    click(page, "Confirm both slots")
    check(page, "Published")
    audit_screen(page)
    screenshot(page, "calendar")
    record(page, "publisher", "SOCIAL-45")
    submit(page, "Reply and route", **REPLY)
    check(page, "message Support directly")
    screenshot(page, "complaint")
    record(page, "insights", "VIS-45")
    submit(page, "Send launch summary", visits=132)
    record(page, "publisher", "PUB-45")
    check(page, "handled a complaint")
    complete(page, 5)
    expect(page.locator("#eodCoaching")).to_contain_text("Lumen")
    expect(page.locator("#eodCoaching")).to_contain_text("AI collaboration this week · 10/10")


def test_marketing_browser(monkeypatch):
    with career_page(monkeypatch, "marketing") as page:
        pilot(page)
        form(page)
        qualification(page)
        spend(page)
        release(page)
