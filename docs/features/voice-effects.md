# Voice Effects

Real-time audio processing with professional voice effects.

## Overview

The Voice Effects service provides real-time audio processing capabilities to enhance, modify, and transform voice recordings.

## Available Effects

### Pitch Shift
Shift pitch up or down by semitones.

**Parameters:**
- `semitones`: -12 to 12 (default: 0)

**Use Cases:**
- Voice disguise
- Gender transformation
- Creative audio production

### Speed Change
Adjust playback speed without affecting pitch.

**Parameters:**
- `speed`: 0.5 to 2.0 (default: 1.0)

**Use Cases:**
- Fast/slow playback
- Time compression
- Audio editing

### Reverb
Add room ambience and spatial effects.

**Parameters:**
- `room_size`: 0 to 1 (default: 0.5)
- `damping`: 0 to 1 (default: 0.5)

**Use Cases:**
- Studio production
- Podcast enhancement
- Virtual environments

### Echo
Create echo/delay effects.

**Parameters:**
- `delay_ms`: 50 to 1000 (default: 300)
- `decay`: 0 to 1 (default: 0.5)

**Use Cases:**
- Creative effects
- Voice enhancement
- Audio production

### Noise Reduction
Remove background noise.

**Parameters:**
- `strength`: 0 to 1 (default: 0.5)

**Use Cases:**
- Clean recordings
- Podcast production
- Call quality improvement

### Normalize
Balance audio levels.

**Parameters:**
- `target_level`: 0 to 1 (default: 0.9)

**Use Cases:**
- Consistent volume
- Professional audio
- Broadcasting

### Bass Boost
Enhance low frequencies.

**Parameters:**
- `gain_db`: 0 to 12 (default: 6)

**Use Cases:**
- Voice depth
- Audio enhancement
- Music production

### Treble Boost
Enhance high frequencies.

**Parameters:**
- `gain_db`: 0 to 12 (default: 6)

**Use Cases:**
- Voice clarity
- Presence boost
- Audio mastering

## API Usage

### List Available Effects
```bash
GET /v1/effects
```

Response:
```json
{
  "effects": [
    {
      "type": "pitch_shift",
      "description": "Shift pitch up or down",
      "params": {
        "semitones": {
          "type": "float",
          "range": [-12, 12],
          "default": 0
        }
      }
    }
  ]
}
```

### Apply Effects
```bash
POST /v1/effects/apply
{
  "audio_base64": "<base64-encoded-audio>",
  "effects": [
    {
      "type": "pitch_shift",
      "params": {"semitones": 2}
    },
    {
      "type": "reverb",
      "params": {"room_size": 0.7, "damping": 0.3}
    }
  ],
  "output_format": "wav"
}
```

## Effect Chains

Apply multiple effects in sequence:

```python
effects = [
    {"type": "noise_reduction", "params": {"strength": 0.7}},
    {"type": "normalize", "params": {"target_level": 0.9}},
    {"type": "bass_boost", "params": {"gain_db": 3}},
    {"type": "reverb", "params": {"room_size": 0.5, "damping": 0.5}},
]

response = requests.post(
    "http://localhost:8700/v1/effects/apply",
    json={
        "audio_base64": audio_base64,
        "effects": effects,
    }
)
```

## Configuration

```bash
VOICEFORGE_VOICE_EFFECTS_MAX_AUDIO_SIZE_MB=50
VOICEFORGE_VOICE_EFFECTS_SAMPLE_RATE=24000
```

## Performance

- Processing latency: <500ms for 5s audio
- Concurrent requests: 100+ RPS
- Max audio size: 50MB (configurable)
- Supported formats: WAV, MP3, FLAC

## Best Practices

1. **Order Matters**: Apply noise reduction first, effects last
2. **Subtle Changes**: Start with small parameter values
3. **Test Combinations**: Experiment with effect chains
4. **Monitor Quality**: Check output for artifacts
5. **Cache Results**: Store processed audio when possible

## Integration Example

```typescript
// React component
const applyVoiceEffects = async (audioBlob: Blob) => {
  const reader = new FileReader();
  reader.onload = async () => {
    const base64 = (reader.result as string).split(',')[1];
    
    const response = await fetch('http://localhost:8700/v1/effects/apply', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        audio_base64: base64,
        effects: [
          { type: 'noise_reduction', params: { strength: 0.5 } },
          { type: 'normalize', params: { target_level: 0.9 } },
        ],
      }),
    });
    
    const processedBlob = await response.blob();
    const url = URL.createObjectURL(processedBlob);
    const audio = new Audio(url);
    audio.play();
  };
  reader.readAsDataURL(audioBlob);
};
```

## Use Cases

- **Podcast Production**: Enhance audio quality
- **Voice Assistants**: Apply brand-specific voice characteristics
- **Gaming**: Real-time voice transformation
- **Content Creation**: Professional audio effects
- **Accessibility**: Improve speech clarity
- **Entertainment**: Creative voice effects
