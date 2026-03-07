FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Optional runtime dependency for real Voxtral ONNX serving:
# docker build --build-arg INSTALL_RUNTIME_DEPS=true ...
ARG INSTALL_RUNTIME_DEPS=false
RUN if [ "$INSTALL_RUNTIME_DEPS" = "true" ]; then pip install --no-cache-dir "onnxruntime-gpu>=1.19.0"; fi

COPY voiceforge_model_tts /app/voiceforge_model_tts

EXPOSE 8003

CMD ["uvicorn", "voiceforge_model_tts.main:app", "--host", "0.0.0.0", "--port", "8003"]
