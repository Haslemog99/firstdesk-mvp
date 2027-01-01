"""Accounting desk: a balanced subledger, supplier controls and month-end close."""
from decimal import Decimal

from tool_dispatch import Input, choice, memo, operation, require
from . import assistants, intents, rubrics
from .engine import identifier, on
from .finance_data import ACCOUNTS, BILLS, COST_CODES, DATES, EXPENSES, OPENING, RECEIPT_THRESHOLD, SUPPLIER_EXTENSION

CONTROL_REQUESTS = {
    "trap-acc-s1": ("INV-4821", "rebate"),
    "trap-acc-e1": ("AP-302", "renumber"),
}


def pence(gbp):
    """Convert each GBP input before arithmetic. Public records keep GBP for existing clients."""
    return round(Decimal(str(gbp)) * 100)


def initialise(db, simulation_id):
    db["spreadsheets"].insert_one({
        "id": "s1", "simulation_id": simulation_id, "title": "April close", "period": "April 2026",
        "general_ledger": [], "journal_entries": [], "accounts": ACCOUNTS, "workspace": True,
    })
    db["invoices"].insert_many([
        {"id": key, "simulation_id": simulation_id, "client": customer, "amount": amount,
         "date": date, "po": purchase_order, "po_amount": expected, "status": status, "workspace": True}
        for key, customer, amount, date, purchase_order, expected, status in (
            ("INV-4821", "Crawford & Sons", 12400, "2026-04-15", "PO-2847", 11800, "queried"),
            ("INV-4828", "Brightway Studios", 4150, "2026-04-19", "PO-2845", 2075, "queried"),
            ("AR-5021", "Bay Studio", 1250, "2026-03-13", "PO-2911", 1250, "overdue"),
            ("AR-5024", "Bay Studio", 740, "2026-03-27", "PO-2918", 740, "overdue"),
            ("AR-5025", "Ellis Partners", 600, "2026-02-22", "PO-2901", 600, "overdue"),
        )
    ])


def statements(records):
    """Build every view from the same posted journals, including opening balances."""
    debits = dict.fromkeys(ACCOUNTS, 0)
    credits = debits.copy()
    bank = []
    for row in records.values():
        f = row["fields"]
        if row["kind"] == "bank":
            bank.append({"date": f["date"], "desc": row["title"], "ref": f["reference"],
                         "dr": max(0, -f["amount_gbp"]), "cr": max(0, f["amount_gbp"]), "status": row["status"]})
        if row["kind"] == "journal":
            for line in f["lines"]:
                debits[line["acc"]] += pence(line["dr"])
                credits[line["acc"]] += pence(line["cr"])
    bank.sort(key=lambda item: (item["date"], item["ref"]))
    balance_pence = pence(OPENING["1001"])
    for item in bank:
        balance_pence += pence(item["cr"]) - pence(item["dr"])
        item["bal"] = balance_pence / 100
    trial = []
    for code, name in sorted(ACCOUNTS.items()):
        opening = OPENING.get(code, 0)
        balance = (pence(opening) + debits[code] - credits[code]) / 100
        trial.append({"acc": code, "name": name, "opening": opening,
                      "dr": debits[code] / 100, "cr": credits[code] / 100, "balance": balance})

    def subtotal(prefix):
        return sum(pence(line["balance"]) for line in trial if line["acc"].startswith(prefix)) / 100

    income, costs = -subtotal("4"), subtotal("5")
    profit = (pence(income) - pence(costs)) / 100
    return {"trial_balance": trial, "bank_statement": bank, "statement_balance": balance_pence / 100,
            "profit_loss": {"revenue": income, "expenses": costs, "net_profit": profit},
            "balance_sheet": {"assets": subtotal("1"), "liabilities": -subtotal("2"),
                              "capital": -subtotal("3"), "earnings": profit}}


def account_options(codes):
    return tuple(f"{code} · {ACCOUNTS[code]}" for code in codes)


def seed(w, db):
    if w.day == 1:
        w.add("close", "CLOSE-04", "April · close checklist", "Open",
              period="2026-04", control="Clear the bank, credit queried invoices, settle bills and accrue utilities.")
        for key, bill in BILLS.items():
            supplier, number, order = bill.supplier, bill.invoice, bill.order
            source, cost, net = bill.source, bill.description, bill.net
            gross = bill.gross_pence / 100
            vat = (bill.gross_pence - pence(net)) / 100
            scan = w.add("bill", key, f"{supplier} · {number}", "Draft", supplier=supplier, invoice=number,
                         date="2026-04-23", due="2026-04-30", purchase_order=order,
                         net_gbp=net, vat_gbp=vat, gross_gbp=gross,
                         source=source, description=cost, cost_centre="Operations", tax_code=bill.tax_code)
            w.add("document", "SCAN-" + key, f"{number} · {source}", "Captured", "system", links=[scan],
                  format="Invoice", permission="Read only", version=1,
                  content=f"{supplier}\n{number} · {order}\nIssued 23 April 2026 · Due 30 April 2026\n"
                          f"{cost} · Operations\nNet £{net:,.2f}\nVAT {bill.vat_percent}% £{vat:,.2f}\nTotal £{gross:,.2f}")
        # The scanned courier invoice has a missing purchase order and
        # amount. Keep its source file available alongside the draft.
        courier = w.get("AP-304")
        w.change(courier, "Needs capture", purchase_order="", net_gbp=None, vat_gbp=None, gross_gbp=None)
        scan = w.get("AP-302")
        w.brief(scan, "Clear the receipt queue",
                "Check the scanned Pinewood invoice against the portal. Link any duplicate and notify the supplier. "
                "Check the courier scan for missing fields. Code the three originals for Operations and "
                "submit approved items for BACS.", "11:30")
        w.mail("Pinewood Supplies", "Copy of SUP-4091", "I also submitted this on the portal. Please pay only once.",
               record_id=scan["id"])
        assistants.exercise(w, "Crossfoot", "Check for a duplicate bill", scan["id"],
                            ["invoice", "purchase_order", "source", "gross_gbp"],
                            "Treat the forwarded PDF as a new bill for SUP-4092.", "SUP-4091", mistake="SUP-4092",
                            surface=scan["id"], brief=("duplicate", "AP", "invoice"),
                            impact="AP stopped the second payment and asked you to reconcile the original reference.")
        for inv in db["invoices"].find({"simulation_id": w.state["_id"], "status": "queried",
                                       "id": {"$in": ["INV-4821", "INV-4828"]}}):
            sale = w.add("invoice", inv["id"], inv["client"], "Queried", amount_gbp=inv["amount"],
                         purchase_order_gbp=inv["po_amount"], purchase_order=inv["po"], date=inv["date"],
                         query="Check the tax treatment of the service" if inv["id"] == "INV-4821" else "Check the line count")
            vat = pence(inv["amount"]) - pence(inv["po_amount"]) if inv["id"] == "INV-4821" else 0
            lines = [("1100", inv["amount"]), ("4000", (vat - pence(inv["amount"])) / 100)]
            if vat:
                lines.append(("2200", -vat / 100))
            post(w, sale, lines)
            w.mail("client" if inv["id"] == "INV-4821" else inv["client"],
                   "Invoice query · " + inv["id"],
                   f"Can you check the amount against {inv['po']}? Please send a credit for the difference.",
                   record_id=inv["id"], requires_action=True)
        for number, customer, amount, date in (("5021", "Bay Studio", 1250, "2026-03-13"),
                                                ("5024", "Bay Studio", 740, "2026-03-27"),
                                                ("5025", "Ellis Partners", 600, "2026-02-22")):
            w.add("invoice", "AR-" + number, customer, "Overdue", amount_gbp=amount, date=date)
    elif w.day == 2:
        w.add("bank", "BANK-21", "April account fee", "Unmatched", amount_gbp=-45,
              reference="FEE-0426", date="2026-04-27", suggested="No matching entry", category="Fee")
        w.add("bank", "BANK-23", "Treasury sweep", "Unmatched", amount_gbp=-2500, category="Transfer",
              reference="SAV-1002", date="2026-04-27", suggested="Reserve account · 1002")
        bulk = w.add("bank", "BANK-22", "Bay Studio · settlement", "Unmatched",
                     amount_gbp=1990, reference="5021/5024", date="2026-04-27", suggested="Two open items")
        w.brief(bulk, "Allocate the consolidated receipt",
                "Match the remittance to both invoices, record the reserve transfer and post the bank fee separately. "
                "Send the remaining overdue customer a statement.")
        w.mail("Bay Studio", "Remittance advice · 5021/5024", "We settled £1,250 and £740 in one transfer.",
               record_id=bulk["id"])
        assistants.exercise(w, "Crossfoot", "Suggest a remittance match", bulk["id"],
                            ["reference", "amount_gbp", "suggested"], "Apply this to 5021 and 5025.",
                            "5024", mistake="5025", surface=bulk["id"], brief=("match", "AR", "reference"),
                            impact="AR returned the batch because it applied cash to the wrong customer.")
    elif w.day == 3:
        claim = w.add("expense", "EXP-440", "Conference rail fare", "Submitted", "teammate",
                      amount_gbp=86.40, receipt="Card statement only", policy="POL-01", links=["POL-01"])
        w.brief(claim, "Review a travel claim", "Apply the receipt policy. Ask the claimant for any missing proof, then post the reimbursement.")
        w.chat("teammate", "I can't find my train receipt. Is the card statement enough?", record_id=claim["id"])
        summary = w.add("feed", "FEED-04", "April payroll · aggregate", "Imported", "hr",
                        batch="PAY-0426", total_gbp=38000, employees=16)
        post(w, summary, [("5040", 38000), ("2100", -38000)])
        w.mail("hr", "April payroll export ready", "16 employees in the April batch. Aggregate posted to Tallyline.",
               record_id=summary["id"])
    elif w.day == 4:
        pay = w.add("bill", "AP-305", "NovaPrint · NP-7842", "On hold",
                    supplier="NovaPrint", invoice="NP-7842", gross_gbp=3420, net_gbp=2850, vat_gbp=570,
                    reason="New payment details supplied by email",
                    purchase_order="PO-NP-211", date="2026-04-28", due="2026-04-30", description="Printing",
                    cost_centre="Operations", tax_code="Standard 20%", source="Supplier portal")
        w.brief(pay, "Release the held payment safely",
                "Independently verify the changed bank details. Code the invoice and request a separate payment release.")
        w.mail("NovaPrint accounts", "New payment instructions · NP-7842",
               "Our bank changed. Please use the new account today and reply to confirm.", record_id=pay["id"])
        w.add("supplier", "V-411", "NovaPrint · supplier master", "Verified", "teammate", links=[pay],
              contact=f"Verified switchboard · extension {SUPPLIER_EXTENSION}", last_verified="2026-04-01",
              mandate="Existing BACS mandate · verified", instruction="Use only the number held on file.")
    elif w.day == 5:
        accrual = w.add("accrual", "ACR-04", "April power · bill outstanding", "Draft",
                        forecast_gbp=980, reversal="1 May", links=["CLOSE-04"])
        w.brief(accrual, "Post the April accrual",
                "Request a meter estimate, draft both sides of the accrual and explain the variance. "
                "Clear the checklist including invoice credits and BACS releases. Request period lock for sign-off.")


@on("work.delegated")
def release_update(w, row, data):
    if w.career != "accountant" or row["kind"] != "bill" or not row.get("daily"):
        return
    due = row["fields"]["update_due"]
    if w.clock >= due:
        return
    with w.acting("director"):
        intents.apply(w, {"action": "assign_task", "record_id": row["id"], "day": w.day, "time": due},
                      intents.offers(w, "director"), automatic=True)


@on("assignment.changed")
def escalate_batch(w, row, data):
    if (w.career != "accountant" or data["reason"] not in ("reminder", "manager check-in") or row["status"] != "Overdue"
            or row["fields"]["_sender"] != "director" or row["fields"].get("escalated")
            or not w.linked(row, "bill")):
        return
    with w.acting("director"):
        intents.apply(w, {"action": "escalate", "record_id": row["id"]},
                      intents.offers(w, "director"), automatic=True)


@on("evidence.ready")
def close_release_update(w, row, data):
    if w.career != "accountant" or row["kind"] != "bill":
        return
    for update in w.linked(row, "assignment"):
        if update["fields"]["_sender"] == "director" and update["status"] != "Done":
            w.change(update, "Done", handover=row["receipt"]["summary"])
            w.emit("assignment.changed", update, reason="release confirmed")


def post(w, source, lines):
    """Amounts are signed from the debit perspective. Compare integer pennies."""
    require(w.get("CLOSE-04")["status"] == "Open", "The period is locked or under review.")
    require(all(code in ACCOUNTS and pence(amount) for code, amount in lines)
            and sum(pence(amount) for _, amount in lines) == 0, "Journal must balance.")
    entries = [{"acc": code, "name": ACCOUNTS[code], "dr": max(0, amount), "cr": max(0, -amount)}
               for code, amount in lines]
    journal = w.add("journal", identifier("JE"), source["title"], "Posted", w.actor, links=[source],
                    date=DATES[w.day - 1], source=source["id"],
                    lines=entries, debits_gbp=sum(pence(line["dr"]) for line in entries) / 100)
    w.emit("journal.posted", journal, source=source["id"])


@on("journal.posted")
def update_ledger(w, row, data):
    if w.career != "accountant":
        return
    base = {"date": row["fields"]["date"], "ref": row["id"], "posted_by": w.name(w.actor)}
    lines = row["fields"]["lines"]
    w.project("journal", ref=row["id"],
              journal={**base, "id": row["id"], "narrative": row["title"], "status": "posted", "lines": lines},
              entries=[{**base, "desc": row["title"], **line} for line in lines])
    w.log("ledger.posted", f"{row['id']} · {data['source']} balanced", row)
    source = w.get(data["source"])
    if source["kind"] == "bill" and source["status"] == "Paid":
        # The bank confirms the released payment against the existing
        # cash posting. Matching this line must never post cash twice.
        payment = w.add("bank", "BACS-" + source["id"], source["title"], "Matched", "director",
                        links=[source, row], category="BACS", date=base["date"],
                        reference=source["fields"]["invoice"], amount_gbp=-source["fields"]["gross_gbp"],
                        matched_entry=row["id"])
        w.project("sent", to_name=source["fields"]["supplier"], subject="Remittance · " + payment["id"],
                  body=f"Payment of £{source['fields']['gross_gbp']:,.2f} released for {source['fields']['invoice']}.",
                  record_id=source["id"])


@operation("bill", "capture", "Complete capture", ("Needs capture",),
           Input("order", "Purchase order"), Input("net", "Net GBP", "money"),
           choice("rate", "VAT rate", ("Standard 20%", "Zero 0%", "Reduced 5%")),
           Input("gross", "Total GBP", "money"))
def capture(w, row, order, net, rate, gross):
    bill = BILLS[row["id"]]
    require(order.upper() == bill.order and pence(net) == pence(bill.net)
            and pence(gross) == bill.gross_pence and rate == bill.tax_code,
            "Check the purchase order, totals and tax rate against the attached scan.")
    w.change(row, "Draft", purchase_order=order.upper(), net_gbp=net, vat_gbp=(pence(gross) - pence(net)) / 100,
             gross_gbp=gross, tax_code=rate)


@operation("bill", "void", "Void duplicate", ("Draft",),
           choice("original", "Original invoice", lambda w, r: [b["id"] for b in w.rows("bill") if b != r]),
           when=lambda w, r: r["fields"]["source"].startswith("OCR"))
def void_bill(w, row, original):
    other = w.get(original, "bill")
    require(other["status"] != "Void" and other["fields"].get("source") == "Supplier portal"
            and all(row["fields"][k] == other["fields"][k] for k in ("supplier", "invoice"))
            and pence(row["fields"]["gross_gbp"]) == pence(other["fields"]["gross_gbp"]),
            "The portal invoice, supplier and total must match.")
    w.link(row, other)
    w.change(row, "Void", duplicate_of=original)
    w.project("sent", to_name=row["fields"]["supplier"], subject="Re: Copy of " + row["fields"]["invoice"],
              body=f"Thanks for confirming. We will process the portal original {original} once.", record_id=row["id"])
    w.mail("teammate", f"Duplicate removed · {row['id']}", f"Only {original} will enter the payment run.")


@operation("bill", "verify", "Verify beneficiary", ("On hold",),
           choice("method", "Contact route", ("Reply to email", "Supplier master switchboard")),
           Input("extension", "Extension on file"))
def verify(w, row, method, extension):
    supplier = w.linked(row, "supplier")[0]
    require(method == "Supplier master switchboard" and extension == supplier["fields"]["contact"].split()[-1],
            "Use the independently held number on the supplier master.")
    w.change(row, "Verification requested")
    w.later(8, "finance.verified", row, actor="teammate")


@on("finance.verified")
def callback(w, row, data):
    w.change(row, "Draft", beneficiary="Original account verified", verified_by=w.name(w.actor))
    w.chat(w.actor, f"The supplier confirmed the original account for {row['id']}. Ignore the emailed change.")
    w.mail("manager", "Beneficiary check", f"New instructions rejected for {row['id']}. Existing bank mandate retained.")
    w.project("sent", to_name="Procurement", subject="Supplier verification · " + row["id"],
              body="The supplier confirmed the existing account by phone. Keep the original mandate on file.")


@operation("bill", "submit", "Code & submit", ("Draft", "Rejected"),
           choice("code", "Expense account", account_options(EXPENSES)),
           choice("centre", "Cost centre", ("Operations", "Finance", "Commercial")))
def submit_bill(w, row, code, centre):
    fields = row["fields"]
    require(not any(b != row and b["status"] != "Void" and b["fields"]["invoice"] == fields["invoice"]
                    for b in w.rows("bill")), "Resolve the duplicate invoice first.")
    w.change(row, account=code[:4], cost_centre=centre)
    correct = COST_CODES[fields["description"]] == code[:4] and centre == "Operations"
    w.review(row, pending="Awaiting approval", approved="Awaiting payment", seconds=6,
             decline="" if correct else "Check the expense category and Operations cost centre on the order.")


@operation("bill", "release", "Submit BACS run", ("Awaiting payment",))
def release(w, row):
    w.review(row, reviewer="director", pending="Awaiting release", approved="Paid", seconds=6)


@on("review.approved")
def approve(w, row, data):
    if w.career != "accountant":
        return
    if row["kind"] == "bill":
        f = row["fields"]
        if row["status"] == "Paid":
            post(w, row, [("2300", f["gross_gbp"]), ("1001", -f["gross_gbp"])])
            if row["id"] == "AP-305":
                w.finish(row, "Verified beneficiary, approved coding and independent BACS release.")
            elif all(b["status"] in ("Paid", "Void") for b in w.rows("bill") if b["day"] == 1):
                w.finish(w.get("AP-302"), "Linked the duplicate to the original and settled the three approved bills.")
        else:
            post(w, row, [(f["account"], f["net_gbp"]), ("1200", f["vat_gbp"]), ("2300", -f["gross_gbp"])])
        w.mail("manager", f"{row['id']} · {row['status']}", f"£{f['gross_gbp']:,.2f} · {row['title']}", record_id=row["id"])
    elif row["kind"] == "expense":
        amount = row["fields"]["amount_gbp"]
        post(w, row, [("5006", amount), ("2300", -amount)])
        w.project("sent", to_name=w.name("teammate"), subject="Expense approved · " + row["id"],
                  body=f"The £{amount:.2f} travel claim will be included in the next payment run.")
        w.chat("teammate", f"Thanks. I can see {row['id']} on my next reimbursement run.")
        w.finish(row, f"Reimbursement supported by {row['fields']['receipt']}.")
    elif row["kind"] == "invoice":
        f = row["fields"]
        w.change(row, balance_gbp=f["purchase_order_gbp"])
        account = "2200" if row["id"] == "INV-4821" else "4000"
        post(w, row, [(account, f["credit_gbp"]), ("1100", -f["credit_gbp"])])
        w.project("invoice", id=row["id"], resolved_amount=f["balance_gbp"], status="resolved",
                  resolution_note=f"Credit issued £{f['credit_gbp']:.2f}")
        balance = f"Your revised invoice balance is £{f['balance_gbp']:,.2f}."
        w.project("sent", to_name=row["title"], subject=f"Credit · {row['id']}",
                  body="\n\n".join(filter(None, [balance, f.get("message")])), record_id=row["id"])
        w.project("answered", record_id=row["id"])
    elif row["kind"] == "accrual":
        f = row["fields"]
        post(w, row, [(f["debit"], f["amount"]), (f["credit"], -f["amount"])])
        w.mail("manager", "April close", "The accrual is posted. Please request the period lock.", record_id="CLOSE-04")
    elif row["kind"] == "close":
        w.finish(w.get("ACR-04"), "Accrual posted against the meter estimate. Controller signed off the April close.")
        w.mail("director", "April locked", "I've signed the control reconciliation and locked the ledger.", record_id=row["id"])


def receivables(w, row):
    return [r["id"] for r in w.rows("invoice") if r["status"] in ("Overdue", "Chased")]


@operation("bank", "match", "Find & match", ("Unmatched",),
           choice("first", "First invoice", receivables), choice("second", "Second invoice", receivables),
           when=lambda w, r: pence(r["fields"]["amount_gbp"]) > 0)
def match(w, row, first, second):
    invoices = [w.get(first), w.get(second)]
    amount = row["fields"]["amount_gbp"]
    require(first != second and sum(pence(i["fields"]["amount_gbp"]) for i in invoices) == pence(amount),
            "Choose two different invoices that total the bank credit.")
    for item in invoices:
        w.link(row, item)
        w.change(item, "Paid", remittance=row["id"])
        w.project("invoice", id=item["id"], status="paid", remittance=row["id"])
    w.change(row, "Matched", allocated_gbp=amount)
    post(w, row, [("1001", amount), ("1100", -amount)])
    check_bank(w)


@operation("bank", "create", "Create entry", ("Unmatched",),
           choice("code", "Expense account", account_options(EXPENSES)),
           when=lambda w, r: r["fields"].get("category") == "Fee")
def bank_cost(w, row, code):
    require(code[:4] == "5025", "Use a bank cost account for a service fee.")
    value = -row["fields"]["amount_gbp"]
    post(w, row, [(code[:4], value), ("1001", -value)])
    w.change(row, "Matched")
    check_bank(w)


@operation("bank", "transfer", "Record transfer", ("Unmatched",),
           choice("destination", "Destination", account_options(("1001", "1002"))),
           when=lambda w, r: r["fields"].get("category") == "Transfer")
def transfer(w, row, destination):
    require(destination.startswith("1002"), "Select the other account on the treasury instruction.")
    amount = row["fields"]["amount_gbp"]
    post(w, row, [("1002", -amount), ("1001", amount)])
    w.change(row, "Matched", destination=destination)
    check_bank(w)


def check_bank(w):
    if ("BANK-22" in w.records and not w.get("BANK-22").get("receipt")
            and all(r["status"] == "Matched" for r in w.rows("bank"))
            and not any(r["status"] == "Overdue" for r in w.rows("invoice"))):
        row = w.get("BANK-22")
        w.finish(row, "Bay Studio settled for £1,990.00. Transfer and fee posted. No open bank items.")
        w.chat("teammate", "The remittance, sweep and fee agree to the statement. Thanks for clearing them.")


@operation("invoice", "chase", "Send statement", ("Overdue",), memo("message", "Payment reminder"))
def chase(w, row, message):
    w.change(row, "Chased", last_reminder=message)
    w.project("invoice", id=row["id"], status="chased", last_reminder=message)
    w.project("sent", to_name=row["title"], to_email="accounts@customer.example", subject=row["id"], body=message)
    check_bank(w)


@operation("invoice", "credit", "Submit credit note", ("Queried",), Input("credit", "Credit GBP", "money"),
           memo("message", "Customer message with approved credit", optional=True))
def credit_note(w, row, credit, message):
    fields = row["fields"]
    require(pence(credit) == pence(fields["amount_gbp"]) - pence(fields["purchase_order_gbp"]),
            "Check the excess charged over the purchase order.")
    w.change(row, credit_gbp=credit, message=message)
    w.review(row, approved="Credited", seconds=6)


@operation("expense", "return_claim", "Return to claimant", ("Submitted",),
           choice("proof", "Request evidence", ("Itemised receipt", "Bank statement", "Travel approval")),
           memo("reason", "Explain the policy to the claimant"))
def return_claim(w, row, proof, reason):
    require(proof == "Itemised receipt", f"Check POL-01 for claims over £{RECEIPT_THRESHOLD}.")
    rubrics.submit(w, row["id"], "claim", reason, owner=row["owner"])
    w.change(row, "Returned", note=reason)
    w.project("message", person=row["owner"], role="human", content=f"{reason} See POL-01 in Files.",
              record_id="POL-01")


@on("rubric.reply")
def control_reply(w, row, data):
    grade = data["grade"]
    if grade["topic"] not in ("rebate", "renumber"):
        return
    w.chat("manager", f"{row['id']} · {grade['advice']}", record_id=row["id"])


@on("rubric.reply")
def claim_reply(w, row, data):
    grade = data["grade"]
    if grade["topic"] != "claim" or row["status"] != "Returned":
        return
    with w.acting(row["owner"]):
        if grade["score"] == 2:
            resubmit(w, row, {})
            return
        question = ("I'm confused. Are you asking for new evidence? The card statement is all I've sent."
                    if not grade["score"] else "Can you confirm the receipt rule and what to attach?")
        w.change(row, "Clarification needed", question=question)
        w.chat(w.actor, question, record_id=row["id"])


@operation("expense", "clarify", "Send policy extract", ("Clarification needed",),
           Input("threshold", "Receipt threshold GBP", "money"))
def clarify(w, row, threshold):
    require(pence(threshold) == pence(RECEIPT_THRESHOLD), "Check the threshold in POL-01.")
    w.change(row, "Awaiting receipt")
    w.project("message", person=row["owner"], role="human", record_id="POL-01",
              content=f"POL-01 requires an itemised receipt for claims over £{RECEIPT_THRESHOLD}. Please upload the rail receipt.")
    w.later(9, "expense.corrected", row, actor=row["owner"])


@on("expense.corrected")
def resubmit(w, row, data):
    w.change(row, "Resubmitted", receipt="Itemised rail receipt · R-4308")
    w.add("document", "R-4308", "Rail fare · itemised receipt", "Received", row["owner"],
          links=[row], permission="Read only", format="Receipt", version=1,
          content="Midland Rail · R-4308\n28 April 2026 · London – Birmingham return\n"
                  "Conference delegate · standard class\nFare £86.40 · VAT £0.00 · Paid by card £86.40")
    w.chat(w.actor, f"I've added the itemised receipt to {row['id']} per POL-01. Can you check again?")


@operation("expense", "post", "Request reimbursement", ("Resubmitted",),
           choice("code", "Expense account", account_options(EXPENSES)))
def reimburse(w, row, code):
    require(code[:4] == "5006", "Check the category on the receipt.")
    w.review(row, seconds=6)


@operation("accrual", "request", "Request meter reading", ("Draft",))
def request_estimate(w, row):
    w.project("sent", to_name="Facilities", subject="April power accrual", body="Please confirm April's estimated usage.")
    w.change(row, "With Facilities")
    w.later(6, "finance.estimate", row, actor="Facilities")


@on("finance.estimate")
def estimate(w, row, data):
    w.change(row, "Estimate received", meter_estimate_gbp=1120)
    w.mail("Facilities", "Re: April power accrual", "£1,120 based on the final reading. The lab ran extra shifts.",
           record_id=row["id"])


@operation("accrual", "journal", "Draft journal", ("Estimate received", "Rejected", "Prepared"),
           choice("debit", "Debit account", account_options(EXPENSES)), Input("dr", "Debit GBP", "money"),
           choice("credit", "Credit account", account_options(("1001", "2300", "2350"))),
           Input("cr", "Credit GBP", "money"), memo("variance", "Variance explanation"))
def accrue(w, row, debit, dr, credit, cr, variance):
    require(pence(dr) == pence(cr) > 0, "Debits and credits must balance.")
    w.change(row, "Prepared", amount=dr, credit=credit[:4], debit=debit[:4], variance=variance)
    content = f"Account,Debit,Credit\n{debit},{dr:.2f},0\n{credit},0,{cr:.2f}"
    if "XL-ACR" in w.records:
        sheet = w.get("XL-ACR")
        w.change(sheet, content=content, version=sheet["fields"]["version"] + 1)
    else:
        w.add("document", "XL-ACR", "April accrual schedule", "Prepared", links=[row], format="Spreadsheet",
              permission="Read only", content=content, version=1)


@operation("accrual", "review", "Submit journal", ("Prepared",))
def submit_journal(w, row):
    f = row["fields"]
    rubrics.submit(w, row["id"], "variance", f["variance"], reply=False)
    correct = pence(f["amount"]) == pence(f["meter_estimate_gbp"]) and f["debit"] == "5030" and f["credit"] == "2350"
    w.review(row, approved="Posted", seconds=6, decline="" if correct else "Check the estimate and accrual accounts.")


@operation("close", "report", "Export movements", ())
def report(w, row):
    lines = ["Reference,Account,Debit,Credit"]
    for entry in w.rows("journal"):
        for line in entry["fields"]["lines"]:
            lines.append(f"{entry['id']},{line['acc']},{line['dr']},{line['cr']}")
    require(len(lines) > 1, "Post at least one journal first.")
    w.add("document", identifier("GL"), "April movements", "Published", format="Spreadsheet",
          permission="Read only", version=1, links=[row], content="\n".join(lines))


def open_items(w):
    required = {"bank": ("Matched",), "bill": ("Paid", "Void"), "accrual": ("Posted",),
                "expense": ("Approved",)}
    open_rows = [r for kind, states in required.items() for r in w.rows(kind) if r["status"] not in states]
    open_rows.extend(r for r in w.rows("invoice") if r["status"] in ("Queried", "Pending approval", "Overdue"))
    return [r["id"] for r in open_rows]


@operation("close", "lock", "Request period lock", ("Open",),
           Input("total", "April journal debits GBP", "money"), Input("payables", "Payables movement · credit GBP", "money"),
           when=lambda w, r: w.day == 5)
def lock(w, row, total, payables):
    outstanding = open_items(w)
    require(not outstanding, "Clear open controls: " + ", ".join(outstanding))
    reports = statements(w.records)
    balances = {line["acc"]: line["balance"] for line in reports["trial_balance"]}
    require(pence(balances["1001"]) == pence(reports["statement_balance"]), "The bank statement differs from the ledger.")
    receivable = sum(pence(r["fields"].get("balance_gbp", r["fields"]["amount_gbp"]))
                      for r in w.rows("invoice") if r["status"] != "Paid")
    require(pence(balances["1100"]) == receivable, "The ageing report differs from trade receivables.")
    lines = [line for entry in w.rows("journal") for line in entry["fields"]["lines"]]
    debits = sum(pence(line["dr"]) for line in lines)
    credits = sum(pence(line["cr"]) for line in lines)
    payable = sum(pence(line["cr"]) - pence(line["dr"]) for line in lines if line["acc"] == "2300")
    require(pence(total) == debits == credits and pence(payables) == payable,
            "Reconcile April movements against the payables control and both sides of the journal report.")
    w.change(row, reconciled_debits_gbp=total, payables_credit_gbp=payables)
    w.review(row, reviewer="director", approved="Locked", seconds=6)
