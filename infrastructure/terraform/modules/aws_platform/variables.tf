variable "name_prefix" {
  type        = string
  description = "Name prefix for AWS resources."
}

variable "environment" {
  type        = string
  description = "Environment name (dev/staging/prod)."
  default     = "dev"
}

variable "region" {
  type        = string
  description = "AWS region."
}

variable "common_tags" {
  type        = map(string)
  description = "Additional common tags for all resources."
  default     = {}
}

variable "vpc_cidr" {
  type        = string
  description = "VPC CIDR block."
  default     = "10.40.0.0/16"
}

variable "private_subnet_cidrs" {
  type        = list(string)
  description = "Private subnet CIDRs."
}

variable "public_subnet_cidrs" {
  type        = list(string)
  description = "Public subnet CIDRs."
}

variable "eks_version" {
  type        = string
  description = "EKS Kubernetes version."
  default     = "1.31"
}

variable "gpu_instance_type" {
  type        = string
  description = "GPU node instance type."
  default     = "p3.2xlarge"
}

variable "db_instance_class" {
  type        = string
  description = "RDS instance class."
  default     = "db.m6i.large"
}

variable "db_allocated_storage" {
  type        = number
  description = "Allocated RDS storage in GB."
  default     = 200
}

variable "db_read_replica_enabled" {
  type        = bool
  description = "Enable one read replica for PostgreSQL."
  default     = false
}

variable "redis_node_type" {
  type        = string
  description = "ElastiCache node type."
  default     = "cache.m6g.large"
}

variable "cdn_enabled" {
  type        = bool
  description = "Enable CloudFront distribution for static client assets."
  default     = false
}

variable "cdn_aliases" {
  type        = list(string)
  description = "Optional CNAME aliases for CloudFront."
  default     = []
}

variable "cdn_acm_certificate_arn" {
  type        = string
  description = "ACM certificate ARN (in us-east-1) for CloudFront custom domains."
  default     = ""
}
