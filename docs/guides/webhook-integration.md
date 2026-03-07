# Webhook Integration Guide

VoiceForge can emit conversation lifecycle events through an external analytics/event bridge.

## Recommended Event Types

- `conversation.completed`
- `conversation.failed`
- `quota.warning`
- `platform.degraded`

## Suggested Payload Contract

```json
{
  "event": "conversation.completed",
  "conversation_id": "abc-123",
  "trace_id": "trace-xyz",
  "latency_ms": 842,
  "tokens_in": 53,
  "tokens_out": 204,
  "occurred_at": "2026-02-15T12:00:00Z"
}
```

## Delivery Strategy

- sign payloads with HMAC SHA-256
- retry with exponential backoff
- dead-letter after max retries
- keep idempotency key per event
