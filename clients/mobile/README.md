# VoiceForge Mobile (Expo)

React Native mobile client using Expo and the shared TypeScript SDK.

## Features

- Biometric authentication gate (`expo-local-authentication`)
- Conversation list + conversation detail navigation flow
- REST and WebSocket chat via `@voiceforge/sdk`
- Auto-reconnect stream handling with replay-safe request IDs
- Offline queue for outbound messages when network is unavailable
- Audio recording with `expo-av`
- Local push notifications for assistant responses (`expo-notifications`)
- AsyncStorage cache for conversation previews/messages

## Run

```bash
cd clients/mobile
npm install
npm run start
```

## EAS Build

```bash
cd clients/mobile
npm install
npm run eas:config
npm run eas:build:android
npm run eas:build:ios
```

Set `EXPO_TOKEN` in CI/CD for authenticated EAS builds.

## Environment

Set API endpoint via Expo env or edit `src/config.ts`:

- `EXPO_PUBLIC_API_BASE_URL=http://localhost:8080`

Use a reachable host IP for physical devices.
