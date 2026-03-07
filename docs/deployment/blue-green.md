# Blue-Green Deployment

## Procedure

1. Deploy `green` stack with new image tags.
2. Run synthetic smoke checks:
   - `/health/ready`
   - `/v1/conversations/turn`
   - stream replay check
3. Shift 5% traffic via gateway routing rules.
4. Observe dashboards and alerts for 15 minutes.
5. Shift 100% traffic to `green`.
6. Keep `blue` on standby for rollback window.

## Rollback

1. Route traffic back to `blue`.
2. Freeze writes if schema incompatibility is suspected.
3. Run `alembic downgrade -1` when rollback requires schema reversal.
