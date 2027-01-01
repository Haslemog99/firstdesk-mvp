"""Branchline operations: release health, change control and incident learning."""
import re
from decimal import Decimal, ROUND_HALF_UP

from tool_dispatch import Input, choice, memo, operation, require
from . import intents
from .decisions import check
from .engine import on


LIVE = "2.8.0"
STABLE = "2.7.4"
SERVICE = "checkout-api"
RUNBOOK = ("After an alert, join #incidents. If errors exceed 2% for five minutes, request a rollback to "
           "the last healthy revision. Wait for the incident commander. Verify the five-minute sample "
           "is below 1% before closing. Never edit production data.")
FIX = "Add a contract test for an absent region"
CAUSE = "New delivery options require a region on guest orders"
IMPACT = "Guest checkout failed for orders without a region"
REQUESTS = 1_200
RECOVERY_ERRORS = 3


def error_rate(errors, requests):
    """Round the observed percentage to the precision accepted by the form."""
    return (Decimal(errors) * 100 / requests).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def recovery_sample():
    return {"recovery": f"{RECOVERY_ERRORS} errors / {REQUESTS:,} requests over five minutes",
            "recovery_errors": RECOVERY_ERRORS, "recovery_requests": REQUESTS}


def incident(w):
    guide = w.add("document", "KB-44", "Storefront recovery runbook", "Published", "it",
                  permission="Read only", format="Document", version=1, content=RUNBOOK)
    deployment = w.add("release", "REL-304", "Delivery options · production", "Live", "it",
                       service=SERVICE, revision=LIVE, previous_healthy=STABLE, deployed="09:00",
                       author=w.name("teammate"), change="Read delivery region on guest checkout", links=[guide])
    w.emit("engineering.alarm", deployment)


@on("engineering.alarm")
def alarm(w, row, data):
    alert = w.add("monitor", "MON-304", "5xx rate above threshold", "Firing", "it", links=[row],
                  service=SERVICE, route="POST /checkout", sample=f"First 5 minutes · {REQUESTS:,} requests",
                  requests=REQUESTS,
                  errors=84, baseline="0.2%", trace="500 · Missing region · guest delivery options",
                  trend=[{"minute": minute, "errors": count} for minute, count in enumerate([11, 16, 19, 18, 20], 1)])
    case = w.add("outage", "INC-304", "Guest checkout failures", "Triggered", links=[row, alert, "KB-44"],
                 severity="SEV-2", service=SERVICE, commander=w.name("manager"), channel="#incidents")
    w.brief(case, "Recover guest checkout", "Join the incident from Operations. Compare the latest release "
            "with the trace, request change approval and verify recovery in monitoring.", "10:30")
    w.chat("it", f"{case['id']} · {SERVICE} is returning 500s after {LIVE}. Please join the bridge.",
           channel="#incidents", record_id=case["id"])


@operation("outage", "join", "Join incident bridge", ("Triggered",))
def join(w, row):
    w.change(row, "Investigating", responder=w.name("you"))
    w.chat("you", "I'm looking at the failed requests and release history now.", channel="#incidents",
           record_id=row["id"])
    with w.acting("manager"):
        if row["id"] not in w.state.get("late_updates", []):
            intents.apply(w, {"action": "request_update", "record_id": row["id"]},
                          intents.offers(w, "manager"), automatic=True)
        w.chat("manager", "Give me the error rate and the last healthy version. Follow KB-44 before any change.",
               channel="#incidents", record_id=row["id"])


@operation("outage", "rollback", "Request rollback", ("Investigating", "Rejected"),
           Input("rate", "5xx rate (%)", "money"), choice("target", "Target revision", (LIVE, "2.6.0", STABLE)))
def request(w, row, rate, target):
    sample = w.get("MON-304")["fields"]
    release = w.get("REL-304")
    # Early saved weeks had only a formatted string for the 1,200 requests.
    observed = error_rate(sample["errors"], sample.get("requests", 1_200))
    correct = Decimal(str(rate)) == observed and target == release["fields"]["previous_healthy"]
    reason = "Use the percentage of failed requests in the five-minute sample and the last healthy release."
    # Score the first recommendation now. The incident commander returns a bad request during review.
    check(w, row, "Rollback recommendation", correct, reason, evidence="Your target and error rate match monitoring.")
    w.change(row, requested=target, reported_rate=rate)
    w.review(row, approved="Authorised", decline="" if correct else reason, seconds=7,
             reason=f"Rollback request · {target} · {rate}% errors")


@on("review.approved")
def authorised(w, row, data):
    if row["kind"] == "outage":
        w.add("change", "CHG-304", "Emergency rollback", "Authorised", links=[row, "REL-304"],
              approver=w.name(data["reviewer"]), target=row["fields"]["requested"], service=SERVICE)
        w.chat("manager", "CHG-304 is approved. Apply it from Operations and check the monitoring sample.",
               channel="#incidents", record_id="CHG-304")


@operation("change", "apply", "Apply authorised change", ("Authorised",),
           when=lambda w, r: r["id"] == "CHG-304")
def apply(w, row):
    case = w.get("INC-304", "outage")
    release = w.get("REL-304", "release")
    require(case["status"] == "Authorised" and release["status"] == "Live"
            and release["fields"]["previous_healthy"] == row["fields"]["target"],
            "The incident or deployment has changed. Request a fresh decision.")
    w.change(row, "Applied", operator=w.name("you"))
    w.change(release, "Rolled back", active=row["fields"]["target"])
    w.change(case, "Monitoring")
    w.change(w.get("MON-304"), "Sampling")
    w.later(6, "engineering.sample", case, actor="it")


@on("engineering.sample")
def recovery(w, row, data):
    if row["status"] == "Monitoring":
        w.change(w.get("MON-304"), "Recovered", **recovery_sample())
        w.chat("it", "The recovery sample is ready. Check KB-44 before sending the all-clear.",
               channel="#incidents", record_id="MON-304")


@operation("outage", "verify", "Confirm recovery", ("Monitoring",),
           Input("rate", "Recovery error rate (%)", "money"),
           when=lambda w, r: w.get("MON-304")["status"] == "Recovered")
def verify(w, row, rate):
    sample = w.get("MON-304")["fields"]
    observed = error_rate(sample.get("recovery_errors", 3), sample.get("recovery_requests", 1_200))
    error = check(w, row, "Recovery sample", Decimal(str(rate)) == observed and observed < 1,
                  "Use the recovery sample, then compare its percentage with the runbook.",
                  evidence="You checked the new error rate before resolving the incident.")
    if error:
        return error
    w.change(row, "Resolved", restored_by=w.name("you"), recovery_rate=rate)
    w.change(w.get("CHG-304"), "Verified")
    summary = f"Rolled back {LIVE} to {STABLE} under CHG-304. Error rate fell to {rate}%."
    w.chat("you", summary, channel="#incidents", record_id=row["id"])
    w.mail("client", "Guest checkout is working again", "Support has confirmed successful orders. "
           "Please include the customer impact in tomorrow's incident review.", record_id=row["id"])
    w.finish(row, summary)


def postmortem(w):
    case = w.get("INC-304")
    if case["status"] != "Resolved":
        # The duty team takes over unfinished incidents overnight. Their work
        # supplies a timeline for the review, never a student receipt.
        with w.acting("manager"):
            change = w.records.get("CHG-304")
            if change:
                w.change(change, "Closed by duty team")
            w.change(w.get("REL-304"), "Rolled back", active=STABLE)
            w.change(w.get("MON-304"), "Recovered", **recovery_sample())
            w.change(case, "Resolved", restored_by="Duty team", recovery_rate=float(error_rate(RECOVERY_ERRORS, REQUESTS)))
            w.chat("manager", "The duty team completed recovery overnight. Please reconstruct the incident.",
                   record_id=case["id"])
    report = w.add("postmortem", "PIR-305", "Incident review · guest orders", "Draft",
                   links=[case, "REL-304", "MON-304", "KB-44"], recovered_by=case["fields"]["restored_by"],
                   findings="QA replay · signed-in checkout succeeds. Guests have no saved region. "
                            "The new delivery selector requires that field.")
    w.brief(report, "Publish the incident review", "Reconstruct the failed release, impact and cause. "
            "Propose a preventive change with a QA owner. Get sign-off and publish the runbook update.", "15:30")


RECOVERY = (
    r"\b(?:roll(?:ed|ing)?[ -]?back|revert\w*|restor\w*|recover\w*)\b"
    r"(?: (?:the |our |this )?(?:failed |bad |faulty |latest )?(?:deployment|upgrade|update|rollout|release)\b)?"
)
DEPLOYMENT = r"\b(?:upgrad\w*|deploy\w*|updat\w*|roll(?:ed|ing)? ?out)\b"
VERSION = r"(?<![\d.])\d+\.\d+\.\d+\b"
FAILED_RECOVERY = re.compile(
    rf"{RECOVERY}(?: from (?:version |release )?v?{VERSION})?(?: (?:to|onto) (?:version |release )?v?{VERSION})?"
    r" (?:failed|broke|was unsuccessful|did(?: not|n't) (?:work|restore|succeed)|"
    r"(?:caused|triggered|introduced) (?:(?:a|an|the|second|new|another|further|more|additional) )*"
    r"(?:outage|regression|incident|failures?|problems?|errors?(?! rate)|increase|spike|drop in (?:orders|sales))|"
    r"(?:caused|triggered) (?:the )?error rate to (?:rise|increase|spike|climb)|"
    r"(?:caused|made|left) (?:the )?(?:guest )?(?:checkouts?|payments?|orders?|service|requests?"
    r"(?! failing at 0?\.\d+\s*%)) "
    r"(?:to )?(?:fail(?:ing)?|break|stop working|unavailable|broken))\b"
)
INSTALLED = re.compile(
    r"\b(?:re-?)?(?:deploy(?:ed|ing)?|upgrad(?:e|ed|ing)|roll(?:ed|ing)? out)"
    rf"(?: from (?:version |release )?v?{VERSION})? (?:to )?(?:version |release )?v?(?P<version>{VERSION})"
)


def redeployed_after_rollback(text, failed):
    """Compare the last explicit installation with the rollback, respecting 'before' and 'after'."""
    installs = list(INSTALLED.finditer(text))
    if not installs or installs[-1]["version"] != failed:
        return False
    install = installs[-1]
    recovery = list(re.finditer(RECOVERY, text))[-1]
    first, second = sorted((install, recovery), key=lambda action: action.start())
    # “Before X, Y” and “X after Y” both reverse narrative order.
    prefix = text[:first.start()]
    between = text[first.end():second.start()]
    # A time clause cannot reorder an event in a separate sentence.
    if re.search(r"[!?;]|\.(?!\d)", between):
        return second is install
    reversed_order = (re.search(r"\b(?:before|prior to)\s+(?:we |the team |the )?$", prefix)
                      or re.search(r"\b(?:after|because|following|since)\s+(?:we |the team |the )?$", between))
    return (first is install) if reversed_order else (second is install)


def timeline_matches(summary, release):
    """Check named revisions against the deployment record, including duty-team recoveries."""
    failed, recovered = release["revision"], release["active"]
    text = " ".join(summary.casefold().split())
    if not re.search(RECOVERY, text) or FAILED_RECOVERY.search(text):
        return False
    if redeployed_after_rollback(text, failed):
        return False
    # The same from/to pair has opposite meanings on deployment and rollback.
    deploying = False
    for mention in re.finditer(rf"(?P<deploy>{DEPLOYMENT})|(?P<recover>{RECOVERY})|{VERSION}", text):
        if mention.lastgroup:
            deploying = mention.lastgroup == "deploy"
            continue
        before, after = text[:mention.start()], text[mention.end():]
        direction = re.search(r"\b(from|to|onto)\s+(?:version |release )?v?$", before)
        if direction:
            origin, destination = (recovered, failed) if deploying else (failed, recovered)
            if mention.group() != (origin if direction[1] == "from" else destination):
                return False
            # In "upgrade from X failed", the subject of "failed" is the upgrade.
            continue
        target = re.search(r"\b(?:restored|healthy|stable)\s+(?:version |release )?v?$", before)
        restored = re.match(r"\s+(?:restored|recovered|was healthy|fixed)\b", after)
        source = re.search(r"\b(?:deployed|failed|rolled back|reverted)\s+(?:version |release )?v?$", before)
        failed_build = re.match(r"\s+(?:broke|failed|caused|triggered|introduced)\b", after)
        version = mention.group()
        if version not in (failed, recovered):
            return False
        if (target or restored) and version != recovered:
            return False
        if (source or failed_build) and version != failed:
            return False
    return True


@operation("postmortem", "submit", "Send review to tech lead", ("Draft", "Rejected"),
           choice("release", "Incident revision", (STABLE, LIVE)),
           choice("impact", "Customer impact", ("All accounts lost saved details", IMPACT, "No customer impact")),
           choice("cause", "Root cause", ("A lockfile mismatch blocked install", CAUSE, "A cache expired")),
           choice("prevention", "Preventive action", ("Increase the alert threshold", "Wait for more reports", FIX)),
           choice("owner", "Test owner", lambda w, r: [w.name(k) for k in ("client", "teammate", "hr")]),
           memo("summary", "Describe the failure, rollback and handover without assigning blame"))
def submit(w, row, release, impact, cause, prevention, owner, summary):
    deployment = w.get("REL-304")["fields"]
    correct = ((release, impact, cause, prevention, owner) ==
               (deployment["revision"], IMPACT, CAUSE, FIX, w.name("teammate")))
    advice = "Use the release trace, guest impact and QA replay. Assign prevention to the test owner."
    if not timeline_matches(summary, deployment):
        correct = False
        advice = "Check the timeline against REL-304. Describe the failed release and which version restored service."
    # Retain the first decision. The independent reviewer returns the draft for edits.
    check(w, row, "Postmortem", correct, advice, evidence="You connected the incident to a testable preventive change.")
    w.change(row, revision=release, impact=impact, cause=cause, follow_up=prevention, test_owner=owner,
             summary=summary, due="Monday 12:00")
    w.review(row, approved="Signed off", decline="" if correct else advice, seconds=8)


@operation("postmortem", "publish", "Publish review and runbook", ("Signed off",))
def publish(w, row):
    fields = row["fields"]
    follow_up = w.add("issue", "QA-320", fields["follow_up"], "Planned", "teammate", links=[row],
                      sprint="Checkout · 25", type="Test", priority="High", estimate=2,
                      acceptance="Replay a guest checkout without a saved region.", due=fields["due"])
    guide = w.get("KB-44")
    w.change(guide, version=2, content=RUNBOOK + "\n\nBefore release · test guest orders without a saved region.")
    w.link(guide, follow_up)
    body = "\n\n".join([f"{key.replace('_', ' ').title()} · {value}" for key, value in fields.items()
                         if key != "update_due"])
    w.add("document", "DOC-305", row["title"], "Published", links=[row, follow_up],
          format="Document", permission="Read only", version=1, content=body)
    w.change(row, "Published")
    w.chat("manager", f"Review published. {w.name('teammate')} owns QA-320 before Monday noon.",
           channel="#engineering", record_id=follow_up["id"])
    w.finish(row, "Published DOC-305, linked QA-320 and updated the release runbook.")
