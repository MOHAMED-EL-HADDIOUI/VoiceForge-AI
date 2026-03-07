FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY voiceforge_billing /app/voiceforge_billing

EXPOSE 8200

CMD ["uvicorn", "voiceforge_billing.main:app", "--host", "0.0.0.0", "--port", "8200"]
