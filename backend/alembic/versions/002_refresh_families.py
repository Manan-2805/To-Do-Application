"""Group refresh token rotations by login."""

import sqlalchemy as sa

from alembic import op


revision = "002_refresh_families"
down_revision = "001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "refresh_families",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_refresh_families_user_id", "refresh_families", ["user_id"])
    op.create_index(
        "ix_refresh_families_expires_at", "refresh_families", ["expires_at"]
    )
    op.add_column("refresh_tokens", sa.Column("family_id", sa.Uuid()))
    op.create_foreign_key(
        "fk_refresh_tokens_family_id",
        "refresh_tokens",
        "refresh_families",
        ["family_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])
    op.add_column("refresh_tokens", sa.Column("predecessor_id", sa.Uuid()))
    op.create_unique_constraint(
        "uq_refresh_tokens_predecessor_id", "refresh_tokens", ["predecessor_id"]
    )


def downgrade() -> None:
    op.drop_column("refresh_tokens", "predecessor_id")
    op.drop_column("refresh_tokens", "family_id")
    op.drop_table("refresh_families")
