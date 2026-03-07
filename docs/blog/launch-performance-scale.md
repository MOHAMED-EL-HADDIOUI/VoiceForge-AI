# VoiceForge Launch: Performance and Scale Edition

VoiceForge AI is launching with a performance-first architecture designed for enterprise reliability and cost control.

## What is new

- Semantic cache in orchestrator with context-aware invalidation
- Batched inference windows across LLM, ASR, and TTS model services
- Dynamic batch sizing based on GPU memory pressure
- New performance dashboard for cache effectiveness and batch efficiency
- Realistic k6 workload profile for burst + sustained traffic validation
- GPU-aware autoscaling manifest for Kubernetes deployments

## Why this matters

Teams adopting voice AI face two bottlenecks:

1. Latency spikes under burst traffic
2. Cost instability during high-volume sessions

The latest VoiceForge updates address both by reducing duplicate inference and improving GPU utilization without changing API contracts.

## Rollout guidance

- Start with cache enabled and conservative similarity thresholds.
- Enable batch mode in staging and monitor P95 latency + error rate.
- Apply GPU-aware HPA for predictable scaling in production.

See `docs/deployment/performance-tuning.md` for tuning and validation sequence.
