output "gke_cluster_name" {
  value = module.voiceforge_platform.gke_cluster_name
}

output "cloudsql_connection_name" {
  value = module.voiceforge_platform.cloudsql_connection_name
}

output "redis_host" {
  value = module.voiceforge_platform.redis_host
}

output "artifacts_bucket" {
  value = module.voiceforge_platform.artifacts_bucket
}
