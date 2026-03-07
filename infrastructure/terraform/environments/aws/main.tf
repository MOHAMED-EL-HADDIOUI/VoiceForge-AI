terraform {
  required_version = ">= 1.5.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

provider "aws" {
  region = var.region
}

module "voiceforge_platform" {
  source = "../../modules/aws_platform"

  name_prefix          = var.name_prefix
  environment          = var.environment
  region               = var.region
  common_tags          = var.common_tags
  vpc_cidr             = var.vpc_cidr
  private_subnet_cidrs = var.private_subnet_cidrs
  public_subnet_cidrs  = var.public_subnet_cidrs
  eks_version          = var.eks_version
  gpu_instance_type    = var.gpu_instance_type
  db_instance_class    = var.db_instance_class
  db_allocated_storage = var.db_allocated_storage
  db_read_replica_enabled = var.db_read_replica_enabled
  redis_node_type      = var.redis_node_type
}
