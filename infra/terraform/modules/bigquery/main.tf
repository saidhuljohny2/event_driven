###############################################################################
# Module: bigquery
# Creates the medallion datasets (bronze/silver/gold) and grants component SAs.
# Table DDL is managed separately via sql/ scripts (kept out of TF so analysts
# can iterate on schemas without a terraform apply).
###############################################################################

variable "project_id"        { type = string }
variable "location"          { type = string }
variable "labels"            { type = map(string) }
variable "datasets"          { type = map(string) }
variable "dataflow_sa_email" { type = string }
variable "dataproc_sa_email" { type = string }

locals {
  dataset_descriptions = {
    bronze = "Bronze layer: typed, append-only raw events."
    silver = "Silver layer: cleaned, deduplicated, conformed entities."
    gold   = "Gold layer: business marts for BI and ML."
  }
}

resource "google_bigquery_dataset" "this" {
  for_each = var.datasets

  dataset_id    = each.value
  project       = var.project_id
  location      = var.location
  friendly_name = each.value
  description   = local.dataset_descriptions[each.key]
  labels        = var.labels

  default_partition_expiration_ms = null
  delete_contents_on_destroy      = false
}

# Dataflow writes Bronze.
resource "google_bigquery_dataset_iam_member" "dataflow_bronze_editor" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.this["bronze"].dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${var.dataflow_sa_email}"
}

# Dataproc reads Bronze, writes Silver + Gold.
resource "google_bigquery_dataset_iam_member" "dataproc_editor" {
  for_each   = var.datasets
  project    = var.project_id
  dataset_id = google_bigquery_dataset.this[each.key].dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${var.dataproc_sa_email}"
}

output "dataset_ids" {
  value = { for k, d in google_bigquery_dataset.this : k => d.dataset_id }
}
