# ADR-0001: Health-Based Model Routing and Failover

## Status

Accepted

## Context

VoiceForge requires low-latency responses while supporting multiple LLM backends with different costs and reliability characteristics.

## Decision

The orchestrator `ModelRouter` applies:

- candidate model lists
- optional A/B split routing
- latency/failure health sampling
- automatic failover to healthier models
- optional cost-aware model preference
- per-user model preferences in storage

## Consequences

- improves availability when a single model degrades
- enables gradual rollout and experimentation
- introduces routing complexity requiring observability dashboards and alerts
