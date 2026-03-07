FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY voiceforge_analytics /app/voiceforge_analytics

EXPOSE 8100

CMD ["uvicorn", "voiceforge_analytics.main:app", "--host", "0.0.0.0", "--port", "8100"]
