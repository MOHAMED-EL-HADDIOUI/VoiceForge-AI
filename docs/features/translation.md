# Multi-Language Translation

Real-time translation service supporting 12+ languages for global voice applications.

## Supported Languages

- English (en)
- Spanish (es)
- French (fr)
- German (de)
- Italian (it)
- Portuguese (pt)
- Russian (ru)
- Japanese (ja)
- Korean (ko)
- Chinese (zh)
- Arabic (ar)
- Hindi (hi)

## Features

### Text Translation
- High-quality neural translation
- Formatting preservation
- Caching for performance
- Batch translation support

### Language Detection
- Automatic language identification
- Confidence scoring
- Multi-language text handling

## API Endpoints

### Translate Text
```bash
POST /v1/translate
{
  "text": "Hello, how are you?",
  "source_lang": "en",
  "target_lang": "es",
  "preserve_formatting": true
}
```

Response:
```json
{
  "translated_text": "Hola, ¿cómo estás?",
  "source_lang": "en",
  "target_lang": "es",
  "cached": false
}
```

### Detect Language
```bash
POST /v1/detect
{
  "text": "Bonjour le monde"
}
```

Response:
```json
{
  "language": "fr",
  "confidence": 0.98
}
```

### List Supported Languages
```bash
GET /v1/languages
```

## Configuration

```bash
VOICEFORGE_TRANSLATION_BACKEND=mock
VOICEFORGE_TRANSLATION_API_KEY=<your-api-key>
VOICEFORGE_TRANSLATION_API_BASE_URL=https://api.translator.com
VOICEFORGE_TRANSLATION_CACHE_ENABLED=true
VOICEFORGE_TRANSLATION_CACHE_TTL_SECONDS=3600
```

## Integration with Voice Services

### Translated Voice Conversations
```python
# Translate user input
translation = await translate(
    text=user_message,
    source_lang="en",
    target_lang="es"
)

# Generate voice response in target language
response = await conversation_inference(
    message=translation["translated_text"],
    language="es"
)
```

### Cross-Language Voice Cloning
Clone voices and synthesize in different languages while preserving voice characteristics.

## Performance

- Translation latency: <100ms (cached)
- Cache hit rate: ~70% typical
- Concurrent requests: 1000+ RPS
- Batch processing: Up to 100 texts

## Use Cases

- Global customer support
- Multilingual voice assistants
- Content localization
- Real-time interpretation
- Language learning applications
- International conferencing
