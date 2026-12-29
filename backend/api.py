"""Shared access, research API and report generation."""

from collections import defaultdict, deque
from datetime import timedelta
import io
import math
import time
from threading import Lock
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
from flask import Blueprint, abort, current_app, request, send_file, session
from werkzeug.exceptions import HTTPException

from . import VERSION, accounts, datasets, experiments, jobs, figures, reports, store
from .data import Invalid, cohort, generic_quality, profile, require
from .science import run_method

bp = Blueprint("lab", __name__, url_prefix="/api")
buckets = defaultdict(deque)
lock = Lock()


def safe(value):
    if isinstance(value, dict):
        return {str(k): safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [safe(v) for v in value]
    if isinstance(value, (np.floating, float)):
        return float(value) if math.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, (pd.Timestamp, pd.Period)):
        return str(value)
    if value is pd.NA or value is pd.NaT:
        return None
    return value


def reject(error):
    code = 400
    if isinstance(error, Invalid):
        message = str(error)
    elif isinstance(error, HTTPException):
        code, message = error.code, error.description
    elif isinstance(
        error,
        (TypeError, KeyError, ValueError, AttributeError, OverflowError, IndexError, ArithmeticError),
    ):
        message = "Review the selected fields, format, data types and numerical assumptions."
    else:
        current_app.logger.error("Operation failed in %s (%s)", request.endpoint, type(error).__name__)
        code, message = 500, "Operation failed. Review the input or contact your administrator."
    return {"status": "error", "error": message, "message": message}, code


def guard():
    private = current_app.config.get("PRIVATE_HOST")
    if private and request.host.split(":", 1)[0] != private and request.path != "/api/health":
        abort(400, "Use the configured service hostname.")
    if not request.path.startswith("/api/"):
        return
    if request.is_json and (request.content_length or 0) > 1_000_000:
        abort(413, "Use a smaller JSON request.")
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        # Browsers cannot attach this header cross-origin without a successful CORS preflight.
        if private and request.headers.get("X-HealthAnalytics") != "dashboard":
            abort(403, "Use the research dashboard to submit changes.")
        origin = request.headers.get("Origin")
        if origin:
            try:
                site = urlsplit(origin)
                if (
                    site.netloc.lower() != request.host.lower()
                    or current_app.config["SESSION_COOKIE_SECURE"]
                    and site.scheme != "https"
                ):
                    abort(403, "Use this service from its own dashboard.")
            except ValueError:
                abort(403, "Invalid request origin.")
        if request.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site"):
            abort(403, "Use this service from its own dashboard.")
    if not current_app.testing:
        category, limit = ("read", 360) if request.method == "GET" else ("write", 90)
        if request.path.startswith("/api/account"):
            category, limit = "account", 15
        now = time.monotonic()
        with lock:
            if len(buckets) > 4096:
                for k in list(buckets):
                    if not buckets[k] or buckets[k][-1] < now - 60:
                        del buckets[k]
            hits = buckets[request.remote_addr, category]
            while hits and hits[0] < now - 60:
                hits.popleft()
            if len(hits) >= limit:
                abort(429, "Too many requests. Wait one minute and try again.")
            hits.append(now)
    if private and request.path not in {
        "/api/health", "/api/workspace", "/api/account/login", "/api/account/register",
        "/api/account/reset", "/api/account/logout",
    }:
        with store.connection() as db:
            store.actor(db)
    # A collaborator may have removed a resource or revoked membership since sign-in.
    if (
        session.get("dataset")
        and request.path != "/api/health"
        and request.blueprint != "accounts"
        and request.endpoint != "datasets.activate"
    ):
        try:
            item = store.version()
        except HTTPException:
            session.pop("dataset", None)
            raise
        if not item.details.get("hospital") and request.endpoint in {
            "analytics_overview",
            "hospital_analytics",
            "patient_analytics",
            "disease_analytics",
            "outcome_analytics",
            "research_analytics",
            "statistical_analytics",
            "export_statistics_pdf",
            "export_statistics_csv",
        }:
            abort(
                422,
                "Map the hospital fields and approve normalization first, or use the flexible analysis tools.",
            )


def register(app, services):
    app.extensions["research"] = services
    app.config.update(
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        SESSION_REFRESH_EACH_REQUEST=False,
    )
    app.before_request(guard)
    app.register_error_handler(HTTPException, reject)
    app.register_error_handler(Invalid, reject)
    for group in (accounts.bp, datasets.bp, bp):
        group.register_error_handler(Exception, reject)
        app.register_blueprint(group)


def source(data):
    study = data.get("source") == "study"
    identity = "followup-42-v1" if study else datasets.identity()
    require(
        data.get("version") in (identity, None),
        "This configuration belongs to another version. Review it before reuse.",
    )
    frame = datasets.sample_study() if study else datasets.current()
    require(data.get("source", "active") in ("active", "study"), "Choose an available dataset.")
    return frame, identity


def log_action(action):
    if session.get("project"):
        with store.connection() as db:
            store.membership(db)
            store.audit(db, action)


def selection(body):
    df, identity = source(body)
    df = cohort(df, body.get("filters", []))
    require(len(df), "No rows match this cohort.")
    return df, identity


def evaluate(df, body):
    config = body.get("analysis", {})
    require(isinstance(config, dict), "Provide analysis settings.")
    if body.get("op") == "population":
        return experiments.population(df, config)
    results = run_method(df, config)
    if body.get("draft"):
        method = results["method"]
        n = results.get("n", len(df))
        text = f"{method} was applied to {n:,} observations in a cohort of {len(df):,} records."
        if method == "Two-sample power":
            text = f"The planning calculation estimated {results['per_group']} observations per group under the specified assumptions."
        elif "p_value" in results:
            text += f" The test statistic was {results['statistic']:.4g} with an unadjusted p-value of {results['p_value']:.4g}."
        elif "holdout" in results:
            text += f" The model used {results['training']} training observations and {results['holdout']} for internal validation."
        elif "terms" in results:
            text += " The term estimates and confidence intervals are shown in the coefficient table."
        results["draft_summary"] = (
            text
            + " These results are exploratory. Review the study design and assumptions before interpretation."
        )
    return results


@bp.post("/compute")
def compute():
    body = accounts.payload()
    df, identity = selection(body)
    op = body.get("op", "science")
    if op == "recommend":
        output = experiments.recommend(df, body["analysis"])
    elif op == "suggest":
        output = experiments.suggest(df, body.get("question"))
    else:
        require(op in ("science", "population"), "Unknown analysis operation.")
        output = evaluate(df, body)
        log_action("Ran " + op + " on " + identity)
    result = dict(results=output, records=len(df), version=identity, software=VERSION)
    if body.get("save") and op in ("science", "population"):
        result["id"] = datasets.save_json("result", body.get("name") or op, dict(result, settings=body))
    return datasets.answer(result)


@bp.post("/figures/<fmt>")
def figure(fmt):
    body = accounts.payload()
    df, identity = selection(body)
    preview = fmt == "preview"
    if preview:
        fmt = "png"
    out = figures.stream(df, body["figure"], fmt, preview)
    if not preview:
        log_action("Exported figure on " + identity)
    return send_file(
        out,
        download_name="healthanalytics." + fmt,
        mimetype=figures.FORMAT[fmt],
        as_attachment=not preview,
    )


def job(key, stop=False):
    if session.get("project"):
        with store.connection() as db:
            store.membership(db)
    return jobs.cancel(key) if stop else jobs.authorized(key)


@bp.post("/runs")
def run():
    body = accounts.payload()
    df, identity = source(body)
    body["version"] = identity
    log_action("Started workflow on " + identity)
    return datasets.answer({"id": jobs.start(df, body, identity)}, 202)


@bp.route("/runs/<key>", methods=["GET", "DELETE", "POST"])
def status(key):
    state = job(key, request.method == "DELETE")
    if request.method == "POST":
        require(state["status"] == "completed", "Wait for the workflow to finish.")
        return datasets.answer(
            dict(id=datasets.save_json("result", "workflow-run", state["result"])), 201
        )
    return datasets.answer({"run": {k: v for k, v in state.items() if k not in ("owner", "changed")}})


@bp.post("/exports/<fmt>")
def export(fmt):
    body = accounts.payload()
    topic = body.get("topic", "Analysis")
    df, identity = selection(body)
    name = "Synthetic follow-up study" if body.get("source") == "study" else datasets.api()["name"]()
    settings = dict(filters=body.get("filters", []))
    provenance = []
    if identity != "followup-42-v1" and store.version() and not current_app.config.get("BROWSER_WORKSPACE"):
        with store.connection() as db:
            version = store.version()
            while version:
                provenance.append(
                    dict(
                        id=version.id,
                        kind=version.kind,
                        created=version.created,
                        checksum=version.details.get("checksum"),
                        changes=version.details.get("changes", []),
                    )
                )
                if not version.parent:
                    break
                version = db.get(store.Resource, version.parent)
                if not version or version.project != session.get("project"):
                    break
        provenance.reverse()
    if topic == "Workflow":
        state = job(body["run"])
        require(
            state["status"] == "completed" and state["result"]["version"] == identity,
            "Select a completed run on this version.",
        )
        results = state["result"]
        settings = results["settings"]
    elif topic == "Analysis":
        results = evaluate(df, body)
        settings.update(analysis=body["analysis"], op=body.get("op", "science"))
    elif topic == "Quality":
        report = (
            datasets.api()["data"]()[2]
            if not settings["filters"] and identity != "followup-42-v1"
            else generic_quality(df, name)[2]
        )
        results = dict(summary=report, fields=profile(df))
    else:
        funcs = datasets.api()["reports"]
        require(
            topic in funcs
            and identity != "followup-42-v1"
            and (not store.version() or store.version().details.get("hospital")),
            "This report needs a normalized hospital dataset.",
        )
        results = funcs[topic](df)
    report = dict(
        title="HealthAnalytics | " + topic,
        dataset=name,
        version=identity,
        software=VERSION,
        generated_utc=store.now(),
        records=len(df),
        settings=settings,
        preprocessing=provenance,
        limitations="For exploratory research only. Review design, missing data and model assumptions. Synthetic results have no clinical validity.",
        results=results,
    )
    raw = reports.render(safe(report), fmt)
    filename = "HealthAnalytics-" + topic.replace(" ", "-") + "." + fmt
    if body.get("archive"):
        with store.connection() as db:
            item = store.add_file(
                db,
                "report",
                filename,
                raw,
                dict(version=identity, software=VERSION),
                None if identity == "followup-42-v1" else session.get("dataset"),
            )
            return datasets.answer(dict(id=item.id), 201)
    log_action("Exported " + topic + " report on " + identity)
    return send_file(
        io.BytesIO(raw), download_name=filename, mimetype=reports.FORMATS[fmt], as_attachment=True
    )
