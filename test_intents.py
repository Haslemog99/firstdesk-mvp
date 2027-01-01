"""Real desk requests with a model stub, a simulated clock and separate students."""
import json
from types import SimpleNamespace
from unittest.mock import patch

import app
from journey import student
from tool_dispatch import ActionError
from workplace import conversation, intents
from workplace.engine import Workspace


def follow_up(user, record):
    return next(t for t in user.get("/api/tasks")["tasks"] if t.get("record_id") == record)


def model_proposal():
    response = {"text": "I'll check the notes later today.", "proposal": {
        "action": "assign_task", "record_id": "DOC-01", "day": 2, "time": "11:30"}}

    class Model:
        def invoke(self, messages):
            assert "DOC-01" in json.loads(messages[1][1])["available"]
            return SimpleNamespace(content=json.dumps(response))

    with student("pm") as a, student("pm") as b, patch.object(app, "FIREWORKS_KEY", True), \
            patch.object(app, "persona_graph", conversation.build(Model())):
        def ask():
            req = a.command(person="manager", text="Could you delegate the handover on DOC-01 to me?")
            a.post("/api/workspace/message", req)
            a.post("/api/workspace/message", req)
            a.refresh(15)

        ask()
        assert len(a.rows("assignment")) == 2
        assignment = next(r for r in a.rows("assignment") if "DOC-01" in r["links"])
        key = assignment["id"]
        assert key in a.row("DOC-01")["links"]
        task = follow_up(a, key)
        assert task["points"] == 0 and task["deadline"] == "11:30" and task["due_day"] == 2
        assert task["owner"] == "you" and task["status"] == "pending"
        a.post("/api/task/" + task["id"] + "/complete", {}, 409)
        assert key not in str(b.refresh(100))
        b.post("/api/workspace/action", b.command(record_id=key, version=assignment["version"],
               action="handover", params={"update": "This record belongs to someone else."}), 409)
        assert a.get("/api/score")["tasks_total"] == b.get("/api/score")["tasks_total"]
        response["proposal"] = {"action": "set_deadline", "record_id": key, "day": 3, "time": "13:30"}
        ask()  # Rate-limited at delivery time.
        assert follow_up(a, key)["due_day"] == 2
        a.refresh(50)
        ask()
        assert follow_up(a, key)["due_day"] == a.row(key)["fields"]["due_day"] == 3
        assert a.row(key)["fields"]["start"] == "13:30"
        a.refresh(50)
        response["proposal"] = {"action": "reassign", "record_id": key, "owner": "teammate"}
        ask()
        assert follow_up(a, key)["owner"] == "teammate" and not a.row(key)["actions"]
        a.refresh(50)
        assert follow_up(a, key)["status"] == "done"
        assert "receipt" not in a.row(key)
        assert not a.get("/api/score")["reviewed_points"]


def validation():
    with student("accountant") as a:
        w = Workspace(app.workspaces_col.find_one({"_id": "sim_" + a.uid}))
        row, = w.linked(w.get("IT-101"), "assignment")
        director, = w.linked(w.get("AP-302"), "assignment")
        key = row["id"]
        with w.acting("it"):
            for proposal in (
                {"action": "approve", "record_id": key},
                {"action": "assign_task", "record_id": "ME-01", "day": 1, "time": "11:45"},
                {"action": "request_update", "record_id": key, "simulation_id": "sim_wrong"},
                {"action": "request_update", "record_id": key, "points": 200},
                {"action": "set_deadline", "record_id": key, "day": 6, "time": "09:45"},
                {"action": "set_deadline", "record_id": key, "day": 1, "time": "09:00"},
                {"action": "reassign", "record_id": key, "owner": "teammate"},
                {"action": "request_update", "record_id": "ASK-foreign"},
                {"action": "request_update", "record_id": director["id"]},
            ):
                try:
                    intents.apply(w, proposal, intents.offers(w, "it"))
                except ActionError:
                    pass
                else:
                    raise AssertionError(proposal)
            assert not w.changed
            intents.apply(w, {"action": "request_update", "record_id": key}, intents.offers(w, "it"))
            w.now += 60
            intents.apply(w, {"action": "escalate", "record_id": key}, intents.offers(w, "it"))
            assert row["fields"]["escalated"] and "receipt" not in row


def deadline_clock():
    with student("marketing") as user:
        row, = [item for item in user.rows("assignment") if "IT-101" in item["links"]]
        key = row["id"]
        with patch.object(app, "_sim_clock", return_value={"sim_time": "10:35"}):
            user.refresh()
            count = len(user.space["messages"])
            assert len(user.refresh()["messages"]) == count
            assert any("Due day 1" in m["content"] and m["person"] == "it" for m in user.space["messages"])
        user.advance()
        assert follow_up(user, key)["overdue"]
        assert any(key in m["content"] and "blocked" in m["content"] and m["person"] == "manager"
                   for m in user.space["messages"])
        user.advance()
        policy, = [r for r in user.rows("assignment") if "POL-03" in r["links"]]
        assert policy["fields"]["requested_by"] == user.space["people"]["hr"]["name"]
        assert follow_up(user, policy["id"])["due_day"] == 3
        assert policy["fields"]["start"] == "15:00"
        user.act(key, "handover", update="I verified sign-in with MFA and will check access next.")
        assert follow_up(user, key)["status"] == "done"
        assert not user.row(key)["actions"]
        user.advance()
        user.advance()
        result = user.post("/api/simulation/review")
        assert result["day"] == 5 and sum(key in note for note in result["manager_notes"]) == 1
        assert result["reviewed_points"] == 0 and result["tasks_approved"] == 0


def rollover_with_open_request():
    with student("pm") as user:
        proposal = {"action": "assign_task", "record_id": "DOC-01", "day": 2, "time": "10:00"}
        with patch.object(app, "FIREWORKS_KEY", True), patch.object(
            app.persona_graph, "invoke", return_value={"text": "Please take this one.", "proposal": proposal}
        ):
            user.post("/api/workspace/message", user.command(person="teammate",
                      text="Could I pick up the document handover?"))
            user.refresh(90)
        original, = [r for r in user.rows("assignment") if "DOC-01" in r["links"]]
        user.advance()
        current, = [r for r in user.rows("assignment") if "DOC-01" in r["links"]]
        assert original["id"] == current["id"] and current["fields"]["start"] == "10:00"
        user.act(current["id"], "handover", update="I updated the notes and confirmed the owner.")
        assert follow_up(user, current["id"])["status"] == "done"


if __name__ == "__main__":
    validation()
    model_proposal()
    rollover_with_open_request()
    deadline_clock()
    print("PASS · proposal policy, permissions, task and calendar delivery, scoring isolation and five-day follow-ups")
