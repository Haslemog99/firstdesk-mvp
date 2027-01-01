"""Run the standalone regression scripts against a local, provider-free API."""
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]


def main():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    env = dict(os.environ, AUTH_SECRET=secrets.token_urlsafe(48),
               MONGO_URI=os.environ.get("TEST_MONGO_URI", "mongodb://127.0.0.1:27017"),
               TEST_BASE_URL=base, LOG_LEVEL="WARNING", FIREWORKS_API_KEY="",
               LANGSMITH_API_KEY="", RESEND_API_KEY="", STRICT_ENV="0",
               GLOBAL_API_LIMIT="5000")
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app:app", "--host", "127.0.0.1",
         "--port", str(port), "--log-level", "warning"],
        env={**env, "SIGNUP_PER_IP_HOURLY": "80"}, cwd=ROOT,
    )
    try:
        for _ in range(100):
            if server.poll() is not None:
                raise RuntimeError("API stopped during startup")
            try:
                with urlopen(base + "/api/readyz", timeout=5):
                    break
            except OSError:
                time.sleep(0.25)
        else:
            raise RuntimeError("API or local MongoDB unavailable")
        selected = set(sys.argv[1:])
        scripts = sorted(ROOT.glob("test_*.py"))
        if selected:
            scripts = [script for script in scripts if script.name in selected]
            if len(scripts) != len(selected):
                raise SystemExit("Unknown test script")
        for script in scripts:
            print(script.name, flush=True)
            subprocess.run([sys.executable, str(script)], env=env, cwd=ROOT, check=True)
    finally:
        server.terminate()
        server.wait(timeout=15)


if __name__ == "__main__":
    main()
