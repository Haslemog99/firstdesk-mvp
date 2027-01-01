"""Five-day product journey with the rendered data, keyboard and accessibility checks."""
from playwright.sync_api import expect

from career_browser import audit_screen, career_page, check, click, complete, record
from test_assistants import verify_suggestion
from test_desktop import open_app, screenshot, submit
from test_product import (BUG, CORRECTION, DECISION, DESIGN, FUNNEL_CORRECTION, FUNNEL_QUESTION, INSIGHTS,
                          LEARNING, PLAN, PRD, PRIORITIES, QUESTION, REPLAN)
from workplace import product as pm, product_delivery as delivery


def experiment(page):
    page.locator("#startKey").press("Enter")
    page.locator("#deskNav [data-page=roadmap]").press("Enter")
    page.locator('.is-front .desk-row[data-id="RM-501"]').press("Space")
    verify_suggestion(page, "Scout", QUESTION, CORRECTION, shot="scout", audit=audit_screen)
    record(page, "analytics", "EXP-51")
    submit(page, "Compare variants", metric=pm.SIGNUPS)
    check(page, "10.32")
    audit_screen(page)
    screenshot(page, "experiment")
    page.locator(".is-front .desk-reading .desk-record").filter(has_text="RM-501").press("Enter")
    check(page, "3.2% relative lift")
    submit(page, "Request decision", **DECISION)
    check(page, "Correct board pack")
    click(page, "Correct board pack")
    check(page, "corrected the CEO")
    complete(page, 1, used_ai=True)


def research(page):
    for key, theme, feature in INSIGHTS:
        record(page, "discovery", key)
        submit(page, "Link feedback", theme=theme, feature=feature)
        check(page, "Linked")
    record(page, "analytics", "FUN-53")
    check(page, "620")
    audit_screen(page)
    record(page, "discovery", "DS-53")
    check(page, "Hart Studio")
    submit(page, "Send design feedback", **DESIGN)
    record(page, "discovery", "PRD-53")
    submit(page, "Compare priorities", **PRIORITIES)
    check(page, "320")
    audit_screen(page)
    screenshot(page, "discovery")
    submit(page, "Submit requirements", **PRD)
    check(page, "GR-72")
    complete(page, 2)


def planning(page):
    open_app(page, "calendar")
    page.locator(".is-front .desk-row").filter(has_text="Sprint proposal for Sales").press("Enter")
    check(page, "13:00")
    check(page, "SP-18")
    record(page, "delivery", "SP-18")
    check(page, "GR-73")
    submit(page, "Propose sprint", **PLAN)
    check(page, "Publish sprint plan")
    click(page, "Publish sprint plan")
    check(page, "scoping call")
    audit_screen(page)
    screenshot(page, "sprint")
    complete(page, 3)


def slip(page):
    record(page, "delivery", "GR-71")
    check(page, "Event schema v4")
    record(page, "delivery", "RISK-18")
    submit(page, "Request new target", **REPLAN)
    check(page, "Brief account teams")
    submit(page, "Brief account teams", audience="Sales and Customer Success")
    record(page, "roadmap", "RM-503")
    check(page, "Growth 19")
    screenshot(page, "roadmap")
    record(page, "delivery", "RISK-18")
    complete(page, 4)


def rollout(page):
    record(page, "delivery", "FLAG-52")
    verify_suggestion(page, "Scout", FUNNEL_QUESTION, FUNNEL_CORRECTION, audit=audit_screen)
    record(page, "analytics", "FUN-52")
    submit(page, "Inspect session", segment=delivery.MOBILE)
    check(page, "Confirm below visible area")
    audit_screen(page)
    screenshot(page, "checkout")
    submit(page, "File regression", **BUG)
    record(page, "delivery", "FLAG-52")
    submit(page, "Request rollout decision", recommendation="Pause pilot")
    expect(page.get_by_role("button", name="Publish launch update")).to_be_visible(timeout=30000)
    submit(page, "Publish launch update", **LEARNING)
    check(page, "GR-75")
    screenshot(page, "rollout")
    complete(page, 5, used_ai=True)
    expect(page.locator("#eodCoaching")).to_contain_text("Scout · FUN-52")
    expect(page.locator("#eodCoaching")).to_contain_text("Scout")
    expect(page.locator("#eodCoaching")).to_contain_text("AI collaboration this week · 10/10")


def test_product_browser(monkeypatch):
    with career_page(monkeypatch, "pm") as page:
        experiment(page)
        research(page)
        planning(page)
        slip(page)
        rollout(page)
