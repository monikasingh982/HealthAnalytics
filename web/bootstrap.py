"""In-process HTTP adapter. Each tab has its own Pyodide worker and no persistent storage."""
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit
from uuid import uuid4

sys.path.insert(0,os.getcwd())
os.environ["MPLBACKEND"]="Agg"

from app import app
from backend import datasets, jobs
from backend.data import Invalid, profile, read_table, require
from flask import g, request_started, session
from js import reportStage

assert not app.config.get("ACCOUNTS_ENABLED") and not app.config["ALLOW_UPLOADS"]
app.config["BROWSER_WORKSPACE"] = True
client=app.test_client()
original_plan=jobs.plan_workflow
active = None


@request_started.connect_via(app)
def bind_local_frame(sender, **kwargs):
    # The shared version guard and reporting code read these request-local values.
    if active is not None:
        g.active_version, g.project_data = active
        session["dataset"] = g.active_version.id


def local_file(operation, name, buffer, settings):
    """Worker-only entry point. Never registered as a server route."""
    global active
    with app.test_request_context():
        try:
            require(active is None, "Clear the current file before opening another one.")
            require(Path(name).suffix.lower() in (".csv", ".tsv", ".xlsx", ".json"),
                    "Choose a CSV, TSV, XLSX or JSON file.")
            raw = buffer.to_bytes()
            if operation == "inspect":
                frame = read_table(name, raw)
                result = datasets.answer(dict(name=name, records=len(frame), fields=profile(frame)))
            else:
                require(operation == "version", "Unknown file operation.")
                body = json.loads(settings)
                prepared = datasets.prepare_version(name, raw, body)
                if body.get("approve") is not True:
                    result = datasets.version_preview(*prepared)
                else:
                    frame, _, hospital, _ = prepared
                    version = SimpleNamespace(id="local-"+uuid4().hex, name=name, details={"hospital": hospital})
                    result = datasets.answer(dict(id=version.id))
                    active = version, frame
                    jobs.local.clear()
            response = app.make_response(result)
            return response.status_code, response.content_type, response.get_data()
        except Exception as error:
            message = str(error) if isinstance(error, Invalid) else (
                "Could not read this file. Check the headers, selected roles and data format. "
                "For CSV or TSV, save as UTF-8."
            )
            return 400, "application/json", json.dumps({"message": message}).encode()


def plan(frame,settings,version,progress):
    def monitor(step,pct):
        progress(step,pct)
        reportStage(step,pct)
    return original_plan(frame,settings,version,monitor)


class Inline:
    """The Web Worker is already isolated from the UI and owns all in-memory jobs."""
    def submit(self,fn,*args):
        return fn(*args)


jobs.executor=Inline()
jobs.plan_workflow=plan


def dispatch(method,path,payload):
    parsed=urlsplit(path)
    if parsed.netloc or parsed.scheme or not parsed.path.startswith("/api/"):
        raise ValueError("Expected an application endpoint")
    response=client.open(path,method=method,data=payload or None,content_type="application/json")
    return response.status_code,response.content_type,response.get_data()
