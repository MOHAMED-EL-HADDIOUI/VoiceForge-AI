# Changelog

All notable changes to VoiceForge AI will be documented in this file.

## [0.2.0] - 2026-02-19

### Added

#### Voice Cloning Service
- Custom voice profile creation from audio samples
- Voice embedding extraction with WavLM
- Fine-tuning support for voice models
- Multi-language voice synthesis
- Voice profile management API

#### Real-Time Collaboration
- Multi-user conversation rooms
- WebSocket-based real-time communication
- Presence tracking and participant management
- Support for up to 50 participants per room
- User join/leave notifications

#### Multi-Language Translation
- Support for 12+ languages
- Real-time text translation
- Automatic language detection
- Translation caching for performance
- Formatting preservation

#### Webhooks
- Event subscription system
- HMAC signature verification
- Automatic retry with exponential backoff
- Custom event filtering
- Support for conversation, voice, and translation events

#### Advanced Analytics
- AI-powered conversation insights
- Sentiment analysis and topic extraction
- Usage predictions and forecasting
- Anomaly detection
- Detailed cost breakdowns by model/user/operation

### Enhanced
- Updated docker-compose with new services
- Comprehensive feature documentation
- Extended API endpoints
- Improved monitoring and metrics

### Services Added
- `collaboration` (port 8400)
- `voice-cloning` (port 8500)
- `translation` (port 8600)

## [0.1.0] - 2026-01-15

### Initial Release

#### Core Platform
- FastAPI orchestrator service
- PersonaPlex-7B model integration
- Multi-model routing with failover
- Semantic caching
- Session management
- WebSocket streaming with replay

#### Model Services
- LLM model server (PersonaPlex)
- ASR model server (Qwen3)
- TTS model server (Voxtral)
- Micro-batching support
- OpenAI-compatible APIs

#### Infrastructure
- Docker Compose setup
- Kubernetes manifests
- Terraform modules (AWS/GCP)
- Monitoring stack (Prometheus, Grafana, Loki)

#### Services
- Analytics service
- Billing service with Stripe
- Session manager
- API gateway (Traefik)

#### Client SDKs
- Python SDK
- TypeScript SDK
- React web client
- React Native mobile app

#### Documentation
- API documentation
- Deployment guides
- Architecture docs
- Example applications
