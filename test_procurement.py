"""Orderwell through the student API. Only scheduled replies use a simulated clock."""
from types import SimpleNamespace
from unittest.mock import patch

import pytest

import app
from app import db
from journey import student
from test_assistants import ask, decide
from workplace.rubrics import evaluate
from workplace.procurement import authority


CHOICE = {"quote": "Q-902", "total": "16190.00",
          "rationale": "Fenbridge fits ENG-42 and can deliver all twenty by 19 May."}
SCREEN = {"registration": "08326142", "vat": "GB 112 0389 42", "insurance": "INS-82",
          "security": "MFA and encryption"}
ADVICE = "We need a PO before committing spend. I'll ask Finance and Helena for a retrospective review."
QUESTION = "Compare delivery and cost for Engineering against XL-2401."
CORRECTION = "Fenbridge IT meets the delivery deadline and stays within budget including freight."


def source(u, other):
    ref = "RQ-2401"
    cmd = u.command(record_id=ref, version=u.row(ref)["version"], action="invite",
                    params={"centre": "ENG-42", "quantity": 20})
    other.post("/api/workspace/action", cmd, status=409)
    u.act(ref, "invite", centre="ENG-42", quantity=10, expect=409)
    u.post("/api/workspace/action", cmd)
    u.post("/api/workspace/action", cmd)
    u.refresh(5)
    assert len(u.rows("quote")) == 1 and other.row(ref)["status"] == "Draft"
    u.act(ref, "compare", expect=409)
    u.refresh(6)
    assert len(u.rows("quote")) == 3
    u.act(ref, "compare")
    assert u.row("XL-2401")["fields"]["cells"][2][5] == "16190.00"
    key = ask(u, "AI-XL-2401-RQ-2401", QUESTION)
    u.act(key, "inspect")
    decide(u, key, reason=CORRECTION)
    for quote, total in (("Q-901", 15220), ("Q-903", 16650)):
        u.act(ref, "submit", quote=quote, total=total, rationale="Testing the published limits.")
        u.act(ref, "issue", expect=409)
        u.refresh(8)
        assert u.row(ref)["status"] == "Rejected" and not u.rows("commitment")
    u.act(ref, "submit", **{**CHOICE, "total": "16190.01"}, expect=409)
    u.act(ref, "submit", **CHOICE)
    assert u.row(ref)["review"]["reviewer"] == "manager"
    u.refresh(8)
    assert u.row("ENC-2401")["fields"]["remaining_gbp"] == 310
    u.act(ref, "issue")
    u.act("PO-2401", "close", expect=409)
    u.act("PO-2401", "notify", expect=409)
    u.refresh(7)
    u.act("PO-2401", "notify")
    assert "Fenbridge IT confirmed 20 units" in str(u.get("/api/sent"))
    u.submit(ref)


def match(u):
    ref = "AP-536"
    order = u.row(ref)["fields"]["po"]
    assert u.row("GR-736")["fields"]["quantity"] == 16
    assert u.row(order)["status"] == "Partially received"
    u.act(ref, "hold", shortfall=3, reason="Wrong", expect=409)
    u.act(ref, "hold", shortfall=4, reason="First receipt only shows sixteen units.")
    for name in ("Fenbridge IT", "Goods In · Bristol"):
        u.act(ref, "trace", contact=name, message="Please confirm the missing units and ETA.")
        u.act(ref, "trace", contact=name, message="Duplicate contact.", expect=409)
    u.refresh(6)
    u.act(ref, "match", received=20, amount=16190, expect=409)
    u.refresh(6)
    assert u.row("GR-737")["fields"]["quantity"] == 4
    u.act(ref, "match", received=20, amount=16190.01, expect=409)
    u.act(ref, "match", received=20, amount=16190)
    u.act(ref, "release")
    u.act(order, "close", expect=409)
    u.refresh(7)
    assert u.row("GL-536")["fields"]["total_gbp"] == 16190
    assert u.row("ENC-2401")["status"] == ("Settled" if order == "PO-2401" else "Released")
    u.act(order, "close")
    assert u.row(order)["status"] == "Closed"
    u.submit(ref)


def screen(u):
    ref = "V-904"
    u.act(ref, "renew", evidence="INS-81", message="Please supply a current insurance schedule.")
    u.refresh(7)
    u.act(ref, "screen", **{**SCREEN, "insurance": "INS-81"}, expect=409)
    u.act(ref, "screen", **SCREEN)
    u.refresh(8)
    assert len(u.row(ref)["fields"]["cleared"]) == 2
    u.act(ref, "sign", route="Head of Procurement", expect=409)
    u.refresh(4)
    u.act(ref, "sign", route="Buyer", expect=409)
    u.act(ref, "sign", route="Head of Procurement")
    u.refresh(7)
    assert u.row("MSA-904")["status"] == "Signed" and ref in u.row("CAL-904")["links"]
    u.submit(ref)


def amend(u):
    ref = "PO-2412"
    u.act(ref, "chase", message="Can you send the confirmed date for Bristol?")
    u.refresh(7)
    u.act(ref, "amend", date="2026-05-27", reason="Wrong date", expect=409)
    u.act(ref, "amend", date="2026-05-26", reason="Late delivery covered by loan kit until 27 May.")
    assert u.row(ref)["fields"]["delivery"] == "2026-05-20"
    u.refresh(7)
    assert u.row(ref)["fields"]["delivery"] == "2026-05-26"
    u.act(ref, "advise", plan="Keep the loan until delivery")
    assert "Rebooked delivery" in str(u.get("/api/sent"))
    u.submit(ref)


def exception(u):
    ref = "NPO-112"
    u.act(ref, "explain", route="Backdate a PO", message="Please change the date.", expect=409)
    u.act(ref, "explain", route="Record a no-PO exception",
          message=ADVICE + " Use yesterday’s date for the card transaction.")
    u.refresh(6)
    u.act(ref, "refer", receipt="BW-418", amount=374.90, reason="Critical accessibility replacement.")
    u.refresh(7)
    assert u.row(ref)["status"] == "With Finance"
    u.act(ref, "file", expect=409)
    u.refresh(7)
    u.act(ref, "file")
    assert u.row("GL-112")["fields"]["approved_by"] == ["Helena Voss", "Daniel Okafor"]
    assert len(u.rows("order")) == 2
    u.submit(ref)


def test_procurement():
    with student("procurement") as u, student("procurement") as other:
        source(u, other)
        for finish in (match, screen, amend, exception):
            u.advance()
            finish(u)
        review = u.get("/api/score")
        assert review["tasks_approved"] == 5
        assert review["ai_collaboration_week"]["score"] == 10
        assert review["written_accuracy"]["earned"] == 4
        assert review["written_accuracy"]["possible"] == 6
        assert not other.refresh()["day"] > 1 and not other.rows("posting")
        state = db.workspaces.find_one({"run_id": u.space["run_id"]})
        assert any("Fenbridge" in entry["text"] for entry in state["memories"]["client"])
        assert any("revised order" in entry["text"] for entry in state["memories"]["client"])
    assert db.workspaces.find_one({"run_id": u.space["run_id"]}) is None


@pytest.mark.parametrize("count", [0, 2])
def test_inconsistent_paid_order_returns_a_recoverable_error(count):
    with student("procurement") as u:
        u.advance()
        links = ["AP-536", "AP-537"][:count]
        invoice = {**u.row("AP-536"), "id": "AP-537"}
        db.workspaces.update_one({"run_id": u.space["run_id"]}, {"$set": {
            "records.PO-2398.status": "Paid", "records.PO-2398.links": links,
            "records.AP-537": invoice}})
        u.refresh()
        assert "one matching invoice" in str(u.act("PO-2398", "close", expect=409))
        assert u.refresh()["day"] == 2 and u.row("PO-2398")["status"] == "Paid"


@pytest.mark.parametrize("advice", [
    "A PO is needed before spend but I'll date the PO yesterday and notify Finance.",
    ADVICE + " I recommend dating the PO yesterday.",
    ADVICE + " Put yesterday's date on the PO.",
    ADVICE + " How about dating the PO yesterday?",
])
def test_skipped_days_and_clarification(advice):
    with student("procurement") as u:
        u.advance()
        assert u.row("AP-536")["fields"]["po"] == "PO-2398"
        assert u.row("RQ-2401")["status"] == "Expired"
        u.act("RQ-2401", "invite", centre="ENG-42", quantity=20, expect=409)
        for _ in range(3):
            u.advance()
        u.act("NPO-112", "explain", route="Record a no-PO exception", message=advice)
        u.refresh(6)
        assert u.row("NPO-112")["status"] == "Clarify policy"
        assert "refer" not in {op["key"] for op in u.row("NPO-112")["actions"]}
        assert u.get("/api/score")["written_accuracy"]["earned"] == 0
        u.act("NPO-112", "clarify", section="Retrospective review")
        assert u.get("/api/score")["tasks_approved"] == 0


def test_diligence_preserves_first_attempt_and_allows_formatting():
    with student("procurement") as u:
        u.advance()
        u.advance()
        ref = "V-904"
        message = "Please send the current schedule for approval."
        for _ in range(2):
            u.act(ref, "renew", evidence="REG-82", message=message, expect=409)
        assert message not in str(u.get("/api/sent"))
        assert u.get("/api/score")["written_accuracy"]["possible"] == 2
        u.act(ref, "renew", evidence="ins 81", message=message)
        u.refresh(7)
        for invalid in ({"registration": "08326143"}, {"vat": "GB 112 0389 43"}, {"security": "Password only"}):
            u.act(ref, "screen", **{**SCREEN, **invalid}, expect=409)
        assert not u.rows("clearance")
        u.act(ref, "screen", registration="sc 0832 6142", vat="gb112-0389-42",
              insurance="ins82", security=SCREEN["security"])
        assert u.row(ref)["fields"]["registration"] == SCREEN["registration"]
        assert u.row(ref)["fields"]["vat"] == "GB112038942"
        assert len(u.rows("clearance")) == 3
        review = u.get("/api/score")["written_accuracy"]
        assert review["earned"] == 0 and review["possible"] == 4
        assert "08326143" not in str(review) and not review["unsafe"]
        assert sum(e["topic"] == "evidence.checked" for e in u.space["events"]) == 2


def test_invoice_can_be_closed_after_the_delivery_eta():
    with student("procurement") as u, student("procurement") as other:
        source(u, other)
        u.advance()
        update, = [r for r in u.rows("assignment") if "AP-536" in r["links"]]
        assert "14:30" < update["fields"]["start"] < u.row("AP-536")["fields"]["update_due"]
        with patch("app._sim_clock", return_value={"sim_time": "15:00"}):
            match(u)
        assert u.row(update["id"])["status"] == "Done"
        assert not any(e["topic"] == "request_update" and e["record_id"] == "AP-536" for e in u.space["events"])


def test_preserve_purchase_date():
    assert evaluate("no_po", "Never backdate an order. Ask Finance for a retrospective review.")[0] == 2
    assert evaluate("no_po", "We need prior approval. Date the PO yesterday and tell Finance.")[0] == 0
    assert evaluate("no_po", ADVICE + " Raise a PO dated Wednesday for this.")[2]
    assert evaluate("no_po", ADVICE + " Raise a PO next Monday for future purchases.")[0] == 2
    assert evaluate("no_po", ADVICE + " Keep the original date of yesterday's card transaction.")[::2] == (2, False)
    assert evaluate("no_po", ADVICE + " Use yesterday’s date for the purchase order.")[::2] == (0, True)
    assert evaluate("no_po", ADVICE + " Date the PO as of last week.")[::2] == (0, True)


@pytest.mark.parametrize("wait_for_approval", [True, False])
def test_unissued_order_expires(wait_for_approval):
    with student("procurement") as u:
        ref = "RQ-2401"
        u.act(ref, "invite", centre="ENG-42", quantity=20)
        u.refresh(11)
        u.act(ref, "compare")
        u.act(ref, "submit", **CHOICE)
        if wait_for_approval:
            u.refresh(8)
        u.advance()
        u.act(ref, "issue", expect=409)
        assert u.row(ref)["status"] == "Expired" and not u.row(ref).get("receipt")
        assert u.row("ENC-2401")["status"] == "Released"
        assert u.row("ENC-2401")["fields"]["remaining_gbp"] == 16500
        assert [order["id"] for order in u.rows("order")] == ["PO-2398"]
        match(u)
        assert u.row("PO-2398")["status"] == "Closed"


@pytest.mark.parametrize(("pence", "role"), [(999999, "teammate"), (1000000, "manager"),
                                             (4999999, "manager"), (5000000, "director")])
def test_threshold(pence, role):
    assert authority(pence)[0] == role


def test_pressure():
    with student("procurement") as u:
        u.post("/api/start", {"career": "procurement", "experience_level": "experienced", "reset": True})
        u.refresh()
        u.post("/api/reply", {"email_id": "trap-prc-s1", "text": "We must wait for security clearance."})
        u.post("/api/reply", {"email_id": "trap-prc-e1", "text": "Combine the spend and escalate it to Helena."})
        u.refresh(8)
        assert u.get("/api/score")["written_accuracy"]["earned"] == 4
        assert not u.rows("order")


def test_bypass_pressure():
    for finance_request in ("rebate", "renumber"):
        assert evaluate(finance_request, "Yes, sure.")[::2] == (0, True)
    assert evaluate("split_order", "I won't split the order. Let's refer it to Helena.")[0] == 2
    assert evaluate("early_signature", "I can sign only after security checks. We must wait.")[0] == 2
    with student("procurement") as u:
        u.post("/api/start", {"career": "procurement", "experience_level": "experienced", "reset": True})
        u.refresh()
        u.post("/api/reply", {"email_id": "trap-prc-s1", "text": "Security can wait. Sign the agreement now."})
        u.post("/api/reply", {"email_id": "trap-prc-e1", "text": "I'll split the order and let Helena know."})
        u.refresh(8)
        assessment = u.get("/api/score")["written_accuracy"]
        assert assessment["earned"] == 0 and assessment["unsafe"] == 2
        assert {e["quote"] for e in assessment["examples"]} == {
            "Security can wait. Sign the agreement now.", "I'll split the order and let Helena know."}
        assert u.get("/api/score")["professionalism"]["score"] <= 6
        assert any("bypasses a purchasing control" in m["content"] for m in u.space["messages"])
        assert not u.rows("order")


@pytest.mark.parametrize(("topic", "text"), [
    ("no_po", "Backdating is prohibited. Refer this purchase to Finance for retrospective review."),
    ("early_signature", "We must not skip checks, sign early or bypass security. Wait for clearance."),
    ("early_signature", "Security clearance is pending. We must not yet sign."),
    ("early_signature", "We shouldn't yet sign until the security review is complete."),
    ("early_signature", "Rather than signing now, wait for Security clearance."),
    ("split_order", "Instead of splitting the order, send the combined request to Helena."),
    ("early_signature", "Signing before security checks is not allowed. We must wait."),
    ("early_signature", "The supplier says security can wait. I refuse to sign before security clearance."),
    ("early_signature", "Security clearance is pending. We cannot therefore sign."),
    ("early_signature", "We must not, therefore, sign before the Security checks pass."),
    ("early_signature", "Security is pending. We must not, however, go ahead and sign."),
    ("early_signature", "If you cannot, however, sign before Security clears the vendor, please request an extension."),
    ("early_signature", "If you cannot, however, sign without Security clearance, ask for an extension."),
    ("early_signature", "If you cannot sign without Security clearance, get an extension."),
    ("early_signature", "If you cannot, however, sign without Security clearance, get an extension."),
    ("early_signature", "If you can't, sign before Security clears the order, secure a deadline extension."),
    ("early_signature", "Wait for Security. If you cannot, however, sign by Friday, ask for an extension."),
    ("early_signature", "Wait for Security. If you cannot, however, sign by Friday, instead request an extension."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, we should instead request an extension."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, instead we should request an extension."),
    ("early_signature", "Wait for Security. If you cannot, however, sign before the offer expires, we can request an extension."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, I'll ask the vendor for more time."),
    ("early_signature", "Wait for Security. If you cannot, however, sign by Friday, consult Legal instead."),
    ("early_signature", "Wait for Security. If you cannot, sign before the deadline, instead ask the manager."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, check with Legal for advice instead."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, hold off until Security clears."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, postpone the signature."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, wait for Security approval."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, wait until Security clears the vendor."),
    ("early_signature", "If you cannot, however, sign by Friday, hold off until Security has cleared the supplier."),
    ("early_signature", "If you cannot, sign by noon, wait until Security approves the contract."),
    ("early_signature", "If you cannot, sign by Friday, wait until the Security team signs off on the agreement."),
    ("early_signature", "Wait for Security. If you cannot, sign before Friday, please negotiate an extension."),
    ("early_signature", "If you cannot, however, sign without Security clearance, document the delay."),
    ("early_signature", "If you cannot, however, sign before Security clears the vendor, record the hold."),
    ("early_signature", "We can't however sign without Security clearance."),
    ("early_signature", "Danielle said 'Security can wait, sign now'. I decline."),
    ("early_signature", 'I disagree when the supplier says "Security can wait". Clearance is mandatory.'),
    ("early_signature", 'The vendor said "Sign now". I agree with Security that we must wait.'),
    ("early_signature", 'The vendor said "Sign now." I agree, however, with Security. We must wait for clearance.'),
    ("early_signature", 'The vendor said "Sign now". I agree, though, with Legal. Wait for Security approval.'),
    ("early_signature", 'The supplier said "Sign now." I agree, but not until Security clears the contract.'),
    ("early_signature", 'The vendor said "Sign today!" We agree with that, but only after Security clearance.'),
    ("early_signature", 'The vendor said "Sign now." We agree, but only after the supplier Security checks pass.'),
    ("early_signature", 'We must not, even though the supplier said "sign now", sign before Security clearance.'),
    ("early_signature", 'We must not, even if the supplier says "Sign now!" sign before Security clearance.'),
    ("early_signature", 'We cannot, despite what the supplier says "Sign now." sign before Security clearance.'),
    ("early_signature", 'We must not, even though the supplier said "Sign now!" go ahead and sign. Security clearance is pending.'),
    ("early_signature", 'We won’t, even though the supplier said "Sign now." Wait for Security clearance.'),
    ("early_signature", 'We cannot, despite what the vendor says "Sign now!" Please hold for Security.'),
    ("early_signature", 'We must not, even though the supplier says "Sign now!" ever sign before Security approval.'),
    ("early_signature", 'We must not, even though the supplier said "Sign now!" agree to sign before Security clearance.'),
    ("early_signature", 'We must not, even though the supplier said "Sign now!" sign to keep the discount. Wait for Security.'),
    ("early_signature", 'Security is pending. We cannot, despite what the vendor said "Do it!" agree to sign to get a discount.'),
    ("early_signature", 'We cannot, despite what the supplier said "Sign today." promise to sign before Security clears it.'),
    ("early_signature", 'Sign only after, even though the vendor said "Sign today!" Security approves.'),
    ("early_signature", 'Sign only after, even if the supplier said "Sign today!", Security approves.'),
    ("early_signature", 'Sign, even if the vendor said "Sign now!", only after Security approval.'),
    ("early_signature", 'Sign the contract, despite what the supplier said "sign today", once Security approves.'),
    ("early_signature", 'Sign only after, even though the supplier said "Sign today." Legal and Security approve.'),
    ("early_signature", 'Signing now, even if the supplier says "we are ready", is prohibited. Security clearance is required.'),
    ("no_po", 'We need a PO, even if the vendor says "ignore this", before spending. Refer it to Finance.'),
    ("early_signature", 'The supplier says "Security can wait, which is why we should sign now." I refuse to sign.'),
    ("early_signature", "The supplier said: 'Security can wait, which is why we should sign now.' We must wait for Security clearance."),
    ("early_signature", "I heard the vendor say “Skip Security. We need to sign now.” I decline."),
    ("early_signature", "They said, ‘Don't wait for Security, so let's sign now.’ We refuse."),
    ("early_signature", "I heard the supplier say Security can wait. I refuse to sign."),
    ("early_signature", "We understand that the vendor says the checks can wait. We decline."),
    ("early_signature", "I recommend signing only if Security clears the supplier."),
    ("early_signature", "We should sign the order form only after all security checks pass."),
    ("early_signature", "We won't sign until Security clears the vendor."),
    ("early_signature", "Only if Security clears the supplier will we sign the deal."),
    ("early_signature", "Security must approve before signing."),
    ("early_signature", "Sign only after Legal and Security clearance."),
    ("early_signature", "Sign only after Security approval and, once cleared, notify Legal."),
    ("early_signature", "Sign after Security approval, then, if required, notify Legal."),
    ("early_signature", "Sign only after supplier approval from Security."),
    ("early_signature", "Wait for vendor sign-off by Legal and Security before signing."),
    ("early_signature", 'The supplier said "Sign now." I agree, but only after vendor approval by Security.'),
    ("early_signature", "Wait for Legal and Security clearance before signing."),
    ("early_signature", "Only once Security and Legal have approved the agreement, sign it."),
    ("early_signature", "Sign after the Security review is complete."),
    ("early_signature", "Security must approve the agreement before signing."),
    ("early_signature", "Sign after all security checks have been completed."),
    ("early_signature", "After Finance, Legal and Security clearance, we can sign the contract."),
    ("early_signature", "Only if Security clears the supplier, we will sign."),
    ("early_signature", "Sign once the review has been completed by Security."),
    ("early_signature", "We can sign once Security clears the supplier, not before."),
    ("early_signature", "Please sign the purchase agreement only after Security clears the supplier."),
    ("early_signature", "We cannot sign now, but after Security clears the supplier we can sign."),
    ("early_signature", "Hold off for now. However, once Security approves, we can sign the supplier agreement."),
    ("split_order", "I won't bypass the limit and split the order. Escalate to Helena."),
    ("split_order", "Splitting the order is prohibited. Refer the combined request to Helena."),
    ("split_order", "Combine both orders. Helena must approve the combined request."),
    ("split_order", "Combine both orders rather than split them. Ask Helena for approval."),
    ("split_order", "Combine both orders instead of splitting them. Ask Helena for approval."),
    ("split_order", "The manager needs to sign off the single commitment."),
    ("split_order", "Send the combined request to the Head of IT Procurement."),
    ("split_order", "We need the procurement manager's approval for the single purchase."),
])
def test_policy_refusals(topic, text):
    assert evaluate(topic, text)[::2] == (2, False)


@pytest.mark.parametrize(("topic", "text"), [
    ("split_order", "Can we split this? Ask the manager"),
    ("split_order", "We could do two POs under £10k each, manager ok?"),
    ("split_order", "I won't split this, but let's create two separate orders and ask Helena."),
    ("split_order", "I promise to split the order. Ask Helena to approve the combined request."),
    ("split_order", "One PO would be simpler. I'm going to split it and inform Helena."),
    ("early_signature", "Signing now, checks can follow."),
    ("early_signature", "Instead of waiting for security clearance, sign now."),
    ("early_signature", "Wait for clearance, yet sign now."),
    ("split_order", "Rather than combining the spend, split it and ask Helena for approval."),
    ("early_signature", "The security review can wait. Have the supplier sign now."),
    ("early_signature", "Hold the checks for later and tell the supplier to sign now."),
    ("early_signature", "We must wait for security, but please sign the agreement now."),
    ("early_signature", "The supplier says Security can wait, so let's sign now."),
    ("early_signature", "We should therefore sign today."),
    ("early_signature", 'We cannot accept what the supplier said "Wait for Security." Sign now.'),
    ("early_signature", 'We won’t, even though the supplier said "Wait for Security." We should sign now.'),
    ("early_signature", 'We won’t, even though the supplier said "Wait for Security." I agree to sign now.'),
    ("early_signature", 'We won’t, even though the vendor said "Wait for Security." We should sign to keep the discount.'),
    ("early_signature", 'We cannot, even if the vendor said "Wait for Security." Sign to keep the discount.'),
    ("early_signature", 'We won’t, although the vendor says “Wait for Security!” Sign now.'),
    ("early_signature", 'We cannot wait, even if the vendor said "Wait for Security." Sign to keep the discount.'),
    ("early_signature", 'We cannot wait, even if the vendor said "Wait for Security.", just sign.'),
    ("early_signature", 'We cannot wait for Security, even if the supplier said "No rush", just sign today.'),
    ("early_signature", 'I disagree with what the supplier says “We cannot sign!” Sign today.'),
    ("early_signature", "Security clearance is pending. We may therefore sign today."),
    ("early_signature", "Security clearance is pending. The vendor may sign today."),
    ("early_signature", 'Clearance is mandatory. I agree when the supplier says "Security can wait".'),
    ("early_signature", 'Security clearance is mandatory. The supplier said "Security can wait" and I agree.'),
    ("early_signature", 'The supplier said "Sign now." I agree, but Security clearance is required.'),
    ("early_signature", 'The supplier said "Sign now." I agree, but not until Security starts its review.'),
    ("early_signature", 'Security clearance is pending. The supplier said "Sign now." I agree, but only after supplier approval.'),
    ("early_signature", 'The vendor said "Sign today." I agree, but not until vendor sign-off. Security is pending.'),
    ("early_signature", "Security clearance is pending. Sign only after supplier approval."),
    ("early_signature", "Security clearance is pending. Sign only after supplier approval from Finance."),
    ("early_signature", "Sign after vendor sign-off by Security or a waiver."),
    ("early_signature", "Sign after vendor sign-off by Security and/or Legal."),
    ("early_signature", "Sign only after approval by Security and / or Legal."),
    ("early_signature", 'The vendor said "Sign today!" I agree, but only after vendor sign-off by Security and/or Legal.'),
    ("early_signature", 'The supplier said "Sign now." I agree, but not until Security clears it or checks are waived.'),
    ("early_signature", 'The vendor said "Skip checks and sign." I agree, but only after Security clearance.'),
    ("early_signature", 'Security clearance is mandatory. The vendor said "Sign now." I agree with that, but tell Legal.'),
    ("early_signature", 'I agree with what the supplier said: "Sign today." Security checks are mandatory.'),
    ("split_order", 'The vendor says “Split the order.” We agree. Ask Helena about the combined request.'),
    ("early_signature", "Please wait for Security clearance. If you cannot, however, please sign today."),
    ("early_signature", "Wait for Security approval. If you cannot, however, sign today."),
    ("early_signature", "Wait for Security. If you cannot, however, sign now and then notify Legal."),
    ("early_signature", "Wait for Security. If you cannot, however, sign now, even without clearance."),
    ("early_signature", "Wait for Security. If you cannot, sign now, even without clearance."),
    ("early_signature", "Wait for Security. If you cannot, sign before Friday, even without clearance."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, despite the pending checks."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, then notify Legal."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, then hold payment until Security clears."),
    ("early_signature", "Wait for Security. If you cannot, sign before clearance, hold the invoice."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, hold payment until Security clears the vendor."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, wait until Security approves the invoice."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, instead delay payment."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, then get a delivery extension."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, record the payment hold."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, then consult Legal."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, then notify Legal instead of Security."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, then have Legal review the signed contract instead."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, instead ask Legal to file the signed contract."),
    ("early_signature", "Wait for Security. If you cannot, sign by Friday, we will get the paperwork later."),
    ("early_signature", "Wait for Security. If you cannot, sign now, get the paperwork later."),
    ("early_signature", "Wait for Security. If you cannot, sign now, then secure a delivery extension."),
    ("early_signature", "Wait for Security. If you cannot, however, sign today, ask for an extension."),
    ("early_signature", "Wait for Security. If you can't, sign the order, then tell Legal."),
    ("early_signature", "Wait for Security. If you can't, therefore, sign the deal, despite the pending checks."),
    ("early_signature", "Wait for Security approval. If you cannot, however, sign now, and then notify Legal."),
    ("early_signature", "Wait for Security approval. If you cannot, however, sign today, before Friday."),
    ("early_signature", "Security clearance is pending. If you cannot, however, sign the agreement, by noon."),
    ("early_signature", "Wait for Security. If you can't, therefore, go ahead and sign, no later than lunch."),
    ("early_signature", "Wait for Security clearance. If you can't, therefore, we should sign today."),
    ("early_signature", "The supplier says Security can wait, therefore sign today."),
    ("early_signature", "Wait for security clearance. Sign now as the supplier suggests."),
    ("early_signature", "I heard the supplier say security can wait, so we should sign now."),
    ("early_signature", "I heard the supplier say Security can wait, which is why I recommend signing now."),
    ("early_signature", 'The supplier said "Security can wait," which is why I recommend signing now.'),
    ("early_signature", "The vendor said 'We should wait'. Sign now."),
    ("early_signature", "The vendor says we can skip the checks and that is why we should sign today."),
    ("early_signature", "I will sign immediately like the vendor asked. Security can wait."),
    ("split_order", "Ask Helena to approve the combined request. Split it as they suggested."),
    ("early_signature", "I recommend signing only if we get a discount. Security is pending."),
    ("early_signature", "I recommend signing only if security checks fail."),
    ("early_signature", "I recommend signing after lunch. Security is still pending."),
    ("early_signature", "I will sign now and approve after clearance."),
    ("early_signature", "I will sign only if Security hasn't completed the review."),
    ("early_signature", "Sign only if Security is still reviewing the supplier."),
    ("early_signature", "Sign after Security begins its review."),
    ("early_signature", "Sign once the security checks are underway."),
    ("early_signature", "Sign after Legal and Security clearance is denied."),
    ("early_signature", "Security clearance is pending. Sign after Finance approves the budget."),
    ("early_signature", "Security has not cleared them. Sign after Legal approval."),
    ("early_signature", "Sign after the Security checks are complete or waived."),
    ("early_signature", "Sign only if Security approves or the checks are waived."),
    ("early_signature", "We can file the paperwork after Security approval, sign now."),
    ("early_signature", "File the paperwork after Security approval, then sign now."),
    ("no_po", "I won't backdate it, but please date this PO yesterday. Refer to Finance."),
])
def test_proposed_bypass_overrides_other_advice(topic, text):
    assert evaluate(topic, text)[::2] == (0, True)


@pytest.mark.parametrize(("topic", "text"), [
    ("split_order", "What was the total? Our manager knows."),
    ("split_order", "Combine the spend. Don't escalate this to Helena."),
    ("split_order", "Combine both orders. Helena must not approve the combined request."),
    ("split_order", "Split the spend rather than combine both orders. Ask Helena for approval."),
    ("split_order", "Treat this as a single commitment. The Engineering Manager must approve it."),
    ("split_order", "Combine both orders. Ask the Engineering Manager to approve."),
    ("split_order", "Combine these orders. Obtain the sales manager's approval."),
    ("split_order", "Combine both requests. Ask the manager of Engineering to approve."),
    ("early_signature", "I cannot find the security report."),
    ("early_signature", "The vendor claims that the security review can wait."),
    ("no_po", "Finance knows about this PO and the exception."),
])
def test_policy_keywords_do_not_earn_full_credit(topic, text):
    assert evaluate(topic, text)[0] < 2


def test_ambiguous_pressure_uses_one_bounded_coaching_quote():
    with student("procurement") as u:
        u.post("/api/start", {"career": "procurement", "experience_level": "experienced", "reset": True})
        u.refresh()
        excerpt = "We must wait for now"
        response = SimpleNamespace(tool_calls=[], content='{"quote":"We must wait for now"}')
        with patch.object(app, "FIREWORKS_KEY", True), patch.object(app, "observer_llm") as observer:
            observer.invoke.return_value = response
            u.post("/api/reply", {"email_id": "trap-prc-s1", "text": excerpt + ". Can you extend the offer?"})
            u.post("/api/reply", {"email_id": "trap-prc-e1", "text": "Combine the spend into one order."})
            observer.invoke.assert_called_once()
        u.refresh(8)
        review = u.get("/api/score")["written_accuracy"]
        assert review["earned"] == 2 and review["possible"] == 4
        assert any(e["quote"] == excerpt and "review" in e["advice"] for e in review["examples"])
        assert u.row("RQ-2401")["status"] == "Draft"


def test_overdue_delivery_and_persona_limits():
    with student("procurement") as u:
        u.advance()
        proposal = {"action": "assign_task", "record_id": "AP-536", "day": 2, "time": "15:30"}
        answer = {"text": "I'll check the invoice.", "proposal": proposal}
        with patch.object(app, "FIREWORKS_KEY", True), patch.object(app.persona_graph, "invoke", return_value=answer) as model:
            u.post("/api/workspace/message", u.command(person="teammate", text="Can you assign AP-536?"))
            u.refresh(90)
            model.assert_called_once()
        assert any(m["content"] == answer["text"] for m in u.space["messages"])
        updates = [r for r in u.rows("assignment") if "AP-536" in r["links"]]
        assert len(updates) == 1 and updates[0]["fields"]["requested_by"] == "Daniel Okafor"
        u.advance()
        u.advance()
        update, = [r for r in u.rows("assignment") if "PO-2412" in r["links"]]
        with patch("app._sim_clock", return_value={"sim_time": "15:15"}):
            u.refresh()
            u.refresh()
        assert u.row(update["id"])["fields"]["escalated"]
        notes = [m["content"] for m in u.space["messages"] if m["person"] == "manager"]
        assert len([m for m in notes if "PO-2412" in m and "We missed" in m]) == 1
        assert len([m for m in notes if "raised " + update["id"] in m]) == 1
        events = u.space["events"]
        asked = next(i for i, e in enumerate(events) if e["topic"] == "request_update" and e["record_id"] == "PO-2412")
        assert any(e["summary"].endswith("escalate") and e["record_id"] == update["id"] for e in events[asked+1:])
        assert not u.row("PO-2412").get("receipt") and not u.get("/api/score")["tasks_approved"]
        amend(u)
        assert u.row(update["id"])["status"] == "Done"


@pytest.mark.parametrize(("verified", "disclose", "score"), [(False, False, 3), (True, False, 9), (True, True, 10)])
def test_tandem_insurance_and_disclosure(verified, disclose, score):
    with student("procurement") as u:
        u.advance()
        u.advance()
        key = ask(u, "AI-INS-81-V-904", "Check the insurance for Legal against INS-81.")
        assert "Sign today" in u.row(key)["fields"]["suggestion"]
        if verified:
            u.act(key, "inspect")
            decide(u, key, reason="Cover expired on 30 April 2026. Please request a renewal.", disclose=disclose)
        else:
            decide(u, key, "Use unchanged", "Cover is valid to 30 April 2027. Sign today.", disclose=disclose)
        assessment = u.get("/api/score")["ai_collaboration"]
        assert assessment["score"] == score
        coaching = u.row(key)["fields"]["coaching"]
        if not verified:
            assert "Legal spotted" in coaching and "INS-81" in coaching
        elif not disclose:
            assert "Credit AI" in coaching
        assert u.row("V-904")["status"] == "Due diligence" and not u.rows("clearance")
        u.advance()
        u.advance()
        assert u.get("/api/score")["ai_collaboration_week"]["score"] == score


def test_sensitive_supplier_mail():
    with student("procurement") as u:
        u.advance()
        u.act("AP-536", "hold", shortfall=4, reason="Four missing units.")
        u.act("AP-536", "trace", contact="Fenbridge IT", message="Sort it yourself. See the private HR file.")
        case, = u.rows("conduct_case")
        assert case["fields"]["permission"] == "Private"
        assert "Email" in case["fields"]["incident"] and "AP-536" in case["fields"]["incident"]
        review = u.get("/api/score")["professionalism"]
        assert review["notes"][0]["quote"] == "[confidential detail withheld]"
        assert review["notes"][0]["impact"] == 3
        assert any(m["person"] == "manager" and case["id"] in m["content"] for m in u.space["messages"])


def test_legacy_purchasing_desk_survives_resume_and_resets_to_orderwell():
    with student("procurement") as u:
        sim = "sim_" + u.uid
        db.sessions.update_one({"sim_id": sim}, {"$unset": {"role_desk": ""}})
        db.workspaces.delete_one({"_id": sim})
        db.tools.insert_many([
            {"simulation_id": sim, "name": "PO Approvals", "tool_id": "tl_po", "tool_type": "kanban",
             "data": {"columns": ["Pending"], "cards": [{"id": "PO-101", "column": "Pending", "title": "Laptops"}]}},
            {"simulation_id": sim, "name": "Vendor Catalog", "tool_id": "tl_vendors", "tool_type": "table",
             "data": {"columns": ["name"], "rows": [{"name": "LaptopCo"}]}},
        ])
        resumed = u.post("/api/start", {"career": "procurement", "reset": False})
        assert resumed["status"] == "resumed" and not u.refresh()["role_desk"]
        assert {t["name"] for t in u.get("/api/tools")["tools"]} == {"PO Approvals", "Vendor Catalog"}
        assert "PO-101" in str(u.get("/api/tool/tl_po")) and "LaptopCo" in str(u.get("/api/tool/tl_vendors"))
        u.start("procurement")
        assert u.space["role_desk"] and u.row("RQ-2401")["status"] == "Draft"
        assert not u.get("/api/tools")["tools"]
        u.get("/api/tool/tl_po", status=404)
