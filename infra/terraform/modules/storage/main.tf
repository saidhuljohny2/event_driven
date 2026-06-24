###############################################################################
# Module: storage
# Creates the data-lake + code/staging/temp buckets with lifecycle rules,
# uniform bucket-level access, and versioning where appropriate.
###############################################################################

variable "project_id"         { type = string }
variable "location"           { type = string }
variable "labels"             { type = map(string) }
variable "raw_retention_days" { type = number }
variable "buckets" {
  description = "Logical name -> physical bucket name."
  type        = map(string)
}

# Buckets that should keep object versions (code/raw for replay & rollback).
locals {
  versioned = toset(["raw", "code"])
}

resource "google_storage_bucket" "this" {
  for_each = var.buckets

  name                        = each.value
  project                     = var.project_id
  location                    = var.location
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  force_destroy               = false
  labels                      = var.labels

  versioning {
    enabled = contains(local.versioned, each.key)
  }

  # Tier RAW data to colder storage to save cost.
  dynamic "lifecycle_rule" {
    for_each = each.key == "raw" ? [1] : []
    content {
      condition {
        age = var.raw_retention_days
      }
      action {
        type          = "SetStorageClass"
        storage_class = "COLDLINE"
      }
    }
  }

  # Clean up Dataflow/Dataproc temp artifacts automatically.
  dynamic "lifecycle_rule" {
    for_each = contains(["temp", "staging"], each.key) ? [1] : []
    content {
      condition {
        age = 7
      }
      action {
        type = "Delete"
      }
    }
  }
}

output "bucket_urls" {
  value = { for k, b in google_storage_bucket.this : k => "gs://${b.name}" }
}

output "bucket_names" {
  value = { for k, b in google_storage_bucket.this : k => b.name }
}
