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
                "conversation_id": "example-meeting-transcriber",
                "message": "Summarize the meeting transcript and list owner/action/date items.",
                "preferred_models": {
                    "conversation": "personaplex-7b-v1",
                    "asr": "qwen3-asr-1.7b",
                    "tts": "voxtral-mini-realtime",
                },
                "switching_strategy": "gradual",
                "metadata": {
                    "example": "meeting-transcriber",
                    "source": "examples",
                },
            }
        )
    finally:
        client.close()

    print(response["response_text"])


if __name__ == "__main__":
    main()
