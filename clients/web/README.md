# VoiceForge Web (Production Frontend)

Production-ready voice-first conversation web app inspired by ChatGPT UX.

## Stack
- React 18 + TypeScript + Vite
- React Router 6 (protected routes)
- Tailwind CSS
- Zustand (persisted state)
- Axios (auth interceptors + refresh)
- WebSocket streaming (token-by-token responses)
- Web Audio API voice recording + waveform
- Browser SpeechSynthesis for TTS playback controls
- Vitest + React Testing Library + MSW
- ESLint + Prettier + Husky + lint-staged

## Features
- Auth flow: login/register/logout with protected chat routes
- Chat UX: centered thread, user right bubbles (blue), assistant left bubbles (gray), typing state
- Composer: text + send + hold-to-record voice button
- Voice recording: `getUserMedia` + waveform visualization + auto-send on release
- Streaming responses: WebSocket token streaming with optimistic user message updates
- Conversation history: searchable, virtualized sidebar list, deletion confirmation
- Message operations: edit, regenerate, copy
- Export: conversation as JSON or text
- Settings: voice selection, speech rate, pitch, API key override, theme mode
- Accessibility: ARIA labels, keyboard shortcuts, focus-safe modal components

## Keyboard Shortcuts
- `Enter`: send message
- `Shift+Enter`: newline
- `Ctrl+K`: new conversation
- `/`: focus conversation search

## Environment
Copy `.env.example` to `.env`.

```bash
cp .env.example .env
```

Variables:
- `VITE_API_BASE_URL` backend URL
- `VITE_REQUIRE_AUTH` require login before chat
- `VITE_API_KEY` optional static API key
- `VITE_API_KEY_ID` optional API key id

## Run
```bash
npm install
npm run dev
```

## Quality Gates
```bash
npm run lint
npm run typecheck
npm run test
npm run build
```

## Docker + Nginx
```bash
docker build -t voiceforge-web .
docker run -p 8080:80 voiceforge-web
```

## Architecture

### Component Hierarchy
```text
App
├── ErrorBoundary
├── BrowserRouter
│   ├── Public Routes
│   │   ├── LoginPage
│   │   └── RegisterPage
│   └── Protected Routes
│       └── AppShell
│           ├── Header
│           ├── Sidebar (virtualized conversation list)
│           └── Route Outlet
│               ├── ChatPage
│               │   ├── MessageList (virtualized)
│               │   └── Composer + VoiceButton
│               └── SettingsPage
└── Toaster
```

### Data Flow
```text
UI events -> Zustand store updates (optimistic) -> Axios/WebSocket services -> backend
       ^                                                        |
       |------------------------- persisted state --------------|
```

## API Integration Guide (VoiceForge Backend)
Required endpoints:
- `POST /v1/auth/login`
- `POST /v1/auth/register`
- `POST /v1/auth/refresh`
- `POST /v1/auth/logout`
- `GET /v1/conversations`
- `GET /v1/conversations/{conversation_id}`
- `DELETE /v1/conversations/{conversation_id}`
- `POST /v1/conversations/turn`
- `WS /v1/stream/{conversation_id}`

Notes:
- Access token is attached via axios request interceptor.
- 401 responses trigger automatic refresh flow once, then request replay.
- WebSocket stream events expected: `start`, `chunk`, `end`, `error`.
- Login/refresh payloads are expected in snake_case from backend (`access_token`, `expires_at`, etc.) and normalized in frontend.
- For auth to work, backend must set `VOICEFORGE_USER_AUTH_ENABLED=true`.
- To use MongoDB voice assets, backend must set:
  - `VOICEFORGE_VOICE_ASSETS_BACKEND=mongodb`
  - `VOICEFORGE_VOICE_ASSETS_MONGODB_URL=mongodb://localhost:27017`
  - `VOICEFORGE_VOICE_ASSETS_MONGODB_DATABASE=voiceforge`

## Security Notes
- Client-side sanitization with DOMPurify before send/update.
- CSRF token header support (`csrf_token` cookie -> `x-csrf-token`).
- Access session persisted using encrypted localStorage wrapper.
- Nginx includes CSP and baseline secure headers.

## CI/CD
GitHub Actions workflow: `.github/workflows/web-ci.yml`
- install
- lint
- typecheck
- test
- build
- preview deploy job placeholder for Vercel/Netlify integration

## Developer Onboarding Checklist
1. Install Node.js 22+
2. Copy env file and set backend URL
3. Run `npm install`
4. Run `npm run dev`
5. Validate with `npm run lint && npm run typecheck && npm run test`
6. Create branch and commit with passing checks
7. Open PR and verify GitHub Actions status
