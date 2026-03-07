# Meeting Transcriber Example

## Purpose

Starter flow for $(System.Collections.Hashtable.Name) demonstrations using the VoiceForge orchestrator endpoint.

## Run

`ash
cd clients/sdk/python
pip install -e .
cd ../../examples\meeting-transcriber
python app.py
`

Optional environment variables:

- VOICEFORGE_BASE_URL (default http://localhost:8000)
- VOICEFORGE_API_KEY

## Expected Result

The script sends one conversation turn and prints the model response.
