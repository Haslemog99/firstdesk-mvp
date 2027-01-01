"""Mongo adapter. No replica set or external queue is needed for the simulator."""
from __future__ import annotations

from threading import RLock
from bson import BSON
from pymongo.errors import DuplicateKeyError

from tool_dispatch import ActionError, require
from . import assistants, audit
from .engine import Workspace, new_state
from .intents import chase


# Bound memory while serializing delivery and resets on the single-worker app.
_locks = [RLock() for _ in range(128)]


def simulation_lock(simulation_id):
    return _locks[hash(simulation_id) % len(_locks)]


class Store:
    def __init__(self, db, simulation_id, session_id):
        self.db = db
        self.simulation_id = simulation_id
        self.session_id = session_id
        self.collection = db["workspaces"]
        self.lock = simulation_lock(simulation_id)

    def apply(self, session, people, seed_day, *, clock, command=None, run_id=None,
              request_id=None, now=None):
        """Commit all record changes once, then flush projections in order.

        A crash between writes leaves an entry to replay on the next tick or command.
        IDs stay stable across replays. Clients must send the version they saw.
        """
        generation = session.get("run_id") or session["started_at"]
        require(not run_id or run_id == generation, "This simulation has changed. Reopen the desktop.")
        with self.lock:
            active = self.db["sessions"].find_one(
                {"session_id": self.session_id, "sim_id": self.simulation_id},
                {"run_id": 1, "started_at": 1, "current_day": 1},
            )
            require(active and (active.get("run_id") or active.get("started_at")) == generation
                    and active.get("current_day", 1) == session.get("current_day", 1),
                    "Your desk has changed. Refresh to continue.")
            for _ in range(4):
                previous = self.collection.find_one({"_id": self.simulation_id})
                state = previous or new_state(
                    self.simulation_id, generation, session["career"], people,
                    session["company"], session["title"],
                )
                require(state["run_id"] == generation, "Refresh to open the current simulation.")
                state["level"] = session.get("experience_level", "studied")
                workspace = Workspace(state, now=now, clock=clock)
                # Migrate an in-flight desk created before the assistant policy
                # on its first write. Fresh desks are seeded by start_day below.
                if previous and "POL-04" not in workspace.records and "POL-01" in workspace.records:
                    with workspace.acting("system"):
                        assistants.onboard(workspace)
                from . import seed_role
                if previous and not state.get("career_day") and workspace.day and workspace.career in ("grc", "cybersecurity"):
                    with workspace.acting("system"):
                        seed_role(workspace, self.db)
                        workspace.changed = True
                # A run keeps its original task set and entry points on upgrade.
                state["role_desk"] = bool(session.get("role_desk"))
                while workspace.day < session.get("current_day", 1):
                    workspace.day += 1
                    state["day"] = workspace.day
                    with workspace.acting("system"):
                        workspace.tick()
                        seed_day(workspace)
                    workspace.changed = True
                workspace.tick()
                if workspace.career == "grc":
                    with workspace.acting("system"):
                        audit.final_returns(workspace, self.db)
                chase(workspace)
                result = None
                if command and (not request_id or request_id not in state["handled"]):
                    result = command(workspace)
                    if request_id and not isinstance(result, ActionError):
                        state["handled"].append(request_id)
                        del state["handled"][:-100]
                        workspace.changed = True
                if workspace.changed:
                    version = state["revision"]
                    state["revision"] += 1
                    require(len(BSON.encode(state)) < 15_000_000, "Workspace storage limit reached.")
                    if previous is None:
                        try:
                            self.collection.insert_one(state)
                        except DuplicateKeyError:
                            continue
                    else:
                        saved = self.collection.replace_one(
                            {"_id": self.simulation_id, "run_id": generation, "revision": version},
                            state,
                        )
                        if not saved.matched_count:
                            continue
                if state["outbox"]:
                    for item in state["outbox"]:
                        self.deliver(item, generation)
                    self.collection.update_one(
                        {"_id": self.simulation_id, "run_id": generation},
                        {"$pull": {"outbox": {"id": {"$in": [i["id"] for i in state["outbox"]]}}}},
                    )
                    state["outbox"] = []
                # Returned rejections commit the first-attempt grade. Raised errors roll back.
                if isinstance(result, ActionError):
                    raise result
                return workspace, result
        raise ActionError("A colleague is editing this workspace. Please try again.")

    def deliver(self, item, run_id):
        data = item["data"]
        kind = item["kind"]
        key = item["id"]
        scope = {"simulation_id": self.simulation_id}
        base = {**scope, "id": key, "day": item["day"], "run_id": run_id,
                "created_at": item["at"], "ts": item["at"], "time": item["time"]}

        def insert(collection, **fields):
            self.db[collection].update_one(
                {**scope, "_id": f"{self.simulation_id}:{key}"},
                {"$setOnInsert": {**base, **fields}}, upsert=True,
            )

        if kind == "email":
            defaults = {"read": False, "replied": False, "priority": "medium", "to": "you",
                        "category": "workspace", "requires_action": False}
            insert("emails", **{**defaults, **data})
        elif kind == "message":
            insert("agent_memory", session_id=self.session_id, **data)
        elif kind == "channel":
            insert("slack_messages", system=True, **data)
        elif kind == "standing":
            self.db["reputation"].update_one(
                {**scope, "session_id": self.session_id}, {"$set": data})
        elif kind == "sent":
            insert("sent_mail", **data)
        elif kind == "repeat_phish":
            insert("siem_alerts", id="ALERT-9207", alert_id="SOC-9207", title="Reported reset message recirculated",
                   source="Email Gateway", source_detail="Postscreen", log_source="Postscreen (Email Gateway)",
                   timestamp=item["at"], event_time=item["at"], detection_time=item["at"],
                   severity="HIGH", confidence=97, threat_type="Phishing", status="open", triage_status="new",
                   hostname="MAIL-02", affected_user=data["affected_user"], related_alerts=[data["original"]],
                   description="A forwarded copy of MSG-207 reached two more mailboxes. Check the scope of the purge.",
                   raw_log="Postscreen · MSG-207 · forwarded · 2 recipients · no clicks observed",
                   correct_action="escalate", is_real_threat=True, points=5)
        elif kind == "task":
            defaults = {
                "status": "pending", "review_status": "open", "points": 10, "owner": "you",
                "expected_artifacts": ["workspace_record:" + data["record_id"]],
            }
            insert("tasks", **{**defaults, **data})
        elif kind == "task_deadline":
            self.db["tasks"].update_one(
                {**scope, "run_id": run_id, "id": data["id"], "record_id": data["record_id"],
                 "daily": True, "status": "pending"},
                {"$set": {"deadline": data["deadline"]}},
            )
        elif kind == "follow_up":
            self.db["tasks"].update_one(
                {**scope, "run_id": run_id, "id": data["id"], "follow_up": True},
                {"$set": data},
            )
        elif kind == "action":
            insert("user_actions", kind="workspace", tool=data["tool"],
                   record_id=data["record_id"], action=f"tool:{data['tool']}:{data['action']}")
        elif kind == "journal":
            self.db["spreadsheets"].update_one(
                {**scope, "journal_entries.ref": {"$ne": data["ref"]}},
                {"$push": {"journal_entries": data["journal"],
                           "general_ledger": {"$each": data["entries"]}}},
            )
        elif kind == "invoice":
            self.db["invoices"].update_one({**scope, "id": data["id"]}, {"$set": data})
        elif kind == "answered":
            self.db["emails"].update_many(
                {**scope, "run_id": run_id, "record_id": data["record_id"], "requires_action": True},
                {"$set": {"replied": True}})
        elif kind == "handover":
            # Recovery may already have resolved this incident before the case closes.
            tickets = self.db["jira_tickets"]
            query = {**scope, "id": data["id"]}
            tickets.update_one(query, {"$set": {"handover": data["handover"], "timeline": data["timeline"]}})
            if data["resolved"]:
                tickets.update_one(query, {"$set": {"status": "closed"}})
            else:
                tickets.update_one({**query, "status": "open"}, {"$set": {"status": "in_progress"}})
        elif kind == "ticket":
            self.db["jira_tickets"].update_one(
                {**scope, "id": data["id"]},
                {"$set": data, "$setOnInsert": {**scope, "day": item["day"],
                                                "created_at": item["at"]}}, upsert=True,
            )
        elif kind == "campaign":
            self.db["campaigns"].update_one(
                {**scope, "id": data["id"]}, {"$set": data},
            )
        elif kind.startswith("audit_") or kind == "control_test":
            audit.deliver(self.db["grc_controls"], scope, item, insert)
        elif kind == "containment":
            if data["status"] == "Isolated":
                alert = self.db["siem_alerts"].find_one({**scope, "id": data["alert_id"]}, {"related_alerts": 1})
                related = [data["alert_id"], *((alert or {}).get("related_alerts") or [])]
                self.db["siem_alerts"].update_many(
                    {**scope, "hostname": data["host"], "edr_telemetry.process_tree.0": {"$exists": True},
                     "id": {"$in": related}, "day": {"$lte": item["day"]},
                     "edr_telemetry.host_status": {"$ne": "contained"}},
                    {"$set": {"edr_telemetry.host_status": "contained", "edr_telemetry.contained_at": item["at"]}},
                )
            self.db["siem_alerts"].update_one(
                {**scope, "id": data["alert_id"]},
                {"$set": {"containment_review": data["status"]}},
            )
        else:
            raise ValueError(f"Unknown projection {kind!r}")
