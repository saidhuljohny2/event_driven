# Runbook — Real-Time Ride Tracking & Analytics Platform

Operational runbook for deploying, validating, operating, and troubleshooting the
platform. Follow the sections in order for a first-time deployment; jump to
**Day-2 Operations** / **Incident Response** for ongoing work.

> Legend: 🟢 routine · 🟡 needs care · 🔴 destructive / production-impacting

---

## 0. Before You Begin

### 0.1 Required tools (run on your workstation / Cloud Shell)

```bash
gcloud version        # Google Cloud SDK (latest)
terraform version     # >= 1.5
python --version       # >= 3.10
```

### 0.2 Set session variables (used by every step)

```bash
export PROJECT_ID="my-ride-platform"      # <-- change me
export REGION="us-central1"
export ZONE="us-central1-a"
gcloud config set project "$PROJECT_ID"
gcloud config set compute/region "$REGION"
```

### 0.3 Authenticate

```bash
gcloud auth login
gcloud auth application-default login
```

### 0.4 Pre-flight checklist

- [ ] Billing is enabled on `$PROJECT_ID`
- [ ] You have `roles/owner` or equivalent (Editor + IAM admin + Service Usage admin)
- [ ] Org policies allow the services below (external IPs, SA key creation if needed)
- [ ] You are deploying to the **correct** project (`gcloud config get-value project`)

---

## 1. Enable APIs 🟢

```bash
gcloud services enable \
  sqladmin.googleapis.com storage.googleapis.com pubsub.googleapis.com \
  dataflow.googleapis.com bigquery.googleapis.com dataproc.googleapis.com \
  cloudfunctions.googleapis.com composer.googleapis.com \
  secretmanager.googleapis.com monitoring.googleapis.com logging.googleapis.com \
  aiplatform.googleapis.com cloudbuild.googleapis.com run.googleapis.com \
  eventarc.googleapis.com cloudscheduler.googleapis.com firestore.googleapis.com
```

**Verify:** `gcloud services list --enabled | grep -E 'dataflow|pubsub|bigquery'` returns rows.

---

## 2. Provision Infrastructure (Terraform) 🟡

### 2.1 Bootstrap remote state (one-time)

```bash
gsutil mb -l US "gs://${PROJECT_ID}-tfstate"
gsutil versioning set on "gs://${PROJECT_ID}-tfstate"
```

### 2.2 Init + plan + apply

```bash
cd infra/terraform
terraform init -backend-config="bucket=${PROJECT_ID}-tfstate"
terraform plan  -var="project_id=${PROJECT_ID}" -var-file=environments/dev.tfvars
terraform apply -var="project_id=${PROJECT_ID}" -var-file=environments/dev.tfvars
```

This creates: GCS buckets (`raw`, `lake`, `code`, `staging`, `temp`), Pub/Sub
(`ride-events-topic`, `ride-events-sub`, DLQ, `ride-alerts-topic`), BigQuery datasets
(`ride_bronze/silver/gold`), and 4 service accounts.

### 2.3 Capture outputs

```bash
terraform output            # note bucket names, topic/sub, SA emails
cd ../..
```

**Verify:**
```bash
gsutil ls -p "$PROJECT_ID" | grep -E "raw|code|staging"
gcloud pubsub topics list --format='value(name)'
bq ls --project_id="$PROJECT_ID"
```

> 🟡 `create_composer=false` in `dev.tfvars`. Composer is created separately in Step 8
> (or set `create_composer=true` for prod and re-apply — takes ~25 min).

---

## 3. Source Database — Cloud SQL 🟡

### 3.1 Create instance + database

```bash
gcloud sql instances create ride-sql \
  --database-version=POSTGRES_15 --tier=db-custom-1-3840 --region="$REGION"

gcloud sql databases create ride_oltp --instance=ride-sql
```

### 3.2 Store the DB password in Secret Manager (never hard-code) 🟡

```bash
DB_PASS="$(openssl rand -base64 24)"
printf '%s' "$DB_PASS" | gcloud secrets create ride-sql-password --data-file=-
gcloud sql users set-password postgres --instance=ride-sql --password="$DB_PASS"
```

### 3.3 Apply schema + seed data

```bash
# Start the Cloud SQL Auth Proxy in a second terminal:
#   ./cloud-sql-proxy ${PROJECT_ID}:${REGION}:ride-sql --port 5432
export PGPASSWORD="$DB_PASS"
psql -h 127.0.0.1 -U postgres -d ride_oltp -f sql/cloud_sql/01_schema.sql
psql -h 127.0.0.1 -U postgres -d ride_oltp -f sql/cloud_sql/02_seed_data.sql
```

**Verify:** `psql ... -c "SELECT count(*) FROM ride.drivers;"` → 8 rows.

---

## 4. BigQuery — Create All Layer Tables 🟢

```bash
# Bronze
for f in sql/bronze/*.sql; do bq query --use_legacy_sql=false < "$f"; done
# Silver (reference DDL; jobs also auto-create)
for f in sql/silver/*.sql; do bq query --use_legacy_sql=false < "$f"; done
# Gold (creates target tables; transforms run later)
bq query --use_legacy_sql=false < sql/gold/01_create_dataset.sql
```

**Verify:**
```bash
bq ls ride_bronze && bq show --format=prettyjson ride_bronze.bronze_ride_events \
  | grep -E 'timePartitioning|clustering' -A2
```

### 4.1 (Optional) Load dimension snapshots from Cloud SQL
Use BigQuery federation (`EXTERNAL_QUERY`) per the commented examples in
`sql/bronze/05_bronze_dimensions.sql`, or a Composer `PostgresToGCS → GCSToBigQuery` flow.

---

## 5. Pub/Sub 🟢

> Already created by Terraform. Skip unless you provisioned without it.

```bash
PROJECT_ID="$PROJECT_ID" bash pubsub/deploy_pubsub.sh
```

**Verify:** `gcloud pubsub subscriptions describe ride-events-sub --format='value(deadLetterPolicy.deadLetterTopic)'`
shows the DLQ topic.

---

## 6. Streaming Pipeline — Dataflow 🟡

### 6.1 Smoke-test locally first (recommended)

```bash
cd dataflow
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest tests/ -v          # transforms + schema validation
deactivate && cd ..
```

### 6.2 Launch the streaming job

```bash
cd dataflow
PROJECT_ID="$PROJECT_ID" REGION="$REGION" \
  STAGING_BUCKET="gs://${PROJECT_ID}-staging" \
  TEMP_BUCKET="gs://${PROJECT_ID}-temp" \
  RAW_BUCKET="gs://${PROJECT_ID}-raw" \
  bash deploy_dataflow.sh
cd ..
```

**Verify:**
```bash
gcloud dataflow jobs list --region="$REGION" --status=active \
  --format='table(name,state,createTime)'
```
Job state should reach **Running** within ~3–5 min.

---

## 7. Generate Test Events + Validate the Stream 🟢

```bash
pip install -r data_generator/requirements.txt
python data_generator/generate_events.py --project "$PROJECT_ID" --rides 100 --rate 25
```

**Verify end-to-end (within ~2 min):**

```bash
# RAW landing in GCS
gsutil ls "gs://${PROJECT_ID}-raw/raw/ride_events/" | head

# Bronze rows in BigQuery (partition filter required!)
bq query --use_legacy_sql=false \
'SELECT event_type, COUNT(*) c
 FROM `'"$PROJECT_ID"'.ride_bronze.bronze_ride_events`
 WHERE event_date = CURRENT_DATE() GROUP BY 1 ORDER BY 2 DESC'

# DLQ should be ~empty for valid events
gcloud pubsub subscriptions pull ride-events-dlq-sub --limit=5 --auto-ack
```

> 🟡 If Bronze is empty: check the Dataflow job graph for errors (Step 12.2) and confirm
> the subscription has no large backlog.

---

## 8. Cloud Composer (Batch Orchestration) 🔴 (slow/expensive)

### 8.1 Create the environment (~25 min)

```bash
gcloud composer environments create ride-composer \
  --location="$REGION" --image-version=composer-2-airflow-2 \
  --service-account="sa-composer@${PROJECT_ID}.iam.gserviceaccount.com"
```

### 8.2 Set environment variables

```bash
gcloud composer environments update ride-composer --location="$REGION" \
  --update-env-variables=\
GCP_PROJECT="$PROJECT_ID",GCP_REGION="$REGION",\
CODE_BUCKET="${PROJECT_ID}-code",STAGING_BUCKET="${PROJECT_ID}-staging",\
TEMP_BUCKET="${PROJECT_ID}-temp",\
DATAPROC_SA="sa-dataproc@${PROJECT_ID}.iam.gserviceaccount.com",\
BRONZE_DATASET=ride_bronze,SILVER_DATASET=ride_silver,GOLD_DATASET=ride_gold,\
ALERT_EMAIL="data-oncall@example.com"
```

### 8.3 Stage Dataproc code + upload the DAG

```bash
# Package + upload PySpark jobs and the shared common module
(cd dataproc && zip -r /tmp/dataproc_common.zip common >/dev/null)
gsutil cp /tmp/dataproc_common.zip "gs://${PROJECT_ID}-code/dataproc/dataproc_common.zip"
gsutil -m cp dataproc/silver/*.py "gs://${PROJECT_ID}-code/dataproc/silver/"
gsutil -m cp dataproc/gold/*.py   "gs://${PROJECT_ID}-code/dataproc/gold/"

# Upload the DAG
gcloud composer environments storage dags import \
  --environment=ride-composer --location="$REGION" \
  --source=composer/dags/ride_analytics_batch_dag.py
```

**Verify:** open the Airflow UI (`gcloud composer environments describe ride-composer
--location="$REGION" --format='value(config.airflowUri)'`) → DAG `ride_analytics_batch`
appears with no import errors.

### 8.4 Trigger a manual run

```bash
gcloud composer environments run ride-composer --location="$REGION" \
  dags trigger -- ride_analytics_batch
```

**Verify:** Silver + Gold tables populate:
```bash
bq query --use_legacy_sql=false \
'SELECT COUNT(*) FROM `'"$PROJECT_ID"'.ride_silver.silver_rides`'
```

---

## 9. Batch Jobs Without Composer (manual alternative) 🟢

```bash
# Silver
PROJECT_ID="$PROJECT_ID" REGION="$REGION" bash dataproc/submit_batch.sh silver/silver_rides.py
PROJECT_ID="$PROJECT_ID" REGION="$REGION" bash dataproc/submit_batch.sh silver/silver_gps_tracking.py
PROJECT_ID="$PROJECT_ID" REGION="$REGION" bash dataproc/submit_batch.sh silver/silver_driver_activity.py
# Gold
PROJECT_ID="$PROJECT_ID" REGION="$REGION" bash dataproc/submit_batch.sh gold/gold_daily_revenue.py
PROJECT_ID="$PROJECT_ID" REGION="$REGION" bash dataproc/submit_batch.sh gold/gold_city_metrics.py
PROJECT_ID="$PROJECT_ID" REGION="$REGION" bash dataproc/submit_batch.sh gold/gold_driver_performance.py
PROJECT_ID="$PROJECT_ID" REGION="$REGION" bash dataproc/submit_batch.sh gold/gold_hourly_demand.py
```

Or run Gold purely in BigQuery:
```bash
for f in sql/gold/gold_*.sql; do bq query --use_legacy_sql=false < "$f"; done
```

**Verify:** `gcloud dataproc batches list --region="$REGION"` → state `SUCCEEDED`.

---

## 10. Real-Time Alerts — Cloud Functions 🟡

### 10.1 Create the Firestore database (state backend, one-time)

```bash
gcloud firestore databases create --location="$REGION"
```

### 10.2 Deploy functions + scheduler

```bash
cd cloud_functions/ride_alerts
PROJECT_ID="$PROJECT_ID" REGION="$REGION" bash deploy.sh
cd ../..
```

**Verify:**
```bash
gcloud functions describe ride-alerts --gen2 --region="$REGION" --format='value(state)'
# Trigger an anomaly and watch logs:
gcloud functions logs read ride-alerts --gen2 --region="$REGION" --limit=20
```

---

## 11. Monitoring & Looker 🟢

### 11.1 Notification channel + alert policies

```bash
CHANNEL=$(gcloud beta monitoring channels create \
  --display-name="Data On-Call" --type=email \
  --channel-labels=email_address=data-oncall@example.com --format='value(name)')

for f in monitoring/alert_policies/*.json; do
  gcloud alpha monitoring policies create --policy-from-file="$f" \
    --notification-channels="$CHANNEL"
done

gcloud monitoring dashboards create \
  --config-from-file=monitoring/dashboards/ride_platform_overview.json
```

### 11.2 Looker
Create a BigQuery connection named `ride_bigquery`, import `looker/` into a Looker
project via Git, then deploy. Dashboards: **Executive**, **Operations**, **Driver**.

---

## 12. Day-2 Operations

### 12.1 Daily health check 🟢
```bash
# Active streaming job
gcloud dataflow jobs list --region="$REGION" --status=active

# Subscription backlog (should be low/stable)
gcloud monitoring time-series list \
  --filter='metric.type="pubsub.googleapis.com/subscription/num_undelivered_messages"' \
  --format='value(points[0].value.int64Value)' 2>/dev/null | head

# Last batch DAG run
gcloud composer environments run ride-composer --location="$REGION" \
  dags list-runs -- -d ride_analytics_batch | head
```

### 12.2 Inspect a Dataflow job 🟢
```bash
JOB_ID=$(gcloud dataflow jobs list --region="$REGION" --status=active \
  --format='value(JOB_ID)' | head -1)
gcloud dataflow jobs show "$JOB_ID" --region="$REGION"
```

### 12.3 Update the streaming pipeline (drain + relaunch) 🟡
```bash
# Drain in-flight data (no data loss), then deploy the new version
gcloud dataflow jobs drain "$JOB_ID" --region="$REGION"
cd dataflow && PROJECT_ID="$PROJECT_ID" REGION="$REGION" bash deploy_dataflow.sh && cd ..
```

### 12.4 Replay from the RAW zone or DLQ 🟡
```bash
# Inspect dead-lettered messages
gcloud pubsub subscriptions pull ride-events-dlq-sub --limit=20 --auto-ack

# Re-publish fixed events (after correcting upstream) by reading RAW JSON and
# publishing back to ride-events-topic, e.g. with a small script using gsutil cat.
```

### 12.5 Backfill a specific date 🟢
```bash
PROJECT_ID="$PROJECT_ID" REGION="$REGION" \
  bash dataproc/submit_batch.sh silver/silver_rides.py
# (submit_batch passes through --process_date when set in the script env)
```
Or in Composer: trigger the DAG with a past logical date (`dags trigger -e 2026-06-20`).

---

## 13. Incident Response (Alert Playbooks)

| Alert | Likely cause | First actions |
|-------|--------------|---------------|
| **Pub/Sub Backlog** (oldest unacked > 5m) | Dataflow stalled / under-scaled / BQ insert errors | Check job state (12.2); look for BQ quota/schema errors; raise `MAX_WORKERS` and redeploy (12.3) |
| **Dataflow System Lag > 120s** | Hot keys, slow BQ writes, undersized workers | Inspect job metrics; check BigQuery streaming errors; scale workers |
| **BigQuery Job Failures** | Schema drift, quota, bad partition filter | Read failed job: `bq show -j <job_id>`; reconcile schema vs `schemas.py`; verify DDL applied |
| **Pipeline Errors (log-based)** | Any component ERROR (DF/Dataproc/Composer) | Open Cloud Logging filtered to the resource; identify the failing task; re-run after fix |
| **DRIVER_STATIONARY** | Real stuck driver / GPS spoofing | Ops contacts driver; verify GPS pings in `silver_gps_tracking` |
| **RIDE_DURATION_EXCEEDED** | Long trip / forgotten "end ride" | Ops verifies completion event; auto-close stale rides if needed |
| **PAYMENT_MISSING** | Payment service failure / async lag | Check `pending_payments` in Firestore; reconcile with `bronze_payment_events` |
| **SURGE_DEMAND** | Genuine demand spike | Pricing/dispatch enables surge; confirm via `gold_hourly_demand` |

### 13.1 Triage a failed batch task 🟢
```bash
# Find the failed Dataproc batch
gcloud dataproc batches list --region="$REGION" --filter='state=FAILED'
gcloud dataproc batches describe <BATCH_ID> --region="$REGION"
# Spark logs are in the staging bucket / Cloud Logging (resource cloud_dataproc_batch)
```

### 13.2 Data-quality failure (DAG `data_quality` group failed) 🟡
1. Identify which check failed in the Airflow task logs.
2. Inspect the offending partition, e.g. duplicate rides:
```bash
bq query --use_legacy_sql=false \
'SELECT ride_id, COUNT(*) c FROM `'"$PROJECT_ID"'.ride_silver.silver_rides`
 WHERE ride_date = CURRENT_DATE() GROUP BY 1 HAVING c > 1'
```
3. Re-run the Silver job for that date (12.5); the write overwrites the partition.

---

## 14. Security & Secrets 🟡
- DB credentials live in Secret Manager (`ride-sql-password`); rotate with
  `gcloud secrets versions add`.
- Service accounts are least-privilege (see `infra/terraform/modules/service_accounts`).
- Never commit SA keys or `.env`; `.gitignore` blocks common patterns.
- For production: private IP on Cloud SQL, VPC-SC perimeter, CMEK on GCS/BQ.

---

## 15. Cost Controls 🟢
- BigQuery tables enforce `require_partition_filter` — always filter on the date column.
- GCS RAW lifecycle tiers data to Coldline after N days (Terraform var).
- Dataproc Serverless = no idle cluster cost; tune `maxExecutors` in `submit_batch.sh`.
- Use Dataflow Streaming Engine + autoscaling; cap `MAX_WORKERS`.
- Drain (not cancel) Dataflow when updating to avoid reprocessing.

---

## 16. Teardown 🔴 (irreversible)

```bash
# Stop streaming
gcloud dataflow jobs drain "$JOB_ID" --region="$REGION"

# Composer (slow)
gcloud composer environments delete ride-composer --location="$REGION" -q

# Functions + scheduler
gcloud functions delete ride-alerts --gen2 --region="$REGION" -q
gcloud functions delete ride-missing-payment-sweep --gen2 --region="$REGION" -q
gcloud scheduler jobs delete ride-payment-sweep-job --location="$REGION" -q

# Cloud SQL
gcloud sql instances delete ride-sql -q

# Everything in Terraform (buckets, Pub/Sub, datasets, SAs)
cd infra/terraform
terraform destroy -var="project_id=${PROJECT_ID}" -var-file=environments/dev.tfvars
cd ../..

# State bucket (last)
gsutil rm -r "gs://${PROJECT_ID}-tfstate"
```

> 🔴 `terraform destroy` will fail to delete non-empty BigQuery datasets / buckets unless
> `delete_contents_on_destroy` / `force_destroy` were enabled. Empty them first or set those
> flags deliberately for non-prod.

---

## Appendix A — One-Page Quick Deploy

```bash
export PROJECT_ID=my-ride-platform REGION=us-central1
gcloud config set project $PROJECT_ID
# 1 APIs
bash -c 'gcloud services enable dataflow.googleapis.com pubsub.googleapis.com bigquery.googleapis.com dataproc.googleapis.com storage.googleapis.com cloudfunctions.googleapis.com composer.googleapis.com secretmanager.googleapis.com monitoring.googleapis.com logging.googleapis.com sqladmin.googleapis.com firestore.googleapis.com cloudscheduler.googleapis.com'
# 2 Infra
gsutil mb -l US gs://$PROJECT_ID-tfstate && gsutil versioning set on gs://$PROJECT_ID-tfstate
(cd infra/terraform && terraform init -backend-config="bucket=$PROJECT_ID-tfstate" && terraform apply -var="project_id=$PROJECT_ID" -var-file=environments/dev.tfvars -auto-approve)
# 3 BQ DDL
for f in sql/bronze/*.sql sql/silver/*.sql sql/gold/01_create_dataset.sql; do bq query --use_legacy_sql=false < "$f"; done
# 4 Stream
(cd dataflow && PROJECT_ID=$PROJECT_ID REGION=$REGION bash deploy_dataflow.sh)
# 5 Smoke
python data_generator/generate_events.py --project $PROJECT_ID --rides 100 --rate 25
```

---

## Appendix B — Validation Matrix

| Component | Command | Expected |
|-----------|---------|----------|
| Buckets | `gsutil ls -p $PROJECT_ID` | raw/lake/code/staging/temp exist |
| Pub/Sub | `gcloud pubsub topics list` | events + dlq + alerts topics |
| Bronze | `bq query 'SELECT COUNT(*) ... WHERE event_date=CURRENT_DATE()'` | > 0 after Step 7 |
| Dataflow | `gcloud dataflow jobs list --status=active` | one Running job |
| DLQ | `gcloud pubsub subscriptions pull ride-events-dlq-sub` | empty for valid input |
| Silver | `bq query 'SELECT COUNT(*) FROM ride_silver.silver_rides'` | > 0 after batch |
| Gold | `bq query 'SELECT * FROM ride_gold.gold_daily_revenue LIMIT 5'` | rows present |
| Functions | `gcloud functions describe ride-alerts --gen2` | state ACTIVE |
| Composer | Airflow UI | DAG present, no import errors |
| Monitoring | Console → Monitoring → Dashboards | "Pipeline Health Overview" |
```
