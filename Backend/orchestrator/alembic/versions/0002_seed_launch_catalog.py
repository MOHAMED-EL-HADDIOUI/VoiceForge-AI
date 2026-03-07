"""seed_launch_catalog

Revision ID: 0002_seed_launch_catalog
Revises: 0001_user_model_preferences
Create Date: 2026-02-15 00:30:00
"""
from __future__ import annotations

import hashlib

from alembic import op
import sqlalchemy as sa


revision = "0002_seed_launch_catalog"
down_revision = "0001_user_model_preferences"
branch_labels = None
depends_on = None


MODEL_ROWS = [
    ("personaplex-7b-v1", "conversation", 0.0020, True),
    ("personaplex-7b-lite", "conversation", 0.0012, True),
    ("personaplex-7b-fallback", "conversation", 0.0008, True),
    ("qwen3-asr-1.7b", "asr", 0.0006, True),
    ("voxtral-mini-realtime", "tts", 0.0009, True),
]

API_KEY_ROWS = [
    ("kid-bootstrap-admin", "voiceforge-bootstrap-admin", "admin|write|read|stream", "enterprise", True),
    ("kid-bootstrap-sdk", "voiceforge-bootstrap-sdk", "write|read|stream", "pro", True),
]


def _hash_api_key(raw_value: str) -> str:
    return hashlib.sha256(raw_value.encode("utf-8")).hexdigest()


def upgrade() -> None:
    op.create_table(
        "model_catalog",
        sa.Column("model_id", sa.Text(), nullable=False),
        sa.Column("workload", sa.Text(), nullable=False),
        sa.Column("unit_cost_usd", sa.Numeric(12, 6), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("model_id"),
    )
    op.create_index("idx_model_catalog_workload", "model_catalog", ["workload"], unique=False)
    model_table = sa.table(
        "model_catalog",
        sa.column("model_id", sa.Text()),
        sa.column("workload", sa.Text()),
        sa.column("unit_cost_usd", sa.Numeric(12, 6)),
        sa.column("enabled", sa.Boolean()),
    )
    op.bulk_insert(
        model_table,
        [
            {
                "model_id": model_id,
                "workload": workload,
                "unit_cost_usd": unit_cost_usd,
                "enabled": enabled,
            }
            for model_id, workload, unit_cost_usd, enabled in MODEL_ROWS
        ],
    )

    op.create_table(
        "api_key_catalog",
        sa.Column("kid", sa.Text(), nullable=False),
        sa.Column("api_key_hash", sa.Text(), nullable=False),
        sa.Column("scopes", sa.Text(), nullable=False),
        sa.Column("tier", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("kid"),
    )
    op.create_index("idx_api_key_catalog_tier", "api_key_catalog", ["tier"], unique=False)
    key_table = sa.table(
        "api_key_catalog",
        sa.column("kid", sa.Text()),
        sa.column("api_key_hash", sa.Text()),
        sa.column("scopes", sa.Text()),
        sa.column("tier", sa.Text()),
        sa.column("enabled", sa.Boolean()),
    )
    op.bulk_insert(
        key_table,
        [
            {
                "kid": kid,
                "api_key_hash": _hash_api_key(api_key),
                "scopes": scopes,
                "tier": tier,
                "enabled": enabled,
            }
            for kid, api_key, scopes, tier, enabled in API_KEY_ROWS
        ],
    )


def downgrade() -> None:
    op.drop_index("idx_api_key_catalog_tier", table_name="api_key_catalog")
    op.drop_table("api_key_catalog")
    op.drop_index("idx_model_catalog_workload", table_name="model_catalog")
    op.drop_table("model_catalog")
