# Real-Time Collaboration

VoiceForge now supports real-time collaboration features for multi-user voice conversations.

## Features

### Collaborative Rooms
- Create shared conversation rooms
- Real-time presence tracking
- Multi-participant voice sessions
- WebSocket-based communication

### Presence System
- Live participant list
- User join/leave notifications
- Activity status tracking
- Automatic timeout handling

## API Endpoints

### Create Room
```bash
POST /v1/rooms
{
  "room_id": "room-123",
  "conversation_id": "conv-456",
  "owner": "user@example.com",
  "metadata": {}
}
```

### Join Room (WebSocket)
```
ws://localhost:8400/v1/rooms/{room_id}/ws?user_id=user123&display_name=John
```

### Get Participants
```bash
GET /v1/rooms/{room_id}/participants
```

## WebSocket Events

### User Joined
```json
{
  "event": "user_joined",
  "room_id": "room-123",
  "user_id": "user123",
  "display_name": "John",
  "timestamp": "2026-02-19T10:00:00Z"
}
```

### User Left
```json
{
  "event": "user_left",
  "room_id": "room-123",
  "user_id": "user123",
  "timestamp": "2026-02-19T10:05:00Z"
}
```

### Custom Events
```json
{
  "event_type": "voice_activity",
  "payload": {
    "speaking": true,
    "volume": 0.8
  }
}
```

## Configuration

```bash
VOICEFORGE_COLLABORATION_REDIS_URL=redis://localhost:6379/0
VOICEFORGE_COLLABORATION_MAX_ROOM_PARTICIPANTS=50
VOICEFORGE_COLLABORATION_PRESENCE_TTL_SECONDS=30
VOICEFORGE_COLLABORATION_ROOM_TTL_SECONDS=86400
```

## Use Cases

- Multi-user voice meetings
- Collaborative voice editing
- Live transcription sharing
- Team voice assistants
- Virtual conference rooms
