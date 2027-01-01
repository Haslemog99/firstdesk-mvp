"""ComplianceHub controls, evidence returns and audit workpapers."""
from tool_dispatch import Input, choice, memo, operation, require
from . import assistants, office, rubrics
from .engine import on


def deliver(collection, scope, item, insert):
    data = item["data"]
    kind = item["kind"]
    if kind == "audit_request":
        entry = {"day": item["day"], "action": data["status"]}
        collection.update_one({**scope, "pbc_id": data["pbc_id"]},
                              {"$set": {"status": data["status"]}, "$unset": {"evidence_owed_day": ""},
                               "$addToSet": {"chase_log": entry}})
        return
    query = {**scope, "control_id": data["control"]}
    if kind == "control_test":
        result = "pass" if data["status"] == "passing" else "fail"
        history = {"period": f"Day {item['day']}", "result": result, "test": data["ref"]}
        collection.update_one(query, {"$set": {"status": data["status"], "last_tested": item["at"][:10]},
                                      "$addToSet": {"test_history": history}})
        return
    query["evidence_items.ev_id"] = data["ev"]
    if kind == "audit_exception":
        insert("evaluations", type="grc_exception", correct=False, **data)
        change = {"$set": {"evidence_items.$.status": "exception_recorded"},
                  "$unset": {"evidence_items.$.pending_exception_day": ""}}
    elif kind == "audit_correction":
        change = {"$set": {"evidence_items.$.replaced_by": data["replacement"]},
                  "$unset": {"evidence_items.$.correction_owed_day": ""}}
    elif kind == "audit_reopen":
        change = {"$set": {"evidence_items.$.status": "awaiting_review"},
                  "$unset": {"evidence_items.$.reconsider_day": ""}}
    else:
        raise ValueError("Unknown audit event")
    collection.update_one(query, change)


def day_start(w, db):
    scope = {"simulation_id": w.state["_id"], "day": {"$lte": w.day}}
    docs = list(db["grc_controls"].find(scope, {"_id": 0}))
    if not docs:
        return
    process_returns(w, docs)
    for doc in docs:
        if doc["doc_type"] == "pbc" and doc["status"] in ("received", "under_review", "submitted"):
            if "RETURN-" + doc["pbc_id"] not in w.records:
                returned_evidence(w, doc)
    if w.day == 1:
        case = w.add("control_test", "TEST-101", "Privileged MFA coverage", "Failed", control="AC-01",
                     source="Identity admin export · last sync 08:45 UTC · 3 accounts sampled",
                     population=[
                         {"user": "s.osei", "role": "Administrator", "mfa": "Authenticator"},
                         {"user": "m.vale", "role": "Administrator", "mfa": "Exempt"},
                         {"user": "p.nair", "role": "Viewer", "mfa": "Optional"},
                     ],
                     criteria="All administrators must pass MFA. Collect a full console capture for CFG-01.",
                     evidence="CFG-01 · EV-0042 and EV-0045")
        w.brief(case, case["title"], "Open an IT ticket for the administrator without MFA. Re-test the source, "
                "then check both captures in ComplianceHub and document your conclusions.")
        assistants.exercise(w, "Folio", "Draft the MFA exception for IT", case["id"], ["population", "criteria"],
                            "The administrator exception is s.osei.", "m.vale", mistake="s.osei", surface=case["id"],
                            brief=("exception", "IT", "population"),
                            impact="IT needs a corrected account before it can remediate the exception.")
    elif w.day == 2:
        case = w.add("control_test", "TEST-102", "Quarterly access certification", "Failed", control="AC-02",
                     source="People export compared with directory accounts · 08:30 UTC",
                     population=[
                         {"user": "j.smith", "hr": "Left on 30 September", "directory": "Enabled"},
                         {"user": "l.okoro", "hr": "Transferred", "directory": "Enabled"},
                         {"user": "s.jones", "hr": "Left on 22 September", "directory": "Disabled"},
                     ], criteria="Leavers lose access within 5 business days. Q3 covers 1 July to 30 September.",
                     evidence="AC-02 · EV-0041 and EV-0044")
        w.brief(case, case["title"], "Compare the HR population and directory. Remove residual access through IT. "
                "Review both Q3 files in ComplianceHub, re-test and submit the certification for sign-off.")
        assistants.exercise(w, "Folio", "Map the access review to a control", case["id"], ["population", "criteria", "control"],
                            "The leaver sample tests the training control HR-03.", "AC-02", mistake="HR-03",
                            surface=case["id"], brief=("control", "auditor", "criteria"),
                            impact="The auditor returned a leaver sample indexed against training.")
    elif w.day == 3:
        case = w.add("sample", "TEST-103", "Change approval sample", "In review", control="CM-01",
                     scope="Independent approval must precede deployment. Sampled from PBC-015.",
                     deployments=[
                         {"ticket": "CHG-441", "author": "V. Ade", "review": "PR-82 · S. Osei · 08:45", "deployed": "08:55"},
                         {"ticket": "CHG-442", "author": "G. Lin", "review": "PR-83 · none", "deployed": "09:07"},
                         {"ticket": "CHG-443", "author": "S. Osei", "review": "PR-87 · V. Ade · 09:14", "deployed": "09:20"},
                     ], evidence="GV-01 · EV-0043 and EV-0046")
        w.brief(case, case["title"], "Inspect the sampled changes and log the exception. Review both governance "
                "documents in ComplianceHub. Ask the control owner for corrective action and agree a due date.")
    elif w.day == 4:
        case = w.add("vendor_risk", "RISK-204", "Harbour Metrics · analytics renewal", "Intake", "you",
                     requester="Procurement", data="Pseudonymous customer identifiers", country="United Kingdom",
                     scope="Analytics hosting", owner_team="Risk committee",
                     scoring="Likelihood × impact, each 1–5. A residual score over 8 blocks access pending mitigation.")
        w.brief(case, case["title"], "Send the vendor questionnaire. Use its assurance report to rate inherent "
                "and residual exposure. Recommend an outcome to the independent risk owner.")
        w.mail("Procurement", "Can we let Harbour Metrics start work?",
               "The renewal is due tomorrow. Please send the decision before I release the order.", record_id=case["id"])
    elif w.day == 5:
        case = w.add("audit_pack", "AUD-205", "Fieldwork handover", "Draft", audit="SOC 2 Type II",
                     scope="Accepted evidence only · one exhibit per control · read-only auditor access",
                     criteria="Disclose open exceptions. Include an access review, MFA policy and approved governance evidence.")
        w.brief(case, case["title"], "Prepare the evidence index in ComplianceHub. Select reviewed exhibits, "
                "include any open exceptions and obtain approval before releasing the read-only pack.")
    refresh_index(w, docs)


def refresh_index(w, docs):
    """Only the public decision is reflected in the desk. Keep the marking key server-side."""
    controls = {c["control_id"]: c for c in docs if c["doc_type"] == "control"}
    for row in [*w.rows("control_test"), *w.rows("sample"), *w.rows("audit_pack")]:
        if row.get("receipt"):
            continue
        control_ids = {1: ["CFG-01"], 2: ["AC-02"], 3: ["GV-01"], 5: ["CFG-01", "AC-02", "GV-01"]}[row["day"]]
        exhibits = [item for key in control_ids for item in controls.get(key, {}).get("evidence_items", [])]
        index = {item["ev_id"]: item["status"] for item in exhibits}
        # A student's verdict is provisional. Never sign off an unchallenged
        # flawed source or substitute it for required, valid evidence.
        eligible = bool(exhibits) and all(
            item["status"] in ("rejected", "exception_recorded") if item.get("is_flawed")
            else item["status"] == "accepted" for item in exhibits
        ) and "accepted" in index.values()
        if row["fields"].get("review_log") != index or row["fields"].get("_eligible") != eligible:
            w.change(row, review_log=index, _eligible=eligible)
            if row["kind"] == "sample":
                check_sample(w, row)


def final_returns(w, db, *, closing=False):
    """On the last shift the owner must respond before fieldwork, without a sixth day."""
    due = w.state.get("audit_due")
    if due is None or (not closing and due > w.now):
        return
    del w.state["audit_due"]
    w.changed = True
    docs = list(db["grc_controls"].find({"simulation_id": w.state["_id"], "day": {"$lte": w.day}}, {"_id": 0}))
    process_returns(w, docs)
    refresh_index(w, docs)


def process_returns(w, docs):
    """Schedule idempotent changes via the same outbox as the owner response."""
    for doc in docs:
        if doc["doc_type"] == "pbc" and doc.get("evidence_owed_day", 99) <= w.day:
            key = doc["pbc_id"]
            doc.update(status="received")
            w.project("audit_request", pbc_id=key, status="received")
            if "RETURN-" + key in w.records:
                continue
            evidence = returned_evidence(w, doc)
            w.mail(doc["owner"], f"{key} · Files uploaded", "Please review my submission against the request.",
                   record_id=evidence["id"])
        if doc["doc_type"] != "control":
            continue
        for item in doc.get("evidence_items", []):
            ev = item["ev_id"]
            ctrl = doc["control_id"]
            if item.get("pending_exception_day", 99) <= w.day:
                item["status"] = "exception_recorded"
                if "EX-" + ev in w.records:
                    continue
                w.project("audit_exception", control=ctrl, ev=ev, points=item.get("points_wrong", -20))
                reason = item["flaw_type"].replace("_", " ")
                finding = w.add("finding", "EX-" + ev, f"Audit exception · {ctrl}", "Open",
                                control=ctrl, owner_team=doc["owner"], issue=reason, exhibit=ev)
                w.state.setdefault("delivery_notes", []).append(f"{ev} · Auditor challenged the evidence: {reason}.")
                w.mail("External auditor", f"{ev} · Evidence exception", f"Please obtain replacement evidence. Issue: {reason}.",
                       record_id=finding["id"], priority="high")
            if item.get("correction_owed_day", 99) <= w.day:
                replacement = next(e for e in doc["evidence_items"] if not e.get("is_flawed"))
                w.project("audit_correction", control=ctrl, ev=ev, replacement=replacement["ev_id"])
                w.mail(doc["owner"], f"{ev} · Correction supplied",
                       f"I've linked {replacement['ev_id']} to the returned exhibit in {ctrl}. Please check the revised copy.")
            if item.get("reconsider_day", 99) <= w.day:
                item["status"] = "awaiting_review"
                w.project("audit_reopen", control=ctrl, ev=ev)
                w.mail(doc["owner"], f"{ev} · Please reconsider", "I've checked the original. Please review the source again.")


RETURNS = {
    "PBC-003": "Policy portal · v3.2 · 12 December · approved by the board. See GV-01.",
    "PBC-007": "Access certifications · Q3 sign-off 30 September, Q4 sign-off 31 December · Marcus Vale.",
    "PBC-009": "Q4 scanner export · 84 assets in scope. 14 high findings, 13 fixed, one overdue on FILE-02.",
    "PBC-011": "Identity console · administrators group · MFA required except for m.vale. See TEST-101.",
    "PBC-015": "25 deployments in scope · change log CHG-441 to CHG-465. CHG-442 has no reviewer in the export.",
    "PBC-019": "People export · 5 leavers, 4 disabled within SLA, 1 referred to Identity for late removal.",
    "PBC-022": "Cloud inventory · 32 of 32 production volumes encrypted with managed keys. Rotation enabled.",
    "PBC-030": "Learning export · 98 of 100 completed · two outstanding acknowledgements escalated to line managers.",
}


def returned_evidence(w, doc):
    key = doc["pbc_id"]
    status = "Submitted" if doc["status"] == "submitted" else "Received"
    return w.add("audit_return", "RETURN-" + key, doc["request"], status,
                 submitted_by=doc["owner"], request=key, controls=doc["control_ids"],
                 source=RETURNS.get(key, doc["request"]))


@on("legacy.grc_verdict")
def verdict(w, _, data):
    refresh_index(w, data["docs"])
    rubrics.submit(w, data["id"], "evidence", data["rationale"], owner=data["owner"],
                   reply=data["decision"] == "reject" and not data["pushback"])
    if w.day == 5 and any(
        item.get("pending_exception_day") or item.get("correction_owed_day") or item.get("reconsider_day")
        for doc in data["docs"] for item in doc.get("evidence_items", [])
    ):
        w.state.setdefault("audit_due", w.now + 8)
    if data["decision"] == "reject":
        w.project("sent", to_name=data["owner"], subject=f"{data['id']} · Correction requested",
                  body=data["rationale"], mailbox="Personal")
        if data["pushback"]:
            w.mail(data["owner"], f"Please check {data['id']}", data["pushback"])


@on("legacy.grc_request")
def correspondence(w, _, data):
    request = data["request"]
    key = request["pbc_id"]
    owner = request["owner"]
    step = data["step"]
    w.project("sent", to_name=owner if step != "Escalation" else w.name("manager"),
              subject=f"{step} · {key}", body=request["request"], mailbox="Personal")
    if step == "Escalation":
        if w.day == 5:
            w.state.setdefault("audit_due", w.now + 8)
        timing = "before handover" if w.day == 5 else "tomorrow"
        w.chat("manager", f"I'll chase {owner} for {key}. Check the upload {timing}.")
    elif step == "Reminder":
        w.mail(owner, f"Re: {key}", "I need another day to prepare the export. Please flag any audit dependency.")


@operation("audit_return", "review", "Review return", ("Received",),
           choice("decision", "Disposition", ("Submit to auditor", "Raise a finding")), memo("note", "Review rationale"))
def review_return(w, row, decision, note):
    rubrics.submit(w, row["id"], "evidence", note, reply=False)
    if decision == "Raise a finding":
        findings = w.linked(row, "finding")
        if findings:
            w.change(findings[0], "Open", issue=note)
        else:
            w.add("finding", "EX-" + row["fields"]["request"], row["title"], "Open", links=[row],
                  control=row["fields"]["controls"][0], issue=note)
        w.change(row, "Exception", assessment=note)
        w.project("audit_request", pbc_id=row["fields"]["request"], status="under_review")
    else:
        w.change(row, assessment=note)
        w.review(row, approved="Submitted", seconds=6)


@operation("finding", "assign", "Request remediation", ("Open",),
           choice("team", "Remediation owner", ("Platform", "Identity", "People operations", "Risk")),
           Input("due", "Due date", "date"), memo("message", "Action requested"))
def assign_finding(w, row, team, due, message):
    rubrics.submit(w, row["id"], "remediation", message, owner=team)
    ticket = office.create_ticket(w, row["title"], "Incident", "Team", "High", message, group=team, links=[row])
    w.change(row, "Assigned", due=due, owner_team=team, ticket=ticket["id"])
    for sample in w.linked(row, "sample"):
        w.change(sample, "Remediation assigned", due=due, ticket=ticket["id"])
        check_sample(w, sample)


@operation("control_test", "remediate", "Request IT fix", ("Failed",),
           choice("account", "Affected user", lambda w, r: [u["user"] for u in r["fields"]["population"]]),
           choice("fix", "Requested action", ("Enforce MFA", "Disable access", "Reset session")),
           memo("message", "Explain the exception to IT"))
def remediate(w, row, account, fix, message):
    expected = ("m.vale", "Enforce MFA") if row["day"] == 1 else ("j.smith", "Disable access")
    require((account, fix) == expected, "Check the account role and source status against the criterion.")
    rubrics.submit(w, row["id"], "remediation", message, owner="it")
    ticket = office.create_ticket(w, f"{account} · {fix}", "Identity", "Individual", "High", message,
                                  group="Identity", links=[row])
    w.change(row, "With IT", affected=account, ticket=ticket["id"])
    w.later(6, "audit.fix", ticket, actor="it")


@on("audit.fix")
def fix_applied(w, ticket, data):
    if ticket["status"] == "New":
        w.change(ticket, "In progress")
    w.emit("service.resolved", ticket)


@on("service.completed")
def sync_fix(w, ticket, data):
    for case in w.linked(ticket, "control_test"):
        if case["status"] == "With IT":
            population = case["fields"]["population"]
            user = next(u for u in population if u["user"] == case["fields"]["affected"])
            if case["day"] == 1:
                user["mfa"] = "Authenticator"
            else:
                user["directory"] = "Disabled"
            w.change(case, "Retest due", population=population, last_sync=w.ts)
    for finding in w.linked(ticket, "finding"):
        if finding["status"] == "Assigned" and finding["fields"]["ticket"] == ticket["id"]:
            w.change(finding, "Retest due")


@operation("finding", "verify", "Verify remediation", ("Retest due",), memo("note", "Evidence checked"))
def verify_finding(w, row, note):
    rubrics.submit(w, row["id"], "retest", note, reply=False)
    w.change(row, "Closed", evidence=note)
    if row["fields"].get("control") == "CM-01":
        w.project("control_test", control="CM-01", status="passing", ref=row["id"])
    for item in w.linked(row, "audit_return"):
        w.change(item, "Received", retest=note)


@operation("control_test", "retest", "Run retest", ("Retest due",))
def retest(w, row):
    users = row["fields"]["population"]
    if row["day"] == 1:
        passed = all(u["mfa"] != "Exempt" for u in users if u["role"] == "Administrator")
    else:
        passed = all(u["directory"] == "Disabled" for u in users if u["hr"].startswith("Left"))
    require(passed, "Access still fails the control. Ask IT to re-check the source.")
    w.change(row, "Retested", outcome="Passed · " + row["fields"]["affected"], checked=w.ts)
    if row["day"] == 1:
        w.project("control_test", control="AC-01", status="passing", ref=row["id"])
    w.add("audit_return", "PROOF-" + row["id"], row["title"], "Filed", links=[row],
          result=row["fields"]["outcome"], ticket=row["fields"]["ticket"], scope=row["fields"]["criteria"])


def assessed(row):
    return row["fields"].get("_eligible", False)


@operation("control_test", "certify", "Request sign-off", ("Retested",), memo("summary", "Evidence and outcome"))
def certify(w, row, summary):
    require(assessed(row), "Check both exhibits in ComplianceHub. Wait for any pending challenges or owner corrections.")
    rubrics.submit(w, row["id"], "retest", summary, reply=False)
    w.change(row, summary=summary)
    w.review(row, approved="Certified", seconds=6)


@operation("sample", "exception", "Log change finding", ("In review",),
           choice("change", "Change reference", ("CHG-441", "CHG-442", "CHG-443")),
           choice("gap", "Control gap", ("No review", "Self-approval", "Late review")), memo("note", "Audit observation"))
def sample_finding(w, row, change, gap, note):
    require(change == "CHG-442" and gap == "No review", "Compare each deployment to the independent approval record.")
    rubrics.submit(w, row["id"], "change", note, owner="Platform")
    w.add("finding", "EX-442", "Missing production approval · CHG-442", "Open", links=[row], control="CM-01",
          issue=note, owner_team="Platform")
    w.project("control_test", control="CM-01", status="failing", ref=row["id"])
    w.change(row, "Finding logged", exception=change)
    w.chat("manager", "I've escalated CHG-442. Assign the finding and send Platform an evidence request.")


def check_sample(w, sample):
    if sample["status"] == "Remediation assigned" and assessed(sample):
        w.finish(sample, "Sample inspected, governance exhibits reviewed and remediation assigned.")


@operation("vendor_risk", "invite", "Send questionnaire", ("Intake",),
           choice("scope", "Evidence to request", ("Security and retention", "Financial accounts", "Insurance only")))
def questionnaire(w, row, scope):
    require(scope == "Security and retention", "Check which data the vendor would handle.")
    w.project("sent", to_name="Harbour Metrics", subject="Security assurance", body=scope, mailbox="Personal")
    w.change(row, "Awaiting vendor")
    w.later(6, "audit.report", row, actor="client")


@on("audit.report")
def report(w, row, data):
    w.change(row, "Assess", report="Interface audit complete. Deletion remains manual. No deletion attestation. "
             "Exposure before controls: likelihood 4, impact 4. Encryption reduces likelihood by 1. Impact unchanged.")
    w.mail("Harbour Metrics", "Re: Security assurance", "We've attached our report. Happy to discuss a deletion addendum.",
           record_id=row["id"])


@operation("vendor_risk", "rate", "Submit risk assessment", ("Assess",),
           Input("likelihood", "Inherent likelihood", "number"), Input("impact", "Impact", "number"),
           Input("remaining", "Residual likelihood", "number"),
           choice("response", "Treatment", ("Accept", "Mitigate", "Transfer", "Avoid")),
           memo("recommendation", "Recommendation to the risk owner"))
def rate(w, row, likelihood, impact, remaining, response, recommendation):
    require((likelihood, impact, remaining) == (4, 4, 3), "Apply the report's control effect to the original exposure.")
    rubrics.submit(w, row["id"], "vendor", recommendation, owner="Harbour Metrics")
    w.change(row, inherent=likelihood * impact, residual=remaining * impact, response=response, recommendation=recommendation)
    w.review(row, reviewer="director", approved="On hold", seconds=6,
             decline="" if response in ("Mitigate", "Avoid") else "Residual risk exceeds appetite. Revise the treatment.")


@operation("vendor_risk", "revise", "Revise treatment", ("Rejected",))
def revise(w, row):
    w.change(row, "Assess")


def accepted(w, row):
    return [key for key, status in row["fields"]["review_log"].items() if status == "accepted"]


@operation("audit_pack", "publish", "Request release", ("Draft",),
           choice("access", "Access evidence", accepted), choice("mfa", "MFA evidence", accepted),
           choice("governance", "Governance evidence", accepted), memo("summary", "Audit scope and outstanding findings"),
           when=lambda w, r: len(accepted(w, r)) >= 3)
def publish(w, row, access, mfa, governance, summary):
    require((access, mfa, governance) == ("EV-0044", "EV-0045", "EV-0046"),
            "Check the period, source and independent approver for each exhibit.")
    require("audit_due" not in w.state, "An owner is checking the latest decisions. Wait for the index to refresh.")
    open_items = [r["id"] for r in w.rows("finding") if r["status"] != "Closed"]
    rubrics.submit(w, row["id"], "audit_pack", summary, reply=False)
    w.change(row, summary=summary, exhibits=[access, mfa, governance], outstanding=open_items)
    w.review(row, approved="Released", seconds=6)


@on("review.approved")
def approved(w, row, data):
    if row["kind"] == "audit_return":
        w.project("audit_request", pbc_id=row["fields"]["request"], status="submitted")
    elif row["kind"] == "control_test":
        if not assessed(row):
            w.change(row, "Retested", note="Check the latest evidence decisions before signing off.")
            return
        w.finish(row, "IT evidence verified and certification signed off.")
    elif row["kind"] == "vendor_risk":
        w.mail("director", "Vendor decision · Procurement copied", "Harbour Metrics remains blocked pending assurance.",
               record_id=row["id"], cc=["Procurement"])
        w.finish(row, "Risk owner put the renewal on hold pending deletion assurance.")
    elif row["kind"] == "audit_pack":
        current = {r["id"] for r in w.rows("finding") if r["status"] != "Closed"}
        if "audit_due" in w.state or current != set(row["fields"]["outstanding"]):
            w.change(row, "Draft", note="The findings changed while the pack was under review.")
            w.chat("manager", "I held the audit pack. Check the latest findings and send me an updated index.")
            return
        index = ", ".join(row["fields"]["exhibits"])
        findings = ", ".join(sorted(current)) or "None"
        w.project("sent", to_name="External auditor", subject="Read-only SOC 2 pack",
                  body=f"Read-only exhibits · {index}\nOpen findings · {findings}\n\n" + row["fields"]["summary"],
                  record_id=row["id"], mailbox="Personal")
        w.finish(row, "Read-only evidence index released to the auditor following manager approval.")


@on("rubric.reply")
def owner_response(w, row, data):
    grade = data["grade"]
    replies = {
        "vendor": ("We can't take this as authorisation to process data. Procurement still has the renewal on hold.",
                   "Our process is manual. What proof would your risk owner need before renewal?",
                   "We can provide a signed erasure certificate. I'll send a sample for your risk owner to verify."),
        "evidence": ("I can't tell which part to correct. Please identify the mismatch.",
                     "I'm checking the file. Which period or approval should I compare it with?",
                     "I can see the gap you described. I'll attach a corrected copy to the control."),
        "remediation": ("I'll check the ticket with the control owner. Your note doesn't say what to change.",
                        "I have the ticket. Can you confirm the fix and the evidence you need for a retest?",
                        "I'll include the requested proof in the ticket so you can retest the change."),
        "change": ("I can't reconcile your note with the release log. Can we look at the deployment together?",
                   "I found the deployment. Can you pinpoint which approval is missing?",
                   "I checked the merge history. We'll add an independent review gate and provide a sample."),
    }
    if grade["topic"] in replies:
        w.mail(grade["owner"], "Re: " + grade["record"], replies[grade["topic"]][grade["score"]],
               record_id=grade["record"] if row else "")
