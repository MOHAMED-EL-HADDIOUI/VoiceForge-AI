# Launch Checklist

- [ ] Security review complete (auth, rate limits, sanitization, audit logs)
- [ ] Legal review complete (see `docs/legal/terms-of-service.md`, `docs/legal/privacy-policy.md`, `docs/legal/dpa-template.md`, `docs/legal/dpia-template.md`, `docs/legal/acceptable-use-policy.md`)
- [ ] Security whitepaper reviewed (`docs/security/security-whitepaper.md`)
- [ ] Backup/restore tested in staging
- [ ] Alerting routes and on-call schedules verified
- [ ] k6 realistic load test baseline recorded (`tests/load/k6/realistic_voice_workload.js`)
- [ ] Staging performance report completed (`docs/deployment/staging-performance-report.md`)
- [ ] Rollback plan rehearsed
- [ ] Runbook handoff completed for support team
- [ ] Monitoring dashboards verified with real traffic (including `voiceforge-performance-deep-dive`)
- [ ] Mobile/web release candidates signed off
- [ ] Incident response channel and escalation matrix validated
- [ ] Discord community + ticket queue configured (see `docs/guides/community-support.md`)
