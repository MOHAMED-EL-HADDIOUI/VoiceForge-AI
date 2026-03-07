"""
Database Indexing Strategy
Comprehensive indexing for optimal query performance
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import Index, text
from sqlalchemy.ext.asyncio import AsyncEngine


# Index naming convention:
# idx_{table}_{column(s)}_{type}
# Example: idx_users_email_unique, idx_conversations_created_at_btree


class IndexStrategy:
    """Database indexing strategy"""
    
    @staticmethod
    def create_user_indexes() -> list[str]:
        """Create indexes for user-related tables"""
        return [
            # Users table
            "CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);",
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_unique ON users(email) WHERE deleted_at IS NULL;",
            "CREATE INDEX IF NOT EXISTS idx_users_created_at ON users(created_at DESC);",
            "CREATE INDEX IF NOT EXISTS idx_users_organization_id ON users(organization_id);",
            "CREATE INDEX IF NOT EXISTS idx_users_status ON users(status) WHERE status != 'active';",
            
            # API keys table
            "CREATE INDEX IF NOT EXISTS idx_api_keys_user_id ON api_keys(user_id);",
            "CREATE INDEX IF NOT EXISTS idx_api_keys_key_hash ON api_keys(key_hash);",
            "CREATE INDEX IF NOT EXISTS idx_api_keys_expires_at ON api_keys(expires_at) WHERE expires_at IS NOT NULL;",
            "CREATE INDEX IF NOT EXISTS idx_api_keys_active ON api_keys(user_id, is_active) WHERE is_active = true;",
        ]
    
    @staticmethod
    def create_conversation_indexes() -> list[str]:
        """Create indexes for conversation-related tables"""
        return [
            # Conversations table
            "CREATE INDEX IF NOT EXISTS idx_conversations_user_id ON conversations(user_id);",
            "CREATE INDEX IF NOT EXISTS idx_conversations_created_at ON conversations(created_at DESC);",
            "CREATE INDEX IF NOT EXISTS idx_conversations_status ON conversations(status);",
            "CREATE INDEX IF NOT EXISTS idx_conversations_user_created ON conversations(user_id, created_at DESC);",
            
            # Messages table
            "CREATE INDEX IF NOT EXISTS idx_messages_conversation_id ON messages(conversation_id);",
            "CREATE INDEX IF NOT EXISTS idx_messages_created_at ON messages(created_at DESC);",
            "CREATE INDEX IF NOT EXISTS idx_messages_conversation_created ON messages(conversation_id, created_at DESC);",
            "CREATE INDEX IF NOT EXISTS idx_messages_role ON messages(role);",
        ]
    
    @staticmethod
    def create_voice_indexes() -> list[str]:
        """Create indexes for voice-related tables"""
        return [
            # Voice clones table
            "CREATE INDEX IF NOT EXISTS idx_voice_clones_user_id ON voice_clones(user_id);",
            "CREATE INDEX IF NOT EXISTS idx_voice_clones_created_at ON voice_clones(created_at DESC);",
            "CREATE INDEX IF NOT EXISTS idx_voice_clones_name ON voice_clones(name);",
            "CREATE INDEX IF NOT EXISTS idx_voice_clones_user_name ON voice_clones(user_id, name);",
            "CREATE INDEX IF NOT EXISTS idx_voice_clones_active ON voice_clones(user_id, is_active) WHERE is_active = true;",
            
            # Voice synthesis logs table
            "CREATE INDEX IF NOT EXISTS idx_voice_synthesis_logs_voice_clone_id ON voice_synthesis_logs(voice_clone_id);",
            "CREATE INDEX IF NOT EXISTS idx_voice_synthesis_logs_created_at ON voice_synthesis_logs(created_at DESC);",
            "CREATE INDEX IF NOT EXISTS idx_voice_synthesis_logs_user_id ON voice_synthesis_logs(user_id);",
        ]
    
    @staticmethod
    def create_template_indexes() -> list[str]:
        """Create indexes for template-related tables"""
        return [
            # Templates table
            "CREATE INDEX IF NOT EXISTS idx_templates_user_id ON conversation_templates(user_id);",
            "CREATE INDEX IF NOT EXISTS idx_templates_category ON conversation_templates(category);",
            "CREATE INDEX IF NOT EXISTS idx_templates_created_at ON conversation_templates(created_at DESC);",
            "CREATE INDEX IF NOT EXISTS idx_templates_is_public ON conversation_templates(is_public) WHERE is_public = true;",
            "CREATE INDEX IF NOT EXISTS idx_templates_user_category ON conversation_templates(user_id, category);",
        ]
    
    @staticmethod
    def create_collaboration_indexes() -> list[str]:
        """Create indexes for collaboration-related tables"""
        return [
            # Collaboration rooms table
            "CREATE INDEX IF NOT EXISTS idx_collab_rooms_owner_id ON collaboration_rooms(owner_id);",
            "CREATE INDEX IF NOT EXISTS idx_collab_rooms_created_at ON collaboration_rooms(created_at DESC);",
            "CREATE INDEX IF NOT EXISTS idx_collab_rooms_status ON collaboration_rooms(status);",
            
            # Room participants table
            "CREATE INDEX IF NOT EXISTS idx_room_participants_room_id ON room_participants(room_id);",
            "CREATE INDEX IF NOT EXISTS idx_room_participants_user_id ON room_participants(user_id);",
            "CREATE INDEX IF NOT EXISTS idx_room_participants_room_user ON room_participants(room_id, user_id);",
            "CREATE INDEX IF NOT EXISTS idx_room_participants_joined_at ON room_participants(joined_at DESC);",
            
            # Collaboration events table
            "CREATE INDEX IF NOT EXISTS idx_collab_events_room_id ON collaboration_events(room_id);",
            "CREATE INDEX IF NOT EXISTS idx_collab_events_user_id ON collaboration_events(user_id);",
            "CREATE INDEX IF NOT EXISTS idx_collab_events_created_at ON collaboration_events(created_at DESC);",
            "CREATE INDEX IF NOT EXISTS idx_collab_events_room_created ON collaboration_events(room_id, created_at DESC);",
        ]
    
    @staticmethod
    def create_analytics_indexes() -> list[str]:
        """Create indexes for analytics-related tables"""
        return [
            # Conversation metrics table
            "CREATE INDEX IF NOT EXISTS idx_conv_metrics_conversation_id ON conversation_metrics(conversation_id);",
            "CREATE INDEX IF NOT EXISTS idx_conv_metrics_user_id ON conversation_metrics(user_id);",
            "CREATE INDEX IF NOT EXISTS idx_conv_metrics_created_at ON conversation_metrics(created_at DESC);",
            "CREATE INDEX IF NOT EXISTS idx_conv_metrics_model_id ON conversation_metrics(model_id);",
            "CREATE INDEX IF NOT EXISTS idx_conv_metrics_user_created ON conversation_metrics(user_id, created_at DESC);",
        ]
    
    @staticmethod
    def create_full_text_indexes() -> list[str]:
        """Create full-text search indexes (PostgreSQL)"""
        return [
            # Conversations full-text search
            """
            CREATE INDEX IF NOT EXISTS idx_conversations_fts 
            ON conversations 
            USING gin(to_tsvector('english', title || ' ' || COALESCE(description, '')));
            """,
            
            # Messages full-text search
            """
            CREATE INDEX IF NOT EXISTS idx_messages_fts 
            ON messages 
            USING gin(to_tsvector('english', content));
            """,
            
            # Templates full-text search
            """
            CREATE INDEX IF NOT EXISTS idx_templates_fts 
            ON conversation_templates 
            USING gin(to_tsvector('english', name || ' ' || COALESCE(description, '')));
            """,
        ]
    
    @staticmethod
    def create_composite_indexes() -> list[str]:
        """Create composite indexes for common query patterns"""
        return [
            # User conversations by date
            "CREATE INDEX IF NOT EXISTS idx_conversations_user_date ON conversations(user_id, created_at DESC, status);",
            
            # Active API keys by user
            "CREATE INDEX IF NOT EXISTS idx_api_keys_user_active ON api_keys(user_id, is_active, expires_at) WHERE is_active = true;",
            
            # Voice clones by user and status
            "CREATE INDEX IF NOT EXISTS idx_voice_clones_user_status ON voice_clones(user_id, is_active, created_at DESC);",
            
            # Room participants by room and status
            "CREATE INDEX IF NOT EXISTS idx_room_participants_room_status ON room_participants(room_id, status, joined_at DESC);",
        ]
    
    @staticmethod
    def create_partial_indexes() -> list[str]:
        """Create partial indexes for filtered queries"""
        return [
            # Active users only
            "CREATE INDEX IF NOT EXISTS idx_users_active ON users(id, email) WHERE deleted_at IS NULL AND status = 'active';",
            
            # Public templates only
            "CREATE INDEX IF NOT EXISTS idx_templates_public ON conversation_templates(category, created_at DESC) WHERE is_public = true;",
            
            # Active voice clones only
            "CREATE INDEX IF NOT EXISTS idx_voice_clones_active_only ON voice_clones(user_id, name) WHERE is_active = true AND deleted_at IS NULL;",
            
            # Pending collaboration invites
            "CREATE INDEX IF NOT EXISTS idx_room_participants_pending ON room_participants(user_id, room_id) WHERE status = 'pending';",
        ]


async def create_all_indexes(engine: AsyncEngine) -> None:
    """
    Create all database indexes
    
    Args:
        engine: SQLAlchemy async engine
    """
    strategy = IndexStrategy()
    
    all_indexes = (
        strategy.create_user_indexes() +
        strategy.create_conversation_indexes() +
        strategy.create_voice_indexes() +
        strategy.create_template_indexes() +
        strategy.create_collaboration_indexes() +
        strategy.create_analytics_indexes() +
        strategy.create_composite_indexes() +
        strategy.create_partial_indexes()
    )
    
    # Add full-text indexes for PostgreSQL
    try:
        all_indexes += strategy.create_full_text_indexes()
    except Exception:
        # Skip if not PostgreSQL
        pass
    
    async with engine.begin() as conn:
        for index_sql in all_indexes:
            try:
                await conn.execute(text(index_sql))
            except Exception as exc:
                print(f"Failed to create index: {exc}")


async def analyze_tables(engine: AsyncEngine, tables: list[str] | None = None) -> None:
    """
    Analyze tables to update statistics
    
    Args:
        engine: SQLAlchemy async engine
        tables: List of table names (None for all tables)
    """
    async with engine.begin() as conn:
        if tables:
            for table in tables:
                await conn.execute(text(f"ANALYZE {table};"))
        else:
            await conn.execute(text("ANALYZE;"))


async def get_index_usage_stats(engine: AsyncEngine) -> list[dict[str, Any]]:
    """
    Get index usage statistics (PostgreSQL)
    
    Args:
        engine: SQLAlchemy async engine
    
    Returns:
        List of index usage statistics
    """
    query = text("""
        SELECT
            schemaname,
            tablename,
            indexname,
            idx_scan as scans,
            idx_tup_read as tuples_read,
            idx_tup_fetch as tuples_fetched,
            pg_size_pretty(pg_relation_size(indexrelid)) as size
        FROM pg_stat_user_indexes
        ORDER BY idx_scan ASC, pg_relation_size(indexrelid) DESC;
    """)
    
    async with engine.connect() as conn:
        result = await conn.execute(query)
        return [dict(row) for row in result]


async def find_missing_indexes(engine: AsyncEngine) -> list[dict[str, Any]]:
    """
    Find potentially missing indexes (PostgreSQL)
    
    Args:
        engine: SQLAlchemy async engine
    
    Returns:
        List of suggested indexes
    """
    query = text("""
        SELECT
            schemaname,
            tablename,
            attname as column_name,
            n_distinct,
            correlation
        FROM pg_stats
        WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
        AND n_distinct > 100
        AND correlation < 0.1
        ORDER BY n_distinct DESC
        LIMIT 20;
    """)
    
    async with engine.connect() as conn:
        result = await conn.execute(query)
        return [dict(row) for row in result]


# Example usage:
"""
from Backend.shared.database_indexes import (
    create_all_indexes,
    analyze_tables,
    get_index_usage_stats,
    find_missing_indexes,
)

# Create all indexes
await create_all_indexes(engine)

# Analyze tables
await analyze_tables(engine)

# Get index usage stats
stats = await get_index_usage_stats(engine)
for stat in stats:
    print(f"{stat['indexname']}: {stat['scans']} scans, {stat['size']}")

# Find missing indexes
missing = await find_missing_indexes(engine)
for suggestion in missing:
    print(f"Consider index on {suggestion['tablename']}.{suggestion['column_name']}")
"""
