import io
import json
import time
import zipfile
import pytest
import pandas as pd

from app import app
from backend import accounts


def post(c, url, data=None, code=200):
    result = c.post("/api/" + url, json=data or {})
    assert result.status_code == code, (url, result.get_data(as_text=True)[:250])
    return result.json


def join(c, email="lead@example.test"):
    post(c, "account/register", dict(email=email, password="local test password"), 201)


def setup(c, kind="study"):
    join(c)
    project = post(c, "projects", dict(name="Research"), 201)["id"]
    r = c.post("/api/datasets/inspect", data={"sample": kind})
    assert r.status_code == 201, r.json
    body = dict(id=r.json["id"], hospital=True)
    assert post(c, "datasets/version", body)["preview"]
    return project, post(c, "datasets/version", dict(body, approve=True), 201)["id"]


def test_public():
    c = app.test_client()
    assert not c.get("/api/workspace").json["enabled"]
    post(c, "account/register", {}, 403)
    assert c.get("/api/schema").json["records"] == 1500
    assert c.get("/api/schema?source=study").json["records"] == 480
    assert c.post("/api/runs", json={}, headers={"Origin": "https://other.invalid"}).status_code == 403


def test_versions_and_isolation(client):
    c = client
    pid, rid = setup(c)
    assert not c.get("/api/dataset").json["healthcare"]
    assert c.get("/api/analytics/overview").status_code == 422
    assert c.get("/api/resources/" + rid).data.startswith(b"PAR1")
    assert all(
        not file.read_bytes().startswith(b"PAR1")
        for file in app.extensions["workspace"]["root"].glob("*.bin")
    )
    params = dict(id=rid, steps=[dict(column="age", method="standardize", output="z_age")])
    assert post(c, "datasets/clean", params)["changes"][0]["changed"] == 480
    updated = post(c, "datasets/clean", dict(params, approve=True), 201)["id"]
    assert "z_age" in c.get("/api/dataset").json["column_names"]
    stranger = app.test_client()
    join(stranger, "analyst@example.test")
    post(stranger, "projects/select", dict(id=pid), 403)
    invite = post(c, "projects/invite", dict(role="analyst", email="analyst@example.test"))
    post(stranger, "projects/join", invite)
    post(stranger, "datasets/use", dict(id=rid))
    assert "z_age" not in stranger.get("/api/dataset").json["column_names"]
    post(stranger, "datasets/clean", params, 403)
    members = c.get("/api/workspace").json["current"]["members"]
    user = next(m["id"] for m in members if not m["owner"])
    assert c.delete("/api/projects/member/" + user).status_code == 200
    assert stranger.get("/api/resources/" + rid).status_code == 403
    assert stranger.get("/api/resources/" + rid).status_code == 403
    post(c, "projects", dict(name="Another project"), 201)
    assert c.get("/api/resources/" + updated).status_code == 404
    post(c, "projects/select", dict(id=pid))
    assert c.delete("/api/resources/" + rid).json["deleted"] == 2
    assert c.delete("/api/projects/" + pid).status_code == 200


def test_project_hospital(client):
    _, rid = setup(client, "hospital")
    assert client.get("/api/analytics/overview").json["total_records"] == 1500
    cfg = dict(
        numeric_variables=["age", "readmitted"],
        group_variables=["gender", "readmitted"],
        confidence=0.95,
    )
    assert post(client, "analytics/custom-statistics", cfg)["source"] == "project dataset"
    assert client.get("/api/schema").json["version"] == rid
    report = post(client, "exports/pdf", dict(topic="Hospital", archive=True), 201)
    assert client.get("/api/resources/" + report["id"]).data.startswith(b"%PDF")


def test_recovery(client):
    join(client)
    with app.app_context():
        token = accounts.issue_reset("lead@example.test")
    req = dict(token=token, password="new local test pass")
    other = app.test_client()
    post(other, "account/reset", req)
    post(other, "account/reset", req, 400)
    assert client.get("/api/workspace").status_code == 401
    post(client, "account/login", dict(email="lead@example.test", password=req["password"]))
    assert client.delete("/api/account", json=dict(password=req["password"])).status_code == 200


def test_lab_and_workflow(client):
    setup(client)
    proposal = post(
        client, "compute", dict(op="suggest", question="Estimate survival over time with censoring")
    )
    assert proposal["results"]["config"]["method"] == "Kaplan-Meier"
    config = dict(method="Cox", target="duration", event="event", predictors=["age", "baseline"])
    result = post(client, "compute", dict(analysis=config, save=True))
    assert (
        client.get("/api/resources/" + result["id"] + "?view=1").json["item"]["results"]["method"]
        == "Cox"
    )
    post(client, "compute", dict(analysis=config, version="wrong"), 400)
    body = dict(
        analysis=config,
        figure=dict(kind="Kaplan-Meier", x="duration", y="event"),
        stages=["Quality", "Analysis", "Figure", "Report"],
    )
    key = post(client, "runs", body, 202)["id"]
    assert app.test_client().get("/api/runs/" + key).status_code == 404
    for i in range(300):
        state = client.get("/api/runs/" + key).json["run"]
        if state["status"] not in ("queued", "running"):
            break
        time.sleep(0.05)
    assert state["status"] == "completed", state.get("message")
    assert state["result"]["figure"].startswith("iVBOR")
    post(client, "runs/" + key, code=201)
    assert client.post("/api/exports/pdf", json=dict(topic="Workflow", run=key)).data.startswith(
        b"%PDF"
    )


@pytest.mark.parametrize(
    "fmt,magic",
    [
        ("pdf", b"%PDF"),
        ("csv", b"\xef\xbb\xbf"),
        ("json", b"{"),
        ("xlsx", b"PK"),
        ("docx", b"PK"),
        ("html", b"<!doctype html>"),
    ],
)
def test_report(fmt, magic):
    c = app.test_client()
    r = c.post("/api/exports/" + fmt, json={"analysis": {"method": "Summary", "target": "age"}})
    assert r.status_code == 200 and r.data.startswith(magic)
    if magic == b"PK":
        assert zipfile.ZipFile(io.BytesIO(r.data)).testzip() is None


@pytest.mark.parametrize("kind", ["csv", "tsv", "json", "xlsx", "parquet"])
def test_filetypes(client, kind):
    join(client)
    post(client, "projects", dict(name="Lab"), 201)
    data = pd.DataFrame({"measure": [5, 2, 3, None], "site": ["e", "e", "w", "w"]})
    buf = io.BytesIO()
    if kind == "xlsx":
        data.to_excel(buf, index=False)
    elif kind == "parquet":
        data.to_parquet(buf, index=False)
    elif kind == "json":
        buf.write(data.to_json(orient="records").encode())
    else:
        buf.write(data.to_csv(index=False, sep="\t" if kind == "tsv" else ",").encode())
    buf.seek(0)
    raw = client.post("/api/datasets/inspect", data={"file": (buf, "example." + kind)})
    assert raw.status_code == 201, raw.json
    post(
        client,
        "datasets/version",
        dict(id=raw.json["id"], approve=True, mapping={"measure": "age"}),
        201,
    )
    filters = json.dumps([dict(column="age", op="gte", value="3")])
    response = client.get("/api/explorer", query_string=dict(filters=filters, sort="age", field="age"))
    assert response.json["records"] == [{"age": 3}, {"age": 5}]
    assert (
        post(client, "analytics/custom-statistics", dict(numeric_variables=["age"]))["records_analysed"]
        == 4
    )
