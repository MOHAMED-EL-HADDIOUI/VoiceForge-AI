# Help Center FAQ

## Product and API

### What does VoiceForge AI provide?
VoiceForge orchestrates conversation, ASR, and TTS model services through a single API contract.

### How do I start quickly?
1. Run local stack with Docker Compose.
2. Call `POST /v1/conversations/turn`.
3. Use the web console for interactive testing.

### Does VoiceForge support API key scopes?
Yes. Use scoped keys for `read`, `write`, `stream`, and `admin` operations.

## Performance

### How do I reduce latency?
Enable semantic cache and model-service batching, then tune thresholds in staging.

### How do I validate scale?
Run `tests/load/k6/realistic_voice_workload.js` and monitor `voiceforge-performance-deep-dive` dashboard.

## Billing and Plans

### Which plans are available?
Free, Pro, and Enterprise tiers are supported through the billing service.

### Can we set custom usage controls?
Yes. Combine plan quotas with key-level permissions and organization policy.

## Support

### Where do we report incidents?
Use your ticketing queue and include trace IDs from API responses.

### Is there a community channel?
Yes. Launch includes Discord onboarding for developer Q&A and release notes.
