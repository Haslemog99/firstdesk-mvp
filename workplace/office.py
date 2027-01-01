"""Shared office services. Role workflows publish into these same records."""
import csv
import io
import re

from tool_dispatch import Input, choice, memo, operation, require
from .engine import identifier, on
from .finance_data import RECEIPT_THRESHOLD


def public_record(row):
    fields = {k: v for k, v in row["fields"].items() if not k.startswith("_")}
    if fields.get("format") == "Spreadsheet" and fields.get("content"):
        fields["cells"] = list(csv.reader(io.StringIO(fields["content"])))
    return {**row, "fields": fields}


def colleagues(w, _row):
    return [person["name"] for key, person in w.people.items()
            if key != "client" and person.get("active", True)]


def role_for(w, name):
    return next((key for key, person in w.people.items() if person["name"] == name), "you")


def seed(w, meetings):
    if w.day == 1:
        for role, person in w.people.items():
            if role == "client":
                continue
            w.add("directory", f"EMP-{role}", person["name"], "Active", role,
                  role=person["role"], email=person["email"], location=person.get("location", "London"),
                  manager=w.name("director" if role == "manager" else "manager"),
                  identity="Provisioned", mfa="Enrolled", access="Mail, chat, documents")
        w.add("profile", "ME-01", "My employment", "Active", job=w.state["title"],
              manager=w.name("manager"), holiday_days=24, payslip="April · Statement available",
              next_review="Day 5 · 15:30", probation="90 days")
        w.add("access", "IAM-01", "Application access", "Connected", sso="Office account",
              device="LT-4031 · encrypted", mfa="Authenticator enrolled", links=["EMP-you"],
              apps=["Mail", "Chat", "Office files"])
        w.add("leave", "LV-100", "Annual leave", "Draft", balance=24, approver=w.name("manager"))
        create_ticket(w, "Laptop and account setup", "Identity", "Individual", "Normal",
                      "Confirm single sign-on and authentication, then check application access.",
                      "IT-101", requester="you")
        w.add("document", "POL-01", "Expenses & purchasing policy", "Published", "hr",
              format="Policy", permission="Read only", version=1,
              content=f"Keep itemised receipts for claims over £{RECEIPT_THRESHOLD}. Request three quotes on spend over "
                      "£5,000. Verify bank changes via a known phone number. Never approve your own request.")
        w.add("document", "POL-02", "Data handling and leave", "Published", "hr",
              format="Policy", permission="Read only", version=1,
              content="Use private cases for pay or conduct queries. Share the minimum necessary. "
                      "Annual leave is booked in whole days and needs manager approval.")
        w.add("document", "DOC-01", "Handover notes", "Draft", format="Document",
              permission="Team edit", version=1, content="Open items\n\nDecisions\n\nNext steps")
        w.add("document", "XL-01", "Weekly tracker", "Draft", format="Spreadsheet",
              permission="Team edit", version=1, content="Item,Owner,Hours\nBriefing,You,1\nReview,Team,2")
        w.add("document", "SL-01", "Weekly update", "Draft", format="Slides",
              permission="Team edit", version=1, content="This week\nWork completed\n---\nNext week\nDependencies")
    for meeting in meetings:
        key = f"CAL-{meeting['id']}"
        if key not in w.records:
            w.add("calendar", key, meeting["title"], "Invited", meeting.get("host_key", "manager"),
                  start=meeting["sim_time"], agenda=meeting["ask"], meeting_id=meeting["id"],
                  attendees=[w.name("manager"), w.name("teammate"), w.name("you")],
                  duration="30 min", availability="Tentative")
    if not meetings:
        w.add("calendar", f"CAL-{w.day}", "Team check-in", "Invited", "manager",
              start="11:30", agenda="Priorities and blockers", duration="15 min",
              attendees=[w.name("manager"), w.name("you")], availability="Tentative")


@operation("profile", "payslip", "View my payslip")
def payslip(w, row):
    if "PAY-ME" not in w.records:
        w.add("document", "PAY-ME", "My payslip · April", "Issued", links=[row],
              format="Payslip", permission="Private", version=1,
              content="Example pay statement · April\nGross £2,400\nTax £270\nNational insurance £108\nNet £2,022")
    return "Your private statement is in Files."


@operation("leave", "submit", "Submit request", ("Draft", "Rejected"),
           Input("start", "First day", "date"), Input("days", "Working days", "number"),
           choice("leave_type", "Type", ("Annual leave", "Personal day")))
def request_leave(w, row, start, days, leave_type):
    require(days > 0, "Enter at least one day.")
    available = w.get("ME-01")["fields"]["holiday_days"]
    w.change(row, start=start, days=days, leave_type=leave_type)
    w.review(row, pending="Submitted", decline="Exceeds your remaining leave balance" if days > available else "")


@operation("leave", "new", "New request", ("Approved",))
def new_leave(w, row):
    require(all(item["status"] == "Approved" for item in w.rows("leave")),
            "Finish the existing request first.")
    w.add("leave", identifier("LV"), "Annual leave", "Draft",
          balance=w.get("ME-01")["fields"]["holiday_days"], approver=w.name("manager"))


@operation("calendar", "respond", "Respond", ("Invited", "Accepted", "Tentative", "Declined"),
           choice("response", "Attendance", ("Accepted", "Tentative", "Declined")),
           Input("message", "Message to organiser", optional=True))
def rsvp(w, row, response, message):
    w.change(row, response, availability={"Accepted": "Busy", "Tentative": "Tentative",
                                         "Declined": "Free"}[response], reply=message)
    w.emit("calendar.responded", row, response=response)


def invitees(w, row):
    return [name for name in colleagues(w, row) if name != w.name("you")]


def minutes_since_midnight(time):
    hour, minute = map(int, time.split(":"))
    return hour * 60 + minute


@operation("calendar", "create", "New invite", (), Input("title", "Subject"),
           choice("guest", "Attendee", invitees), Input("start", "Start", "time"),
           memo("agenda", "Agenda"))
def invite(w, row, title, guest, start, agenda):
    role = role_for(w, guest)
    require("09:00" <= start <= "16:30", "Choose a working-hours slot.")
    proposed = minutes_since_midnight(start)
    for existing in w.rows("calendar") + w.rows("hr_invite"):
        fields = existing["fields"]
        if existing["day"] != w.day or existing["status"] == "Declined":
            continue
        if not re.fullmatch(r"\d\d:\d\d", fields.get("start", "")):
            continue
        booked = minutes_since_midnight(fields["start"])
        duration = int(fields.get("duration", "30 min").split()[0])
        if booked < proposed + 30 and proposed < booked + duration:
            require(not {w.name("you"), guest}.intersection(fields.get("attendees", ())),
                    f"That time overlaps {existing['title']}. Choose another slot.")
    new = w.add("calendar", identifier("CAL"), title, "Sent", start=start, agenda=agenda,
                attendees=[w.name("you"), guest], duration="30 min", availability="Busy")
    w.later(15, "calendar.reply", new, actor=role)


@on("calendar.reply")
def invite_response(w, row, data):
    from .people import presence
    if row["status"] != "Sent":
        return
    response = "Accepted" if presence(w, w.actor) == "Available" else "Tentative"
    w.change(row, response, note=f"{w.name(w.actor)} responded")
    w.mail(w.actor, f"{response} · {row['title']}", f"I've marked {row['fields']['start']} as {response.lower()}.")


@operation("calendar", "notes", "Record minutes", ("Accepted", "Tentative", "Sent", "Invited"),
           memo("decision", "Decision"), memo("action", "Action item"),
           choice("owner", "Owner", colleagues), Input("due", "Due by", "time"),
           when=lambda w, r: not r["fields"].get("meeting_id"))
def minutes(w, row, decision, action, owner, due):
    w.emit("meeting.held", row, decision=decision, action=action, owner=role_for(w, owner), due=due)


@on("meeting.held")
def file_minutes(w, row, data):
    if not row or row["status"] == "Held":
        return
    w.change(row, "Held", decision=data["decision"], action_item=data["action"],
             action_owner=w.name(data["owner"]), deadline=data["due"])
    text = (f"Decision\n{data['decision']}\n\nAction\n{data['action']}\n"
            f"Owner · {w.name(data['owner'])}\nDue · {data['due']}")
    notes = w.add("document", identifier("MIN"), f"Minutes · {row['title']}", "Open", data["owner"],
                  links=[row], format="Minutes", permission="Team edit", version=1, content=text)
    if data["owner"] == "you":
        w.task(notes, f"Follow up · {row['title']}", data["action"], data["due"])
    else:
        w.later(30, "meeting.owner_ack", notes, actor=data["owner"])
    w.mail("manager", f"Minutes · {row['title']}", text, record_id=notes["id"])


@operation("document", "follow_up", "Record outcome", (), memo("outcome", "Outcome and evidence"),
           when=lambda w, r: bool(r.get("task_id") and not r.get("receipt")
                                  and r["fields"]["format"] == "Minutes"))
def record_outcome(w, row, outcome):
    require(len(outcome) >= 20, "Explain what happened and cite the result.")
    w.change(row, "Done", outcome=outcome)
    w.finish(row, outcome)


@on("meeting.owner_ack")
def acknowledge(w, row, data):
    w.chat(w.actor, f"I've got the action from {row['title']}. I'll update {row['id']} when it's done.")


@operation("access", "request", "Request access", (),
           choice("app", "Application", ("Staging database", "Finance reports", "Design library", "Audit exports")),
           memo("reason", "Business justification"))
def request_access(w, row, app, reason):
    require(app not in row["fields"]["apps"], "You already have this access.")
    require(not any(t["fields"].get("application") == app and t["status"] != "Rejected"
                    for t in w.rows("service")), "An access request already exists.")
    ticket = create_ticket(w, f"Access to {app}", "Identity", "Individual", "Normal",
                           reason, links=[row], application=app)
    w.review(ticket, approved="In progress", reason=reason)


def create_ticket(w, title, category, impact, urgency, detail, key=None, *,
                  requester="you", group="Service desk", links=(), **extra):
    level = {"Individual": 3, "Team": 2, "Company": 1}[impact]
    priority = max(1, level - int(urgency == "High"))
    ticket = w.add("service", key or identifier("IT"), title, "New", "it", links=links,
                   requester=w.name(requester), category=category, impact=impact, urgency=urgency,
                   priority=f"P{priority}", sla={1: "1 hour", 2: "4 hours", 3: "1 day"}[priority],
                   group=group, detail=detail, **extra)
    w.emit("service.opened", ticket)
    return ticket


@on("service.requested")
def receive_request(w, row, data):
    create_ticket(w, links=[row] if row else [], **data)


@operation("service", "create", "New ticket", (), Input("title", "Summary"),
           choice("category", "Category", ("Software", "Identity", "Equipment", "Network", "Incident")),
           choice("impact", "Impact", ("Individual", "Team", "Company")),
           choice("urgency", "Urgency", ("Normal", "High")), memo("detail", "What happened?"))
def new_ticket(w, row, **fields):
    ticket = create_ticket(w, **fields)
    return f"{ticket['id']} assigned to {w.name('it')}."


@on("service.opened")
def route_ticket(w, row, data):
    if row["fields"].get("application"):
        return
    w.later(18, "service.started", row, actor="it")


@on("service.started")
def take_ticket(w, row, data):
    if row["status"] == "New":
        w.change(row, "In progress", note="Assigned to service desk")
        w.chat("it", f"I'm on {row['id']} ({row['title']}). Please add any details to the ticket.")


@operation("service", "comment", "Add update", ("New", "In progress", "On hold"),
           memo("message", "Details or confirmation"))
def add_update(w, row, message):
    w.change(row, "In progress", note=message)
    w.later(10, "service.resolved", row, actor="it")


@operation("service", "hold", "Await user", ("In progress",), memo("reason", "Information needed"))
def hold_ticket(w, row, reason):
    w.change(row, "On hold", note=reason, awaiting=reason)


@on("service.resolved")
def resolve_ticket(w, row, data):
    if row["status"] != "In progress":
        return
    w.change(row, "Resolved", note="Service desk completed the request")
    w.emit("service.completed", row)
    w.mail("it", f"Resolved · {row['id']} {row['title']}",
           "Please verify the change and close the request. You can reopen it if the problem recurs.",
           record_id=row["id"])


@operation("service", "verify", "Confirm & close", ("Resolved",))
def close_ticket(w, row):
    w.change(row, "Closed")


@operation("service", "reopen", "Reopen", ("Closed", "Resolved"), memo("reason", "What is still wrong?"))
def reopen_ticket(w, row, reason):
    w.change(row, "In progress", note=reason)


@on("review.approved")
def shared_approval(w, row, data):
    if row["kind"] == "leave":
        profile = w.get("ME-01")
        days = row["fields"]["days"]
        w.change(profile, holiday_days=profile["fields"]["holiday_days"] - days)
        w.emit("leave.booked", row, employee="you", start=row["fields"]["start"], days=days)
    if row["kind"] == "service" and row["fields"].get("application"):
        w.later(10, "service.resolved", row, actor="it")


@on("leave.booked")
def book_leave(w, row, data):
    w.add("calendar", identifier("CAL"), f"Leave · {w.name(data['employee'])}", "Booked",
          data["employee"], links=[row], start=data["start"], duration=f"{data['days']} days",
          availability="Out of office")


@on("service.completed")
def provision(w, row, data):
    app = row["fields"].get("application")
    if app:
        access = w.get("IAM-01")
        w.change(access, apps=list(dict.fromkeys([*access["fields"]["apps"], app])))
        w.change(w.get("EMP-you"), access=", ".join(access["fields"]["apps"]))
        w.emit("access.granted", row, application=app)


@operation("document", "create", "New file", (), Input("title", "Name"),
           choice("format", "Format", ("Document", "Spreadsheet", "Slides")),
           memo("content", "Content · use CSV for sheets, --- between slides"))
def create_file(w, row, title, format, content):
    file = w.add("document", identifier("DOC"), title, "Draft", format=format,
                 permission="Private", version=1, content=content)
    validate_sheet(file, content)
    return f"Saved {file['id']} · {title}"


def validate_sheet(row, content):
    if row["fields"]["format"] == "Spreadsheet":
        values = list(csv.reader(io.StringIO(content)))
        require(values and 1 < len(values[0]) <= 20 and all(len(r) == len(values[0]) for r in values),
                "Give every row the same number of comma-separated columns (2–20).")


def editable(w, row):
    return row["fields"].get("permission") != "Read only" and row["fields"]["format"] != "Payslip"


@operation("document", "save", "Edit file", (),
           memo("content", "Content", default=lambda w, r: r["fields"]["content"]), when=editable)
def edit_file(w, row, content):
    validate_sheet(row, content)
    fields = row["fields"]
    require(content != fields["content"], "Make a change before saving.")
    versions = fields.setdefault("versions", [])
    versions.append({"version": fields["version"], "content": fields["content"], "at": row["updated_at"]})
    del versions[:-10]
    w.change(row, "Saved", content=content, version=fields["version"] + 1)
    w.emit("document.saved", row)


@operation("document", "share", "Set permissions", (),
           choice("permission", "Access", ("Private", "Team view", "Team edit")),
           when=lambda w, r: editable(w, r) and r["owner"] == "you")
def share(w, row, permission):
    w.change(row, permission=permission, note=f"Access · {permission}")


@operation("document", "comment", "Comment", (), memo("text", "Comment or @mention"),
           when=lambda w, r: r["fields"].get("permission") in ("Team edit", "Team view"))
def comment(w, row, text):
    w.audit(row, f"Comment · {text}")
    for role, person in w.people.items():
        first = person["name"].split()[0]
        if role not in ("you", "client") and re.search(r"@" + re.escape(first) + r"\b", text, re.I):
            w.emit("person.mentioned", row, person=role, text=text)
