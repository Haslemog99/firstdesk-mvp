"""Colleague proposals can only create or update unscored follow-ups.

The sender, run and offered records come from the pending conversation. The
model can never name another student, edit a scored task or grant approval.
"""
import logging
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from tool_dispatch import ActionError, memo, operation, require
from .engine import identifier, on
from .people import PRIORITIES, remember

log = logging.getLogger(__name__)

# Only these public work products may be discussed with these roles.
SOURCES = {
    "it": {"service", "access"},
    "hr": {"handbook", "training"},
    "client": {"campaign", "feature", "order", "release"},
    "teammate": {"document", "issue", "build", "incident", "requisition", "campaign", "feature", "vendor", "quote"},
    "director": {"document", "campaign", "feature", "order", "release", "bill", "commitment", "payable", "exception"},
}
PROMPTS = {
    "it": "Confirm sign-in and tell me which step worked. Leave passwords out of the update.",
    "hr": "Check the handbook and tell me how you would raise a concern privately.",
    "teammate": "Can you take the handover? Send me the next step and flag anything we should check together.",
    "client": "Please send the revised delivery date and a short summary of the impact on our team.",
    "manager": "Send me a handover with the evidence, the outstanding risk and an owner for the next step.",
    "director": "Give me your recommendation, the business impact and the decision date.",
}
TITLES = {
    "it": "Confirm account access", "hr": "Check the conduct policy", "teammate": "Prepare the handover",
    "manager": "Summarise the outstanding work", "director": "Prepare a decision brief",
    "client": "Confirm delivery expectations",
}
HANDOVERS = {
    "EM-41": ("teammate", "Demo creative", "Please send the tested preview and confirm who will receive it."),
    "FORM-42": ("client", "Form recovery", "When will demo requests reach Sales again? Send the retest result."),
    "FLOW-43": ("manager", "Sales pipeline", "Tell Imani which leads qualified and confirm their pipeline value."),
    "MEDIA-44": ("director", "Media reserve", "Send the pause decision and what is left for Finance to hold."),
    "PUB-45": ("teammate", "Launch channels", "Confirm the corrected posts, customer follow-up and traffic."),
    "FLAG-52": ("manager", "Checkout decision", "Brief Marketing and Support on conversion and the workaround."),
    "SP-18": ("client", "Sprint proposal for Sales", "Can we fit Meridian in? I need the decision for the account call."),
    "RISK-18": ("teammate", "Schema dependency", "Confirm when both stories can ship and brief the account teams."),
}


class Intent(BaseModel, extra="forbid", strict=True):
    action: Literal["assign_task", "set_deadline", "request_update", "escalate", "reassign"]
    record_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,110}$")
    day: int | None = Field(None, ge=1, le=5)
    time: str | None = Field(None, pattern=r"^(?:(?:09|1[0-6]):[0-5]\d|17:00)$")
    owner: Literal["you", "teammate"] | None = None


def eligible(role, row):
    if row["kind"] == "assignment":
        return row["status"] != "Done" and role in {"manager", row["fields"]["_sender"]}
    if row["fields"].get("permission") in ("Private", "Read only") or row.get("receipt"):
        return False
    if role == "manager":
        return row["kind"] == "document" or bool(row.get("daily"))
    if row.get("daily") and row["id"] in HANDOVERS:
        return role == HANDOVERS[row["id"]][0]
    return row["kind"] in SOURCES.get(role, set())


def offers(w, role):
    return {row["id"]: {"version": row["version"], "kind": row["kind"], "run": w.state["run_id"]}
            for row in reversed(list(w.records.values())) if eligible(role, row)}


def apply(w, raw, offered, *, automatic=False):
    """Recheck the proposal against the live workspace when the reply arrives."""
    try:
        intent = Intent.model_validate(raw)
    except ValidationError:
        raise ActionError("Invalid colleague proposal.") from None
    actor = w.actor
    row = w.get(intent.record_id)
    require(actor in PROMPTS and eligible(actor, row), "This colleague cannot change that work.")
    target = offered.get(row["id"], {})
    require(target.get("version") == row["version"] and target.get("run") == w.state["run_id"],
            "Stale proposal.")
    action = intent.action
    direct = action == "request_update" and actor == "manager" and row.get("daily")
    require(direct or (action == "assign_task") == (row["kind"] != "assignment"), "Choose the right record.")
    if action in ("assign_task", "set_deadline"):
        require(intent.day and intent.time and not intent.owner, "Choose a deadline.")
        require((intent.day, intent.time) > (w.day, w.clock), "The deadline has passed.")
    else:
        require(intent.day is None and intent.time is None, "Unexpected deadline.")
        require(bool(intent.owner) == (action == "reassign"), "Unexpected owner.")
    if action == "assign_task":
        for existing in w.linked(row, "assignment"):
            if existing["status"] != "Done" and existing["fields"]["_sender"] == actor:
                if automatic:
                    return existing
                raise ActionError("Already assigned.")
    if action == "reassign":
        require(actor in ("manager", "director") and row["owner"] != intent.owner
                and w.people[intent.owner].get("active", True), "Invalid delegation.")
        require(row["fields"]["_sender"] not in ("hr", "it"), "Personal requests cannot be delegated.")
    if action == "escalate":
        require(actor != "manager" and not row["fields"].get("escalated"), "Already with the manager.")
    if not automatic:
        recent = w.state.setdefault("proposals", {}).get(actor, [])
        recent = [stamp for stamp in recent if stamp["day"] == w.day]
        require(len(recent) < 3 and (not recent or w.now - recent[-1]["at"] >= 45),
                "Too many proposals.")
        w.state["proposals"][actor] = [*recent, {"day": w.day, "at": w.now}]
    if direct:
        prompt = PRIORITIES[w.career][0]
        late = row["id"] in w.state.get("late_updates", [])
        timing = f"We missed the {row['fields']['update_due']} update. " if late else ""
        note = f"{row['id']} · {row['title']}. {timing}What's the risk to {prompt}? Send the evidence and a new ETA."
        w.chat(actor, note, record_id=row["id"])
        w.log("request_update", note, row)
        remember(w, actor, note, mood="Concerned")
        return row
    if action == "assign_task":
        title = f"{TITLES[actor]} · {row['id']}"
        brief = PROMPTS[actor]
        if actor == "teammate":
            brief += f" I'm checking {PRIORITIES[w.career][1]}."
        if actor == "director" and row["kind"] == "bill":
            title = f"BACS release update · {row['id']}"
            brief = "Confirm the release status, any payment holds and when the batch will be ready."
        if actor == "director" and row["kind"] == "payable":
            title = f"Receiving exception · {row['id']}"
            brief = "Report the warehouse count, any payment hold and the expected second delivery."
        if row["id"] in HANDOVERS:
            sender, subject, request = HANDOVERS[row["id"]]
            if actor == sender:
                title = f"{subject} · {row['id']}"
                brief = request
        row = w.add("assignment", identifier("ASK"), title, "Open", links=[row], _sender=actor,
                    requested_by=w.name(actor), due_day=intent.day, start=intent.time, brief=brief)
        w.task(row, title, brief, intent.time, follow_up=True, points=0, due_day=intent.day,
               requested_by=w.name(actor))
        note = f"{brief} Day {intent.day} by {intent.time}, please."
    elif action == "set_deadline":
        note = f"I've moved the deadline to day {intent.day} at {intent.time}."
        w.change(row, "Open", due_day=intent.day, start=intent.time, _stage=0, note=note)
    elif action == "reassign":
        note = f"{w.name(intent.owner)} will take this from here."
        w.change(row, "Open", owner=intent.owner, note=note)
        if intent.owner == "teammate":
            w.later(45, "assignment.cover", row, actor="teammate")
    elif action == "escalate":
        note = "I've flagged the delivery risk to your manager. Please send a recovery plan."
        w.change(row, escalated=True, note=note)
        w.chat("manager", f"{w.name(actor)} raised {row['id']}. What's the blocker and who can help?")
    else:
        note = PROMPTS[actor] + " Where have you got to so far?"
        w.audit(row, "Update requested")
    w.chat(actor, f"{row['id']} · {row['title']}. {note}", record_id=row["id"])
    w.emit("assignment.changed", row, reason=action)
    return row


@on("work.delegated")
def request_handover(w, row, data):
    if row["id"] not in HANDOVERS:
        return
    sender = HANDOVERS[row["id"]][0]
    due = row["fields"]["update_due"]
    if w.clock < due:
        with w.acting(sender):
            apply(w, {"action": "assign_task", "record_id": row["id"], "day": w.day, "time": due},
                  offers(w, sender), automatic=True)


@on("assignment.changed")
def escalate_handover(w, row, data):
    if (row["status"] != "Overdue" or row["fields"].get("escalated")
            or data["reason"] != "manager check-in"):
        return
    sender = row["fields"]["_sender"]
    if sender != "manager" and any(key in HANDOVERS for key in row["links"]):
        with w.acting(sender):
            apply(w, {"action": "escalate", "record_id": row["id"]},
                  offers(w, sender), automatic=True)


def pending_updates(w, row):
    sender = HANDOVERS[row["id"]][0]
    return [item for item in w.linked(row, "assignment")
            if item["status"] != "Done" and item["fields"]["_sender"] == sender]


@on("evidence.ready")
def confirm_handover(w, row, data):
    if row["id"] in HANDOVERS:
        for item in pending_updates(w, row):
            w.change(item, "Done", handover=row["receipt"]["summary"])
            w.emit("assignment.changed", item, reason="update sent")


def cover_handover(w, row):
    for item in pending_updates(w, row):
        if item["owner"] == "you":
            apply(w, {"action": "reassign", "record_id": item["id"], "owner": "teammate"},
                  offers(w, "manager"), automatic=True)


def extend_handover(w, row):
    if row["day"] == w.day and w.clock < row["due"]:
        with w.acting("manager"):
            for item in pending_updates(w, row):
                apply(w, {"action": "set_deadline", "record_id": item["id"],
                           "day": w.day, "time": row["due"]}, offers(w, "manager"), automatic=True)
        w.change(row, update_due=row["due"])


@on("assignment.proposed")
def consider(w, row, data):
    try:
        apply(w, data["proposal"], data["offered"])
    except ActionError:
        log.info("persona.intent_rejected reason=policy count=1")


@on("assignment.changed")
def project(w, row, data):
    f = row["fields"]
    w.project("follow_up", id=row["task_id"], due_day=f["due_day"], deadline=f["start"],
              owner=row["owner"], overdue=row["status"] == "Overdue",
              status="done" if row["status"] == "Done" else "pending", review_status=row["status"])
    w.log("assignment.changed", f"{row['title']} · {data['reason'].replace('_', ' ')}", row)
    remember(w, f["_sender"], f"{row['id']} · {data['reason']} · {row['status']}")


@on("assignment.cover")
def cover(w, row, data):
    if row["owner"] == "teammate" and row["status"] != "Done":
        w.change(row, "Done", handover="Colleague took over the follow-up.")
        w.chat("teammate", f"I've picked up {row['id']} and replied to {row['fields']['requested_by']}.")
        w.emit("assignment.changed", row, reason="covered")


@operation("assignment", "handover", "Send handover", ("Open", "Overdue"),
           memo("update", "Outcome, evidence and next step"), when=lambda w, r: r["owner"] == "you")
def handover(w, row, update):
    require(len(update.split()) >= 5, "Describe the outcome and the next step.")
    sender = row["fields"]["_sender"]
    w.change(row, "Done", handover=update)
    w.project("message", person=sender, role="human", content=f"{row['id']} · {update}")
    w.emit("person.received", row, person=sender, text=update)
    w.emit("assignment.changed", row, reason="handover sent")


def start_day(w):
    # Colleagues can also initiate requests without a running model provider.
    schedule = {1: ("it", "IT-101", "11:00"), 2: ("teammate", "DOC-01", "14:00"),
                3: ("hr", "POL-03", "15:00"), 4: ("director", "SL-01", "16:00"),
                5: ("manager", "DOC-01", "15:00")}
    actor, target, deadline = schedule[w.day]
    if target in w.records and w.clock < deadline and eligible(actor, w.records[target]):
        with w.acting(actor):
            apply(w, {"action": "assign_task", "record_id": target, "day": w.day, "time": deadline},
                  offers(w, actor), automatic=True)


def minutes(day, time):
    hour, minute = map(int, time.split(":"))
    return (day - 1) * 480 + (hour - 9) * 60 + minute


def chase(w):
    # Keep the request separate from the scored work. An overdue message must
    # never invalidate an open form, move the deadline or grant a receipt.
    for case in w.records.values():
        due = case["fields"].get("update_due")
        if not due or not case.get("daily") or case["day"] != w.day or w.clock <= due:
            continue
        if case.get("review") or not eligible("manager", case) or case["id"] in w.state.get("late_updates", []):
            continue
        if case["kind"] == "investigation" and case["fields"].get("disposition") == case["fields"]["_verdict"]:
            continue
        with w.acting("manager"):
            w.state.setdefault("late_updates", []).append(case["id"])
            apply(w, {"action": "request_update", "record_id": case["id"]}, offers(w, "manager"), automatic=True)
    for row in w.rows("assignment"):
        if row["status"] == "Done" or row["owner"] != "you":
            continue
        fields = row["fields"]
        late = minutes(w.day, w.clock) - minutes(fields["due_day"], fields["start"])
        stage = fields.get("_stage", 0)
        if late < -30 or stage == 3:
            continue
        # One working hour between reminders, even if the student repeatedly refreshes.
        if stage and minutes(w.day, w.clock) - fields.get("_last_chase", -60) < 60:
            continue
        sender = fields["_sender"]
        if stage == 0:
            actor = sender
            note = f"Due day {fields['due_day']} at {fields['start']}. {fields.get('brief', PROMPTS[sender])}"
        elif stage == 1 and late > 0:
            actor = "manager"
            note = f"{w.name(sender)} is waiting on this. Tell me what's blocked and give me a new ETA."
        elif stage == 2 and late >= 240:
            actor = "manager"
            note = "We're still waiting. I'll include this missed handover in our review. Let's agree a recovery plan."
            w.state.setdefault("delivery_notes", []).append(
                f"Day {w.day} · {row['id']} · {row['title']} missed its day {fields['due_day']} deadline. "
                "Flag delays early and agree a revised ETA with the requester.")
        else:
            continue
        with w.acting(actor):
            w.change(row, "Overdue" if late > 0 else "Open", _stage=stage + 1,
                     _last_chase=minutes(w.day, w.clock), note=note)
            w.chat(actor, f"{row['id']} · {row['title']}. {note}", record_id=row["id"])
            w.emit("assignment.changed", row, reason=("reminder", "manager check-in", "review note")[stage])
