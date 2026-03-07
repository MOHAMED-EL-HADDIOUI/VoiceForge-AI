"""create_conversation_metrics

Revision ID: 0001_create_conversation_metrics
Revises: None
Create Date: 2026-02-15 00:40:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0001_create_conversation_metrics"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conversation_metrics",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("conversation_id", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("tokens_in", sa.Integer(), nullable=False),
        sa.Column("tokens_out", sa.Integer(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("trace_id", sa.Text(), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "idx_conversation_metrics_occurred_at",
        "conversation_metrics",
        ["occurred_at"],
        unique=False,
    )
    op.create_index(
        "idx_conversation_metrics_conversation_id",
        "conversation_metrics",
        ["conversation_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("idx_conversation_metrics_conversation_id", table_name="conversation_metrics")
    op.drop_index("idx_conversation_metrics_occurred_at", table_name="conversation_metrics")
    op.drop_table("conversation_metrics")
