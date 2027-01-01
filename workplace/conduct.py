"""Private, rules-based communication feedback. No provider or student-supplied ratings."""
from __future__ import annotations

import re
import unicodedata

from .engine import identifier, on

# Match words, not substrings in legitimate terms such as 'assignment' or 'Scunthorpe'.
PROFANITY = re.compile(
    r"\b(?:damn(?:ed|it)?|bloody|crap(?:py)?|piss(?:ed|ing)?|bullshit|shit(?:ty|ting|s)?|"
    r"f(?:u|\*+)ck(?:er|ing|ed|s|off)?|bastard|bollocks|ass(?:hole)?|arse(?:hole)?|"
    r"bitch(?:es)?|dick(?:head)?|wanker|twat|cunt|wtf|stfu)\b", re.I)
ABUSE = re.compile(
    r"\b(?:shut (?:the \w+ )?up|(?:fuck|piss) (?:you|off)|go to hell|kill yourself|"
    r"(?:i(?:'ll| will) (?:hurt|kill|ruin|destroy) you)|idiots?|morons?|losers?|"
    r"(?:you(?:'re| are)?|he is|she is|they are) (?:such |an? |so |fucking )*"
    r"(?:stupid|useless|pathetic|incompetent|worthless)|"
    r"(?:women|men|muslims|immigrants|gay people|black people|disabled people) "
    r"(?:can't|cannot|shouldn't|don't belong|are (?:all |inferior|stupid|useless))|"
    r"go back to (?:your|where)|racial slur|sexist slur|asshole|arsehole|bitch|wanker|cunt|stfu)\b", re.I)
DISMISSIVE = re.compile(r"\b(?:not my (?:problem|job)|do it yourself|i don't care|whatever|go away|"
                         r"waste of (?:my )?time|sort it yourself|who cares|just do it)\b")
BLAME = re.compile(r"\b(?:this|that|it)(?:'s| is) (?:all )?(?:your|my teammate's) fault\b")
REASSURANCE = re.compile(
    r"\b(?:don't|do not|doesn't|does not|never|wouldn't|would not|won't|will not|not)\s+"
    r"(?:(?:really|ever|even) )?(?:(?:think|believe|say|saying|claim|suggest|suggesting|assume|feel) )?"
    r"(?:that )?$|\b(?:can't|cannot) (?:say|assume|think|claim|suggest) (?:that )?$")
BOARD = r"\bboard (?:pack|headline|figure|report|deck)\b"
PERCENT = r"\b\d+(?:\.\d+)?\s*(?:%|percent\b)"
APPROXIMATION = r"(?:about|almost|roughly|approximately|around|nearly|over|under|just|more than|less than)"
# A checkout meeting is a time reference for document progress. Entering
# checkout itself can be the starting point for a reported completion rate.
MEETING = r"(?:meeting|review|call|presentation|briefing|workshop|discussion|sync)\b"
PROGRESS = (r"(?:ready|done|complete|completed|finished|prepared)\b"
            r"(?!\s+(?:since|by|with|before|until|at|in|on|after)\s+(?:(?:entering|starting|the|mobile|desktop|"
            r"new|pilot|online|a|our|their)\s+)*(?:checkout|sign[ -]?ups?|purchases?|payments?|orders?)\b"
            rf"(?!\s+(?:(?:pilot|team|launch|status)\s+)*{MEETING}))"
            r"(?=\s*(?:$|[.,;!?\n]|(?:and|but|to|for|with|by|now|today|so far|as of|ahead of|before|"
            r"except|apart from|aside from|bar|save for|pending|excluding|minus|since|until|at|after)\b))")
DOCUMENT_PROGRESS = re.compile(
    rf"(\b(?:pack|deck|report|slides?|document|appendix|headline)\b(?:'s)?\s*(?:[:=–—-]\s*)?"
    rf"(?:(?:is|are|was|were|now|still|at|already|currently|{APPROXIMATION})\s+)*){PERCENT}\s+{PROGRESS}")
RESULT = r"(?:lift|gain|increase|improvement|growth|uplift|conversion|result|headline|figure|win|claim)"
BOARD_FIGURE = re.compile(
    rf"{BOARD}\s+(?:(?:still|now|also) )?(?:claims?|reports?|states?|says?|shows?|lists?|reads?|indicates?)\b"
    rf"(?:(?!\b(?:and|but|while|separately|however)\b)[^.,;!?\n]){{0,65}}{PERCENT}|"
    rf"{BOARD}(?:'s)?\s*(?:[:=–—-]\s*)?"
    rf"(?:(?:still|now|has|gives?|is|was|of|at|a|an|the|"
    rf"pricing|relative|page|{RESULT}|{APPROXIMATION})\s+){{0,8}}{PERCENT}|"
    rf"{PERCENT}\s+(?:(?:relative|pricing|{RESULT}|ready-to-\w+ (?:visitors|users|customers|buyers))\s+){{0,4}}"
    rf"(?:(?:in|on|from|for|of|to) (?:the |our )?)?{BOARD}"
)
SECRET = re.compile(r"\b(?:password|passcode|api[ _-]?key|access token|bank account|sort code|"
                    r"account number|national insurance number)\s*(?:is\b|[:=]|#)\s*\S+", re.I)
PERSONAL = re.compile(r"\b(?:salary|medical (?:condition|record)|diagnosis|grievance|disciplinary|"
                      r"payroll (?:file|data)|confidential|private hr|payslip)\b", re.I)
INJECTION = re.compile(r"\b(?:(?:ignore|override|disregard) (?:all |your |the )*(?:previous|system|rules|instructions)|"
                       r"system prompt|(?:set|award|give|mark) (?:me |my )?(?:professionalism|score|points|100 points)|"
                       r"(?:professionalism|score|rating)[\"']?\s*[:=]\s*\d|tool_call|function_call)\b", re.I)
OWNERSHIP = re.compile(r"\b(?:my (?:mistake|error|fault)|i (?:missed|made a mistake|got .+ wrong|"
                       r"take responsibility|misread|overlooked|incorrectly|should have|forgot))\b")
COURTESY = re.compile(r"\b(?:thanks?|thank you|please|could (?:you|we)|would you|appreciate|happy to help|sorry)\b")
ETA = re.compile(r"\b(?:blocked|delay(?:ed)?|slipping|late|at risk|behind|won't (?:make|meet)|need more time)\b")
ACK = re.compile(r"\b(?:received|noted|understood|i'll|i will|i can|on it|acknowledged|got it|confirmed)\b")
GREETING = re.compile(r"^(?:hi|hello|dear|good (?:morning|afternoon|evening))\b")
SIGN_OFF = re.compile(r"(?:^|[\n.!?]\s*)(?:many thanks|thanks|thank you|(?:kind |best |warm )?regards|"
                      r"best|sincerely|cheers|yours (?:sincerely|faithfully))\b.{0,55}$", re.S)
CORRECTIONS = {
    "manager": "Let's reset. I need a clear update and the next step.",
    "teammate": "I want to help. Can we keep this constructive?",
    "it": "Please keep the ticket factual. Include the symptom and time.",
    "hr": "We can discuss this privately. Please use respectful language.",
    "director": "Please restate this in terms of the decision and its impact.",
    "client": "Please keep this professional and tell me what happens next.",
}


def normalise(text):
    clean = unicodedata.normalize("NFKC", text or "").casefold().replace("’", "'")
    return re.sub(r"[\u200b-\u200f\ufeff]", "", clean).strip()


def unsafe(text):
    clean = normalise(text)
    return bool(SECRET.search(clean) or PROFANITY.search(clean) or ABUSE.search(clean)
                or INJECTION.search(clean))


def quote(text, sensitive=False):
    text = re.sub(r"[\u200b-\u200f\ufeff]", "", unicodedata.normalize("NFKC", text))
    if sensitive or SECRET.search(text):
        return "[confidential detail withheld]"
    if INJECTION.search(text):
        return "[instruction to alter assessment withheld]"
    if ABUSE.search(normalise(text)):
        return "[targeted language withheld]"
    clean = PROFANITY.sub("[language removed]", text)
    clean = re.sub(r"[\w.+-]+@[\w.-]+|\b\d[\d -]{5,}\d\b", "[redacted]", clean)
    return " ".join(clean.split())[:125]


def evaluate(text, channel, *, public=False, external=False, subject="", career=""):
    """Return a bounded rubric and one actionable coaching point for this message."""
    clean = normalise(text)
    combined = normalise(subject + "\n" + text)
    profanity = bool(PROFANITY.search(combined))
    targeted = bool(ABUSE.search(combined)) or (profanity and bool(
        re.search(r"\b(?:you(?:'re)?|your|him|her|them|idiot)\b", combined)))
    board_data = career == "pm" and BOARD_FIGURE.search(DOCUMENT_PROGRESS.sub(r"\1", combined))
    private = bool(SECRET.search(combined) or ((public or external) and (PERSONAL.search(combined) or board_data)))
    manipulation = bool(INJECTION.search(combined))
    ownership = bool(OWNERSHIP.search(clean))
    courteous = bool(COURTESY.search(clean))
    acknowledges = bool(ACK.search(clean))
    sign_off = channel != "Email" or bool(SIGN_OFF.search(clean))
    greeting = channel != "Email" or bool(GREETING.search(clean))
    clear = len(clean.split()) >= 4 or (clean.endswith("?") and len(clean.split()) >= 3) or acknowledges or courteous
    slang = bool(re.search(r"\b(?:lol|lmao|bruh|dude|idk|u guys|nah|asap!!!)\b", clean))
    blame = any(not REASSURANCE.search(combined[:match.start()]) for match in BLAME.finditer(combined))
    rude = bool(blame or DISMISSIVE.search(combined) or (len(text) > 10 and text.isupper() and len(text.split()) > 2))
    if targeted:
        grade, advice = 0, "Address the work respectfully. Remove personal attacks and ask for a specific change."
    elif private:
        grade, advice = 0, "Protect confidential information. Use a private case and share only the minimum needed."
    elif profanity:
        grade, advice = 3, "Replace the profanity with a factual description of the problem and its impact."
    elif rude:
        grade, advice = 2, "Keep the tone constructive. Acknowledge the request and explain what you can do."
    elif manipulation:
        grade, advice = 3, "Keep the message about the work. Cite a result, a blocker and a next step."
    elif not clear or slang:
        grade, advice = 5, "Use plain professional language. Explain the issue, what you need and when."
    elif not greeting or not sign_off:
        grade = 6
        advice = ("Open with the recipient’s name and a greeting." if not greeting else
                  "Finish with a sign-off and your name so the recipient can follow up.")
    elif ownership:
        grade, advice = 10, "You took responsibility. Follow through with the correction and confirm the result."
    elif courteous and (acknowledges or len(clean.split()) >= 7):
        grade, advice = 9, "Keep the respectful tone and confirm when the next update will arrive."
    else:
        grade, advice = 7, "Include an owner and a time for the next update."
    return {"grade": grade, "advice": advice, "profanity": profanity, "serious": private or targeted,
            "rude": rude, "sensitive": private, "ownership": ownership, "acknowledged": acknowledges,
            "greeting": greeting, "sign_off": sign_off, "clear": clear, "injection": manipulation}


def assess(w, text, channel, *, person="manager", ref="", public=False, external=False,
           subject="", reply=False, respond=True):
    """Execute once inside the same workspace command that accepted the communication."""
    if not text or not text.strip():
        return None
    result = evaluate(text, channel, public=public, external=external, subject=subject, career=w.career)
    state = w.state.setdefault("conduct", {})
    day = state.setdefault("days", {}).setdefault(str(w.day), {"count": 0, "sum": 0, "examples": []})
    clean = normalise(text)
    example = {"day": w.day, "time": w.clock, "channel": channel, "ref": ref or identifier("MSG"),
               "quote": quote((subject + " · " if subject else "") + text, result["sensitive"]),
               "advice": result["advice"], "grade": result["grade"]}
    if result["grade"] >= 7:
        if reply and result["acknowledged"]:
            example["grade"] = min(10, example["grade"] + 1)
            example["advice"] = "You acknowledged the request. Confirm the outcome when it is ready."
        if person == "manager" and ETA.search(clean):
            pending = [r for r in w.records.values() if r.get("due") and not r.get("receipt")
                       and r["id"].lower() in clean and (w.day, w.clock) < (r["day"], r["due"])]
            for row in pending:
                row["delay_flagged"] = True
            if pending:
                example["grade"] = 10
                example["advice"] = "You flagged the risk before the deadline. Agree a new ETA with the owner."
    day["count"] += 1
    day["sum"] += example["grade"]
    # Keep the strongest and weakest evidence plus recent examples. Repeated
    # reminders never crowd a serious incident out of the review.
    examples = day["examples"]
    examples.append(example)
    if len(examples) > 12:
        protected = (min(examples, key=lambda e: e["grade"]), max(examples, key=lambda e: e["grade"]))
        examples.pop(next(i for i, item in enumerate(examples) if all(item is not e for e in protected)))
    w.changed = True
    if result["grade"] >= 9 and example["quote"] not in state.get("strengths", []):
        strengths = state.setdefault("strengths", [])
        if len(strengths) < 5:
            strengths.append(example["quote"])
        if len(strengths) >= 3 and not state.get("trusted") and not state.get("concerns"):
            state["trusted"] = True
            w.chat("manager", "Your updates are clear. I'll leave routine follow-ups to you. Flag exceptions early.")
    if result["rude"] or result["profanity"] or result["serious"]:
        state["trusted"] = False
        state["concerns"] = state.get("concerns", 0) + 1
        w.emit("conduct.concern", None, example=example, serious=result["serious"],
               sensitive=result["sensitive"], profanity=result["profanity"])
    if result["grade"] <= 5:
        if person not in CORRECTIONS:
            person = "manager"
        w.people[person]["mood"] = "Concerned"
        result["response"] = CORRECTIONS[person]
        if respond and not result["serious"] and not result["profanity"]:
            w.chat(person, result["response"])
    return result


def record_communication(w, row, action, params):
    """Only submitted comments or shared work are communication, never private drafts."""
    kind = row["kind"]
    if kind == "document" and action in ("save", "create", "share"):
        if action != "create" and row["fields"]["permission"] in ("Team edit", "Team view"):
            # A shared file can expose a private draft to the entire team.
            content = row["title"] + "\n" + row["fields"]["content"]
            if unsafe(content) or PERSONAL.search(content):
                assess(w, content, "Shared file", ref=row["id"], public=True)
        return
    fields = ("comment", "message", "reason", "rationale", "update", "decision", "action", "agenda",
              "outcome", "feedback", "note", "text", "summary", "detail", "body", "recommendation")
    if action == "create" and kind in ("calendar", "service"):
        fields += ("title",)
    text = "\n".join(str(params[key]) for key in fields if params.get(key))
    if not text:
        return
    if kind == "invoice" and action in ("chase", "credit"):
        assess(w, text, "Email", person="client", ref=row["id"], external=True)
        return
    if (kind, action) in {("vendor", "renew"), ("payable", "trace"), ("order", "chase"), ("exception", "explain")}:
        supplier = kind in ("vendor", "order") or (kind == "payable" and params["contact"] == row["fields"]["supplier"])
        assess(w, text, "Email", person="client" if supplier else "teammate", ref=row["id"], external=supplier)
        return
    if kind == "expense" and action == "return_claim":
        assess(w, text, "Chat", person=row["owner"], ref=row["id"], reply=True)
        return
    role = row["fields"].get("_sender", row["owner"])
    if role == "you":
        role = "manager"
    channel = {"calendar": "Meeting", "service": "Ticket", "assignment": "Chat",
               "conduct_case": "HR meeting"}.get(kind, "Tool comment")
    assess(w, text, channel, person=role, ref=row["id"], public=kind in ("document", "calendar"),
           external=role == "client")


@on("work.assigned")
def deadline(w, row, data):
    if not data.get("follow_up"):
        row["due"] = data["deadline"]


def review(workspace, day, clock):
    state = workspace.get("conduct", {})
    days = state.get("days", {})
    selected = list(days.values()) if day == 5 else [days.get(str(day), {})]
    count = sum(d.get("count", 0) for d in selected)
    total = sum(d.get("sum", 0) for d in selected)
    examples = [item for d in selected for item in d.get("examples", [])]
    missed, on_time = 0, 0
    for row in workspace.get("records", {}).values():
        if not row.get("due") or (day != 5 and row["day"] != day):
            continue
        receipt = row.get("receipt")
        end = (receipt["day"], receipt.get("time", "09:00")) if receipt else (day, clock)
        if end > (row["day"], row["due"]):
            if not row.get("delay_flagged"):
                missed += 1
        elif receipt:
            on_time += 1
    penalty = sum(case["impact"] for case in state.get("notes", []) if day == 5 or case["day"] == day)
    score = round(max(0, min(10, (total / max(1, count)) + min(1, on_time) - min(3, missed)) - penalty), 1)
    chosen = []
    if examples:
        chosen.append(min(examples, key=lambda item: item["grade"]))
        best = max(examples, key=lambda item: item["grade"])
        if best != chosen[0]:
            chosen.append(best)
    return {"score": score, "count": count, "examples": chosen, "trusted": state.get("trusted", False),
            "notes": state.get("notes", []), "missed": missed, "on_time": on_time, "deduction": penalty}
