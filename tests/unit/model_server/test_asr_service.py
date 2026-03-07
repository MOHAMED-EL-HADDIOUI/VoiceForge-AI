from __future__ import annotations

import base64
import sys
from pathlib import Path

from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[3]
ASR_SERVICE_PATH = ROOT / "Backend" / "model-server" / "asr"
if str(ASR_SERVICE_PATH) not in sys.path:
    sys.path.insert(0, str(ASR_SERVICE_PATH))

from voiceforge_model_asr.main import ASRSettings, create_app  # noqa: E402


def test_asr_transcription_json_mock() -> None:
    app = create_app(settings=ASRSettings(backend="mock", model_id="qwen3-asr-1.7b"))
    audio_payload = base64.b64encode(b"fake-wave-bytes").decode("utf-8")

    with TestClient(app) as client:
        response = client.post(
            "/v1/audio/transcriptions",
            json={"model": "qwen3-asr-1.7b", "audio": audio_payload, "language": "en"},
        )
        assert response.status_code == 200
        assert "transcribed" in response.json()["text"]


def test_asr_models_endpoint() -> None:
    app = create_app(settings=ASRSettings(backend="mock", model_id="qwen3-asr-1.7b"))
    with TestClient(app) as client:
        response = client.get("/v1/models")
        assert response.status_code == 200
        assert response.json()["data"][0]["id"] == "qwen3-asr-1.7b"


def test_asr_rejects_unsupported_content_type() -> None:
    app = create_app(settings=ASRSettings(backend="mock"))
    with TestClient(app) as client:
        response = client.post(
            "/v1/audio/transcriptions",
            content=b"raw-audio",
            headers={"content-type": "application/octet-stream"},
        )
        assert response.status_code == 415


def test_asr_metrics_include_batching_counters() -> None:
    app = create_app(settings=ASRSettings(backend="mock", batch_enabled=True, batch_window_ms=20))
    audio_payload = base64.b64encode(b"batch-bytes").decode("utf-8")
    with TestClient(app) as client:
        response = client.post(
            "/v1/audio/transcriptions",
            json={"model": "qwen3-asr-1.7b", "audio": audio_payload},
        )
        assert response.status_code == 200

        metrics_response = client.get("/metrics")
        assert metrics_response.status_code == 200
        assert "voiceforge_asr_batch_groups_total" in metrics_response.text
