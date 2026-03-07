# Kubernetes

Production-ready baseline manifests are in `infrastructure/kubernetes/manifests`:

- Namespace + shared PVC for model weights
- Deployments/Services for:
  - api-gateway (Traefik)
  - orchestrator
  - session-manager
  - model-llm / model-asr / model-tts
  - analytics
- Horizontal Pod Autoscalers
- GPU node affinity on model workloads

## Apply

```bash
kubectl apply -f infrastructure/kubernetes/manifests/
```

## Assumptions

- GPU nodes are labeled `accelerator=nvidia-gpu`
- NVIDIA device plugin is installed (`nvidia.com/gpu` resources available)
- StorageClass supports `ReadWriteMany` for shared model PVC (adjust if needed)
