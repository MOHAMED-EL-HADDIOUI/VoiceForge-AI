"""
OpenAPI Documentation Generator
Automatic API documentation with examples and schemas
"""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi


def customize_openapi(
    app: FastAPI,
    title: str,
    version: str,
    description: str | None = None,
    terms_of_service: str | None = None,
    contact: dict[str, str] | None = None,
    license_info: dict[str, str] | None = None,
    servers: list[dict[str, str]] | None = None,
    tags_metadata: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Customize OpenAPI schema
    
    Args:
        app: FastAPI application
        title: API title
        version: API version
        description: API description
        terms_of_service: Terms of service URL
        contact: Contact information
        license_info: License information
        servers: Server configurations
        tags_metadata: Tag metadata
    
    Returns:
        OpenAPI schema
    """
    if app.openapi_schema:
        return app.openapi_schema
    
    openapi_schema = get_openapi(
        title=title,
        version=version,
        description=description,
        routes=app.routes,
        terms_of_service=terms_of_service,
        contact=contact,
        license_info=license_info,
    )
    
    # Add servers
    if servers:
        openapi_schema["servers"] = servers
    
    # Add tags metadata
    if tags_metadata:
        openapi_schema["tags"] = tags_metadata
    
    # Add security schemes
    openapi_schema["components"]["securitySchemes"] = {
        "ApiKeyAuth": {
            "type": "apiKey",
            "in": "header",
            "name": "X-API-Key",
        },
        "BearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
        },
    }
    
    app.openapi_schema = openapi_schema
    return app.openapi_schema


def add_response_examples(
    schema: dict[str, Any],
    path: str,
    method: str,
    status_code: int,
    examples: dict[str, dict[str, Any]],
) -> None:
    """
    Add response examples to OpenAPI schema
    
    Args:
        schema: OpenAPI schema
        path: API path
        method: HTTP method
        status_code: Response status code
        examples: Response examples
    """
    if "paths" not in schema:
        return
    
    if path not in schema["paths"]:
        return
    
    if method.lower() not in schema["paths"][path]:
        return
    
    responses = schema["paths"][path][method.lower()].get("responses", {})
    
    if str(status_code) not in responses:
        return
    
    content = responses[str(status_code)].get("content", {})
    
    for content_type in content:
        if "examples" not in content[content_type]:
            content[content_type]["examples"] = {}
        
        content[content_type]["examples"].update(examples)


def generate_api_documentation(
    app: FastAPI,
    service_name: str,
    version: str,
    description: str,
    base_url: str = "http://localhost:8000",
) -> None:
    """
    Generate comprehensive API documentation
    
    Args:
        app: FastAPI application
        service_name: Service name
        version: API version
        description: Service description
        base_url: Base URL for API
    """
    
    # Contact information
    contact = {
        "name": "VoiceForge Support",
        "email": "support@voiceforge.ai",
        "url": "https://voiceforge.ai/support",
    }
    
    # License information
    license_info = {
        "name": "Proprietary",
        "url": "https://voiceforge.ai/license",
    }
    
    # Server configurations
    servers = [
        {
            "url": base_url,
            "description": "Development server",
        },
        {
            "url": base_url.replace("localhost", "staging.voiceforge.ai"),
            "description": "Staging server",
        },
        {
            "url": base_url.replace("localhost", "api.voiceforge.ai"),
            "description": "Production server",
        },
    ]
    
    # Tags metadata
    tags_metadata = [
        {
            "name": "health",
            "description": "Health check endpoints",
        },
        {
            "name": "models",
            "description": "Model information endpoints",
        },
        {
            "name": "inference",
            "description": "AI inference endpoints",
        },
        {
            "name": "admin",
            "description": "Administrative endpoints (requires authentication)",
        },
    ]
    
    # Customize OpenAPI
    def custom_openapi():
        return customize_openapi(
            app=app,
            title=f"VoiceForge {service_name} API",
            version=version,
            description=description,
            terms_of_service="https://voiceforge.ai/terms",
            contact=contact,
            license_info=license_info,
            servers=servers,
            tags_metadata=tags_metadata,
        )
    
    app.openapi = custom_openapi


# Common response examples

SUCCESS_RESPONSE_EXAMPLE = {
    "success": {
        "summary": "Successful response",
        "value": {
            "status": "success",
            "data": {},
        },
    },
}

ERROR_RESPONSE_EXAMPLES = {
    "validation_error": {
        "summary": "Validation error",
        "value": {
            "error": {
                "message": "Request validation failed",
                "type": "validation_error",
                "code": "invalid_request",
                "details": [
                    {
                        "loc": ["body", "field_name"],
                        "msg": "field required",
                        "type": "value_error.missing",
                    }
                ],
            }
        },
    },
    "authentication_error": {
        "summary": "Authentication error",
        "value": {
            "error": {
                "message": "Invalid API key",
                "type": "authentication_error",
                "code": "invalid_api_key",
            }
        },
    },
    "rate_limit_error": {
        "summary": "Rate limit exceeded",
        "value": {
            "error": {
                "message": "Rate limit exceeded",
                "type": "rate_limit_error",
                "code": "too_many_requests",
            }
        },
    },
    "server_error": {
        "summary": "Internal server error",
        "value": {
            "error": {
                "message": "Internal server error",
                "type": "internal_error",
                "code": "internal_error",
            }
        },
    },
}

# Model-specific examples

LLM_COMPLETION_REQUEST_EXAMPLE = {
    "basic": {
        "summary": "Basic completion request",
        "value": {
            "model": "personaplex-7b-v1",
            "messages": [
                {"role": "user", "content": "Hello, how are you?"}
            ],
            "temperature": 0.7,
            "max_tokens": 512,
        },
    },
    "conversation": {
        "summary": "Multi-turn conversation",
        "value": {
            "model": "personaplex-7b-v1",
            "messages": [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": "What is the capital of France?"},
                {"role": "assistant", "content": "The capital of France is Paris."},
                {"role": "user", "content": "What is its population?"},
            ],
            "temperature": 0.7,
            "max_tokens": 512,
        },
    },
}

LLM_COMPLETION_RESPONSE_EXAMPLE = {
    "success": {
        "summary": "Successful completion",
        "value": {
            "id": "chatcmpl-123456",
            "object": "chat.completion",
            "created": 1677652288,
            "model": "personaplex-7b-v1",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": "I'm doing well, thank you for asking!",
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 15,
                "total_tokens": 25,
            },
        },
    },
}

ASR_TRANSCRIPTION_REQUEST_EXAMPLE = {
    "json": {
        "summary": "JSON request with base64 audio",
        "value": {
            "model": "whisper-base",
            "audio": "base64_encoded_audio_data...",
            "language": "en",
        },
    },
}

ASR_TRANSCRIPTION_RESPONSE_EXAMPLE = {
    "success": {
        "summary": "Successful transcription",
        "value": {
            "text": "Hello, this is a test transcription.",
        },
    },
}

TTS_SYNTHESIS_REQUEST_EXAMPLE = {
    "basic": {
        "summary": "Basic synthesis request",
        "value": {
            "model": "tts_models/en/ljspeech/tacotron2-DDC",
            "input": "Hello, world!",
            "voice": "default",
        },
    },
    "advanced": {
        "summary": "Advanced synthesis with options",
        "value": {
            "model": "tts_models/en/ljspeech/tacotron2-DDC",
            "input": "Hello, world!",
            "voice": "alloy",
            "format": "wav",
            "sample_rate": 24000,
        },
    },
}


# Example usage:
"""
from fastapi import FastAPI
from Backend.shared.openapi_docs import (
    generate_api_documentation,
    LLM_COMPLETION_REQUEST_EXAMPLE,
    LLM_COMPLETION_RESPONSE_EXAMPLE,
    ERROR_RESPONSE_EXAMPLES,
)

app = FastAPI()

# Generate documentation
generate_api_documentation(
    app=app,
    service_name="LLM",
    version="1.0.0",
    description="PersonaPlex-7B language model inference service",
    base_url="http://localhost:8001",
)

# Add endpoint with examples
@app.post(
    "/v1/chat/completions",
    tags=["inference"],
    summary="Create chat completion",
    description="Generate a chat completion using PersonaPlex-7B",
    responses={
        200: {
            "description": "Successful completion",
            "content": {
                "application/json": {
                    "examples": LLM_COMPLETION_RESPONSE_EXAMPLE,
                }
            },
        },
        400: {
            "description": "Bad request",
            "content": {
                "application/json": {
                    "examples": ERROR_RESPONSE_EXAMPLES,
                }
            },
        },
    },
)
async def create_completion(request: ChatCompletionRequest):
    pass
"""
