output "gke_cluster_name" {
  value = google_container_cluster.gke.name
}

output "cloudsql_connection_name" {
  value = google_sql_database_instance.postgres.connection_name
}

output "redis_host" {
  value = google_redis_instance.redis.host
}

output "artifacts_bucket" {
  value = google_storage_bucket.artifacts.name
}

output "model_weights_bucket" {
  value = google_storage_bucket.model_weights.name
}

output "audio_archive_bucket" {
  value = google_storage_bucket.audio_archive.name
}
