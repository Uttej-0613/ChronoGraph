"""Supervise read-only FastAPI and Next.js inside one demo container."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
children = []
stopping = False


def stop(signum=None, frame=None):
    global stopping
    stopping = True
    for child in children:
        if child.poll() is None:
            child.terminate()


signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)


def main():
    port = int(os.environ.get("PORT", "10000"))
    if not 1024 <= port <= 65535 or port == 8000:
        raise ValueError("Public PORT must be 1024–65535 and not 8000")
    api = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app",
         "--host", "127.0.0.1", "--port", "8000"],
        cwd=ROOT / "backend",
    )
    children.append(api)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and not stopping:
        if api.poll() is not None:
            return 1
        try:
            with urlopen("http://127.0.0.1:8000/health", timeout=1) as result:
                if result.status == 200:
                    break
        except OSError:
            time.sleep(0.25)
    else:
        return 0 if stopping else 1

    if stopping:
        return 0
    ui = subprocess.Popen(
        ["node", "server.js"],
        cwd=ROOT / "frontend",
        env={**os.environ, "HOSTNAME": "0.0.0.0", "PORT": str(port)},
    )
    children.append(ui)
    while not stopping:
        if any(child.poll() is not None for child in children):
            return 1
        time.sleep(0.2)
    return 0


if __name__ == "__main__":
    try:
        exit_code = main()
    finally:
        stop()
        for child in children:
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
    sys.exit(exit_code)
