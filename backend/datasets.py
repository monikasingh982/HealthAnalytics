import io
import json
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
from flask import Blueprint, current_app, request, send_file, session
from werkzeug.utils import secure_filename

from analytics.custom_report_generator import spreadsheet_cell
from analytics.preprocessing import REQUIRED_COLUMNS
from .accounts import payload
from .store import (
    active_frame,
    add_file,
    add_version,
    audit,
    connection,
    discard,
    file_bytes,
    get_item,
    membership,
    resources,
    version,
)
from .data import (
    permitted_sources,
    ROLES,
    generic_quality,
    cohort,
    profile,
    read_sql_table,
    read_table,
    require,
    role_map,
    transform,
)
from .science import METHODS
from .figures import KINDS, PALETTES
from . import VERSION

bp = Blueprint("datasets", __name__, url_prefix="/api")


def api():
    return current_app.extensions["research"]


def answer(data, status=200):
    return api()["respond"]({"status": "success", **data}, status)


def identity():
    item = version()
    if item:
        return item.id
    if session.get("upload"):
        return session["upload"]["stored_filename"].split("_")[0]
    return "synthetic-42-v1"


def current():
    return api()["data"]()[0]


@bp.get("/schema")
def schema():
    study = request.args.get("source") == "study"
    if study:
        df, _, quality = generic_quality(sample_study(), "Synthetic follow-up study")
    else:
        df, _, quality = api()["data"]()
    item = version()
    return answer(
        dict(
            fields=profile(df),
            records=len(df),
            quality=quality,
            name="Synthetic follow-up study" if study else api()["name"](),
            methods=METHODS,
            version="followup-42-v1" if study else identity(),
            software=VERSION,
            charts=KINDS,
            palettes=list(PALETTES),
            roles=sorted(ROLES),
            healthcare=not study and (not item or item.details.get("hospital", False)),
        )
    )


def sample_study():
    """An independent simulated time-to-event dataset for demonstrating study methods."""
    rng = np.random.default_rng(42)
    n = 480
    time = rng.exponential(32, n)
    censor = rng.uniform(6, 60, n)
    return pd.DataFrame(
        dict(
            subject_id=[f"S{i:04d}" for i in range(n)],
            age=rng.integers(21, 86, n),
            group=rng.integers(0, 2, n),
            duration=np.round(np.minimum(time, censor) + 0.01, 3),
            event=(time <= censor).astype(int),
            baseline=rng.normal(50, 9, n).round(3),
            followup=rng.normal(50, 9, n).round(3),
            visits=rng.negative_binomial(2, 0.35, n),
            site=rng.choice(["North", "South", "East", "West"], n),
            latitude=rng.normal(20, 2, n).round(2),
            longitude=rng.normal(78, 2, n).round(2),
        )
    )


@bp.post("/datasets/inspect")
def inspect_file():
    with connection() as db:
        user, project, member = membership(db, write=True)
        if "file" in request.files:
            upload = request.files["file"]
            name = secure_filename(upload.filename or "")
            raw = upload.read()
            df = read_table(name, raw)
        elif request.form.get("table"):
            require(
                member.role == "administrator"
                and request.form["table"] in permitted_sources(user.email),
                "Source administrator access required.",
            )
            df = read_sql_table(request.form["table"])
            name = "table.parquet"
            raw = df.to_parquet(index=False)
        else:
            require(request.form.get("sample") in ("study", "hospital"), "Select a dataset.")
            if request.form["sample"] == "study":
                df = sample_study()
                raw = df.to_csv(index=False).encode()
                name = "synthetic_followup.csv"
            else:
                from analytics.preprocessing import INPUT_FILE

                raw = INPUT_FILE.read_bytes()
                name = "healthcare_data.csv"
                df = read_table(name, raw)
        info = dict(records=len(df), columns=len(df.columns), checksum=hashlib.sha256(raw).hexdigest())
        item = add_file(db, "raw", name, raw, info)
        return answer(dict(id=item.id, name=name, records=len(df), fields=profile(df)), 201)


@bp.get("/datasets/inspect/<rid>")
def inspect_again(rid):
    with connection() as db:
        item = get_item(db, rid, "raw")
        df = read_table(item.name, file_bytes(item))
        return answer(dict(id=rid, name=item.name, records=len(df), fields=profile(df)))


def prepare_version(name, raw, body):
    """Apply the same field roles and normalization to stored and browser-only studies."""
    df, edits = role_map(read_table(name, raw), body.get("mapping", {}))
    full = set(REQUIRED_COLUMNS) <= set(df)
    original_report = None
    require(isinstance(body.get("hospital", False), bool), "Review normalization settings.")
    if full and body.get("hospital"):
        from analytics.preprocessing import preprocess_data

        cleaned, issues, report = preprocess_data(df, name)
        original_report = api()["safe"](report)
        for column in df.columns:
            before, after = df[column], cleaned[column]
            changed = (
                before.astype("string").fillna("").ne(after.astype("string").fillna(""))
            ).sum()
            if str(before.dtype) != str(after.dtype) or changed:
                edits.append(
                    dict(
                        column=column,
                        method="healthcare schema normalization",
                        before=str(before.dtype),
                        after=str(after.dtype),
                        changed=int(changed),
                    )
                )
        df = cleaned
    hospital = full and bool(body.get("hospital"))
    return df, edits, hospital, original_report


def version_preview(df, edits, hospital, original_report):
    return answer(
        dict(
            preview=True,
            changes=edits,
            records=len(df),
            hospital=hospital,
            fields=profile(df),
            quality=original_report,
        )
    )


@bp.post("/datasets/version")
def create_version():
    body = payload()
    with connection() as db:
        membership(db, write=True)
        item = get_item(db, body.get("id"), "raw")
        df, edits, hospital, original_report = prepare_version(item.name, file_bytes(item), body)
        if body.get("approve") is not True:
            return version_preview(df, edits, hospital, original_report)
        v = add_version(
            db,
            item.name,
            df,
            item.id,
            dict(changes=edits, hospital=hospital, source=item.id, original_quality=original_report),
        )
        return answer(dict(id=v.id, changes=edits), 201)


@bp.post("/datasets/clean")
def clean_version():
    body = payload()
    with connection() as db:
        membership(db, write=True)
        base = get_item(db, body.get("id"), "dataset")
        require(
            base.id == session.get("dataset"), "Refresh the current version before applying changes."
        )
        df, edits = transform(active_frame(), body.get("steps", []))
        edits = api()["safe"](edits)
        if body.get("approve") is not True:
            return answer(dict(preview=True, changes=edits, records=len(df)))
        hospital = base.details.get("hospital", False) and not any(
            e["output"] in REQUIRED_COLUMNS for e in edits
        )
        item = add_version(
            db,
            base.name,
            df,
            base.id,
            dict(changes=edits, hospital=hospital, source=base.details["source"]),
        )
        return answer(dict(id=item.id, changes=edits), 201)


@bp.post("/datasets/use")
def activate():
    rid = payload().get("id")
    with connection() as db:
        membership(db)
        if rid:
            get_item(db, rid, "dataset")
        session["dataset"] = rid
        session.pop("upload", None)
        audit(db, "Selected version " + (rid or "demo"))
    return answer({})


@bp.get("/resources/<rid>")
def download(rid):
    with connection() as db:
        item = get_item(db, rid)
        data = file_bytes(item)
        audit(db, "Downloaded " + rid)
        if request.args.get("view") and item.kind in {"workflow", "analysis", "figure", "result"}:
            return answer(dict(item=json.loads(data)))
        name = item.name
        if item.kind == "dataset":
            name = Path(name).stem + ".parquet"
        return send_file(
            io.BytesIO(data),
            download_name=secure_filename(name) or "download",
            mimetype="application/octet-stream",
            as_attachment=True,
        )


@bp.delete("/resources/<rid>")
def remove(rid):
    with connection() as db:
        _, project, _ = membership(db, admin=True)
        item = get_item(db, rid)
        all_items = resources(db, project.id)
        ids = {rid}
        # Remove derived versions and linked reports as one explicit action.
        for row in reversed(all_items):
            if row.parent in ids:
                ids.add(row.id)
        for row in all_items:
            if row.id in ids:
                discard(db, row)
        if session.get("dataset") in ids:
            session.pop("dataset", None)
        audit(db, "Removed " + item.kind + " with dependents")
        return answer(dict(deleted=len(ids)))


def save_json(kind, name, data):
    with connection() as db:
        blob = json.dumps(api()["safe"](data), allow_nan=False, indent=2).encode()
        require(len(blob) < 8_000_000, "The output is too large to save.")
        study = data.get("version") == "followup-42-v1"
        item = add_file(
            db,
            kind,
            secure_filename(name)[:120] + ".json",
            blob,
            dict(version="followup-42-v1" if study else identity(), software=VERSION),
            None if study else session.get("dataset"),
        )
        return item.id


@bp.post("/resources")
def save():
    body = payload()
    kind = body.get("kind")
    require(kind in {"workflow", "analysis", "figure"}, "Choose a configuration type.")
    require(isinstance(body.get("config"), dict), "Provide the settings to save.")
    config = body["config"]
    require(
        config.get("version") in (None, identity(), "followup-42-v1"),
        "Review the dataset version first.",
    )
    return answer(dict(id=save_json(kind, body.get("name") or kind, body["config"])), 201)


def select_rows(df):
    search = request.args.get("search", "").strip()
    if search:
        mask = pd.Series(False, index=df.index)
        for col in df:
            mask |= df[col].astype("string").str.contains(search, case=False, na=False, regex=False)
        df = df[mask]
    criteria = json.loads(request.args.get("filters", "[]"))
    df = cohort(df, criteria)
    order = request.args.get("sort")
    if order:
        require(order in df, "Unknown sort column.")
        df = df.sort_values(order, ascending=request.args.get("direction") != "desc", kind="stable")
    fields = request.args.getlist("field")
    if fields:
        require(len(set(fields)) == len(fields) and set(fields) <= set(df), "Choose existing columns.")
        df = df[fields]
    return df


@bp.get("/explorer")
def explorer():
    require(
        request.args.get("version") in (None, identity()),
        "This version changed. Refresh the dataset before continuing.",
    )
    df = select_rows(current())
    if request.args.get("export") == "csv":
        df = df.copy()
        for col in df.select_dtypes(exclude="number"):
            df[col] = df[col].map(spreadsheet_cell)
        data = df.to_csv(index=False, header=[spreadsheet_cell(v) for v in df]).encode("utf-8-sig")
        return send_file(
            io.BytesIO(data),
            mimetype="text/csv",
            as_attachment=True,
            download_name="filtered_records.csv",
        )
    size = max(1, min(100, request.args.get("per_page", 10, type=int)))
    pages = max(1, (len(df) + size - 1) // size)
    page = min(pages, max(1, request.args.get("page", 1, type=int)))
    return answer(
        dict(
            total_records=len(df),
            total_pages=pages,
            page=page,
            dataset_name=api()["name"](),
            records=df.iloc[(page - 1) * size : page * size].to_dict("records"),
            fields=profile(df),
        )
    )
