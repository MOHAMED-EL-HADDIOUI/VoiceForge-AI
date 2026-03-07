# Webhooks

Receive real-time notifications about events in your VoiceForge application.

## Overview

Webhooks allow you to subscribe to events and receive HTTP callbacks when those events occur. This enables you to build integrations and automate workflows.

## Supported Events

- `conversation.created` - New conversation started
- `conversation.completed` - Conversation ended
- `turn.created` - New turn in conversation
- `voice.cloned` - Voice profile created
- `translation.completed` - Translation finished
- `user.registered` - New user registered
- `quota.exceeded` - Usage quota exceeded
- `*` - All events (wildcard)

## Setup

### Register Webhook Endpoint

```bash
POST /v1/webhooks/endpoints
{
  "url": "https://your-app.com/webhooks/voiceforge",
  "secret": "your-webhook-secret-key",
  "events": ["conversation.created", "turn.created"]
}
```

Response:
```json
{
  "endpoint_id": "webhook-1",
  "url": "https://your-app.com/webhooks/voiceforge",
  "events": ["conversation.created", "turn.created"],
  "enabled": true
}
```

### List Endpoints

```bash
GET /v1/webhooks/endpoints
```

### Delete Endpoint

```bash
DELETE /v1/webhooks/endpoints/{endpoint_id}
```

## Webhook Payload

All webhooks include:

```json
{
  "event_type": "conversation.created",
  "event_id": "evt_abc123",
  "timestamp": "2026-02-19T10:00:00Z",
  "payload": {
    "conversation_id": "conv-123",
    "owner": "user@example.com",
    "created_at": "2026-02-19T10:00:00Z"
  }
}
```

## Security

### Signature Verification

All webhooks include an `X-Webhook-Signature` header with HMAC-SHA256 signature:

```python
import hmac
import hashlib

def verify_webhook(body: str, signature: str, secret: str) -> bool:
    expected = hmac.new(
        secret.encode(),
        body.encode(),
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)
```

### Best Practices

- Always verify signatures
- Use HTTPS endpoints only
- Implement idempotency using `event_id`
- Return 2xx status quickly
- Process events asynchronously
- Handle retries gracefully

## Retry Policy

- Failed webhooks are retried up to 3 times
- Exponential backoff: 2s, 4s, 8s
- 5xx errors trigger retries
- 4xx errors do not retry

## Example Implementation

### Express.js
```javascript
app.post('/webhooks/voiceforge', (req, res) => {
  const signature = req.headers['x-webhook-signature'];
  const body = JSON.stringify(req.body);
  
  if (!verifySignature(body, signature, SECRET)) {
    return res.status(401).send('Invalid signature');
  }
  
  const { event_type, payload } = req.body;
  
  // Process event asynchronously
  processEvent(event_type, payload);
  
  res.status(200).send('OK');
});
```

### FastAPI
```python
@app.post("/webhooks/voiceforge")
async def handle_webhook(request: Request):
    body = await request.body()
    signature = request.headers.get("x-webhook-signature")
    
    if not verify_signature(body.decode(), signature, SECRET):
        raise HTTPException(status_code=401)
    
    data = await request.json()
    
    # Process event
    await process_event(data["event_type"], data["payload"])
    
    return {"ok": True}
```

## Testing

Use the webhook testing endpoint to simulate events:

```bash
POST /v1/webhooks/test
{
  "endpoint_id": "webhook-1",
  "event_type": "conversation.created",
  "payload": {}
}
```

## Monitoring

Track webhook delivery metrics:
- Success rate
- Average latency
- Retry count
- Error types

Access via `/metrics` endpoint.
