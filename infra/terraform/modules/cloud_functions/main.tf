###############################################################################
# Module: cloud_functions
# Provisions the Gen2 Cloud Function for real-time ride alerts, triggered by
# the ride events Pub/Sub topic. Source is uploaded as a zip to the code bucket.
###############################################################################

variable "project_id"    { type = string }
variable "region"        { type = string }
variable "labels"        { type = map(string) }
variable "functions_sa"  { type = string }
variable "source_bucket" { type = string }
variable "events_topic"  { type = string }
variable "alerts_topic"  { type = string }

variable "source_object" {
  description = "Path within source_bucket to the function source zip."
  type        = string
  default     = "functions/ride_alerts.zip"
}

variable "deploy_function" {
  description = "Whether to deploy the function now (requires source zip to exist)."
  type        = bool
  default     = false
}

resource "google_cloudfunctions2_function" "ride_alerts" {
  count    = var.deploy_function ? 1 : 0
  name     = "ride-alerts"
  project  = var.project_id
  location = var.region
  labels   = var.labels

  build_config {
    runtime     = "python311"
    entry_point = "handle_event"
    source {
      storage_source {
        bucket = var.source_bucket
        object = var.source_object
      }
    }
  }

  service_config {
    max_instance_count    = 20
    min_instance_count    = 0
    available_memory      = "512Mi"
    timeout_seconds       = 120
    service_account_email = var.functions_sa
    environment_variables = {
      PROJECT_ID   = var.project_id
      ALERT_TOPIC  = var.alerts_topic
    }
  }

  event_trigger {
    trigger_region = var.region
    event_type     = "google.cloud.pubsub.topic.v1.messagePublished"
    pubsub_topic   = "projects/${var.project_id}/topics/${var.events_topic}"
    retry_policy   = "RETRY_POLICY_RETRY"
  }
}

output "function_name" {
  value = var.deploy_function ? google_cloudfunctions2_function.ride_alerts[0].name : "not-deployed"
}
