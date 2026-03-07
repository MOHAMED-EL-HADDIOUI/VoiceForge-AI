# VoiceForge Architecture at Launch

VoiceForge launch architecture combines:

- FastAPI orchestrator with model routing, auth, streaming, and sessions
- model-server microservices for LLM/ASR/TTS
- Traefik gateway for policy enforcement and routing
- analytics service with Prometheus metrics
- Kubernetes + Terraform for production deployments

Key launch decisions:

- OpenAI-compatible model APIs to simplify integration
- health-based failover for model resilience
- centralized observability (Prometheus + Grafana + Loki)
- CI quality gates (ruff, mypy, pytest, migration smoke tests)
