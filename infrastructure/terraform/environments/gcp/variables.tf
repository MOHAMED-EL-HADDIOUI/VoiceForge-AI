variable "project_id" {
  type = string
}

variable "environment" {
  type    = string
  default = "prod"
}

variable "region" {
  type    = string
  default = "us-central1"
}

variable "name_prefix" {
  type    = string
  default = "voiceforge-prod"
}

variable "common_labels" {
  type = map(string)
  default = {
    cost_center = "voice-ai"
    owner       = "platform"
  }
}

variable "network_cidr" {
  type    = string
  default = "10.50.0.0/16"
}

variable "gke_version" {
  type    = string
  default = "1.31.2-gke.1200"
}

variable "gpu_machine_type" {
  type    = string
  default = "a2-highgpu-1g"
}

variable "gpu_accelerator_type" {
  type    = string
  default = "nvidia-tesla-a100"
}

variable "gpu_accelerator_count" {
  type    = number
  default = 1
}

variable "cloudsql_tier" {
  type    = string
  default = "db-custom-4-16384"
}

variable "redis_tier" {
  type    = string
  default = "STANDARD_HA"
}
