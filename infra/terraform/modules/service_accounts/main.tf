###############################################################################
# Module: service_accounts
# Creates least-privilege service accounts for each platform component and
# binds the minimal set of project-level roles each one needs.
###############################################################################

variable "project_id" { type = string }

locals {
  accounts = {
    dataflow = {
      account_id   = "sa-dataflow"
      display_name = "Dataflow Streaming Pipeline"
      roles = [
        "roles/dataflow.worker",
        "roles/pubsub.subscriber",
        "roles/pubsub.publisher",
        "roles/bigquery.dataEditor",
        "roles/bigquery.jobUser",
        "roles/storage.objectAdmin",
        "roles/secretmanager.secretAccessor",
      ]
    }
    dataproc = {
      account_id   = "sa-dataproc"
      display_name = "Dataproc Serverless PySpark"
      roles = [
        "roles/dataproc.worker",
        "roles/bigquery.dataEditor",
        "roles/bigquery.jobUser",
        "roles/storage.objectAdmin",
      ]
    }
    functions = {
      account_id   = "sa-functions"
      display_name = "Cloud Functions Alerts"
      roles = [
        "roles/pubsub.publisher",
        "roles/bigquery.dataViewer",
        "roles/bigquery.jobUser",
        "roles/monitoring.metricWriter",
        "roles/secretmanager.secretAccessor",
      ]
    }
    composer = {
      account_id   = "sa-composer"
      display_name = "Cloud Composer Orchestration"
      roles = [
        "roles/composer.worker",
        "roles/dataproc.editor",
        "roles/bigquery.dataEditor",
        "roles/bigquery.jobUser",
        "roles/storage.objectAdmin",
      ]
    }
  }

  # Flatten (account, role) pairs for IAM bindings.
  account_roles = flatten([
    for k, v in local.accounts : [
      for role in v.roles : {
        key          = "${k}::${role}"
        account_key  = k
        role         = role
      }
    ]
  ])
}

resource "google_service_account" "this" {
  for_each     = local.accounts
  project      = var.project_id
  account_id   = each.value.account_id
  display_name = each.value.display_name
}

resource "google_project_iam_member" "bindings" {
  for_each = { for ar in local.account_roles : ar.key => ar }
  project  = var.project_id
  role     = each.value.role
  member   = "serviceAccount:${google_service_account.this[each.value.account_key].email}"
}

output "dataflow_sa_email"  { value = google_service_account.this["dataflow"].email }
output "dataproc_sa_email"  { value = google_service_account.this["dataproc"].email }
output "functions_sa_email" { value = google_service_account.this["functions"].email }
output "composer_sa_email"  { value = google_service_account.this["composer"].email }
