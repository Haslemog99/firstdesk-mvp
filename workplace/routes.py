"""Shared desk endpoints, registered with server-owned services at startup."""

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel, Field, model_validator

from tool_dispatch import require
from . import comms, finance, notifications, people
from .scope import session_id, sim_id
from .store import simulation_lock
from .validation import SafeStr


class MailEditor(BaseModel, extra="forbid", strict=True):
    """Recover unfinished inputs only. Sending still requires a validated mail action."""
    # A forward may quote a legacy reply (10,000 characters) plus its attribution.
    # OfficeMessage still enforces the shorter limits for sending and saving drafts.
    text: str = Field(max_length=11000)
    subject: str = Field("", max_length=512)
    mailbox: Literal["Personal", "Team", ""] = ""
    person: str = Field("", pattern="^(manager|teammate|it|hr|client|director)?$")
    cc: str = Field("", pattern="^(manager|teammate|it|hr|client|director)?$")
    attachment: str = Field("", pattern=r"^[A-Za-z0-9_-]{0,110}$")


class ChatDraft(BaseModel, extra="forbid", strict=True):
    text: str = Field(max_length=2000)
    parent_id: str | None = Field(None, max_length=80)


class Window(BaseModel, extra="forbid", strict=True):
    key: str = Field(pattern=r"^([a-zA-Z0-9_-]{1,130}|channel-[\p{L}\p{N}_-]{1,40})$")
    mode: Literal["float", "max", "left", "right", "top-left", "top-right", "bottom-left", "bottom-right"]
    minimized: bool
    x: int = Field(ge=0, le=65535)
    y: int = Field(ge=0, le=65535)
    width: int = Field(gt=0, le=65535)
    height: int = Field(gt=0, le=65535)
    editor: MailEditor | None = None
    chat_draft: ChatDraft | None = None

    @model_validator(mode="after")
    def check_editor(self):
        if self.editor is not None and not self.key.startswith(("compose-", "draft-", "reply-")):
            raise ValueError("Only mail editors can restore unfinished messages.")
        if self.editor and not self.key.startswith("compose-forward-"):
            if len(self.editor.text) > 2000 or len(self.editor.subject) > 180:
                raise ValueError("Only forwarded quotes can exceed the message limits.")
        if self.chat_draft is not None and not self.key.startswith(("direct-", "channel-")):
            raise ValueError("Only conversations can restore chat drafts.")
        return self


class DesktopRequest(BaseModel, extra="forbid", strict=True):
    run_id: str = Field(min_length=1, max_length=64)


class Layout(DesktopRequest):
    windows: list[Window] = Field(max_length=64)


class ReadNotifications(DesktopRequest):
    through: int = Field(ge=0)
    clear: bool = False


def desktop_session(run_id):
    return {"session_id": session_id(), "sim_id": sim_id(), "$or": [
        {"run_id": run_id},
        {"run_id": None, "started_at": run_id},
    ]}


class OfficeRequest(BaseModel, extra="forbid"):
    run_id: str = Field(..., min_length=1, max_length=64)
    request_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{8,64}$")


class RecordAction(OfficeRequest):
    record_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{1,110}$")
    version: int = Field(..., ge=1, strict=True)
    action: str = Field(..., pattern=r"^[a-z_]{1,40}$")
    params: dict[str, str | int | float] = Field(default_factory=dict, max_length=15)


class OfficeMessage(OfficeRequest):
    person: str = Field(..., pattern="^(manager|teammate|it|hr|client|director)$")
    text: SafeStr = Field(..., min_length=1, max_length=2000)
    subject: SafeStr = Field("", max_length=180)
    cc: str = Field("", pattern="^(manager|teammate|it|hr|client|director)?$")
    attachment: str = Field("", pattern=r"^[A-Za-z0-9_-]{0,110}$")
    mailbox: str = Field("Personal", pattern="^(Personal|Team)$")
    draft_id: str = Field("", pattern=r"^[a-zA-Z0-9_-]{0,64}$")


class FolderMove(BaseModel):
    folder: str = Field(pattern=r"^(inbox|archive|trash)$")


def build_router(
    *,
    sessions_col,
    workspace,
    snapshot,
    queue_message,
    queue_rubrics,
    allow_message,
    conversation,
    ai_enabled,
    touch_activity,
    current_day,
    memory_col,
    tasks_col,
    emails_col,
    agent_comms_col,
    slack_col,
):
    router = APIRouter()

    def office_view(w):
        view = w.public()
        view["role_desk"] = w.state.get("role_desk", False)
        if view["role_desk"] and w.career == "accountant":
            view["finance"] = finance.statements(w.records)
            view["finance"]["outstanding"] = finance.open_items(w)
            view["finance"]["date"] = finance.DATES[w.day - 1]
        messages = list(
            memory_col.find({"session_id": session_id()})
            .sort("ts", -1)
            .limit(120)
        )
        for message in messages:
            message.setdefault("id", str(message.pop("_id")))
        view["messages"] = list(reversed(messages))
        view["ai_enabled"] = ai_enabled()
        view["pending_replies"] = [
            ("team" if item["data"].get("team") else item["actor"])
            for item in w.state["scheduled"]
            if item["topic"] == "person.reply"
        ]
        return view

    @router.post("/api/workspace/layout")
    def save_layout(layout: Layout):
        """Store open windows in the student's session, outside the scored workspace revision."""
        result = sessions_col.update_one(
            desktop_session(layout.run_id),
            {"$set": {"window_layout": [item.model_dump(exclude_unset=True) for item in layout.windows]}},
        )
        if not result.matched_count:
            raise HTTPException(409, "Reopen the current simulation to save your desktop.")
        return {"saved": True}

    @router.post("/api/workspace/notifications/read")
    def read_notifications(req: ReadNotifications):
        # A stale tab can only acknowledge items it actually displayed.
        query = desktop_session(req.run_id)
        with simulation_lock(sim_id()):
            session = sessions_col.find_one(query, {"notices": 1})
            if not session or "notices" not in session:
                raise HTTPException(409, "Refresh to open your notifications.")
            state = session["notices"]
            through = min(req.through, len(state["seen"]))
            state["read"] = max(state["read"], through)
            if req.clear:
                state["cleared"] = max(state["cleared"], through)
                state["history"] = [item for item in state["history"] if item["seq"] > through]
            sessions_col.update_one(query, {"$set": {"notices": state}})
        return {"read": state["read"], "cleared": state["cleared"]}

    @router.get("/api/workspace")
    def read_workspace():
        """Read a snapshot. Only POST processes deliveries and deadline reminders."""
        return office_view(snapshot())

    @router.post("/api/workspace/tick")
    def tick(background: BackgroundTasks, include_layout: bool = False, desktop: bool = False):
        def check_deadlines(w):
            tasks = tasks_col.find(
                {
                    "simulation_id": sim_id(),
                    "day": {"$lte": w.day},
                    "status": "pending",
                },
                {"_id": 0},
            )
            people.monitor_deadlines(w, tasks)

        w, _ = workspace(check_deadlines)
        queue_rubrics(background, w.state)
        view = office_view(w)
        if include_layout:
            session = sessions_col.find_one(desktop_session(view["run_id"]), {"window_layout": 1})
            view["window_layout"] = (session or {}).get("window_layout")
        if desktop:
            items = notifications.candidates(view, emails_col, agent_comms_col, slack_col)
            with simulation_lock(sim_id()):
                view["notices"] = notifications.collect(sessions_col, desktop_session(view["run_id"]), items)
        return view

    @router.post("/api/workspace/action")
    def office_action(req: RecordAction, background: BackgroundTasks):
        w, result = workspace(
            lambda w: w.act(req.record_id, req.version, req.action, req.params),
            run_id=req.run_id,
            request_id=req.request_id,
        )
        touch_activity()
        queue_rubrics(background, w.state)
        return {**office_view(w), "message": result or "Already saved."}

    @router.post("/api/workspace/drafts")
    def save_mail_draft(req: OfficeMessage):
        def save(w):
            drafts = w.state.setdefault("drafts", {})
            if req.draft_id:
                require(req.draft_id in drafts, "This draft is no longer available.")
            if req.attachment:
                w.get(req.attachment, "document")
            key = req.draft_id or req.request_id
            require(
                key in drafts or len(drafts) < 30,
                "Send or delete an existing draft first.",
            )
            drafts[key] = {
                **req.model_dump(exclude={"request_id", "run_id"}),
                "id": key,
                "time": w.clock,
                "day": w.day,
            }
            w.changed = True

        w, _ = workspace(save, run_id=req.run_id, request_id=req.request_id)
        return office_view(w)

    @router.delete("/api/workspace/drafts/{draft_id}")
    def discard_mail_draft(draft_id: str, run_id: str):
        def discard(w):
            w.changed = bool(w.state.get("drafts", {}).pop(draft_id, None)) or w.changed

        w, _ = workspace(discard, run_id=run_id)
        return office_view(w)

    @router.post("/api/email/{email_id}/folder")
    def move_message(email_id: str, req: FolderMove):
        result = emails_col.update_one(
            {
                "simulation_id": sim_id(),
                "id": email_id,
                "$or": [{"day": {"$exists": False}}, {"day": {"$lte": current_day()}}],
            },
            {"$set": {"folder": req.folder}},
        )
        if not result.matched_count:
            raise HTTPException(404, "Message not found.")
        return {"folder": req.folder}

    @router.post("/api/workspace/message")
    def office_message(
        req: OfficeMessage, request: Request, background: BackgroundTasks
    ):
        if not allow_message(request):
            raise HTTPException(
                429, "Please wait a moment before sending another message."
            )
        history = conversation(req.person)
        w, job = workspace(
            lambda w: comms.send(
                w,
                req.person,
                req.text,
                history,
                subject=req.subject,
                cc=req.cc,
                attachment=req.attachment,
                mailbox=req.mailbox,
                draft_id=req.draft_id,
            ),
            run_id=req.run_id,
            request_id=req.request_id,
        )
        touch_activity()
        queue_message(background, w, job, req.text)
        return office_view(w)

    @router.get("/api/workspace/draft/{person}/{record_id}")
    def office_draft(person: str, record_id: str):
        draft = comms.draft(snapshot(), person, record_id)
        return {"draft": draft[:2000]}

    return router
