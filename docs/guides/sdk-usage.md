# SDK Usage Guide

## TypeScript SDK

```ts
import { createVoiceForgeClient } from "@voiceforge/sdk";

const client = createVoiceForgeClient({
  baseUrl: "http://localhost:8000",
  apiKey: process.env.VOICEFORGE_API_KEY,
});

const turn = await client.sendConversationTurn({
  message: "Hello VoiceForge",
});
console.log(turn.response_text);
```

### Streaming

```ts
const stop = client.streamConversation({
  conversationId: turn.conversation_id,
  message: "Continue",
  onEvent: (event) => console.log(event),
  onError: (error) => console.error(error),
  onClose: () => console.log("closed"),
});
```

## Python SDK

```py
from voiceforge_sdk import VoiceForgeClient

client = VoiceForgeClient(base_url="http://localhost:8000", api_key="dev-secret")
turn = client.send_conversation_turn(message="Hello VoiceForge")
print(turn.response_text)
```
