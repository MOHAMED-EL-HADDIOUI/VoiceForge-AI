"""
Database models for Templates service
"""
from datetime import datetime
from typing import Dict, Any

from sqlalchemy import Boolean, Column, DateTime, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB

import sys
sys.path.append('../..')
from shared.database import Base


class TemplateModel(Base):
    """Template database model"""
    __tablename__ = 'templates'
    
    template_id = Column(String(128), primary_key=True, index=True)
    name = Column(String(200), nullable=False, index=True)
    description = Column(Text, nullable=False)
    category = Column(String(50), nullable=False, index=True)
    system_prompt = Column(Text, nullable=False)
    starter_messages = Column(JSONB, nullable=False, default=list)
    suggested_responses = Column(JSONB, nullable=False, default=list)
    voice_settings = Column(JSONB, nullable=False, default=dict)
    model_preferences = Column(JSONB, nullable=False, default=dict)
    template_metadata = Column("metadata", JSONB, nullable=False, default=dict)
    is_public = Column(Boolean, nullable=False, default=True)
    owner = Column(String(320), nullable=True, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Indexes for common queries
    __table_args__ = (
        Index('idx_category_public', 'category', 'is_public'),
        Index('idx_owner_category', 'owner', 'category'),
    )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'template_id': self.template_id,
            'name': self.name,
            'description': self.description,
            'category': self.category,
            'system_prompt': self.system_prompt,
            'starter_messages': self.starter_messages,
            'suggested_responses': self.suggested_responses,
            'voice_settings': self.voice_settings,
            'model_preferences': self.model_preferences,
            'metadata': self.template_metadata,
            'is_public': self.is_public,
            'owner': self.owner,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
