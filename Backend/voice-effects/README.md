# Voice Effects

VoiceForge voice effects service provides professional audio processing with a variety of effects including normalization, reverb, echo, and more.

## Endpoints

- `GET /health/live`
- `GET /health/ready`
- `GET /metrics` (Prometheus text format)
- `GET /v1/effects` - List available effects
- `POST /v1/effects/apply` - Apply effects to audio

## Available Effects

- **normalize** - Audio normalization
- **reverb** - Room reverb effect
- **echo** - Echo/delay effect
- **fade_in** - Fade in effect
- **fade_out** - Fade out effect
- **pitch_shift** - Pitch shifting
- **time_stretch** - Time stretching without pitch change
- **noise_reduction** - Noise reduction
- **compression** - Dynamic range compression
- **equalizer** - Parametric equalizer

## Configuration

- `VOICEFORGE_VOICE_EFFECTS_PORT` - Service port (default: 8700)
- `VOICEFORGE_VOICE_EFFECTS_LOG_LEVEL` - Logging level
- `VOICEFORGE_VOICE_EFFECTS_MAX_AUDIO_SIZE_MB` - Maximum audio file size (default: 10MB)
- `VOICEFORGE_VOICE_EFFECTS_SAMPLE_RATE` - Audio sample rate (default: 24000)

## Audio Processing

- Input: Base64-encoded WAV audio
- Output: Processed Base64-encoded WAV audio
- Supports batch processing of multiple effects
