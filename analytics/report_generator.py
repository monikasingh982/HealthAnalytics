
import csv
import io
import json
import zipfile
from datetime import datetime, timezone

from analytics.custom_report_generator import build_custom_pdf, spreadsheet_cell


def flatten_dict(data, prefix=""):
    """Flatten nested dictionaries into CSV-friendly columns."""
    flattened = {}

    if not isinstance(data, dict):
        return {"value": data}

    for key, value in data.items():
        field = f"{prefix}.{key}" if prefix else str(key)

        if isinstance(value, dict):
            flattened.update(flatten_dict(value, field))
        elif isinstance(value, list):
            flattened[field] = json.dumps(value, ensure_ascii=False)
        else:
            flattened[field] = value

    return flattened


def rows_to_csv(rows):
    """Convert dictionaries into CSV bytes."""
    output = io.StringIO()

    if not rows:
        output.write("No data available\n")
        return output.getvalue().encode("utf-8-sig")

    flattened_rows = [flatten_dict(row) for row in rows]

    headers = list(dict.fromkeys(
        key for row in flattened_rows for key in row
    ))

    writer = csv.DictWriter(output, fieldnames=headers)
    writer.writeheader()
    writer.writerows({k: spreadsheet_cell(v) for k, v in row.items()} for row in flattened_rows)

    return output.getvalue().encode("utf-8-sig")


def build_statistics_csv_zip(results, dataset_name, quality_summary):
    """Create a ZIP containing separate statistical CSV reports."""
    correlation_data = results.get("correlation_analysis", {})
    group_data = results.get("group_comparisons", {})

    correlations = correlation_data.get("correlations", [])
    comparisons = group_data.get("comparisons", [])

    post_hoc_rows = []

    for comparison in comparisons:
        analysis = comparison.get("analysis") or {}

        for item in analysis.get("post_hoc", []):
            post_hoc_rows.append({
                "group_variable": comparison.get("group_variable"),
                "numeric_variable": comparison.get("numeric_variable"),
                "group_1": item.get("group_1"),
                "group_2": item.get("group_2"),
                "mean_difference": item.get("mean_difference"),
                "welch_t_p_value": item.get("welch_t_p_value"),
                "welch_t_holm_p_value": item.get("welch_t_holm_p_value"),
                "mann_whitney_p_value": item.get("mann_whitney_p_value"),
                "mann_whitney_holm_p_value": item.get(
                    "mann_whitney_holm_p_value"
                ),
            })

    metadata = [{
        "dataset_name": dataset_name,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_records": results.get("dataset_records"),
        "quality_summary": json.dumps(
            quality_summary, ensure_ascii=False
        ),
        "analysis_status": results.get("status"),
        "disclaimer": results.get("disclaimer"),
    }]

    files = {
        "dataset_metadata.csv": metadata,
        "correlations.csv": correlations,
        "group_comparisons.csv": comparisons,
        "post_hoc_comparisons.csv": post_hoc_rows,
    }

    output = io.BytesIO()

    with zipfile.ZipFile(
        output, mode="w", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        for filename, rows in files.items():
            archive.writestr(filename, rows_to_csv(rows))

    output.seek(0)
    return output


def build_statistics_pdf(results, dataset_name, quality_summary):
    return build_custom_pdf({
        **results,
        "dataset_name": dataset_name,
        "records_analysed": results["dataset_records"],
        "confidence_level": results["correlation_analysis"]["confidence_level"],
        "quality_summary": quality_summary,
    })
