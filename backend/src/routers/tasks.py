import asyncio
import datetime
import uuid
from typing import Any
from urllib.parse import quote
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.exceptions import (
    BadRequestException,
    EntityNotFoundException,
    StorageException,
)
from src.core.logging_conf import correlation_id_ctx
from src.core.rate_limit import limit_requests
from src.dependencies.auth import get_current_user
from src.dependencies.database import get_db_session
from src.dependencies.pagination import PaginationParams
from src.models.attachment import Attachment
from src.models.task import TaskStatus
from src.models.user import User
from src.schemas.response import APIResponse
from src.schemas.task import (
    DashboardStatsResponse,
    PaginatedTasksResponse,
    TaskResponse,
)
from src.services.attachments import MAX_ATTACHMENT_BYTES, replace_attachment
from src.services.storage import get_storage_provider
from src.services.task import TaskService
from src.utils.export import (
    DateFormat,
    ExportFormat,
    TimeFormat,
    export_tasks_to_excel,
    export_tasks_to_pdf,
)


router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.post(
    "/",
    response_model=APIResponse[TaskResponse],
    status_code=201,
    dependencies=[Depends(limit_requests("create_task", 20))],
)
async def create_task(
    task_name: str = Form(..., min_length=1, max_length=255),
    description: str | None = Form(None, max_length=1000),
    expected_end_time: datetime.datetime = Form(...),
    attachment: UploadFile | None = File(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> APIResponse[TaskResponse]:
    """Create a new task with optional file attachment under rate limit controls."""
    task_service = TaskService(db)

    attachment_bytes = None
    attachment_name = None
    if attachment:
        attachment_bytes = await attachment.read(MAX_ATTACHMENT_BYTES + 1)
        attachment_name = attachment.filename

    task = await task_service.create_task(
        user_id=current_user.id,
        task_name=task_name,
        description=description,
        expected_end_time=expected_end_time,
        attachment_name=attachment_name,
        attachment_bytes=attachment_bytes,
    )

    task_data = TaskResponse.model_validate(task)
    return APIResponse(
        success=True,
        data=task_data,
        error=None,
        correlation_id=correlation_id_ctx.get(),
    )


@router.get("/", response_model=APIResponse[PaginatedTasksResponse])
async def list_tasks(
    status: TaskStatus | None = Query(None),
    search: str | None = Query(None, max_length=255),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> APIResponse[PaginatedTasksResponse]:
    """Query tasks for user applying status filter, name search, sorting, and pagination."""
    task_service = TaskService(db)
    tasks, total_count = await task_service.get_tasks(
        user_id=current_user.id,
        status=status,
        search=search,
        offset=pagination.offset,
        limit=pagination.limit,
        sort_by=pagination.sort_by,
        sort_order=pagination.sort_order,
    )

    task_list = [TaskResponse.model_validate(t) for t in tasks]
    data = PaginatedTasksResponse(
        tasks=task_list,
        total_count=total_count,
        page=pagination.page,
        limit=pagination.limit,
    )

    res: APIResponse[PaginatedTasksResponse] = APIResponse(
        success=True, data=data, error=None, correlation_id=correlation_id_ctx.get()
    )
    return res


@router.get("/stats", response_model=APIResponse[DashboardStatsResponse])
async def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> APIResponse[DashboardStatsResponse]:
    """Fetch task counts grouped by status for dashboard summary cards and pie charts."""
    task_service = TaskService(db)
    counts = await task_service.get_status_counts(current_user.id)
    total = sum(counts.values())

    data = DashboardStatsResponse(counts=counts, total=total)
    res: APIResponse[DashboardStatsResponse] = APIResponse(
        success=True, data=data, error=None, correlation_id=correlation_id_ctx.get()
    )
    return res


def get_export_format(
    time_zone: str | None = Query(
        None, max_length=64, pattern=r"^[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)*$"
    ),
    date_format: DateFormat | None = None,
    time_format: TimeFormat | None = None,
) -> ExportFormat | None:
    if time_zone is None and date_format is None and time_format is None:
        return None
    try:
        zone = ZoneInfo(time_zone or "UTC")
    except ZoneInfoNotFoundError as exc:
        raise BadRequestException("Select a valid time zone for the export.") from exc
    return ExportFormat(zone, date_format or "iso", time_format or "24h")


@router.get("/export/excel", dependencies=[Depends(limit_requests("export_excel", 10))])
async def export_excel(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    display: ExportFormat | None = Depends(get_export_format),
) -> StreamingResponse:
    """Generate and stream task list as an Excel file document."""
    task_service = TaskService(db)
    # Get all active tasks for user (no pagination)
    tasks, count = await task_service.get_tasks(user_id=current_user.id, limit=10000)
    if count > len(tasks):
        raise BadRequestException("Export exceeds the 10,000 task limit.")
    await db.commit()

    excel_stream = await asyncio.to_thread(export_tasks_to_excel, tasks, display)

    # Log Audit
    await task_service.audit_service.log_action(
        user_id=current_user.id,
        action="export",
        entity_type="task",
        metadata={"export_type": "excel"},
    )
    await db.commit()

    return StreamingResponse(
        excel_stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=todosphere_tasks.xlsx"},
    )


@router.get("/export/pdf", dependencies=[Depends(limit_requests("export_pdf", 10))])
async def export_pdf(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    display: ExportFormat | None = Depends(get_export_format),
) -> StreamingResponse:
    """Generate and stream task list as a PDF report."""
    task_service = TaskService(db)
    tasks, count = await task_service.get_tasks(user_id=current_user.id, limit=10000)
    if count > len(tasks):
        raise BadRequestException("Export exceeds the 10,000 task limit.")
    await db.commit()

    pdf_stream = await asyncio.to_thread(export_tasks_to_pdf, tasks, display)

    # Log Audit
    await task_service.audit_service.log_action(
        user_id=current_user.id,
        action="export",
        entity_type="task",
        metadata={"export_type": "pdf"},
    )
    await db.commit()

    return StreamingResponse(
        pdf_stream,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=todosphere_tasks.pdf"},
    )


@router.get("/{task_id}", response_model=APIResponse[TaskResponse])
async def get_task(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> APIResponse[TaskResponse]:
    """Fetch details of a specific task."""
    task_service = TaskService(db)
    task = await task_service.get_task_by_id(task_id, current_user.id)

    task_data = TaskResponse.model_validate(task)
    res: APIResponse[TaskResponse] = APIResponse(
        success=True,
        data=task_data,
        error=None,
        correlation_id=correlation_id_ctx.get(),
    )
    return res


@router.put(
    "/{task_id}",
    response_model=APIResponse[TaskResponse],
    dependencies=[Depends(limit_requests("update_task", 30))],
)
async def update_task(
    task_id: uuid.UUID,
    task_name: str | None = Form(None, min_length=1, max_length=255),
    description: str | None = Form(None, max_length=1000),
    status: TaskStatus | None = Form(None),
    expected_end_time: datetime.datetime | None = Form(None),
    version: int | None = Form(None, ge=1),
    clear_description: bool = Form(False),
    attachment: UploadFile | None = File(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> APIResponse[TaskResponse]:
    """Update task fields, status transitions, and attachment uploads."""
    task_service = TaskService(db)

    attachment_bytes = None
    attachment_name = None
    if attachment:
        attachment_bytes = await attachment.read(MAX_ATTACHMENT_BYTES + 1)
        attachment_name = attachment.filename

    task = await task_service.update_task(
        task_id=task_id,
        user_id=current_user.id,
        task_name=task_name,
        description=description,
        status=status,
        expected_end_time=expected_end_time,
        attachment_name=attachment_name,
        attachment_bytes=attachment_bytes,
        version=version,
        clear_description=clear_description,
    )

    task_data = TaskResponse.model_validate(task)
    return APIResponse(
        success=True,
        data=task_data,
        error=None,
        correlation_id=correlation_id_ctx.get(),
    )


@router.delete(
    "/{task_id}",
    response_model=APIResponse[dict[str, Any]],
    dependencies=[Depends(limit_requests("delete_task", 20))],
)
async def delete_task(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> APIResponse[dict[str, Any]]:
    """Soft-delete task from dashboard lists."""
    task_service = TaskService(db)
    await task_service.soft_delete_task(task_id, current_user.id)

    return APIResponse(
        success=True,
        data={"message": "Task deleted successfully"},
        error=None,
        correlation_id=correlation_id_ctx.get(),
    )


@router.get("/{task_id}/attachment")
async def download_attachment(
    task_id: uuid.UUID,
    inline: bool = False,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    task = await TaskService(db).get_task_by_id(task_id, current_user.id)
    attachment = (
        await db.get(Attachment, task.attachment_id) if task.attachment_id else None
    )
    if attachment is None or attachment.provider != settings.STORAGE_PROVIDER:
        raise EntityNotFoundException("Attachment not found.")
    try:
        content = await asyncio.wait_for(
            get_storage_provider().get_file(attachment.id.hex), timeout=15
        )
    except TimeoutError as exc:
        raise StorageException("Attachment read timed out.") from exc
    image_types = {"image/png", "image/jpeg", "image/webp"}
    disposition = (
        "inline" if inline and attachment.media_type in image_types else "attachment"
    )
    return Response(
        content,
        media_type=attachment.media_type,
        headers={
            "Content-Disposition": f"{disposition}; filename*=UTF-8''"
            + quote(attachment.filename, safe=""),
            "Cache-Control": "private, no-store",
        },
    )


@router.delete("/{task_id}/attachment", status_code=204)
async def remove_attachment(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    service = TaskService(db)
    task = await service.get_task_by_id(task_id, current_user.id, lock=True)
    if task.attachment_id is not None:
        await replace_attachment(db, task, None)
        task.version += 1
        await service.audit_service.log_action(
            user_id=current_user.id,
            action="attachment_remove",
            entity_type="task",
            entity_id=str(task.id),
        )
        await db.commit()
    return Response(status_code=204)
