# PersonaPlex Endpoints

## `POST /v1/chat/completions`
OpenAI-compatible completion endpoint.

### Request
```json
{
  "model": "personaplex-7b-v1",
  "messages": [{"role": "user", "content": "Hello"}],
  "stream": false,
  "temperature": 0.2,
  "max_tokens": 256,
  "top_p": 0.95
}
```

### Non-stream Response
```json
{
  "id": "chatcmpl-...",
  "object": "chat.completion",
  "created": 1739920000,
  "model": "personaplex-7b-v1",
  "choices": [{"index": 0, "message": {"role": "assistant", "content": "..."}, "finish_reason": "stop"}],
  "usage": {"prompt_tokens": 10, "completion_tokens": 24, "total_tokens": 34}
}
```

### Streaming (SSE)
- `Content-Type: text/event-stream`
- Each event line starts with `data:`
- Final terminator: `data: [DONE]`

### Error Format
```json
{
  "error": {
    "message": "Rate limit exceeded",
    "type": "rate_limit_error",
    "code": "rate_limited"
  }
}
```

### Status Codes
- `400` invalid request
- `429` rate limited
- `503` model unavailable or timeout
- `500` internal server error
