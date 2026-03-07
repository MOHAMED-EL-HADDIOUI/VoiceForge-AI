project_id  = "voiceforge-prod"
name_prefix = "voiceforge-prod"
environment = "prod"
region      = "us-central1"

network_cidr          = "10.53.0.0/16"
gpu_machine_type      = "a2-highgpu-1g"
gpu_accelerator_type  = "nvidia-tesla-a100"
gpu_accelerator_count = 1
cloudsql_tier         = "db-custom-8-32768"
redis_tier            = "STANDARD_HA"

common_labels = {
  owner       = "platform"
  cost_center = "voice-ai-prod"
}
