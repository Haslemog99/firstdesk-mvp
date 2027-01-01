"""The shared office, career workspaces and their integration with existing tools."""
from . import assistants, audit, conduct, employee_relations, engineering, finance, intents, office, people, procurement, soc
from . import marketing, product
from .store import Store, simulation_lock

__all__ = ["Store", "simulation_lock", "office", "people", "start_day", "legacy_event"]


def start_day(w, db, meetings):
    office.seed(w, meetings)
    employee_relations.onboard(w)
    assistants.onboard(w)
    seed_role(w, db)
    people.start_day(w)
    intents.start_day(w)
    w.log("day.started", f"Day {w.day} · {w.state['title']}")


CAREER_DESKS = {
    "accountant": finance.seed, "procurement": procurement.seed, "developer": engineering.seed, "pm": product.seed,
    "marketing": marketing.seed,
}


def seed_role(w, db):
    if w.career == "cybersecurity":
        soc.seed(w, db)
    elif w.career == "grc":
        audit.day_start(w, db)
    elif w.state.get("role_desk") and w.career in CAREER_DESKS:
        CAREER_DESKS[w.career](w, db)
    w.state["career_day"] = w.day


def legacy_event(w, topic, payload):
    """Route only public, server-observed facts. Never copy scoring keys into the event log."""
    if topic == "slack_posted" and payload.get("id"):
        conduct.assess(w, payload["text"], "Chat", ref=payload["id"], public=True)
    descriptions = {
        "alert_triaged": ("Alert", (payload.get("alert") or {}).get("id")),
        "task_completed": ("Submitted for review", (payload.get("task") or {}).get("id")),
        "discrepancy_flagged": ("Reconciliation flag", payload.get("date")),
        "campaign_updated": ("Campaign edit", payload.get("campaign_id")),
        "ticket_updated": ("Ticket update", payload.get("id")),
        "grc_verdict": ("Evidence reviewed", payload.get("id")),
        "grc_request": ("Audit request", payload.get("id")),
        "generic_action": (payload.get("name"), payload.get("action")),
        "checklist_submitted": ("Checklist submitted", payload.get("kind")),
    }
    if topic in descriptions:
        label, ref = descriptions[topic]
        text = f"{label} · {ref}"
        w.log(topic, text)
        people.remember(w, "manager", text)
    w.emit("legacy." + topic, None, **payload)
