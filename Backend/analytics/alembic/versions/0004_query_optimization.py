"""query_optimization

Revision ID: 0004_query_optimization
Revises: 0002_seed_reference_catalog
Create Date: 2026-02-15 23:42:00
"""
from __future__ import annotations

from alembic import op


revision = "0004_query_optimization"
down_revision = "0002_seed_reference_catalog"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "idx_conversation_metrics_conversation_status",
        "conversation_metrics",
        ["conversation_id", "status"],
        unique=False,
    )
    op.create_index(
        "idx_conversation_metrics_conversation_occurred_at",
        "conversation_metrics",
        ["conversation_id", "occurred_at"],
        unique=False,
    )
    op.create_index(
        "idx_conversation_metrics_source_occurred_at",
        "conversation_metrics",
        ["source", "occurred_at"],
        unique=False,
    )
    op.create_index(
        "idx_conversation_metrics_status_occurred_at",
        "conversation_metrics",
        ["status", "occurred_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("idx_conversation_metrics_status_occurred_at", table_name="conversation_metrics")
    op.drop_index("idx_conversation_metrics_source_occurred_at", table_name="conversation_metrics")
    op.drop_index("idx_conversation_metrics_conversation_occurred_at", table_name="conversation_metrics")
    op.drop_index("idx_conversation_metrics_conversation_status", table_name="conversation_metrics")
