"""
Unit tests for voice effects service
"""
import base64
import wave
from io import BytesIO

import numpy as np
import pytest
from fastapi.testclient import TestClient

from voiceforge_voice_effects.main import create_app, VoiceEffectsSettings


def create_test_audio(duration_seconds: float = 1.0, sample_rate: int = 24000) -> bytes:
    """Create test audio WAV file"""
    num_samples = int(duration_seconds * sample_rate)
    # Generate sine wave
    t = np.linspace(0, duration_seconds, num_samples)
    audio = np.sin(2 * np.pi * 440 * t)  # 440 Hz tone
    audio_int16 = (audio * 32767).astype(np.int16)
    
    buffer = BytesIO()
    with wave.open(buffer, 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(audio_int16.tobytes())
    
    return buffer.getvalue()


@pytest.fixture
def client():
    settings = VoiceEffectsSettings(log_level="ERROR")
    app = create_app(settings)
    return TestClient(app)


@pytest.fixture
def test_audio_base64():
    audio_bytes = create_test_audio(duration_seconds=0.5)
    return base64.b64encode(audio_bytes).decode()


def test_health_endpoints(client):
    """Test health check endpoints"""
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_metrics_endpoint(client):
    """Test metrics endpoint"""
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "voiceforge_voice_effects_applied_total" in response.text


def test_list_effects(client):
    """Test listing available effects"""
    response = client.get("/v1/effects")
    assert response.status_code == 200
    
    data = response.json()
    assert "effects" in data
    assert len(data["effects"]) > 0
    
    # Check effect structure
    effect = data["effects"][0]
    assert "type" in effect
    assert "description" in effect
    assert "params" in effect


def test_apply_single_effect(client, test_audio_base64):
    """Test applying a single effect"""
    payload = {
        "audio_base64": test_audio_base64,
        "effects": [
            {"type": "normalize", "params": {"target_level": 0.8}}
        ],
        "output_format": "wav"
    }
    
    response = client.post("/v1/effects/apply", json=payload)
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"
    assert len(response.content) > 0


def test_apply_multiple_effects(client, test_audio_base64):
    """Test applying multiple effects in chain"""
    payload = {
        "audio_base64": test_audio_base64,
        "effects": [
            {"type": "normalize", "params": {"target_level": 0.9}},
            {"type": "bass_boost", "params": {"gain_db": 3}},
            {"type": "reverb", "params": {"room_size": 0.5, "damping": 0.5}},
        ],
        "output_format": "wav"
    }
    
    response = client.post("/v1/effects/apply", json=payload)
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"


def test_invalid_base64(client):
    """Test error handling for invalid base64"""
    payload = {
        "audio_base64": "not-valid-base64!!!",
        "effects": [{"type": "normalize", "params": {}}],
    }
    
    response = client.post("/v1/effects/apply", json=payload)
    assert response.status_code == 422


def test_missing_effects(client, test_audio_base64):
    """Test error handling for missing effects"""
    payload = {
        "audio_base64": test_audio_base64,
        "effects": [],
    }
    
    response = client.post("/v1/effects/apply", json=payload)
    assert response.status_code == 422


def test_audio_too_large(client):
    """Test error handling for oversized audio"""
    # Create large audio file
    large_audio = create_test_audio(duration_seconds=300.0)  # 5 minutes
    large_audio_base64 = base64.b64encode(large_audio).decode()
    
    payload = {
        "audio_base64": large_audio_base64,
        "effects": [{"type": "normalize", "params": {}}],
    }
    
    response = client.post("/v1/effects/apply", json=payload)
    assert response.status_code == 413


def test_pitch_shift_effect(client, test_audio_base64):
    """Test pitch shift effect"""
    payload = {
        "audio_base64": test_audio_base64,
        "effects": [
            {"type": "pitch_shift", "params": {"semitones": 2}}
        ],
    }
    
    response = client.post("/v1/effects/apply", json=payload)
    assert response.status_code == 200


def test_reverb_effect(client, test_audio_base64):
    """Test reverb effect"""
    payload = {
        "audio_base64": test_audio_base64,
        "effects": [
            {"type": "reverb", "params": {"room_size": 0.7, "damping": 0.3}}
        ],
    }
    
    response = client.post("/v1/effects/apply", json=payload)
    assert response.status_code == 200


def test_noise_reduction_effect(client, test_audio_base64):
    """Test noise reduction effect"""
    payload = {
        "audio_base64": test_audio_base64,
        "effects": [
            {"type": "noise_reduction", "params": {"strength": 0.6}}
        ],
    }
    
    response = client.post("/v1/effects/apply", json=payload)
    assert response.status_code == 200


def test_echo_effect(client, test_audio_base64):
    """Test echo effect"""
    payload = {
        "audio_base64": test_audio_base64,
        "effects": [
            {"type": "echo", "params": {"delay_ms": 250, "decay": 0.4}}
        ],
    }
    
    response = client.post("/v1/effects/apply", json=payload)
    assert response.status_code == 200


def test_metrics_update(client, test_audio_base64):
    """Test that metrics are updated after processing"""
    # Get initial metrics
    response = client.get("/metrics")
    initial_metrics = response.text
    
    # Apply effects
    payload = {
        "audio_base64": test_audio_base64,
        "effects": [
            {"type": "normalize", "params": {}},
            {"type": "bass_boost", "params": {"gain_db": 3}},
        ],
    }
    client.post("/v1/effects/apply", json=payload)
    
    # Check metrics updated
    response = client.get("/metrics")
    updated_metrics = response.text
    assert updated_metrics != initial_metrics
    assert "voiceforge_voice_effects_applied_total" in updated_metrics
