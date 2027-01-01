"""Use the same local-only defaults for pytest collection as scripts/check.py."""
import os
import secrets

os.environ.setdefault("AUTH_SECRET", secrets.token_urlsafe(48))
os.environ["MONGO_URI"] = os.environ.get("TEST_MONGO_URI", "mongodb://127.0.0.1:27017")
for provider in ("FIREWORKS_API_KEY", "LANGSMITH_API_KEY", "RESEND_API_KEY"):
    os.environ[provider] = ""
