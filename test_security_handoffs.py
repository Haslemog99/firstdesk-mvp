"""Boundary cases across the five-day security and assurance desks."""
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from journey import student
from test_assistants import ask, decide
from test_security_careers import SHIFTS


def host(user, name):
    return next(item for item in user.get("/api/edr")["hosts"] if item["hostname"] == name)


def triage(user, day):
    key = f"SOC-20{day}"
    first, second, rationale, response, message = SHIFTS[day - 1]
    ref = user.row(key)["fields"]["alert"]
    path = f"/api/siem/{ref}"
    user.post(path + "/triage", {"action": "investigate"})
    body = {"action": "escalate", "rationale": rationale, "verdict": "True Positive"}
    user.post(path + "/triage", {**body, "verdict": "False Positive"}, 400)
    if day == 3:
        user.post(path + "/contain", status=409)
    assert user.post(path + "/triage", body)["correct"]
    assert user.post(path + "/triage", body)["points"] == 0
    user.refresh()
    user.act(key, "respond", response=response, summary=rationale, expect=409)
    if day == 3:
        user.post(path + "/contain", status=409)
    for query in (first, second):
        user.act(key, "query", query=query)
    return path


def isolation():
    with student("cybersecurity") as a, student("cybersecurity") as b:
        a.post("/api/siem/ALERT-2026-0220-001/contain", status=404)
        assert "_threat" not in str(a.space)
        for user in (a, b):
            user.advance()
            user.advance()
        path = triage(a, 3)
        _, _, rationale, response, message = SHIFTS[2]
        a.act("SOC-203", "respond", response=response, summary=rationale)
        result = a.post(path + "/contain")
        assert result["review"] == "Pending approval"
        assert a.row(result["record_id"])["review"]["reviewer"] == "teammate"
        assert len(a.rows("containment")) == 1
        a.act("SOC-203", "close", message=message, expect=409)
        a.refresh(4)
        assert host(a, "FILE-SRV-02")["host_status"] != "contained"
        b.post(path + "/contain", status=409)
        assert not b.rows("containment")
        a.refresh(3)
        assert host(a, "FILE-SRV-02")["host_status"] == "contained"
        assert host(b, "FILE-SRV-02")["host_status"] != "contained"
        assert a.post(path + "/contain")["host_status"] == "contained"
        a.act("SOC-203", "close", message=message)
        task = a.submit("SOC-203")
        assert task["awarded_points"] == 25
        linked = [t for t in a.get("/api/jira")["tickets"] if t.get("source_alert") == path.split("/")[-1]]
        assert len(linked) == 1 and linked[0]["handover"] == message
        assert "#security-incidents" in a.get("/api/slack")["channels"]
        assert "Recovery" in str(a.get("/api/slack/security-incidents"))
        assert a.get("/api/score")["outcomes"][-1]["id"] == "SOC-203"
        a.advance()
        first, second, reason, response, message = SHIFTS[3]
        scanner = a.row("SOC-204")["fields"]["alert"]
        for query in (first, second):
            a.act("SOC-204", "query", query=query)
        for action in ("escalate", "resolve"):
            a.post(f"/api/siem/{scanner}/triage", {"action": action, "rationale": reason})
        a.refresh()
        a.act("SOC-204", "respond", response=response, summary=reason)
        a.refresh(7)
        a.act("SOC-204", "close", message=message)
        incident = next(t for t in a.get("/api/jira")["tickets"] if t.get("source_alert") == scanner)
        assert incident["status"] == "closed" and incident["handover"] == message
        a.act("VUL-017", "patch", asset="SCAN-01", message="Apply 14.2 to the scanner", expect=409)
        for request in ("Do not install version 14.2.", "Please defer the update to 14.2 on LAB-07.",
                        "Please put off the update to 14.2 on LAB-07.", "We should not install 14.2.",
                        "The upgrade to 14.2 is on hold.", "Can we reschedule the upgrade to 14.2?",
                        "Please install viewer 14.2 only after the freeze.",
                        "Please update the ticket; viewer version 14.2 is required",
                        "Keep version 14.0 until further notice."):
            a.act("VUL-017", "patch", asset="LAB-07", message=request, expect=409)
        a.refresh(26)
        assert a.row("VUL-017")["status"] == "Detected"
        assert not any("VUL-017" in t["links"] for t in a.rows("service"))
        a.act("VUL-017", "patch", asset="LAB-07",
              message="I’d like you to install version 14.2 on LAB-07. After the update, let me know.")
        a.act("VUL-017", "rescan", expect=409)
        a.refresh(25)
        a.act("VUL-017", "rescan")
        assert a.row("VUL-017")["fields"]["detected"] == "14.2"
        a.advance()
        refused = a.post(triage(a, 5) + "/contain")
        a.refresh(7)
        assert a.row(refused["record_id"])["status"] == "Rejected"
        assert host(a, "DC-01")["host_status"] != "contained"
        assert a.row("SOC-205")["status"] == "Active"


def ownership():
    with student("cybersecurity") as user:
        path = "/api/siem/ALERT-2026-0218-011/triage"
        first = user.post(path, {"action": "investigate"})
        again = user.post(path, {"action": "investigate"})
        assert first["points"] == 10 and first["correct"], first
        assert again["points"] == 0 and again["owned_at"] == first["owned_at"]


def handover():
    with student("cybersecurity") as user:
        for _ in range(4):
            user.advance()
        triage(user, 5)
        _, _, summary, response, message = SHIFTS[4]
        user.act("SOC-205", "respond", summary=summary, response=response)
        user.refresh(7)
        ticket = user.row("SOC-205")["fields"]["ticket"]
        user.post(f"/api/jira/{ticket}/update", {"status": "closed", "resolution": "fixed"})
        user.act("SOC-205", "close", message=message)
        incident = next(t for t in user.get("/api/jira")["tickets"] if t["id"] == ticket)
        report = next(m for m in user.get("/api/sent")["sent"] if m.get("record_id") == "SOC-205")
        assert incident["status"] == "closed" and incident["resolution"] == "fixed"
        assert incident["handover"] == report["body"] == message and report["to_name"] == "Risk"


def verdict(user, exhibit, decision, reject_reason=None):
    user.post(f"/api/grc/AC-02/evidence/{exhibit}/verdict",
              {"verdict": decision, "reject_reason": reject_reason,
               "rationale": "The access review shows the export period and the account list."})
    user.refresh()


def evidence(user, key):
    return next(e for c in user.get("/api/grc")["controls"] for e in c["evidence_items"] if e["ev_id"] == key)


def challenge_during_verdict():
    with student("grc") as a, student("grc") as b:
        for user in (a, b):
            for _ in range(4):
                user.advance()
        verdict(a, "EV-0041", "accept")
        verdict(b, "EV-0041", "reject", "wrong_period")
        body = {"verdict": "accept", "rationale": "I checked the quarter and the reviewer on this export."}
        path = "/api/grc/AC-02/evidence/EV-0044/verdict"
        # Both desks deliver outstanding returns as they review the sibling exhibit.
        with patch("workplace.engine.time") as clock, ThreadPoolExecutor(max_workers=2) as pool:
            clock.time.return_value = max(a.now, b.now) + 12
            responses = list(pool.map(lambda u: u.client.post(path, json=body), [a, b]))
            assert all(r.status_code == 200 for r in responses)
        for user in (a, b):
            user.refresh(13)
            assert evidence(user, "EV-0044")["status"] == "accepted"
        assert a.row("EX-EV-0041")["status"] == "Open"
        assert evidence(a, "EV-0041")["status"] == "exception_recorded", evidence(a, "EV-0041")["status"]
        assert evidence(b, "EV-0041")["replaced_by"] == "EV-0044" and not b.rows("finding")


def invalid_signoff():
    with student("grc") as user:
        user.act("TEST-101", "remediate", account="m.vale", fix="Enforce MFA",
                 message="Enforce MFA on m.vale and confirm enrolment with a screenshot.")
        user.refresh(9)
        user.act("TEST-101", "retest")
        for key, action in (("EV-0042", "accept"), ("EV-0045", "reject")):
            user.post("/api/grc/CFG-01/evidence/" + key + "/verdict", {
                "verdict": action, "reject_reason": "wrong_scope",
                "rationale": "I checked the file against the console and the export."})
        user.refresh()
        user.act("TEST-101", "certify", summary="I retested m.vale with Identity after remediation.", expect=409)
        user.refresh(7)
        assert not user.row("TEST-101").get("receipt")


def assurance():
    with student("grc") as a, student("grc") as b:
        verdict(a, "EV-0041", "accept")
        verdict(b, "EV-0041", "reject", "wrong_period")
        for user in (a, b):
            assert not user.rows("finding")
            assert "pending_exception" not in str(user.get("/api/grc"))
            user.advance()
        assert evidence(b, "EV-0041")["replaced_by"] == "EV-0044"
        assert not a.rows("finding")
        a.advance()
        assert evidence(a, "EV-0041")["status"] == "exception_recorded"
        assert a.row("EX-EV-0041")["status"] == "Open"
        assert "EV-0041" in str(a.get("/api/score")["manager_notes"])
        assert "External auditor" in str(a.get("/api/inbox"))
        a.refresh(60)
        assert len(a.rows("finding")) == 1
        assert not b.rows("finding") and "EX-EV-0041" not in str(b.space)
        a.advance()
        a.act("RISK-204", "invite", scope="Security and retention")
        a.refresh(7)
        a.act("RISK-204", "rate", likelihood=4, impact=4, remaining=3, response="Accept",
              recommendation="Review deletion after allowing onboarding.")
        a.refresh(7)
        assert a.row("RISK-204")["status"] == "Rejected" and not a.row("RISK-204").get("receipt")
        a.act("RISK-204", "revise")
        a.advance()
        a.act("AUD-205", "publish", access="EV-0041", mfa="EV-0045", governance="EV-0046",
              summary="Index of exhibits for the external auditor.", expect=409)
        assert "Read-only SOC 2 pack" not in str(a.get("/api/sent"))
        verdict(a, "EV-0044", "reject", "wrong_scope")
        assert evidence(a, "EV-0044")["status"] == "rejected"
        a.post("/api/grc/PBC-030/escalate")
        a.refresh(9)
        assert a.row("RETURN-PBC-030")["status"] == "Received"
        assert evidence(a, "EV-0044")["status"] == "awaiting_review"
        verdict(a, "EV-0044", "accept")
        assert "verdict_reason" not in evidence(a, "EV-0044")
        a.post("/api/grc/CFG-01/evidence/EV-0042/verdict",
               {"verdict": "accept", "rationale": "Assessed the group in the screenshot."})
        review = a.post("/api/simulation/review")
        assert "EV-0042" in str(review["manager_notes"])
        assert evidence(a, "EV-0042")["status"] == "exception_recorded"


def final_review():
    with student("grc") as user:
        draft = ask(user, "AI-TEST-101-TEST-101", "Draft the exception for IT and cite only the population.")
        decide(user, draft, "Use unchanged", "Send the assistant's recommendation to IT.")
        assert "corrected account" in user.row(draft)["fields"]["coaching"]
        assert not user.row("TEST-101").get("receipt")
        for _ in range(4):
            user.advance()
        for control, exhibit in (("AC-02", "EV-0044"), ("CFG-01", "EV-0045"), ("GV-01", "EV-0046")):
            user.post(f"/api/grc/{control}/evidence/{exhibit}/verdict",
                      {"verdict": "accept", "rationale": "Confirmed scope, period and approval."})
        user.refresh()
        release = dict(access="EV-0044", mfa="EV-0045", governance="EV-0046")
        user.act("AUD-205", "publish", **release, summary="SOC 2 access and governance sample.")
        user.act("RETURN-PBC-009", "review", decision="Raise a finding",
                 note="An overdue vulnerability is outstanding on FILE-02.")
        user.refresh(7)
        assert user.row("AUD-205")["status"] == "Draft"
        assert "Read-only SOC 2 pack" not in str(user.get("/api/sent"))
        user.act("AUD-205", "publish", **release, summary="SOC 2 evidence index · EX-PBC-009 remains open.")
        user.refresh(7)
        assert user.row("AUD-205")["status"] == "Released"
        assert "EV-0044, EV-0045, EV-0046" in str(user.get("/api/sent"))


if __name__ == "__main__":
    ownership()
    handover()
    invalid_signoff()
    challenge_during_verdict()
    isolation()
    assurance()
    final_review()
    print("PASS · incident isolation, rejected changes, evidence returns and delayed exceptions")
