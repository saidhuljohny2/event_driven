###############################################################################
# Module: pubsub
# Ingest topic + subscription with DLQ, plus an alerts topic for Cloud Functions.
###############################################################################

variable "project_id"         { type = string }
variable "labels"             { type = map(string) }
variable "dataflow_sa_email"  { type = string }
variable "cloud_functions_sa" { type = string }

# --- Topics ----------------------------------------------------------------
resource "google_pubsub_topic" "events" {
  name    = "ride-events-topic"
  project = var.project_id
  labels  = var.labels

  message_retention_duration = "86400s" # 24h replay window
}

resource "google_pubsub_topic" "dlq" {
  name    = "ride-events-dlq"
  project = var.project_id
  labels  = var.labels
}

resource "google_pubsub_topic" "alerts" {
  name    = "ride-alerts-topic"
  project = var.project_id
  labels  = var.labels
}

# --- Subscription (feeds Dataflow) -----------------------------------------
resource "google_pubsub_subscription" "events_sub" {
  name    = "ride-events-sub"
  project = var.project_id
  topic   = google_pubsub_topic.events.id
  labels  = var.labels

  ack_deadline_seconds       = 60
  message_retention_duration = "604800s" # 7 days
  retain_acked_messages      = false
  enable_message_ordering    = false

  expiration_policy {
    ttl = "" # never expire
  }

  retry_policy {
    minimum_backoff = "10s"
    maximum_backoff = "600s"
  }

  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.dlq.id
    max_delivery_attempts = 5
  }
}

# DLQ subscription so messages can be inspected / replayed.
resource "google_pubsub_subscription" "dlq_sub" {
  name    = "ride-events-dlq-sub"
  project = var.project_id
  topic   = google_pubsub_topic.dlq.id
  labels  = var.labels

  message_retention_duration = "604800s"
}

# --- IAM --------------------------------------------------------------------
resource "google_pubsub_subscription_iam_member" "dataflow_subscriber" {
  project      = var.project_id
  subscription = google_pubsub_subscription.events_sub.name
  role         = "roles/pubsub.subscriber"
  member       = "serviceAccount:${var.dataflow_sa_email}"
}

resource "google_pubsub_topic_iam_member" "dataflow_dlq_publisher" {
  project = var.project_id
  topic   = google_pubsub_topic.dlq.name
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:${var.dataflow_sa_email}"
}

resource "google_pubsub_topic_iam_member" "functions_alerts_publisher" {
  project = var.project_id
  topic   = google_pubsub_topic.alerts.name
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:${var.cloud_functions_sa}"
}

# Allow Pub/Sub service agent to publish to DLQ on dead-lettering.
data "google_project" "project" {
  project_id = var.project_id
}

resource "google_pubsub_topic_iam_member" "dlq_service_publisher" {
  project = var.project_id
  topic   = google_pubsub_topic.dlq.name
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:service-${data.google_project.project.number}@gcp-sa-pubsub.iam.gserviceaccount.com"
}

# --- Outputs ----------------------------------------------------------------
output "events_topic_name"        { value = google_pubsub_topic.events.name }
output "events_subscription_name" { value = google_pubsub_subscription.events_sub.name }
output "dlq_topic_name"           { value = google_pubsub_topic.dlq.name }
output "alerts_topic_name"        { value = google_pubsub_topic.alerts.name }
