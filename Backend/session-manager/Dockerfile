FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml /app/
COPY voiceforge_session /app/voiceforge_session

RUN pip install --no-cache-dir .

EXPOSE 8300

CMD ["uvicorn", "voiceforge_session.main:app", "--host", "0.0.0.0", "--port", "8300"]
