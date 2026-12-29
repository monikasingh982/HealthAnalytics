"""Integration check inside a fresh CI Compose environment with disposable test data."""

import os
import time
from uuid import uuid4


def main():
    if os.environ.get("HA_PUBLIC_HOST") != "ci.invalid":
        raise SystemExit("Use the isolated CI Compose project.")
    from app import app, setup_workspace
    from backend.accounts import issue_registration
    from backend.store import connection, EncryptedFile

    setup_workspace(True)
    c = app.test_client()
    headers = {"X-HealthAnalytics": "dashboard", "Origin": "https://ci.invalid"}
    assert c.get("/api/schema", base_url="https://ci.invalid").status_code == 401
    assert c.get("/api/health", base_url="https://ci.invalid").status_code == 200

    def call(endpoint, code=200, body=None):
        response = c.open(
            "/api/" + endpoint,
            base_url="https://ci.invalid",
            json=body,
            headers=headers,
            method="POST" if body else "GET",
        )
        assert response.status_code == code, (endpoint, response.status_code, response.json)
        return response.json

    test_id = uuid4().hex
    credentials = dict(email=test_id + "@example.invalid", password=uuid4().hex)
    call("account/register", 403, credentials)
    with app.app_context():
        code = issue_registration(credentials["email"])
    approved = dict(credentials, registration_code=code)
    call("account/register", 201, approved)
    call("account/register", 403, approved)
    call("projects", 201, dict(name="Synthetic integration test"))
    data = c.post("/api/datasets/inspect", base_url="https://ci.invalid", headers=headers, data={"sample": "study"})
    assert data.status_code == 201
    version = call("datasets/version", 201, dict(id=data.json["id"], approve=True))
    if app.config["DATABASE_FILES"]:
        with app.app_context(), connection() as db:
            blob = db.get(EncryptedFile, version["id"])
            assert blob and not blob.payload.startswith(b"PAR1")
    key = call(
        "runs",
        202,
        dict(
            stages=["Quality", "Analysis", "Report"],
            analysis=dict(method="Linear", target="followup", predictors=["baseline", "age"]),
        ),
    )["id"]
    for _ in range(60):
        run = call("runs/" + key)["run"]
        if run["status"] in ("completed", "failed"):
            break
        time.sleep(1)
    assert run["status"] == "completed" and run["result"]["analysis"]["n"] == 480, run["status"]
    call("runs/" + key, 201, {"archive": True})
    assert call("workspace")["current"]["history"][0]["kind"] == "result"
    saved = call("workspace")["current"]
    call("account/logout", 200, {"all": True})
    call("schema", 401)
    call("account/login", 200, credentials)
    call("projects/select", 200, {"id": saved["id"]})
    call("datasets/use", 200, {"id": version["id"]})
    assert call("schema")["records"] == 480
    assert call("workspace")["current"]["history"][0]["kind"] == "result"
    print("Invitation, PostgreSQL project, encrypted file, workflow and signed-in restore passed.")


if __name__ == "__main__":
    main()
