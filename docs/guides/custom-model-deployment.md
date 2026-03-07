# Custom Model Deployment Guide

## Goal

Deploy additional LLM/ASR/TTS backends behind the model-server OpenAI-compatible interfaces.

## Steps

1. Add model weights to shared storage:
   - local: mounted volume in `infrastructure/docker/docker-compose.yml`
   - cloud: S3/GCS bucket provisioned by Terraform
2. Configure model-server env vars:
   - `VOICEFORGE_MODEL_LLM_MODEL_PATH`
   - `VOICEFORGE_MODEL_ASR_MODEL_PATH`
   - `VOICEFORGE_MODEL_TTS_MODEL_PATH`
3. Register model ID in orchestrator routing:
   - `VOICEFORGE_MODEL_ROUTER_CONVERSATION_CANDIDATES`
   - `VOICEFORGE_MODEL_ROUTER_PRICES`
4. Validate health:
   - `/model/llm/health/ready`
   - `/model/asr/health/ready`
   - `/model/tts/health/ready`
5. Run smoke tests:
   - `pytest -q tests/integration/test_e2e_gateway.py`

## Rollback

- remove new candidate from router env vars
- redeploy orchestrator
- keep model-server running for forensic diagnostics
