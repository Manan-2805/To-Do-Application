"""Track attachments across database and storage failures."""

import sqlalchemy as sa

from alembic import op


revision = "004_attachments"
down_revision = "003_task_lifecycle"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "attachments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("media_type", sa.String(32), nullable=False),
        sa.Column("provider", sa.String(10), nullable=False),
        sa.Column("delete_after", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_attachments_delete_after", "attachments", ["delete_after"])
    op.add_column("tasks", sa.Column("attachment_id", sa.Uuid()))
    op.create_foreign_key(
        "fk_tasks_attachment_id",
        "tasks",
        "attachments",
        ["attachment_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_column("tasks", "attachment_id")
    op.drop_table("attachments")
