terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

data "aws_availability_zones" "available" {}

locals {
  common_tags = merge(
    {
      Project     = "voiceforge"
      Environment = var.environment
      ManagedBy   = "terraform"
    },
    var.common_tags
  )
}

resource "aws_vpc" "this" {
  cidr_block           = var.vpc_cidr
  enable_dns_hostnames = true
  enable_dns_support   = true
  tags = merge(local.common_tags, {
    Name = "${var.name_prefix}-vpc"
  })
}

resource "aws_subnet" "public" {
  for_each = { for idx, cidr in var.public_subnet_cidrs : idx => cidr }

  vpc_id                  = aws_vpc.this.id
  cidr_block              = each.value
  map_public_ip_on_launch = true
  availability_zone       = data.aws_availability_zones.available.names[tonumber(each.key)]
  tags = merge(local.common_tags, {
    Name = "${var.name_prefix}-public-${each.key}"
  })
}

resource "aws_subnet" "private" {
  for_each = { for idx, cidr in var.private_subnet_cidrs : idx => cidr }

  vpc_id            = aws_vpc.this.id
  cidr_block        = each.value
  availability_zone = data.aws_availability_zones.available.names[tonumber(each.key)]
  tags = merge(local.common_tags, {
    Name = "${var.name_prefix}-private-${each.key}"
  })
}

resource "aws_s3_bucket" "artifacts" {
  bucket = "${var.name_prefix}-artifacts"
  tags   = merge(local.common_tags, { Name = "${var.name_prefix}-artifacts" })
}

resource "aws_s3_bucket" "model_weights" {
  bucket = "${var.name_prefix}-model-weights"
  tags   = merge(local.common_tags, { Name = "${var.name_prefix}-model-weights" })
}

resource "aws_s3_bucket_lifecycle_configuration" "model_weights" {
  bucket = aws_s3_bucket.model_weights.id
  rule {
    id     = "model_weights_retention"
    status = "Enabled"
    noncurrent_version_expiration {
      noncurrent_days = 30
    }
  }
}

resource "aws_s3_bucket" "audio_archive" {
  bucket = "${var.name_prefix}-audio-archive"
  tags   = merge(local.common_tags, { Name = "${var.name_prefix}-audio-archive" })
}

resource "aws_s3_bucket_lifecycle_configuration" "audio_archive" {
  bucket = aws_s3_bucket.audio_archive.id
  rule {
    id     = "audio_archive_retention"
    status = "Enabled"
    expiration {
      days = 45
    }
  }
}

resource "aws_db_subnet_group" "postgres" {
  name       = "${var.name_prefix}-postgres-subnets"
  subnet_ids = [for subnet in aws_subnet.private : subnet.id]
  tags       = merge(local.common_tags, { Name = "${var.name_prefix}-postgres-subnets" })
}

resource "aws_db_instance" "postgres" {
  identifier             = "${var.name_prefix}-postgres"
  engine                 = "postgres"
  engine_version         = "16.3"
  instance_class         = var.db_instance_class
  allocated_storage      = var.db_allocated_storage
  db_subnet_group_name   = aws_db_subnet_group.postgres.name
  skip_final_snapshot    = true
  publicly_accessible    = false
  deletion_protection    = false
  storage_encrypted      = true
  backup_retention_period = 7
  username                = "voiceforge"
  password                = "voiceforge-change-me"
  tags                    = merge(local.common_tags, { Name = "${var.name_prefix}-postgres" })
}

resource "aws_db_instance" "postgres_read_replica" {
  count                  = var.db_read_replica_enabled ? 1 : 0
  identifier             = "${var.name_prefix}-postgres-replica"
  replicate_source_db    = aws_db_instance.postgres.identifier
  instance_class         = var.db_instance_class
  publicly_accessible    = false
  skip_final_snapshot    = true
  auto_minor_version_upgrade = true
  tags                   = merge(local.common_tags, { Name = "${var.name_prefix}-postgres-replica" })
}

resource "aws_elasticache_subnet_group" "redis" {
  name       = "${var.name_prefix}-redis-subnets"
  subnet_ids = [for subnet in aws_subnet.private : subnet.id]
  tags       = merge(local.common_tags, { Name = "${var.name_prefix}-redis-subnets" })
}

resource "aws_elasticache_cluster" "redis" {
  cluster_id           = "${var.name_prefix}-redis"
  engine               = "redis"
  node_type            = var.redis_node_type
  num_cache_nodes      = 1
  parameter_group_name = "default.redis7"
  subnet_group_name    = aws_elasticache_subnet_group.redis.name
  tags                 = merge(local.common_tags, { Name = "${var.name_prefix}-redis" })
}

# GPU-ready EKS baseline using managed node groups.
module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "~> 20.0"

  cluster_name    = "${var.name_prefix}-eks"
  cluster_version = var.eks_version
  subnet_ids      = [for subnet in aws_subnet.private : subnet.id]
  vpc_id          = aws_vpc.this.id
  tags            = local.common_tags

  eks_managed_node_groups = {
    system = {
      min_size       = 2
      max_size       = 5
      desired_size   = 3
      instance_types = ["m6i.large"]
    }
    gpu = {
      min_size       = 1
      max_size       = 4
      desired_size   = 1
      instance_types = [var.gpu_instance_type]
      labels = {
        accelerator = "nvidia-gpu"
      }
      taints = {
        gpu_only = {
          key    = "nvidia.com/gpu"
          value  = "true"
          effect = "NO_SCHEDULE"
        }
      }
    }
  }
}
