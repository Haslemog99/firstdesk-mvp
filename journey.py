"""Run the real FastAPI routes with a disposable student and the local MongoDB.

The clock advances only for the in-game delivery queue. No fixtures write
simulated outcomes, task receipts or scores to the database.
"""
from contextlib import contextmanager
import secrets
import time
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import app


class Student:
    def __init__(self, client, career):
        self.client = client
        self.now = time.time()
        registration = self.post("/api/auth/signup", {
            "name": "Chris Evans", "email": secrets.token_hex(12) + "@students.example",
            "password": secrets.token_urlsafe(32), "consent": True,
        })
        self.uid = registration["user"]["user_id"]
        self.client.headers["Authorization"] = "Bearer " + registration["token"]
        self.start(career)

    def start(self, career):
        self.post("/api/start", {"career": career, "experience_level": "studied", "reset": True})
        self.refresh()

    def request(self, method, path, body=None, status=200):
        with patch("workplace.engine.time") as clock:
            clock.time.return_value = self.now
            response = self.client.request(method, path, json=body)
        assert response.status_code == status, (method, path, response.status_code, response.text[:350])
        return response.json()

    def get(self, path, status=200):
        return self.request("GET", path, status=status)

    def post(self, path, body=None, status=200):
        return self.request("POST", path, body, status)

    def refresh(self, seconds=0):
        self.now += seconds
        self.space = self.post("/api/workspace/tick")
        return self.space

    def row(self, record_id):
        return next(row for row in self.space["records"] if row["id"] == record_id)

    def rows(self, kind):
        return [row for row in self.space["records"] if row["kind"] == kind]

    def command(self, **data):
        return {"run_id": self.space["run_id"], "request_id": secrets.token_hex(12), **data}

    def act(self, record_id, operation, *, expect=200, **params):
        row = self.row(record_id)
        command = self.command(record_id=record_id, version=row["version"], action=operation, params=params)
        result = self.post("/api/workspace/action", command, expect)
        if expect == 200:
            self.space = result
        return result

    def advance(self):
        day = self.space["day"]
        result = self.post("/api/simulation/next-day")
        assert result["current_day"] == day + 1
        self.refresh()

    def submit(self, record_id):
        task_id = self.row(record_id)["task_id"]
        result = self.post(f"/api/task/{task_id}/complete")
        assert result["task"]["review_status"] == "approved", result
        assert result["task"]["awarded_points"] > result["completion_credit"] > 0
        return result["task"]


@contextmanager
def student(career):
    # Give each simulated student a separate origin for per-IP request counters.
    address = f"2001:db8::{secrets.token_hex(2)}"
    with TestClient(app, client=(address, 50000)) as client:
        user = Student(client, career)
        try:
            yield user
        finally:
            client.delete("/api/auth/account")
