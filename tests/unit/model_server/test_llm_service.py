from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[3]
LLM_SERVICE_PATH = ROOT / "Backend" / "model-server" / "llm"
if str(LLM_SERVICE_PATH) not in sys.path:
    sys.path.insert(0, str(LLM_SERVICE_PATH))

from voiceforge_model_llm.main import LLMSettings, create_app  # noqa: E402


def test_llm_models_and_chat_completion_mock() -> None:
    app = create_app(
        settings=LLMSettings(
            backend="mock",
            model_id="personaplex-7b-v1",
        )
    )
    with TestClient(app) as client:
        models_response = client.get("/v1/models")
        assert models_response.status_code == 200
        assert models_response.json()["data"][0]["id"] == "personaplex-7b-v1"

        completion_response = client.post(
            "/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "hello llm"}],
            },
        )
        assert completion_response.status_code == 200
        payload = completion_response.json()
        assert payload["object"] == "chat.completion"
        assert payload["model"] == "personaplex-7b-v1"
        assert payload["choices"][0]["message"]["role"] == "assistant"
        assert "hello llm" in payload["choices"][0]["message"]["content"]


def test_llm_streaming_requests_emit_sse_chunks() -> None:
    app = create_app(settings=LLMSettings(backend="mock"))
    with TestClient(app) as client:
        response = client.post(
            "/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "stream test"}],
                "stream": True,
            },
        )
        assert response.status_code == 200
        assert "text/event-stream" in response.headers.get("content-type", "")
        assert "chat.completion.chunk" in response.text
        assert "[DONE]" in response.text


def test_llm_metrics_include_core_counters() -> None:
    app = create_app(settings=LLMSettings(backend="mock"))
    with TestClient(app) as client:
        completion_response = client.post(
            "/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "batch metrics test"}],
            },
        )
        assert completion_response.status_code == 200

        metrics_response = client.get("/metrics")
        assert metrics_response.status_code == 200
        assert "llm_requests_total" in metrics_response.text
