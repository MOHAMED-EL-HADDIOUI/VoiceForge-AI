# Voice Cloning

VoiceForge voice cloning service enables creation of custom voice profiles from audio samples using WavLM embeddings.

## Endpoints

- `GET /health/live`
- `GET /health/ready`
- `GET /metrics` (Prometheus text format)
- `POST /v1/voices/clone` - Create a voice profile from audio
- `GET /v1/voices` - List voice profiles
- `GET /v1/voices/{voice_id}` - Get voice profile details
- `DELETE /v1/voices/{voice_id}` - Delete a voice profile
- `POST /v1/voices/{voice_id}/synthesize` - Synthesize speech with cloned voice

## Configuration

- `VOICEFORGE_VOICE_CLONING_PORT` - Service port (default: 8500)
- `VOICEFORGE_VOICE_CLONING_LOG_LEVEL` - Logging level
- `VOICEFORGE_VOICE_ASSETS_BACKEND` - Storage backend: `sqlite` or `mongodb`
- `VOICEFORGE_VOICE_ASSETS_MONGODB_URL` - MongoDB connection string
- `VOICEFORGE_VOICE_ASSETS_MONGODB_DATABASE` - MongoDB database name

## Features

- Voice embedding extraction with WavLM
- Multi-language voice cloning support
- Synthesize speech with cloned voices
- SQLite or MongoDB storage backends

## Storage

- Default: SQLite (`artifacts/voice-cloning.db`)
- Optional: MongoDB for production deployments
