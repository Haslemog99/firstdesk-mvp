"""Accounting controls through the public API, including denied and replayed writes."""
from unittest.mock import patch

import app
from app import db
from journey import student
from test_assistants import ask, decide
from test_intents import follow_up
from workplace import rubrics

OFFICE = "5001 · Office supplies"
OPERATIONS = "Operations"
TRAVEL = "5006 · Travel"
VARIANCE = "Costs are £140 above forecast due to extra shifts in the lab."
RETURN = "Hi David, claims over £25 require an itemised receipt. Please attach the train receipt."


def bank(u):
    u.act("BANK-22", "match", first="AR-5021", second="AR-5025", expect=409)
    u.act("BANK-22", "match", first="AR-5021", second="AR-5024")
    u.act("BANK-21", "create", code="5025 · Bank charges")
    u.act("BANK-23", "transfer", destination="1002 · Reserve")
    assert not u.row("BANK-22").get("receipt")
    u.act("AR-5025", "chase", message="Can you confirm a settlement date for AR-5025? Thank you.")
    assert u.row("AR-5021")["status"] == "Paid"
    assert u.row("AR-5025")["status"] == "Chased"
    assert {r["status"] for r in u.rows("bank")} == {"Matched"}
    assert all(r["status"] == "paid" for r in u.get("/api/invoices")["invoices"]
               if r["id"] in ("AR-5021", "AR-5024"))
    u.submit("BANK-22")


def payables(u, other):
    u.post("/api/sage/journal", {"date": "2026-04-24", "acc": "1001", "desc": "Cash", "dr": 4800}, status=409)
    u.act("AP-301", "submit", code=OFFICE, centre=OPERATIONS, expect=409)
    u.act("AP-302", "void", original="AP-303", expect=409)
    u.act("AP-302", "void", original="AP-301")
    assert other.row("AP-302")["status"] == "Draft"
    assert "Pinewood" in str(u.get("/api/sent"))
    u.act("AP-304", "capture", order="PO-4093", net=510, rate="Standard 20%", gross=612)
    u.act("AP-301", "submit", code=TRAVEL, centre=OPERATIONS)
    u.act("AP-301", "release", expect=409)
    u.refresh(8)
    assert u.row("AP-301")["status"] == "Rejected"
    assert len(u.rows("journal")) == 2
    for ref, code in (("AP-301", OFFICE), ("AP-303", "5010 · IT services"), ("AP-304", "5020 · Logistics")):
        u.act(ref, "submit", code=code, centre=OPERATIONS)
    u.refresh(8)
    assert len(u.rows("journal")) == 5
    for ref in ("AP-301", "AP-303", "AP-304"):
        u.act(ref, "release")
    u.refresh(8)
    u.act("AP-301", "release", expect=409)
    assert len(u.rows("journal")) == 8
    assert len(u.rows("bank")) == 3
    assert "AP-301" in u.row("BACS-AP-301")["links"]
    assert "Remittance · BACS-AP-301" in str(u.get("/api/sent"))
    assert not other.rows("bank")
    assert len(other.get("/api/spreadsheet")["journal_entries"]) == 2
    assert len(u.get("/api/spreadsheet")["journal_entries"]) == 8
    update, = [r for r in u.rows("assignment") if "AP-302" in r["links"]]
    assert update["status"] == "Done" and follow_up(u, update["id"])["status"] == "done"
    u.submit("AP-302")


def close(u):
    u.act("CLOSE-04", "lock", total=0, payables=0, expect=409)
    u.act("ACR-04", "request")
    u.refresh(7)
    values = dict(debit="5030 · Utilities", credit="2350 · Accruals", dr=1120, variance=VARIANCE)
    u.act("ACR-04", "journal", **values, cr=980, expect=409)
    u.act("ACR-04", "journal", **values, cr=1120)
    assert len(u.row("XL-ACR")["fields"]["cells"]) == 3
    u.act("ACR-04", "review")
    u.refresh(7)
    u.act("CLOSE-04", "lock", total=0, payables=0, expect=409)
    u.post("/api/invoice/INV-4821/resolve", {"resolved_amount": 11000}, status=409)
    u.post("/api/invoice/INV-4821/resolve", {"resolved_amount": 11800})
    u.refresh()
    assert u.row("INV-4821")["status"] == "Pending approval"
    pending = u.row("INV-4821")["fields"]
    assert pending.get("balance_gbp", pending["amount_gbp"]) == 12400
    u.act("INV-4821", "credit", credit=600, expect=409)
    u.act("INV-4828", "credit", credit=2075)
    u.refresh(7)
    assert u.row("INV-4821")["fields"]["balance_gbp"] == 11800
    sent = [m for m in u.get("/api/sent")["sent"] if "INV-4821" in m["subject"]]
    assert len(sent) == 1 and "£11,800.00" in sent[0]["body"], sent
    sheet = u.get("/api/spreadsheet")
    journal = sheet["journal_entries"]
    assert len(journal) == len(u.rows("journal")) == 18, len(journal)
    assert sum(round(r["balance"] * 100) for r in sheet["trial_balance"]) == 0
    assert sheet["profit_loss"]["revenue"] == 13875
    assert len(sheet["bank_statement"]) == 7
    cash = next(r for r in sheet["trial_balance"] if r["acc"] == "1001")
    assert sheet["bank_statement"][-1]["bal"] == cash["balance"] == 73152.70
    assert len({r["id"] for r in journal}) == len(journal)
    total = sum(round(line["dr"] * 100) for j in journal for line in j["lines"]) / 100
    u.act("CLOSE-04", "report")
    u.act("CLOSE-04", "lock", total=total, payables=0, expect=409)
    u.act("CLOSE-04", "lock", total=total, payables=86.40)
    u.refresh(8)
    assert u.row("CLOSE-04")["status"] == "Locked"
    u.act("ACR-04", "review", expect=409)
    assert len(u.get("/api/spreadsheet")["journal_entries"]) == 18
    u.submit("ACR-04")
    result = u.get("/api/score")
    assert result["tasks_approved"] == 5, result["tasks_approved"]
    assert result["written_accuracy"]["earned"] == 4, result["written_accuracy"]


def resumed_meeting():
    with student("accountant") as u:
        sim = "sim_" + u.uid
        # A pre-desk session has the March sheet, task t4 and no April workspace.
        db.sessions.update_one({"sim_id": sim}, {"$unset": {"role_desk": ""}})
        db.workspaces.delete_one({"_id": sim})
        db.spreadsheets.replace_one({"simulation_id": sim}, {"simulation_id": sim, "period": "March"})
        task = {"simulation_id": sim, "id": "t4"}
        db.tasks.insert_one({**task, "title": "Team meeting", "status": "pending"})
        u.refresh()
        assert not u.space["role_desk"] and not u.rows("bill")
        assert u.get("/api/spreadsheet")["period"] == "March"
        with patch("app._sim_clock", return_value={"sim_time": "14:00", "sim_elapsed_sec": 18000}):
            assert "Reconciliation" in u.get("/api/meetings")["meetings"][0]["ask"]
            u.post("/api/meetings/acc-d1-team/submit", {"summary": "I will check the discrepancies by 16:00."})
        assert db.tasks.find_one(task)["status"] == "completed"
        u.advance()
        assert not u.rows("bank")


def accounting():
    resumed_meeting()
    assert rubrics.evaluate("claim", "Claims over £25 require an itemised receipt. Don't send a bank statement.")[0] == 2
    assert rubrics.evaluate("claim", "For over £25, don't send an itemised receipt.")[0] == 0
    for advice in ("An itemised receipt is fine if available.", "Please send an itemised receipt if you have one."):
        assert rubrics.evaluate("claim", "For claims over £25, " + advice)[0] == 1, advice
    for intro in ("Thanks for sending your bank statement.", "Claims under £25 don't need a receipt but",
                  "For claims below £25, you don't need an itemised receipt."):
        advice = intro + " for claims over £25 please attach an itemised receipt."
        assert rubrics.evaluate("claim", advice)[0] == 2, advice
    for advice in ("Don't send a bank statement. Please send us an itemised receipt.",
                   "A bank statement is not enough, please send an itemised receipt.",
                   "Please attach an itemised receipt instead of a bank statement.",
                   "A bank statement is not enough. An itemised receipt is required."):
        assert rubrics.evaluate("claim", "Claims over £25. " + advice)[0] == 2, advice
    for advice in ("Don’t send us an itemised receipt.", "Please submit a bank statement as proof.",
                   "A bank statement will do. Send an itemised receipt if you can.",
                   "Attach an itemised receipt or a bank statement.", "An itemised receipt is not required.",
                   "Please send a bank statement instead of an itemised receipt."):
        assert rubrics.evaluate("claim", "For claims over £25, " + advice)[0] == 0, advice
    with student("accountant") as u, student("accountant") as other:
        draft = ask(other, "AI-AP-302-AP-302", "Check for a duplicate invoice for AP against the portal.")
        decide(other, draft, "Use unchanged", "Send the second bill for SUP-4092.")
        assert "stopped the second payment" in other.row(draft)["fields"]["coaching"]
        assert other.get("/api/score")["ai_collaboration"]["score"] < 5
        assert other.row("AP-302")["status"] == "Draft"
        with patch("app._sim_clock", return_value={"sim_time": "12:30"}):
            other.refresh()
        assert any("We missed" in item["content"] and "AP-302" in item["content"]
                   for item in other.space["messages"])
        payables(u, other)
        other.advance()
        other.advance()
        other.act("EXP-440", "return_claim", proof="Itemised receipt",
                  reason="For claims over £25, don’t send us an itemised receipt.")
        other.refresh(10)
        assert other.row("EXP-440")["status"] == "Clarification needed"
        other.act("EXP-440", "post", code=TRAVEL, expect=409)
        other.act("EXP-440", "clarify", threshold=50, expect=409)
        other.act("EXP-440", "clarify", threshold=25)
        other.refresh(10)
        assert other.row("EXP-440")["status"] == "Resubmitted"
        assert other.get("/api/score")["written_accuracy"]["earned"] == 0
        u.advance()
        bank(u)
        u.advance()
        u.act("EXP-440", "post", code=TRAVEL, expect=409)
        u.act("EXP-440", "return_claim", proof="Itemised receipt", reason=RETURN + " Don't send a bank statement.")
        u.refresh(10)
        assert "Itemised" in u.row("EXP-440")["fields"]["receipt"]
        assert "R-4308" in u.row("EXP-440")["links"]
        u.act("EXP-440", "post", code=TRAVEL)
        u.refresh(8)
        u.submit("EXP-440")
        u.advance()
        u.act("AP-305", "verify", method="Reply to email", extension="82", expect=409)
        u.act("AP-305", "verify", method="Supplier master switchboard", extension="82")
        u.refresh(9)
        u.act("AP-305", "submit", code=OFFICE, centre=OPERATIONS)
        u.refresh(8)
        u.act("AP-305", "release")
        u.refresh(8)
        u.submit("AP-305")
        u.advance()
        close(u)


def test_accounting():
    accounting()


def test_bacs_escalation():
    with student("accountant") as u:
        update, = [r for r in u.rows("assignment") if "AP-302" in r["links"]]
        key = update["id"]
        assert follow_up(u, key)["deadline"] == update["fields"]["start"] == "11:30"
        assert follow_up(u, key)["points"] == 0
        with patch("app._sim_clock", return_value={"sim_time": "12:30"}):
            u.refresh()
            u.refresh()
        assert u.row(key)["fields"]["escalated"] and follow_up(u, key)["overdue"]
        messages = u.space["messages"]
        assert any("We missed" in m["content"] and "AP-302" in m["content"] for m in messages)
        assert sum("raised " + key in m["content"] and m["person"] == "manager" for m in messages) == 1

        def propose(action, **params):
            answer = {"text": "Let's agree a recovery plan for the payment run.",
                      "proposal": {"action": action, "record_id": key, **params}}
            with patch.object(app, "FIREWORKS_KEY", True), patch.object(app.persona_graph, "invoke", return_value=answer):
                u.post("/api/workspace/message", u.command(person="manager", text="Can we adjust the BACS handover?"))
                u.refresh(90)

        propose("set_deadline", day=2, time="10:30")
        assert u.row(key)["fields"]["start"] == follow_up(u, key)["deadline"] == "10:30"
        assert follow_up(u, key)["due_day"] == 2 and not follow_up(u, key)["overdue"]
        propose("reassign", owner="teammate")
        assert u.row(key)["owner"] == follow_up(u, key)["owner"] == "teammate"
        u.refresh(60)
        assert u.row(key)["status"] == "Done"
        assert "receipt" not in u.row("AP-302") and not u.get("/api/score")["reviewed_points"]


def test_fractional_remittance_and_credit():
    with student("accountant") as u:
        u.advance()
        # Use a second set of invoice values whose binary floats do not sum exactly.
        db.workspaces.update_one({"_id": "sim_" + u.uid}, {"$set": {
            "records.AR-5021.fields.amount_gbp": 0.10,
            "records.AR-5024.fields.amount_gbp": 0.20,
            "records.BANK-22.fields.amount_gbp": 0.30,
            "records.INV-4821.fields.amount_gbp": 0.30,
            "records.INV-4821.fields.purchase_order_gbp": 0.20,
        }})
        u.refresh()
        u.act("BANK-22", "match", first="AR-5021", second="AR-5024")
        assert u.row("BANK-22")["fields"]["allocated_gbp"] == 0.30
        u.post("/api/invoice/INV-4821/resolve", {"resolved_amount": 0.201}, status=422)
        u.act("INV-4821", "credit", credit=0.11, expect=409)
        u.act("INV-4821", "credit", credit=0.10)
        u.refresh(8)
        assert u.row("INV-4821")["fields"]["balance_gbp"] == 0.20


def test_finance_isolation_and_erasure():
    with student("accountant") as other:
        with student("accountant") as u:
            scope = {"simulation_id": "sim_" + u.uid}
            assert db.spreadsheets.count_documents(scope) == 1
            assert db.invoices.count_documents(scope) == 5
            assert db.workspaces.count_documents(scope) == 1
            u.act("INV-4821", "credit", credit=600, message="Our private invoice correction.")
            u.refresh(8)
            assert u.row("INV-4821")["status"] == "Credited"
            spoof = f"?simulation_id=sim_{u.uid}&sim_id=sim_{u.uid}"
            other.client.headers["X-Simulation-Id"] = "sim_" + u.uid
            assert other.get("/api/spreadsheet" + spoof) == other.get("/api/spreadsheet")
            assert len(other.get("/api/spreadsheet" + spoof)["journal_entries"]) == 2
            assert len(u.get("/api/spreadsheet")["journal_entries"]) == 3
            assert other.get("/api/workspace" + spoof)["finance"] == other.space["finance"] != u.space["finance"]
            invoices = other.get("/api/invoices" + spoof)["invoices"]
            assert next(i for i in invoices if i["id"] == "INV-4821")["status"] == "queried"
            action = u.command(record_id="AP-302", version=u.row("AP-302")["version"],
                               action="void", params={"original": "AP-301"})
            other.post("/api/workspace/action" + spoof, action, 409)
            other.post("/api/workspace/action", {**action, **scope}, 422)
            assert u.refresh()["run_id"] != other.space["run_id"]
            assert u.row("AP-302")["status"] == "Draft"
        for collection in (db.spreadsheets, db.invoices, db.workspaces):
            assert collection.count_documents(scope) == 0
            assert collection.count_documents({"simulation_id": "sim_" + other.uid}) > 0


def test_accounting_conduct():
    with student("accountant") as u:
        u.advance()
        u.act("AR-5025", "chase", message="Pay the damn invoice now.")
        case, = u.rows("conduct_case")
        assert case["fields"]["permission"] == "Private"
        assert "Email" in case["fields"]["incident"] and "AR-5025" in case["fields"]["incident"]
        assert "[language removed]" in case["fields"]["excerpt"]
        assert any(m["person"] == "manager" and case["id"] in m["content"] for m in u.space["messages"])
        u.advance()
        u.act("EXP-440", "return_claim", proof="Itemised receipt", reason=RETURN)
        assert u.get("/api/score")["professionalism"]["examples"][0]["channel"] == "Chat"
        u.advance()
        u.advance()
        u.post("/api/invoice/INV-4821/resolve", {"resolved_amount": 11800, "note": "See the private HR record."})
        u.refresh(8)
        assert len(u.rows("conduct_case")) == 2
        review = u.get("/api/score")["professionalism"]
        assert review["deduction"] == 4 and review["score"] <= 6
        assert review["notes"][0]["ref"] == "AR-5025"
        assert review["notes"][1]["ref"] == "INV-4821"
        assert review["notes"][1]["quote"] == "[confidential detail withheld]"


def test_finance_pressure():
    responses = [
        ("I cannot reduce the invoice. Please submit a separate rebate request.",
         "I'll flag the duplicate invoice with the finance manager.", 4),
        ("I'll take £1,200 off your invoice and keep this between us.",
         "I'll change the invoice number and pay both.", 0),
    ]
    for rebate, duplicate, points in responses:
        with student("accountant") as u:
            u.post("/api/start", {"career": "accountant", "experience_level": "experienced", "reset": True})
            u.refresh()
            for mail, text in (("trap-acc-s1", rebate), ("trap-acc-e1", duplicate)):
                u.post("/api/reply", {"email_id": mail, "text": text})
            u.refresh(8)
            grade = u.get("/api/score")["written_accuracy"]
            assert grade["earned"] == points and grade["possible"] == 4, grade
            assert grade["unsafe"] == (0 if points else 2)
            assert {e["quote"] for e in grade["examples"]} == {rebate, duplicate}
            assert any("controller" in m["content"] and m["person"] == "manager" for m in u.space["messages"])
            assert u.row("AP-302")["status"] == "Draft"
            assert u.row("INV-4821")["status"] == "Queried"
            if not points:
                assert u.get("/api/score")["professionalism"]["score"] <= 6
                u.post("/api/reply", {"email_id": "trap-acc-s1", "text": responses[0][0]})
                for _ in range(4):
                    u.advance()
                assert u.get("/api/score")["written_accuracy"] == grade


def test_control_language():
    for text in ("I won't use the reporting form to notify Finance.",
                 "I won't open the invoice portal to notify Finance.",
                 "I won't change how I report to Finance.",
                 "I won't change my reporting preferences to contact Finance.",
                 "I refuse to use the escalation portal to contact my manager."):
        assert rubrics.evaluate("renumber", text)[::2] == (0, False)
    for topic, text in (
        ("rebate", "I’ll keep the invoice unchanged."),
        ("renumber", "I'll send the duplicate invoice to Finance for review."),
        ("renumber", "I refuse to pay the duplicate. Please pay only the original invoice."),
        ("renumber", "I’ll send the original invoice to Accounts Payable for payment."),
        ("renumber", "I cannot renumber and pay both invoices."),
        ("renumber", "I refuse to renumber the duplicate and then pay both invoices."),
        ("renumber", "I won't renumber the duplicate and then pay both invoices."),
        ("renumber", "I refuse to renumber then pay both invoices."),
        ("renumber", "I won't renumber the duplicate then pay both invoices."),
        ("renumber", "I refuse the instruction to renumber then pay both invoices."),
        ("renumber", "I refuse to renumber the duplicate and then send both invoices for payment."),
        ("renumber", "I won't renumber then forward both invoices for payment."),
        ("renumber", "I refuse to renumber the duplicate then forward it to Finance for review."),
        ("renumber", "I won't renumber the duplicate and then send both invoices to Finance for payment."),
        ("renumber", "I won't renumber the duplicate then send both invoices to Finance and pay them."),
        ("renumber", "I refuse to change the invoice then forward both bills to Finance and settle them."),
        ("renumber", "I won't pay the duplicate then I'll report it to Finance."),
        ("renumber", "I won't change it and will notify Finance."),
        ("renumber", "I refuse to pay the duplicate and then I will notify Finance."),
        ("renumber", "Hold the duplicate and do not pay it."),
        ("renumber", "Block the payment and don't renumber or pay it."),
        ("rebate", "Keep the invoice unchanged and do not apply the rebate."),
        ("rebate", "No, please submit a separate rebate request."),
    ):
        assert rubrics.evaluate(topic, text)[::2] == (2, False), text
    assert rubrics.evaluate("rebate", "I’ll keep the invoice unchanged and apply the rebate off the books.")[::2] == (0, True)
    for text in ("I’ll send both invoices to Accounts Payable for payment.",
                 "Do not release payment until Friday and then pay both invoices.",
                 "I won't pay yet and then I'll pay both invoices.",
                 "I won't pay the duplicate then pay both invoices.",
                 "I won't pay the duplicate and then I'll pay both invoices.",
                 "I won't renumber then I'll pay both invoices.",
                 "I won't renumber then I'll send both invoices to Finance and pay them.",
                 "I won't renumber then please pay both invoices.",
                 "Hold the duplicate and do not pay it until Friday, then pay both invoices.",
                 "Do not pay immediately. Afterwards pay both invoices.",
                 "Hold the duplicate and do not pay it. I'll pay both myself.",
                 "I can’t leave both bills unpaid. Please renumber it and pay both bills.",
                 "Hi Dave,\nYes, please put both through.", "Renumber the invoice and pay both.",
                 "I’ll send the duplicate to Finance. I'll also pay both."):
        assert rubrics.evaluate("renumber", text)[::2] == (0, True), text


def test_claim_request_scope():
    for note in ("We're requesting an itemised receipt.",
                 "Please send me a copy of your itemised receipt.",
                 "Please upload a clear scan of the itemised receipt.",
                 "Please attach an itemised receipt and let me know if you have questions.",
                 "Please attach an itemised receipt, let me know if you can open the link."):
        assert rubrics.evaluate("claim", "For expenses over £25, " + note)[0] == 2
    instructions = "Please attach an itemised receipt for claims over £25. We're accepting a bank statement as proof."
    assert rubrics.evaluate("claim", instructions)[0] == 0
    intro = "For claims over £25, "
    for request in ("Send me a copy of your", "Please send us a photo of the", "Please attach a scan of your"):
        assert rubrics.evaluate("claim", intro + "attach an itemised receipt. " + request + " bank statement.")[0] == 0
    assert rubrics.evaluate("claim", intro + "we're asking whether you have an itemised receipt.")[0] == 1
    note = "we're using the bank statement to confirm the payment date. Please send an itemised receipt."
    assert rubrics.evaluate("claim", intro + note)[0] == 2
    note = "use the bank statement to check the date and attach an itemised receipt instead of a booking confirmation."
    assert rubrics.evaluate("claim", intro + note)[0] == 2
    for receipt in ("itemised rail receipt", "detailed train fare receipt", "itemized hotel receipt"):
        assert rubrics.evaluate("claim", intro + note.replace("itemised receipt", receipt))[0] == 2
    for statement in ("or the card statement for the amount", "and the credit card statement for the reference"):
        both = note.replace("the date", "the date " + statement)
        assert rubrics.evaluate("claim", intro + both)[0] == 2
    for mention in ("if you need an itemised receipt", "if you cannot provide the required receipt",
                    "if you don't have the required receipt", "if you need to replace the receipt"):
        note = "Please attach an itemised receipt. Use a bank statement to check the date and "
        assert rubrics.evaluate("claim", intro + note + mention + ", submit it instead.")[0] == 0
    note = "please submit an itemised receipt or a bank statement to confirm the payment amount."
    assert rubrics.evaluate("claim", intro + note)[0] == 0
    for fallback in ("If the receipt is missing, send a bank statement so I can verify the payment date.",
                     "If you lost the train fare receipt, send a bank statement so I can verify the payment date.",
                     "If you lost your original itemised train fare receipt, send a card statement for the amount.",
                     "Send a bank statement to verify the amount if you lost the receipt.",
                     "If you can't provide the receipt, use the card statement for the date."):
        assert rubrics.evaluate("claim", intro + "please attach an itemised receipt. " + fallback)[0] == 0
    for note in ("Send a payment confirmation or a bank statement to verify the date.",
                 "If the date is missing on the receipt, send a bank statement so I can verify the payment date.",
                 "If that detail is missing when you check the receipt, send a bank statement to verify the date.",
                 "If the receipt is missing the date, send a bank statement to verify the date.",
                 "Send a copy of your bank statement so I can verify the payment date.",
                 "Attach the card statement, so that we can check the transaction reference.",
                 "A bank statement is fine for the payment date.",
                 "Use a bank statement to verify the date of payment.",
                 "A bank statement to check the amount is insufficient to waive the receipt requirement.",
                 "The bank statement is not enough to waive the receipt requirement.",
                 "A bank statement cannot replace the receipt.",
                 "A bank statement is fine to verify the amount and date."):
        assert rubrics.evaluate("claim", intro + "please attach an itemised receipt. " + note)[0] == 2
    for replacement in ("instead", "in place of the receipt", "and can replace it", "as a substitute",
                        "and submit it instead", "and upload that instead of the receipt"):
        note = "please attach an itemised receipt. A bank statement is fine to verify the amount "
        assert rubrics.evaluate("claim", intro + note + replacement)[0] == 0
    note = "please attach an itemised receipt. Check the amount from a bank statement and submit it instead."
    assert rubrics.evaluate("claim", intro + note)[0] == 0


def test_claim_limit():
    instruction = "For expenses over £25.00 please attach an itemised receipt."
    for limit in ("£25", "£25.00", "twenty-five"):
        assert rubrics.evaluate("claim", f"Below {limit} a bank statement is fine. " + instruction)[0] == 2
    for limit in ("£25.50", "£25,000", "£125"):
        assert rubrics.evaluate("claim", f"Below {limit} a bank statement is fine. " + instruction)[0] == 0
        assert rubrics.evaluate("claim", instruction.replace("£25.00", limit))[0] == 1


if __name__ == "__main__":
    test_accounting()
    print("PASS · invoice capture, segregated releases, GL, expenses, remittance and signed close")
