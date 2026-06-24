###############################################################################
# Module: composer
# Cloud Composer 2 (managed Airflow) environment for batch orchestration.
# Expensive + slow to create (~25 min) — gated behind create_composer.
###############################################################################

variable "project_id"  { type = string }
variable "region"      { type = string }
variable "labels"      { type = map(string) }
variable "composer_sa" { type = string }

resource "google_composer_environment" "this" {
  name    = "ride-composer"
  project = var.project_id
  region  = var.region
  labels  = var.labels

  config {
    software_config {
      image_version = "composer-2-airflow-2"

      pypi_packages = {
        "apache-airflow-providers-google" = ""
      }

      env_variables = {
        GCP_PROJECT     = var.project_id
        GCP_REGION      = var.region
        BRONZE_DATASET  = "ride_bronze"
        SILVER_DATASET  = "ride_silver"
        GOLD_DATASET    = "ride_gold"
      }
    }

    workloads_config {
      scheduler {
        cpu        = 1
        memory_gb  = 2
        storage_gb = 1
        count      = 1
      }
      web_server {
        cpu        = 1
        memory_gb  = 2
        storage_gb = 1
      }
      worker {
        cpu        = 1
        memory_gb  = 2
        storage_gb = 1
        min_count  = 1
        max_count  = 3
      }
    }

    environment_size = "ENVIRONMENT_SIZE_SMALL"

    node_config {
      service_account = var.composer_sa
    }
  }
}

output "airflow_uri" {
  value = google_composer_environment.this.config[0].airflow_uri
}

output "dag_gcs_prefix" {
  value = google_composer_environment.this.config[0].dag_gcs_prefix
}
