
import csv
import io
import json
import zipfile
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    CondPageBreak,
    LongTable,
    TableStyle,
)


def flatten_dict(data, parent="", separator="."):
    result = {}

    for key, value in data.items():
        name = f"{parent}{separator}{key}" if parent else key

        if isinstance(value, dict):
            result.update(flatten_dict(value, name))
        elif isinstance(value, list):
            result[name] = json.dumps(value, default=str)
        else:
            result[name] = value

    return result


def spreadsheet_cell(value):
    # Keep CSV text supplied by local users from being evaluated as formulas.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def rows_to_csv(rows):
    if not rows:
        return ""

    rows = [flatten_dict(row) for row in rows]

    fields = list(dict.fromkeys(
        key for row in rows for key in row
    ))

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    writer.writerows({k: spreadsheet_cell(v) for k, v in row.items()} for row in rows)

    return output.getvalue()


def extract_results(results):
    correlation = results.get("correlation_analysis") or {}
    groups = results.get("group_comparisons") or {}

    correlations = correlation.get(
        "correlations",
        correlation.get("pairs", correlation.get("results", []))
    )

    comparisons = groups.get("comparisons", [])

    tests = []
    descriptions = [
        {"numeric_variable": name, "group_variable": "", "name": "Overall", **stats}
        for name, stats in results.get("distributions", {}).items()
    ]
    post_hoc = []

    for item in comparisons:
        analysis = item.get("analysis") or {}

        context = {
            "numeric_variable": item.get("numeric_variable"),
            "group_variable": item.get("group_variable"),
        }

        if not analysis:
            tests.append({**context, "status": item.get("status"), "message": item.get("message")})

        for name, test in analysis.get("tests", {}).items():
            if isinstance(test, dict):
                tests.append({
                    **context,
                    "test": name,
                    "status": item.get("status"),
                    "mean_difference_ci": analysis.get("mean_difference_ci"),
                    "mean_difference": analysis.get("mean_difference"),
                    "comparison_order": analysis.get("comparison_order"),
                    **test,
                    **analysis.get("effect_sizes", {}),
                })

        for group in analysis.get("groups", []):
            summary = {k: v for k, v in group.items() if k not in {"density", "counts", "edges"}}
            descriptions.append({**context, **summary})

        for comparison in analysis.get("post_hoc", []):
            post_hoc.append({**context, **comparison})

    return {
        "correlations": correlations,
        "group_comparisons": tests,
        "descriptive_statistics": descriptions,
        "post_hoc_comparisons": post_hoc,
    }


def build_custom_csv_zip(results):
    buffer = io.BytesIO()
    tables = extract_results(results)

    metadata = {
        key: value
        for key, value in results.items()
        if key not in {
            "distributions",
            "correlation_analysis",
            "group_comparisons",
        }
    }

    with zipfile.ZipFile(
        buffer, "w", zipfile.ZIP_DEFLATED
    ) as archive:

        archive.writestr(
            "dataset_metadata.csv",
            rows_to_csv([metadata])
        )

        for name, rows in tables.items():
            archive.writestr(
                f"{name}.csv",
                rows_to_csv(rows)
            )

        archive.writestr(
            "complete_results.json",
            json.dumps(results, indent=2, default=str)
        )

    buffer.seek(0)
    return buffer


def build_custom_json(results):
    configuration = {
        "application": "HealthAnalytics",
        "configuration_version": "1.0",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset_name": results.get("dataset_name"),
        "numeric_variables": results.get(
            "numeric_variables", []
        ),
        "group_variables": results.get(
            "group_variables", []
        ),
        "confidence": results.get(
            "confidence_level", 0.95
        ),
    }

    return io.BytesIO(
        json.dumps(configuration, indent=2).encode("utf-8")
    )


def build_custom_pdf(results):
    """Render both analysis routes from the same engine fields and units."""
    buffer = io.BytesIO()
    custom = "selected_numeric_variables" in results
    title = "Custom Statistical Research Report" if custom else "Statistical Research Report"
    document = SimpleDocTemplate(
        buffer, pagesize=landscape(A4), leftMargin=34, rightMargin=34,
        topMargin=38, bottomMargin=40, title=title, author="HealthAnalytics",
    )
    styles = getSampleStyleSheet()
    ink = colors.HexColor("#202538")
    orange = colors.HexColor("#C8451C")
    styles["Heading1"].textColor = ink
    styles["BodyText"].fontSize = 9
    styles["BodyText"].leading = 11
    styles["BodyText"].spaceBefore = 4
    styles["Heading2"].textColor = orange
    cell = styles["BodyText"].clone("Cell", fontSize=8, leading=10, textColor=ink, spaceBefore=0)
    header = cell.clone("Column", fontName="Helvetica-Bold", textColor=colors.white)
    story = []

    def fmt(value):
        if value is None:
            return "-"
        if isinstance(value, float):
            return f"{value:.5g}"
        if isinstance(value, (list, tuple)):
            return " to ".join(map(fmt, value))
        return str(value).replace("_", " ")

    def paragraph(value, style="BodyText"):
        story.append(Paragraph(escape(str(value)), styles[style]))

    def table(title, labels, rows, widths):
        if not rows:
            return
        story.append(CondPageBreak(95))
        paragraph(title, "Heading2")
        data = [[Paragraph(escape(label), header) for label in labels]]
        data.extend([Paragraph(escape(fmt(value)), cell) for value in row] for row in rows)
        grid = LongTable(data, repeatRows=1, colWidths=[
            (document.width - 12) * w / sum(widths) for w in widths
        ])
        grid.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), ink),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F0F3F6")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(grid)

    def page(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(ink)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(40, doc.pagesize[1] - 26, "HEALTHANALYTICS    /    RESEARCH")
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(doc.pagesize[0] - 40, doc.pagesize[1] - 26, results["dataset_name"][:80])
        canvas.drawString(40, 22, "Exploratory analysis only. Synthetic records provide no clinical evidence.")
        canvas.drawRightString(doc.pagesize[0] - 40, 22, f"Page {doc.page}")
        canvas.restoreState()

    conf = f'{results["confidence_level"]:.0%}'
    paragraph(title, "Heading1")
    paragraph(f'{results["dataset_name"]}   |   {results["records_analysed"]:,} records analysed   |   '
              f'{conf} confidence   |   {datetime.now(timezone.utc):%d %b %Y, %H:%M UTC}')
    if custom:
        paragraph("Measurements include " + ", ".join(map(fmt, results["selected_numeric_variables"])) + ".")
        if results["selected_group_variables"]:
            paragraph("Grouped by " + ", ".join(map(fmt, results["selected_group_variables"])) + ".")
    if "quality_summary" in results:
        quality = results["quality_summary"]
        paragraph(f'Validation {quality["validation_status"]}   |   {quality["issues"]} data quality issues')
    tables = extract_results(results)
    fields = ["sample_size", "mean", "standard_deviation", "minimum", "q1", "median", "q3", "maximum"]
    table("Measurement summary", ["Variable", "N", "Mean", "SD", "Min", "Q1", "Median", "Q3", "Max"],
          [[name] + [stats.get(k) for k in fields] for name, stats in results.get("distributions", {}).items()],
          [2, 1, 1, 1, 1, 1, 1, 1, 1])
    table("Correlations", ["Variable A", "Variable B", "N", "Pearson r", f"{conf} CI", "Raw p", "FDR p",
                           "Spearman rho", "Raw p", "FDR p"],
          [[row.get(k) for k in ("variable_1", "variable_2", "sample_size", "pearson", "pearson_ci",
                                 "pearson_p_value", "pearson_fdr_p_value", "spearman",
                                 "spearman_p_value", "spearman_fdr_p_value")] for row in tables["correlations"]],
          [1.4, 1.4, .6, .9, 2, 1, 1, 1.1, 1, 1])
    paragraph("Methods and interpretation", "Heading2")
    paragraph("Summaries use available observations. SD is the sample standard deviation. Q1 and Q3 are quartiles.")
    if tables["correlations"]:
        paragraph("Pearson measures linear association and Spearman measures rank association. "
                  "Pearson intervals use Fisher's transformation on complete pairs.")
    if tables["group_comparisons"]:
        paragraph("Two groups use Welch and Mann-Whitney tests. Larger comparisons use ANOVA, Kruskal-Wallis "
                  "and Levene tests. Pairwise p-values use Holm adjustment within each comparison.")
    if tables["correlations"] or tables["group_comparisons"]:
        paragraph("FDR p-values use the Benjamini-Hochberg adjustment within each test family.")
    paragraph(results["disclaimer"])

    comparisons = (results.get("group_comparisons") or {}).get("comparisons", [])
    if comparisons:
        table("Group comparisons", ["Grouping", "Measurement", "Test", "Statistic", "Raw p", "FDR p", "Status"],
              [[r["group_variable"], r["numeric_variable"], r.get("test"), r.get("statistic"),
                r.get("p_value"), r.get("fdr_p_value"), r.get("message") or r["status"]]
               for r in tables["group_comparisons"]], [1.4, 1.5, 1.9, 1, 1, 1, 1.6])
        effects = []
        for item in comparisons:
            a = item.get("analysis") or {}
            e = a.get("effect_sizes") or {}
            if e:
                effects.append([item["group_variable"], item["numeric_variable"], a.get("comparison_order"),
                                a.get("mean_difference"), a.get("mean_difference_ci"), e.get("cohens_d"),
                                e.get("rank_biserial_correlation"), e.get("eta_squared"), e.get("epsilon_squared")])
        table("Effect sizes and differences", ["Grouping", "Measurement", "Order", "Mean diff.", f"{conf} CI",
                                               "Cohen d", "Rank biserial", "Eta squared", "Epsilon squared"],
              effects, [1.3, 1.3, 1.5, 1, 1.8, .9, .9, .9, .9])
        table("Group summaries", ["Grouping", "Measurement", "Group", "N", "Mean", "SD", "Min", "Q1", "Median", "Q3", "Max"],
              [[r["group_variable"], r["numeric_variable"], r["name"]] + [r.get(k) for k in fields]
               for r in tables["descriptive_statistics"] if r.get("group_variable")],
              [1.5, 1.5, 1.6, .7, 1, 1, 1, 1, 1, 1, 1])
        table("Pairwise tests", ["Grouping", "Measurement", "First", "Second", "Mean diff.", "Welch p",
                                 "Holm p", "Mann-Whitney p", "Holm p"],
              [[r.get(k) for k in ("group_variable", "numeric_variable", "group_1", "group_2", "mean_difference",
                                   "welch_t_p_value", "welch_t_holm_p_value", "mann_whitney_p_value",
                                   "mann_whitney_holm_p_value")] for r in tables["post_hoc_comparisons"]],
              [1.5, 1.5, 1.5, 1.5, 1.1, 1, 1, 1.2, 1])
    document.build(story, onFirstPage=page, onLaterPages=page)
    buffer.seek(0)
    return buffer
