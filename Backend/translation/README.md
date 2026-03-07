# Translation

VoiceForge translation service provides multi-language translation with automatic language detection.

## Endpoints

- `GET /health/live`
- `GET /health/ready`
- `GET /metrics` (Prometheus text format)
- `GET /v1/languages` - List supported languages
- `POST /v1/translate` - Translate text between languages
- `POST /v1/detect` - Detect language of text

## Supported Languages

The service supports 12+ languages including:
- English, Spanish, French, German, Italian, Portuguese
- Chinese, Japanese, Korean, Arabic, Russian, Hindi

## Configuration

- `VOICEFORGE_TRANSLATION_PORT` - Service port (default: 8600)
- `VOICEFORGE_TRANSLATION_LOG_LEVEL` - Logging level
- `VOICEFORGE_TRANSLATION_CACHE_TTL` - Cache TTL in seconds (default: 3600)

## Features

- Real-time text translation
- Automatic language detection
- Translation caching for performance
- Formatting preservation
