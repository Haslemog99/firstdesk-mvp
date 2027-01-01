"""Desktop notifications use the same visible records as Mail, Chat and Activity."""

from .scope import sim_id


def candidates(view, emails, agent_comms, slack):
    for event in view["events"]:
        if event["topic"] != "work.recorded":
            yield "record", event["id"], event["record_id"], "", event["summary"]

    scope = {"simulation_id": sim_id()}
    # System posts use sender/timestamp, while ordinary chat uses author/ts.
    # Poll by insertion order so both formats reach the latest-message window.
    recent = slack.find(
        {**scope, "author": {"$ne": "you"}}, {"channel": 1, "author": 1, "sender": 1, "text": 1, "id": 1}
    ).sort("_id", -1).limit(30)
    for message in reversed(list(recent)):
        key = message.get("id") or str(message["_id"])
        sender = message.get("author") or message.get("sender") or "System"
        yield "chat", key, message["channel"], sender, message["text"]

    for message in view["messages"]:
        if message.get("role") == "human":
            continue
        thread = message.get("person") or "team"
        sender = message.get("speaker") or message.get("person") or "manager"
        name = view["people"].get(sender, {}).get("name", sender)
        yield "chat", message["id"], thread, name, message["content"]

    for copy in agent_comms.find({**scope, "visible_to_user": True}, {"id": 1, "from_agent": 1, "subject": 1}):
        yield "inbox", copy["id"], copy["id"], copy["from_agent"], copy["subject"]
    visible_mail = {
        **scope, "read": {"$ne": True}, "folder": {"$in": [None, "inbox"]},
        "$or": [{"day": {"$lte": view["day"]}}, {"day": {"$exists": False}}],
    }
    # The manager's next-day briefing is inserted after the day's pack.
    for mail in emails.find(visible_mail, {"id": 1, "from_name": 1, "subject": 1}).sort("_id", 1):
        yield "inbox", mail["id"], mail["id"], mail.get("from_name", "Mail"), mail["subject"]


def collect(sessions, query, items):
    """Remember identities for the whole run, and only the last 30 previews."""
    session = sessions.find_one(query, {"notices": 1})
    if session is None:
        return None
    state = session.get("notices", {"seen": [], "history": [], "read": 0, "cleared": 0})
    seen = set(state["seen"])
    previous = len(seen)
    for kind, key, target, sender, body in items:
        identity = f"{kind}:{key}"
        if identity in seen:
            continue
        seen.add(identity)
        state["seen"].append(identity)
        state["history"].insert(0, {
            "seq": len(seen), "kind": kind, "target": target, "sender": sender, "body": body[:128],
        })
    if "notices" not in session:
        # Existing items on the first visit form a silent history.
        state["read"] = len(seen)
    if "notices" not in session or len(seen) != previous:
        del state["history"][30:]
        sessions.update_one(query, {"$set": {"notices": state}})
    return {"history": state["history"], "read": state["read"], "cleared": state["cleared"],
            "through": len(seen), "previous": previous}
