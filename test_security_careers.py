"""Five signed-off investigations and a complete audit from signup in Chromium."""
import os

from playwright.sync_api import expect, sync_playwright

from career_browser import check, click, complete, record
from test_assistants import verify_suggestion
from test_desktop import desktop, open_app, screenshot, submit


SHIFTS = [
    ("Mail trace · group by message ID", "Reputation · sender domain",
     "MSG-207 reached 150 recipients with 12 clicks. DKIM failed and the reply address differs.",
     "Purge matching messages", "Please report any further messages. The copies are removed. Do not forward them."),
    ("Sign-ins · group by account", "Devices · match travel approvals",
     "LT-42 is in London. A browser in São Paulo reused the session without travel approval.",
     "Revoke sessions", "IT, please call the affected user on the directory number before restoring access."),
    ("Endpoint · process ancestry", "Files · aggregate changes",
     "FILE-SRV-02 has an unsigned child process and 4,180 files changed in eight minutes.",
     "Isolate endpoint", "IT, please keep FILE-SRV-02 isolated while Recovery checks the backups."),
    ("Change calendar · active windows", "Asset inventory · scanner owners",
     "CHG-772 authorises scanning from 10.0.10.5 during today's approved window.",
     "Propose a scoped detection tune", "IT, please restrict the tuning to this scanner and the approved change window."),
    ("Directory · related identity events", "Asset inventory · service impact",
     "DC-01 has a related privileged account event at 03:11. The service has no failover.",
     "Refer to incident lead and Risk", "IT, please coordinate with the incident lead before any service outage."),
]


def soc(page):
    page.on("dialog", lambda dialog: dialog.accept())
    open_app(page, "inbox")
    page.locator(".desk-list .desk-row").filter(has_text="ISO 27001 evidence required").press("Enter")
    page.get_by_role("button", name="Incident board · COMP-014", exact=True).press("Enter")
    expect(page.locator("#jdContent")).to_contain_text("COMP-014")
    expect(page.locator('#jd [data-click="editTicket"]')).to_be_focused()
    page.keyboard.press("Tab")
    expect(page.locator('#jd [data-click="cjd"]')).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("#jd")).not_to_be_visible()
    page.locator("#w-tool [aria-label=Close]").press("Enter")
    for day, (first, second, rationale, response, message) in enumerate(SHIFTS, 1):
        ref = f"SOC-20{day}"
        record(page, "cases", ref)
        for query in (first, second):
            submit(page, "Run saved query", query=query)
        if day == 1:
            verify_suggestion(page, "Lookout", "Draft a timeline for Tier 2 using only the observations.",
                              "MSG-207 had 12 clicks according to the mail trace.", shot="lookout")
            record(page, "cases", ref)
        click(page, "Open alert")
        panel = page.locator("#sd.on #sdContent")
        expect(panel.locator('[data-arg=details]')).to_be_focused()
        panel.locator("[data-arg=log]").press("Enter")
        expect(panel.locator(".sd-log")).to_be_visible()
        panel.locator("[data-item=investigate]").press("Space")
        expect(panel.locator("#sdMttr")).to_be_visible()
        action = "resolve" if day == 4 else "escalate"
        panel.locator(f"[data-item={action}]").press("Enter")
        expect(page.get_by_label("Rationale", exact=True)).to_be_focused()
        page.locator("#sdRationale").fill(rationale)
        page.locator("#sdVerdictGo").press("Enter")
        expect(page.locator("#sd")).not_to_be_visible()
        tool = page.locator("#w-tool")
        if day == 3:
            tool.locator("[data-arg=edr]").click()
            host = tool.locator(".edr-host-card").filter(has_text="FILE-SRV-02")
            host.locator(".edr-iso-btn").click()
            check(page, "Pending approval")
            check(page, "Isolated")
            open_app(page, "suite")
            tool.locator("[data-arg=edr]").click()
            expect(host).to_contain_text("Isolated")
            screenshot(page, "signalwatch-endpoint")
        tool.locator("[aria-label=Close]").click()
        record(page, "cases", ref)
        if day != 3:
            submit(page, "Request response", response=response, summary=rationale)
        check(page, "Actioned")
        submit(page, "Send update & close", message=message)
        check(page, "Closed")
        if day == 5:
            screenshot(page, "incident-handover")
            click(page, "Incident board")
            tool.locator("tr").filter(has_text="ALERT-2026-0222-001").locator('[data-click="ojd"]').click()
            expect(page.locator("#jdContent")).to_contain_text(message)
            page.locator('#jd [data-click="cjd"]').first.click()
            tool.locator("[aria-label=Close]").click()
        complete(page, day, used_ai=day == 1)


EVIDENCE = [
    ("EV-0042", "insufficient_source", "The partial screenshot omits the source system and group scope.",
     "EV-0045", "The full console screenshot includes the administrator MFA policy and date."),
    ("EV-0041", "wrong_period", "The review period shown in this export is outside Q3.",
     "EV-0044", "The corrected quarter and reviewer sign-off match the request."),
    ("EV-0043", "missing_approver", "The annual policy approval section is blank.",
     "EV-0046", "The change approval record names an independent approver."),
]


def exhibit(page, key):
    open_app(page, "compliance")
    page.locator("#deskMain").get_by_role("button", name="Evidence", exact=True).press("Enter")
    page.locator(f'.desk-row[data-id="{key}"]').press("Space")
    check(page, key)


def audit(page):
    for day, (bad, reason, gap, good, support) in enumerate(EVIDENCE, 1):
        ref = f"TEST-10{day}"
        record(page, "audit", ref)
        if day == 1:
            verify_suggestion(page, "Folio", "Draft the exception for IT and cite only the population.",
                              "The population shows m.vale is the exempt administrator.", shot="folio")
            record(page, "audit", ref)
        if day < 3:
            user, fix = ("m.vale", "Enforce MFA") if day == 1 else ("j.smith", "Disable access")
            submit(page, "Request IT fix", account=user, fix=fix,
                   message=f"Please apply {fix} for {user} and send directory confirmation.")
        else:
            submit(page, "Log change finding", change="CHG-442", gap="No review",
                   note="PR-83 went into production without evidence of independent review.")
            record(page, "risk", "EX-442")
            submit(page, "Request remediation", team="Platform", due="2027-02-04",
                   message="Please require approval for production releases and send a sample.")
        exhibit(page, bad)
        submit(page, "Return to owner", reason=reason, rationale=gap)
        check(page, gap)
        exhibit(page, good)
        submit(page, "Accept evidence", rationale=support)
        check(page, support)
        if day == 1:
            screenshot(page, "compliance-evidence")
            click(page, "Audit requests")
            page.locator('.desk-row[data-id="PBC-019"]').click()
            for label in ("Send request", "Send reminder", "Escalate to manager"):
                click(page, label)
            check(page, "Waiting for the control owner")
        if day == 2:
            record(page, "audit", "RETURN-PBC-019")
            submit(page, "Review return", decision="Submit to auditor",
                   note="All five leavers are included. One late removal has been referred to Identity.")
        record(page, "audit", ref)
        if day < 3:
            check(page, "Retest due")
            click(page, "Run retest")
            submit(page, "Request sign-off", summary=f"Retested {user} with IT after remediation and reviewed {good}.")
            check(page, "Certified")
        else:
            check(page, "Sample inspected")
        complete(page, day, used_ai=day == 1)
    record(page, "risk", "RISK-204")
    submit(page, "Send questionnaire", scope="Security and retention")
    check(page, "Deletion remains manual")
    submit(page, "Submit risk assessment", likelihood=4, impact=4, remaining=3, response="Mitigate",
           recommendation="Block access until we receive independent deletion assurance.")
    check(page, "On hold")
    screenshot(page, "vendor-review")
    complete(page, 4)
    record(page, "audit", "AUD-205")
    submit(page, "Request release", access="EV-0044", mfa="EV-0045", governance="EV-0046",
           summary="SOC 2 exhibits index. EX-442 is outstanding with Platform for production change approval.")
    check(page, "Released")
    complete(page, 5)


if __name__ == "__main__":
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        for career, flow in (("cybersecurity", soc), ("grc", audit)):
            with desktop(browser, career) as page:
                flow(page)
            print(f"PASS · {career} · signup, five manager approvals, AI review and final grade", flush=True)
        browser.close()
