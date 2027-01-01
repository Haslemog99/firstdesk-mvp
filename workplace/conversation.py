"""Text-only persona graph. No model has write tools, credentials or scoring keys."""
from __future__ import annotations

import json
import logging
import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .people import STYLES

log = logging.getLogger(__name__)


class Turn(TypedDict, total=False):
    prompt: str
    observations: list
    history: list
    message: str
    text: str


def recipient(w, message):
    """Resolve an explicit name first, then route general questions by topic."""
    for key in STYLES:
        first = w.name(key).split()[0]
        if re.search(r"\b" + re.escape(first) + r"\b", message, re.I):
            return key
    topics = {
        "it": r"\b(IT support|password|mfa|sign.in|access request|vpn|laptop)\b",
        "hr": r"\b(hr|leave|holiday|grievance|payroll|payslip|harassment)\b",
        "teammate": r"\b(second opinion|what would you do|pair with|teammate)\b",
    }
    return next((key for key, pattern in topics.items() if re.search(pattern, message, re.I)), "manager")


def build(model):
    """Only server-owned role instructions go in the system message."""
    def compose(turn):
        data = json.dumps({"observations": turn["observations"], "history": turn["history"],
                           "incoming": turn["message"]}, ensure_ascii=False)
        response = model.invoke([("system", turn["prompt"]), ("human", data)])
        if getattr(response, "tool_calls", None):
            log.info("persona.reply_rejected reason=tool_calls count=1")
            return {"text": ""}
        return {"text": response.content if isinstance(response.content, str) else ""}

    def validate(turn):
        text = turn["text"].strip()
        if re.search(r"<[^>]+>|firstdesk://|https?://|\b(tool_calls?|function_call)\b", text, re.I):
            log.info("persona.reply_rejected reason=unsafe_text count=1")
            return {"text": ""}
        return {"text": text[:2000]}

    graph = StateGraph(Turn)
    graph.add_node("compose", compose)
    graph.add_node("validate", validate)
    graph.add_edge(START, "compose")
    graph.add_edge("compose", "validate")
    graph.add_edge("validate", END)
    return graph.compile()
