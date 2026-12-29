from functools import lru_cache
import os
import re
from secrets import token_hex

from pathlib import Path
from uuid import uuid4
from backend import api as research_api, store, VERSION
from backend.data import generic_quality, potential_id
from analytics.report_generator import (
    build_statistics_csv_zip,
    build_statistics_pdf,
)
from analytics.statistical_analysis import (
    analyze_statistical_research,
    analyze_correlations,
    analyze_group_comparisons,
    apply_multiple_testing_correction,
    describe_distributions,
)
from analytics.research_analysis import analyze_research

import pandas as pd

from flask import Flask, jsonify, request, send_file, send_from_directory, session
from werkzeug.utils import secure_filename

from analytics.preprocessing import INPUT_FILE, REQUIRED_COLUMNS, load_dataset, preprocess_data
from analytics.hospital_analysis import analyze_hospital_utilization
from analytics.patient_analysis import analyze_demographics
from analytics.disease_analysis import analyze_diseases
from analytics.outcomes_analysis import analyze_outcomes
from analytics.custom_report_generator import (
    build_custom_csv_zip,
    build_custom_pdf,
    build_custom_json,
)

# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"
UPLOAD_DIR = PROJECT_ROOT / "uploads"

app = Flask(__name__)

app.config.update(
    SECRET_KEY=token_hex(32),
    SESSION_COOKIE_SAMESITE="Lax",
    ALLOW_UPLOADS=False,
)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB

ALLOWED_EXTENSIONS = {".csv"}


@app.after_request
def response_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; base-uri 'self'; frame-ancestors 'none'; "
        "object-src 'none'; form-action 'self'; img-src 'self' data: blob:; "
        "style-src 'self' 'unsafe-inline'; worker-src 'self' blob:"
    )
    if app.config.get("PRIVATE_HOST"):
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        if not request.path.startswith("/assets/"):
            response.headers["Cache-Control"] = "private, no-store"
        if response.status_code == 200 and request.endpoint in {"accounts.logout", "accounts.close_account"}:
            response.headers["Clear-Site-Data"] = '"cache", "storage"'
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    elif request.path.startswith("/assets/") and response.status_code == 200:
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response


# --------------------------------------------------
# DATASET MANAGEMENT
# --------------------------------------------------


def active_upload():
    # Only the local launcher enables uploads. A new process starts fresh.
    if app.config["ALLOW_UPLOADS"] and not session.get("user"):
        return session.get("upload")


def get_dataset_source():
    if store.version():
        return "browser dataset" if app.config.get("BROWSER_WORKSPACE") else "project dataset"
    if active_upload():
        return "uploaded dataset"

    return "synthetic demonstration dataset"


def get_dataset_name():
    if store.version():
        return store.version().name
    upload = active_upload()
    if upload:
        return upload["name"]

    return "healthcare_data.csv"


@lru_cache(maxsize=1)
def demo_data(modified_ns):
    """Cache only the synthetic CSV. Consumers receive independent frames."""
    return preprocess_data(load_dataset())


def get_analysis_data():
    """Load the approved version, a local upload or the public synthetic dataset."""
    item = store.version()
    if item:
        df = store.active_frame()
        if item.details.get("hospital"):
            _, issues, report = preprocess_data(df.copy(), item.name)
            return df, issues, report
        return generic_quality(df, item.name)

    upload = active_upload()
    if upload:
        return preprocess_data(load_dataset(UPLOAD_DIR / upload["stored_filename"]))
    df, issues, report = demo_data(INPUT_FILE.stat().st_mtime_ns)
    return df.copy(), issues.copy(), report.copy()


def get_dataset_metadata():
    df, issues, report = get_analysis_data()

    uploaded = bool(active_upload() or store.version())

    return {
        "status": "success",
        "source": get_dataset_source(),
        "dataset_name": get_dataset_name(),
        "records": len(df),
        "columns": len(df.columns),
        "column_names": df.columns.tolist(),
        "data_type": "uploaded" if uploaded else "synthetic",
        "uploads_enabled": app.config["ALLOW_UPLOADS"] and not session.get("user"),
        "accounts_enabled": app.config.get("ACCOUNTS_ENABLED", False),
        "signed_in": bool(session.get("user")),
        "healthcare": not store.version() or store.version().details.get("hospital", False),
        "version": session.get("dataset"),
        "software": VERSION,
        "description": (
            "Active workspace dataset."
            if uploaded
            else "Simulated healthcare records for software demonstration."
        ),
        "quality_report": report,
    }


# --------------------------------------------------
# JSON SERIALIZATION
# --------------------------------------------------

make_json_safe = research_api.safe


def api_response(data, status_code=200):
    return jsonify(make_json_safe(data)), status_code


def analytics_error(error):
    app.logger.error("Analytics failed in %s (%s)", request.endpoint, type(error).__name__)

    message = "Analysis failed. Check the dataset and try again."
    return api_response(
        {
            "status": "error",
            "error": message,
            "message": message,
            "source": get_dataset_source(),
        },
        500,
    )


# --------------------------------------------------
# FRONTEND ROUTES
# --------------------------------------------------


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    if path.startswith("api/"):
        return api_response({"status": "error", "message": "Unknown endpoint."}, 404)

    if not FRONTEND_DIST.exists():
        return jsonify({"error": "Frontend build not found. Run npm run build."}), 503

    if app.config.get("PRIVATE_HOST") and (not path or path == "index.html"):
        index = (FRONTEND_DIST / "index.html").read_text(encoding="utf-8")
        return index.replace("<head>", '<head><meta name="ha-private" content="true">', 1)

    requested_file = FRONTEND_DIST / path

    if path and requested_file.is_file():
        return send_from_directory(FRONTEND_DIST, path)
    if path.startswith("assets/"):
        return "", 404

    return send_from_directory(FRONTEND_DIST, "index.html")


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------


@app.route("/api/health")
def health():
    if app.config.get("PRIVATE_HOST"):
        return jsonify({"application": "HealthAnalytics", "status": "running", "version": VERSION})
    return jsonify(
        {
            "application": "HealthAnalytics",
            "status": "running",
            "version": VERSION,
            "dataset_source": get_dataset_source(),
        }
    )


# --------------------------------------------------
# DATASET STATUS
# --------------------------------------------------


@app.route("/api/dataset")
def dataset_status():

    try:
        return api_response(get_dataset_metadata())

    except Exception as error:
        return analytics_error(error)


@app.route("/api/datasets/active")
def active_dataset():

    try:
        return api_response(get_dataset_metadata())

    except Exception as error:
        return analytics_error(error)


# --------------------------------------------------
# CSV DATASET UPLOAD
# --------------------------------------------------


def uploads_allowed():
    return (
        app.config["ALLOW_UPLOADS"]
        and not session.get("user")
        and request.headers.get("Sec-Fetch-Site") != "cross-site"
    )


@app.route("/api/datasets/upload", methods=["POST"])
def upload_dataset():
    if not uploads_allowed():
        return api_response(
            {"status": "error", "message": "Uploads are available only in the local workspace."}, 403
        )

    if "file" not in request.files:
        return api_response(
            {
                "status": "error",
                "message": "No file was provided. Use the form field 'file'.",
            },
            400,
        )

    uploaded_file = request.files["file"]

    if not uploaded_file.filename:
        return api_response(
            {
                "status": "error",
                "message": "Please select a CSV file.",
            },
            400,
        )

    original_name = secure_filename(uploaded_file.filename)

    if not original_name:
        return api_response(
            {
                "status": "error",
                "message": "Invalid filename.",
            },
            400,
        )

    if Path(original_name).suffix.lower() not in ALLOWED_EXTENSIONS:
        return api_response(
            {
                "status": "error",
                "message": "Only CSV files are currently supported.",
            },
            400,
        )

    try:
        # Read the CSV without changing the current active dataset.
        uploaded_df = pd.read_csv(uploaded_file, encoding="utf-8-sig")

        missing_columns = sorted(set(REQUIRED_COLUMNS) - set(uploaded_df.columns))

        if missing_columns:
            return api_response(
                {
                    "status": "error",
                    "message": "The uploaded CSV does not match the required healthcare schema.",
                    "missing_columns": missing_columns,
                    "required_columns": sorted(REQUIRED_COLUMNS),
                },
                400,
            )

        if uploaded_df.empty:
            return api_response(
                {
                    "status": "error",
                    "message": "The uploaded CSV contains no records.",
                },
                400,
            )

        # Validate using the existing preprocessing pipeline.
        cleaned_df, issues_df, quality_report = preprocess_data(uploaded_df)

        # Save the original uploaded data separately.
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

        stored_filename = f"{uuid4().hex}_{original_name}"
        destination = UPLOAD_DIR / stored_filename

        uploaded_df.to_csv(destination, index=False)

        # Switch active dataset only after successful validation and saving.
        session["upload"] = {"stored_filename": stored_filename, "name": original_name}

        return api_response(
            {
                "status": "success",
                "message": "Dataset uploaded and activated successfully.",
                "source": get_dataset_source(),
                "dataset_name": original_name,
                "stored_filename": stored_filename,
                "records": len(cleaned_df),
                "columns": len(cleaned_df.columns),
                "column_names": cleaned_df.columns.tolist(),
                "quality_report": quality_report,
                "total_issues": len(issues_df),
            },
            201,
        )

    except UnicodeDecodeError:
        return api_response(
            {
                "status": "error",
                "message": "Could not decode the CSV. Please save it using UTF-8 encoding.",
            },
            400,
        )

    except pd.errors.EmptyDataError:
        return api_response(
            {
                "status": "error",
                "message": "The uploaded CSV is empty.",
            },
            400,
        )

    except pd.errors.ParserError:
        return api_response(
            {
                "status": "error",
                "message": "Could not parse the CSV. Check the column count and quoting.",
            },
            400,
        )

    except Exception:
        app.logger.exception("Dataset upload failed")

        return api_response(
            {
                "status": "error",
                "message": "Could not process this file. Check the CSV format.",
            },
            500,
        )


# --------------------------------------------------
# RESTORE ORIGINAL DATASET
# --------------------------------------------------


@app.route("/api/datasets/reset", methods=["POST"])
def reset_dataset():
    if not uploads_allowed():
        return api_response({"status": "error", "message": "The demo dataset is read-only."}, 403)

    try:
        # Verify that the original dataset can be loaded first.
        load_dataset()

        session.pop("upload", None)

        return api_response(
            {
                "status": "success",
                "message": "Original demonstration dataset restored.",
                "source": get_dataset_source(),
                "dataset_name": get_dataset_name(),
            }
        )

    except Exception as error:
        return analytics_error(error)


# --------------------------------------------------
# OVERVIEW ANALYTICS
# --------------------------------------------------


@app.route("/api/analytics/overview")
def analytics_overview():

    try:
        df, issues, report = get_analysis_data()

        patients = analyze_demographics(df)
        hospital = analyze_hospital_utilization(df)
        diseases = analyze_diseases(df)
        outcomes = analyze_outcomes(df)

        result = {
            "status": "success",
            "source": get_dataset_source(),
            "total_records": len(df),
            "patient_statistics": patients["age_statistics"],
            "hospital_statistics": hospital["hospital_statistics"],
            "most_common_diagnosis": diseases["most_common_diagnosis"],
            "outcome_rates": outcomes["outcome_rates"],
            "readmission_statistics": outcomes["readmission_distribution"],
            "data_quality": report,
        }

        return api_response(result)

    except Exception as error:
        return analytics_error(error)


# --------------------------------------------------
# HOSPITAL ANALYTICS
# --------------------------------------------------


@app.route("/api/analytics/hospital")
def hospital_analytics():

    try:
        df, issues, report = get_analysis_data()

        results = analyze_hospital_utilization(df)

        return api_response(
            {
                "status": "success",
                "source": get_dataset_source(),
                "data": results,
            }
        )

    except Exception as error:
        return analytics_error(error)


# --------------------------------------------------
# PATIENT ANALYTICS
# --------------------------------------------------


@app.route("/api/analytics/patients")
def patient_analytics():

    try:
        df, issues, report = get_analysis_data()

        results = analyze_demographics(df)

        return api_response(
            {
                "status": "success",
                "source": get_dataset_source(),
                "data": results,
            }
        )

    except Exception as error:
        return analytics_error(error)


# --------------------------------------------------
# DISEASE ANALYTICS
# --------------------------------------------------


@app.route("/api/analytics/diseases")
def disease_analytics():

    try:
        df, issues, report = get_analysis_data()

        results = analyze_diseases(df)

        return api_response(
            {
                "status": "success",
                "source": get_dataset_source(),
                "data": results,
            }
        )

    except Exception as error:
        return analytics_error(error)


# --------------------------------------------------
# PATIENT OUTCOME ANALYTICS
# --------------------------------------------------


@app.route("/api/analytics/outcomes")
def outcome_analytics():

    try:
        df, issues, report = get_analysis_data()

        results = analyze_outcomes(df)

        return api_response(
            {
                "status": "success",
                "source": get_dataset_source(),
                "data": results,
            }
        )

    except Exception as error:
        return analytics_error(error)


# --------------------------------------------------
# RESEARCH INTELLIGENCE ANALYTICS
# --------------------------------------------------


@app.route("/api/analytics/research")
def research_analytics():

    try:
        df, issues, quality_report = get_analysis_data()

        results = analyze_research(df)

        return api_response(
            {
                "status": "success",
                "source": get_dataset_source(),
                "dataset_name": get_dataset_name(),
                "data": results,
            }
        )

    except Exception as error:
        return analytics_error(error)


@app.route("/api/analytics/data-quality")
def data_quality_analytics():

    try:
        df, issues, report = get_analysis_data()

        # ------------------------------------------
        # FILTER PARAMETERS
        # ------------------------------------------

        search = request.args.get("search", "").strip().lower()

        severity = request.args.get("severity", "all").strip().lower()

        page = max(1, request.args.get("page", 1, type=int))

        per_page = min(
            100,
            max(1, request.args.get("per_page", 20, type=int)),
        )

        filtered_issues = issues.copy()

        # ------------------------------------------
        # SEVERITY FILTER
        # ------------------------------------------

        if severity in {"error", "warning"}:
            filtered_issues = filtered_issues[
                filtered_issues["severity"].astype("string").str.lower() == severity
            ]

        # ------------------------------------------
        # SEARCH FILTER
        # ------------------------------------------

        if search:
            search_mask = (
                filtered_issues.astype("string")
                .apply(
                    lambda column: column.str.lower().str.contains(
                        search,
                        na=False,
                        regex=False,
                    )
                )
                .any(axis=1)
            )

            filtered_issues = filtered_issues[search_mask]

        # ------------------------------------------
        # PAGINATION
        # ------------------------------------------

        filtered_total = len(filtered_issues)

        total_pages = max(
            1,
            (filtered_total + per_page - 1) // per_page,
        )

        start = (page - 1) * per_page

        page_issues = filtered_issues.iloc[start : start + per_page]

        return api_response(
            {
                "status": "success",
                "source": get_dataset_source(),
                "report": report,
                "total_issues": report["total_issues"],
                "filtered_issues": filtered_total,
                "pagination": {
                    "page": page,
                    "per_page": per_page,
                    "total_pages": total_pages,
                },
                "filters": {
                    "search": search,
                    "severity": severity,
                },
                "issues": page_issues.to_dict(orient="records"),
                # Keep the original preview for backward compatibility.
                "issues_preview": issues.head(50).to_dict(orient="records"),
            }
        )

    except Exception as error:
        return analytics_error(error)


# --------------------------------------------------
# PAGINATED DATASET RECORDS
# --------------------------------------------------


@app.route("/api/records")
def dataset_records():

    try:
        df, issues, report = get_analysis_data()

        search = request.args.get("search", "").strip().lower()

        if search:
            mask = (
                df.astype("string")
                .apply(
                    lambda column: column.str.lower().str.contains(
                        search,
                        na=False,
                        regex=False,
                    )
                )
                .any(axis=1)
            )

            df = df[mask]

        page = max(1, request.args.get("page", 1, type=int))

        per_page = min(
            100,
            max(1, request.args.get("per_page", 20, type=int)),
        )

        total = len(df)
        start = (page - 1) * per_page

        records = df.iloc[start : start + per_page].to_dict(orient="records")

        return api_response(
            {
                "status": "success",
                "source": get_dataset_source(),
                "total_records": total,
                "dataset_name": get_dataset_name(),
                "total_pages": max(1, (total + per_page - 1) // per_page),
                "page": page,
                "per_page": per_page,
                "records": records,
            }
        )

    except Exception as error:
        return analytics_error(error)


# --------------------------------------------------
# FILE SIZE ERROR
# --------------------------------------------------


@app.errorhandler(413)
def file_too_large(error):

    return api_response(
        {
            "status": "error",
            "error": "File exceeds the maximum upload size of 50 MB.",
            "message": "File exceeds the maximum upload size of 50 MB.",
        },
        413,
    )


# --------------------------------------------------
# CUSTOM STATISTICAL ANALYSIS
# --------------------------------------------------


def get_custom_variables(df):
    """Use the same ordered choices for the dashboard, analysis and exports."""
    numeric_columns = []
    group_columns = []

    for column, dtype in df.dtypes.items():
        name = column.lower()
        if potential_id(name) or "date" in name:
            continue
        if pd.api.types.is_datetime64_any_dtype(dtype):
            continue

        if (
            isinstance(dtype, pd.CategoricalDtype)
            or pd.api.types.is_bool_dtype(dtype)
            or pd.api.types.is_object_dtype(dtype)
            or pd.api.types.is_string_dtype(dtype)
        ):
            group_columns.append(column)
        elif pd.api.types.is_numeric_dtype(dtype):
            numeric_columns.append(column)
            if df[column].nunique(dropna=True) == 2:
                group_columns.append(column)

    return numeric_columns, group_columns


def custom_request_error(message):
    # The analysis form reads "error" and the export controls read "message".
    return api_response(
        {
            "status": "error",
            "error": message,
            "message": message,
        },
        400,
    )


@app.route("/api/analytics/custom-statistics/variables", methods=["GET"])
def custom_statistics_variables():
    try:
        df, _, _ = get_analysis_data()
        numeric_columns, categorical_columns = get_custom_variables(df)

        return api_response(
            {
                "status": "success",
                "dataset_name": get_dataset_name(),
                "records": int(len(df)),
                "project": bool(session.get("project")),
                "version": research_api.datasets.identity(),
                "numeric_variables": numeric_columns,
                "categorical_variables": categorical_columns,
            }
        )

    except Exception as error:
        return analytics_error(error)


def run_custom_analysis(df, numeric_variables, group_variables, confidence):
    correlation_results = None
    group_results = None

    if len(numeric_variables) >= 2:
        correlation_results = analyze_correlations(
            df,
            columns=list(numeric_variables),
            confidence=confidence,
        )

    if group_variables:
        group_results = analyze_group_comparisons(
            df,
            numeric_columns=list(numeric_variables),
            group_columns=list(group_variables),
            confidence=confidence,
        )

    results = {
        "status": "success",
        "dataset_name": get_dataset_name(),
        "records_analysed": int(len(df)),
        "source": get_dataset_source(),
        "distributions": describe_distributions(df, numeric_variables),
        "selected_numeric_variables": list(numeric_variables),
        "selected_group_variables": list(group_variables),
        "confidence_level": confidence,
        "correlation_analysis": correlation_results,
        "group_comparisons": group_results,
        "disclaimer": (
            "Results describe statistical associations and group "
            "differences. They do not establish causation or provide "
            "medical diagnoses. Synthetic demonstration data is not "
            "clinical evidence."
        ),
    }

    return apply_multiple_testing_correction(results)


@lru_cache(maxsize=16)
def demo_analysis(modified_ns, numeric_variables, group_variables, confidence):
    """Reuse the demo calculations when the same selection is exported."""
    df, _, _ = demo_data(modified_ns)
    return run_custom_analysis(df, numeric_variables, group_variables, confidence)


@app.route("/api/analytics/custom-statistics", methods=["POST"])
@app.route(
    "/api/reports/custom-statistics/<export_format>",
    methods=["POST"],
    endpoint="export_custom_statistics",
)
def custom_statistics(export_format=None):
    if export_format not in {None, "pdf", "csv", "json"}:
        return custom_request_error("Unsupported export format.")

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return custom_request_error("Expected a JSON object with analysis settings.")

    try:
        if payload.get("version") not in (None, research_api.datasets.identity()):
            return custom_request_error(
                "The dataset version changed. Reload the variables before running."
            )
        numeric_variables = payload.get("numeric_variables", [])
        group_variables = payload.get("group_variables", [])
        confidence = payload.get("confidence", payload.get("confidence_level", 0.95))

        for label, variables in (
            ("Numerical", numeric_variables),
            ("Grouping", group_variables),
        ):
            if not isinstance(variables, list) or not all(
                isinstance(name, str) and name.strip() for name in variables
            ):
                return custom_request_error(f"{label} variables must be a list of names.")
            if len(variables) != len(set(variables)):
                return custom_request_error(f"Duplicate {label.lower()} variables are not allowed.")

        if len(numeric_variables) > 16 or len(group_variables) > 12:
            return custom_request_error("Choose up to 16 measures and 12 grouping fields.")
        if not numeric_variables:
            return custom_request_error("Select at least one numerical variable.")

        try:
            confidence = float(confidence)
        except (TypeError, ValueError, OverflowError):
            return custom_request_error("Invalid confidence level.")

        if confidence not in (0.90, 0.95, 0.99):
            return custom_request_error("Confidence must be 0.90, 0.95 or 0.99.")

        df, _, _ = get_analysis_data()
        available_numeric, available_groups = get_custom_variables(df)
        if not set(numeric_variables).issubset(available_numeric):
            return custom_request_error("One or more numerical variables are invalid.")

        if not set(group_variables).issubset(available_groups):
            return custom_request_error("One or more grouping variables are invalid.")

        if any(df[name].nunique() > 100 for name in group_variables):
            return custom_request_error("Choose grouping variables with at most 100 levels.")
        # The reusable JSON configuration only needs the validated settings.
        if export_format == "json":
            configuration = {
                "dataset_name": get_dataset_name(),
                "numeric_variables": numeric_variables,
                "group_variables": group_variables,
                "confidence_level": confidence,
            }
            return send_file(
                build_custom_json(configuration),
                mimetype="application/json",
                as_attachment=True,
                download_name="analysis_configuration.json",
            )

        if active_upload() or store.version():
            results = run_custom_analysis(df, numeric_variables, group_variables, confidence)
        else:
            results = demo_analysis(
                INPUT_FILE.stat().st_mtime_ns,
                tuple(numeric_variables),
                tuple(group_variables),
                confidence,
            )

        if session.get("project"):
            research_api.log_action(
                ("Exported " + export_format if export_format else "Ran custom statistics")
                + " on "
                + research_api.datasets.identity()
            )
            if not export_format and payload.get("save") is True:
                research_api.datasets.save_json(
                    "result",
                    "custom-statistics",
                    {
                        "version": research_api.datasets.identity(),
                        "software": VERSION,
                        "settings": dict(
                            application="HealthAnalytics",
                            configuration_version="1.0",
                            numeric_variables=numeric_variables,
                            group_variables=group_variables,
                            confidence=confidence,
                        ),
                        "results": results,
                    },
                )
        if export_format == "pdf":
            return send_file(
                build_custom_pdf(make_json_safe(results)),
                mimetype="application/pdf",
                as_attachment=True,
                download_name="custom_statistics_report.pdf",
            )

        if export_format == "csv":
            return send_file(
                build_custom_csv_zip(make_json_safe(results)),
                mimetype="application/zip",
                as_attachment=True,
                download_name="custom_statistics_results.zip",
            )

        return api_response(results)

    except Exception as error:
        return analytics_error(error)


@lru_cache(maxsize=1)
def demo_statistics(modified_ns):
    df, _, _ = demo_data(modified_ns)
    return analyze_statistical_research(df)


def statistics_and_quality():
    df, issues, report = get_analysis_data()
    if active_upload() or store.version():
        results = analyze_statistical_research(df)
    else:
        results = demo_statistics(INPUT_FILE.stat().st_mtime_ns)
    return results, {
        "total_records": len(df),
        "issues": len(issues),
        "validation_status": report.get("validation_status", "UNKNOWN"),
    }


@app.route("/api/analytics/statistics", methods=["GET"])
def statistical_analytics():
    try:
        results, quality = statistics_and_quality()
        return api_response(
            {
                "status": "success",
                "source": get_dataset_source(),
                "dataset_name": get_dataset_name(),
                "data": results,
                "quality_summary": quality,
            }
        )
    except Exception as error:
        return analytics_error(error)


@app.route("/api/reports/statistics/csv", methods=["GET"])
def export_statistics_csv():
    try:
        results, quality = statistics_and_quality()
        return send_file(
            build_statistics_csv_zip(results, get_dataset_name(), quality),
            mimetype="application/zip",
            as_attachment=True,
            download_name="healthanalytics_statistical_data.zip",
        )
    except Exception as error:
        return analytics_error(error)


@app.route("/api/reports/statistics/pdf", methods=["GET"])
def export_statistics_pdf():
    try:
        results, quality = statistics_and_quality()
        return send_file(
            build_statistics_pdf(results, get_dataset_name(), quality),
            mimetype="application/pdf",
            as_attachment=True,
            download_name="healthanalytics_statistical_report.pdf",
        )
    except Exception as error:
        return analytics_error(error)


# --------------------------------------------------
# APPLICATION STARTUP
# --------------------------------------------------

research_api.register(
    app,
    dict(
        data=get_analysis_data,
        name=get_dataset_name,
        respond=api_response,
        safe=make_json_safe,
        reports={
            "Hospital": analyze_hospital_utilization,
            "Demographics": analyze_demographics,
            "Diseases": analyze_diseases,
            "Outcomes": analyze_outcomes,
            "Research": analyze_research,
            "Statistics": analyze_statistical_research,
        },
    ),
)


def setup_workspace(hosted=False):
    root = os.environ.get("HA_STORAGE", PROJECT_ROOT / "database" / "private")
    if hosted:
        url = os.environ["HA_DATABASE_URL"]
        key = os.environ["HA_SESSION_KEY"]
        host = os.environ["HA_PUBLIC_HOST"].lower()
        data_key = os.environ["HA_DATA_KEY"]
        small = os.environ.get("HA_STORAGE_MODE", "files") == "postgres"
        if os.environ.get("HA_STORAGE_MODE", "files") not in {"files", "postgres"}:
            raise RuntimeError("Unknown storage mode.")
        if (
            not url.startswith("postgresql+psycopg://") or len(key) < 40
            or len(set(key)) < 12 or not data_key or key == data_key
            or not re.fullmatch(r"[a-z0-9][a-z0-9.-]*[a-z0-9]", host)
        ):
            raise RuntimeError("Configure PostgreSQL, a valid HTTPS hostname and distinct private keys.")
        hosts = [host]
        if os.getenv("RAILWAY_SERVICE_ID"):
            hosts.append("healthcheck.railway.app")
        app.config.update(
            SECRET_KEY=key, SESSION_COOKIE_SECURE=True, SESSION_COOKIE_HTTPONLY=True,
            SESSION_COOKIE_NAME="__Host-ha_session", SESSION_COOKIE_SAMESITE="Lax",
            PRIVATE_HOST=host, TRUSTED_HOSTS=hosts, DATABASE_FILES=small, ALLOW_UPLOADS=False,
            FILE_BUDGET=96 * 1024 * 1024, MAX_FORM_PARTS=12,
            MAX_CONTENT_LENGTH=(6 if small else 50) * 1024 * 1024,
        )
        store.configure(app, root, url, data_key)
        from backend.accounts import bootstrap_operator

        with app.app_context():
            bootstrap_operator(os.getenv("HA_OPERATOR_EMAIL"), os.getenv("HA_OPERATOR_CODE"))
    else:
        app.config["TRUSTED_HOSTS"] = ["localhost", "127.0.0.1", "[::1]"]
        store.configure(app, root)


def serve(local=False, hosted=False):
    from waitress import serve as run_server

    if local or hosted:
        setup_workspace(hosted)
    app.config["ALLOW_UPLOADS"] = local
    host = "127.0.0.1" if local else os.getenv("HOST", "127.0.0.1")
    run_server(
        app,
        host=host,
        port=int(os.getenv("PORT", "5000")),
        threads=2 if app.config.get("DATABASE_FILES") else 4,
        max_request_body_size=app.config["MAX_CONTENT_LENGTH"] if local or hosted else 65536,
        expose_tracebacks=False,
    )


if __name__ == "__main__":
    serve(local=True)
