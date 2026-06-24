# Deployment Guide

End-to-end deployment of the Real-Time Ride Tracking & Analytics Platform.

## 0. Prerequisites

```bash
# Tooling
gcloud version          # Google Cloud SDK
terraform version       # >= 1.5
python --version        # >= 3.10
java -version           # 11+ (for some Beam/Dataproc local testing, optional)

# Auth
gcloud auth login
gcloud auth application-default login

# Variables (used throughout)
export PROJECT_ID="my-ride-platform"
export REGION="us-central1"
export ZONE="us-central1-a"
gcloud config set project "$PROJECT_ID"
```

### Enable APIs

```bash
gcloud services enable \
  sqladmin.googleapis.com \
  storage.googleapis.com \
  pubsub.googleapis.com \
  dataflow.googleapis.com \
  bigquery.googleapis.com \
  dataproc.googleapis.com \
  cloudfunctions.googleapis.com \
  composer.googleapis.com \
  secretmanager.googleapis.com \
  monitoring.googleapis.com \
  logging.googleapis.com \
  aiplatform.googleapis.com \
  cloudbuild.googleapis.com \
  run.googleapis.com \
  eventarc.googleapis.com
```

## Phase 2 — Infrastructure (Terraform)

```bash
cd infra/terraform
terraform init
terraform plan  -var="project_id=$PROJECT_ID" -var="region=$REGION"
terraform apply -var="project_id=$PROJECT_ID" -var="region=$REGION" -auto-approve
```

This provisions: GCS buckets, Pub/Sub topics+subs, BigQuery datasets, service accounts,
Dataproc batch config, Cloud Functions scaffolding, and (optionally) Composer.

## Phase 3 — Source DB, Schemas, Pub/Sub, Dataflow

### Cloud SQL (source dimensions)

```bash
# Create instance (Postgres)
gcloud sql instances create ride-sql \
  --database-version=POSTGRES_15 --tier=db-custom-2-7680 --region=$REGION

gcloud sql databases create ride_oltp --instance=ride-sql
gcloud sql users set-password postgres --instance=ride-sql --password="<store-in-secret-manager>"

# Apply DDL + seed data (via Cloud SQL Auth proxy or psql)
psql "$CONN_STRING" -f sql/cloud_sql/01_schema.sql
psql "$CONN_STRING" -f sql/cloud_sql/02_seed_data.sql
```

### Pub/Sub (if not created via Terraform)

```bash
bash pubsub/deploy_pubsub.sh
```

### Dataflow streaming job

```bash
bash dataflow/deploy_dataflow.sh
```

## Phase 4 — Bronze Layer

```bash
bq query --use_legacy_sql=false < sql/bronze/01_create_dataset.sql
bq query --use_legacy_sql=false < sql/bronze/02_bronze_ride_events.sql
bq query --use_legacy_sql=false < sql/bronze/03_bronze_gps_events.sql
bq query --use_legacy_sql=false < sql/bronze/04_bronze_payment_events.sql
```

## Phase 5 — Silver Layer (Dataproc Serverless)

```bash
# stage code
gsutil cp -r dataproc gs://$PROJECT_ID-code/dataproc/

gcloud dataproc batches submit pyspark \
  gs://$PROJECT_ID-code/dataproc/silver/silver_rides.py \
  --region=$REGION --deps-bucket=gs://$PROJECT_ID-staging \
  --py-files=gs://$PROJECT_ID-code/dataproc/common/spark_utils.py \
  -- --project=$PROJECT_ID --bronze_dataset=ride_bronze --silver_dataset=ride_silver
```

## Phase 6 — Gold Layer

```bash
# Option A: PySpark on Dataproc Serverless
gcloud dataproc batches submit pyspark \
  gs://$PROJECT_ID-code/dataproc/gold/gold_daily_revenue.py \
  --region=$REGION --deps-bucket=gs://$PROJECT_ID-staging \
  -- --project=$PROJECT_ID --silver_dataset=ride_silver --gold_dataset=ride_gold

# Option B: pure BigQuery SQL
bq query --use_legacy_sql=false < sql/gold/gold_daily_revenue.sql
```

## Phase 7 — Cloud Functions (Alerts)

```bash
cd cloud_functions/ride_alerts
gcloud functions deploy ride-alerts \
  --gen2 --runtime=python311 --region=$REGION \
  --source=. --entry-point=handle_event \
  --trigger-topic=ride-events-topic \
  --set-env-vars=PROJECT_ID=$PROJECT_ID,ALERT_TOPIC=ride-alerts-topic
```

## Phase 8 — Composer

```bash
# Create environment (one-time, slow ~25 min)
gcloud composer environments create ride-composer \
  --location=$REGION --image-version=composer-2-airflow-2

# Upload DAGs
gcloud composer environments storage dags import \
  --environment=ride-composer --location=$REGION \
  --source=composer/dags/ride_analytics_batch_dag.py
```

## Phase 9 — CI/CD

```bash
# Connect repo + create trigger, or run ad-hoc:
gcloud builds submit --config=cicd/cloudbuild.yaml \
  --substitutions=_PROJECT_ID=$PROJECT_ID,_REGION=$REGION
```

## Phase 10 — Monitoring

```bash
# Alert policies
for f in monitoring/alert_policies/*.json; do
  gcloud alpha monitoring policies create --policy-from-file="$f"
done

# Dashboards
for f in monitoring/dashboards/*.json; do
  gcloud monitoring dashboards create --config-from-file="$f"
done
```

## Teardown

```bash
cd infra/terraform && terraform destroy -var="project_id=$PROJECT_ID" -var="region=$REGION"
gcloud composer environments delete ride-composer --location=$REGION -q
gcloud sql instances delete ride-sql -q
```
