"""Render reviewed numerical output without interpreting or inventing study conclusions."""

import base64
import csv
from html import escape
from io import BytesIO, StringIO
import json

from analytics.custom_report_generator import spreadsheet_cell
from .data import require


FORMATS = {
    "json": "application/json",
    "html": "text/html",
    "csv": "text/csv",
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def lines(data, key=""):
    if isinstance(data, dict):
        for name, value in data.items():
            if name == "figure" and isinstance(value, str):
                continue
            path = f"{key} / {name}" if key else name
            yield from lines(value, path)
    elif isinstance(data, list):
        if all(not isinstance(v, (dict, list)) for v in data):
            for i in range(0, len(data), 24):
                yield key, ", ".join(str(v) for v in data[i : i + 24])
        else:
            for i, v in enumerate(data):
                yield from lines(v, key + f" [{i + 1}]")
    else:
        yield key, ("Unavailable" if data is None else str(data))


def render(data, fmt):
    require(fmt in FORMATS, "Choose a supported report format.")
    title = data["title"]
    if fmt == "json":
        return json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False).encode()
    from itertools import islice

    rows = list(islice(lines(data), 12001))
    require(len(rows) <= 12000, "Select a smaller cohort or use the full JSON export.")
    image = data.get("results", {}).get("figure")
    if not isinstance(image, str):
        image = None
    output = BytesIO()
    if fmt == "csv":
        text = StringIO()
        writer = csv.writer(text)
        writer.writerow(["Field", "Value"])
        writer.writerows([spreadsheet_cell(k), spreadsheet_cell(v)] for k, v in rows)
        return text.getvalue().encode("utf-8-sig")
    if fmt == "html":
        figure = (
            f'<img width="780" alt="Research figure" src="data:image/png;base64,{image}">'
            if image
            else ""
        )
        content = "".join(f"<tr><th>{escape(k)}</th><td>{escape(v)}</td></tr>" for k, v in rows)
        return (
            f'<!doctype html><meta charset="utf-8"><title>{escape(title)}</title>'
            "<style>body{font:14px system-ui;max-width:980px;margin:4em auto;color:#272138}"
            "td,th{padding:9px;border-bottom:1px solid #ddd;text-align:left;overflow-wrap:anywhere}"
            "table{table-layout:fixed;width:100%}img{max-width:100%}</style>"
            f"<h1>{escape(title)}</h1>{figure}<table>{content}</table>"
        ).encode()
    if fmt == "xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment

        wb = Workbook()
        sheet = wb.active
        sheet.title = "Analysis"
        sheet.column_dimensions["A"].width = 55
        sheet.column_dimensions["B"].width = 75
        sheet.freeze_panes = "A2"
        sheet.append(["HealthAnalytics", title])
        for cell in sheet[1]:
            cell.font = Font(color="FFFFFF", bold=True)
            cell.fill = PatternFill("solid", fgColor="351C3D")
        for key, value in rows:
            sheet.append([spreadsheet_cell(key), spreadsheet_cell(value)])
        for row in sheet:
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
        if image:
            from openpyxl.drawing.image import Image

            wb.create_sheet("Figure").add_image(Image(BytesIO(base64.b64decode(image))), "B2")
        wb.save(output)
    elif fmt == "docx":
        from docx import Document
        from docx.shared import Inches

        doc = Document()
        doc.add_heading(title, 0)
        if image:
            doc.add_picture(BytesIO(base64.b64decode(image)), width=Inches(6))
        for key, value in rows:
            p = doc.add_paragraph()
            p.add_run(key.replace("_", " ") + "   ").bold = True
            p.add_run(value)
        doc.save(output)
    elif fmt == "pdf":
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.pagesizes import A4
        from reportlab.platypus import (
            SimpleDocTemplate,
            Paragraph,
            LongTable,
            Image,
            TableStyle,
            Spacer,
        )
        from reportlab.lib import colors

        styles = getSampleStyleSheet()
        small = styles["BodyText"].clone("cell", fontSize=8, leading=10, spaceBefore=0)
        flow = [Paragraph(escape(title), styles["Heading1"]), Spacer(1, 10)]
        if image:
            pic = Image(BytesIO(base64.b64decode(image)))
            pic._restrictSize(480, 330)
            flow.extend([pic, Spacer(1, 10)])
        blocks = [
            [Paragraph(escape(k.replace("_", " ")), small), Paragraph(escape(v), small)]
            for k, v in rows
        ]
        table = LongTable(
            [["Field", "Value"]] + blocks, colWidths=[212, 285], repeatRows=1, splitInRow=1
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#351C3D")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F3F6")]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        flow.append(table)

        def footer(canvas, doc):
            canvas.setFont("Helvetica", 8)
            canvas.drawString(50, 24, "HealthAnalytics   /   Exploratory research only")
            canvas.drawRightString(A4[0] - 50, 24, f"Page {doc.page}")

        SimpleDocTemplate(
            output,
            pagesize=A4,
            title=title,
            topMargin=40,
            bottomMargin=44,
            leftMargin=40,
            rightMargin=40,
        ).build(flow, onFirstPage=footer, onLaterPages=footer)
    return output.getvalue()
