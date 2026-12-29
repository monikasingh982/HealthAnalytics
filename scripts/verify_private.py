"""Run a real HTTPS browser flow with a temporary local database and synthetic study."""

import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread

from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    os.environ.pop("HA_REDIS_URL", None)
    with TemporaryDirectory() as directory:
        os.environ["HA_STORAGE"] = directory
        from app import app, setup_workspace
        from backend.accounts import issue_registration

        setup_workspace()
        app.config.update(
            PRIVATE_HOST="127.0.0.1", DATABASE_FILES=True, FILE_BUDGET=96 * 1024 * 1024,
            SESSION_COOKIE_NAME="__Host-ha_session", SESSION_COOKIE_SECURE=True,
        )
        with app.app_context():
            code = issue_registration("test@example.invalid")
        server = make_server("127.0.0.1", 0, app, ssl_context="adhoc", threaded=True)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            subprocess.run(
                ["node", "tests/private.mjs"], cwd=ROOT / "frontend", check=True,
                env=dict(os.environ, PORT=str(server.server_port), HA_TEST_INVITE=code),
            )
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
            app.extensions["workspace"]["engine"].dispose()


if __name__ == "__main__":
    main()
