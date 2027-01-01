"""First-attempt scoring for structured decisions backed by workspace evidence."""
from tool_dispatch import ActionError


def check(w, row, step, passed, advice, *, evidence) -> ActionError | None:
    """Return a scored rejection so the learner can retry without erasing the first attempt.

    For an immediate rejection, return the error to Workspace.act so the score is
    saved. Raising would roll back the evidence. For independent approval, pass
    the failure reason to Workspace.review instead and let the reviewer decline.
    Only include server-authored labels and observations in review examples.
    """
    key = f"{row['id']}:{step}"
    entries = w.state.setdefault("rubrics", {})
    if key not in entries:
        outcome = "Verified" if passed else "Returned"
        entries[key] = {"day": w.day, "record": row["id"], "score": 2 if passed else 0,
                        "quote": f"{step} · {outcome}", "dangerous": False,
                        "advice": evidence if passed else advice}
        w.log("evidence.checked", f"{step} · {outcome}", row)
    if not passed:
        return ActionError(advice)
