from __future__ import annotations

import os

from voiceforge_sdk import VoiceForgeClient


def main() -> None:
    base_url = os.getenv("VOICEFORGE_BASE_URL", "http://localhost:8000")
    api_key = os.getenv("VOICEFORGE_API_KEY")

    client = VoiceForgeClient(base_url=base_url, api_key=api_key)
    try:
        response = client.send_conversation_turn(
            {
                "conversation_id": "example-podcast-generator",
                "message": "Draft a 3-minute podcast intro based on this topic and audience profile.",
                "preferred_models": {
                    "conversation": "personaplex-7b-v1",
                    "asr": "qwen3-asr-1.7b",
                    "tts": "voxtral-mini-realtime",
                },
                "switching_strategy": "gradual",
                "metadata": {
                    "example": "podcast-generator",
                    "source": "examples",
                },
            }
        )
    finally:
        client.close()

    print(response["response_text"])


if __name__ == "__main__":
    main()
