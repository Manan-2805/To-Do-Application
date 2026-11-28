import datetime
import io
import re
from html import escape

from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from src.models.task import Task


def timestamp(value: datetime.datetime | None) -> str:
    return value.astimezone(datetime.UTC).isoformat(timespec="seconds") if value else ""


def clean_text(value: str) -> str:
    return re.sub(r"[\x00-\x08\x0b-\x0c\x0e-\x1f]", "", value)


def export_tasks_to_excel(tasks: list[Task]) -> io.BytesIO:
    """Compile task list in memory into an Excel spreadsheet binary stream."""
    wb = Workbook()
    ws = wb.active
    ws.title = "TodoSphere Tasks"

    # Headers
    headers = [
        "Task ID",
        "Task Name",
        "Description",
        "Status",
        "Start Time",
        "Expected End Time",
        "Actual End Time",
        "Duration (Seconds)",
    ]
    ws.append(headers)

    # Data Rows
    for task in tasks:
        ws.append(
            [
                str(task.id),
                clean_text(task.task_name),
                clean_text(task.description or ""),
                task.status.value,
                timestamp(task.start_time),
                timestamp(task.expected_end_time),
                timestamp(task.actual_end_time),
                task.total_time_taken_seconds
                if task.total_time_taken_seconds is not None
                else "",
            ]
        )

        for column in (2, 3):
            ws.cell(row=ws.max_row, column=column).data_type = "s"

    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return out


def export_tasks_to_pdf(tasks: list[Task]) -> io.BytesIO:
    """Compile task list in memory into a PDF page document stream."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    story = []

    styles = getSampleStyleSheet()
    title_style = styles["Title"]

    story.append(Paragraph("TodoSphere Task Export", title_style))
    story.append(Spacer(1, 20))

    # Table data
    data: list[list[str | Paragraph]] = [
        ["Task Name", "Status", "Start (UTC)", "Deadline (UTC)"]
    ]
    for task in tasks:
        data.append(
            [
                Paragraph(escape(clean_text(task.task_name)), styles["BodyText"]),
                task.status.value,
                timestamp(task.start_time),
                timestamp(task.expected_end_time),
            ]
        )

    t = Table(data, colWidths=[155, 65, 112, 112], repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#34495e")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.HexColor("#f8f9fa"), colors.HexColor("#ffffff")],
                ),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bdc3c7")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )

    story.append(t)
    doc.build(story)
    buffer.seek(0)
    return buffer
