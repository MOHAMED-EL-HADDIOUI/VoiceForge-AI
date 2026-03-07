# @voiceforge/sdk

Official TypeScript SDK for VoiceForge AI.

## Install

```bash
npm install @voiceforge/sdk
```

## Usage

```ts
import { createVoiceForgeClient } from "@voiceforge/sdk";

const client = createVoiceForgeClient({ baseUrl: "http://localhost:8000" });
await client.login({ email: "user@example.com", password: "password" });
const conversations = await client.listConversations();
```
