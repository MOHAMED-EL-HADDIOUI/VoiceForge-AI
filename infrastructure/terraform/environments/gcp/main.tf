terraform {
  required_version = ">= 1.5.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 5.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

module "voiceforge_platform" {
  source = "../../modules/gcp_platform"

  project_id            = var.project_id
  environment           = var.environment
  region                = var.region
  name_prefix           = var.name_prefix
  common_labels         = var.common_labels
  network_cidr          = var.network_cidr
  gke_version           = var.gke_version
  gpu_machine_type      = var.gpu_machine_type
  gpu_accelerator_type  = var.gpu_accelerator_type
  gpu_accelerator_count = var.gpu_accelerator_count
  cloudsql_tier         = var.cloudsql_tier
  redis_tier            = var.redis_tier
}
