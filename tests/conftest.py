import pytest
from app import app
from backend import store


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "TESTING", True)
    monkeypatch.setitem(app.config, "ACCOUNTS_ENABLED", False)
    monkeypatch.setitem(app.extensions, "workspace", None)
    store.configure(app, tmp_path)
    yield app.test_client()
    app.extensions["workspace"]["engine"].dispose()
