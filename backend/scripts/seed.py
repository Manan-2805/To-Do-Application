"""Populate a dedicated sample account in the local Compose database."""

import asyncio
import datetime
import logging
import uuid

from sqlalchemy.dialects.postgresql import insert

from src.core.config import settings
from src.core.security import hash_password
from src.database import SessionLocal, engine
from src.models.audit import AuditLog
from src.models.task import Task, TaskStatus
from src.models.user import User


DEMO_USERNAME = "demo_todosphere"
DEMO_PASSWORD = "Password123!"
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
TASK_NAMES = (
    "Plan the weekly sprint",
    "Review accessibility notes",
    "Prepare a release checklist",
    "Check the dashboard metrics",
    "Outline the next demo",
    "Clear the inbox",
    "Organize research notes",
    "Review the testing checklist",
)


async def seed_data() -> None:
    if settings.APP_ENV != "local" or engine.url.host != "db":
        raise SystemExit("Run make seed against the local development database.")

    now = datetime.datetime.now(datetime.UTC).replace(microsecond=0)
    async with SessionLocal() as session:
        user_id = await session.scalar(
            insert(User)
            .values(
                username=DEMO_USERNAME, hashed_password=hash_password(DEMO_PASSWORD)
            )
            .on_conflict_do_nothing(index_elements=[User.username])
            .returning(User.id)
        )
        if user_id is None:
            logger.info("Demo user %s already exists.", DEMO_USERNAME)
            return

        session.add(
            AuditLog(
                user_id=user_id,
                action="signup",
                entity_type="user",
                entity_id=str(user_id),
                created_at=now - datetime.timedelta(days=30),
                action_metadata={"username": DEMO_USERNAME},
            )
        )

        for index in range(96):
            status = list(TaskStatus)[index % len(TaskStatus)]
            created = now - datetime.timedelta(days=1 + index // 4, minutes=index)
            active = status in (TaskStatus.PENDING, TaskStatus.IN_PROGRESS)
            deadline = (
                now + datetime.timedelta(days=1 + index // 4, minutes=index)
                if active
                else created + datetime.timedelta(hours=10)
            )
            start = (
                None
                if status == TaskStatus.PENDING
                else created + datetime.timedelta(hours=1)
            )
            end = None
            if status == TaskStatus.DONE:
                end = deadline + datetime.timedelta(hours=2 if index % 8 == 2 else -2)
            task = Task(
                id=uuid.uuid4(),
                user_id=user_id,
                task_name=f"{TASK_NAMES[index % len(TASK_NAMES)]} · {index + 1:02d}",
                description="Sample task for checking filters, reports and pagination.",
                status=status,
                created_at=created,
                updated_at=end or start or created,
                _legacy_start_time=created,
                start_time=start,
                expected_end_time=deadline,
                original_deadline=deadline,
                actual_end_time=end,
                total_time_taken_seconds=int((end - start).total_seconds())
                if end is not None and start is not None
                else None,
            )
            session.add(task)
            session.add(
                AuditLog(
                    user_id=user_id,
                    action="task_create",
                    entity_type="task",
                    entity_id=str(task.id),
                    created_at=created,
                    action_metadata={"task_name": task.task_name},
                )
            )
        await session.commit()
    logger.info("Created %s with 96 sample tasks.", DEMO_USERNAME)


if __name__ == "__main__":
    asyncio.run(seed_data())
