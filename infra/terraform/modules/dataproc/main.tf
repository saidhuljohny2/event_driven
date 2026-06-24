###############################################################################
# Module: dataproc
# Dataproc Serverless does not require a long-lived cluster. This module
# provisions a Persistent History Server (PHS) for viewing Spark UIs of
# completed batches, plus exposes runtime config consumed by Composer/CLI.
###############################################################################

variable "project_id"     { type = string }
variable "region"         { type = string }
variable "labels"         { type = map(string) }
variable "dataproc_sa"    { type = string }
variable "staging_bucket" { type = string }

variable "create_history_server" {
  description = "Create a single-node Persistent History Server."
  type        = bool
  default     = false
}

# Optional persistent history server (handy for prod debugging).
resource "google_dataproc_cluster" "history_server" {
  count   = var.create_history_server ? 1 : 0
  name    = "ride-phs"
  project = var.project_id
  region  = var.region
  labels  = var.labels

  cluster_config {
    staging_bucket = var.staging_bucket

    software_config {
      override_properties = {
        "dataproc:dataproc.allow.zero.workers"             = "true"
        "spark:spark.history.fs.logDirectory"              = "gs://${var.staging_bucket}/phs/*/spark-job-history"
        "spark:spark.eventLog.dir"                         = "gs://${var.staging_bucket}/phs/events"
      }
    }

    master_config {
      num_instances = 1
      machine_type  = "n2-standard-2"
    }

    gce_cluster_config {
      service_account        = var.dataproc_sa
      service_account_scopes = ["cloud-platform"]
    }
  }
}

# Persisted as outputs so CLI/Composer can reference consistent batch settings.
output "batch_runtime_config" {
  value = {
    service_account = var.dataproc_sa
    staging_bucket  = "gs://${var.staging_bucket}"
    region          = var.region
    version         = "2.2" # Dataproc Serverless runtime
    properties = {
      "spark.dynamicAllocation.enabled"       = "true"
      "spark.dynamicAllocation.minExecutors"  = "2"
      "spark.dynamicAllocation.maxExecutors"  = "20"
      "spark.executor.cores"                  = "4"
    }
  }
}
