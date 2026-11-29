"""Separate work start from creation and preserve the deadline history."""

import sqlalchemy as sa

from alembic import op


revision = "003_task_lifecycle"
down_revision = "002_refresh_families"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tasks", sa.Column("work_started_at", sa.DateTime(timezone=True)))
    op.create_check_constraint(
        "check_work_completion_order", "tasks", "actual_end_time >= work_started_at"
    )
    op.add_column("tasks", sa.Column("original_deadline", sa.DateTime(timezone=True)))
    op.add_column(
        "tasks", sa.Column("version", sa.Integer(), server_default="1", nullable=False)
    )
    op.execute("UPDATE tasks SET original_deadline = expected_end_time")
    op.execute(
        "UPDATE tasks SET work_started_at = start_time WHERE status IN ('DONE', 'IN_PROGRESS')"
    )
    op.create_index(
        "ix_tasks_due",
        "tasks",
        ["expected_end_time", "id"],
        postgresql_where=sa.text(
            "deleted_at IS NULL AND status IN ('PENDING', 'IN_PROGRESS')"
        ),
    )


def downgrade() -> None:
    op.drop_index("ix_tasks_due", table_name="tasks")
    op.drop_column("tasks", "version")
    op.drop_column("tasks", "original_deadline")
    op.drop_column("tasks", "work_started_at")
