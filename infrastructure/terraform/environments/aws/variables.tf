variable "name_prefix" {
  type    = string
  default = "voiceforge-prod"
}

variable "environment" {
  type    = string
  default = "prod"
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "common_tags" {
  type = map(string)
  default = {
    CostCenter = "voice-ai"
    Owner      = "platform"
  }
}

variable "vpc_cidr" {
  type    = string
  default = "10.40.0.0/16"
}

variable "private_subnet_cidrs" {
  type    = list(string)
  default = ["10.40.10.0/24", "10.40.11.0/24", "10.40.12.0/24"]
}

variable "public_subnet_cidrs" {
  type    = list(string)
  default = ["10.40.100.0/24", "10.40.101.0/24", "10.40.102.0/24"]
}

variable "eks_version" {
  type    = string
  default = "1.31"
}

variable "gpu_instance_type" {
  type    = string
  default = "p3.2xlarge"
}

variable "db_instance_class" {
  type    = string
  default = "db.m6i.large"
}

variable "db_allocated_storage" {
  type    = number
  default = 200
}

variable "db_read_replica_enabled" {
  type    = bool
  default = true
}

variable "redis_node_type" {
  type    = string
  default = "cache.m6g.large"
}
