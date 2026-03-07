# Monitoring

Observability stack for VoiceForge:

- Prometheus: metric scraping and alert evaluation
- Grafana: dashboards and exploration
- Loki + Promtail: centralized log collection and querying

## Layout

- `infrastructure/monitoring/docker-compose.yml`
- `infrastructure/monitoring/prometheus/prometheus.yml`
- `infrastructure/monitoring/prometheus/alerts.yml`
- `infrastructure/monitoring/grafana/provisioning/`
- `infrastructure/monitoring/grafana/dashboards/`
- `infrastructure/monitoring/loki/loki-config.yml`
- `infrastructure/monitoring/promtail/promtail-config.yml`

## Start

```powershell
docker compose -f infrastructure/monitoring/docker-compose.yml up -d
```

Endpoints:

- Grafana: `http://localhost:3001` (`admin/admin`)
- Prometheus: `http://localhost:9090`
- Loki: `http://localhost:3100`

## Dashboards

Provisioned dashboard set:

- `voiceforge-overview.json` (cross-service overview)
- `voiceforge-system.json` (CPU/memory/GPU/service health)
- `voiceforge-application.json` (latency/throughput/routing/failover)
- `voiceforge-business.json` (API key usage/success/cost and KPI event stream)

## Alert Rules

Prometheus evaluates `prometheus/alerts.yml` for:

- error-rate breaches (`>5%`)
- p95 latency breaches (`>2s`)
- GPU memory exhaustion (`>95%`)
- service down conditions
- rate limit violation spikes

## Log Labels and Queries

Promtail applies labels including:

- `service`
- `container`
- `filename`

Example Loki queries in Grafana Explore:

- `{service="orchestrator"} |= "auth_http outcome=deny"`
- `{service="model-llm"} |= "llm_request_failed"`
- `{service="api-gateway"} |= "error"`
