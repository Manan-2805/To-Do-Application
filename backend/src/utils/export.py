import datetime
import io
import re
from dataclasses import dataclass
from html import escape
from typing import Literal
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from src.models.task import Task


DateFormat = Literal["iso", "dmy", "mdy", "dot", "short", "long"]
TimeFormat = Literal["24h", "24h-seconds", "12h", "12h-seconds"]
DATE_PATTERNS = {
    "iso": "%Y-%m-%d",
    "dmy": "%d/%m/%Y",
    "mdy": "%m/%d/%Y",
    "dot": "%d.%m.%Y",
    "short": "%d %b %Y",
    "long": "%B %d, %Y",
}
TIME_PATTERNS = {
    "24h": "%H:%M",
    "24h-seconds": "%H:%M:%S",
    "12h": "%I:%M %p",
    "12h-seconds": "%I:%M:%S %p",
}


@dataclass(frozen=True)
class ExportFormat:
    zone: ZoneInfo
    date: DateFormat
    time: TimeFormat


def timestamp(
    value: datetime.datetime | None,
    display: ExportFormat | None,
    *,
    separator: str = " ",
) -> str:
    if value is None:
        return ""
    if display is None:
        return value.astimezone(datetime.UTC).isoformat(timespec="seconds")
    return value.astimezone(display.zone).strftime(
        f"{DATE_PATTERNS[display.date]}{separator}{TIME_PATTERNS[display.time]}"
    )


def clean_text(value: str) -> str:
    return re.sub(r"[\x00-\x08\x0b-\x0c\x0e-\x1f]", "", value)


def export_tasks_to_excel(
    tasks: list[Task], display: ExportFormat | None = None
) -> io.BytesIO:
    """Compile task list in memory into an Excel spreadsheet binary stream."""
    wb = Workbook()
    ws = wb.active
    ws.title = "TodoSphere Tasks"

    zone = f" ({display.zone.key})" if display is not None else ""
    headers = [
        "Task ID",
        "Task Name",
        "Description",
        "Status",
        f"Start Time{zone}",
        f"Expected End Time{zone}",
        f"Actual End Time{zone}",
        "Duration (Seconds)",
    ]
    ws.append(headers)
    ws.freeze_panes = "A2"
    for letter_name, width in zip(
        "ABCDEFGH", (38, 34, 48, 15, 34, 34, 34, 21), strict=True
    ):
        ws.column_dimensions[letter_name].width = width
    wrapped = Alignment(wrap_text=True, vertical="top")
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.alignment = wrapped

    for task in tasks:
        ws.append(
            [
                str(task.id),
                clean_text(task.task_name),
                clean_text(task.description or ""),
                task.status.value,
                timestamp(task.start_time, display),
                timestamp(task.expected_end_time, display),
                timestamp(task.actual_end_time, display),
                task.total_time_taken_seconds
                if task.total_time_taken_seconds is not None
                else "",
            ]
        )

        for column in (2, 3):
            ws.cell(row=ws.max_row, column=column).data_type = "s"
        for column in (2, 3, 5, 6, 7):
            ws.cell(row=ws.max_row, column=column).alignment = wrapped

    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return out


def export_tasks_to_pdf(
    tasks: list[Task], display: ExportFormat | None = None
) -> io.BytesIO:
    """Compile task list in memory into a PDF page document stream."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    story = []

    styles = getSampleStyleSheet()
    cell = ParagraphStyle("Task cell", fontName="Helvetica", fontSize=9, leading=12)
    header = ParagraphStyle(
        "Task header", parent=cell, fontName="Helvetica-Bold", textColor=colors.white
    )
    display = display or ExportFormat(ZoneInfo("UTC"), "iso", "24h-seconds")
    story.append(Paragraph("TodoSphere Task Export", styles["Title"]))
    story.append(
        Paragraph(f"Time zone: {escape(display.zone.key)}", styles["BodyText"])
    )
    story.append(Spacer(1, 12))
    data = [
        [
            Paragraph(label, header)
            for label in ("Task Name", "Status", "Start", "Deadline")
        ]
    ]
    for task in tasks:
        data.append(
            [
                Paragraph(escape(clean_text(task.task_name)), cell),
                Paragraph(task.status.value, cell),
                Paragraph(timestamp(task.start_time, display, separator="<br/>"), cell),
                Paragraph(
                    timestamp(task.expected_end_time, display, separator="<br/>"), cell
                ),
            ]
        )

    t = Table(data, colWidths=[155, 65, 112, 112], repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#34495e")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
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
