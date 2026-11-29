import asyncio
import datetime
import logging
import re
from pathlib import PurePath

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.exceptions import BadRequestException, StorageException
from src.models.attachment import Attachment
from src.models.task import Task
from src.services.storage import get_storage_provider


MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024
logger = logging.getLogger(__name__)


def attachment_type(name: str, contents: bytes) -> str:
    if not contents or len(contents) > MAX_ATTACHMENT_BYTES:
        raise BadRequestException("Choose a non-empty image no larger than 5 MiB.")
    ext = PurePath(name).suffix.lower()
    if ext == ".png" and contents.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if ext in {".jpg", ".jpeg"} and contents.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if ext == ".webp" and contents[:4] == b"RIFF" and contents[8:12] == b"WEBP":
        return "image/webp"
    raise BadRequestException("Choose a valid PNG, JPEG or WebP image.")


async def stage_attachment(
    session: AsyncSession, name: str, contents: bytes
) -> Attachment:
    media_type = attachment_type(name, contents)
    filename = re.sub(
        r"[\x00-\x1f\x7f]", "", name.replace("\\", "/").rsplit("/", 1)[-1]
    )
    attachment = Attachment(
        filename=filename[:255],
        media_type=media_type,
        provider=settings.STORAGE_PROVIDER,
        delete_after=datetime.datetime.now(datetime.UTC)
        + datetime.timedelta(minutes=15),
    )
    session.add(attachment)
    await session.commit()
    try:
        await asyncio.wait_for(
            get_storage_provider().save_file(attachment.id.hex, contents),
            timeout=15,
        )
    except TimeoutError as exc:
        raise StorageException("Attachment upload timed out.") from exc
    return attachment


async def replace_attachment(
    session: AsyncSession,
    task: Task,
    new: Attachment | None,
    *,
    retention_days: int = 0,
) -> None:
    if task.attachment_id is not None:
        old = await session.get(Attachment, task.attachment_id)
        if old is not None:
            old.delete_after = datetime.datetime.now(datetime.UTC) + datetime.timedelta(
                days=retention_days
            )
    if new is None:
        task.attachment_id = None
    else:
        task.attachment_id = new.id
        new.delete_after = None


async def cleanup_attachments(session: AsyncSession) -> None:
    records = (
        await session.scalars(
            select(Attachment)
            .where(
                Attachment.delete_after <= datetime.datetime.now(datetime.UTC),
                Attachment.provider == settings.STORAGE_PROVIDER,
            )
            .order_by(Attachment.delete_after)
            .limit(20)
            .with_for_update(skip_locked=True)
        )
    ).all()
    for record in records:
        try:
            await asyncio.wait_for(
                get_storage_provider().delete_file(record.id.hex), timeout=3
            )
        except (TimeoutError, StorageException):
            record.delete_after = datetime.datetime.now(
                datetime.UTC
            ) + datetime.timedelta(minutes=5)
            logger.warning("Deferred failed attachment cleanup")
        else:
            await session.delete(record)
    await session.commit()
