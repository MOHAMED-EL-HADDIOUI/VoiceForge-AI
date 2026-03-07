name_prefix = "voiceforge-prod"
environment = "prod"
region      = "us-east-1"

vpc_cidr             = "10.43.0.0/16"
private_subnet_cidrs = ["10.43.10.0/24", "10.43.11.0/24", "10.43.12.0/24"]
public_subnet_cidrs  = ["10.43.100.0/24", "10.43.101.0/24", "10.43.102.0/24"]

gpu_instance_type       = "p3.2xlarge"
db_instance_class       = "db.m6i.xlarge"
db_allocated_storage    = 500
db_read_replica_enabled = true
redis_node_type         = "cache.m6g.xlarge"

common_tags = {
  Owner      = "platform"
  CostCenter = "voice-ai-prod"
}
