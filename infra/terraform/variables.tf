variable "project_id" {
  description = "GCP project id."
  type        = string
}

variable "region" {
  description = "Primary GCP region."
  type        = string
  default     = "us-central1"
}

variable "zone" {
  description = "Primary GCP zone."
  type        = string
  default     = "us-central1-a"
}

variable "environment" {
  description = "Deployment environment (dev/stg/prod)."
  type        = string
  default     = "dev"
}

variable "labels" {
  description = "Common resource labels."
  type        = map(string)
  default = {
    platform = "ride-analytics"
    managed  = "terraform"
  }
}

variable "bq_location" {
  description = "BigQuery dataset location."
  type        = string
  default     = "US"
}

variable "gcs_location" {
  description = "GCS bucket location."
  type        = string
  default     = "US"
}

variable "raw_data_retention_days" {
  description = "Days before RAW objects transition to coldline."
  type        = number
  default     = 30
}

variable "create_composer" {
  description = "Whether to create the (expensive, slow) Composer environment."
  type        = bool
  default     = false
}

variable "create_cloud_sql" {
  description = "Whether to create the Cloud SQL source instance."
  type        = bool
  default     = true
}

variable "cloud_sql_tier" {
  description = "Cloud SQL machine tier."
  type        = string
  default     = "db-custom-2-7680"
}

variable "dataflow_max_workers" {
  description = "Max Dataflow streaming workers."
  type        = number
  default     = 5
}
