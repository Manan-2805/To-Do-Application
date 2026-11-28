import datetime
import enum
import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base


class TaskStatus(str, enum.Enum):
    PENDING = "Pending"
    IN_PROGRESS = "In Progress"
    DONE = "Done"
    MISSED = "Missed"


class Task(Base):
    """Task database representation with status state rules and attachments."""

    __tablename__ = "tasks"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    task_name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[TaskStatus] = mapped_column(
        Enum(TaskStatus), default=TaskStatus.PENDING, index=True, nullable=False
    )
    # Preserve the old storage column while the previous image is a rollback target.
    _legacy_start_time: Mapped[datetime.datetime] = mapped_column(
        "start_time", DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    start_time: Mapped[datetime.datetime | None] = mapped_column(
        "work_started_at", DateTime(timezone=True)
    )
    expected_end_time: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    original_deadline: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    version: Mapped[int] = mapped_column(Integer, server_default="1", nullable=False)
    actual_end_time: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    attachment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("attachments.id", ondelete="SET NULL")
    )
    attachment_path: Mapped[str] = mapped_column(String(500), nullable=True)
    total_time_taken_seconds: Mapped[int] = mapped_column(Integer, nullable=True)
    deleted_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), index=True, nullable=True
    )
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True, nullable=False
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "expected_end_time >= start_time", name="check_expected_end_time_valid"
        ),
        CheckConstraint(
            "actual_end_time >= work_started_at", name="check_work_completion_order"
        ),
        CheckConstraint(
            "actual_end_time >= start_time", name="check_actual_end_time_valid"
        ),
    )

    @property
    def has_attachment(self) -> bool:
        return self.attachment_id is not None

    @property
    def completed_late(self) -> bool | None:
        if self.actual_end_time is None:
            return None
        return self.actual_end_time >= (
            self.original_deadline or self.expected_end_time
        )
