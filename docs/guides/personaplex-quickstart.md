# PersonaPlex Quickstart

## 1) Start LLM server
```bash
VOICEFORGE_MODEL_LLM_BACKEND=personaplex \\
PERSONAPLEX_MODEL_PATH=models/personaplex-7b-v1 \\
uvicorn voiceforge_model_llm.main:app --app-dir Backend/model-server/llm --host 0.0.0.0 --port 8001
```

## 2) Non-stream request
```bash
curl -X POST http://localhost:8001/v1/chat/completions \\
  -H "Content-Type: application/json" \\
  -d '{"model":"personaplex-7b-v1","messages":[{"role":"user","content":"Hello"}],"stream":false}'
```

## 3) Streaming request
```bash
curl -N -X POST http://localhost:8001/v1/chat/completions \\
  -H "Content-Type: application/json" \\
  -d '{"model":"personaplex-7b-v1","messages":[{"role":"user","content":"Write 3 bullet points"}],"stream":true}'
```

## 4) SDK usage
TypeScript and Python SDK examples are available in `docs/guides/sdk-usage.md`.
