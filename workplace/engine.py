"""One simulation's transactional state. Rules only modify this in-memory copy."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import re
import time
import uuid

from tool_dispatch import ActionError, dispatch_record, record_actions, require
from workplace_physics import EventBus


bus = EventBus()
on = bus.on


def identifier(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def new_state(simulation_id, run_id, career, people, company, title):
    return {
        "_id": simulation_id, "simulation_id": simulation_id, "run_id": run_id,
        "revision": 0, "day": 0, "career": career, "people": people,
        "company": company, "title": title, "records": {}, "events": [],
        "scheduled": [], "outbox": [], "handled": [], "memories": {},
    }


class Workspace:
    def __init__(self, state, now=None, clock="09:00"):
        self.state = state
        self.records = state["records"]
        self.people = state["people"]
        self.career = state["career"]
        self.day = state["day"]
        self.actor = "you"
        self.now = time.time() if now is None else now
        self.ts = datetime.fromtimestamp(self.now, timezone.utc).isoformat()
        self.clock = clock
        self.changed = False

    @contextmanager
    def acting(self, actor):
        previous = self.actor
        self.actor = actor
        try:
            yield
        finally:
            self.actor = previous

    def name(self, role):
        return self.people.get(role, {}).get("name", role)

    def rows(self, kind):
        return [r for r in self.records.values() if r["kind"] == kind]

    def linked(self, row, kind):
        return [self.records[k] for k in row["links"] if self.records[k]["kind"] == kind]

    def brief(self, row, title, description, due="16:00"):
        row["fields"].setdefault("update_due", due)
        self.task(row, title, description, due, priority="high", points=25, daily=True)
        self.mail("manager", f"{row['id']} · {title}",
                  f"{description}\n\nSend me the work through Tasks by {due}.",
                  record_id=row["id"], priority="high")
        self.emit("work.delegated", row)

    def get(self, record_id, kind=None):
        row = self.records.get(record_id)
        require(row and (not kind or row["kind"] == kind), "Record unavailable in this workspace.")
        return row

    def add(self, kind, record_id, title, status, owner="you", *, links=(), **fields):
        require(re.fullmatch(r"[A-Za-z0-9_-]{1,110}", record_id), "Invalid record reference.")
        require(record_id not in self.records, f"{record_id} already exists.")
        require(len(self.records) < 1200, "This workspace is full.")
        row = {
            "id": record_id, "kind": kind, "title": title, "owner": owner, "status": status,
            "day": self.day, "created_at": self.ts, "updated_at": self.ts,
            "version": 0, "fields": fields, "links": [], "history": [],
        }
        self.records[record_id] = row
        self.audit(row, f"Created · {status}")
        for other in links:
            self.link(row, other)
        self.emit("record.created", row)
        return row

    def link(self, row, other):
        if isinstance(other, str):
            other = self.get(other)
        for source, target in ((row, other), (other, row)):
            if target["id"] not in source["links"]:
                source["links"].append(target["id"])
                self.audit(source, f"Linked {target['id']}")

    def audit(self, row, summary):
        self.changed = True
        row["version"] += 1
        row["updated_at"] = self.ts
        row["history"].append({
            "at": self.ts, "day": self.day, "time": self.clock, "actor": self.actor,
            "summary": summary[:500],
        })
        del row["history"][:-80]

    def change(self, row, status=None, *, owner=None, note=None, **fields):
        before = row["status"]
        if status:
            row["status"] = status
        if owner:
            row["owner"] = owner
        row["fields"].update(fields)
        summary = f"{before} → {status}" if status and status != before else "Updated"
        self.audit(row, f"{summary} · {note}" if note else summary)
        self.emit("record.updated", row, previous=before)

    def act(self, record_id, version, key, params):
        row = self.get(record_id)
        require(row["version"] == version, "Someone updated this record. Refresh and try again.")
        message = dispatch_record(self, row, key, params)
        if isinstance(message, ActionError):
            # A scored rejection saves only the evidence, never a sent message or receipt.
            return message
        from .conduct import record_communication
        record_communication(self, row, key, params)
        # Even commands creating a related record leave evidence on the source.
        self.audit(row, key.replace("_", " ").capitalize())
        self.emit("work.recorded", row, action=key)
        return message or f"{row['id']} · {row['status']}"

    def emit(self, topic, row=None, **data):
        bus.publish(topic, self, row, data)

    def log(self, topic, summary, row=None):
        self.changed = True
        self.state["events"].append({
            "id": identifier("EV"), "at": self.ts, "day": self.day, "time": self.clock,
            "actor": self.actor, "topic": topic, "summary": summary[:300],
            "record_id": row["id"] if row else "",
        })
        del self.state["events"][:-100]

    def later(self, seconds, topic, row=None, *, actor="system", **data):
        require(len(self.state["scheduled"]) < 400, "Please let pending work finish syncing.")
        self.changed = True
        self.state["scheduled"].append({
            "due": self.now + seconds, "day": self.day, "topic": topic, "actor": actor,
            "record_id": row["id"] if row else None, "data": data,
        })

    def tick(self):
        for item in sorted(self.state["scheduled"], key=lambda entry: entry["due"]):
            if item["due"] > self.now and item["day"] == self.day:
                continue
            self.changed = True
            self.state["scheduled"].remove(item)
            row = self.records.get(item["record_id"])
            with self.acting(item["actor"]):
                self.emit(item["topic"], row, **item["data"])

    def project(self, kind, **data):
        # The outbox is saved in the same document as the state mutation.
        self.changed = True
        self.state["outbox"].append({
            "id": identifier("FD"), "kind": kind, "day": self.day, "at": self.ts,
            "time": self.clock, "data": data,
        })

    def mail(self, sender, subject, body, **extra):
        from .conduct import unsafe
        if unsafe(subject):
            subject = "Update on your work item"
        if unsafe(body):
            body = "Please open the linked record to check the details privately."
        person = self.people.get(sender, {})
        self.project("email", from_name=person.get("name", sender),
                     from_role=person.get("role", "Operations"),
                     from_email=person.get("email", "updates@office.example"),
                     subject=subject, body=body, **extra)
        self.emit("person.sent", None, person=sender, text=subject)

    def chat(self, sender, text, channel=None, **extra):
        from .conduct import unsafe
        if unsafe(text):
            text = "Please check the original record privately and let me know how you plan to proceed."
        if channel:
            self.project("channel", author=self.name(sender), text=text, channel=channel, **extra)
        else:
            self.project("message", person=sender, role="ai", content=text, **extra)
        self.emit("person.sent", None, person=sender, text=text)

    def task(self, row, title, description, due="16:00", *, priority="medium", **extra):
        self.emit("work.assigned", row, title=title, description=description,
                  deadline=due, priority=priority, **extra)

    def finish(self, row, summary):
        """Only the rule that verifies an outcome can issue a completion receipt."""
        if not row.get("task_id") or row.get("receipt"):
            return
        self.audit(row, "Evidence · " + summary)
        row["receipt"] = {"task_id": row["task_id"], "version": row["version"],
                          "day": self.day, "time": self.clock, "at": self.ts, "summary": summary[:500]}
        self.log("evidence.ready", f"{row['id']} · {summary}", row)
        self.emit("evidence.ready", row)

    def review(self, row, *, reviewer="manager", pending="Pending approval", approved="Approved",
               reason="", decline="", seconds=12):
        require(self.actor != reviewer and reviewer != "you" and reviewer in self.people,
                "Choose an independent approver.")
        require(not row.get("review"), "A review is already in progress.")
        row["review"] = {"reviewer": reviewer, "requester": self.actor, "requested_at": self.ts}
        self.change(row, pending, note=f"Sent to {self.name(reviewer)}. {reason}".strip())
        self.emit("review.requested", row, reviewer=reviewer)
        self.later(seconds, "review.decided", row, actor=reviewer, approved=approved, decline=decline)

    def public(self):
        from .office import public_record
        from .people import presence
        return {
            "run_id": self.state["run_id"], "revision": self.state["revision"],
            "company": self.state["company"], "title": self.state["title"],
            "day": self.day, "career": self.career, "clock": self.clock,
            "people": {key: {**person, "presence": presence(self, key)}
                       for key, person in self.people.items()},
            "records": [{**public_record(r), "actions": record_actions(self, r)}
                        for r in self.records.values()],
            "events": self.state["events"][-30:],
            "drafts": list(self.state.get("drafts", {}).values()),
        }


@on("review.decided")
def decide(w, row, data):
    review = row.get("review")
    if not review or review["reviewer"] != w.actor or w.actor == review["requester"]:
        return
    row.pop("review")
    decline = data["decline"]
    w.change(row, "Rejected" if decline else data["approved"], note=decline or "Review signed off")
    w.chat(w.actor, f"{row['id']} · {row['title']} — {decline or row['status']}.")
    w.emit("review.rejected" if decline else "review.approved", row, **review)


@on("work.assigned")
def assign(w, row, data):
    if row.get("task_id"):
        return
    row["task_id"] = identifier("TASK")
    w.project("task", id=row["task_id"], record_id=row["id"],
              evidence_version=row["version"], **data)
    w.log("work.assigned", f"{row['id']} added to Tasks · due {data['deadline']}", row)
    if data.get("daily"):
        row["daily"] = True
    if not data.get("follow_up") and not w.state.get("conduct", {}).get("trusted"):
        w.later(90, "manager.follow_up", row, actor="manager")


@on("work.recorded")
def record_work(w, row, data):
    row["last_work"] = {"version": row["version"], "action": data["action"], "at": w.ts}
    if row["fields"].get("permission") != "Private":
        w.log("work.recorded", f"{row['id']} · {data['action'].replace('_', ' ')} · {row['status']}", row)
    w.project("action", record_id=row["id"], tool=row["kind"], action=data["action"])
