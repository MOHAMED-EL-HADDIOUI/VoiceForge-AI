# Troubleshooting

## Gateway returns 502

- check model-server health endpoints through Traefik:
  - `/model/llm/health/ready`
  - `/model/asr/health/ready`
  - `/model/tts/health/ready`
- inspect Traefik metrics and Loki logs for upstream timeouts

## High latency

- verify `voiceforge-application` dashboard p95/p99
- inspect model router failover events
- check GPU utilization and memory pressure

## Authentication failures

- inspect `auth_http` logs in Loki
- verify key revocation/expiration state via `/v1/admin/keys/state`

## Streaming disconnect loops

- validate websocket path `/v1/stream/{conversation_id}`
- check client retry cap and request_id replay behavior
