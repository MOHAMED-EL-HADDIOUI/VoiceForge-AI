# Terraform

VoiceForge Terraform modules provide cloud baselines for:

- AWS (EKS + GPU node groups + RDS + ElastiCache + S3 + ALB-ready networking)
- GCP (GKE + GPU node pools + Cloud SQL + Memorystore + GCS + LB-ready networking)

## Structure

- `infrastructure/terraform/environments/aws`
- `infrastructure/terraform/environments/gcp`
- `infrastructure/terraform/modules/aws_platform`
- `infrastructure/terraform/modules/gcp_platform`
- `infrastructure/terraform/environments/aws/{dev,staging,prod}.tfvars`
- `infrastructure/terraform/environments/gcp/{dev,staging,prod}.tfvars`

## Quick Start

AWS:

```bash
cd infrastructure/terraform/environments/aws
terraform init
terraform plan -var-file=dev.tfvars
```

GCP:

```bash
cd infrastructure/terraform/environments/gcp
terraform init
terraform plan -var-file=dev.tfvars
```

## Notes

- GPU instance classes are configurable:
  - AWS: defaults target `p3.2xlarge` (or other GPU families)
  - GCP: defaults target A100-compatible node pools
- Both modules expose environment-level tagging/labeling for cost tracking.
- Object storage buckets include lifecycle policies for model weights and audio archives.
- Modules are intentionally environment-agnostic and designed to integrate with Kubernetes manifests already in `infrastructure/kubernetes/manifests`.
