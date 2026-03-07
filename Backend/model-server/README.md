# Model Server

VoiceForge model-server is split into three FastAPI microservices:

- `llm`: PersonaPlex chat completion endpoint (OpenAI-compatible)
- `asr`: Qwen3 speech transcription endpoint (OpenAI-compatible)
- `tts`: Voxtral speech synthesis endpoint (OpenAI-compatible)

Each service exposes:

- `GET /health/live`
- `GET /health/ready`
- `GET /metrics` (Prometheus text format)

## Service Ports

- LLM: `8001`
- ASR: `8002`
- TTS: `8003`

## Orchestrator Integration

The current orchestrator consumes OpenAI-compatible chat completions via:

- `POST /v1/chat/completions`
- `GET /v1/models`

Set orchestrator `.env`:

```powershell
VOICEFORGE_CONVERSATION_INFERENCE_MODE=openai_compatible
VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=http://model-llm:8001
VOICEFORGE_CONVERSATION_INFERENCE_CHAT_PATH=/v1/chat/completions
VOICEFORGE_CONVERSATION_INFERENCE_HEALTH_PATH=/v1/models
```

## Runtime Backends

Backends are environment-driven per service and can fallback to `mock` mode for CI/local safety:

- LLM: `VOICEFORGE_MODEL_LLM_BACKEND=personaplex|vllm|mock`
- ASR: `VOICEFORGE_MODEL_ASR_BACKEND=faster_whisper|mock`
- TTS: `VOICEFORGE_MODEL_TTS_BACKEND=onnxruntime|mock`

Model paths (host-local examples):

- PersonaPlex-7B: `D:/Files/personaplex-7b-v1`
- Qwen3-ASR-1.7B: `D:/Files/Qwen3-ASR-1.7B`
- Voxtral: `D:/Files/Voxtral-*`

## Notes

- Services are production-oriented (structured logs, graceful shutdown, readiness checks).
- Runtime libraries (`vllm`, `faster-whisper`, `onnxruntime`) are imported lazily so tests can run without GPU stacks.
- LLM backend accepts `personaplex` (alias of the vLLM runtime path using PersonaPlex model weights).
