"""Verify a packaged client and real Waitress API on an ephemeral loopback port."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from urllib.request import urlopen

from waitress import create_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def verify():
    parser = argparse.ArgumentParser()
    parser.add_argument("--public", action="store_true")
    parser.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        os.environ.pop("HA_REDIS_URL", None)
        os.environ["HA_STORAGE"] = directory
        from app import app, setup_workspace

        if not args.public:
            setup_workspace()
        server = create_server(app, host="127.0.0.1", port=0)
        port = str(server.effective_port)
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        base = "http://127.0.0.1:" + port
        try:
            with urlopen(base + "/api/dataset") as response:
                dataset = json.load(response)
            assert dataset["accounts_enabled"] != args.public and not dataset["uploads_enabled"]
            assert dataset["records"] == 1500
            with urlopen(base + "/") as response:
                assert b"HealthAnalytics" in response.read()
            print("Verified", dataset["software"], "on port", port, flush=True)
            if args.browser:
                subprocess.run(
                    ["node", "tests/browser.mjs"],
                    cwd=ROOT / "frontend",
                    check=True,
                    env=dict(
                        os.environ,
                        PORT=port,
                        HA_PUBLIC="1" if args.public else "",
                        HA_TEST_WORKSPACE="" if args.public else "1",
                    ),
                )
        finally:
            server.close()
            if not args.public:
                app.extensions["workspace"]["engine"].dispose()


if __name__ == "__main__":
    verify()
