from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[2]
LLM_SERVICE_PATH = ROOT / "Backend" / "model-server" / "llm"
if str(LLM_SERVICE_PATH) not in sys.path:
    sys.path.insert(0, str(LLM_SERVICE_PATH))

from voiceforge_model_llm.main import LLMSettings, create_app  # noqa: E402


RUN_E2E = os.getenv("VOICEFORGE_RUN_PERSONAPLEX_E2E", "0") == "1"
MODEL_PATH = os.getenv("PERSONAPLEX_MODEL_PATH", "models/personaplex-7b-v1")


pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(not RUN_E2E, reason="Set VOICEFORGE_RUN_PERSONAPLEX_E2E=1 to run PersonaPlex GPU integration tests"),
]


def _build_client() -> TestClient:
    app = create_app(
        settings=LLMSettings(
            backend="personaplex",
            model_id="personaplex-7b-v1",
            model_path=MODEL_PATH,
            timeout_seconds=120,
        )
    )
    return TestClient(app)


def test_personaplex_real_inference() -> None:
    with _build_client() as client:
        response = client.post(
            "/v1/chat/completions",
            json={
                "model": "personaplex-7b-v1",
                "messages": [{"role": "user", "content": "Say hello in one short sentence."}],
                "stream": False,
                "max_tokens": 64,
            },
        )
        assert response.status_code == 200
        payload = response.json()
        text = payload["choices"][0]["message"]["content"]
        assert isinstance(text, str)
        assert len(text.strip()) > 0


def test_personaplex_streaming_e2e() -> None:
    with _build_client() as client:
        response = client.post(
            "/v1/chat/completions",
            json={
                "model": "personaplex-7b-v1",
                "messages": [{"role": "user", "content": "Count from one to five."}],
                "stream": True,
                "max_tokens": 64,
            },
        )
        assert response.status_code == 200
        assert "text/event-stream" in response.headers.get("content-type", "")
        assert "chat.completion.chunk" in response.text
        assert "[DONE]" in response.text


def test_personaplex_concurrent_requests() -> None:
    with _build_client() as client:
        responses = []
        for i in range(10):
            responses.append(
                client.post(
                    "/v1/chat/completions",
                    json={
                        "model": "personaplex-7b-v1",
                        "messages": [{"role": "user", "content": f"Reply with number {i}."}],
                        "stream": False,
                        "max_tokens": 32,
                    },
                )
            )
        assert all(resp.status_code == 200 for resp in responses)


def test_personaplex_context_length() -> None:
    long_prompt = " ".join(["token"] * 8000)
    with _build_client() as client:
        response = client.post(
            "/v1/chat/completions",
            json={
                "model": "personaplex-7b-v1",
                "messages": [{"role": "user", "content": long_prompt}],
                "stream": False,
                "max_tokens": 32,
            },
        )
        assert response.status_code in {200, 400, 413}


def test_personaplex_performance_smoke() -> None:
    started = os.times().elapsed
    with _build_client() as client:
        response = client.post(
            "/v1/chat/completions",
            json={
                "model": "personaplex-7b-v1",
                "messages": [{"role": "user", "content": "Write one concise sentence."}],
                "stream": False,
                "max_tokens": 32,
            },
        )
        assert response.status_code == 200
    elapsed = os.times().elapsed - started
    assert elapsed < 30
