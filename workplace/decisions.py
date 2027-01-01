"""First-attempt scoring for structured decisions backed by workspace evidence."""
from decimal import Decimal

from tool_dispatch import ActionError


def matches_percentage(reported, measured):
    """Allow rounding to one decimal place. Publish the measured value."""
    return abs(Decimal(str(reported)) - Decimal(str(measured))) <= Decimal("0.05")


def check(w, row, step, passed, advice, *, evidence):
    """Return a scored rejection so the learner can retry without erasing the first attempt.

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
