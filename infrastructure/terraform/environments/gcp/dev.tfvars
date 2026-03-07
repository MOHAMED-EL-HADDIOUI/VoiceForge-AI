project_id  = "voiceforge-dev"
name_prefix = "voiceforge-dev"
environment = "dev"
region      = "us-central1"

network_cidr          = "10.51.0.0/16"
gpu_machine_type      = "g2-standard-4"
gpu_accelerator_type  = "nvidia-l4"
gpu_accelerator_count = 1
cloudsql_tier         = "db-custom-2-8192"
redis_tier            = "STANDARD_HA"

common_labels = {
  owner       = "platform"
  cost_center = "voice-ai-dev"
}
