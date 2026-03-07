# SDK Contract

Shared TypeScript SDK location:
- `clients/sdk/typescript`

Main entry:
- `@voiceforge/sdk`

## Core APIs

1. `createVoiceForgeClient({ baseUrl, apiKey?, apiKeyId? })`
2. `client.sendConversationTurn(payload)`
3. `client.getConversation(conversationId)`
4. `client.streamConversation(options)`
5. `client.revokeKey({ api_key? / key_id? })`
6. `client.restoreKey({ api_key? / key_id? })`
7. `client.expireKey({ api_key? / key_id?, expires_at })`
8. `client.clearKeyExpiration({ api_key? / key_id? })`
9. `client.getKeyState({ api_key? / key_id? })`

Admin selector behavior:
- SDK selector payloads are normalized (`trim`/`strip`) and require at least one of `api_key` or `key_id`.
- Backend admin updates (`revoke`/`restore`/`expire`/`clear`) canonicalize rotated keys to `kid` identity, so selecting by `api_key` or `key_id` targets the same runtime policy entry.

Admin control endpoints (backend):
- `POST /v1/admin/keys/revoke`
- `POST /v1/admin/keys/restore`
- `POST /v1/admin/keys/expire`
- `DELETE /v1/admin/keys/expire`

User auth endpoints (backend):
- `GET /v1/auth/config`
- `POST /v1/auth/login`
- `POST /v1/auth/refresh`
- `POST /v1/auth/logout`
- `GET /v1/auth/me`
- `GET /v1/conversations`

## Auth

- Backend auth is enabled when `VOICEFORGE_API_KEYS` is set.
- Rotation-friendly records can be configured via `VOICEFORGE_API_KEY_RECORDS`:
  - Format: `kid:key=read|write|stream`
- Static revocation list: `VOICEFORGE_API_KEY_REVOKED`.
- Static expiration map: `VOICEFORGE_API_KEY_EXPIRES`.
- Optional scoped auth mapping via `VOICEFORGE_API_KEY_SCOPES`:
  - `read` -> conversation read endpoint
  - `write` -> conversation turn endpoint
  - `stream` -> websocket stream endpoint
- TypeScript SDK: set `apiKey` and optional `apiKeyId` in `createVoiceForgeClient(...)`.
- Python SDK: set `api_key` and optional `api_key_id` in `VoiceForgeClient(...)` or `AsyncVoiceForgeClient(...)`.
- Streaming auth:
  - TS SDK appends `api_key` and `api_key_id` query params for browser compatibility.
  - Python SDK sends `x-api-key` and optional `x-api-key-id` headers.
- Backend emits auth audit logs via logger `voiceforge.auth` with key fingerprints, not raw keys.

## Primary types

- `ConversationTurnRequest`
- `ConversationTurnResponse`
- `ConversationSession`
- `StreamEvent`
- `SwitchingStrategy`

## Web integration

`clients/web` imports SDK through path alias `@voiceforge/sdk` configured in:
- `clients/web/tsconfig.json`
- `clients/web/vite.config.ts`
