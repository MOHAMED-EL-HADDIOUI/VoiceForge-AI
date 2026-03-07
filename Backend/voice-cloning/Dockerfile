FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY voiceforge_voice_cloning ./voiceforge_voice_cloning

EXPOSE 8500

CMD ["uvicorn", "voiceforge_voice_cloning.main:app", "--host", "0.0.0.0", "--port", "8500"]
