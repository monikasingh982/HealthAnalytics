"""Defensive regression tests with temporary, entirely synthetic workspaces."""

import io
import os
from uuid import uuid4

import pytest
from sqlalchemy import select

from app import app
from backend import accounts, store
from backend.data import Invalid, read_table
from private import configure_railway

BASE = "https://pilot.invalid"
HEADERS = {"Origin": BASE, "X-HealthAnalytics": "dashboard"}


@pytest.fixture
def pilot(client, monkeypatch):
    opts = dict(
        PRIVATE_HOST="pilot.invalid", TRUSTED_HOSTS=["pilot.invalid", "healthcheck.railway.app"],
        SESSION_COOKIE_SECURE=True, SESSION_COOKIE_NAME="__Host-ha_session",
        DATABASE_FILES=True, FILE_BUDGET=96000000, ALLOW_UPLOADS=False,
        MAX_CONTENT_LENGTH=6 * 1024 * 1024,
    )
    for key, value in opts.items():
        monkeypatch.setitem(app.config, key, value)
    return client


def call(client, path, body=None, code=200, **opts):
    method = opts.pop("method", "GET" if body is None else "POST")
    r = client.open("/api/" + path, base_url=BASE, headers=HEADERS, method=method,
                    json=body, **opts)
    assert r.status_code == code, (path, r.status_code)
    assert "no-store" in r.headers["Cache-Control"]
    return r


def issue(email):
    with app.app_context():
        return accounts.issue_registration(email)


def test_file_compatibility_and_invalid_input(pilot):
    with app.app_context():
        frame = read_table("observations.CSV", b'\xef\xbb\xbfscore,site\n1,"North, West"\n2,East\n')
        assert frame.shape == (2, 2) and frame.site[0] == "North, West"
        for name, raw in [
            ("shifted.csv", b"a,b\n1,2,3\n"), ("broken.tsv", b'a\tb\n"1\t2\n'),
            ("utf16.csv", b"a\x00,b\n1,2\n"), ("wrong.xlsx", b"not a spreadsheet"),
        ]:
            with pytest.raises(Invalid):
                read_table(name, raw)


def register(client, email):
    creds = dict(email=email, password=uuid4().hex)
    call(client, "account/register", dict(creds, registration_code=issue(email)), 201)
    return creds


def test_private_boundary(pilot):
    assert call(pilot, "workspace").json["invitation_only"]
    for path in ("schema", "records", "dataset", "analytics/overview", "resources/none"):
        call(pilot, path, code=401)
    for path in ("compute", "datasets/inspect", "runs", "projects"):
        call(pilot, path, {}, 401)
    r = call(pilot, "health")
    assert "dataset_source" not in r.json
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "max-age=" in r.headers["Strict-Transport-Security"]
    assert pilot.get("/api/workspace", base_url="https://other.invalid").status_code == 400
    assert pilot.get("/api/workspace", base_url="https://healthcheck.railway.app").status_code == 400
    for headers in ({}, dict(HEADERS, Origin="https://other.invalid"), dict(HEADERS, Origin="http://pilot.invalid")):
        assert pilot.post("/api/account/login", json={}, headers=headers, base_url=BASE).status_code == 403


def test_registration_is_scoped_atomic_and_single_use(pilot):
    email = "test@example.invalid"
    data = dict(email=email, password=uuid4().hex)
    call(pilot, "account/register", data, 403)
    first = issue(email)
    code = issue(email)
    with app.app_context(), store.connection() as db:
        stored = db.get(store.Registration, email)
        assert stored.code_hash == store.secret_hash(code) and code != stored.code_hash
    call(pilot, "account/register", dict(data, registration_code=first), 403)
    body = dict(data, registration_code=code)
    call(pilot, "account/register", dict(body, email="other@example.invalid"), 403)
    call(pilot, "account/register", dict(body, password="too short"), 400)
    ok = call(pilot, "account/register", body, 201)
    cookie = ok.headers["Set-Cookie"]
    assert all(k in cookie for k in ("__Host-ha_session=", "Secure", "HttpOnly", "SameSite=Lax", "Path=/"))
    assert not any(k in cookie for k in (code, data["password"], "Domain="))
    call(app.test_client(), "account/register", body, 403)
    with app.app_context(), store.connection() as db:
        assert db.get(store.Registration, email) is None
        assert db.scalar(select(store.User)).password.startswith("scrypt:")


def test_registration_expired_or_revoked(pilot):
    email = "revoked@example.invalid"
    body = dict(email=email, password=uuid4().hex, registration_code=issue(email))
    with app.app_context():
        assert accounts.revoke_registration(email) == 1
    call(pilot, "account/register", body, 403)
    body["registration_code"] = issue(email)
    with app.app_context(), store.connection() as db:
        db.get(store.Registration, email).expires = 1
    call(pilot, "account/register", body, 403)


def test_private_lifecycle_and_isolation(pilot, monkeypatch):
    creds = register(pilot, "lead@example.invalid")
    project = call(pilot, "projects", {"name": "Study"}, 201).json["id"]
    file = b"measure,site\n11,East\n24,West\n42,West\n"
    def upload():
        return pilot.post("/api/datasets/inspect", data={"file": (io.BytesIO(file), "study.csv")},
                          base_url=BASE, headers=HEADERS)
    with monkeypatch.context() as limited:
        limited.setitem(app.config, "FILE_BUDGET", 8)
        assert upload().status_code == 413
        assert not call(pilot, "workspace").json["current"]["history"]
    raw = upload().json["id"]
    data = call(pilot, "datasets/version", {"id": raw, "approve": True}, 201).json["id"]
    result = call(pilot, "compute", {"analysis": {"method": "Summary", "target": "measure"},
                                     "save": True}).json
    with app.app_context(), store.connection() as db:
        encrypted = db.get(store.EncryptedFile, raw)
        assert encrypted.size == len(encrypted.payload) and file not in encrypted.payload
        assert not list(app.extensions["workspace"]["root"].glob("*.bin"))
    stranger = app.test_client()
    register(stranger, "other@example.invalid")
    call(stranger, "projects/select", {"id": project}, 403)
    call(stranger, "projects", {"name": "Separate"}, 201)
    for key in (raw, data, result["id"]):
        call(stranger, "resources/" + key, code=404)
    other_session = app.test_client()
    call(other_session, "account/login", creds)
    call(pilot, "account/logout", {})
    call(other_session, "schema", code=401)
    call(pilot, "account/login", creds)
    call(pilot, "projects/select", {"id": project})
    call(pilot, "datasets/use", {"id": data})
    assert call(pilot, "resources/" + raw).data == file
    assert call(pilot, "schema").json["records"] == 3
    assert call(pilot, "resources/" + result["id"] + "?view=1").json["item"]["results"]
    call(pilot, "projects/" + project, method="DELETE")
    with app.app_context(), store.connection() as db:
        assert db.scalar(select(store.EncryptedFile)) is None


def test_pilot_file_limits(pilot):
    with app.app_context():
        for name, content in (
            ("large.csv", b"a" * (5 * 1024 * 1024 + 1)),
            ("image.tiff", b"unsupported"),
            ("rows.csv", b"measure\n" + b"4\n" * 20001),
            ("wide.csv", (",".join(map(str, range(61))) + "\n").encode()),
        ):
            with pytest.raises(Invalid):
                read_table(name, content)


def test_provider_configuration(monkeypatch):
    for key in ("HA_STORAGE_MODE", "HA_DATABASE_URL", "HA_PUBLIC_HOST", "HA_STORAGE", "HOST"):
        monkeypatch.setenv(key, "")
    monkeypatch.setenv("RAILWAY_SERVICE_ID", "test")
    monkeypatch.setenv("RAILWAY_PUBLIC_DOMAIN", "pilot.invalid")
    monkeypatch.setenv("DATABASE_URL", "postgresql://db.example.invalid/study")
    with pytest.raises(RuntimeError):
        configure_railway()
    monkeypatch.setenv("DATABASE_URL", "postgresql://postgres.railway.internal/study")
    configure_railway()
    assert os.environ["HA_STORAGE_MODE"] == "postgres"
    assert os.environ["HA_DATABASE_URL"].startswith("postgresql+psycopg://")
    assert os.environ["HA_PUBLIC_HOST"] == "pilot.invalid"


def test_operator_issuance_reauthentication_and_reboot(pilot, monkeypatch):
    email = "operator@example.invalid"
    code = uuid4().hex + uuid4().hex
    password = uuid4().hex
    monkeypatch.setitem(app.config, "OPERATOR_EMAIL", None)
    with app.app_context():
        accounts.bootstrap_operator(email, code)
    call(pilot, "account/register", dict(email=email, password=password, registration_code=code), 201)
    assert call(pilot, "workspace").json["operator"]
    with app.app_context(), store.connection() as db:
        accounts.bootstrap_operator(email, code)
        assert db.get(store.Registration, email) is None
    target = "new@example.invalid"
    path = "account/registration-codes"
    call(pilot, path, dict(email=target, password=uuid4().hex), 403)
    form = dict(email=target, password=password)
    prior = call(pilot, path, form, 201).json["code"]
    call(pilot, path, dict(form, revoke=True))
    person = app.test_client()
    creds = dict(email=target, password=uuid4().hex)
    call(person, "account/register", dict(creds, registration_code=prior), 403)
    valid = call(pilot, path, form, 201).json["code"]
    call(person, "account/register", dict(creds, registration_code=valid), 201)
    assert not call(person, "workspace").json["operator"]
    call(person, path, dict(email="third@example.invalid", password=creds["password"]), 403)
    call(pilot, "account", dict(password=password), method="DELETE")
    with app.app_context(), store.connection() as db:
        accounts.bootstrap_operator(email, code)
        assert db.get(store.Registration, email) is None
