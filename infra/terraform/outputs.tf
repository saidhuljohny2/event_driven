output "raw_bucket" {
  description = "RAW landing bucket."
  value       = module.storage.bucket_urls["raw"]
}

output "code_bucket" {
  description = "Code/artifact bucket."
  value       = module.storage.bucket_urls["code"]
}

output "staging_bucket" {
  description = "Dataflow/Dataproc staging bucket."
  value       = module.storage.bucket_urls["staging"]
}

output "events_topic" {
  description = "Pub/Sub ride events topic."
  value       = module.pubsub.events_topic_name
}

output "events_subscription" {
  description = "Pub/Sub ride events subscription."
  value       = module.pubsub.events_subscription_name
}

output "dlq_topic" {
  description = "Pub/Sub dead-letter topic."
  value       = module.pubsub.dlq_topic_name
}

output "bronze_dataset" {
  description = "BigQuery bronze dataset."
  value       = module.bigquery.dataset_ids["bronze"]
}

output "silver_dataset" {
  value = module.bigquery.dataset_ids["silver"]
}

output "gold_dataset" {
  value = module.bigquery.dataset_ids["gold"]
}

output "dataflow_sa" {
  value = module.service_accounts.dataflow_sa_email
}

output "dataproc_sa" {
  value = module.service_accounts.dataproc_sa_email
}
