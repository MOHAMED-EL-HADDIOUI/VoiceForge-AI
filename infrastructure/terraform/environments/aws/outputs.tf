output "eks_cluster_name" {
  value = module.voiceforge_platform.eks_cluster_name
}

output "postgres_endpoint" {
  value = module.voiceforge_platform.postgres_endpoint
}

output "redis_endpoint" {
  value = module.voiceforge_platform.redis_endpoint
}

output "artifacts_bucket" {
  value = module.voiceforge_platform.artifacts_bucket
}
