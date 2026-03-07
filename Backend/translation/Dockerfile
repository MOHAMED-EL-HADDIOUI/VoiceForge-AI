FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY voiceforge_translation ./voiceforge_translation

EXPOSE 8600

CMD ["uvicorn", "voiceforge_translation.main:app", "--host", "0.0.0.0", "--port", "8600"]
