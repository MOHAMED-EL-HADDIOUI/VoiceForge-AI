# Billing Service

VoiceForge billing service provides:

- subscription tier management
- quota checks for orchestrator enforcement
- usage metering from analytics-style events
- invoice generation
- Stripe webhook processing

## Endpoints

- `GET /health/live`
- `GET /health/ready`
- `GET /metrics`
- `POST /v1/quota/check`
- `POST /v1/metering/ingest`
- `POST /v1/webhooks/stripe`
- `GET /v1/customer/subscription`
- `GET /v1/customer/usage`
- `GET /v1/customer/invoices`
- `POST /v1/customer/portal/session`
- `POST /v1/admin/subscriptions/set-tier`
- `POST /v1/admin/subscriptions/adjust-usage`
- `POST /v1/admin/subscriptions/set-enterprise-pricing`

## Run

```bash
uvicorn voiceforge_billing.main:app --host 0.0.0.0 --port 8200
```
