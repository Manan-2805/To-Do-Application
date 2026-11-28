import datetime
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import (
    BadRequestException,
    DuplicateEntityException,
    EntityNotFoundException,
)
from src.models.task import Task, TaskStatus
from src.repositories.task import TaskRepository
from src.services.attachments import replace_attachment, stage_attachment
from src.services.audit import AuditService


class TaskService:
    """Service layer managing task lifecycle, state machine transitions, and file attachments."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = TaskRepository(session)
        self.audit_service = AuditService(session)

    @staticmethod
    def _task_name(value: str) -> str:
        value = value.strip()
        if not value:
            raise BadRequestException("Task name cannot be blank.")
        return value

    def _verify_state_transition(self, current: TaskStatus, target: TaskStatus) -> None:
        """Enforce task state machine transition rules."""
        if current == target:
            return

        if current == TaskStatus.DONE:
            raise BadRequestException("Task is in Done state and cannot be modified.")

        valid_transitions = {
            TaskStatus.PENDING: {
                TaskStatus.IN_PROGRESS,
                TaskStatus.DONE,
            },
            TaskStatus.IN_PROGRESS: {TaskStatus.DONE},
            TaskStatus.MISSED: {TaskStatus.IN_PROGRESS, TaskStatus.DONE},
        }

        if target not in valid_transitions.get(current, set()):
            raise BadRequestException(
                f"Invalid status transition from {current.value} to {target.value}."
            )

    async def get_tasks(
        self,
        user_id: uuid.UUID,
        status: TaskStatus | None = None,
        search: str | None = None,
        offset: int = 0,
        limit: int = 10,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> tuple[list[Task], int]:
        """Retrieve tasks for user with filters and sorting."""
        return await self.repository.get_tasks_for_user(
            user_id=user_id,
            status=status,
            search=search,
            offset=offset,
            limit=limit,
            sort_by=sort_by,
            sort_order=sort_order,
        )

    async def get_task_by_id(
        self, task_id: uuid.UUID, user_id: uuid.UUID, *, lock: bool = False
    ) -> Task:
        """Fetch task checking ownership."""
        task = await self.repository.get_by_id_for_user(task_id, user_id, lock=lock)
        if not task:
            raise EntityNotFoundException("Task not found.")
        return task

    async def create_task(
        self,
        user_id: uuid.UUID,
        task_name: str,
        description: str | None,
        expected_end_time: datetime.datetime,
        attachment_name: str | None = None,
        attachment_bytes: bytes | None = None,
    ) -> Task:
        """Create a new task, executing validations and uploads."""
        now = datetime.datetime.now(datetime.UTC)

        # Verify times
        if expected_end_time.tzinfo is None:
            expected_end_time = expected_end_time.replace(tzinfo=datetime.UTC)

        if expected_end_time <= now:
            raise BadRequestException("Expected end time cannot be in the past.")

        task_name = self._task_name(task_name)
        attachment = None
        if attachment_name is not None and attachment_bytes is not None:
            attachment = await stage_attachment(
                self.session, attachment_name, attachment_bytes
            )

        new_task = Task(
            user_id=user_id,
            task_name=task_name,
            description=description,
            status=TaskStatus.PENDING,
            original_deadline=expected_end_time,
            expected_end_time=expected_end_time,
        )

        if attachment is not None:
            await replace_attachment(self.session, new_task, attachment)
        await self.repository.create(new_task)

        # Log Audit
        await self.audit_service.log_action(
            user_id=user_id,
            action="task_create",
            entity_type="task",
            entity_id=str(new_task.id),
            metadata={"task_name": task_name},
        )

        await self.session.commit()
        await self.session.refresh(new_task)
        return new_task

    async def update_task(
        self,
        task_id: uuid.UUID,
        user_id: uuid.UUID,
        task_name: str | None = None,
        description: str | None = None,
        status: TaskStatus | None = None,
        expected_end_time: datetime.datetime | None = None,
        attachment_name: str | None = None,
        attachment_bytes: bytes | None = None,
        version: int | None = None,
        clear_description: bool = False,
    ) -> Task:
        """Update an owned task under the same lock used by the scheduler."""
        attachment = None
        if attachment_name is not None and attachment_bytes is not None:
            await self.get_task_by_id(task_id, user_id)
            attachment = await stage_attachment(
                self.session, attachment_name, attachment_bytes
            )
        task = await self.get_task_by_id(task_id, user_id, lock=True)
        old_status = task.status
        now = datetime.datetime.now(datetime.UTC)
        if version is not None and version != task.version:
            raise DuplicateEntityException("Task changed; reload before editing.")

        if (
            task.status in (TaskStatus.PENDING, TaskStatus.IN_PROGRESS)
            and task.expected_end_time <= now
        ):
            task.status = TaskStatus.MISSED
        if status is not None:
            self._verify_state_transition(task.status, status)
        if (
            task.status == TaskStatus.MISSED
            and status == TaskStatus.IN_PROGRESS
            and expected_end_time is None
        ):
            raise BadRequestException("Reopening requires a new future deadline.")

        if expected_end_time is not None:
            if expected_end_time.tzinfo is None:
                expected_end_time = expected_end_time.replace(tzinfo=datetime.UTC)
            if expected_end_time != task.expected_end_time:
                if (
                    old_status == TaskStatus.DONE
                    or status == TaskStatus.DONE
                    or expected_end_time <= now
                ):
                    raise BadRequestException(
                        "A new deadline requires an unfinished task and a future time."
                    )
                task.original_deadline = (
                    task.original_deadline or task.expected_end_time
                )
                task.expected_end_time = expected_end_time
        if status is not None and task.status != status:
            task.status = status
            if (
                status in (TaskStatus.IN_PROGRESS, TaskStatus.DONE)
                and task.start_time is None
            ):
                task.start_time = now
            if status == TaskStatus.DONE:
                task.actual_end_time = now
                task.total_time_taken_seconds = int(
                    (now - (task.start_time or now)).total_seconds()
                )
        if task_name is not None:
            task.task_name = self._task_name(task_name)
        if description is not None or clear_description:
            task.description = description or None

        if attachment is not None:
            await replace_attachment(self.session, task, attachment)

        if not self.session.is_modified(task):
            return task
        task.version += 1
        metadata = {}
        if old_status != task.status:
            metadata.update(
                {"old_status": old_status.value, "new_status": task.status.value}
            )
        else:
            metadata.update({"task_name": task.task_name})

        await self.audit_service.log_action(
            user_id=user_id,
            action="task_update",
            entity_type="task",
            entity_id=str(task.id),
            metadata=metadata,
        )

        await self.session.commit()
        await self.session.refresh(task)
        return task

    async def soft_delete_task(self, task_id: uuid.UUID, user_id: uuid.UUID) -> None:
        """Soft-delete a task by setting its deleted_at field."""
        task = await self.get_task_by_id(task_id, user_id, lock=True)
        task.version += 1
        task.deleted_at = datetime.datetime.now(datetime.UTC)
        await replace_attachment(self.session, task, None, retention_days=7)

        # Log Audit
        await self.audit_service.log_action(
            user_id=user_id,
            action="task_delete",
            entity_type="task",
            entity_id=str(task.id),
        )

        await self.session.commit()

    async def get_status_counts(self, user_id: uuid.UUID) -> dict[str, int]:
        """Fetch dashboard count stats."""
        raw_counts = await self.repository.get_status_counts(user_id)
        return {status.value: count for status, count in raw_counts.items()}
