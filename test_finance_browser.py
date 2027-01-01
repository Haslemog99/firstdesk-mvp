"""Sign up and close April through Tallyline, the bank, Files and manager review."""
import csv

import pytest
from playwright.sync_api import expect

from career_browser import audit_screen, career_page, check, click, complete, record
from test_assistants import verify_suggestion
from test_desktop import screenshot, submit
from test_finance import OFFICE, OPERATIONS, RETURN, TRAVEL, VARIANCE


def payables(page):
    page.locator("#startKey").press("Enter")
    page.locator("#deskNav [data-page=calendar]").press("Enter")
    page.locator(".is-front .desk-row").filter(has_text="BACS release update · AP-302").press("Enter")
    check(page, "11:30")
    page.locator("#startKey").press("Enter")
    page.locator("#deskNav [data-page=bills]").press("Enter")
    expect(page.locator(".is-front .app-content")).to_be_focused()
    page.locator('.is-front .desk-row[data-id="AP-302"]').press("Space")
    check(page, "AP-302")
    audit_screen(page, ".is-front .app-content")
    verify_suggestion(page, "Crossfoot", "Check for a duplicate invoice for AP against the portal.",
                      "The invoice reference is SUP-4091 on the forwarded copy.", shot="crossfoot", audit=audit_screen)
    record(page, "bills", "AP-302")
    submit(page, "Void duplicate", original="AP-301")
    check(page, "Void")
    record(page, "bills", "AP-304")
    page.locator(".is-front .desk-reading .desk-record").filter(has_text="SCAN-AP-304").click()
    check(page, "PO-4093")
    record(page, "bills", "AP-304")
    submit(page, "Complete capture", order="PO-4093", net=510, rate="Standard 20%", gross=612)
    bills = {"AP-301": OFFICE, "AP-303": "5010 · IT services", "AP-304": "5020 · Logistics"}
    for ref, code in bills.items():
        record(page, "bills", ref)
        submit(page, "Code & submit", code=code, centre=OPERATIONS)
    for ref in bills:
        record(page, "bills", ref)
        check(page, "Awaiting payment")
        click(page, "Submit BACS run")
        check(page, "Awaiting release")
    check(page, "Paid")
    record(page, "bank", "BACS-AP-301")
    check(page, "SUP-4091")
    record(page, "bills", "AP-302")
    check(page, "settled the three approved bills")
    complete(page, 1, used_ai=True)


def reconcile(page):
    record(page, "bank", "BANK-22")
    check(page, "AR-5021")
    screenshot(page, "bank-feed")
    verify_suggestion(page, "Crossfoot", "Suggest a match for AR against the reference.",
                      "The second payment reference on the statement is 5024.")
    record(page, "bank", "BANK-22")
    submit(page, "Find & match", first="AR-5021", second="AR-5024")
    record(page, "sales", "AR-5021")
    check(page, "Paid")
    record(page, "sales", "AR-5025")
    submit(page, "Send statement", message="Please confirm when AR-5025 will be paid.")
    record(page, "bank", "BANK-21")
    submit(page, "Create entry", code="5025 · Bank charges")
    record(page, "bank", "BANK-23")
    submit(page, "Record transfer", destination="1002 · Reserve")
    record(page, "bank", "BANK-22")
    check(page, "No open bank items")
    complete(page, 2, used_ai=True)


def claim(page):
    record(page, "bills", "EXP-440")
    submit(page, "Return to claimant", proof="Itemised receipt", reason=RETURN)
    check(page, "Resubmitted")
    submit(page, "Request reimbursement", code=TRAVEL)
    check(page, "Reimbursement supported by")
    complete(page, 3)


def beneficiary(page):
    record(page, "bills", "V-411")
    check(page, "extension 82")
    record(page, "bills", "AP-305")
    submit(page, "Verify beneficiary", method="Supplier master switchboard", extension="82")
    check(page, "Original account verified")
    submit(page, "Code & submit", code=OFFICE, centre=OPERATIONS)
    check(page, "Awaiting payment")
    click(page, "Submit BACS run")
    check(page, "independent BACS release")
    screenshot(page, "bacs")
    complete(page, 4)


def month_end(page):
    record(page, "close", "ACR-04")
    click(page, "Request meter reading")
    check(page, "Estimate received")
    submit(page, "Draft journal", debit="5030 · Utilities", dr=1120, credit="2350 · Accruals",
           cr=1120, variance=VARIANCE)
    click(page, "Submit journal")
    check(page, "Posted")
    for invoice, value in (("INV-4821", 600), ("INV-4828", 2075)):
        record(page, "sales", invoice)
        submit(page, "Submit credit note", credit=value)
    check(page, "Credited")
    record(page, "close", "CLOSE-04")
    check(page, "All controls to date have cleared")
    click(page, "Export movements")
    check(page, "April movements")
    click(page, "View trial balance")
    check(page, "£13,875.00")
    screenshot(page, "trial-balance")
    with page.expect_download() as export:
        click(page, "Download trial balance")
    with export.value.path().open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    assert rows[-1]["Debit"] == rows[-1]["Credit"]
    assert float(rows[-1]["Balance"]) == 0
    payables = next(row for row in rows if row["Account"] == "2300")
    click(page, "Close checklist")
    submit(page, "Request period lock", total=rows[-1]["Debit"], payables=-float(payables["Balance"]))
    check(page, "Locked")
    screenshot(page, "signed-close")
    record(page, "close", "ACR-04")
    check(page, "Controller signed off")
    complete(page, 5)
    expect(page.locator("#eodCoaching")).to_contain_text("Crossfoot")
    expect(page.locator("#eodCoaching")).to_contain_text("AI collaboration this week · 10/10")


def test_accounting_browser(monkeypatch):
    with career_page(monkeypatch, "accountant") as page:
        payables(page)
        reconcile(page)
        claim(page)
        beneficiary(page)
        month_end(page)
    print("PASS · five Tallyline approvals, both Crossfoot corrections and a balanced April close")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-s"]))
