"""
Repository pattern for Templates
Clean separation of data access logic
"""
from typing import List, Optional
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from .models import TemplateModel


class TemplateRepository:
    """Repository for template data access"""
    
    def __init__(self, db_session: AsyncSession):
        self.db = db_session
    
    async def create(self, template: TemplateModel) -> TemplateModel:
        """Create a new template"""
        self.db.add(template)
        await self.db.commit()
        await self.db.refresh(template)
        return template
    
    async def get_by_id(self, template_id: str) -> Optional[TemplateModel]:
        """Get template by ID"""
        result = await self.db.execute(
            select(TemplateModel).where(TemplateModel.template_id == template_id)
        )
        return result.scalar_one_or_none()
    
    async def list(
        self,
        category: Optional[str] = None,
        owner: Optional[str] = None,
        is_public: Optional[bool] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[TemplateModel]:
        """List templates with filters"""
        query = select(TemplateModel)
        
        conditions = []
        if category:
            conditions.append(TemplateModel.category == category)
        if owner:
            conditions.append(
                or_(
                    TemplateModel.owner == owner,
                    TemplateModel.is_public == True
                )
            )
        if is_public is not None:
            conditions.append(TemplateModel.is_public == is_public)
        
        if conditions:
            query = query.where(and_(*conditions))
        
        query = query.limit(limit).offset(offset).order_by(TemplateModel.created_at.desc())
        
        result = await self.db.execute(query)
        return list(result.scalars().all())
    
    async def update(self, template: TemplateModel) -> TemplateModel:
        """Update template"""
        await self.db.commit()
        await self.db.refresh(template)
        return template
    
    async def delete(self, template_id: str, owner: str) -> bool:
        """Delete template (only if owner matches)"""
        template = await self.get_by_id(template_id)
        if not template or template.owner != owner:
            return False
        
        await self.db.delete(template)
        await self.db.commit()
        return True
    
    async def count(
        self,
        category: Optional[str] = None,
        owner: Optional[str] = None
    ) -> int:
        """Count templates"""
        query = select(TemplateModel)
        
        conditions = []
        if category:
            conditions.append(TemplateModel.category == category)
        if owner:
            conditions.append(TemplateModel.owner == owner)
        
        if conditions:
            query = query.where(and_(*conditions))
        
        result = await self.db.execute(query)
        return len(list(result.scalars().all()))
    
    async def search(self, search_term: str, limit: int = 20) -> List[TemplateModel]:
        """Search templates by name or description"""
        query = select(TemplateModel).where(
            or_(
                TemplateModel.name.ilike(f"%{search_term}%"),
                TemplateModel.description.ilike(f"%{search_term}%")
            )
        ).limit(limit)
        
        result = await self.db.execute(query)
        return list(result.scalars().all())
