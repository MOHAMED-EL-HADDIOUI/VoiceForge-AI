from __future__ import annotations

import asyncio
import json
import os
import subprocess
import time
from pathlib import Path

import httpx
import pytest


ROOT = Path(__file__).resolve().parents[2]
COMPOSE_FILE = ROOT / "infrastructure" / "docker" / "docker-compose.yml"


def _docker_available() -> bool:
    try:
        subprocess.run(
            ["docker", "version", "--format", "{{.Server.Version}}"],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=20,
        )
        subprocess.run(
            ["docker", "compose", "version"],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=20,
        )
        return True
    except Exception:
        return False


RUN_E2E = os.getenv("VOICEFORGE_RUN_E2E_GATEWAY", "").strip().lower() in {"1", "true", "yes"}
USE_REAL_MODELS = os.getenv("VOICEFORGE_E2E_USE_REAL_MODELS", "").strip().lower() in {"1", "true", "yes"}


pytestmark = pytest.mark.skipif(
    not RUN_E2E or not _docker_available(),
    reason="Set VOICEFORGE_RUN_E2E_GATEWAY=1 with Docker available to run gateway E2E smoke test.",
)


def _compose_env() -> dict[str, str]:
    env = os.environ.copy()
    if not USE_REAL_MODELS:
        env["VOICEFORGE_MODEL_LLM_BACKEND"] = "mock"
        env["VOICEFORGE_MODEL_ASR_BACKEND"] = "mock"
        env["VOICEFORGE_MODEL_TTS_BACKEND"] = "mock"
        env["VOICEFORGE_MODEL_LLM_ENABLE_MOCK_FALLBACK"] = "true"
        env["VOICEFORGE_MODEL_ASR_ENABLE_MOCK_FALLBACK"] = "true"
        env["VOICEFORGE_MODEL_TTS_ENABLE_MOCK_FALLBACK"] = "true"
    env.setdefault("VOICEFORGE_MODEL_LLM_INSTALL_RUNTIME_DEPS", "false")
    env.setdefault("VOICEFORGE_MODEL_ASR_INSTALL_RUNTIME_DEPS", "false")
    env.setdefault("VOICEFORGE_MODEL_TTS_INSTALL_RUNTIME_DEPS", "false")
    return env


def _compose_command(*parts: str) -> list[str]:
    return ["docker", "compose", "-f", str(COMPOSE_FILE), *parts]


def _wait_for_http(url: str, *, timeout_seconds: int = 180) -> None:
    deadline = time.time() + timeout_seconds
    last_error: Exception | None = None
    while time.time() < deadline:
        try:
            response = httpx.get(url, timeout=2.0)
            if response.status_code < 500:
                return
        except Exception as exc:  # pragma: no cover - retry loop
            last_error = exc
        time.sleep(1.0)
    if last_error is not None:
        raise RuntimeError(f"timed out waiting for {url}: {last_error}") from last_error
    raise RuntimeError(f"timed out waiting for {url}")


async def _collect_stream_events(
    *,
    conversation_id: str,
    message: str,
    max_events: int = 60,
) -> list[dict[str, object]]:
    try:
        import websockets
    except Exception as exc:  # pragma: no cover - environment dependent
        raise RuntimeError("websockets package is required for gateway e2e stream test") from exc

    events: list[dict[str, object]] = []
    uri = f"ws://127.0.0.1:8080/v1/stream/{conversation_id}"
    async with websockets.connect(uri, open_timeout=10, close_timeout=5) as ws:
        await ws.send(json.dumps({"message": message, "request_id": "e2e-stream-req-1"}))
        for _ in range(max_events):
            raw = await asyncio.wait_for(ws.recv(), timeout=15)
            payload = json.loads(raw)
            if isinstance(payload, dict):
                events.append(payload)
            if payload.get("event") == "end":
                break
    return events


def test_gateway_e2e_smoke() -> None:
    env = _compose_env()

    subprocess.run(
        _compose_command("down", "-v", "--remove-orphans"),
        cwd=ROOT,
        env=env,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    try:
        up = subprocess.run(
            _compose_command("up", "-d", "--build"),
            cwd=ROOT,
            env=env,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=900,
        )
        if up.returncode != 0:
            raise AssertionError(
                f"docker compose up failed\nSTDOUT:\n{up.stdout}\nSTDERR:\n{up.stderr}"
            )

        _wait_for_http("http://127.0.0.1:8080/health/live")
        _wait_for_http("http://127.0.0.1:8082/ping")
        _wait_for_http("http://127.0.0.1:8080/model/llm/health/ready")
        _wait_for_http("http://127.0.0.1:8080/model/asr/health/ready")
        _wait_for_http("http://127.0.0.1:8080/model/tts/health/ready")
        _wait_for_http("http://127.0.0.1:8080/analytics/health/ready")
        _wait_for_http("http://127.0.0.1:8080/billing/health/ready")

        turn_response = httpx.post(
            "http://127.0.0.1:8080/v1/conversations/turn",
            json={"message": "gateway e2e rest message"},
            headers={"x-customer-id": "e2e-customer-1"},
            timeout=20,
        )
        assert turn_response.status_code == 200, turn_response.text
        turn_payload = turn_response.json()
        conversation_id = str(turn_payload["conversation_id"])
        assert turn_payload["selected_models"]["conversation"]
        assert isinstance(turn_payload["response_text"], str)
        assert turn_payload["response_text"].strip()

        events = asyncio.run(
            _collect_stream_events(
                conversation_id=conversation_id,
                message="gateway e2e stream message",
            )
        )
        assert events
        assert events[0]["event"] == "start"
        assert any(event.get("event") == "chunk" for event in events)
        assert events[-1]["event"] == "end"

        analytics_recent = httpx.get(
            "http://127.0.0.1:8080/analytics/v1/metrics/conversations/recent?limit=50",
            timeout=20,
        )
        assert analytics_recent.status_code == 200, analytics_recent.text
        analytics_payload = analytics_recent.json()
        assert analytics_payload["count"] >= 1
        assert any(
            str(item.get("conversation_id")) == conversation_id
            for item in analytics_payload.get("items", [])
        )

        billing_usage = httpx.get(
            "http://127.0.0.1:8080/billing/v1/customer/usage",
            params={"customer_id": "e2e-customer-1", "limit": 50},
            timeout=20,
        )
        assert billing_usage.status_code == 200, billing_usage.text
        billing_usage_payload = billing_usage.json()
        assert billing_usage_payload["count"] >= 1

        # Health checks through gateway and admin endpoints.
        health_urls = [
            "http://127.0.0.1:8080/health/live",
            "http://127.0.0.1:8080/health/ready",
            "http://127.0.0.1:8080/model/llm/health/live",
            "http://127.0.0.1:8080/model/llm/health/ready",
            "http://127.0.0.1:8080/model/asr/health/live",
            "http://127.0.0.1:8080/model/asr/health/ready",
            "http://127.0.0.1:8080/model/tts/health/live",
            "http://127.0.0.1:8080/model/tts/health/ready",
            "http://127.0.0.1:8080/analytics/health/live",
            "http://127.0.0.1:8080/analytics/health/ready",
            "http://127.0.0.1:8080/billing/health/live",
            "http://127.0.0.1:8080/billing/health/ready",
            "http://127.0.0.1:8082/ping",
        ]
        for url in health_urls:
            response = httpx.get(url, timeout=10)
            assert response.status_code == 200, f"{url} -> {response.status_code}"

        metric_urls = [
            "http://127.0.0.1:8080/model/llm/metrics",
            "http://127.0.0.1:8080/model/asr/metrics",
            "http://127.0.0.1:8080/model/tts/metrics",
            "http://127.0.0.1:8080/analytics/metrics",
            "http://127.0.0.1:8080/billing/metrics",
            "http://127.0.0.1:8082/metrics",
        ]
        for url in metric_urls:
            response = httpx.get(url, timeout=10)
            assert response.status_code == 200, f"{url} -> {response.status_code}"
            assert response.text.strip(), f"{url} returned empty metrics payload"
    finally:
        subprocess.run(
            _compose_command("down", "-v", "--remove-orphans"),
            cwd=ROOT,
            env=env,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=300,
        )
