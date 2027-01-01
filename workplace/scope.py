"""Request identity and isolated background jobs for the active simulation."""

import contextvars
from dataclasses import dataclass
from typing import Optional

from .store import simulation_lock


# ── PER-REQUEST SCOPE (multi-tenant safe) ─────────────────────────
# Every concurrent request gets its own sim_id() / session_id() / career via
# contextvars. The auth middleware sets them at the start of each request.
# Tools and endpoints read them through the helper functions below.
_user_id_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "user_id", default=None
)
_sim_id_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "sim_id", default="sim_anon"
)
_session_id_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "session_id", default="sess_anon"
)
_career_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "career", default=None
)


def sim_id() -> str:
    return _sim_id_var.get()


def session_id() -> str:
    return _session_id_var.get()


def get_career() -> Optional[str]:
    return _career_var.get()


def user_id() -> Optional[str]:
    return _user_id_var.get()


def set_scope(user_id_val: str, career: Optional[str] = ...) -> None:
    """Set per-request scope. Called by auth middleware once per request."""
    _user_id_var.set(user_id_val)
    _sim_id_var.set(f"sim_{user_id_val}")
    _session_id_var.set(f"sess_{user_id_val}")
    if career is not ...:
        _career_var.set(career)


@dataclass(frozen=True)
class JobScope:
    uid: str
    simulation: str
    session: str
    career: str
    generation: str

    @classmethod
    def capture(cls, generation):
        return cls(user_id(), sim_id(), session_id(), get_career(), generation)

    def enqueue(self, background, sessions, function, *args, remote=False):
        background.add_task(self.run, sessions, function, args, remote)

    def run(self, sessions, function, args, remote):
        def invoke():
            _user_id_var.set(self.uid)
            _sim_id_var.set(self.simulation)
            _session_id_var.set(self.session)
            _career_var.set(self.career)
            with simulation_lock(self.simulation):
                live = sessions.find_one(
                    {
                        "session_id": self.session,
                        "sim_id": self.simulation,
                        "career": self.career,
                    },
                    {"run_id": 1, "started_at": 1},
                )
                if (
                    not live
                    or (live.get("run_id") or live.get("started_at")) != self.generation
                ):
                    return
                if not remote:
                    return function(*args)
            # Providers run outside the lock. Their writes recheck the run or
            # the source document after the network call finishes.
            return function(*args)

        return contextvars.Context().run(invoke)
