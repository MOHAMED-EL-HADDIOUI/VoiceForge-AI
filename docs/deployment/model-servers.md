# Model Servers Deployment

## PersonaPlex Requirements
- NVIDIA GPU (A100 recommended for benchmark targets)
- CUDA-compatible runtime for vLLM
- Model weights mounted at `PERSONAPLEX_MODEL_PATH`

## Docker
Build with runtime deps enabled:

```bash
docker build --build-arg INSTALL_RUNTIME_DEPS=true -t voiceforge-model-llm Backend/model-server/llm
```

## Runtime Flags
- `VOICEFORGE_MODEL_LLM_BACKEND=personaplex`
- `PERSONAPLEX_MODEL_PATH=/models/personaplex-7b-v1`
- `PERSONAPLEX_TENSOR_PARALLEL=1`
- `PERSONAPLEX_GPU_MEMORY_UTIL=0.90`
- `PERSONAPLEX_MAX_CONTEXT=16384`
- `PERSONAPLEX_TIMEOUT_SECONDS=60`

## Health and Metrics
- `GET /health/ready`
- `GET /metrics`
