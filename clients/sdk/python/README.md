# voiceforge-sdk

Official Python SDK for VoiceForge AI.

## Install

```bash
pip install voiceforge-sdk
```

## Usage

```python
from voiceforge_sdk import AsyncVoiceForgeClient

client = AsyncVoiceForgeClient(base_url="http://localhost:8000")
session = await client.login("user@example.com", "password")
conversations = await client.list_conversations()
```
