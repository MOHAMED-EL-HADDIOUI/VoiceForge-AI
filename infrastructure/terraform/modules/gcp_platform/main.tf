terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 5.0"
    }
  }
}

locals {
  common_labels = merge(
    {
      project     = "voiceforge"
      environment = var.environment
      managed_by  = "terraform"
    },
    var.common_labels
  )
}

resource "google_compute_network" "vpc" {
  name                    = "${var.name_prefix}-vpc"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "subnet" {
  name          = "${var.name_prefix}-subnet"
  ip_cidr_range = var.network_cidr
  region        = var.region
  network       = google_compute_network.vpc.id
}

resource "google_storage_bucket" "artifacts" {
  name                        = "${var.name_prefix}-artifacts-${var.project_id}"
  location                    = var.region
  force_destroy               = false
  uniform_bucket_level_access = true
  labels                      = local.common_labels
}

resource "google_storage_bucket" "model_weights" {
  name                        = "${var.name_prefix}-model-weights-${var.project_id}"
  location                    = var.region
  force_destroy               = false
  uniform_bucket_level_access = true
  labels                      = local.common_labels
  lifecycle_rule {
    condition {
      age = 30
    }
    action {
      type = "SetStorageClass"
      storage_class = "NEARLINE"
    }
  }
}

resource "google_storage_bucket" "audio_archive" {
  name                        = "${var.name_prefix}-audio-archive-${var.project_id}"
  location                    = var.region
  force_destroy               = false
  uniform_bucket_level_access = true
  labels                      = local.common_labels
  lifecycle_rule {
    condition {
      age = 45
    }
    action {
      type = "Delete"
    }
  }
}

resource "google_container_cluster" "gke" {
  name     = "${var.name_prefix}-gke"
  location = var.region

  network    = google_compute_network.vpc.name
  subnetwork = google_compute_subnetwork.subnet.name

  remove_default_node_pool = true
  initial_node_count       = 1
  min_master_version       = var.gke_version
  resource_labels          = local.common_labels
}

resource "google_container_node_pool" "system" {
  name       = "${var.name_prefix}-system"
  cluster    = google_container_cluster.gke.name
  location   = var.region
  node_count = 3

  node_config {
    machine_type = "e2-standard-4"
    oauth_scopes = ["https://www.googleapis.com/auth/cloud-platform"]
    labels = {
      role = "system"
    }
    resource_labels = local.common_labels
  }
}

resource "google_container_node_pool" "gpu" {
  name       = "${var.name_prefix}-gpu"
  cluster    = google_container_cluster.gke.name
  location   = var.region
  node_count = 1

  node_config {
    machine_type = var.gpu_machine_type
    oauth_scopes = ["https://www.googleapis.com/auth/cloud-platform"]
    labels = {
      accelerator = "nvidia-gpu"
    }
    resource_labels = local.common_labels
    guest_accelerator {
      type  = var.gpu_accelerator_type
      count = var.gpu_accelerator_count
    }
    metadata = {
      disable-legacy-endpoints = "true"
    }
  }
}

resource "google_sql_database_instance" "postgres" {
  name             = "${var.name_prefix}-postgres"
  region           = var.region
  database_version = "POSTGRES_16"
  settings {
    tier = var.cloudsql_tier
    user_labels = local.common_labels
    ip_configuration {
      ipv4_enabled = false
      private_network = google_compute_network.vpc.id
    }
    backup_configuration {
      enabled = true
    }
  }
  deletion_protection = false
}

resource "google_redis_instance" "redis" {
  name               = "${var.name_prefix}-redis"
  tier               = var.redis_tier
  memory_size_gb     = 5
  region             = var.region
  authorized_network = google_compute_network.vpc.id
  labels             = local.common_labels
}
