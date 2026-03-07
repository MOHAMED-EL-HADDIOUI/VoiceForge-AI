from __future__ import annotations

import asyncio
import sys
import types
from pathlib import Path

from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[3]
LLM_SERVICE_PATH = ROOT / "Backend" / "model-server" / "llm"
if str(LLM_SERVICE_PATH) not in sys.path:
    sys.path.insert(0, str(LLM_SERVICE_PATH))

from voiceforge_model_llm.adapters.personaplex import (  # noqa: E402
    PersonaPlexAdapter,
    PersonaPlexTimeoutError,
)
from voiceforge_model_llm.main import LLMSettings, create_app  # noqa: E402


class _FakeChoice:
    def __init__(self, text: str, token_ids: list[int], finish_reason: str | None = None) -> None:
        self.text = text
        self.token_ids = token_ids
        self.finish_reason = finish_reason


class _FakeOutput:
    def __init__(self, text: str, token_ids: list[int], finished: bool, finish_reason: str | None = None) -> None:
        self.outputs = [_FakeChoice(text=text, token_ids=token_ids, finish_reason=finish_reason)]
        self.finished = finished


def _install_fake_vllm(monkeypatch, *, engine_factory):
    class FakeArgs:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class FakeSamplingParams:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class FakeEngineClass:
        @staticmethod
        def from_engine_args(args):
            return engine_factory(args)

    fake_vllm = types.SimpleNamespace(
        AsyncEngineArgs=FakeArgs,
        AsyncLLMEngine=FakeEngineClass,
        SamplingParams=FakeSamplingParams,
    )
    monkeypatch.setitem(sys.modules, "vllm", fake_vllm)


def test_personaplex_adapter_initialization(monkeypatch) -> None:
    captured: dict[str, object] = {}

    class FakeEngine:
        def get_num_unfinished_requests(self):
            return 0

        async def shutdown(self):
            return None

    def engine_factory(args):
        captured.update(args.kwargs)
        return FakeEngine()

    _install_fake_vllm(monkeypatch, engine_factory=engine_factory)

    adapter = PersonaPlexAdapter(model_id="personaplex-7b-v1", model_path="models/personaplex-7b-v1")
    asyncio.run(adapter.startup())

    assert adapter.is_ready()
    assert captured["model"] == "models/personaplex-7b-v1"

    asyncio.run(adapter.close())


def test_personaplex_generate_non_streaming(monkeypatch) -> None:
    class FakeEngine:
        def __init__(self):
            self._aborted: list[str] = []

        async def shutdown(self):
            return None

        def get_num_unfinished_requests(self):
            return 0

        def generate(self, prompt, sampling_params, request_id=None, priority=0):
            async def _iter():
                yield _FakeOutput("Hello", [1], False)
                yield _FakeOutput("Hello world", [1, 2], True, "stop")

            return _iter()

        def abort(self, request_id):
            self._aborted.append(request_id)

    _install_fake_vllm(monkeypatch, engine_factory=lambda args: FakeEngine())

    adapter = PersonaPlexAdapter(model_id="personaplex-7b-v1")
    asyncio.run(adapter.startup())

    result = asyncio.run(
        adapter.generate(
            messages=[{"role": "user", "content": "hello"}],
            max_tokens=32,
        )
    )

    assert result.text == "Hello world"
    assert result.completion_tokens >= 2
    assert result.finish_reason == "stop"

    metrics = adapter.get_metrics()
    assert metrics["total_requests"] >= 1
    assert metrics["total_tokens_generated"] >= 1

    asyncio.run(adapter.close())


def test_personaplex_timeout_handling(monkeypatch) -> None:
    class SlowEngine:
        async def shutdown(self):
            return None

        def get_num_unfinished_requests(self):
            return 1

        def abort(self, request_id):
            return None

        def generate(self, prompt, sampling_params, request_id=None, priority=0):
            async def _iter():
                await asyncio.sleep(0.1)
                yield _FakeOutput("late", [1], True, "stop")

            return _iter()

    _install_fake_vllm(monkeypatch, engine_factory=lambda args: SlowEngine())

    adapter = PersonaPlexAdapter(model_id="personaplex-7b-v1", timeout_seconds=0.01)
    asyncio.run(adapter.startup())

    try:
        asyncio.run(
            adapter.generate(
                messages=[{"role": "user", "content": "hello"}],
                max_tokens=8,
            )
        )
        assert False, "Expected PersonaPlexTimeoutError"
    except PersonaPlexTimeoutError:
        pass
    finally:
        asyncio.run(adapter.close())


def test_personaplex_health_check(monkeypatch) -> None:
    class FakeEngine:
        async def shutdown(self):
            return None

        def get_num_unfinished_requests(self):
            return 3

        def generate(self, prompt, sampling_params, request_id=None, priority=0):
            async def _iter():
                yield _FakeOutput("ok", [1], True, "stop")

            return _iter()

    _install_fake_vllm(monkeypatch, engine_factory=lambda args: FakeEngine())

    adapter = PersonaPlexAdapter(model_id="personaplex-7b-v1")
    asyncio.run(adapter.startup())

    payload = asyncio.run(adapter.health())
    assert payload["model_loaded"] is True
    assert payload["queue_depth"] == 3

    asyncio.run(adapter.close())


def test_personaplex_streaming_sse_format() -> None:
    app = create_app(settings=LLMSettings(backend="mock", model_id="personaplex-7b-v1"))
    with TestClient(app) as client:
        response = client.post(
            "/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": "hello stream"}],
                "stream": True,
            },
        )
        assert response.status_code == 200
        assert "text/event-stream" in response.headers.get("content-type", "")
        assert "chat.completion.chunk" in response.text
        assert "[DONE]" in response.text


def test_personaplex_cancellation_calls_abort(monkeypatch) -> None:
    class FakeEngine:
        def __init__(self):
            self.aborted: list[str] = []

        async def shutdown(self):
            return None

        def get_num_unfinished_requests(self):
            return 0

        def abort(self, request_id):
            self.aborted.append(request_id)

        def generate(self, prompt, sampling_params, request_id=None, priority=0):
            async def _iter():
                await asyncio.sleep(0.05)
                yield _FakeOutput("ok", [1], True, "stop")

            return _iter()

    engine = FakeEngine()
    _install_fake_vllm(monkeypatch, engine_factory=lambda args: engine)

    adapter = PersonaPlexAdapter(model_id="personaplex-7b-v1")
    asyncio.run(adapter.startup())
    asyncio.run(adapter.cancel("req-1"))

    assert "req-1" in engine.aborted
    asyncio.run(adapter.close())
