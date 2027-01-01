"""A buyer's full working week, including supplier delays, payments and signatures."""
from playwright.sync_api import expect

from career_browser import audit_screen, career_page, check, click, complete, record
from test_assistants import verify_suggestion
from test_desktop import screenshot, submit
from test_procurement import ADVICE, CHOICE, CORRECTION, QUESTION, SCREEN


def source(page):
    page.locator("#startKey").press("Enter")
    page.locator("#deskNav [data-page=buying]").press("Enter")
    page.locator('.is-front .desk-row[data-id="RQ-2401"]').press("Space")
    submit(page, "Request quotes", centre="ENG-42", quantity=20)
    check(page, "Bids received")
    click(page, "Build comparison")
    check(page, "Open comparison sheet")
    audit_screen(page)
    screenshot(page, "quotes")
    click(page, "Open comparison sheet")
    check(page, "16190.00")
    record(page, "buying", "RQ-2401")
    verify_suggestion(page, "Tandem", QUESTION, CORRECTION, shot="tandem", audit=audit_screen)
    record(page, "buying", "RQ-2401")
    submit(page, "Submit requisition", **CHOICE)
    check(page, "Issue PO")
    click(page, "Issue PO")
    record(page, "buying", "PO-2401")
    check(page, "Acknowledged")
    click(page, "Notify Engineering")
    record(page, "buying", "RQ-2401")
    check(page, "Engineering notified")
    complete(page, 1, used_ai=True)


def match(page):
    record(page, "matching", "AP-536")
    check(page, "GR-736")
    screenshot(page, "short-delivery")
    submit(page, "Place payment hold", shortfall=4, reason="Sixteen received against twenty ordered.")
    for name in ("Goods In · Bristol", "Fenbridge IT"):
        submit(page, "Trace missing units", contact=name, message="Please confirm the missing four and ETA.")
    check(page, "GR-737")
    audit_screen(page)
    submit(page, "Run three-way match", received=20, amount="16190.00")
    click(page, "Request Finance release")
    check(page, "Paid")
    record(page, "spend", "GL-536")
    check(page, "£16,190.00")
    record(page, "buying", "PO-2401")
    click(page, "Close purchase order")
    record(page, "matching", "AP-536")
    check(page, "Both receipts matched")
    complete(page, 2)


def onboard(page):
    record(page, "files", "INS-81")
    check(page, "30 April 2026")
    record(page, "suppliers", "V-904")
    submit(page, "Request replacement", evidence="INS-81", message="Please send your current certificate.")
    check(page, "INS-82")
    submit(page, "Submit for screening", **SCREEN)
    check(page, "Request signature")
    submit(page, "Request signature", route="Head of Procurement")
    check(page, "MSA-904 signed")
    screenshot(page, "clearances")
    record(page, "calendar", "CAL-904")
    check(page, "2027-03-01")
    record(page, "suppliers", "V-904")
    complete(page, 3)


def recover(page):
    record(page, "buying", "PO-2412")
    submit(page, "Chase delivery", message="Can you confirm your next available delivery slot?")
    check(page, "ETA-2412")
    record(page, "files", "ETA-2412")
    check(page, "2026-05-26")
    record(page, "buying", "PO-2412")
    submit(page, "Escalate amendment", date="2026-05-26", reason="We have loan kit available until 27 May.")
    check(page, "Send revised date")
    submit(page, "Send revised date", plan="Keep the loan until delivery")
    check(page, "Approved amendment")
    complete(page, 4)


def refer(page):
    record(page, "buying", "NPO-112")
    submit(page, "Explain policy", route="Record a no-PO exception", message=ADVICE)
    check(page, "Request exception")
    submit(page, "Request exception", receipt="BW-418", amount="374.90", reason="Accessibility replacement.")
    check(page, "With Finance")
    check(page, "File card entry")
    click(page, "File card entry")
    check(page, "Audit trail retained")
    screenshot(page, "card-log")
    complete(page, 5)
    expect(page.locator("#eodCoaching")).to_contain_text("Tandem")
    expect(page.locator("#eodCoaching")).to_contain_text("AI collaboration this week · 10/10")


def test_orderwell_browser(monkeypatch):
    with career_page(monkeypatch, "procurement") as page:
        source(page)
        match(page)
        onboard(page)
        recover(page)
        refer(page)
