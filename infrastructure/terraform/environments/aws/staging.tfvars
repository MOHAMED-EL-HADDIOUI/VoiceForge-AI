name_prefix = "voiceforge-staging"
environment = "staging"
region      = "us-east-1"

vpc_cidr             = "10.42.0.0/16"
private_subnet_cidrs = ["10.42.10.0/24", "10.42.11.0/24", "10.42.12.0/24"]
public_subnet_cidrs  = ["10.42.100.0/24", "10.42.101.0/24", "10.42.102.0/24"]

gpu_instance_type       = "p3.2xlarge"
db_instance_class       = "db.m6i.large"
db_allocated_storage    = 200
db_read_replica_enabled = true
redis_node_type         = "cache.m6g.large"

common_tags = {
  Owner      = "platform"
  CostCenter = "voice-ai-staging"
}
