# Voice Cloning

Create custom voice profiles from audio samples for personalized speech synthesis.

## Features

### Voice Profile Creation
- Clone voices from audio samples
- Extract voice embeddings
- Optional fine-tuning
- Multi-language support

### Custom Synthesis
- Generate speech with cloned voices
- Adjustable speed and pitch
- High-quality output
- Low-latency inference

## API Endpoints

### Clone Voice
```bash
POST /v1/voices/clone
{
  "voice_id": "my-voice-001",
  "owner": "user@example.com",
  "display_name": "My Custom Voice",
  "audio_base64": "<base64-encoded-audio>",
  "language": "en",
  "metadata": {}
}
```

### List Voices
```bash
GET /v1/voices?owner=user@example.com
```

### Synthesize with Cloned Voice
```bash
POST /v1/voices/{voice_id}/synthesize
{
  "text": "Hello, this is my cloned voice!",
  "speed": 1.0,
  "pitch": 1.0
}
```

### Delete Voice
```bash
DELETE /v1/voices/{voice_id}?owner=user@example.com
```

## Requirements

### Audio Samples
- Format: WAV, MP3, or FLAC
- Duration: 3-60 seconds
- Quality: 16kHz+ sample rate
- Content: Clear speech, minimal background noise

### Best Practices
- Use multiple samples for better quality
- Include varied intonation
- Avoid music or overlapping speech
- Record in quiet environment

## Configuration

```bash
VOICEFORGE_VOICE_CLONING_STORAGE_PATH=artifacts/voice-clones
VOICEFORGE_VOICE_CLONING_MAX_AUDIO_SIZE_MB=50
VOICEFORGE_VOICE_CLONING_MIN_AUDIO_DURATION_SECONDS=3.0
VOICEFORGE_VOICE_CLONING_EMBEDDING_MODEL=wavlm-base-plus
VOICEFORGE_VOICE_CLONING_ENABLE_FINE_TUNING=false
VOICEFORGE_VOICE_CLONING_FINE_TUNE_STEPS=1000
```

## Use Cases

- Personalized voice assistants
- Brand voice consistency
- Accessibility applications
- Content localization
- Voice restoration
- Character voices for games/media
