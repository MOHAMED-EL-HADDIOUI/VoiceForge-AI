FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY voiceforge_collaboration ./voiceforge_collaboration

EXPOSE 8400

CMD ["uvicorn", "voiceforge_collaboration.main:app", "--host", "0.0.0.0", "--port", "8400"]
