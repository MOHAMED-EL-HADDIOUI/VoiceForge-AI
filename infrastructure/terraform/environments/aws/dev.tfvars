name_prefix = "voiceforge-dev"
environment = "dev"
region      = "us-east-1"

vpc_cidr             = "10.41.0.0/16"
private_subnet_cidrs = ["10.41.10.0/24", "10.41.11.0/24", "10.41.12.0/24"]
public_subnet_cidrs  = ["10.41.100.0/24", "10.41.101.0/24", "10.41.102.0/24"]

gpu_instance_type       = "g5.xlarge"
db_instance_class       = "db.t4g.large"
db_allocated_storage    = 100
db_read_replica_enabled = false
redis_node_type         = "cache.t4g.medium"

common_tags = {
  Owner      = "platform"
  CostCenter = "voice-ai-dev"
}
