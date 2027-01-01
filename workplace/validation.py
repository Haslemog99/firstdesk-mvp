"""Shared validation for user-authored messages."""

import re
from typing import Annotated, Any, Optional

from pydantic import BeforeValidator


# ── INPUT SANITISATION ────────────────────────────────────────────
# All user-supplied free-text fields strip HTML tags before validation.
# BeforeValidator runs before Field constraints, so length checks see the
# cleaned value (e.g. "<p></p>" → "" and fails min_length=1).
_HTML_BLOCK_RE = re.compile(
    r"(?is)<(script|style|noscript|svg|iframe|object|embed)[^>]*>.*?</\1>"
)
_HTML_TAG_RE = re.compile(r"(?s)<[^>]+>")


def _strip_user_html(v: Any) -> Any:
    if not isinstance(v, str):
        return v
    s = _HTML_BLOCK_RE.sub(" ", v)
    s = _HTML_TAG_RE.sub("", s)
    return s.strip()


SafeStr = Annotated[str, BeforeValidator(_strip_user_html)]
SafeOptStr = Annotated[Optional[str], BeforeValidator(_strip_user_html)]
