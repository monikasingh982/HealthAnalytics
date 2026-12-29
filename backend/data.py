"""Typed dataset import, non-destructive transformations and cohort operations."""

import io
import csv
import json
import os
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import MetaData, Table, create_engine, inspect, select

from analytics.preprocessing import REQUIRED_COLUMNS

MAX_ROWS = 200_000
MAX_COLS = 160
SENSITIVE = re.compile(
    r"(?:^|[_ -])(id|name|ssn|mrn|email|phone|address|dob|postcode|passport|identifier|mobile|patient|subject|uid)(?:$|[_ -])",
    re.I,
)
ROLES = set(REQUIRED_COLUMNS) | {
    "duration",
    "event",
    "latitude",
    "longitude",
    "numeric",
    "category",
    "date",
    "identifier",
    "ignore",
}


class Invalid(ValueError):
    pass


def require(test, message):
    if not test:
        raise Invalid(message)


def pilot():
    from flask import current_app, has_app_context
    return has_app_context() and (
        current_app.config.get("DATABASE_FILES", False)
        or current_app.config.get("BROWSER_WORKSPACE", False)
    )


def validate_frame(df):
    if pilot():
        require(len(df) <= 20000 and len(df.columns) <= 60 and df.size <= 600000,
                "Limit is 20,000 rows, 60 fields and 600,000 cells.")
        require(df.memory_usage(deep=True).sum() <= 16000000, "Use a smaller dataset for this workspace.")
    require(
        0 < len(df) <= MAX_ROWS and 0 < len(df.columns) <= MAX_COLS,
        f"Provide 1 to {MAX_ROWS:,} rows and 1 to {MAX_COLS} columns.",
    )
    df.columns = [str(c).strip() for c in df.columns]
    require(
        df.columns.is_unique and all(c and len(c) <= 100 and not c.startswith("__") for c in df),
        "Column names must be unique, nonempty and at most 100 characters.",
    )
    require(
        df.memory_usage(deep=True).sum() <= 120_000_000, "Reduce the dataset size for this workspace."
    )
    return df.reset_index(drop=True)


def read_table(name, raw):
    try:
        return _read_table(name, raw)
    except (csv.Error, UnicodeDecodeError) as exc:
        raise Invalid("Check the column separators and quotation marks. Save text files as UTF-8.") from exc
    except zipfile.BadZipFile as exc:
        raise Invalid("Choose a valid Excel workbook saved in .xlsx format.") from exc


def _read_table(name, raw):
    limited = pilot()
    maximum = 20000 if limited else MAX_ROWS
    columns = 60 if limited else MAX_COLS
    expanded = 12000000 if limited else 100000000
    if limited:
        require(len(raw) <= 5 * 1024 * 1024, "Choose a file up to 5 MiB.")
    suffix = Path(name).suffix.lower()
    source = io.BytesIO(raw)
    if suffix in (".csv", ".tsv"):
        require(b"\x00" not in raw, "Use a UTF-8 text file without null characters.")
        delimiter = "\t" if suffix == ".tsv" else ","
        header = next(
            csv.reader(
                io.StringIO(raw[:1_000_000].decode("utf-8-sig", errors="replace")),
                delimiter=delimiter,
            ),
            [],
        )
        names = [field.strip() for field in header]
        require(
            names and len(names) <= columns and all(names) and len(names) == len(set(names)),
            "Supply unique, nonempty column headers.",
        )
        chunks, rows = [], 0
        if limited:
            # Reject inconsistent records before pandas can infer an index and shift values.
            reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""),
                                delimiter=delimiter, strict=True)
            next(reader, None)
            for row in reader:
                if not row:
                    continue
                require(len(row) == len(names),
                        f"Row ending at line {reader.line_num} has a different number of fields than the header.")
                rows += 1
                require(rows <= maximum and rows * len(names) <= 600000,
                        "Reduce the number of rows or fields for this workspace.")
            rows = 0
        for chunk in pd.read_csv(
            source, sep=delimiter, encoding="utf-8-sig", chunksize=10000
        ):
            rows += len(chunk)
            require(
                rows <= maximum and len(chunk.columns) <= columns,
                "Dataset exceeds the row or column limit.",
            )
            chunks.append(chunk)
        return validate_frame(pd.concat(chunks, ignore_index=True))
    if suffix == ".json":
        parsed = json.loads(raw)
        if isinstance(parsed, dict) and parsed.get("resourceType") == "Bundle":
            parsed = [entry["resource"] for entry in parsed.get("entry", []) if "resource" in entry]
        if isinstance(parsed, dict) and parsed.get("resourceType"):
            parsed = [parsed]
        require(
            isinstance(parsed, list) and all(isinstance(r, dict) for r in parsed),
            "Expected an array of records or FHIR resources.",
        )
        require(len(parsed) <= maximum, "Reduce the number of records.")
        if limited:
            # Collect normalized keys before building a dense rectangular DataFrame.
            keys = set()
            for record in parsed:
                keys.update(pd.json_normalize([record], sep=".").columns)
                require(len(keys) <= columns and len(keys) * len(parsed) <= 600000,
                        "Reduce the number of fields or records.")
        df = pd.json_normalize(parsed, sep=".")
        for col in df.select_dtypes(include=["object", "str"]):
            df[col] = df[col].map(
                lambda item: json.dumps(item) if isinstance(item, (dict, list)) else item
            )
        return validate_frame(df)
    if suffix == ".xlsx":
        with zipfile.ZipFile(source) as book:
            require(
                len(book.infolist()) <= 2048 and sum(file.file_size for file in book.infolist()) <= expanded,
                "The expanded workbook exceeds this workspace's limits.",
            )
        source.seek(0)
        if limited:
            from openpyxl import load_workbook
            workbook = load_workbook(source, read_only=True, data_only=True, keep_links=False)
            try:
                sheet = workbook.worksheets[0]
                sheet.reset_dimensions()
                rows = []
                for row in sheet.values:
                    require(len(row) <= columns and len(rows) <= maximum,
                            "Reduce the number of workbook rows or columns.")
                    rows.append(row)
                require(len(rows) > 1 and all(v is not None for v in rows[0]), "Supply a header and data rows.")
                require(all(len(row) <= len(rows[0]) for row in rows[1:]), "Give every data column a header.")
                require((len(rows)-1) * len(rows[0]) <= 600000, "Reduce the number of rows or fields.")
                return validate_frame(pd.DataFrame(rows[1:], columns=rows[0]))
            finally:
                workbook.close()
        return validate_frame(pd.read_excel(source, engine="openpyxl", nrows=MAX_ROWS + 1))
    if suffix == ".parquet":
        import pyarrow.parquet as pq

        table = pq.ParquetFile(source)
        meta = table.metadata
        require(
            meta.num_rows <= maximum
            and meta.num_columns <= columns
            and sum(meta.row_group(i).total_byte_size for i in range(meta.num_row_groups))
            <= expanded,
            "Reduce the size of this Parquet file.",
        )
        return validate_frame(table.read(use_threads=False).to_pandas())
    raise Invalid("Choose a CSV, TSV, Excel (.xlsx), JSON or Parquet dataset.")


def sql_sources():
    if not os.getenv("HA_SOURCE_DATABASE"):
        return []
    return [t for t in os.getenv("HA_SOURCE_TABLES", "").split(",") if re.fullmatch(r"\w+", t)]


def permitted_sources(email):
    allowed = {a.strip().lower() for a in os.getenv("HA_SOURCE_ADMINS", "").split(",") if a.strip()}
    return sql_sources() if email.lower() in allowed else []


def read_sql_table(name):
    require(name in sql_sources(), "Choose a table allowed by the database administrator.")
    engine = create_engine(os.environ["HA_SOURCE_DATABASE"])
    try:
        with engine.connect() as connection:
            require(name in inspect(connection).get_table_names(), "Source table unavailable.")
            table = Table(name, MetaData(), autoload_with=connection)
            return validate_frame(pd.read_sql(select(table).limit(MAX_ROWS + 1), connection))
    finally:
        engine.dispose()


def potential_id(name):
    return bool(SENSITIVE.search(name.replace(".", "_")) or name.lower().endswith("_id"))


def role_map(df, mapping):
    require(isinstance(mapping, dict), "Specify a column mapping.")
    df = df.copy()
    names, edits = {}, []
    for col, role in mapping.items():
        require(col in df and isinstance(role, str) and role in ROLES, "Invalid column mapping.")
        if role == "ignore":
            df.drop(columns=col, inplace=True)
        elif role in {"numeric", "date", "category"}:
            if role == "numeric":
                df[col] = pd.to_numeric(df[col], errors="raise")
            elif role == "date":
                df[col] = pd.to_datetime(df[col], errors="raise", format="mixed")
            else:
                df[col] = df[col].astype("string")
        elif role == "identifier":
            names[col] = col + "_id"
        else:
            names[col] = role
        edits.append({"column": col, "role": role})
    return validate_frame(df.rename(columns=names)), edits


def profile(df):
    fields = []
    for name, col in df.items():
        numeric = pd.api.types.is_numeric_dtype(col) and not pd.api.types.is_bool_dtype(col)
        date = pd.api.types.is_datetime64_any_dtype(col)
        unique = col.nunique()
        text = col.dropna().astype("string")
        sensitive = potential_id(name) or bool(
            text.head(250).str.contains(r"(?:\S+@\S+\.\S+|\b\d{3}-\d{2}-\d{4}\b)", regex=True).any()
        )
        kind = "date" if date else "numeric" if numeric else "category"
        item = dict(
            name=name,
            dtype=str(col.dtype),
            kind=kind,
            missing=int(col.isna().sum()),
            distinct=int(unique),
            sensitive=sensitive,
            outliers=0,
            variants=0,
            units=[],
        )
        if numeric:
            v = col.replace([np.inf, -np.inf], np.nan).dropna().astype(float)
            if len(v):
                a, b = v.quantile([0.25, 0.75])
                spread = b - a
                item.update(
                    mean=v.mean(),
                    median=v.median(),
                    minimum=v.min(),
                    maximum=v.max(),
                    sd=v.std(),
                    iqr=spread,
                    variance=v.var(),
                    outliers=int(((v < a - 1.5 * spread) | (v > b + 1.5 * spread)).sum())
                    if spread and unique > 2
                    else 0,
                )
        elif not date and len(text):
            item["variants"] = int(unique - text.str.strip().str.lower().nunique())
            units = text.head(3000).str.extract(r"^\s*[-+]?[\d.]+\s*([a-zA-Z%/]+)$", expand=False)
            item["units"] = units.dropna().unique()[:8].tolist()
        if not sensitive and unique <= 50 and not date:
            item["values"] = sorted(text.unique().tolist())
        fields.append(item)
    return fields


def generic_quality(df, name):
    issues = []
    counts = {}

    def add(mask, column, issue):
        positions = df.index[mask.fillna(False)]
        if len(positions):
            counts[issue] = counts.get(issue, 0) + len(positions)
        # Bound detail memory without dropping records or changing the totals.
        for i in positions[: max(0, 100_000 - len(issues))]:
            issues.append((i, None, column, issue, "warning"))

    dates = {}
    for col in df:
        if col.lower().endswith("date"):
            dates[col] = pd.to_datetime(df[col], format="mixed", errors="coerce", utc=True)
            add(df[col].notna() & dates[col].isna(), col, "Invalid date")
        if col in (
            "age",
            "length_of_stay",
            "treatment_cost",
            "readmitted",
            "duration",
            "event",
            "latitude",
            "longitude",
        ):
            num = pd.to_numeric(df[col], errors="coerce")
            add(df[col].notna() & num.isna(), col, "Expected a numeric value")
            if col in ("readmitted", "event"):
                add(num.notna() & ~num.isin([0, 1]), col, "Expected binary coding")
            elif col in ("latitude", "longitude"):
                add(num.abs() > (90 if col == "latitude" else 180), col, "Invalid coordinate")
            else:
                add((num < 0) | ((num > 120) if col == "age" else False), col, "Check range")
        add(df[col].isna(), col, "Missing value")
        if potential_id(col):
            add(df[col].notna() & df[col].duplicated(keep=False), col, "Repeated identifier")
    if "admission_date" in dates and "discharge_date" in dates:
        add(
            dates["admission_date"] > dates["discharge_date"],
            "discharge_date",
            "Discharge before admission",
        )
    add(df.duplicated(keep=False), "row", "Duplicate record")
    frame = pd.DataFrame(issues, columns=["row_index", "patient_id", "column", "issue", "severity"])
    return (
        df,
        frame,
        dict(
            total_records=len(df),
            total_columns=len(df.columns),
            dataset_name=name,
            total_issues=sum(counts.values()),
            issue_breakdown=counts,
            detail_rows=len(issues),
            errors=0,
            warnings=sum(counts.values()),
            total_missing_values=int(df.isna().sum().sum()),
            duplicate_complete_rows=int(df.duplicated().sum()),
            missing_values=df.isna().sum().to_dict(),
            validation_status="PASS_WITH_WARNINGS" if issues else "PASS",
        ),
    )


def cohort(df, criteria):
    require(isinstance(criteria, list) and len(criteria) <= 20, "Use up to 20 criteria.")
    for rule in criteria:
        require(isinstance(rule, dict) and rule.get("column") in df, "Choose a valid filter column.")
        col = df[rule["column"]]
        op, value = rule.get("op"), str(rule.get("value", "")).strip()
        if op == "missing":
            keep = col.isna()
        elif op == "present":
            keep = col.notna()
        elif op in {"gt", "gte", "lt", "lte"}:
            if pd.api.types.is_datetime64_any_dtype(col):
                data, target = col, pd.Timestamp(value)
            else:
                data, target = pd.to_numeric(col, errors="coerce"), float(value)
            keep = getattr(data, {"gte": "ge", "lte": "le"}.get(op, op))(target)
        elif op in ("eq", "ne", "contains"):
            if pd.api.types.is_numeric_dtype(col) and op != "contains":
                keep = col.eq(float(value))
            else:
                text = col.astype("string").str.strip().str.casefold()
                keep = (
                    text.str.contains(value.casefold(), regex=False)
                    if op == "contains"
                    else text.eq(value.casefold())
                )
            if op == "ne":
                keep = ~keep & col.notna()
        else:
            raise Invalid("Unknown cohort operator.")
        df = df[keep.fillna(False)]
    return df.copy()


def transform(df, steps):
    require(isinstance(steps, list) and 1 <= len(steps) <= 30, "Choose a transformation.")
    df = df.copy()
    changes = []
    for step in steps:
        name, method = step.get("column"), step.get("method")
        require(name in df, "Choose an existing field.")
        before = df[name].copy()
        dest = step.get("output", "").strip() or name
        require(dest == name or dest not in df, "Choose a new output name.")
        parameters = {}
        if method == "mask":
            after = before.where(before.isna(), None).astype("string")
            after = after.where(before.isna(), "[redacted]")
        elif method == "trim":
            after = before.astype("string").str.strip().str.casefold()
        elif method == "encode":
            codes, labels = pd.factorize(before, sort=True)
            after = pd.Series(codes, index=df.index).replace(-1, np.nan)
            parameters["levels"] = list(map(str, labels))
        elif method == "mode":
            common = before.mode()
            require(not common.empty, "No observed mode.")
            parameters["fill"] = str(common.iloc[0])
            after = before.fillna(common.iloc[0])
        else:
            x = pd.to_numeric(before, errors="raise").astype(float)
            require(x.notna().any(), "This column has no numeric values.")
            if method in ("mean", "median"):
                fill = getattr(x, method)()
                after = x.fillna(fill)
                parameters["fill"] = float(fill)
            elif method in ("standardize", "normalize"):
                origin, width = (
                    (x.mean(), x.std()) if method == "standardize" else (x.min(), x.max() - x.min())
                )
                require(width > 0, "A nonconstant column is required.")
                after = (x - origin) / width
                parameters = {"offset": float(origin), "scale": float(width)}
            elif method == "clip":
                a, b = x.quantile([0.25, 0.75])
                bounds = [a - 1.5 * (b - a), b + 1.5 * (b - a)]
                after = x.clip(*bounds)
                parameters["bounds"] = list(map(float, bounds))
            elif method == "scale":
                factor = float(step["factor"])
                require(np.isfinite(factor) and factor != 0, "Enter a non-zero conversion factor.")
                after = x * factor
                parameters["factor"] = factor
            elif method in ("difference", "ratio", "sum"):
                require(
                    dest != name and step.get("other") in df,
                    "Choose another field and a new feature name.",
                )
                y = pd.to_numeric(df[step["other"]], errors="raise")
                after = {"difference": x - y, "ratio": x / y.replace(0, np.nan), "sum": x + y}[method]
                parameters["other"] = step["other"]
            else:
                raise Invalid("Unknown cleaning method.")
        df[dest] = after
        unchanged = before.eq(after).fillna(False) | (before.isna() & after.isna())
        changes.append(
            dict(
                column=name,
                method=method,
                output=dest,
                changed=int((~unchanged).sum()),
                missing_before=int(before.isna().sum()),
                missing_after=int(after.isna().sum()),
                parameters=parameters,
            )
        )
    return validate_frame(df), changes
