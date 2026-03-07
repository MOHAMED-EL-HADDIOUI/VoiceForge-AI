"""
PersonaPlex Transformers Adapter
Uses transformers library directly (simpler alternative to vLLM)
"""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass
from typing import Any, AsyncIterator

from ..personaplex_loader import PersonaPlexModel

LOGGER = logging.getLogger("voiceforge.model_server.llm.personaplex_transformers")


def _extract_message_text(content: Any) -> str:
    """Extract text from message content"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str) and text.strip():
                    parts.append(text.strip())
            elif isinstance(item, str) and item.strip():
                parts.append(item.strip())
        return "\n".join(parts)
    return str(content or "")


def _build_prompt(messages: list[dict[str, Any]]) -> str:
    """Build prompt from messages"""
    rows: list[str] = []
    for entry in messages:
        role = str(entry.get("role", "user")).strip().lower() or "user"
        text = _extract_message_text(entry.get("content")).strip()
        rows.append(f"{role}: {text}")
    rows.append("assistant:")
    return "\n".join(rows)


def _estimate_tokens(text: str) -> int:
    """Estimate token count from text"""
    cleaned = text.strip()
    if not cleaned:
        return 0
    return max(1, len(cleaned.split()))


@dataclass(slots=True)
class StreamChunk:
    """Streaming chunk for compatibility with main service"""
    token_text: str
    index: int
    prompt_tokens: int
    completion_tokens: int
    finish_reason: str | None = None
    is_final: bool = False


@dataclass(slots=True)
class GenerationResult:
    """Generation result for compatibility with main service"""
    request_id: str
    text: str
    prompt_tokens: int
    completion_tokens: int
    finish_reason: str
    queue_time_seconds: float = 0.0
    generation_time_seconds: float = 0.0
    total_time_seconds: float = 0.0


class PersonaPlexTransformersAdapter:
    """Adapter using transformers library directly"""
    
    backend_name = "personaplex_transformers"
    
    def __init__(
        self,
        model_id: str,
        model_path: str,
        timeout_seconds: float = 60.0,
        device: str = "auto",
        load_in_8bit: bool = False,
        load_in_4bit: bool = False,
    ):
        self.model_id = model_id
        self.model_path = model_path
        self.timeout_seconds = timeout_seconds
        
        self._model = PersonaPlexModel(
            model_path=model_path,
            device=device,
            load_in_8bit=load_in_8bit,
            load_in_4bit=load_in_4bit,
        )
        
        self._startup_error: str | None = None
        self._total_requests = 0
        self._total_tokens = 0
    
    async def startup(self) -> None:
        """Load model"""
        LOGGER.info(f"personaplex_transformers_startup model_path={self.model_path}")
        try:
            await self._model.load()
            self._startup_error = None
            LOGGER.info("personaplex_transformers_ready")
        except Exception as exc:
            self._startup_error = str(exc)
            LOGGER.exception("personaplex_transformers_startup_failed")
            raise
    
    async def close(self) -> None:
        """Unload model"""
        self._model.unload()
    
    async def cancel(self, request_id: str) -> None:
        """Cancel request (not supported in transformers)"""
        pass
    
    def queue_depth(self) -> int:
        """Get queue depth (always 0 for transformers)"""
        return 0
    
    async def health(self) -> dict[str, Any]:
        """Get health status"""
        return {
            "status": "ready" if self._model.is_loaded else "loading",
            "model_loaded": self._model.is_loaded,
            "model_id": self.model_id,
            "model_path": self.model_path,
            "queue_depth": 0,
            "engine_running": self._model.is_loaded,
            "startup_error": self._startup_error,
            "gpu_memory_used_bytes": 0,
        }
    
    def get_metrics(self) -> dict[str, Any]:
        """Get metrics"""
        return {
            "gpu_memory_used_bytes": 0,
            "current_batch_size": 1,
            "total_requests": self._total_requests,
            "total_tokens_generated": self._total_tokens,
        }
    
    async def generate(
        self,
        *,
        messages: list[dict[str, Any]],
        request_id: str | None = None,
        temperature: float = 0.2,
        top_p: float = 0.95,
        top_k: int = 50,
        max_tokens: int = 512,
        presence_penalty: float = 0.0,
        frequency_penalty: float = 0.0,
        stop: list[str] | str | None = None,
        priority: int = 0,
        timeout_seconds: float | None = None,
    ) -> GenerationResult:
        """Generate completion"""
        normalized_request_id = request_id.strip() if isinstance(request_id, str) and request_id.strip() else str(uuid.uuid4())
        started = time.perf_counter()
        
        # Build prompt
        prompt = _build_prompt(messages)
        prompt_tokens = _estimate_tokens(prompt)
        
        # Prepare stop sequences
        stop_sequences: list[str] | None = None
        if isinstance(stop, str) and stop.strip():
            stop_sequences = [stop.strip()]
        elif isinstance(stop, list):
            stop_sequences = [str(item).strip() for item in stop if str(item).strip()]
        
        # Generate
        try:
            text = await self._model.generate(
                prompt=prompt,
                max_new_tokens=max_tokens,
                temperature=temperature,
                top_p=top_p,
                top_k=top_k,
                repetition_penalty=1.0 + presence_penalty,
                stop_sequences=stop_sequences,
            )
            
            completion_tokens = _estimate_tokens(text)
            total_time = time.perf_counter() - started
            
            self._total_requests += 1
            self._total_tokens += completion_tokens
            
            return GenerationResult(
                request_id=normalized_request_id,
                text=text,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                finish_reason="stop",
                queue_time_seconds=0.0,
                generation_time_seconds=total_time,
                total_time_seconds=total_time,
            )
        except Exception as exc:
            LOGGER.error(f"generation_failed: {exc}")
            raise
    
    async def stream_generate(
        self,
        *,
        messages: list[dict[str, Any]],
        request_id: str | None = None,
        temperature: float = 0.2,
        top_p: float = 0.95,
        top_k: int = 50,
        max_tokens: int = 512,
        presence_penalty: float = 0.0,
        frequency_penalty: float = 0.0,
        stop: list[str] | str | None = None,
        priority: int = 0,
        timeout_seconds: float | None = None,
    ) -> AsyncIterator[StreamChunk]:
        """Stream generation (simulated by splitting result)"""
        # Generate full result
        result = await self.generate(
            messages=messages,
            request_id=request_id,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            max_tokens=max_tokens,
            presence_penalty=presence_penalty,
            frequency_penalty=frequency_penalty,
            stop=stop,
            priority=priority,
            timeout_seconds=timeout_seconds,
        )
        
        # Simulate streaming by splitting into words
        words = result.text.split()
        for idx, word in enumerate(words):
            yield StreamChunk(
                token_text=word + " ",
                index=idx,
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                finish_reason=None,
                is_final=False,
            )
        
        # Final chunk
        yield StreamChunk(
            token_text="",
            index=len(words),
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
            finish_reason="stop",
            is_final=True,
        )
