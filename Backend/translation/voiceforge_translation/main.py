from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from threading import Lock
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
import httpx


LOGGER = logging.getLogger("voiceforge.translation")


def _configure_logging(level: str) -> None:
    resolved = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(level=resolved, format="%(asctime)s %(levelname)s %(name)s %(message)s")


SUPPORTED_LANGUAGES = {
    "en": "English", "es": "Spanish", "fr": "French", "de": "German",
    "it": "Italian", "pt": "Portuguese", "ru": "Russian", "ja": "Japanese",
    "ko": "Korean", "zh": "Chinese", "ar": "Arabic", "hi": "Hindi",
}


class TranslationSettings(BaseSettings):
    service_name: str = "voiceforge-translation"
    log_level: str = "INFO"
    backend: str = "mock"
    api_key: str = ""
    api_base_url: str = ""
    cache_enabled: bool = True
    cache_ttl_seconds: int = Field(default=3600, ge=60, le=86400)

    model_config = SettingsConfigDict(env_prefix="VOICEFORGE_TRANSLATION_", extra="ignore")


class TranslationRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    source_lang: str = Field(min_length=2, max_length=10)
    target_lang: str = Field(min_length=2, max_length=10)
    preserve_formatting: bool = True


class LanguageDetectionRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)


class TranslationCache:
    def __init__(self, ttl_seconds: int):
        self.ttl_seconds = ttl_seconds
        self.cache: dict[str, str] = {}
        self.lock = Lock()
    
    def _key(self, text: str, source: str, target: str) -> str:
        content = f"{source}:{target}:{text}"
        return hashlib.sha256(content.encode()).hexdigest()
    
    def get(self, text: str, source: str, target: str) -> str | None:
        with self.lock:
            return self.cache.get(self._key(text, source, target))
    
    def set(self, text: str, source: str, target: str, translation: str) -> None:
        with self.lock:
            self.cache[self._key(text, source, target)] = translation


class MockTranslator:
    async def translate(self, text: str, source: str, target: str) -> str:
        await asyncio.sleep(0.1)
        return f"[{source}→{target}] {text}"
    
    async def detect_language(self, text: str) -> dict[str, Any]:
        await asyncio.sleep(0.05)
        return {"language": "en", "confidence": 0.95}


@dataclass(slots=True)
class AppState:
    settings: TranslationSettings
    translator: MockTranslator
    cache: TranslationCache
    metrics_lock: Lock = field(default_factory=Lock)
    translations_total: int = 0
    cache_hits: int = 0
    detections_total: int = 0


def create_app(settings: TranslationSettings | None = None) -> FastAPI:
    resolved_settings = settings or TranslationSettings()
    _configure_logging(resolved_settings.log_level)
    
    state = AppState(
        settings=resolved_settings,
        translator=MockTranslator(),
        cache=TranslationCache(resolved_settings.cache_ttl_seconds),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        LOGGER.info("translation_service_started")
        try:
            yield
        finally:
            LOGGER.info("translation_service_stopped")

    app = FastAPI(
        title="VoiceForge Translation",
        version="0.1.0",
        description="Multi-language translation service",
        lifespan=lifespan,
    )
    app.state.container = state

    @app.get("/health/live")
    async def health_live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    async def health_ready() -> dict[str, str]:
        return {"status": "ready"}

    @app.get("/metrics", response_class=PlainTextResponse)
    async def metrics() -> str:
        with state.metrics_lock:
            translations = state.translations_total
            cache_hits = state.cache_hits
            detections = state.detections_total
        
        return f"""# HELP voiceforge_translations_total Total translations
# TYPE voiceforge_translations_total counter
voiceforge_translations_total {translations}
# HELP voiceforge_translation_cache_hits_total Cache hits
# TYPE voiceforge_translation_cache_hits_total counter
voiceforge_translation_cache_hits_total {cache_hits}
# HELP voiceforge_language_detections_total Language detections
# TYPE voiceforge_language_detections_total counter
voiceforge_language_detections_total {detections}
"""

    @app.get("/v1/languages")
    async def list_languages() -> dict[str, Any]:
        return {"languages": SUPPORTED_LANGUAGES}

    @app.post("/v1/translate")
    async def translate(payload: TranslationRequest) -> dict[str, Any]:
        if payload.source_lang not in SUPPORTED_LANGUAGES:
            raise HTTPException(status_code=400, detail=f"Unsupported source language: {payload.source_lang}")
        if payload.target_lang not in SUPPORTED_LANGUAGES:
            raise HTTPException(status_code=400, detail=f"Unsupported target language: {payload.target_lang}")
        
        # Check cache
        if state.settings.cache_enabled:
            cached = state.cache.get(payload.text, payload.source_lang, payload.target_lang)
            if cached:
                with state.metrics_lock:
                    state.cache_hits += 1
                return {
                    "translated_text": cached,
                    "source_lang": payload.source_lang,
                    "target_lang": payload.target_lang,
                    "cached": True,
                }
        
        # Translate
        translated = await state.translator.translate(payload.text, payload.source_lang, payload.target_lang)
        
        # Cache result
        if state.settings.cache_enabled:
            state.cache.set(payload.text, payload.source_lang, payload.target_lang, translated)
        
        with state.metrics_lock:
            state.translations_total += 1
        
        return {
            "translated_text": translated,
            "source_lang": payload.source_lang,
            "target_lang": payload.target_lang,
            "cached": False,
        }

    @app.post("/v1/detect")
    async def detect_language(payload: LanguageDetectionRequest) -> dict[str, Any]:
        result = await state.translator.detect_language(payload.text)
        
        with state.metrics_lock:
            state.detections_total += 1
        
        return result

    return app


app = create_app()
