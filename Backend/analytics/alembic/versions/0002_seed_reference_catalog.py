"""seed_reference_catalog

Revision ID: 0002_seed_reference_catalog
Revises: 0001_create_conversation_metrics
Create Date: 2026-02-15 00:45:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0002_seed_reference_catalog"
down_revision = "0001_create_conversation_metrics"
branch_labels = None
depends_on = None


MODEL_ROWS = [
    ("personaplex-7b-v1", "conversation"),
    ("personaplex-7b-lite", "conversation"),
    ("personaplex-7b-fallback", "conversation"),
    ("qwen3-asr-1.7b", "asr"),
    ("voxtral-mini-realtime", "tts"),
]

KEY_TIER_ROWS = [
    ("free", 30, 10000),
    ("pro", 240, 250000),
    ("enterprise", 1200, 2000000),
]


def upgrade() -> None:
    op.create_table(
        "reference_models",
        sa.Column("model_id", sa.Text(), nullable=False),
        sa.Column("workload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("model_id"),
    )
    op.create_table(
        "reference_api_key_tiers",
        sa.Column("tier", sa.Text(), nullable=False),
        sa.Column("requests_per_minute", sa.Integer(), nullable=False),
        sa.Column("tokens_per_day", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("tier"),
    )

    model_table = sa.table(
        "reference_models",
        sa.column("model_id", sa.Text()),
        sa.column("workload", sa.Text()),
    )
    op.bulk_insert(
        model_table,
        [{"model_id": model_id, "workload": workload} for model_id, workload in MODEL_ROWS],
    )

    tier_table = sa.table(
        "reference_api_key_tiers",
        sa.column("tier", sa.Text()),
        sa.column("requests_per_minute", sa.Integer()),
        sa.column("tokens_per_day", sa.Integer()),
    )
    op.bulk_insert(
        tier_table,
        [
            {
                "tier": tier,
                "requests_per_minute": rpm,
                "tokens_per_day": tpd,
            }
            for tier, rpm, tpd in KEY_TIER_ROWS
        ],
    )


def downgrade() -> None:
    op.drop_table("reference_api_key_tiers")
    op.drop_table("reference_models")
