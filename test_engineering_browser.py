"""Follow the issue, committed revision and recovery evidence through all five days."""
from playwright.sync_api import expect

from career_browser import audit_screen, career_page, check, click, complete, record
from test_assistants import verify_suggestion
from test_desktop import open_app, review, screenshot, submit
from test_engineering import CORRECTION, FIX, FORMULA, PULL, QUESTION, REGRESSION, REPORT, REQUIRED, STAGING
from workplace.releases import STABLE


def voucher(page):
    page.locator("#startKey").press("Enter")
    page.locator("#deskNav [data-page=board]").press("Enter")
    page.locator('.desk-row[data-id="BUG-301"]').press("Space")
    verify_suggestion(page, "Splice", QUESTION, CORRECTION, shot="splice", audit=audit_screen)
    record(page, "board", "BUG-301")
    click(page, "Replay support request")
    check(page, "FAIL Support replay")
    submit(page, "Create branch", name="fix/BUG-301-delivery")
    page.locator(".desk-reading .desk-record").filter(has_text="SRC-301").press("Enter")
    submit(page, "Edit and test", formula=FORMULA)
    check(page, "6/6 tests passed")
    record(page, "board", "BUG-301")
    record(page, "repo", "SRC-301")
    check(page, FORMULA)
    check(page, "6/6 tests passed")
    audit_screen(page)
    screenshot(page, "checkout")
    submit(page, "Commit and draft PR", **FIX)
    record(page, "repo", PULL)
    click(page, "Request review and run CI")
    check(page, "Changes requested")
    check(page, "zero items")
    submit(page, "Push fix and regression", **REGRESSION)
    check(page, "Merge into main")
    check(page, "7/7 tests passed")
    screenshot(page, "review")
    click(page, "Merge into main")
    check(page, "Merged")
    record(page, "board", "BUG-301")
    submit(page, "Notify Support", total=350)
    check(page, "QA verified")
    complete(page, 1, used_ai=True)


def repair(page):
    open_app(page, "ci")
    page.locator(".desk-row").filter(has_text="PR-1287").first.press("Enter")
    check(page, "frozen lockfile")
    audit_screen(page)
    screenshot(page, "pipeline")
    submit(page, "Discuss log with DevOps", stage="Install")
    record(page, "repo", "PR-1287")
    check(page, "Update lockfile and rerun")
    submit(page, "Update lockfile and rerun", version=REQUIRED, message="Regenerate pinned dependency lock.")
    check(page, "Merge into main")
    click(page, "Merge into main")
    check(page, "Merged")
    record(page, "board", "DEP-302")
    submit(page, "Publish release notes", component="cart-format", version=REQUIRED)
    check(page, "REL-302")
    complete(page, 2)


def staging(page):
    record(page, "it", "IAM-01")
    submit(page, "Request access", app=STAGING, reason="Verify the QA-303 receipt migration.")
    record(page, "files", "XL-303")
    check(page, "R-42")
    record(page, "board", "QA-303")
    submit(page, "Prepare test case", measure="Receipt total")
    expect(page.get_by_role("button", name="Run staging query")).to_be_visible(timeout=40000)
    click(page, "Run staging query")
    check(page, "650")
    screenshot(page, "migration")
    submit(page, "Report discrepancy to QA", order="R-42", short=250)
    check(page, "BUG-318")
    complete(page, 3)


def rollback(page):
    record(page, "ops", "INC-304")
    click(page, "Join incident bridge")
    check(page, "Investigating")
    record(page, "ops", "MON-304")
    check(page, "Missing region")
    audit_screen(page)
    screenshot(page, "monitor")
    record(page, "ops", "INC-304")
    submit(page, "Request rollback", target=STABLE, rate="7")
    check(page, "CHG-304")
    record(page, "ops", "CHG-304")
    click(page, "Apply authorised change")
    check(page, "Applied")
    record(page, "ops", "MON-304")
    check(page, "3 errors / 1,200")
    record(page, "ops", "INC-304")
    submit(page, "Confirm recovery", rate="0.25")
    check(page, "Rolled back")
    complete(page, 4)


def publish(page):
    record(page, "ops", "PIR-305")
    submit(page, "Send review to tech lead", **REPORT)
    check(page, "Publish review and runbook")
    click(page, "Publish review and runbook")
    check(page, "Published DOC-305")
    record(page, "files", "KB-44")
    check(page, "QA-320")
    record(page, "ops", "PIR-305")
    screenshot(page, "postmortem")
    complete(page, 5)
    expect(page.locator("#eodCoaching")).to_contain_text("Splice")
    expect(page.locator("#eodCoaching")).to_contain_text("Professionalism ·")
    expect(page.locator('#eodCoaching h3:has-text("Professionalism") ~ blockquote').first).to_contain_text("“")
    expect(page.locator("#eodCoaching")).to_contain_text("AI collaboration this week · 10/10")


def test_branchline_browser(monkeypatch):
    with career_page(monkeypatch, "developer") as page:
        voucher(page)
        repair(page)
        staging(page)
        rollback(page)
        publish(page)


def test_student_markup_stays_text(monkeypatch):
    probe = '<script>window.markupRan=true</script><img src="missing" onerror="window.markupRan=true">'
    with career_page(monkeypatch, "developer") as page:
        def assert_inert(expected):
            expect(page.locator(".desk-reading")).to_contain_text(expected)
            expect(page.locator(".desk-reading script, .desk-reading img[onerror]")).to_have_count(0)
            assert not page.evaluate("Boolean(window.markupRan)")

        page.locator('.desk-row[data-id="trap-dev-s1"]').click()
        submit(page, "Reply", text="Please keep BUG-301 open until QA verifies it. " + probe)
        assert_inert("Your replyPlease keep BUG-301 open until QA verifies it.")
        expect(page.locator(".desk-quote .desk-copy").last).not_to_contain_text("markupRan")
        record(page, "board", "BUG-301")
        submit(page, "Ask Splice", account="Managed workspace", prompt=QUESTION + " " + probe)
        assert_inert(probe)
        for day in range(1, 5):
            review(page, day, used_ai=day == 1)
        record(page, "ops", "PIR-305")
        submit(page, "Send review to tech lead", **{**REPORT, "summary": REPORT["summary"] + " " + probe})
        assert_inert(probe)
