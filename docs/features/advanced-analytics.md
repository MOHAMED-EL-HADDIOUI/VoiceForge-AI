# Advanced Analytics

AI-powered insights, predictions, and anomaly detection for your voice applications.

## Features

### Conversation Insights
Get detailed analysis of individual conversations:
- Sentiment analysis
- Topic extraction
- User satisfaction scoring
- Response time metrics
- Language detection

### Usage Analytics
Track usage patterns over time:
- Total conversations and turns
- Token consumption
- Unique users
- Peak usage hours
- Model distribution

### Predictive Analytics
Forecast future usage:
- Conversation volume predictions
- Token usage forecasts
- Cost projections
- Confidence intervals

### Anomaly Detection
Identify unusual patterns:
- Traffic spikes
- Error rate increases
- Latency anomalies
- Cost overruns

### Cost Analysis
Detailed cost breakdowns:
- By model
- By operation (conversation/ASR/TTS)
- By user or organization
- Time-series trends

## API Endpoints

### Conversation Insights
```bash
GET /v1/analytics/conversations/{conversation_id}/insights
```

Response:
```json
{
  "conversation_id": "conv-123",
  "total_turns": 12,
  "avg_response_time_ms": 450.0,
  "sentiment_score": 0.75,
  "topics": ["pricing", "features", "support"],
  "user_satisfaction": 4.2,
  "language": "en",
  "duration_seconds": 180.0
}
```

### Usage Analytics
```bash
GET /v1/analytics/usage?days=7&user_id=user@example.com
```

Response:
```json
{
  "period": {
    "start": "2026-02-12T00:00:00Z",
    "end": "2026-02-19T00:00:00Z"
  },
  "total_conversations": 1250,
  "total_turns": 8500,
  "total_tokens": 425000,
  "unique_users": 340,
  "avg_conversation_length": 6.8,
  "peak_hour": 14,
  "top_models": {
    "personaplex-7b-v1": 850,
    "personaplex-7b-lite": 300
  }
}
```

### Usage Predictions
```bash
GET /v1/analytics/predictions?days_ahead=7
```

Response:
```json
{
  "predictions": [
    {
      "date": "2026-02-20T00:00:00Z",
      "predicted_conversations": 1250,
      "predicted_tokens": 420000,
      "confidence": 0.85
    }
  ],
  "model": "time_series_forecast",
  "generated_at": "2026-02-19T10:00:00Z"
}
```

### Anomaly Detection
```bash
GET /v1/analytics/anomalies?metric=api_calls&window_hours=24
```

Response:
```json
{
  "anomalies": [
    {
      "timestamp": "2026-02-19T08:00:00Z",
      "metric": "api_calls",
      "value": 2500,
      "expected_range": [800, 1500],
      "severity": "high",
      "description": "Unusual spike in API calls"
    }
  ],
  "count": 1
}
```

### Cost Breakdown
```bash
GET /v1/analytics/costs?days=30&user_id=user@example.com
```

Response:
```json
{
  "period": {
    "start": "2026-01-20T00:00:00Z",
    "end": "2026-02-19T00:00:00Z"
  },
  "total_cost": 125.50,
  "by_model": {
    "personaplex-7b-v1": 85.00,
    "personaplex-7b-lite": 30.50
  },
  "by_operation": {
    "conversation": 95.00,
    "asr": 15.50,
    "tts": 15.00
  }
}
```

## Dashboard Integration

### Grafana
Pre-built dashboards available:
- Real-time usage monitoring
- Cost tracking
- Performance metrics
- Anomaly alerts

### Custom Dashboards
Export data via API for custom visualizations:
```python
import requests

# Get usage data
response = requests.get(
    "https://api.voiceforge.ai/v1/analytics/usage",
    params={"days": 30},
    headers={"Authorization": f"Bearer {token}"}
)

data = response.json()
# Visualize with your preferred tool
```

## Alerts

Configure alerts based on analytics:
- Usage threshold exceeded
- Anomaly detected
- Cost limit reached
- Performance degradation

## Use Cases

- **Capacity Planning**: Predict resource needs
- **Cost Optimization**: Identify expensive operations
- **Quality Monitoring**: Track user satisfaction
- **Fraud Detection**: Identify unusual patterns
- **Performance Tuning**: Optimize response times
- **Business Intelligence**: Understand usage trends
