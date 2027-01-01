"""Private employee relations cases and policy, scoped to a single simulation."""
from tool_dispatch import memo, operation, require

from . import conduct
from .engine import identifier, on
from .office import minutes_since_midnight


def onboard(w):
    if "POL-03" in w.records:
        return
    with w.acting("hr"):
        w.add("handbook", "POL-03", "Code of conduct", "Published", "hr",
              respect="Focus on the work. Colleagues must be able to read your messages, meeting notes "
                      "and shared files without profanity, insults, threats or discrimination.",
              confidentiality="Keep private records in approved systems. Never send credentials. "
                              "Use a direct message to HR for personal matters.",
              communication="Use a clear subject, greeting and sign-off in email. Acknowledge requests. "
                            "Tell your manager the work ID, risk and revised ETA before a deadline slips.",
              concerns="Your manager will discuss dismissive messages with you. Colleague-visible "
                       "profanity goes directly to HR. A first mild slip brings a private warning. "
                       "Targeted abuse, serious breaches or repeated incidents require a formal HR meeting.",
              review="HR informs your manager and keeps a private note for your final review. "
                     "You can give your account and agree next steps in My HR.")
        w.mail("hr", "Before you start · Code of conduct",
               "Please read POL-03 in My HR before posting. Keep feedback respectful, protect private "
               "information and flag delays early. Colleague-visible profanity goes to HR. A first mild "
               "slip brings a warning. Targeted or repeated incidents lead to a formal meeting and affect "
               "your final review. You can contact me privately in Relay.", record_id="POL-03", priority="high")


def private_message(w, person, text, ref=""):
    # Only the participant's DM thread receives the incident. It stays out of model context.
    w.project("message", person=person, role="ai", content=text, record_id=ref, private=True)


def meeting_time(w):
    booked = []
    for entry in w.rows("calendar") + w.rows("hr_invite"):
        start = entry["fields"].get("start", "")
        if entry["day"] == w.day and len(start) == 5 and entry["status"] != "Declined":
            when = minutes_since_midnight(start)
            booked.append((when, when + int(entry["fields"].get("duration", "30 min").split()[0])))
    earliest = ((minutes_since_midnight(w.clock) + 24) // 15) * 15
    for slot in range(earliest, 17 * 60, 15):
        if all(slot + 15 <= start or slot >= end for start, end in booked):
            return f"{slot // 60:02d}:{slot % 60:02d}"
    return "On request"


@on("conduct.concern")
def refer(w, row, data):
    state = w.state["conduct"]
    example = data["example"]
    location = f"Day {w.day} · {w.clock} · {example['channel']} · {example['ref']}"
    w.people["manager"]["mood"] = "Concerned"
    if state["concerns"] == 1 and not (data["serious"] or data["profanity"]):
        w.project("standing", status="manager_concern", manager_warned=True)
        private_message(w, "manager", f"Can we talk about your update at {location}? "
                        "I need you to acknowledge the request and explain your next step. "
                        "Please send a constructive follow-up. I'll check in tomorrow.")
        if w.day < 5:
            state["check_in_day"] = w.day + 1
        return
    onboard(w)
    notes = state.setdefault("notes", [])
    formal = data["serious"] or bool(notes)
    if data["sensitive"]:
        reason = "Disclosure of confidential information"
        reminder = "Keep personal information in approved systems and never send credentials."
    elif data["serious"]:
        reason = "Abusive or targeted language"
        reminder = "Address the issue without targeting people or groups."
    elif data["profanity"]:
        reason = "Profanity visible to colleagues"
        reminder = "Keep foul language out of all communications colleagues can see."
    else:
        reason = "Repeated dismissive communication"
        reminder = "Answer colleagues respectfully even when you disagree."
    outcome = "Formal HR meeting" if formal else "Written warning" if data["profanity"] else "HR check-in"
    impact = 3 if formal else 1
    key = identifier("HR")
    start = meeting_time(w)
    notes.append({"id": key, "day": w.day, "reason": reason, "outcome": outcome, "impact": impact,
                  "ref": example["ref"], "quote": example["quote"]})
    w.project("standing", status="hr_meeting" if formal else "note_on_file",
              hr_warnings=len(notes), hr_meeting_scheduled=True)
    with w.acting("hr"):
        case = w.add("conduct_case", key, outcome, "Invited", "hr", permission="Private",
                     incident=location, excerpt=example["quote"], reason=reason, policy="POL-03 · " + reminder,
                     next_step="Meet privately with HR to discuss the incident and agree next steps.",
                     notified=w.name("manager"), review_impact=f"−{impact} professionalism points")
        invitation = w.add("hr_invite", identifier("CAL"), "Private meeting with HR", "Invited", "hr",
                           links=[case], permission="Private", start=start, duration="15 min",
                           attendees=[w.name("hr"), w.name("you")], availability="Tentative")
    timing = f"today at {start}" if start != "On request" else "at your earliest convenience"
    private_message(w, "hr", f"Hi {w.name('you').split()[0]}, can we meet privately {timing}? "
                    f"I'm following up on {location} — “{example['quote']}”. "
                    f"Under our code of conduct (POL-03), {reminder[0].lower() + reminder[1:]} "
                    f"I've recorded this on your file ({outcome.lower()}) and notified {w.name('manager')}. "
                    "Please open the invitation so we can discuss your perspective.", invitation["id"])
    private_message(w, "manager", f"HR has updated me on {key}. Please attend the private meeting. "
                    "Let's agree how I'll support you with this in our next one-to-one.", key)


@operation("hr_invite", "accept", "Accept invitation", ("Invited",))
def accept(w, row):
    case = w.linked(row, "conduct_case")[0]
    with w.acting("hr"):
        w.change(case, "Meeting open", next_step="What happened? What will you do to put it right?")
    w.change(row, "Accepted", availability="Busy")
    private_message(w, "hr", "Thanks for joining. I'd like to hear your account. What happened, "
                    "and what would you change next time? I'll add your response to the private file.", case["id"])
    return "Meeting open. Follow the link to your private file to respond."


@operation("conduct_case", "respond", "Respond to HR", ("Meeting open",),
           memo("statement", "Your account and the change you will make"))
def respond(w, row, statement):
    require(len(statement.split()) >= 4, "Explain the incident and your next step.")
    result = conduct.assess(w, statement, "HR meeting", person="hr", ref=row["id"], respond=False)
    if result["grade"] <= 5:
        private_message(w, "hr", "Let's pause here. Please give a clear, respectful account of what happened.", row["id"])
        return "HR needs a revised response."
    invite = w.linked(row, "hr_invite")[0]
    w.change(row, "Response recorded", response=statement, next_step="Discuss progress with your manager.")
    with w.acting("hr"):
        w.change(invite, "Held", availability="Free")
    if all(entry["status"] == "Held" for entry in w.rows("hr_invite")):
        w.project("standing", status="note_on_file", hr_meeting_scheduled=False)
    private_message(w, "hr", "I've added your account to the file. The note stands, and your manager "
                    "will check in on the changes you described.", row["id"])
    return "Your response is on file."
