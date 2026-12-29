"""In-process HTTP adapter for the public demo. Runs in a dedicated Pyodide worker."""
import os
import sys
from urllib.parse import urlsplit

sys.path.insert(0,os.getcwd())
os.environ["MPLBACKEND"]="Agg"

from app import app
from backend import jobs
from js import reportStage

assert not app.config.get("ACCOUNTS_ENABLED") and not app.config["ALLOW_UPLOADS"]
client=app.test_client()
original_plan=jobs.plan_workflow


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
