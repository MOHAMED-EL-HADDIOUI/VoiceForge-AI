FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY voiceforge_templates ./voiceforge_templates

EXPOSE 8800

CMD ["uvicorn", "voiceforge_templates.main:app", "--host", "0.0.0.0", "--port", "8800"]
