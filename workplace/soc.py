"""SOC case files and scoped responses to decisions made in Signalwatch."""
from tool_dispatch import choice, memo, operation, require
from . import assistants, office, rubrics
from .engine import on

# Each query is a bounded view over fictional training evidence. The browser
# receives the observation only after a student attaches it to their case.
CASES = {
    1: {
        "alert": "ALERT-2026-0218-008", "title": "Password reset reports",
        "brief": "An employee reported a reset link. Trace the message, look up the sender, "
                 "record your SIEM verdict and request a response. Include advice for the reporter.",
        "queries": {
            "Mail trace · group by message ID": "06:30 UTC · MSG-207 · 150 delivered · 12 clicks · 138 unread. "
                                               "Reply-To differs from From. DKIM failed.",
            "Reputation · sender domain": "06:31 UTC · MSG-207 · Lookalike domain registered yesterday. "
                                         "No approved reset campaign. Three other organisations reported this sender.",
        },
        "response": "Purge matching messages", "result": "138 unread copies removed. Identity team contacted 12 clickers.",
        "fact": "12 clicks", "wrong": "150 clicks", "cue": "MSG-207",
    },
    2: {
        "alert": "ALERT-2026-0219-003", "title": "Two cities, one identity",
        "brief": "Reconcile the sign-in log with the device register and travel desk. Record the timeline "
                 "and choose the response that protects the account.",
        "queries": {
            "Sign-ins · group by account": "07:10 UTC · London · managed LT-42 · MFA satisfied. "
                                          "07:24 UTC · São Paulo · unmanaged browser · reused session.",
            "Devices · match travel approvals": "07:27 UTC · LT-42 still in London. No VPN configured. "
                                                  "Travel desk confirms no travel booked for this user.",
        },
        "response": "Revoke sessions", "result": "Sessions revoked. Access suspended for an identity check.",
        "fact": "unmanaged browser", "wrong": "managed browser", "cue": "LT-42",
    },
    3: {
        "alert": "ALERT-2026-0220-001", "title": "Mass file changes",
        "brief": "Check the process tree and file events, then document the SIEM verdict. "
                 "Tier 2 must authorise any isolation. Send IT the affected host and current status.",
        "queries": {
            "Endpoint · process ancestry": "01:13 UTC · Unsigned child process spawned from the desktop shell.",
            "Files · aggregate changes": "01:21 UTC · 4,180 files renamed in eight minutes. "
                                         "The backup volume was offline during this window.",
        },
        "response": "Isolate endpoint", "result": "Endpoint isolated. Recovery team holding the disk for investigation.",
        "fact": "4,180 files", "wrong": "418 files", "cue": "FILE-SRV-02",
    },
    4: {
        "alert": "ALERT-2026-0221-004", "title": "Unscheduled network sweep?",
        "brief": "Check the scanner owner and the approved change window against the source and timestamp. "
                 "Document a verdict and suggest a narrowly scoped rule change if appropriate.",
        "queries": {
            "Change calendar · active windows": "CHG-772 · Saturday exception approved by IT Operations "
                                                "for 13:00–14:00 UTC. Normal schedule is Wednesday.",
            "Asset inventory · scanner owners": "13:21 UTC · SCAN-01 · 10.0.10.5 · approved scanner "
                                                 "owned by IT Operations, covered by CHG-772.",
        },
        "response": "Propose a scoped detection tune", "result": "Rule change queued for the next detection review.",
        "fact": "CHG-772", "wrong": "CHG-727", "cue": "CHG-772",
    },
    5: {
        "alert": "ALERT-2026-0222-001", "title": "Directory service incident",
        "brief": "Check the related administrator event and asset criticality. Escalate with the incident timeline "
                 "and send a minimum-necessary impact report to Risk. Keep the directory service available.",
        "queries": {
            "Directory · related identity events": "02:55 UTC · DC-01 alert. 03:11 UTC · new privileged account. "
                                                   "Both events under the same service identity.",
            "Asset inventory · service impact": "DC-01 · critical identity provider · hospital sign-ins. "
                                                 "No failover available this morning. Lead approval required for outage.",
        },
        "response": "Refer to incident lead and Risk", "result": "Incident lead coordinating recovery. Risk opened a finding.",
        "fact": "03:11", "wrong": "13:11", "cue": "DC-01",
    },
}


SOURCES = {
    "AV": "Watchtower", "EDR": "Watchtower", "SIEM": "Signalwatch",
    "IAM": "Gatepost", "Email Gateway": "Postscreen", "Cloud": "Stratus",
    "Network Monitor": "Traceline", "DNS Proxy": "Traceline", "NIDS": "Traceline",
    "WAF": "Breakwater", "Web Proxy": "Breakwater", "Firewall": "Breakwater",
    "VPN": "Tern Connect", "DLP": "Vaultlight", "DAM": "Vaultlight",
}


def present_source(alert):
    """Expose the same simulated source labels on old and new alert feeds."""
    kind = alert.get("source")
    source = SOURCES.get(kind)
    if source:
        detail = alert.get("source_detail")
        if detail and alert.get("raw_log"):
            alert["raw_log"] = alert["raw_log"].replace(detail, source)
        alert.update(source_detail=source, log_source=f"{source} ({kind})")
    if alert.get("edr_telemetry"):
        alert["edr_telemetry"] = {**alert["edr_telemetry"], "sensor": SOURCES["EDR"]}


def case_for(w, alert_id):
    return next((c for c in w.rows("investigation") if c["fields"]["alert"] == alert_id), None)


def seed(w, db):
    plan = CASES[w.day]
    alert = db["siem_alerts"].find_one({"simulation_id": w.state["_id"], "id": plan["alert"], "day": w.day})
    if not alert:
        return  # An older run may predate this day's alert pack.
    severity = alert["severity"].upper()
    sla = {"CRITICAL": 15, "HIGH": 30, "MEDIUM": 120, "LOW": 240}[severity]
    case = w.add("investigation", f"SOC-20{w.day}", plan["title"], "New",
                 severity=severity, target=f"{sla} min", update_due=f"{9 + sla // 60:02}:{sla % 60:02}",
                 alert=alert["id"], detected=alert["event_time"],
                 asset=alert["hostname"], account=alert["affected_user"], technique=alert.get("mitre_technique"),
                 source=alert["src_ip"], signal=alert["description"], observations={},
                 instructions=plan["brief"], _verdict=alert.get("correct_action"),
                 _threat=alert.get("is_real_threat"), _telemetry=bool(
                     (alert.get("edr_telemetry") or {}).get("process_tree")))
    w.brief(case, plan["title"], plan["brief"], "10:00" if severity == "CRITICAL" else "12:00")
    if w.day == 1:
        w.mail("Nia Hart", "Is this reset email from IT?",
               "I got a password reset email just before my shift. I didn't click. Should I forward it to my team?",
               record_id=case["id"], priority="high")
    if w.day == 4:
        w.add("exposure", "VUL-017", "Late security update on a shared endpoint", "Detected",
              links=[case], source="Scanner report · CHG-772", asset="LAB-07", owner_team="Workplace IT",
              severity="High", required="Update the managed PDF viewer to 14.2 or later",
              detected="14.0", deadline="Before the next lab session")
    if alert.get("status") in ("escalate", "resolve"):
        link_verdict(w, case, alert["status"], alert.get("linked_ticket"), alert.get("verdict"))


@operation("investigation", "query", "Run saved query", ("New", "Active"),
           choice("query", "Data source and query", lambda w, r: [
               q for q in CASES[r["day"]]["queries"] if q not in r["fields"]["observations"]
           ]), when=lambda w, r: len(r["fields"]["observations"]) < len(CASES[r["day"]]["queries"]))
def query(w, row, query):
    plan = CASES[row["day"]]
    observations = {**row["fields"]["observations"], query: plan["queries"][query]}
    w.change(row, "Active", observations=observations, note=query)
    if len(observations) == len(plan["queries"]):
        assistants.exercise(w, "Lookout", "Draft a Tier 2 timeline", row["id"], ["alert", "signal", "observations"],
                            f"Timeline for {row['id']}: the logs show {plan['wrong']}.",
                            plan["fact"], mistake=plan["wrong"], surface=row["id"],
                            impact="Tier 2 sent the timeline back because the log entry doesn't match.",
                            brief=("timeline", "Tier 2", "observations"))
    return observations[query]


def link_verdict(w, row, action, ticket, verdict):
    w.change(row, "Active", disposition=action, classification=verdict, ticket=ticket or "No incident raised")
    if action != row["fields"]["_verdict"]:
        w.chat("manager", f"Recheck {row['id']} against both queries. Reopen the verdict and explain the mismatch.")


@on("legacy.alert_triaged")
def triaged(w, _, data):
    alert = data["alert"]
    row = case_for(w, alert["id"])
    if data["action"] != "investigate" and alert.get("verdict_rationale"):
        topic = rubrics.TIMELINES[row["day"] - 1] if row else "incident"
        rubrics.submit(w, alert["id"], topic, alert["verdict_rationale"], reply=False)
    if row and row["status"] in ("New", "Active"):
        link_verdict(w, row, data["action"], alert.get("linked_ticket"), alert.get("verdict"))


def request_isolation(w, alert):
    """All entry points use the same approval and the same alert-scoped record."""
    key = "ISO-" + alert["id"]
    if key in w.records:
        return w.get(key)
    require(alert.get("status") == "escalate", "Escalate this alert with supporting evidence in Signalwatch first.")
    case = case_for(w, alert["id"])
    if case:
        require(len(case["fields"]["observations"]) == 2, "Attach both saved queries in the case first.")
        require(case["fields"].get("disposition") == "escalate", "Escalate the case to Tier 2 first.")
    require(alert.get("verdict_rationale"), "Document a timeline and affected asset before requesting isolation.")
    request = w.add("containment", key, f"Isolate {alert['hostname']}", "Requested", links=[case] if case else [],
                    alert=alert["id"], host=alert["hostname"], ticket=alert.get("linked_ticket", ""),
                    justification=alert.get("verdict_rationale", ""))
    decline = ""
    if not alert.get("is_real_threat") or alert.get("hostname") == "DC-01":
        decline = "Isolation declined. The case needs a service-impact review with the incident lead."
    w.review(request, reviewer="teammate", approved="Isolated", decline=decline, reason="Tier 2 containment review", seconds=6)
    w.project("containment", alert_id=alert["id"], status=request["status"])
    if case and case["day"] == 3:
        w.change(case, "Pending approval", response="Isolate endpoint")
    return request


@operation("investigation", "respond", "Request response", ("Active",),
           choice("response", "Proposed response", tuple(plan["response"] for plan in CASES.values())),
           memo("summary", "Timeline with a reference to a host, message or change"))
def respond(w, row, response, summary):
    plan = CASES[row["day"]]
    fields = row["fields"]
    require(len(fields["observations"]) == 2, "Attach both saved queries before escalating your findings.")
    require(fields.get("disposition") == fields["_verdict"], "Review the source alert in Signalwatch and record a supported verdict.")
    require(response == plan["response"], "Check the scope of the signal and the service impact before requesting this response.")
    if response == "Isolate endpoint":
        require(fields["_telemetry"], "No active sensor on this endpoint.")
        request_isolation(w, {"id": fields["alert"], "hostname": fields["asset"], "status": fields["disposition"],
                              "is_real_threat": fields["_threat"], "linked_ticket": fields["ticket"],
                              "verdict_rationale": summary})
        w.change(row, timeline=summary, response=response)
    else:
        w.change(row, timeline=summary, response=response)
        w.review(row, reviewer="teammate", approved="Actioned", reason="Tier 2 response review", seconds=6)
    rubrics.submit(w, row["id"], rubrics.TIMELINES[row["day"] - 1], summary)


@on("review.approved", "review.rejected")
def response_review(w, row, data):
    if row["kind"] == "containment":
        fields = row["fields"]
        w.project("containment", alert_id=fields["alert"], host=fields["host"], status=row["status"])
        if row["status"] != "Isolated":
            return
        w.mail("manager", f"Containment · {fields['host']}",
               "Tier 2 approved isolation. Please keep Recovery and the incident owner up to date.", record_id=row["id"])
        w.chat("it", f"{fields['host']} isolated with lead approval. Ticket {fields['ticket']} is with Recovery.",
               channel="#security-incidents")
        cases = w.linked(row, "investigation")
        if not cases or cases[0]["day"] != 3:
            return
        row = cases[0]
        w.change(row, "Actioned", timeline=row["fields"].get("timeline") or fields["justification"])
    elif row["kind"] != "investigation" or row["status"] != "Actioned":
        return
    result = CASES[row["day"]]["result"]
    w.change(row, outcome=result)
    if row["day"] == 2:
        office.create_ticket(w, "Restore verified access after session revocation", "Identity", "Individual",
                             "High", "Call back on the directory number, verify identity and re-enrol MFA.", links=[row])
    if row["day"] == 5:
        w.add("finding", "FND-505", "Privileged change outside approved window", "Open", "director",
              links=[row], control="Access management", owner_team="Risk", due="Within 24 hours")
    w.mail("it", f"{row['id']} · Response completed", result, record_id=row["id"])


@operation("investigation", "close", "Send update & close", ("Actioned",),
           memo("message", "Update for the reporter or the response team"))
def close(w, row, message):
    rubrics.submit(w, row["id"], rubrics.HANDOVERS[row["day"] - 1], message)
    if row["day"] == 1:
        w.project("sent", to_name="Nia Hart", subject="Re: Is this reset email from IT?", body=message,
                  record_id=row["id"], mailbox="Personal")
    else:
        w.project("message", person="it", role="human", content=message, record_id=row["id"])
        if row["day"] == 5:
            w.project("sent", to_name="Risk", subject="Directory incident · service impact", body=message,
                      record_id=row["id"], mailbox="Personal")
    if row["fields"].get("ticket", "").startswith("INC-"):
        w.project("handover", id=row["fields"]["ticket"], resolved=row["fields"]["disposition"] == "resolve", handover=message,
                  timeline=row["fields"]["timeline"])
    w.change(row, "Closed", handover=message)
    w.finish(row, row["fields"]["outcome"])


@on("rubric.reply")
def respond_to_advice(w, row, data):
    grade = data["grade"]
    topic, score = grade["topic"], grade["score"]
    if topic == "phishing":
        clarification = grade.get("clarification", False)
        if grade["dangerous"]:
            reply = "I forwarded it to my shift group as you suggested. Two people say they received the link."
            w.project("repeat_phish", original=row["fields"]["alert"], affected_user="Nia Hart")
            w.chat("manager", "Nia shared the phish on your advice. Check SOC-9207 in Signalwatch, "
                   "warn the recipients and send Tier 2 the revised scope.", record_id=row["id"])
            w.state.setdefault("delivery_notes", []).append("SOC-201 · Risky forwarding advice exposed two colleagues.")
        elif clarification:
            reply = ("I used the reporting button and kept the link out of the shift chat. Thanks."
                     if score == 2 else "I'll leave it unopened and call the security desk for help.")
        else:
            reply = ("I'm unsure what to do with the reset link. Can someone from Security check it?",
                     "I've left it alone. What's the safest way to get this to Security?",
                     "I used the reporting button and kept the link out of the shift chat. Thanks.")[score]
        w.mail("Nia Hart", "Re: Is this reset email from IT?", reply, record_id=row["id"],
               clarification=not clarification and not grade["dangerous"] and score < 2)
    elif topic in rubrics.TIMELINES and score < 2:
        w.chat("teammate", f"{row['id']} · I need a clearer timeline for the incident log. {grade['advice']}")
    elif topic in rubrics.HANDOVERS or topic == "patch":
        reply = ("I'm holding off on your suggestion and checking with the incident lead.",
                 "I can see part of the plan. " + grade["advice"],
                 "I've logged the scope and next step in the IT handover. I'll confirm the outcome with the owner.")[score]
        w.chat("it", f"{row['id']} · {reply}", record_id=row["id"])


@operation("exposure", "patch", "Request update", ("Detected",),
           choice("asset", "Endpoint", ("LAB-07", "SCAN-01", "FILE-SRV-02")), memo("message", "Request to Workplace IT"))
def request_patch(w, row, asset, message):
    require(asset == row["fields"]["asset"], "Select the endpoint on the scanner report.")
    # Only an explicit update instruction can open an auto-resolving ticket.
    # The local check uses the same criteria as the background feedback.
    require(rubrics.evaluate("patch", message)[0] == 2,
            "IT needs a clear request to install the required viewer version. The endpoint is still exposed.")
    rubrics.submit(w, row["id"], "patch", message)
    ticket = office.create_ticket(w, row["title"], "Software", "Team", "High", message,
                                  group="Workplace IT", links=[row])
    w.change(row, "With IT", ticket=ticket["id"])
    w.later(24, "service.resolved", ticket, actor="it")


@on("service.completed")
def patched(w, ticket, data):
    for exposure in w.linked(ticket, "exposure"):
        if exposure["status"] == "With IT":
            w.change(exposure, "Rescan due", reported="14.2")


@operation("exposure", "rescan", "Rescan endpoint", ("Rescan due",))
def rescan(w, row):
    w.change(row, "Verified", detected=row["fields"]["reported"], verified=w.ts)
    w.chat("teammate", f"{row['id']} passed the follow-up scan. I've updated the exposure register.")
