"""Exercise simulated deadlines and overlapping writes on a local API."""
from concurrent.futures import ThreadPoolExecutor
import os
from time import perf_counter
from unittest.mock import patch

import httpx

from journey import student
from test_security_handoffs import triage


def overdue_case():
    for career, day, key, due in (("cybersecurity", 3, "SOC-203", "09:15"), ("grc", 5, "AUD-205", "16:00")):
        with student(career) as user:
            for _ in range(1, day):
                user.advance()
            case = user.row(key)
            assert case["fields"]["update_due"] == due, case
            with patch("app._sim_clock", return_value={"sim_time": due}):
                assert not any("We missed" in m["content"] for m in user.refresh()["messages"])
            with patch("app._sim_clock", return_value={"sim_time": "16:30"}):
                user.refresh()
                user.refresh()
            chases = [m for m in user.space["messages"] if "We missed" in m["content"] and key in m["content"]]
            assert len(chases) == 1 and chases[0]["person"] == "manager"
            assert due in chases[0]["content"] and user.row(key) == case
            assert not user.get("/api/score")["reviewed_points"]


def simultaneous_requests():
    # Drive the server started by scripts/check.py with the same ephemeral
    # accounts used by the fixtures. Measure the burst, without a CI speed gate.
    with student("cybersecurity") as analyst, student("grc") as auditor:
        analyst.advance()
        analyst.advance()
        contain = triage(analyst, 3) + "/contain"
        request = "/api/grc/PBC-019/request"

        def call(index):
            path, user = (contain, analyst) if index % 2 else (request, auditor)
            return client.post(path, headers={"Authorization": user.client.headers["Authorization"]})

        with httpx.Client(base_url=os.environ["TEST_BASE_URL"], timeout=15) as client:
            start = perf_counter()
            with ThreadPoolExecutor(max_workers=6) as pool:
                results = list(pool.map(call, range(24)))
            elapsed = perf_counter() - start
        audits, isolations = results[::2], results[1::2]
        assert all(r.status_code == 200 for r in isolations)
        assert len({r.json()["record_id"] for r in isolations}) == 1
        assert sum(r.status_code == 200 for r in audits) == 1
        assert all(r.status_code == 200 or (
            r.status_code == 400 and "already_requested" in r.text) for r in audits)
        analyst.refresh()
        assert len(analyst.rows("containment")) == 1
        pbc = next(item for item in auditor.get("/api/grc")["pbc_items"] if item["pbc_id"] == "PBC-019")
        assert len(pbc["chase_log"]) == 1 and pbc["chase_state"] == 1
        print(f"PASS · 24 requests with six workers in {elapsed:.2f}s, one isolation and one audit request")


if __name__ == "__main__":
    overdue_case()
    simultaneous_requests()
