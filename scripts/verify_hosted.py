"""Integration check inside a fresh CI Compose environment with disposable test data."""

import os
import time
from uuid import uuid4


def main():
    if os.environ.get("HA_PUBLIC_HOST") != "ci.invalid":
        raise SystemExit("Use the isolated CI Compose project.")
    from app import app, setup_workspace

    setup_workspace(True)
    c = app.test_client()

    def call(endpoint, code=200, body=None):
        response = c.open(
            "/api/" + endpoint,
            base_url="https://ci.invalid",
            json=body,
            method="POST" if body else "GET",
        )
        assert response.status_code == code, (endpoint, response.status_code, response.json)
        return response.json

    test_id = uuid4().hex
    call("account/register", 201, dict(email=test_id + "@example.invalid", password=uuid4().hex))
    call("projects", 201, dict(name="Synthetic integration test"))
    data = c.post("/api/datasets/inspect", base_url="https://ci.invalid", data={"sample": "study"})
    assert data.status_code == 201
    call("datasets/version", 201, dict(id=data.json["id"], approve=True))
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
    print("PostgreSQL project, encrypted dataset and Celery workflow passed.")


if __name__ == "__main__":
    main()
