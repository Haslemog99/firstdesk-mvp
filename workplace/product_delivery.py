"""Sync the Growth backlog, release flag and customer updates with Trailmap."""
from decimal import Decimal
import re

from tool_dispatch import Input, choice, memo, operation, require
from . import assistants, intents
from .decisions import check
from .engine import on


SPRINT = "Growth 18"
REVISED = "Growth 19"
POLICY = "Pause if any segment loses at least 5 percentage points. Retest on the control before closing."
MOBILE = "Mobile web"
DEFECT = "Keyboard covers payment confirmation"
ACTION = "Test checkout at small viewports with the keyboard open"


def matches_percentage(reported, measured):
    """Allow rounding to one decimal place. Publish the measured value."""
    return abs(Decimal(str(reported)) - Decimal(str(measured))) <= Decimal("0.05")


@on("work.delegated")
def request_handover(w, row, data):
    if w.career != "pm" or row["id"] not in intents.PRODUCT_UPDATES:
        return
    sender = intents.PRODUCT_UPDATES[row["id"]][0]
    due = row["fields"]["update_due"]
    if w.clock < due:
        with w.acting(sender):
            intents.apply(w, {"action": "assign_task", "record_id": row["id"], "day": w.day, "time": due},
                          intents.offers(w, sender), automatic=True)


@on("assignment.changed")
def escalate_handover(w, row, data):
    if (w.career != "pm" or row["status"] != "Overdue" or row["fields"].get("escalated")
            or data["reason"] != "manager check-in"):
        return
    sender = row["fields"]["_sender"]
    if sender != "manager" and any(key in row["links"] for key in ("SP-18", "RISK-18")):
        with w.acting(sender):
            intents.apply(w, {"action": "escalate", "record_id": row["id"]},
                          intents.offers(w, sender), automatic=True)


def pending_updates(w, row):
    sender = intents.PRODUCT_UPDATES[row["id"]][0]
    return [item for item in w.linked(row, "assignment")
            if item["status"] != "Done" and item["fields"]["_sender"] == sender]


@on("evidence.ready")
def confirm_handover(w, row, data):
    if w.career == "pm" and row["id"] in intents.PRODUCT_UPDATES:
        for item in pending_updates(w, row):
            w.change(item, "Done", handover=row["receipt"]["summary"])
            w.emit("assignment.changed", item, reason="update sent")


def cover_handover(w, row):
    for item in pending_updates(w, row):
        if item["owner"] == "you":
            intents.apply(w, {"action": "reassign", "record_id": item["id"], "owner": "teammate"},
                          intents.offers(w, "manager"), automatic=True)


@on("product.scoped")
def backlog(w, spec, data):
    feature = w.get("RM-503")
    w.change(feature, "Planned", scope=spec["fields"]["scope"])
    w.change(w.get("RM-506"), "Not now", rationale="Validate the renewal need before estimating a date.")
    for key, title, points, criteria in (
        ("GR-71", "Track a workflow creation", 2, "One workflow_created per successful save, including retries."),
        ("GR-72", "Show a starter template", 3, spec["fields"]["acceptance"]),
    ):
        w.add("story", key, title, "Backlog", "teammate", links=[feature, spec, "DS-53"],
              points=points, acceptance=criteria, team="Activation")
    w.chat("teammate", f"{spec['id']} synced to the board. Tracking needs to land before the template goes live.",
           channel="#growth", record_id="GR-71")


def plan(w, spec):
    export = w.add("story", "GR-73", "Investigate export formats", "Backlog", "client",
                   links=["RM-506"], points=3, team="Growth", acceptance="Interview the renewal champion.")
    sprint = w.add("sprint", "SP-18", SPRINT, "Refinement", links=[spec, "GR-71", "GR-72", export],
                   capacity=5, goal="Test the template with complete event coverage.",
                   constraint="GR-72 depends on tracking in GR-71. Schedule GR-71 first, then GR-72.")
    w.brief(sprint, "Refine the Growth sprint", "Check the approved requirements and story estimates in Delivery. "
            "Sequence the work within capacity, get approval and record the decision for Sales.", "13:00")
    w.mail("client", "Can we fit Meridian in?", "The CEO asked about bulk export. Can we fit it into this "
           "sprint? I need to know what to say to Customer Success.", record_id=sprint["id"])


def candidates(w, row):
    return [item["id"] for item in w.linked(row, "story")]


@operation("sprint", "plan", "Propose sprint", ("Refinement", "Rejected"),
           choice("first", "First story · tracking must precede the template", candidates),
           choice("second", "Second story", candidates),
           choice("tradeoff", "Sales position", ("Promise export this sprint", "Offer discovery without a date")))
def propose(w, row, first, second, tradeoff):
    require(first != second, "Choose two distinct stories.")
    total = sum(w.get(item, "story")["fields"]["points"] for item in (first, second))
    correct = (total <= row["fields"]["capacity"] and (first, second) == ("GR-71", "GR-72")
               and tradeoff == "Offer discovery without a date")
    reason = "Start with instrumentation, include the approved template and avoid committing the export."
    check(w, row, "Sprint sequencing", correct, reason, evidence="The plan respects capacity and the event dependency.")
    w.change(row, proposed=[first, second], points=total, sales=tradeoff)
    w.review(row, approved="Approved", decline="" if correct else reason, seconds=6)


def commit(w, row):
    for key in ("GR-71", "GR-72"):
        story = w.get(key)
        w.change(story, "In progress" if key == "GR-71" else "Ready", sprint=SPRINT)
    w.change(w.get("RM-503"), "In progress", target=SPRINT)
    w.change(row, "Active", approver=w.name("manager"), committed=["GR-71", "GR-72"], points=5)
    w.emit("product.brief", row, audience="Sales and Customer Success",
           body="All five points are reserved for activation and measurement. Offer Meridian a scoping call. "
                "Export has no committed delivery date.")


@on("product.brief")
def notify(w, row, data):
    if w.actor == "you":
        w.project("sent", to_name=data["audience"], subject=row["id"] + " · " + row["title"],
                  body=data["body"], record_id=row["id"])
    w.change(row, audience=data["audience"], bulletin=data["body"])
    w.chat("client", f"Received the update for {row['id']}. We'll use it in the next account call.", record_id=row["id"])


@operation("sprint", "publish", "Publish sprint plan", ("Approved",))
def publish(w, row):
    commit(w, row)
    w.finish(row, "Planned five points with tracking first and confirmed the export trade-off to Sales.")


def delay(w):
    sprint = w.get("SP-18")
    if sprint["status"] != "Active":
        with w.acting("manager"):
            cover_handover(w, sprint)
            commit(w, sprint)
            w.change(sprint, owner="manager", note="Lead published the plan at cut-off.",
                     proposed=["GR-71", "GR-72"], sales="Offer discovery without a date")
            w.mail("manager", "Planning cut-off", "I published the baseline plan. Please review today's "
                   "dependency before we give Sales an update.", record_id=sprint["id"])
    w.change(w.get("GR-71"), "Blocked", dependency="Event schema v4 · available at the start of Growth 19")
    w.change(w.get("GR-72"), "Blocked", dependency="GR-71")
    w.change(w.get("RM-503"), "At risk", blocker="GR-71")
    w.change(sprint, "At risk")
    risk = w.add("slip", "RISK-18", "Event contract slipped", "Open", links=["GR-71", "GR-72", "RM-503", sprint],
                 impact="The template cannot launch without a working measurement event.", update_due="11:30")
    w.brief(risk, "Replan the blocked release", "Check Engineering's dependency in Delivery. Identify the root blocker, "
            "move the affected work together and brief Sales and Customer Success after approval.", "12:30")
    w.chat("teammate", "Schema v4 missed the freeze. Both activation tickets are blocked. "
           "Please propose the earliest possible sprint by 11:30.", record_id="GR-71")


@operation("slip", "move", "Request new target", ("Open", "Rejected"),
           choice("blocker", "Root blocker", ("GR-72", "GR-71", "GR-73")),
           choice("target", "Earliest feasible sprint", (SPRINT, REVISED, "Growth 20")),
           choice("scope", "Move", ("Template only", "Both activation stories", "Export and template")))
def move(w, row, blocker, target, scope):
    correct = blocker == "GR-71" and target == REVISED and scope == "Both activation stories"
    advice = "Trace both dependencies back to the event schema and move the work together when it is available."
    check(w, row, "Release timing", correct, advice, evidence="You protected tracking and revised the target sprint.")
    w.change(row, root_blocker=blocker, requested=target, scope=scope)
    w.review(row, approved="Replanned", decline="" if correct else advice, seconds=6)


@operation("slip", "brief", "Brief account teams", ("Replanned",),
           choice("audience", "Recipients", ("Sales only", "Sales and Customer Success", "Engineering")))
def brief(w, row, audience):
    require(audience == "Sales and Customer Success", "Include both account teams.")
    w.emit("product.brief", row, audience=audience, body=f"Schema v4 is delayed. Both stories now target "
           f"{row['fields']['requested']}, subject to integration testing. Please hold launch promises.")
    w.change(row, "Communicated")
    w.finish(row, "Synced the revised roadmap, sprint and account-team update.")


@on("review.approved")
def sync(w, row, data):
    if row["kind"] == "slip":
        reschedule(w, row)
        w.chat("teammate", "The board and roadmap now agree. Can you update the account teams?", record_id=row["id"])
    elif row["kind"] == "rollout":
        w.change(row, exposure_pct=0, approver=w.name(data["reviewer"]))
        w.change(w.get("RM-502"), "Paused", rollout="Control only")
        w.change(w.get("GR-74"), "In progress")
        w.later(5, "product.recovery", row, actor="teammate")


def reschedule(w, row):
    target = row["fields"]["requested"]
    # Approval releases the account briefing. Only the lead can move the
    # handover. The scored 12:30 cut-off stays independent of model proposals.
    if row["day"] == w.day and w.clock < row["due"]:
        with w.acting("manager"):
            for item in pending_updates(w, row):
                intents.apply(w, {"action": "set_deadline", "record_id": item["id"],
                                  "day": w.day, "time": row["due"]}, intents.offers(w, "manager"), automatic=True)
        w.change(row, update_due=row["due"])
    for story in w.linked(row, "story"):
        w.change(story, "Deferred", sprint=target)
    w.change(w.get("SP-18"), "Replanned", committed=[], points=0)
    w.add("sprint", "SP-19", target, "Scheduled", "teammate", links=[row, "GR-71", "GR-72", "RM-503"],
          capacity=5, committed=["GR-71", "GR-72"], points=5, dependency="Event schema v4")
    w.change(w.get("RM-503"), "Planned", target=target, rationale="Schema dependency moved both stories.",
             account_update_by=f"Day {row['day']} · {row['due']}")


def launch(w):
    risk = w.get("RISK-18")
    if risk["status"] != "Communicated":
        with w.acting("manager"):
            cover_handover(w, risk)
            if risk["status"] != "Replanned":
                w.change(risk, "Replanned", requested=REVISED, root_blocker="GR-71", scope="Both activation stories")
                reschedule(w, risk)
            w.change(risk, "Taken over", owner="manager", note="Account update cut-off passed.")
            w.mail("manager", "I sent the revised target", "I briefed both account teams about Growth 19. "
                   "Focus on the checkout pilot this morning.", record_id=risk["id"])
    card = w.add("feature", "RM-502", "Single-step checkout", "Launched", "teammate",
                 theme="Conversion", rollout="25% · approved pilot", owner_team="Payments")
    rollout = w.add("rollout", "FLAG-52", "Checkout pilot", "Live", links=[card], exposure_pct=25,
                    rule=POLICY, fallback="Three-step checkout")
    w.emit("product.launched", rollout)


@on("product.launched")
def measure(w, row, data):
    w.add("funnel", "FUN-52", "Checkout completed · first hour", "Alert", "teammate", links=[row, "RM-502"],
          window="Matched cohorts · payment step to purchase", threshold=POLICY, cohorts=[
              {"segment": "Desktop", "visits": 400, "control": 280, "pilot": 284},
              {"segment": MOBILE, "visits": 250, "control": 175, "pilot": 145},
          ])
    assistants.exercise(w, "Scout", "Check the mobile launch update", "FUN-52", ["window", "cohorts"],
                        "Mobile web recorded 154 purchases in the pilot. Use that count in the Support briefing.",
                        "145", mistake="154", impact="That transposes the pilot total and understates lost orders.",
                        surface=row["id"], brief=("check", "support", "funnel"))
    w.mail("client", "Should launch copy go out?", "Marketing has paused the announcement. Support needs a "
           "workaround if the checkout pilot is causing the conversion alert.", record_id=row["id"])
    w.brief(row, "Investigate the checkout pilot", "Check each segment in Analytics, inspect a session and file a bug. "
            "Use the rollout rule in Delivery, verify recovery, then publish the launch update and retrospective.",
            "11:00")


@operation("funnel", "inspect", "Inspect session", ("Alert", "Investigating"),
           choice("segment", "Device segment", ("Desktop", MOBILE)))
def inspect(w, row, segment):
    cohort = next(item for item in row["fields"]["cohorts"] if item["segment"] == segment)
    steps = ["00:02 · Enter payment details", "00:09 · Open keyboard", "00:14 · Confirm below visible area",
             "00:28 · Abandon checkout"] if segment == MOBILE else ["00:02 · Enter details", "00:16 · Receipt displayed"]
    w.change(row, "Investigating", segment=segment, replay=steps,
             control_pct=round(100 * cohort["control"] / cohort["visits"], 2),
             pilot_pct=round(100 * cohort["pilot"] / cohort["visits"], 2))


@operation("funnel", "file", "File regression", ("Investigating",),
           Input("drop", "Conversion drop (percentage points)", "percent"),
           choice("cause", "Observed problem", ("Missing template", DEFECT, "Card issuer timeout")))
def file_bug(w, row, drop, cause):
    fields = row["fields"]
    measured = round(fields["control_pct"] - fields["pilot_pct"], 2)
    correct = fields["segment"] == MOBILE and cause == DEFECT and matches_percentage(drop, measured)
    failure = check(w, row, "Funnel analysis", correct,
                    "Use the affected session and subtract the pilot conversion rate from the control.",
                    evidence="The defect reproduces the mobile drop in completed checkouts.")
    if failure:
        return failure
    w.add("story", "GR-74", cause, "Triage", "teammate", links=[row, "FLAG-52", "RM-502"],
          team="Payments", priority="High", reproduction=fields["replay"], drop_pp=measured,
          acceptance="Payment action stays visible when the keyboard opens.")
    w.change(row, "Reported")
    w.change(w.get("FLAG-52"), "Investigated", loss_pp=measured)
    w.chat("teammate", "I can reproduce GR-74. What's your recommendation for the pilot?", record_id="FLAG-52")


@operation("rollout", "recommend", "Request rollout decision", ("Investigated", "Rejected"),
           choice("recommendation", "Recommendation", ("Increase to 50%", "Pause pilot", "Continue at 25%")))
def decide(w, row, recommendation):
    correct = recommendation == "Pause pilot"
    advice = "The mobile loss exceeds the guardrail. Contain it before continuing the pilot."
    check(w, row, "Launch decision", correct, advice, evidence="You recommended pausing while Engineering investigates.")
    w.change(row, requested=recommendation)
    w.review(row, approved="Paused", decline="" if correct else advice, seconds=6)


@on("product.recovery")
def recovery(w, row, data):
    if row["status"] != "Paused":
        return
    w.change(w.get("FUN-52"), "Monitoring", after_pause="Mobile web · 180 completions from 250 visits on control",
             recovered_visits=250, recovered_completions=180)
    w.change(row, "Verifying", sample="180 of 250 · Mobile web after pause")
    w.chat("teammate", "The control is back. Validate the new sample and tell Support what to use.", record_id=row["id"])


@operation("rollout", "close", "Publish launch update", ("Verifying",),
           Input("rate", "Recovered mobile conversion (%)", "percent"),
           choice("prevention", "Retrospective action", ("Increase traffic", ACTION, "Test on desktop only")),
           memo("summary", "How will you test mobile checkout with the keyboard open before the next pilot?"))
def close(w, row, rate, prevention, summary):
    require(mobile_check(summary),
            "Describe a check for the mobile payment step with the keyboard open.")
    report = w.get("FUN-52")
    sample = report["fields"]
    actual = round(100 * sample["recovered_completions"] / sample["recovered_visits"], 2)
    failure = check(w, row, "Recovery and prevention", matches_percentage(rate, actual) and prevention == ACTION,
                    "Calculate completions per visit and select a test that would catch this session failure.",
                    evidence="You confirmed recovery and assigned a test for the mobile keyboard.")
    if failure:
        return failure
    w.change(report, "Recovered", recovered_pct=actual)
    w.add("story", "GR-75", prevention, "Backlog", "teammate", links=[row, "GR-74"],
          team="Payments QA", retrospective=summary, acceptance="Exercise the keyboard on each supported screen size.")
    w.emit("product.brief", row, audience="Marketing and Support",
           body=f"Hold the launch. Use three-step checkout while GR-74 is open. Mobile conversion recovered to {actual}%.")
    w.change(row, "Paused · verified", recovery_pct=actual)
    w.finish(row, "Paused the pilot with approval, confirmed recovery, notified Support and Marketing and filed GR-75.")


MOBILE_DEVICE = r"\b(?:mobile(?! (?:data|networks?|signals?|connections?)\b)|phones?|small screens?|small viewports?)\b"
MOBILE_TEST = r"\b(?:check|test(?![ -]mode\b)|verify|replay|validate|exercise|confirm|ensure|simulate|include)\b"
CLOSED_KEYBOARD = r"(?:closed|hidden|dismissed|gone|disappeared)"
VISIBLE_KEYBOARD = r"(?:open|shown|visible|displayed|raised|up)\b"
KEYBOARD_TRANSITION = rf"{CLOSED_KEYBOARD} (?:and|then) {VISIBLE_KEYBOARD}"
EXCLUSION_VERB = r"\b(?:exclude|excluding|skip|avoid|never|don't|not(?: to)?|won't|no|except|without|omit|rule out)\s+"
EXCLUSION = (EXCLUSION_VERB +
             r"(?:(?:the|on|with|while|when|an?|testing|checking|using|on-screen) )*")
CHECK_TARGET = (r"(?:(?:this|that|the|these|those|same|all|both|entire|whole|following) )*"
                r"(?:flows?|plans?|scenarios?|sequences?|steps?|checks?|tests?|paths?)\b")
DEVICE_PREFIX = rf"{EXCLUSION}(?:{CHECK_TARGET} (?:on |for |using )?|{MOBILE_TEST} (?:on )?)?"
ORIENTATION = r"(?:landscape|portrait)(?: (?:mode|orientation))?"
ORIENTATION_EXCLUSION = re.compile(
    rf"{DEVICE_PREFIX}"
    rf"(?:{MOBILE_DEVICE} (?:in|using|rotated to) {ORIENTATION}|{ORIENTATION} {MOBILE_DEVICE})\b")
DESKTOP_ONLY = r"\b(?:desktop[ -]only|only (?:on )?desktop)\b"
DESKTOP_COMPARISON = re.compile(
    r"\b(?:against|versus|compared (?:to|with)|relative to) (?:an? |the |our )?"
    r"desktop[ -]only (?:baseline|benchmark|reference|screenshot)s?\b")
DEVICE_RESTRICTION = rf"(?:{DESKTOP_ONLY}|(?:do )?{DEVICE_PREFIX}(?:desktop (?:and|or) )?{MOBILE_DEVICE})"
SKIPPED_MOBILE_CHECK = re.compile(
    rf"{EXCLUSION}(?:{CHECK_TARGET} (?:on|for|using) {MOBILE_DEVICE}|"
    rf"{MOBILE_DEVICE} (?:from|for|throughout|in) {CHECK_TARGET})")
# A skipped flow governs all its steps. Skipping a single action only
# affects that action, so a later test can still set up its own device.
SKIPPED_PLAN = re.compile(
    rf"\b(?:skip|omit|avoid|exclude|don't run|do not run)(?::| {CHECK_TARGET})")
OPEN_VERB = r"(?:open|show|raise|opening|showing|raising)"
KEYBOARD_NAME = r"(?:the )?(?:on-screen )?keyboard"
OPEN_KEYBOARD_ACTION = rf"{OPEN_VERB} {KEYBOARD_NAME}\b"
KEYBOARD_OBJECT = rf"(?:{KEYBOARD_NAME}|it)"
KEYBOARD_VISIBLE = (rf"\b{KEYBOARD_NAME}[ -](?:(?:is|stays|remains|kept|is kept|both) )?"
                    rf"(?:{KEYBOARD_TRANSITION}|{VISIBLE_KEYBOARD}(?: and {KEYBOARD_NAME} {CLOSED_KEYBOARD})?)")
DISMISS_KEYBOARD = rf"(?:close|hide|dismiss|closing|hiding|dismissing) {KEYBOARD_OBJECT}\b"
KEYBOARD_CLOSED = (rf"{KEYBOARD_OBJECT} (?:to (?:close|hide|disappear|be dismissed)|"
                   rf"closes|hides|disappears|(?:(?:is|was|has|has been|had|had been) )?{CLOSED_KEYBOARD})\b")
# "Before I dismiss it" ends the current check, but the dismissal still
# applies to later steps. Adverbs alone don't establish a new instruction.
COMMITMENT = re.compile(r"(?:i|we)(?:'ll| will)\b")
SUBJECT = re.compile(r"(?:i|we)\b")
DISMISS_INSTRUCTION = (rf"(?:(?:{COMMITMENT.pattern}|{SUBJECT.pattern}) )?(?:(?:finally|afterwards?|subsequently) )?"
                       rf"(?:{DISMISS_KEYBOARD}|wait for {KEYBOARD_OBJECT}\b)")
BEFORE_CLOSE = rf"\bbefore +(?:{DISMISS_INSTRUCTION}|{KEYBOARD_CLOSED})"
BEFORE_CHECK = re.compile(rf"{BEFORE_CLOSE},? +(?=(?:(?:i|we)(?:'ll| will)? )?{MOBILE_TEST})")
# Include an automatic closure at the end of a duration ("until payment
# succeeds and the keyboard closes"). A duration with only a visibility
# qualifier still belongs to the payment instruction.
END_OF_DURATION = r"[^,;]{1,90}?(?:, *(?:(?:and|when|as) )?| (?:and|when|as) )"
UNTIL_TRANSITION = (
    rf"\buntil\b(?= +(?:{KEYBOARD_VISIBLE}|(?:{END_OF_DURATION})?{KEYBOARD_CLOSED}|"
    rf"(?:(?:i|we|you) )?(?:{OPEN_KEYBOARD_ACTION}|{DISMISS_KEYBOARD})))")
# A control label ends at a predicate or list boundary. In "enter key
# billing details", key modifies the data to be entered.
KEY_LABEL = r"[ -]key\b(?=\s*(?:$|[^\w\s]|(?:and|or|both|are|is|can|will|should|must|remain\w*|stay\w*|on|with)\b))"
DATA_ENTRY = rf"(?:type|enter(?!{KEY_LABEL})|fill in)\b"
STEP_BOUNDARY = re.compile(
    rf"\bthen\b(?! +{VISIBLE_KEYBOARD})|"
    rf"(?P<until>{UNTIL_TRANSITION})|"
    rf"(?={BEFORE_CLOSE})|"
    rf"\band +(?=(?:{COMMITMENT.pattern} )?{MOBILE_TEST})|"
    rf"(?P<coordinated>, *(?:and )?|\band\b *)"
    rf"(?={DISMISS_INSTRUCTION}|(?:{COMMITMENT.pattern} )?{DATA_ENTRY})")
PREREQUISITE = re.compile(r"\b(?:after|once|when)\b")
VISIBLE_CONDITION = re.compile(rf" +{KEYBOARD_VISIBLE} *")
# A skipped repeat doesn't change the keyboard state, but waiting for
# the same keyboard ("it") to disappear does.
NO_REPEAT = re.compile(
    rf"{EXCLUSION}(?:re-?{OPEN_VERB} {KEYBOARD_OBJECT}|"
    rf"{OPEN_VERB} {KEYBOARD_OBJECT} (?:again|a second time))\b")
EXCLUDED_TRANSITION = re.compile(
    rf"{EXCLUSION}keyboard[ -](?:is )?{KEYBOARD_TRANSITION}"
    rf".*?(?=(?:, *| and ){MOBILE_TEST}|$)")
SKIPPED_ASIDE = re.compile(
    r", *(?:skip|omit|avoid)\b[^,]*,(?= *(?:with|while|when|using)\b)")
TEST_ACTION = rf"(?:{MOBILE_TEST}|testing|checking|verifying|validating|replaying|exercising|simulating)"
EXCLUDED_ACTION = re.compile(rf"{EXCLUSION}{TEST_ACTION}\b")
EXCLUDED_TEST = re.compile(
    rf"{EXCLUDED_ACTION.pattern}|"
    r"\b(?:skip|omit|avoid|exclude)(?::| (?:the following|these|all|both|desktop)\b)|"
    rf"{EXCLUSION}keyboard\b(?![ -](?:is )?{CLOSED_KEYBOARD}\b)|"
    rf"{EXCLUSION}{OPEN_KEYBOARD_ACTION}|"
    r"\b(?:not open|never open)\b")
# Testing both states includes the open state. Waiting for a dismissal
# before the next step is a change of state instead.
KEYBOARD_CHANGE = re.compile(
    rf"(?P<opened>{KEYBOARD_VISIBLE}|\b{OPEN_KEYBOARD_ACTION})|\b{DISMISS_KEYBOARD}|\b{KEYBOARD_CLOSED}")
SKIPPED_CLOSE = re.compile(rf"{EXCLUSION}$")
# Look for the checkout step or a purchase control. Other steps also have
# buttons and confirmation messages (e.g. confirming the delivery address).
# Checking a saved method or billing details is setup, not exercising Pay.
PAYMENT_STEP = r"payments?(?! (?:methods?|options?|details|information|info|settings|preferences|setup|address)\b)"
PAYMENT_TARGET = (
    rf"\b(?:{PAYMENT_STEP}|check[ -]?out|pay|purchase|"
    r"(?:plac(?:e|ing)|submit(?:ting)?|confirm(?:ing)?|complet(?:e|ing)) (?:an? |the |my |your )?order|"
    r"order (?:submission|placement)|"
    r"""confirm(?=["'”’]?\s+(?:button|control|is|stays|remains|can be|will be|appears)\b))\b""")
# "Without the Pay button disappearing" rules out a display failure,
# whereas "without placing the order" rules out the purchase action.
VISIBILITY_LOSS = (r"(?: (?:button|control|link))? (?:disappearing|vanishing|"
                   r"(?:being|getting) (?:hidden|covered|obscured|cut off))\b")
TRANSACTION = (r"(?:(?:an?|any|the|my|your) )?(?:(?:real|actual|live) )?"
               r"(?:payments?|charges?|orders?|purchases?)\b")
# "Confirm" can mean authorise a transaction or verify a claim about it.
# Read the whole clause: a method can occur *before* the predicate, as in
# "confirm payment through the wallet works".
# Keep coordinated methods ("credit or debit card") and consequences
# ("charge the card and send a receipt") together until a new instruction.
INSTRUCTION_PREFIX = r"(?:(?:i|we)(?:'ll| will)? |(?:just|also|instead|[a-z]+ly) )*"
NEXT_INSTRUCTION = (
    rf"{INSTRUCTION_PREFIX}(?:{TEST_ACTION}\b|{EXCLUSION_VERB}|{OPEN_KEYBOARD_ACTION}|{DISMISS_INSTRUCTION}|"
    rf"on (?:a |the )?{MOBILE_DEVICE})")
# An exception naming a method still qualifies the transaction, even if
# the wallet's name ends in "Pay". An excluded check starts a new action.
METHOD_PREFIX = r"except (?:via|using|through|by|with) "
KEYBOARD_METHOD = re.compile(
    rf"({TRANSACTION} {METHOD_PREFIX})(?:an? )?{KEYBOARD_NAME}(?:'s)? (?:enter|return) key\b")
METHOD_EXCEPTION = rf"{METHOD_PREFIX}(?!(?:an? |the )?(?:{MOBILE_DEVICE}|{KEYBOARD_NAME}\b))"
CHARGE_SAFEGUARD = re.compile(
    rf"(?:{EXCLUSION_VERB}|\b(?:skipping|omitting|avoiding) )"
    r"(?:(?P<confirm>confirm(?:ing)?)|mak(?:e|ing)|submit(?:ting)?|complet(?:e|ing)|authori[sz](?:e|ing)) "
    rf"{TRANSACTION}(?P<tail>[^,;:.!?\n]*?)"
    rf"(?=$|[,;:.!?\n]|\b(?:then|but|before|after|while|when|until|keyboard)\b|(?!{METHOD_EXCEPTION}){EXCLUSION_VERB}|"
    rf"\b(?:and|or) +{NEXT_INSTRUCTION})")
# A directly attached verb ("payment reaches ...") describes a claim.
# A method or coordinated phrase needs a shared predicate to do the same:
# "payment and shipping work" differs from "payment and take a screenshot".
CHARGE_MODIFIERS = re.compile(r"^(?:\s+(?:ever|again|today|(?:right )?now|(?:just )?yet|[a-z]+ly)\b)+")
# A payment role ("as a guest") stays with the predicate. A financial
# consequence ("as a live card would be charged") starts an explanation.
CHARGE_CONSEQUENCE = (
    r"(?:[\w'-]+ ){1,8}(?:(?:would|could|might|may|will|can|must) (?:actually |also |still )?"
    r"(?:(?:be|get) )?(?:charge|debit|bill|cost|transfer|deduct)\w*|(?:is|gets) (?:charged|debited|billed))\b")
CHARGE_REASON = re.compile(
    r"\b(?:because|since|otherwise|lest|if|unless|in case|given that|due to|so|to avoid|to prevent|"
    rf"as (?=(?:it|this|that|we|i|you|(?:the|a|an) (?:payment|transaction|charge|order|purchase))\b|"
    rf"{CHARGE_CONSEQUENCE}))\b")
CHARGE_CONTEXT = re.compile(
    rf"{METHOD_EXCEPTION}|"
    r"(?:as|at|by|during|for|from|in|into|on|over|through|throughout|to|under|via|with|without|using|within|outside|"
    r"across|against|between|beyond|off|out of|instead of|regardless of|and|or)\b")
PAYMENT_PREDICATE = re.compile(
    r"\b(?:is|are|was|were|will|would|can|could|should|does|do|has|have|must|"
    r"works?|functions?|succeeds?|fails?|completes?|process(?:es)?|goes|go through|opens?|loads?|appears?|"
    r"remains?|stays?|shows?|responds?|fits?|renders?|pass(?:es)?|disappears?|reach(?:es)?|returns?)\b")
# "Pass notes" and "return to the cart" can be instructions or part
# of the subject of "both work". Skip just the possible imperative,
# then keep looking for a shared predicate up to any reported speech.
COORDINATED_VERB = re.compile(
    rf"\b(?:and|or) +{INSTRUCTION_PREFIX}(?:go through|pass|process|open|load|show|return)\b")
REPORTED_OBSERVATION = re.compile(
    rf"\b(?:and|or) +{INSTRUCTION_PREFIX}"
    r"(?:record|save|send|take|share|report|write(?: down)?|note|tell|explain|describe|document|"
    r"capture|log|summari[sz]e|show|pass)\b"
    r"(?: (?!and\b|or\b|both\b)[\w'-]+)*? "
    r"(?:what|whether|how|why|where|which|that|who|showing|if|it|the (?:button|pay|payment|screen))\b")


def remove_charge_safeguard(match):
    if match["confirm"]:
        # A consequence of authorising the charge is not a claim to verify.
        qualifier = CHARGE_REASON.split(match["tail"], maxsplit=1)[0]
        qualifier = REPORTED_OBSERVATION.split(qualifier, maxsplit=1)[0]
        tail = CHARGE_MODIFIERS.sub("", qualifier).strip()
        if tail and (not CHARGE_CONTEXT.match(tail) or PAYMENT_PREDICATE.search(COORDINATED_VERB.sub(" ", tail))):
            return match[0]
    # A wallet name containing "Pay" is part of the safeguard, not a second check.
    return " "


SKIPPED_PURCHASE = re.compile(
    rf"{EXCLUSION}(?:(?:test|check|verify|use|using|click|clicking|tap|tapping) (?:the )?)?"
    r"(?:(?:actual|real) )?"
    rf"{PAYMENT_TARGET}(?!{VISIBILITY_LOSS})")
# Excluding payment qualifies the whole checkout check, even when it
# follows a keyboard transition. Skipping a test of the actual payment
# excludes coverage. Avoiding an actual charge while testing does not.
PAYMENT_EXCLUSION = (
    rf"(?:{EXCLUSION}|\b(?:skipping|omitting|avoiding) )"
    rf"(?:(?:{TEST_ACTION}|confirming) (?:(?:that|whether|if) )?"
    rf"(?:(?:the|an?|any|my|your) )?(?:(?:actual|real|live) )?)?"
    rf"(?:(?:the|mobile) )*"
    rf"(?:{PAYMENT_STEP}|pay|check[ -]?out)\b(?!{VISIBILITY_LOSS})")
# Both "skip desktop payment" and "skip payment on desktop" govern
# that device through the next action. A comma may still list skips.
DESKTOP_EXCLUSION = re.compile(
    rf"(?:{DEVICE_PREFIX}(?:coverage (?:on |for )?)?|"
    rf"{PAYMENT_EXCLUSION} (?:{CHECK_TARGET} )?(?:on|for|using) (?:a |the )?)"
    rf"desktop\b(?! (?:and|or) {MOBILE_DEVICE})"
    rf".*?(?=\s+and (?:{MOBILE_TEST}|{OPEN_KEYBOARD_ACTION}|on (?:a )?{MOBILE_DEVICE}|{EXCLUSION})|"
    rf"{STEP_BOUNDARY.pattern}|{DEVICE_RESTRICTION}|$)")
# "Instead" can redirect the student to any action, including data entry.
# A trailing "instead" before a connector or qualifier ends no flow.
REDIRECTION = r"instead(?=[, ]+(?!(?:then|and|with|while|when|as|using|of|during|at|under|before|after)\b)[a-z])"
PLAN_BOUNDARY = re.compile(
    r"[!?;\n]|(?<!\d)\.|\.(?!\d)|"
    rf"\b(?:but|however|{REDIRECTION})\b"
    rf"(?![, ]*(?:{DEVICE_RESTRICTION}|(?:do )?{PAYMENT_EXCLUSION}))")
PAYMENT_CHECK = re.compile(rf"{MOBILE_TEST}.{{1,90}}{PAYMENT_TARGET}")
# A trailing instruction not to test a different field cannot supply
# coverage or undo a completed payment check. Keep exclusions about the
# check itself, including its device and keyboard conditions.
CHECK_REFERENCE = re.compile(
    rf"{PAYMENT_TARGET}|{MOBILE_DEVICE}|\b(?:keyboard|it|this|that|anything|everything)\b|{CHECK_TARGET}")


def limit_check(step):
    excluded = EXCLUDED_ACTION.search(step)
    if excluded and not CHECK_REFERENCE.search(step, excluded.end()):
        return step[:excluded.start()]
    return step


# A bare "after the test" refers to the current check. When the writer
# names the object of the check, it must be the purchase step itself.
TEST_COMPLETION = (
    r"(?:(?:is|has been|was) (?:complete|completed|finished|done|over)|"
    r"(?:has )?(?:finished|ended|completed)|finishes|ends|completes)")
POST_TEST_DISMISSAL = re.compile(
    rf"{DISMISS_INSTRUCTION} (?:afterwards?\b|after (?:the |my |our )?"
    rf"(?:(?:(?:testing|checking|verifying) (?:the )?)?{PAYMENT_TARGET}|"
    rf"(?:test|check|verification|testing|checking)(?: {TEST_COMPLETION})? *(?=$|,|\band\b|\bthen\b)))")


def payment_steps(plan):
    """Keep the prerequisites of a check together until the next instruction."""
    start = 0
    deferred = None
    for boundary in STEP_BOUNDARY.finditer(plan):
        step = plan[start:boundary.start()]
        # "Check until" ends the check before the transition. "Wait
        # until" changes the keyboard state before the next check.
        if boundary["until"] and (not PAYMENT_CHECK.search(step) or re.search(r"\bwait(?:ing)? +$", step)):
            continue
        # "And I'll close it" promises a new action. "And I close it"
        # can still be part of an earlier conditional list.
        if boundary["coordinated"] and not (COMMITMENT.match(plan, boundary.end())
                                            or POST_TEST_DISMISSAL.match(plan, boundary.end())):
            check = PAYMENT_CHECK.search(step)
            condition = check and PREREQUISITE.search(step, check.end())
            # Only a standalone visibility condition completes the check.
            # "After I verify the keyboard is visible, type and dismiss it"
            # lists prerequisites, including the dismissal.
            if condition and (SUBJECT.match(plan, boundary.end())
                              or not VISIBLE_CONDITION.fullmatch(step, condition.end())):
                continue
        yield step
        if deferred:
            yield deferred[0]
            deferred = None
        start = boundary.end()
        # "Before it closes, verify payment" starts a new instruction.
        # In "enter the address before it closes, verify payment", the
        # closure belongs to address entry and precedes payment.
        if not step.strip() or re.search(r"(?:[,:—–-]|\band)\s*$", step):
            deferred = BEFORE_CHECK.match(plan, start)
            if deferred:
                start = deferred.end()
    yield plan[start:]
    if deferred:
        yield deferred[0]


def checks_mobile_payment(plan):
    """Carry device and keyboard setup forward to the check within one flow."""
    # A device restriction on the proposed check applies to the check itself,
    # even if the writer adds it after describing all of the steps.
    if SKIPPED_MOBILE_CHECK.search(plan):
        return False
    plan = DESKTOP_EXCLUSION.sub("", plan)
    # A skip heading governs the sequence after it, never an earlier check.
    affirmative = SKIPPED_PLAN.split(plan, maxsplit=1)[0]
    if re.search(PAYMENT_EXCLUSION, affirmative):
        return False
    phone = keyboard = False
    for instruction in payment_steps(affirmative):
        instruction = EXCLUDED_TRANSITION.sub("", instruction)
        step = limit_check(NO_REPEAT.sub(" ", SKIPPED_ASIDE.sub(" ", instruction)))
        if re.search(DEVICE_RESTRICTION, instruction) or EXCLUDED_TEST.search(step):
            phone = keyboard = False
            continue
        if re.search(r"\b(?:desktop|laptop|tablet)\b", step):
            phone = keyboard = False
        if re.search(MOBILE_DEVICE, step):
            phone = True
        for change in KEYBOARD_CHANGE.finditer(step):
            if change["opened"]:
                keyboard = True
            elif not SKIPPED_CLOSE.search(step[:change.start()]):
                keyboard = False
        if phone and keyboard and PAYMENT_CHECK.search(SKIPPED_PURCHASE.sub(" ", step)):
            return True
    return False


def mobile_check(summary):
    lesson = summary.casefold().replace("’", "'")
    # Keep a heading with its answer, preserving boundaries between independent plans.
    lesson = re.sub(r":\s+", ": ", lesson)
    # A narrower exception neither supplies phone coverage nor excludes all phones.
    lesson = ORIENTATION_EXCLUSION.sub(" ", lesson)
    # A desktop reference is not the device running the test.
    lesson = DESKTOP_COMPARISON.sub(" ", lesson)
    # Only a transaction can name a key as its payment method. Elsewhere
    # "except with the keyboard's Enter key" is still an exclusion.
    lesson = KEYBOARD_METHOD.sub(r"\1a key", lesson)
    # Resolve "but don't confirm payment" against the original instruction.
    # Removing the safeguard first can strand a later "skip Pay" in a new plan.
    return any(checks_mobile_payment(CHARGE_SAFEGUARD.sub(remove_charge_safeguard, plan))
               for plan in PLAN_BOUNDARY.split(lesson))
