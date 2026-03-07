from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[3]
TTS_SERVICE_PATH = ROOT / "Backend" / "model-server" / "tts"
if str(TTS_SERVICE_PATH) not in sys.path:
    sys.path.insert(0, str(TTS_SERVICE_PATH))

from voiceforge_model_tts.main import TTSSettings, create_app  # noqa: E402


def test_tts_speech_returns_wav_mock() -> None:
    app = create_app(settings=TTSSettings(backend="mock", model_id="voxtral-mini-realtime"))
    with TestClient(app) as client:
        response = client.post(
            "/v1/audio/speech",
            json={"model": "voxtral-mini-realtime", "input": "hello from tts", "voice": "alloy"},
        )
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("audio/wav")
        assert response.content.startswith(b"RIFF")


def test_tts_accepts_voice_cloning_payload_fields() -> None:
    app = create_app(settings=TTSSettings(backend="mock", model_id="voxtral-mini-realtime"))
    with TestClient(app) as client:
        response = client.post(
            "/v1/audio/speech",
            json={
                "model": "voxtral-mini-realtime",
                "input": "voice clone sample",
                "speaker_embedding": [0.1, 0.2, 0.3, 0.4],
                "sample_rate": 16000,
            },
        )
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("audio/wav")
        assert response.content.startswith(b"RIFF")


def test_tts_rejects_non_wav_format() -> None:
    app = create_app(settings=TTSSettings(backend="mock"))
    with TestClient(app) as client:
        response = client.post(
            "/v1/audio/speech",
            json={"input": "hello", "format": "mp3"},
        )
        assert response.status_code == 400


def test_tts_models_endpoint() -> None:
    app = create_app(settings=TTSSettings(backend="mock", model_id="voxtral-mini-realtime"))
    with TestClient(app) as client:
        response = client.get("/v1/models")
        assert response.status_code == 200
        assert response.json()["data"][0]["id"] == "voxtral-mini-realtime"


def test_tts_metrics_include_batching_counters() -> None:
    app = create_app(settings=TTSSettings(backend="mock", batch_enabled=True, batch_window_ms=20))
    with TestClient(app) as client:
        response = client.post(
            "/v1/audio/speech",
            json={"input": "batch metrics test"},
        )
        assert response.status_code == 200

        metrics_response = client.get("/metrics")
        assert metrics_response.status_code == 200
        assert "voiceforge_tts_batch_groups_total" in metrics_response.text
