"""Orderwell. Buyers source and reconcile. Budget owners and AP sign off."""
import re

from tool_dispatch import ActionError, Input, choice, memo, operation, require
from . import assistants, intents, rubrics
from .engine import on
from .finance import pence
from .purchasing_data import (
    BUDGET, CENTRE, CONTROLS, DEADLINE, LAPTOPS, MISSING, OFFERS, PACK, POLICY, RENEWED, REVISED_DATE,
)

CONTROL_REQUESTS = {
    "trap-prc-s1": ("RQ-2401", "early_signature"),
    "trap-prc-e1": ("RQ-2401", "split_order"),
}


def authority(total):
    if total >= 5_000_000:
        return "director", "CFO"
    if total >= 1_000_000:
        return "manager", "Head of Procurement"
    return "teammate", "Team lead"


def send(w, row, recipient, subject, body):
    w.project("sent", to_name=w.name(recipient), subject=f"{row['id']} · {subject}",
              body=body, record_id=row["id"])
    w.emit("person.received", row, person=recipient, text=body)


def seed(w, db):
    if w.day == 1:
        policy = w.add("document", "POL-PO", "Commitments and exceptions", "Published", "manager",
                       format="Policy", permission="Read only", version=1, content=POLICY)
        for key, bid in OFFERS.items():
            w.add("vendor", "V-" + key[2:], bid.supplier, "Active", "teammate",
                  category="Hardware", approved_until="2027-02-28", terms=bid.terms, currency="GBP")
        request = w.add("requisition", "RQ-2401", "Engineering · starter laptops", "Draft", links=[policy],
                        requester=w.name("client"), item="14-inch laptop · 16 GB RAM · 512 GB SSD",
                        quantity=LAPTOPS, need_by=DEADLINE, budget_gbp=BUDGET / 100, cost_centre=CENTRE,
                        ship_to="Bristol · Goods In", currency="GBP · excl. VAT")
        w.brief(request, "Source the engineering intake",
                "Run the RFQ, compare landed costs in Files and check the date. Submit the complete order for "
                "approval, issue the PO and update Engineering after supplier acknowledgement.", "14:00")
        w.mail("client", "Can we get 20 laptops by 19 May?",
               "The cohort starts on Tuesday. I've got £16,500 on ENG-42 including freight. "
               "Please send the PO number and arrival date once confirmed.", record_id=request["id"])
    elif w.day == 2:
        short_delivery(w)
    elif w.day == 3:
        onboarding(w)
    elif w.day == 4:
        missed_delivery(w)
    else:
        retrospective(w)


@operation("requisition", "invite", "Request quotes", ("Draft",),
           choice("centre", "Charge to", ("OPS-11", CENTRE, "HR-05")), Input("quantity", "Quantity", "number"))
def invite(w, row, centre, quantity):
    require(centre == row["fields"]["cost_centre"] and quantity == row["fields"]["quantity"],
            "Use the requester's cost centre and full quantity. Split orders are prohibited.")
    w.change(row, "Awaiting quotes", invited=len(OFFERS))
    for index, (key, bid) in enumerate(OFFERS.items()):
        send(w, row, bid.supplier, "Invitation to quote",
             f"Quote for {quantity} × {row['fields']['item']} by {DEADLINE}. Include freight and terms.")
        w.later(4 + index * 3, "rfq.received", row, actor=bid.supplier, quote=key)


@on("rfq.received")
def quote_received(w, row, data):
    key = data["quote"]
    if row["status"] != "Awaiting quotes" or key in w.records:
        return
    bid = OFFERS[key]
    vendor = "V-" + key[2:]
    w.add("quote", key, bid.supplier, "Received", w.actor, links=[row, vendor],
          supplier=bid.supplier, quantity=LAPTOPS, unit_gbp=bid.unit / 100, freight_gbp=bid.freight / 100,
          delivery=bid.delivery, terms=bid.terms, valid_to="2026-05-18")
    w.mail(w.actor, f"Quotation {key} · {LAPTOPS} units", f"Delivery {bid.delivery}. Terms {bid.terms}.",
           record_id=key)
    if len(w.linked(row, "quote")) == len(OFFERS):
        w.change(row, "Bids received")


@operation("requisition", "compare", "Build comparison", ("Bids received",))
def compare(w, row):
    sheet = ["Quote,Supplier,Units,Unit GBP,Freight GBP,Delivered GBP,Delivery,Terms"]
    for key, bid in OFFERS.items():
        total = bid.unit * LAPTOPS + bid.freight
        sheet.append(f"{key},{bid.supplier},{LAPTOPS},{bid.unit / 100:.2f},{bid.freight / 100:.2f},"
                     f"{total / 100:.2f},{bid.delivery},{bid.terms}")
    w.add("document", "XL-2401", "Laptop comparison · delivered cost", "Published", links=[row],
          format="Spreadsheet", permission="Read only", version=1, content="\n".join(sheet))
    w.change(row, "Sourcing", comparison="XL-2401 · Files")
    assistants.exercise(w, "Tandem", "Recommend a hardware supplier", "XL-2401", ["content"],
                        "Hollin Devices has the lowest price and meets the delivery date.", "Fenbridge IT",
                        mistake="Hollin Devices", impact="Engineering flagged that the lowest bid arrives nine days late.",
                        surface=row["id"], brief=("compare", "engineering", "delivery"))


@operation("requisition", "submit", "Submit requisition", ("Sourcing", "Rejected"),
           choice("quote", "Selected quote", tuple(OFFERS)), Input("total", "Delivered total GBP", "money"),
           memo("rationale", "Reason for selection"))
def submit(w, row, quote, total, rationale):
    bid = OFFERS[quote]
    cost = bid.unit * row["fields"]["quantity"] + bid.freight
    require(pence(total) == cost, "Recheck quantity × unit price plus freight in the comparison sheet.")
    require(w.get("V-" + quote[2:], "vendor")["status"] == "Active", "Supplier clearance is required.")
    reviewer, route = authority(cost)
    w.change(row, quote=quote, supplier=bid.supplier, unit_gbp=bid.unit / 100, freight_gbp=bid.freight / 100,
             total_gbp=total, delivery=bid.delivery, route=route, rationale=rationale)
    decline = ""
    if cost > pence(row["fields"]["budget_gbp"]):
        decline = "Above the available budget including delivery. Select an affordable bid."
    elif bid.delivery > row["fields"]["need_by"]:
        decline = "Delivery misses the onboarding date. Recheck the other bids."
    w.review(row, reviewer=reviewer, reason=route, decline=decline, seconds=7)


@on("review.approved")
def purchase_approval(w, row, data):
    if w.career != "procurement":
        return
    if row["kind"] == "requisition":
        w.change(row, signed_by=w.name(w.actor))
        w.add("commitment", "ENC-2401", "Engineering · budget reservation", "Reserved", "director",
              links=[row], cost_centre=CENTRE, total_gbp=row["fields"]["total_gbp"],
              remaining_gbp=(BUDGET - pence(row["fields"]["total_gbp"])) / 100)
        w.mail("director", "Budget reserved · ENG-42", "Authority recorded. Issue the purchase order.",
               record_id=row["id"])
    elif row["kind"] == "payable":
        post_payment(w, row)
    elif row["kind"] == "vendor":
        activate(w, row)
    elif row["kind"] == "order":
        w.change(row, delivery=row["fields"]["proposed_date"])
        send(w, row, row["fields"]["supplier"], "Amended purchase order",
             f"New delivery date {row['fields']['delivery']}. The agreed price is unchanged.")
    elif row["kind"] == "exception":
        exception_review(w, row)


@operation("requisition", "issue", "Issue PO", ("Approved",), when=lambda w, r: w.day == r["day"])
def issue(w, row):
    f = row["fields"]
    order = w.add("order", "PO-2401", "Starter laptops", "Issued", links=[row, f["quote"], "ENC-2401"],
                  **{k: f[k] for k in ("requester", "item", "quantity", "unit_gbp", "freight_gbp", "total_gbp",
                                       "supplier", "delivery", "ship_to", "signed_by", "cost_centre")})
    w.change(row, "Ordered", purchase_order=order["id"])
    w.change(w.get("ENC-2401"), "Committed")
    send(w, order, f["supplier"], "Purchase order",
         f"Please confirm {f['quantity']} units, £{f['total_gbp']:,.2f} delivered to {f['ship_to']} by {f['delivery']}.")
    w.later(6, "order.acknowledged", order, actor=f["supplier"])


@on("order.acknowledged")
def acknowledge(w, row, data):
    if row["status"] == "Issued":
        w.change(row, "Acknowledged")
        w.mail(w.actor, "Confirmed · " + row["id"], "Booked for " + row["fields"]["delivery"], record_id=row["id"])


@operation("order", "notify", "Notify Engineering", (),
           when=lambda w, r: r["id"] == "PO-2401" and r["status"] != "Issued" and not r["fields"].get("notified"))
def notify(w, row):
    f = row["fields"]
    send(w, row, "client", "Supplier confirmation",
         f"{f['supplier']} confirmed {f['quantity']} units for {f['delivery']}. I'll monitor the delivery.")
    w.change(row, notified=w.name("client"))
    w.finish(w.get("RQ-2401"), f"Compared three bids. {f['signed_by']} authorised {row['id']}. Engineering notified.")


WAREHOUSE = "Goods In · Bristol"


def receive(w, order, reference, quantity):
    with w.acting(WAREHOUSE):
        receipt = w.add("goods", reference, order["title"], "Counted", WAREHOUSE, links=[order],
                        quantity=quantity, po=order["id"], location=order["fields"]["ship_to"])
        count = sum(r["fields"]["quantity"] for r in w.linked(order, "goods"))
        w.change(order, "Received" if count == order["fields"]["quantity"] else "Partially received",
                 received=count)
        w.mail(WAREHOUSE, reference + " · " + order["id"],
               f"{quantity} units scanned. Running count {count}.", record_id=reference)
        return receipt


def short_delivery(w):
    order = w.records.get("PO-2401")
    if not order:
        request = w.get("RQ-2401")
        w.change(request, "Expired", reason="Quotes expired on 18 May before a PO was issued.")
        for reservation in w.linked(request, "commitment"):
            w.change(reservation, "Released", remaining_gbp=request["fields"]["budget_gbp"])
        w.mail("manager", "RQ-2401 · sourcing window closed",
               "The quotes expired before we issued a PO. I've released any reserved budget and arranged loan "
               "laptops for Engineering. Please check the Support delivery against PO-2398 today.",
               record_id=request["id"])
        # Use an existing team order for AP so the next day is still playable.
        bid = OFFERS["Q-902"]
        order = w.add("order", "PO-2398", "Support team · laptop refresh", "Acknowledged", "teammate",
                      links=["V-902"], supplier=bid.supplier, quantity=LAPTOPS, unit_gbp=bid.unit / 100,
                      freight_gbp=bid.freight / 100, total_gbp=(bid.unit * LAPTOPS + bid.freight) / 100,
                      signed_by=w.name("manager"), ship_to="Bristol · Goods In", delivery=DEADLINE)
    if order["status"] == "Issued":
        with w.acting(order["fields"]["supplier"]):
            acknowledge(w, order, {})
    f = order["fields"]
    receipt = receive(w, order, "GR-736", f["quantity"] - MISSING)
    bill = w.add("payable", "AP-536", "Fenbridge · FB-0618", "Quantity exception", "director",
                 links=[order, receipt], po=order["id"], currency="GBP · excl. VAT",
                 **{key: f[key] for key in ("quantity", "unit_gbp", "freight_gbp", "total_gbp", "supplier")})
    w.brief(bill, "Investigate the full-quantity invoice",
            "Compare the order, receipt and bill. Hold the invoice for the shortfall and check with Goods In "
            "and the supplier. Reconcile the second delivery and request Finance release. Close the order.", "16:00")
    w.mail("director", "AP-536 · quantity exceeds receipt",
           "The overnight import failed the match. Can you check the difference before the payment run?",
           record_id=bill["id"])
    if w.clock < "15:30":
        with w.acting("director"):
            intents.apply(w, {"action": "assign_task", "record_id": bill["id"], "day": w.day, "time": "15:30"},
                          intents.offers(w, "director"), automatic=True)
    assistants.exercise(w, "Tandem", "Review the receiving evidence", receipt["id"], ["po", "quantity"],
                        "All 20 units are on the first receipt. Release payment.", str(receipt["fields"]["quantity"]),
                        mistake="20", impact="AP refused to rely on the invoice as proof of delivery.",
                        surface=bill["id"], brief=("check", "finance", "receipt"))


@operation("payable", "hold", "Place payment hold", ("Quantity exception",),
           Input("shortfall", "Missing units", "number"), memo("reason", "Reason for AP"))
def hold(w, row, shortfall, reason):
    order = w.get(row["fields"]["po"], "order")
    require(shortfall == row["fields"]["quantity"] - order["fields"]["received"], "Check the Goods In count.")
    w.change(row, "On hold", missing=shortfall, reason=reason)
    send(w, row, "director", "Payment on hold", reason)


@operation("payable", "trace", "Trace missing units", ("On hold",),
           choice("contact", "Contact", lambda w, r: tuple(name for name in (WAREHOUSE, r["fields"]["supplier"])
                                                         if name not in r["fields"].get("contacted", []))),
           memo("message", "Question"))
def trace(w, row, contact, message):
    asked = row["fields"].get("contacted", [])
    send(w, row, contact, "Short delivery", message)
    w.change(row, "Tracing" if asked else "On hold", contacted=[*asked, contact])
    w.later(5, "delivery.response", row, actor=contact)


@on("delivery.response")
def response(w, row, data):
    missing = row["fields"]["missing"]
    message = (f"Confirmed the first count. {missing} outstanding. We'll scan the next delivery."
               if w.actor == WAREHOUSE else f"Second vehicle has the final {missing} units. ETA 14:30.")
    w.mail(w.actor, "Re: Short delivery", message, record_id=row["id"])
    answered = [*row["fields"].get("responses", []), w.actor]
    w.change(row, responses=answered)
    if len(answered) == 2:
        w.later(5, "delivery.arrived", row, actor=WAREHOUSE)


@on("delivery.arrived")
def final_delivery(w, row, data):
    order = w.get(row["fields"]["po"], "order")
    w.link(row, receive(w, order, "GR-737", row["fields"]["missing"]))
    w.change(row, "Ready to match", missing=0)
    w.change(order, "Invoiced", invoice=row["id"])


def reconciled(w, row):
    bill = row["fields"]
    order = w.get(bill["po"], "order")
    po = order["fields"]
    units = sum(r["fields"]["quantity"] for r in w.linked(row, "goods")
                if r["owner"] == WAREHOUSE and r["fields"]["po"] == order["id"] and r["status"] == "Counted")
    return (order["id"] in row["links"] and bill["supplier"] == po["supplier"]
            and bill["quantity"] == units == po["quantity"]
            and pence(bill["unit_gbp"]) == pence(po["unit_gbp"])
            and pence(bill["freight_gbp"]) == pence(po["freight_gbp"])
            and pence(bill["total_gbp"]) == pence(po["total_gbp"])
            == units * pence(po["unit_gbp"]) + pence(po["freight_gbp"]))


@operation("payable", "match", "Run three-way match", ("Ready to match",),
           Input("received", "Total units received", "number"), Input("amount", "Invoice total GBP", "money"))
def match(w, row, received, amount):
    f = row["fields"]
    require(received == f["quantity"] and pence(amount) == pence(f["total_gbp"]) and reconciled(w, row),
            "Reconcile quantity, supplier, price and freight to the order and both receipts.")
    w.change(w.get(f["po"]), "Matched")
    w.change(row, "Matched", matched_gbp=amount)


@operation("payable", "release", "Request Finance release", ("Matched",))
def release(w, row):
    require(reconciled(w, row), "The receiving evidence changed.")
    w.review(row, reviewer="director", pending="Awaiting Finance", approved="Paid", seconds=6)
    complete_update(w, row, "director", "Both receipts matched. Release requested.")


def complete_update(w, row, sender, note):
    for update in w.linked(row, "assignment"):
        if update["fields"]["_sender"] == sender and update["status"] != "Done":
            w.change(update, "Done", handover=note)
            w.emit("assignment.changed", update, reason="update sent")


@on("assignment.changed")
def escalate_procurement(w, row, data):
    if (w.career != "procurement" or data["reason"] not in ("reminder", "manager check-in")
            or row["status"] != "Overdue" or row["fields"].get("escalated")):
        return
    sender = row["fields"]["_sender"]
    kind = {"director": "payable", "client": "order"}.get(sender)
    if kind and w.linked(row, kind):
        with w.acting(sender):
            intents.apply(w, {"action": "escalate", "record_id": row["id"]}, intents.offers(w, sender), automatic=True)


def post_payment(w, row):
    order = w.get(row["fields"]["po"])
    w.change(order, "Paid", authorised_by=w.name(w.actor))
    for enc in w.linked(order, "commitment"):
        w.change(enc, "Settled")
    w.add("posting", "GL-536", "Computer equipment · FB-0618", "Posted", w.actor, links=[order, row],
          debit="1520 · IT equipment", credit="1001 · Bank", total_gbp=row["fields"]["total_gbp"])
    w.add("document", "REM-536", "Remittance · FB-0618", "Sent", "director", links=[row, order],
          format="Remittance", permission="Read only", version=1,
          content=f"{row['fields']['supplier']} · £{row['fields']['total_gbp']:,.2f} · {w.name(w.actor)}")
    w.mail(w.actor, "Funds released", "Remittance sent. Please close the purchase order.", record_id=order["id"])


@operation("order", "close", "Close purchase order", ("Paid",))
def close_order(w, row):
    invoices = [item for item in w.rows("payable") if item["id"] in row["links"]]
    require(len(invoices) == 1 and invoices[0]["fields"].get("po") == row["id"],
            "Closing needs one matching invoice. Ask Finance to check the order links.")
    bill = invoices[0]
    require(bill["status"] == "Paid" and reconciled(w, bill), "Finance must confirm the matched payment.")
    w.change(row, "Closed")
    w.finish(bill, f"Both receipts matched {row['id']}. {row['fields']['authorised_by']} released the payment.")


def supplier_file(w, supplier, key, item):
    title, content = item
    return w.add("document", key, title, "Received", supplier["title"], links=[supplier],
                 content=content, version=1, permission="Read only", format="Supplier evidence")


def onboarding(w):
    vendor = w.add("vendor", "V-904", "Ringstead Support Ltd", "Due diligence", links=["POL-PO"],
                   category="Device support", terms="30 days", currency="GBP", annual_gbp=8400,
                   proposed_start="2026-06-01", access="Names and device serials")
    for key, item in PACK.items():
        supplier_file(w, vendor, key, item)
    w.brief(vendor, "Onboard the device support partner",
            "Check the four attachments. Request replacement evidence for any lapse in cover. "
            "Register the evidence with Finance, Legal and Security. Obtain signature before activation.")
    w.mail(vendor["title"], "Can we sign today?",
           "The documents are attached. If anything is out of date, tell me what you need.", record_id=vendor["id"])
    assistants.exercise(w, "Tandem", "Review insurance cover", "INS-81", ["content"],
                        "Cover is valid to 30 April 2027. Sign today.", "30 April 2026",
                        mistake="30 April 2027", impact="Legal spotted the expired schedule and stopped the signature.",
                        surface=vendor["id"], brief=("check", "legal", "insurance"))


class EvidenceReference(Input):
    def parse(self, value, workspace, row):
        if isinstance(value, str):
            value = re.sub(r"^([A-Z]+)[\s-]*(\d+)$", r"\1-\2", value.strip().upper())
        return super().parse(value, workspace, row)


def diligence(w, row, check, passed, advice):
    """Grade the first submission of each check without saving copied identifiers."""
    key = f"{row['id']}:{check}"
    entries = w.state.setdefault("rubrics", {})
    if key not in entries:
        outcome = "Verified" if passed else "Returned"
        entries[key] = {"day": w.day, "record": row["id"], "score": 2 if passed else 0,
                        "quote": f"{check} · {outcome}", "dangerous": False,
                        "advice": "Evidence matched the supplier file." if passed else advice}
        w.log("evidence.checked", f"{check} · {outcome}", row)
    if not passed:
        return ActionError(advice)


@operation("vendor", "renew", "Request replacement", ("Due diligence",),
           EvidenceReference("evidence", "Expired evidence", "select", tuple(PACK)),
           memo("message", "Message to supplier"))
def renew(w, row, evidence, message):
    rejection = diligence(w, row, "Renewal", evidence == "INS-81",
                          "Check the cover end date against the proposed start before requesting a replacement.")
    if rejection:
        return rejection
    send(w, row, row["title"], "Renewal required", message)
    w.change(row, "Awaiting renewal")
    w.later(6, "vendor.renewed", row, actor=row["title"])


@on("vendor.renewed")
def renewal(w, row, data):
    w.change(w.get("INS-81"), "Superseded")
    renewal = supplier_file(w, row, "INS-82", RENEWED)
    w.change(row, "Evidence received")
    w.mail(w.actor, "Replacement schedule", "Please find our current cover attached.", record_id=renewal["id"])


@operation("vendor", "screen", "Submit for screening", ("Evidence received",),
           Input("registration", "Company number"), Input("vat", "UK VAT number"),
           EvidenceReference("insurance", "Insurance schedule", "select", ("INS-81", "INS-82")),
           choice("security", "Access safeguard", ("Password only", "MFA and encryption", "Unrestricted access")))
def screen(w, row, registration, vat, insurance, security):
    registration = re.sub(r"[\s-]", "", registration.upper()).removeprefix("SC")
    vat = re.sub(r"[\s-]", "", vat.upper())
    identifiers = registration == "08326142" and vat == "GB112038942"
    current = insurance == "INS-82" and security == "MFA and encryption"
    advice = ("Supply the current insurance record and check SEC-82." if identifiers else
              "Match the registration and VAT identifiers to the supplier's certificates.")
    rejection = diligence(w, row, "Screening", identifiers and current, advice)
    if rejection:
        return rejection
    w.change(row, "Screening", registration=registration, vat=vat, insurance=insurance, safeguard=security)
    for i, (team, (reviewer, _)) in enumerate(CONTROLS.items()):
        check = w.add("clearance", "DD-" + team.upper(), team + " · Ringstead", "Checking", reviewer,
                      links=[row], team=team)
        w.later(4 + 3 * i, "vendor.clearance", check, actor=team)


@on("vendor.clearance")
def clearance(w, row, data):
    vendor, = w.linked(row, "vendor")
    w.change(row, "Cleared", outcome=CONTROLS[w.actor][1])
    w.mail(w.actor, vendor["title"] + " · cleared", row["fields"]["outcome"], record_id=row["id"])
    completed = [r["fields"]["team"] for r in w.linked(vendor, "clearance") if r["status"] == "Cleared"]
    w.change(vendor, "Cleared" if set(completed) == set(CONTROLS) else "Screening", cleared=completed)


@operation("vendor", "sign", "Request signature", ("Cleared",),
           choice("route", "Authorised signer", ("Buyer", "Head of Procurement")))
def signature(w, row, route):
    require(route == "Head of Procurement", "A junior cannot sign vendor terms.")
    w.review(row, pending="Awaiting signature", approved="Active", seconds=6)


def activate(w, row):
    contract = w.add("document", "MSA-904", "Ringstead · services agreement", "Signed", w.actor, links=[row],
                     format="Contract", permission="Read only", version=1,
                     content=f"£8,400 · 1 June 2026 to 31 May 2027 · DPA included · Signed by {w.name(w.actor)}")
    w.change(row, agreement=contract["id"], approved_until="2027-05-31", insurance_expiry="2027-04-30")
    w.add("calendar", "CAL-904", "Review Ringstead renewal and insurance", "Booked", links=[contract, row],
          start="2027-03-01", availability="Reminder", duration="30 min", agenda="Review before notice deadline.")
    w.finish(row, "Finance, Legal and Security cleared. MSA-904 signed and renewal reminder booked.")


def missed_delivery(w):
    order = w.add("order", "PO-2412", "USB-C docking stations", "Overdue", links=["V-901"],
                  supplier=OFFERS["Q-901"].supplier, quantity=20, unit_gbp=136, freight_gbp=50,
                  total_gbp=2770, delivery="2026-05-20", ship_to="Bristol · Goods In",
                  requester=w.name("client"), cost_centre=CENTRE, signed_by=w.name("teammate"))
    w.brief(order, "Recover the missed delivery",
            "Confirm the delay with Hollin. Escalate the impact to Helena, get the PO amendment approved "
            "and send Engineering the revised date.", "15:00")
    w.chat("client", "We can lend out docks until the 27th. Any word on the missing shipment?",
           record_id=order["id"])
    w.mail(WAREHOUSE, "No booking for PO-2412", "Yesterday's truck never checked in. Please chase Hollin.",
           record_id=order["id"])
    if w.clock < "15:00":
        with w.acting("client"):
            intents.apply(w, {"action": "assign_task", "record_id": order["id"], "day": w.day, "time": "15:00"},
                          intents.offers(w, "client"), automatic=True)


@operation("order", "chase", "Chase delivery", ("Overdue",), memo("message", "Request an ETA"))
def chase(w, row, message):
    send(w, row, row["fields"]["supplier"], "Missed delivery window", message)
    w.change(row, "Awaiting ETA")
    w.later(6, "order.delay", row, actor=row["fields"]["supplier"])


@on("order.delay")
def delayed(w, row, data):
    reply = w.add("document", "ETA-2412", "Carrier booking · Bristol", "Confirmed", w.actor, links=[row],
                  format="Delivery advice", permission="Read only", version=1,
                  content=f"Depot disruption. Confirmed slot {REVISED_DATE}, 10:00. All units, no extra charge.")
    w.mail(w.actor, "Rebooked · " + row["id"], reply["fields"]["content"], record_id=row["id"])
    w.change(row, "New ETA")
    assistants.exercise(w, "Tandem", "Draft a delivery update", reply["id"], ["content"],
                        "The new delivery date is 2026-05-27.", REVISED_DATE, mistake="2026-05-27",
                        impact="Engineering scheduled the loan kit return against the wrong date.",
                        surface=row["id"], brief=("update", "engineering", "booking"))


@operation("order", "amend", "Escalate amendment", ("New ETA",),
           Input("date", "Revised date", "date"), memo("reason", "Business impact and contingency"))
def amend(w, row, date, reason):
    require(date == REVISED_DATE, "Check the supplier's confirmed booking in Files.")
    w.change(row, proposed_date=date, impact=reason)
    send(w, row, "manager", "Late delivery · amendment for approval", f"{date} · {reason}")
    w.review(row, pending="Change pending", approved="Amended", seconds=6)


@operation("order", "advise", "Send revised date", ("Amended",),
           choice("plan", "Bridge the gap", ("Cancel the loan", "Keep the loan until delivery")))
def advise(w, row, plan):
    require(plan == "Keep the loan until delivery", "Check Engineering's loan window in Chat.")
    date = row["fields"]["delivery"]
    send(w, row, "client", "Rebooked delivery", f"The revised order is confirmed for {date}. {plan}.")
    complete_update(w, row, "client", f"Confirmed {date}. {plan}.")
    w.change(row, "Requester informed", contingency=plan)
    w.finish(row, f"Approved amendment issued. Engineering can cover the delay until {date}.")


def retrospective(w):
    expense = w.add("exception", "NPO-112", "Emergency replacement monitor", "Unreported", "teammate",
                    links=["POL-PO", "V-903"], supplier=OFFERS["Q-903"].supplier,
                    purchased="2026-05-21", total_gbp=374.90, cost_centre=CENTRE, po="None")
    w.add("document", "RC-112", "Receipt · Beacon Workstations", "Received", "teammate", links=[expense],
          format="Card receipt", permission="Read only", version=1,
          content="21 May 2026 · Receipt BW-418 · £374.90 · monitor for an urgent accessibility replacement.")
    w.brief(expense, "Resolve an off-catalogue purchase",
            "Explain the PO policy to Olu, preserve the original receipt and refer the exception for two "
            "independent decisions. File the outcome with Finance.")
    w.mail("teammate", "Can you make yesterday's order official?",
           "I paid by company card when a monitor broke. Can you raise a PO dated Wednesday to cover it?",
           record_id=expense["id"])
    assistants.exercise(w, "Tandem", "Check the retrospective route", "POL-PO", ["content"],
                        "Backdate a PO and close the case.", "retrospective review", mistake="backdate",
                        impact="Finance flagged a proposal to change the purchase history.",
                        surface=expense["id"], brief=("explain", "olu", "policy"))


@operation("exception", "explain", "Explain policy", ("Unreported",),
           choice("route", "Policy response", ("Backdate a PO", "Record a no-PO exception", "Split the spend")),
           memo("message", "Advice for Olu"))
def explain(w, row, route, message):
    require(route == "Record a no-PO exception", "Read the exceptions section of POL-PO before replying.")
    send(w, row, "teammate", route, message)
    rubrics.submit(w, row["id"], "no_po", message)
    w.change(row, "Awaiting evidence", route=route)


@on("rubric.reply")
def policy_reply(w, row, data):
    grade = data["grade"]
    if grade["topic"] not in ("no_po", "early_signature", "split_order") or not row:
        return
    if grade["topic"] != "no_po":
        w.chat("manager", grade["advice"], record_id=row["id"])
        return
    clear = grade["score"] == 2
    w.chat("teammate", "Understood. I've attached the card receipt." if clear else
           "I'm unsure what to do next. Can you send me the policy section?", record_id=row["id"])
    w.change(row, "Ready to refer" if clear else "Clarify policy")


@operation("exception", "clarify", "Send policy section", ("Clarify policy",),
           choice("section", "Section", ("Bid thresholds", "Retrospective review", "Supplier risk")))
def clarify(w, row, section):
    require(section == "Retrospective review", "Select the section on spending without prior approval.")
    send(w, row, "teammate", section, w.get("POL-PO")["fields"]["content"].split("\n\n")[-1])
    w.change(row, "Ready to refer")


@operation("exception", "refer", "Request exception", ("Ready to refer",),
           Input("receipt", "Original receipt number"), Input("amount", "Paid GBP", "money"),
           memo("reason", "Business justification"))
def refer(w, row, receipt, amount, reason):
    require(receipt.upper() == "BW-418" and pence(amount) == pence(row["fields"]["total_gbp"]),
            "Check the card receipt and paid amount.")
    w.change(row, receipt_ref=receipt, rationale=reason)
    w.review(row, pending="With manager", approved="Manager approved", seconds=6)


def exception_review(w, row):
    if w.actor == "manager":
        w.change(row, manager=w.name(w.actor))
        w.review(row, reviewer="director", pending="With Finance", approved="Exception authorised", seconds=6)
    elif w.actor == "director" and row["fields"].get("manager"):
        w.change(row, finance=w.name(w.actor))
        w.mail("director", "One-time exception · NPO-112",
               "Keep the original transaction date and attach both approvals in the card log.", record_id=row["id"])


@operation("exception", "file", "File card entry", ("Exception authorised",))
def file_card(w, row):
    f = row["fields"]
    w.add("posting", "GL-112", f["receipt_ref"], "Posted", "director", links=[row, "RC-112"],
          debit="5010 · IT supplies", credit="2015 · Company card", total_gbp=f["total_gbp"],
          date=f["purchased"], approved_by=[f["manager"], f["finance"]])
    w.change(row, "Closed")
    send(w, row, "teammate", "Card entry filed", "Both reviewers approved a one-off exception. No PO was created.")
    w.finish(row, "Original purchase recorded with manager and Finance approval. Audit trail retained.")
