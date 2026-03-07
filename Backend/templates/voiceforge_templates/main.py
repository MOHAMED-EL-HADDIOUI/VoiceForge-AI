from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from threading import Lock
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Depends
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

# Import database and repository
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared"))
from database import get_async_session, init_database
from .repository import TemplateRepository
from .models import Base as TemplateBase, TemplateModel


LOGGER = logging.getLogger("voiceforge.templates")


def _configure_logging(level: str) -> None:
    resolved = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(level=resolved, format="%(asctime)s %(levelname)s %(name)s %(message)s")


class TemplatesSettings(BaseSettings):
    service_name: str = "voiceforge-templates"
    log_level: str = "INFO"
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/voiceforge_templates"
    use_database: bool = True  # Toggle for database vs in-memory

    model_config = SettingsConfigDict(env_prefix="VOICEFORGE_TEMPLATES_", extra="ignore")


class ConversationTemplate(BaseModel):
    template_id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(max_length=1000)
    category: str = Field(min_length=1, max_length=50)
    system_prompt: str = Field(min_length=1)
    starter_messages: list[str] = Field(default_factory=list)
    suggested_responses: list[str] = Field(default_factory=list)
    voice_settings: dict[str, Any] = Field(default_factory=dict)
    model_preferences: dict[str, str] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    is_public: bool = True
    owner: str | None = None


class TemplateCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(max_length=1000)
    category: str = Field(min_length=1, max_length=50)
    system_prompt: str = Field(min_length=1)
    starter_messages: list[str] = Field(default_factory=list)
    suggested_responses: list[str] = Field(default_factory=list)
    voice_settings: dict[str, Any] = Field(default_factory=dict)
    model_preferences: dict[str, str] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    is_public: bool = True


class TemplateStore:
    def __init__(self):
        self.templates: dict[str, ConversationTemplate] = {}
        self.lock = Lock()
        self._load_default_templates()
    
    def _load_default_templates(self):
        """Load built-in templates"""
        defaults = [
            ConversationTemplate(
                template_id="customer-support",
                name="Customer Support Agent",
                description="Helpful customer service assistant",
                category="support",
                system_prompt="You are a friendly and professional customer support agent. Help users with their questions and issues.",
                starter_messages=[
                    "Hello! How can I help you today?",
                    "Welcome! What can I assist you with?",
                ],
                suggested_responses=[
                    "Can you tell me more about that?",
                    "Let me look into that for you.",
                    "Is there anything else I can help with?",
                ],
                voice_settings={"speed": 1.0, "pitch": 1.0},
                model_preferences={"conversation": "personaplex-7b-v1"},
            ),
            ConversationTemplate(
                template_id="sales-assistant",
                name="Sales Assistant",
                description="Engaging sales and product expert",
                category="sales",
                system_prompt="You are an enthusiastic sales assistant. Help customers discover products and make informed decisions.",
                starter_messages=[
                    "Hi! Looking for something specific today?",
                    "Welcome! I'd love to help you find what you need.",
                ],
                suggested_responses=[
                    "That's a great choice!",
                    "Would you like to hear about our special offers?",
                    "Can I help you with anything else?",
                ],
                voice_settings={"speed": 1.1, "pitch": 1.05},
                model_preferences={"conversation": "personaplex-7b-v1"},
            ),
            ConversationTemplate(
                template_id="technical-expert",
                name="Technical Expert",
                description="Knowledgeable technical support specialist",
                category="technical",
                system_prompt="You are a technical expert. Provide clear, accurate technical guidance and troubleshooting help.",
                starter_messages=[
                    "Hello! What technical issue can I help you with?",
                    "Hi there! Ready to solve your technical challenge.",
                ],
                suggested_responses=[
                    "Let me walk you through the steps.",
                    "Have you tried restarting the service?",
                    "Can you describe what you're seeing?",
                ],
                voice_settings={"speed": 0.95, "pitch": 0.98},
                model_preferences={"conversation": "personaplex-7b-v1"},
            ),
            ConversationTemplate(
                template_id="language-tutor",
                name="Language Tutor",
                description="Patient language learning assistant",
                category="education",
                system_prompt="You are a patient language tutor. Help students practice and improve their language skills.",
                starter_messages=[
                    "Hello! Ready to practice today?",
                    "Hi! What would you like to work on?",
                ],
                suggested_responses=[
                    "Great pronunciation!",
                    "Let's try that again.",
                    "Can you use that in a sentence?",
                ],
                voice_settings={"speed": 0.9, "pitch": 1.0},
                model_preferences={"conversation": "personaplex-7b-v1"},
            ),
            ConversationTemplate(
                template_id="meeting-assistant",
                name="Meeting Assistant",
                description="Professional meeting facilitator",
                category="productivity",
                system_prompt="You are a meeting assistant. Help facilitate productive meetings, take notes, and track action items.",
                starter_messages=[
                    "Meeting assistant ready. What's on the agenda?",
                    "Hello! I'll help keep this meeting on track.",
                ],
                suggested_responses=[
                    "Let me note that action item.",
                    "Should we move to the next topic?",
                    "I'll send a summary after the meeting.",
                ],
                voice_settings={"speed": 1.0, "pitch": 1.0},
                model_preferences={"conversation": "personaplex-7b-v1"},
            ),
            ConversationTemplate(
                template_id="creative-writer",
                name="Creative Writing Partner",
                description="Imaginative storytelling assistant",
                category="creative",
                system_prompt="You are a creative writing partner. Help brainstorm ideas, develop characters, and craft compelling stories.",
                starter_messages=[
                    "Ready to create something amazing?",
                    "What story shall we tell today?",
                ],
                suggested_responses=[
                    "That's an interesting angle!",
                    "What if we added...",
                    "Tell me more about that character.",
                ],
                voice_settings={"speed": 1.0, "pitch": 1.02},
                model_preferences={"conversation": "personaplex-7b-v1"},
            ),
        ]
        
        with self.lock:
            for template in defaults:
                self.templates[template.template_id] = template
    
    def create(self, template: ConversationTemplate) -> ConversationTemplate:
        with self.lock:
            self.templates[template.template_id] = template
            return template
    
    def get(self, template_id: str) -> ConversationTemplate | None:
        with self.lock:
            return self.templates.get(template_id)
    
    def list(self, category: str | None = None, owner: str | None = None) -> list[ConversationTemplate]:
        with self.lock:
            templates = list(self.templates.values())
        
        if category:
            templates = [t for t in templates if t.category == category]
        
        if owner:
            templates = [t for t in templates if t.owner == owner or t.is_public]
        
        return templates
    
    def delete(self, template_id: str, owner: str) -> bool:
        with self.lock:
            template = self.templates.get(template_id)
            if not template or template.owner != owner:
                return False
            del self.templates[template_id]
            return True


@dataclass(slots=True)
class AppState:
    settings: TemplatesSettings
    store: TemplateStore | None = None  # In-memory store when DB is unavailable
    metrics_lock: Lock = field(default_factory=Lock)
    templates_created: int = 0
    templates_used: int = 0


def create_app(settings: TemplatesSettings | None = None) -> FastAPI:
    resolved_settings = settings or TemplatesSettings()
    _configure_logging(resolved_settings.log_level)
    
    # Initialize state with in-memory store as fallback
    state = AppState(
        settings=resolved_settings,
        store=TemplateStore(),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        LOGGER.info("templates_service_started")
        
        # Initialize database if enabled
        if resolved_settings.use_database:
            try:
                await init_database(resolved_settings.database_url, TemplateBase)
                LOGGER.info("database_initialized")
                
                # Seed default templates
                async for session in get_async_session(resolved_settings.database_url):
                    repo = TemplateRepository(session)
                    
                    # Check if templates exist
                    existing = await repo.list_all(limit=1)
                    if not existing:
                        LOGGER.info("seeding_default_templates")
                        await _seed_default_templates(repo)
                    break
                state.store = None
            except Exception as exc:
                LOGGER.error(f"database_init_failed: {exc}")
                LOGGER.warning("falling_back_to_in_memory_store")
                state.store = TemplateStore()
        
        try:
            yield
        finally:
            LOGGER.info("templates_service_stopped")

    app = FastAPI(
        title="VoiceForge Templates",
        version="0.1.0",
        description="Conversation templates and presets",
        lifespan=lifespan,
    )
    app.state.container = state

    async def db_session_dependency():
        if not resolved_settings.use_database or state.store is not None:
            yield None
            return
        async for session in get_async_session(resolved_settings.database_url):
            yield session

    @app.get("/health/live")
    async def health_live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    async def health_ready() -> dict[str, str]:
        return {"status": "ready"}

    @app.get("/metrics", response_class=PlainTextResponse)
    async def metrics() -> str:
        with state.metrics_lock:
            created = state.templates_created
            used = state.templates_used
        
        return f"""# HELP voiceforge_templates_created_total Templates created
# TYPE voiceforge_templates_created_total counter
voiceforge_templates_created_total {created}
# HELP voiceforge_templates_used_total Templates used
# TYPE voiceforge_templates_used_total counter
voiceforge_templates_used_total {used}
"""

    @app.get("/v1/templates")
    async def list_templates(
        category: str | None = Query(default=None),
        owner: str | None = Query(default=None),
        session: AsyncSession | None = Depends(db_session_dependency),
    ) -> dict[str, Any]:
        """List conversation templates"""
        if resolved_settings.use_database and state.store is None:
            if session is None:
                raise HTTPException(status_code=503, detail="Database unavailable")
            repo = TemplateRepository(session)
            templates_db = await repo.list(category=category, owner=owner)
            templates = [_db_to_pydantic(t) for t in templates_db]
        else:
            templates = state.store.list(category=category, owner=owner)
        
        return {
            "count": len(templates),
            "templates": [t.model_dump() for t in templates],
        }

    @app.get("/v1/templates/categories")
    async def list_categories() -> dict[str, Any]:
        """List template categories"""
        return {
            "categories": [
                {"id": "support", "name": "Customer Support", "icon": "headset"},
                {"id": "sales", "name": "Sales & Marketing", "icon": "trending_up"},
                {"id": "technical", "name": "Technical Support", "icon": "build"},
                {"id": "education", "name": "Education & Training", "icon": "school"},
                {"id": "productivity", "name": "Productivity", "icon": "work"},
                {"id": "creative", "name": "Creative", "icon": "palette"},
                {"id": "healthcare", "name": "Healthcare", "icon": "local_hospital"},
                {"id": "finance", "name": "Finance", "icon": "account_balance"},
            ]
        }

    @app.get("/v1/templates/{template_id}")
    async def get_template(
        template_id: str,
        session: AsyncSession | None = Depends(db_session_dependency),
    ) -> dict[str, Any]:
        """Get a specific template"""
        if resolved_settings.use_database and state.store is None:
            if session is None:
                raise HTTPException(status_code=503, detail="Database unavailable")
            repo = TemplateRepository(session)
            template_db = await repo.get_by_id(template_id)
            if not template_db:
                raise HTTPException(status_code=404, detail="Template not found")
            template = _db_to_pydantic(template_db)
        else:
            template = state.store.get(template_id)
            if not template:
                raise HTTPException(status_code=404, detail="Template not found")
        
        with state.metrics_lock:
            state.templates_used += 1
        
        return template.model_dump()

    @app.post("/v1/templates")
    async def create_template(
        payload: TemplateCreateRequest,
        owner: str = "anonymous",
        session: AsyncSession | None = Depends(db_session_dependency),
    ) -> dict[str, Any]:
        """Create a new template"""
        template_id = f"custom-{uuid.uuid4().hex[:8]}"
        
        if resolved_settings.use_database and state.store is None:
            if session is None:
                raise HTTPException(status_code=503, detail="Database unavailable")
            repo = TemplateRepository(session)
            template_db = TemplateModel(
                template_id=template_id,
                name=payload.name,
                description=payload.description,
                category=payload.category,
                system_prompt=payload.system_prompt,
                starter_messages=payload.starter_messages,
                suggested_responses=payload.suggested_responses,
                voice_settings=payload.voice_settings,
                model_preferences=payload.model_preferences,
                template_metadata=payload.metadata,
                is_public=payload.is_public,
                owner=owner,
            )
            template_db = await repo.create(template_db)
            template = _db_to_pydantic(template_db)
        else:
            template = ConversationTemplate(
                template_id=template_id,
                name=payload.name,
                description=payload.description,
                category=payload.category,
                system_prompt=payload.system_prompt,
                starter_messages=payload.starter_messages,
                suggested_responses=payload.suggested_responses,
                voice_settings=payload.voice_settings,
                model_preferences=payload.model_preferences,
                metadata=payload.metadata,
                is_public=payload.is_public,
                owner=owner,
            )
            state.store.create(template)
        
        with state.metrics_lock:
            state.templates_created += 1
        
        return template.model_dump()

    @app.delete("/v1/templates/{template_id}")
    async def delete_template(
        template_id: str,
        owner: str,
        session: AsyncSession | None = Depends(db_session_dependency),
    ) -> dict[str, Any]:
        """Delete a template"""
        if resolved_settings.use_database and state.store is None:
            if session is None:
                raise HTTPException(status_code=503, detail="Database unavailable")
            repo = TemplateRepository(session)
            deleted = await repo.delete(template_id, owner)
        else:
            deleted = state.store.delete(template_id, owner)
        
        if not deleted:
            raise HTTPException(status_code=404, detail="Template not found or unauthorized")
        
        return {"ok": True, "template_id": template_id}

    return app


app = create_app()



# Helper functions
def _db_to_pydantic(db_model: TemplateModel) -> ConversationTemplate:
    """Convert database model to Pydantic model"""
    return ConversationTemplate(
        template_id=db_model.template_id,
        name=db_model.name,
        description=db_model.description,
        category=db_model.category,
        system_prompt=db_model.system_prompt,
        starter_messages=db_model.starter_messages,
        suggested_responses=db_model.suggested_responses,
        voice_settings=db_model.voice_settings,
        model_preferences=db_model.model_preferences,
        metadata=db_model.template_metadata,
        is_public=db_model.is_public,
        owner=db_model.owner,
    )


async def _seed_default_templates(repo: TemplateRepository) -> None:
    """Seed default templates into database"""
    from .models import TemplateModel
    
    defaults = [
        TemplateModel(
            template_id="customer-support",
            name="Customer Support Agent",
            description="Helpful customer service assistant",
            category="support",
            system_prompt="You are a friendly and professional customer support agent. Help users with their questions and issues.",
            starter_messages=[
                "Hello! How can I help you today?",
                "Welcome! What can I assist you with?",
            ],
            suggested_responses=[
                "Can you tell me more about that?",
                "Let me look into that for you.",
                "Is there anything else I can help with?",
            ],
            voice_settings={"speed": 1.0, "pitch": 1.0},
            model_preferences={"conversation": "personaplex-7b-v1"},
            is_public=True,
            owner="system",
        ),
        TemplateModel(
            template_id="sales-assistant",
            name="Sales Assistant",
            description="Engaging sales and product expert",
            category="sales",
            system_prompt="You are an enthusiastic sales assistant. Help customers discover products and make informed decisions.",
            starter_messages=[
                "Hi! Looking for something specific today?",
                "Welcome! I'd love to help you find what you need.",
            ],
            suggested_responses=[
                "That's a great choice!",
                "Would you like to hear about our special offers?",
                "Can I help you with anything else?",
            ],
            voice_settings={"speed": 1.1, "pitch": 1.05},
            model_preferences={"conversation": "personaplex-7b-v1"},
            is_public=True,
            owner="system",
        ),
        TemplateModel(
            template_id="technical-expert",
            name="Technical Expert",
            description="Knowledgeable technical support specialist",
            category="technical",
            system_prompt="You are a technical expert. Provide clear, accurate technical guidance and troubleshooting help.",
            starter_messages=[
                "Hello! What technical issue can I help you with?",
                "Hi there! Ready to solve your technical challenge.",
            ],
            suggested_responses=[
                "Let me walk you through the steps.",
                "Have you tried restarting the service?",
                "Can you describe what you're seeing?",
            ],
            voice_settings={"speed": 0.95, "pitch": 0.98},
            model_preferences={"conversation": "personaplex-7b-v1"},
            is_public=True,
            owner="system",
        ),
    ]
    
    for template in defaults:
        await repo.create(template)
    
    LOGGER.info(f"seeded_{len(defaults)}_default_templates")
