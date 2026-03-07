output "vpc_id" {
  value = aws_vpc.this.id
}

output "eks_cluster_name" {
  value = module.eks.cluster_name
}

output "eks_cluster_endpoint" {
  value = module.eks.cluster_endpoint
}

output "postgres_endpoint" {
  value = aws_db_instance.postgres.address
}

output "redis_endpoint" {
  value = aws_elasticache_cluster.redis.cache_nodes[0].address
}

output "artifacts_bucket" {
  value = aws_s3_bucket.artifacts.id
}

output "model_weights_bucket" {
  value = aws_s3_bucket.model_weights.id
}

output "audio_archive_bucket" {
  value = aws_s3_bucket.audio_archive.id
}

output "postgres_read_replica_endpoint" {
  value = try(aws_db_instance.postgres_read_replica[0].address, "")
}

output "cdn_domain_name" {
  value = try(aws_cloudfront_distribution.web_assets[0].domain_name, "")
}

output "cdn_distribution_id" {
  value = try(aws_cloudfront_distribution.web_assets[0].id, "")
}
