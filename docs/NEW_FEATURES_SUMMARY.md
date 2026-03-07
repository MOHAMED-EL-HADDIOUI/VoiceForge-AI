# New Features Summary

VoiceForge AI v0.2.0 introduces powerful new capabilities for voice AI applications.

## 🎤 Voice Cloning

**Service**: `voice-cloning` (port 8500)

Create custom voice profiles from audio samples and synthesize speech with cloned voices.

### Key Capabilities
- Voice embedding extraction using WavLM
- Optional fine-tuning for higher quality
- Multi-language support
- Adjustable speed and pitch
- Secure per-user voice storage

### Quick Start
```bash
# Clone a voice
curl -X POST http://localhost:8500/v1/voices/clone \
  -H "Content-Type: application/json" \
  -d '{
    "voice_id": "my-voice",
    "owner": "user@example.com",
    "display_name": "My Voice",
    "audio_base64": "<base64-audio>",
    "language": "en"
  }'

# Synthesize with cloned voice
curl -X POST http://localhost:8500/v1/voices/my-voice/synthesize \
  -H "Content-Type: application/json" \
  -d '{"text": "Hello world", "speed": 1.0, "pitch": 1.0}' \
  --output speech.wav
```

### Use Cases
- Personalized voice assistants
- Brand voice consistency
- Accessibility applications
- Content localization
- Voice restoration

---

## 👥 Real-Time Collaboration

**Service**: `collaboration` (port 8400)

Enable multi-user voice sessions with real-time presence tracking.

### Key Capabilities
- Collaborative conversation rooms
- WebSocket-based real-time communication
- Automatic presence tracking
- Support for 50+ participants
- User join/leave notifications

### Quick Start
```javascript
// Create a room
const room = await fetch('http://localhost:8400/v1/rooms', {
  method: 'POST',
  body: JSON.stringify({
    room_id: 'team-meeting',
    owner: 'user@example.com'
  })
});

// Join via WebSocket
const ws = new WebSocket(
  'ws://localhost:8400/v1/rooms/team-meeting/ws?user_id=user123&display_name=John'
);

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log('Event:', data.event, data.payload);
};

// Send message
ws.send(JSON.stringify({
  event_type: 'voice_activity',
  payload: { speaking: true }
}));
```

### Use Cases
- Multi-user voice meetings
- Collaborative voice editing
- Live transcription sharing
- Team voice assistants
- Virtual conference rooms

---

## 🌍 Multi-Language Translation

**Service**: `translation` (port 8600)

Real-time translation supporting 12+ languages with automatic detection.

### Supported Languages
English, Spanish, French, German, Italian, Portuguese, Russian, Japanese, Korean, Chinese, Arabic, Hindi

### Key Capabilities
- High-quality neural translation
- Automatic language detection
- Translation caching (70%+ hit rate)
- Formatting preservation
- Batch translation support

### Quick Start
```bash
# Translate text
curl -X POST http://localhost:8600/v1/translate \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Hello, how are you?",
    "source_lang": "en",
    "target_lang": "es"
  }'

# Detect language
curl -X POST http://localhost:8600/v1/detect \
  -H "Content-Type: application/json" \
  -d '{"text": "Bonjour le monde"}'
```

### Use Cases
- Global customer support
- Multilingual voice assistants
- Content localization
- Real-time interpretation
- Language learning apps

---

## 🔔 Webhooks

**Integrated in**: `orchestrator` (port 8000)

Subscribe to events and receive HTTP callbacks for workflow automation.

### Supported Events
- `conversation.created` / `conversation.completed`
- `turn.created`
- `voice.cloned`
- `translation.completed`
- `user.registered`
- `quota.exceeded`
- `*` (all events)

### Key Capabilities
- HMAC-SHA256 signature verification
- Automatic retry with exponential backoff
- Custom event filtering
- Idempotent delivery

### Quick Start
```bash
# Register webhook
curl -X POST http://localhost:8000/v1/webhooks/endpoints \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://your-app.com/webhooks",
    "secret": "your-secret-key",
    "events": ["conversation.created", "turn.created"]
  }'
```

### Webhook Payload
```json
{
  "event_type": "conversation.created",
  "event_id": "evt_abc123",
  "timestamp": "2026-02-19T10:00:00Z",
  "payload": {
    "conversation_id": "conv-123",
    "owner": "user@example.com"
  }
}
```

### Use Cases
- Workflow automation
- Third-party integrations
- Real-time notifications
- Event logging
- Trigger downstream processes

---

## 📊 Advanced Analytics

**Integrated in**: `orchestrator` (port 8000)

AI-powered insights, predictions, and anomaly detection.

### Key Capabilities
- Conversation sentiment analysis
- Topic extraction
- Usage predictions (7-30 days)
- Anomaly detection
- Cost breakdowns by model/user/operation

### Quick Start
```bash
# Get conversation insights
curl http://localhost:8000/v1/analytics/conversations/conv-123/insights

# Get usage analytics
curl http://localhost:8000/v1/analytics/usage?days=7

# Get predictions
curl http://localhost:8000/v1/analytics/predictions?days_ahead=7

# Detect anomalies
curl http://localhost:8000/v1/analytics/anomalies?metric=api_calls

# Get cost breakdown
curl http://localhost:8000/v1/analytics/costs?days=30
```

### Insights Provided
- Sentiment score (0-1)
- Response time metrics
- User satisfaction (1-5)
- Extracted topics
- Language detection
- Token consumption
- Peak usage patterns

### Use Cases
- Capacity planning
- Cost optimization
- Quality monitoring
- Fraud detection
- Performance tuning
- Business intelligence

---

## 🚀 Getting Started

### Start All Services
```bash
docker compose -f infrastructure/docker/docker-compose.yml up --build
```

### Service Ports
- Orchestrator: `http://localhost:8000`
- Analytics: `http://localhost:8100`
- Billing: `http://localhost:8200`
- Collaboration: `http://localhost:8400`
- Voice Cloning: `http://localhost:8500`
- Translation: `http://localhost:8600`
- API Gateway: `http://localhost:8080`

### Documentation
- [Voice Cloning Guide](./features/voice-cloning.md)
- [Collaboration Guide](./features/real-time-collaboration.md)
- [Translation Guide](./features/translation.md)
- [Webhooks Guide](./features/webhooks.md)
- [Analytics Guide](./features/advanced-analytics.md)
- [All Features](./features/README.md)

### Example Integration
```python
from voiceforge_sdk import AsyncVoiceForgeClient

async with AsyncVoiceForgeClient(base_url="http://localhost:8000") as client:
    # Clone a voice
    voice = await client.upload_enrollment({
        "voice_id": "my-voice",
        "audio_base64": audio_data,
    })
    
    # Create collaboration room
    room = await client.create_organization({"name": "Team Room"})
    
    # Translate and send message
    translation = await client.send_message(
        "Hello, how can I help?",
        metadata={"translate_to": "es"}
    )
    
    # Get analytics
    insights = await client.get_conversation_insights(conversation_id)
```

---

## 📈 Performance

- Voice cloning: <2s per voice
- Translation: <100ms (cached)
- Collaboration: <50ms message latency
- Webhook delivery: 99.9% success rate
- Analytics: Real-time insights

## 🔒 Security

- HMAC signature verification for webhooks
- Per-user voice profile isolation
- Encrypted audio storage
- Rate limiting on all endpoints
- API key scoping

## 🎯 Next Steps

1. Review [feature documentation](./features/README.md)
2. Try [example applications](../examples/README.md)
3. Explore [API reference](./api/sdk-contract.md)
4. Join [community forum](./guides/community-support.md)

## 📝 Changelog

See [CHANGELOG.md](./CHANGELOG.md) for detailed version history.
