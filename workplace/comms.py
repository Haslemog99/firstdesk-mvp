"""Direct conversations and mail use the same directory, clock and private memories."""
from . import conduct, intents, people
from .engine import identifier
from tool_dispatch import require


def thread(collection, session_id, role, limit=80):
    scope = {"session_id": session_id, "person": role}
    if role == "team":
        # Old conversations predate the named DM threads.
        scope["person"] = {"$in": ["team", None]}
    rows = collection.find(scope, {"_id": 0}).sort("ts", -1).limit(limit)
    return list(reversed(list(rows)))


def send(w, person, text, history, *, subject="", attachment="", cc="", thread_id="",
         reply=False, mailbox="Personal", team=False, draft_id="", hr_thread=False):
    require(person in people.STYLES and person != cc, "Choose a colleague or client.")
    require(not cc or cc in people.STYLES, "Select a valid CC.")
    require(len(w.state["scheduled"]) < 390, "Wait for pending messages to arrive.")
    is_email = bool(subject)
    require(is_email or not (draft_id or attachment or cc), "Add a subject to send this email.")
    shared_mailbox = is_email and mailbox == "Team"
    shared = team or shared_mailbox or bool(cc)
    # Copying a colleague affects audience etiquette, not the privacy of a
    # Personal mailbox. Only an explicit Team email or channel is public.
    private_hr = hr_thread or ("hr" in (person, cc) and not (team or shared_mailbox))
    # An email's caller supplies the direct conversation, even when the
    # student is composing from a shared mailbox. Never quote that DM here.
    if is_email and shared:
        history = []
    recipient = w.people[person]
    ref = identifier("MSG")
    assessment = conduct.assess(
        w, text, "Email" if is_email else "Chat", person=person, ref=ref, reply=reply, respond=False,
        public=shared, external="client" in (person, cc),
        subject=subject if not reply else "",
    ) or {}
    safe_text = conduct.quote(text, private_hr or assessment.get("sensitive", False))
    if is_email:
        if draft_id:
            require(w.state.get("drafts", {}).pop(draft_id, None), "Draft already sent or deleted.")
        if attachment:
            doc = w.get(attachment, "document")
            require(doc["fields"]["permission"] in ("Team edit", "Team view"),
                    "Share the file with your team before sending it.")
            require("client" not in (person, cc), "Team files cannot be sent outside the company.")
        if not reply:
            w.project("sent", to_name=recipient["name"], to_role=recipient["role"],
                      to_email=recipient["email"], subject=subject, body=text,
                      thread_id=thread_id or ref, attachment=attachment, mailbox=mailbox,
                      cc=w.people[cc]["email"] if cc else "")
        if cc:
            w.emit("person.received", person=cc, text=f"CC · {safe_text}")
    else:
        w.project("message", person="team" if team else person, role="human", content=text, message_id=ref)
    w.emit("person.received", person=person, text=safe_text)
    if private_hr and is_email:
        subject = "Personal HR correspondence"
    if assessment.get("response"):
        w.people[person]["mood"] = "Concerned"
        safe_subject = "Your message" if conduct.unsafe(subject) or assessment["sensitive"] else subject
        w.later(people.delay(w, person), "person.reply", actor=person, text=assessment["response"],
                team=False, email=is_email, subject="Re: " + safe_subject, thread_id=thread_id or ref,
                parent_id=ref, mailbox="Personal", hr_thread=private_hr)
        return {"id": ref}
    if people.presence(w, person) == "Out of office":
        response = "I'm out of the office today. Please send urgent decisions to your manager. I'll pick up the rest tomorrow."
        if is_email:
            w.mail(person, f"Automatic reply · {subject}", response, thread_id=thread_id or ref,
                   mailbox=mailbox, hr_thread=private_hr)
        elif team:
            w.project("message", person="team", speaker=person, role="ai", content=response, parent_id=ref)
        else:
            w.chat(person, response)
        return {"id": ref}
    history = [(role, msg) for role, msg in history if not conduct.unsafe(msg) and not conduct.PERSONAL.search(msg)]
    fallback = people.fallback(w, person, text, history)
    if conduct.unsafe(fallback):
        fallback = conduct.CORRECTIONS[person]
    w.later(people.delay(w, person), "person.reply", actor=person, text=fallback, team=team,
            email=is_email, subject=subject if subject.lower().startswith("re:") else "Re: " + subject,
            thread_id=thread_id or ref, parent_id=ref, mailbox=mailbox, hr_thread=private_hr)
    # HR's direct conversations stay local. A later public question must not
    # carry the same colleague's private recollections into a provider request.
    if private_hr:
        return {"id": ref}
    return {"id": ref, "prompt": people.context(w, person), "run_id": w.state["run_id"],
            "offered": intents.offers(w, person),
            "observations": [] if shared else w.state["memories"].get(person, [])[-10:],
            "message": f"{subject}\n{text}".strip(), "history": history[-16:]}


def replace_reply(w, message_id, text, proposal=None, offered=None):
    # A provider timeout or restart leaves the already-queued contextual response intact.
    for item in w.state["scheduled"]:
        if item["topic"] == "person.reply" and item["data"]["parent_id"] == message_id:
            item["data"]["text"] = text[:2000]
            if proposal and proposal["record_id"] in (offered or {}):
                key = proposal["record_id"]
                item["data"].update(proposal=proposal, offered={key: offered[key]})
            w.changed = True
            return


def draft(w, person, record_id):
    require(person in people.STYLES, "Choose a recipient first.")
    record = w.get(record_id)
    require(record["kind"] not in ("employee", "payroll", "complaint", "profile", "directory")
            and record["fields"].get("permission") != "Private", "Choose a shareable record.")
    require(person != "client" or record["kind"] in ("campaign", "feature", "order", "invoice"),
            "Choose an external-facing record for the client.")
    return (f"Hi {w.name(person).split()[0]},\n\n"
            f"A quick update on {record['id']} ({record['title']}). "
            f"The current status is {record['status'].lower()}. "
            f"{'I am' if record['owner'] == 'you' else w.name(record['owner']) + ' is'} responsible. "
            "Could you confirm whether this meets your needs?\n\n"
            f"Thanks,\n{w.name('you')}")
