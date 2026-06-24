###############################################################################
# Root module — wires together all reusable child modules for the
# Real-Time Ride Tracking & Analytics Platform.
###############################################################################

locals {
  name_prefix = "ride-${var.environment}"

  common_labels = merge(var.labels, {
    environment = var.environment
  })

  # Bucket names must be globally unique → prefix with project id.
  raw_bucket      = "${var.project_id}-raw"
  lake_bucket     = "${var.project_id}-lake"
  code_bucket     = "${var.project_id}-code"
  staging_bucket  = "${var.project_id}-staging"
  temp_bucket     = "${var.project_id}-temp"
}

provider "google" {
  project = var.project_id
  region  = var.region
  zone    = var.zone
}

provider "google-beta" {
  project = var.project_id
  region  = var.region
  zone    = var.zone
}

# ---------------------------------------------------------------------------
# Service Accounts (least privilege per component)
# ---------------------------------------------------------------------------
module "service_accounts" {
  source     = "./modules/service_accounts"
  project_id = var.project_id
}

# ---------------------------------------------------------------------------
# Cloud Storage — data lake + code/staging buckets
# ---------------------------------------------------------------------------
module "storage" {
  source                  = "./modules/storage"
  project_id              = var.project_id
  location                = var.gcs_location
  labels                  = local.common_labels
  raw_retention_days      = var.raw_data_retention_days
  buckets = {
    raw     = local.raw_bucket
    lake    = local.lake_bucket
    code    = local.code_bucket
    staging = local.staging_bucket
    temp    = local.temp_bucket
  }
}

# ---------------------------------------------------------------------------
# Pub/Sub — ingest topic + subscription + DLQ + alerts topic
# ---------------------------------------------------------------------------
module "pubsub" {
  source                = "./modules/pubsub"
  project_id            = var.project_id
  labels                = local.common_labels
  dataflow_sa_email     = module.service_accounts.dataflow_sa_email
  cloud_functions_sa    = module.service_accounts.functions_sa_email
}

# ---------------------------------------------------------------------------
# BigQuery — bronze / silver / gold datasets
# ---------------------------------------------------------------------------
module "bigquery" {
  source     = "./modules/bigquery"
  project_id = var.project_id
  location   = var.bq_location
  labels     = local.common_labels
  datasets = {
    bronze = "ride_bronze"
    silver = "ride_silver"
    gold   = "ride_gold"
  }
  dataflow_sa_email = module.service_accounts.dataflow_sa_email
  dataproc_sa_email = module.service_accounts.dataproc_sa_email
}

# ---------------------------------------------------------------------------
# Dataproc Serverless — batch runtime config + history server (optional)
# ---------------------------------------------------------------------------
module "dataproc" {
  source         = "./modules/dataproc"
  project_id     = var.project_id
  region         = var.region
  labels         = local.common_labels
  dataproc_sa    = module.service_accounts.dataproc_sa_email
  staging_bucket = local.staging_bucket
}

# ---------------------------------------------------------------------------
# Cloud Functions — real-time alerts (source bucket + scaffolding)
# ---------------------------------------------------------------------------
module "cloud_functions" {
  source           = "./modules/cloud_functions"
  project_id       = var.project_id
  region           = var.region
  labels           = local.common_labels
  functions_sa     = module.service_accounts.functions_sa_email
  source_bucket    = local.code_bucket
  events_topic     = module.pubsub.events_topic_name
  alerts_topic     = module.pubsub.alerts_topic_name
  depends_on       = [module.storage, module.pubsub]
}

# ---------------------------------------------------------------------------
# Cloud Composer (optional, expensive)
# ---------------------------------------------------------------------------
module "composer" {
  source       = "./modules/composer"
  count        = var.create_composer ? 1 : 0
  project_id   = var.project_id
  region       = var.region
  labels       = local.common_labels
  composer_sa  = module.service_accounts.composer_sa_email
}
