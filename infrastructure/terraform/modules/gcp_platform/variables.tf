variable "project_id" {
  type        = string
  description = "GCP project id."
}

variable "environment" {
  type        = string
  description = "Environment name (dev/staging/prod)."
  default     = "dev"
}

variable "region" {
  type        = string
  description = "GCP region."
}

variable "name_prefix" {
  type        = string
  description = "Prefix for resources."
}

variable "common_labels" {
  type        = map(string)
  description = "Common labels for resources."
  default     = {}
}

variable "network_cidr" {
  type        = string
  description = "Primary VPC CIDR."
  default     = "10.50.0.0/16"
}

variable "gke_version" {
  type        = string
  default     = "1.31.2-gke.1200"
}

variable "gpu_machine_type" {
  type        = string
  default     = "a2-highgpu-1g"
}

variable "gpu_accelerator_type" {
  type        = string
  default     = "nvidia-tesla-a100"
}

variable "gpu_accelerator_count" {
  type        = number
  default     = 1
}

variable "cloudsql_tier" {
  type        = string
  default     = "db-custom-4-16384"
}

variable "redis_tier" {
  type        = string
  default     = "STANDARD_HA"
}
