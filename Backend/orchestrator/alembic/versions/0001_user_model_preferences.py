"""create_user_model_preferences

Revision ID: 0001_user_model_preferences
Revises: None
Create Date: 2026-02-15 00:00:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0001_user_model_preferences"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_model_preferences",
        sa.Column("user_id", sa.Text(), nullable=False),
        sa.Column("workload", sa.Text(), nullable=False),
        sa.Column("model_id", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("user_id", "workload"),
    )
    op.create_index(
        "idx_user_model_preferences_updated_at",
        "user_model_preferences",
        ["updated_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("idx_user_model_preferences_updated_at", table_name="user_model_preferences")
    op.drop_table("user_model_preferences")

