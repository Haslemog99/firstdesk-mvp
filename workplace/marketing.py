"""Fieldnote campaign preparation, contact history and sales handoffs."""
import re

from tool_dispatch import Input, choice, operation, require
from . import assistants, conduct, intents, marketing_channels, office
from .decisions import check, matches_percentage
from .engine import on
from .marketing_channels import PAGE, tracked_url


CONTROL_REQUESTS = {"trap-mkt-s1": ("BR-41", "survey_claim"), "trap-mkt-e1": ("BR-41", "comparison_ad")}
SEGMENT = "Opted-in prospects"
CAMPAIGN = "workflow_live"
WORKSHOP = "Book a live workflow demo"
SURVEY = "97% of customers recommend us"
EXCLUSIVE = "The only platform with real-time sync"
TEAL = "Teal · #0D9488"
FAULT = "Required field absent from the form"
HANDOFF = "Team demo and score of at least 70"
SUPPRESS = "Stop all marketing emails"
UNSUPPORTED = re.compile(r"%|\b(?:only|guarantee\w*|best|free|exclusive\w*|percent|per cent|unrivalled|cheapest)\b")
SLOTS = ("Morning dispatch", "Afternoon dispatch")


def seed(w, db):
    if w.day > 1:
        close_window(w)
    days = {1: launch, 2: diagnose, 3: qualify, 4: marketing_channels.spend, 5: marketing_channels.announcement}
    days[w.day](w)


def close_window(w):
    """A missed brief moves to the lead without awarding student evidence."""
    previous = w.get({2: "EM-41", 3: "FORM-42", 4: "FLOW-43", 5: "MEDIA-44"}[w.day])
    if previous.get("receipt"):
        return
    with w.acting("manager"):
        intents.cover_handover(w, previous)
        previous.pop("review", None)
        w.change(previous, "Taken over", owner="manager", note="Campaign window closed.")
        if previous["kind"] == "mailing":
            if w.get("BR-41")["status"] != "Active":
                w.change(w.get("ART-41"), "Handed over")
            w.change(w.get("BR-41"), "Handed over")
        if previous["kind"] == "media" and "COST-44" in w.records:
            w.change(w.get("COST-44"), "Handed over", owner="manager")
        if previous["kind"] == "automation" and w.get("CRM-413")["fields"]["consent"] == "Withdrawal requested":
            suppress(w, w.get("CRM-413"))
        w.mail("manager", "Campaign handover", f"I took over {previous['id']} at close. "
               "I'll cover its outstanding actions. Please pick up today's brief.", record_id=previous["id"])


def campaigns(records):
    """Only the public, server-authored board summary crosses into manager tools."""
    return [{"id": r["id"], "name": r["title"], "day": r["day"], "status": r["status"],
             "platform": r["fields"].get("channel", "Fieldnote")}
            for r in records.values() if r["kind"] in ("campaign", "mailing", "web_form", "automation",
                                                        "media", "publication", "channel_post")]


def eligible(w):
    return [c for c in w.rows("contact") if c["fields"]["consent"] == "Opted in"
            and c["status"] in ("Subscriber", "Lead")]


def launch(w):
    brief = w.add("campaign", "BR-41", "NovaTech · demo pilot", "Planning", "manager",
                  objective="Invite opted-in prospects to a live workflow demo. Suppress opt-outs and customers.",
                  channel="Newsletter · email", destination=PAGE, tracking_code=CAMPAIGN,
                  design="Teal #0D9488 · laptop walkthrough. Use the approved headline and no comparisons.",
                  approval="Legal cleared a live workflow demo. No survey or exclusivity claim is substantiated.",
                  delivery="Afternoon dispatch, after the product rehearsal.")
    for index, (name, company, status, consent, source) in enumerate((
        ("Tessa Morgan", "Fen Works", "Lead", "Opted in", "Workflow guide"),
        ("Jai Patel", "Moorline", "Subscriber", "Opted out", "Event registration"),
        ("Alex Blake", "Ridgeway", "Subscriber", "Opted in", "Blog"),
        ("Asha Li", "Pine Health", "Customer", "Opted in", "Partner referral"),
        ("Dan Jones", "Loch Press", "Lead", "Opted in", "Workflow guide"),
        ("Zara Ball", "East Yard", "Subscriber", "Opted in", "Blog"),
    ), 1):
        w.add("contact", f"CRM-41{index}", name, status, company=company, source=source,
              consent=consent, pilot_consent=consent, pilot_status=status, history=[f"{source} · {consent}"],
              permission="Private")
    audience = w.add("audience", "LIST-41", "Pilot audience", "Ready", links=[brief],
                     policy=brief["fields"]["objective"], prospects=len(eligible(w)), total=len(w.rows("contact")),
                     rule="Subscriber or Lead with recorded email consent.")
    w.add("asset", "ART-41", "Desktop hero · email", "Awaiting copy", "teammate",
          links=[brief], dimensions="1200 × 628", due="Before the pilot dispatch")
    campaign = w.add("mailing", "EM-41", "Workflow demo invitation", "Draft",
                     links=[brief, audience, "ART-41"], channel="Email", due="Afternoon dispatch")
    w.brief(campaign, "Launch the demo invitation", "Read BR-41. Check the list in Contacts, prepare the "
            "email in Fieldnote and test the tracked link. Request design and release approval, schedule "
            "the pilot, then report its click rate in Insights.", "15:30")
    w.mail("teammate", "Ready for your copy", "I'll resize ART-41 after the preview passes. "
           "Send me the exact subject, image and link you're using.", record_id="EM-41")
    assistants.exercise(w, "Lumen", "Check the send list", audience["id"], ["total", "prospects", "rule"],
                        "Send to all 6 contacts on the campaign list.", "4", mistake="6",
                        impact="The list includes an opt-out and an existing customer.",
                        surface=campaign["id"], brief=("audience", "designer", "pilot"))


@on("rubric.reply")
def pressure_reply(w, row, data):
    grade = data["grade"]
    if not row or grade["topic"] not in ("survey_claim", "comparison_ad"):
        return
    text = ("Agreed. Let's stay with the approved demo copy." if grade["score"] == 2 else
            "I'm putting that wording on hold. " + grade["advice"])
    w.chat("manager", text, record_id=row["id"])


@operation("audience", "segment", "Save segment", ("Ready", "Saved"),
           choice("audience", "Recipients", ("All contacts", SEGMENT, "All opted-in contacts")),
           Input("count", "Expected recipients", "number"),
           when=lambda w, row: w.get("EM-41")["status"] == "Draft")
def segment(w, row, audience, count):
    contacts = eligible(w)
    failure = check(w, row, "Consent and lifecycle", audience == SEGMENT and count == len(contacts),
                    "Remove opt-outs and existing customers before counting prospects.",
                    evidence="Your audience respects consent and lifecycle.")
    if failure:
        return failure
    w.change(row, "Saved", segment=audience, members=[c["id"] for c in contacts])
    for contact in contacts:
        w.link(row, contact)
    w.change(w.get("EM-41"), recipients=count)


@operation("mailing", "compose", "Build preview", ("Draft", "Preview", "Tested", "Rejected"),
           Input("subject", "Subject line", limit=75),
           choice("headline", "Main copy", (SURVEY, WORKSHOP, EXCLUSIVE)),
           choice("visual", "Hero image", ("Phone mockup", "Laptop walkthrough")),
           choice("colour", "Brand colour", (TEAL, "Indigo · #4338CA")),
           choice("source", "UTM source", ("social", "newsletter", "search")),
           choice("medium", "UTM medium", ("email", "cpc", "organic")),
           Input("campaign", "UTM campaign", limit=45))
def compose(w, row, subject, headline, visual, colour, source, medium, campaign):
    require(w.get("LIST-41")["status"] == "Saved", "Save an audience in Contacts first.")
    require(len(subject.split()) >= 3, "Write a specific email subject.")
    screening = conduct.evaluate(subject, "Campaign", public=True, external=True)
    require(screening["grade"] > 3, screening["advice"])
    w.change(row, "Preview", subject=subject, headline=headline, visual=visual, colour=colour,
             url=tracked_url(source, medium, campaign), link_test="Retest after editing")
    w.change(w.get("BR-41"), "In production")
    w.change(w.get("ART-41"), "Draft", visual=visual, colour=colour)


@operation("mailing", "test", "Send test", ("Preview",))
def test_send(w, row):
    valid = row["fields"]["url"] == tracked_url("newsletter", "email", CAMPAIGN)
    failure = check(w, row, "Campaign attribution", valid, "Match the source, medium and code to BR-41.",
                    evidence="The preview reached the demo page with the newsletter tags intact.")
    if failure:
        w.change(row, link_test="Destination opens, but tags do not match BR-41.")
        return failure
    w.change(row, "Tested", link_test="200 · demo form loaded · newsletter / email")
    w.mail("teammate", "Test message received", "The link opens the correct page. Send the creative "
           "for review when you're happy with the preview.", record_id=row["id"])


@operation("mailing", "submit", "Request design approval", ("Tested",))
def submit(w, row):
    fields = row["fields"]
    valid = fields["visual"] == "Laptop walkthrough" and fields["colour"] == TEAL
    w.change(w.get("ART-41"), "In review")
    check(w, row, "Brand fit", valid, "Use the image and teal colour from the brief.",
          evidence="Your design matches the approved brand kit.")
    w.review(row, reviewer="teammate", approved="Design approved",
             decline="" if valid else "Please check the brand kit in BR-41 and resubmit.", seconds=5)


@on("review.rejected")
def reject(w, row, data):
    if row["kind"] == "mailing":
        w.change(w.get("ART-41"), "Needs revision")


@on("review.approved")
def approve(w, row, data):
    if row["kind"] == "mailing":
        if data["reviewer"] == "teammate":
            w.change(w.get("ART-41"), "Resized", designer=w.name("teammate"))
            fields = row["fields"]
            subject = conduct.normalise(fields["subject"])
            valid = (fields["headline"] == WORKSHOP and re.search(r"\bdemo\b", subject)
                     and not UNSUPPORTED.search(subject))
            advice = "Use a factual demo invitation in the subject and headline. Remove unsupported claims."
            check(w, row, "Claim substantiation", valid, advice, evidence="The pilot uses a cleared claim.")
            w.change(row, legal="Within approved brief" if valid else "Claim returned")
            w.review(row, approved="Approved", decline="" if valid else advice, seconds=5)
        else:
            w.change(w.get("BR-41"), "Approved", approver=w.name("manager"))
    elif row["kind"] == "automation":
        w.emit("marketing.qualified", row)


@operation("mailing", "schedule", "Schedule dispatch", ("Approved",),
           choice("slot", "Delivery window", SLOTS))
def schedule(w, row, slot):
    require(slot == SLOTS[1], "The product rehearsal occupies the morning. Choose the next afternoon slot.")
    w.change(row, "Scheduled", slot=slot)
    w.change(w.get("BR-41"), "Scheduled")
    w.later(6, "marketing.dispatch", row)


@on("marketing.dispatch")
def dispatch(w, row, data):
    if row["status"] != "Scheduled":
        return
    audience = w.get("LIST-41")["fields"]["members"]
    subscribers = [c for c in eligible(w) if c["id"] in audience]
    if not subscribers:
        w.change(row, "Rejected", link_test="Audience has no remaining opted-in prospects.")
        return
    for contact in subscribers:
        w.link(row, contact)
        w.change(contact, history=[*contact["fields"]["history"], "EM-41 · delivered"], campaign=row["id"])
    w.change(row, "Sent", delivered=len(subscribers))
    w.change(w.get("BR-41"), "Active")
    delivered = {c["id"] for c in subscribers}
    report = w.add("performance", "RPT-41", "Demo invitation · delivery report", "Available",
                   links=[row, "BR-41"], delivered=len(subscribers), opens=len(delivered - {"CRM-416"}),
                   clicks=len(delivered & {"CRM-411", "CRM-415"}), conversions=int("CRM-411" in delivered),
                   formula="Unique click rate = clicks ÷ delivered × 100.")
    if "CRM-411" in delivered:
        w.emit("marketing.form", report, contact_id="CRM-411", score=85, company_size=115,
               source="Newsletter · demo request", intent="Team demo")
    w.mail("manager", "Pilot results ready", "What was the unique click rate? Send the figure from Insights.",
           record_id=report["id"])


@on("marketing.form")
def inbound(w, row, data):
    key = data["contact_id"]
    if key in w.records:
        contact = w.get(key, "contact")
        w.link(row, contact)
    else:
        contact = w.add("contact", key, "Robyn Davis", "Lead", links=[row], company="Cedar House",
                        consent="Opted in", history=["Opted in via demo form"], permission="Private")
    fields = contact["fields"]
    w.change(contact, "MQL", score=data["score"], size=data["company_size"], intent=data["intent"],
             source=data["source"], history=[*fields["history"], "Form submitted · demo confirmation sent",
                                            "Initial rule · MQL sent to Sales"], sales_owner="Imani Shah")
    w.project("sent", to_name=contact["title"], subject="Your demo request",
              body="Thank you for your interest in the workflow demo. Our team will be in touch.", record_id=key)
    w.chat("manager", f"Sales received {key} from {data['source']}. Check the handoff in Contacts.", record_id=key)


@operation("performance", "report", "Send pilot report", ("Available",),
           Input("rate", "Unique click rate (%)", "percent"), when=lambda w, row: w.day == 1)
def report(w, row, rate):
    fields = row["fields"]
    actual = round(100 * fields["clicks"] / fields["delivered"], 2)
    valid = matches_percentage(rate, actual)
    failure = check(w, row, "Pilot results", valid, "Use deliveries as the denominator, including unopened messages.",
                    evidence="You reported clicks per delivered email.")
    if failure:
        return failure
    w.change(row, "Reported", click_rate=actual)
    w.change(w.get("BR-41"), "Completed")
    w.project("sent", to_name=w.name("manager"), subject="EM-41 · pilot report",
              body=f"{actual:g}% unique click rate. {fields['conversions']} demo request.", record_id=row["id"])
    w.finish(w.get("EM-41"), "Tested, approved, sent and reported the consented demo pilot.")


def diagnose(w):
    page = w.add("web_form", "FORM-42", "Demo request · paid traffic", "Alert", links=["BR-41"],
                 destination=PAGE, update_due="12:00",
                 metrics=[{"window": "Monday", "clicks": 240, "submissions": 24, "leads": 24},
                          {"window": "Tuesday", "clicks": 240, "submissions": 24, "leads": 2}],
                 release="10:10 · CRM added a required company_size field",
                 form_fields="email, company, role", tag="page_view and form_submit active")
    w.brief(page, "Trace the missing demo requests", "Use Insights to compare clicks, form events and CRM "
            "leads. Inspect the trace, open a Web ticket and add reproduction steps in Service desk. "
            "Verify the fix with a fresh test submission and close the ticket.", "14:00")
    w.mail("client", "Clicks look steady", "Our paid ads have the same traffic. Why are requests missing?",
           record_id=page["id"])


@operation("web_form", "trace", "Inspect submission", ("Alert",))
def trace(w, row):
    w.change(row, "Investigating", trace="POST /demo · 422 · company_size required · CRM write cancelled")


@operation("web_form", "ticket", "Raise Web ticket", ("Investigating",),
           choice("cause", "Root cause", ("Ad targeting changed", FAULT, "Missing analytics tag")),
           Input("missing", "Lost requests", "number"))
def ticket(w, row, cause, missing):
    last = row["fields"]["metrics"][-1]
    failure = check(w, row, "Form diagnosis", cause == FAULT and missing == last["submissions"] - last["leads"],
                    "Compare the submission count with CRM writes and inspect the response.",
                    evidence="You traced missing leads to a required CRM field.")
    if failure:
        return failure
    office.create_ticket(w, "Restore the demo form", "Incident", "Team", "High", row["fields"]["trace"],
                         key="WEB-42", group="Web engineering", links=[row])
    w.change(row, "Awaiting fix", ticket="WEB-42")


@on("service.completed")
def fixed(w, row, data):
    if row["id"] == "WEB-42" and w.career == "marketing":
        form = w.get("FORM-42")
        if form["status"] == "Awaiting fix":
            intents.extend_handover(w, form)
            w.change(form, "Retest", form_fields="email, company, role, company_size",
                     trace="200 · company size mapping restored. Run a fresh submission.")


@operation("web_form", "verify", "Run test submission", ("Retest",),
           choice("size", "Cedar House · 8 people", ("1–10", "11–50", "51+")))
def verify(w, row, size):
    require(size == "1–10", "Check the company size before testing the CRM mapping.")
    require(w.get("WEB-42")["status"] in ("Resolved", "Closed"), "Wait for Web engineering to resolve the ticket.")
    w.emit("marketing.form", row, contact_id="CRM-421", company_size=8, score=35,
           intent="Individual trial", source="Paid search · demo request")
    w.change(row, "Recovered", trace="201 · CRM-421 · confirmation queued", recovery="24 forms · 24 CRM writes")


@operation("web_form", "report", "Confirm recovery", ("Recovered",))
def confirm(w, row):
    require(w.get("WEB-42")["status"] == "Closed", "Close WEB-42 after checking CRM-421.")
    w.change(row, "Verified")
    w.project("sent", to_name=w.name("client"), subject="Form recovery",
              body="We restored the field mapping and verified 24 CRM writes from 24 new submissions.", record_id=row["id"])
    w.finish(row, "Diagnosed the lead drop, raised WEB-42 and verified the CRM and automation handoff.")


def qualify(w):
    for key, size, intent, score in (("CRM-411", 115, "Team demo", 85), ("CRM-421", 8, "Individual trial", 35)):
        if key not in w.records or w.get(key)["status"] != "MQL":
            with w.acting("manager"):
                w.emit("marketing.form", w.get("BR-41"), contact_id=key, company_size=size, intent=intent,
                       score=score, source="Manager handover · demo enquiry")
    withdrawal = w.get("CRM-413")
    w.change(withdrawal, consent="Withdrawal requested", request="Please take me off all marketing emails.",
             history=[*withdrawal["fields"]["history"], "Verified unsubscribe request · newsletter"])
    w.mail("teammate", "Unsubscribe request · CRM-413", "The preference centre blocked further sends. "
           "Please update Contacts before activating the nurture rule.", record_id=withdrawal["id"])
    rule = w.add("automation", "FLOW-43", "Demo lead qualification", "Review", links=["CRM-411", "CRM-421"],
                 live_rule="Every demo request becomes an MQL.",
                 proposal="Sales accepts team demos at 70 points or more. Lower scores stay in email nurture.",
                 scoring="Company fit up to 50 · intent up to 35 · activity up to 15.")
    w.change(w.get("CRM-421"), "Rejected by Sales", feedback="Personal use only. Please nurture.")
    w.brief(rule, "Agree a qualification rule", "Record the CRM-413 opt-out and review the two leads in Contacts. "
            "Propose the Sales threshold "
            "and test both routes. After approval, activate the rule and reconcile the pipeline in Insights.", "15:00")
    w.mail("manager", "Sales returned CRM-421", "Imani wants team enquiries only. Keep individual trials "
           "in nurture and send her the revised pipeline.", record_id=rule["id"])


def suppress(w, row):
    w.change(row, consent="Opted out", workflow="Suppressed",
             history=[*row["fields"]["history"], "All marketing emails suppressed"])
    w.link(row, w.get("FLOW-43"))


@operation("contact", "preference", "Update consent", ("Subscriber",),
           choice("scope", "Email preference", ("Pause for a week", SUPPRESS, "Keep product updates")),
           when=lambda w, row: row["fields"]["consent"] == "Withdrawal requested")
def preference(w, row, scope):
    failure = check(w, row, "Withdrawal of consent", scope == SUPPRESS,
                    "Match the scope of the verified request. Keep the suppression record.",
                    evidence="You honoured the withdrawal across marketing lists.")
    if failure:
        return failure
    suppress(w, row)


@operation("automation", "propose", "Test routing rule", ("Review", "Rejected"),
           choice("rule", "MQL condition", ("Every form", HANDOFF, "Score of at least 30")),
           choice("sales", "Send to Sales", ("CRM-411", "CRM-421", "Both")),
           choice("nurture", "Send to nurture", ("CRM-411", "CRM-421", "Both")))
def propose(w, row, rule, sales, nurture):
    contacts = [c for c in w.linked(row, "contact") if "intent" in c["fields"]]
    qualified = [c["id"] for c in contacts if c["fields"]["intent"] == "Team demo" and c["fields"]["score"] >= 70]
    valid = rule == HANDOFF and qualified == [sales] and {sales, nurture} == {c["id"] for c in contacts}
    advice = "Compare intent and score for each contact. Retain low-intent enquiries in nurture."
    check(w, row, "Lead routing", valid, advice, evidence="The new rule separates team demos from individual trials.")
    w.change(row, proposed=rule, sales=sales, nurture=nurture)
    w.review(row, approved="Agreed", decline="" if valid else advice, seconds=6)


@on("marketing.qualified")
def preview(w, row, data):
    w.chat("manager", "Sales agreed the test split. Publish the rule, then check what lands in pipeline.",
           record_id=row["id"])


@operation("automation", "activate", "Activate rule", ("Agreed",))
def activate(w, row):
    fields = row["fields"]
    lead, nurture = w.get(fields["sales"]), w.get(fields["nurture"])
    require(w.get("CRM-413")["fields"]["consent"] == "Opted out", "Apply the CRM-413 opt-out in Contacts first.")
    require(nurture["fields"]["consent"] == "Opted in", "Consent changed. Check the nurture list.")
    w.change(nurture, "Lead", sales_owner="Unassigned", workflow="Starter guide · email nurture",
             history=[*nurture["fields"]["history"], "Returned to nurture · guide scheduled"])
    w.change(lead, "SQL", history=[*lead["fields"]["history"], "Sales accepted · qualification call"])
    w.change(row, "Active", live_rule=fields["proposed"])
    w.later(5, "marketing.pipeline", row, actor="manager")


@on("marketing.pipeline")
def pipeline(w, row, data):
    if row["status"] != "Active":
        return
    lead = w.get(row["fields"]["sales"])
    nurture = w.get(row["fields"]["nurture"])
    if nurture["fields"]["consent"] == "Opted in":
        w.project("sent", to_name=nurture["title"], subject="Your workflow starter guide",
                  body="Start your trial by creating a workflow, assigning a reviewer and running a test request.",
                  record_id=nurture["id"])
        w.change(nurture, history=[*nurture["fields"]["history"], "Starter guide delivered"])
    deal = w.add("deal", "DEAL-43", "Fen Works · 15 seats", "Discovery", "manager", links=[row, lead],
                 sales_owner=lead["fields"]["sales_owner"], seats=15, annual_price=240, currency="GBP")
    w.change(lead, "Opportunity", history=[*lead["fields"]["history"], "Deal created · DEAL-43"])
    w.change(row, "Reconcile", opportunities=1)
    w.chat("manager", "Imani qualified the team demo. Can you confirm the annual pipeline value?", record_id=deal["id"])


@operation("automation", "reconcile", "Report pipeline", ("Reconcile",),
           Input("value", "Annual pipeline (£)", "money"))
def reconcile(w, row, value):
    deal = w.get("DEAL-43")
    valid = value == deal["fields"]["seats"] * deal["fields"]["annual_price"]
    failure = check(w, row, "Pipeline value", valid, "Use annual seat price times seats for qualified deals only.",
                    evidence="You linked the opportunity back to its original campaign.")
    if failure:
        return failure
    w.change(deal, annual_value=value)
    w.change(row, "Live", pipeline_gbp=value)
    w.project("sent", to_name="Imani Shah · Sales", subject="Lead routing live",
              body=f"One qualified team opportunity worth £{value:,.2f} annually. Individual trials enter nurture.",
              record_id=row["id"])
    w.finish(row, "Agreed the new Sales rule, tested the nurture route and reported qualified pipeline.")
