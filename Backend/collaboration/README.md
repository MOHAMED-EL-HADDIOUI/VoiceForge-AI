# Collaboration

VoiceForge collaboration service provides real-time multi-user voice sessions with WebSocket-based communication.

## Endpoints

- `GET /health/live`
- `GET /health/ready`
- `GET /metrics` (Prometheus text format)
- `POST /v1/rooms` - Create a collaboration room
- `GET /v1/rooms/{room_id}` - Get room details
- `GET /v1/rooms/{room_id}/participants` - List room participants
- `WS /v1/rooms/{room_id}/ws` - WebSocket connection for real-time communication

## Configuration

- `VOICEFORGE_COLLABORATION_PORT` - Service port (default: 8400)
- `VOICEFORGE_COLLABORATION_LOG_LEVEL` - Logging level
- `VOICEFORGE_COLLABORATION_DATABASE_URL` - PostgreSQL connection string
- `VOICEFORGE_COLLABORATION_MAX_PARTICIPANTS` - Maximum participants per room (default: 50)

## Storage

- Primary: PostgreSQL for room and participant persistence
- In-memory fallback for local development
