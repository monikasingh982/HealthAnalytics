"""Bounded local queue. Optional Celery worker with encrypted data and results."""

import os
import json
import time
from io import BytesIO
from threading import Lock
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pandas as pd
from flask import session, abort

from .data import require, Invalid
from .experiments import plan_workflow

local = {}
lock = Lock()
executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="workflow")
broker = os.getenv("HA_REDIS_URL")
if broker:
    from celery import Celery
    from redis import Redis
    from cryptography.fernet import Fernet

    celery = Celery("research", broker=broker)
    celery.conf.update(
        task_ignore_result=True,
        task_serializer="json",
        accept_content=["json"],
        worker_prefetch_multiplier=1,
        task_soft_time_limit=270,
        task_time_limit=300,
    )
    redis = Redis.from_url(broker)
    cipher = Fernet(os.environ["HA_DATA_KEY"])


def owner():
    if "worker_key" not in session:
        session["worker_key"] = uuid4().hex
    return (
        session["worker_key"],
        session.get("project"),
        session.get("dataset"),
        session.get("user"),
        session.get("upload", {}).get("stored_filename"),
    )


def put(key, state):
    state["changed"] = time.time()
    if broker:
        redis.setex("ha:job:" + key, 1800, cipher.encrypt(json.dumps(state).encode()))
    else:
        with lock:
            local[key] = dict(state)


def get(key):
    if broker:
        value = redis.get("ha:job:" + key)
        return json.loads(cipher.decrypt(value)) if value else None
    with lock:
        return dict(local[key]) if key in local else None


def authorized(key):
    state = get(key)
    if not state or tuple(state["owner"]) != owner() or time.time() - state["changed"] > 1800:
        abort(404, "This run is unavailable or expired.")
    elapsed = time.time() - state["changed"]
    if (state["status"] == "queued" and elapsed > 600) or (
        state["status"] == "running" and elapsed > 320
    ):
        state.update(
            status="failed",
            message="The run timed out. Reduce the dataset or retry when a worker is available.",
        )
        put(key, state)
    return state


def cancel(key):
    state = authorized(key)
    if state["status"] in {"queued", "running"}:
        state["status"] = "cancelled"
        put(key, state)
    return state


def work(key, df, settings, version):
    state = get(key)
    if not state:
        return
    start = time.monotonic()

    def progress(step, percent):
        current = get(key)
        if not current or current["status"] in ("cancelled", "failed"):
            raise InterruptedError
        require(time.monotonic() - start < 300, "The workflow reached its time limit.")
        state.update(status="running", step=step, progress=percent)
        put(key, state)

    try:
        out = plan_workflow(df, settings, version, progress)
        from .api import safe

        state.update(status="completed", result=safe(out))
    except InterruptedError:
        return
    except Exception as error:
        state.update(
            status="failed",
            message=str(error)
            if isinstance(error, Invalid)
            else "This stage could not run. Review the fields, types and assumptions.",
        )
    if (get(key) or {}).get("status") != "cancelled":
        put(key, state)


if broker:

    @celery.task(name="healthanalytics.run")
    def queued(key):
        blob = redis.getdel("ha:input:" + key)
        if not blob:
            return
        data = cipher.decrypt(blob)
        meta, parquet = data.split(b"\n", 1)
        job = json.loads(meta)
        work(key, pd.read_parquet(BytesIO(parquet)), job["settings"], job["version"])


def start(df, settings, version):
    key = uuid4().hex
    who = owner()
    require(len(df) <= 50000, "Import a dataset with 50,000 records or fewer for background runs.")
    require(
        isinstance(settings.get("stages"), list) and len(settings["stages"]) <= 6,
        "Select up to six stages.",
    )
    if not broker:
        with lock:
            for old in list(local):
                if time.time() - local[old]["changed"] > 1800:
                    del local[old]
            pending = [s for s in local.values() if s["status"] in {"running", "queued"}]
            require(len(pending) < 4 and len(local) < 80, "Queue full. Try again later.")
    put(key, dict(status="queued", progress=0, step="Queued", owner=who))
    if broker:
        blob = (
            json.dumps(dict(settings=settings, version=version)).encode()
            + b"\n"
            + df.to_parquet(index=False)
        )
        redis.setex("ha:input:" + key, 600, cipher.encrypt(blob))
        queued.apply_async(args=(key,), expires=600)
    else:
        executor.submit(work, key, df, settings, version)
    return key
