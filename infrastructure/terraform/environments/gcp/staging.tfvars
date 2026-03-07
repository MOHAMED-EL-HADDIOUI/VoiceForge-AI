project_id  = "voiceforge-staging"
name_prefix = "voiceforge-staging"
environment = "staging"
region      = "us-central1"

network_cidr          = "10.52.0.0/16"
gpu_machine_type      = "a2-highgpu-1g"
gpu_accelerator_type  = "nvidia-tesla-a100"
gpu_accelerator_count = 1
cloudsql_tier         = "db-custom-4-16384"
redis_tier            = "STANDARD_HA"

common_labels = {
  owner       = "platform"
  cost_center = "voice-ai-staging"
}
