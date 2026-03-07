"""performance_indexes

Revision ID: 0003_performance_indexes
Revises: 0002_seed_launch_catalog
Create Date: 2026-02-15 23:40:00
"""
from __future__ import annotations

from alembic import op


revision = "0003_performance_indexes"
down_revision = "0002_seed_launch_catalog"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "idx_user_model_preferences_user_updated_at",
        "user_model_preferences",
        ["user_id", "updated_at"],
        unique=False,
    )
    op.create_index(
        "idx_user_model_preferences_workload_updated_at",
        "user_model_preferences",
        ["workload", "updated_at"],
        unique=False,
    )
    op.create_index(
        "idx_model_catalog_workload_enabled",
        "model_catalog",
        ["workload", "enabled"],
        unique=False,
    )
    op.create_index(
        "idx_api_key_catalog_tier_enabled",
        "api_key_catalog",
        ["tier", "enabled"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("idx_api_key_catalog_tier_enabled", table_name="api_key_catalog")
    op.drop_index("idx_model_catalog_workload_enabled", table_name="model_catalog")
    op.drop_index("idx_user_model_preferences_workload_updated_at", table_name="user_model_preferences")
    op.drop_index("idx_user_model_preferences_user_updated_at", table_name="user_model_preferences")
