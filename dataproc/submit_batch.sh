#!/usr/bin/env bash
# =============================================================================
# Submit a PySpark job to Dataproc Serverless.
#
# Usage:
#   PROJECT_ID=my-proj REGION=us-central1 \
#     bash dataproc/submit_batch.sh silver/silver_rides.py
# =============================================================================
set -euo pipefail

JOB_PATH="${1:?Usage: submit_batch.sh <relative_job_path.py>}"
PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID}"
REGION="${REGION:-us-central1}"
CODE_BUCKET="${CODE_BUCKET:-gs://${PROJECT_ID}-code}"
STAGING_BUCKET="${STAGING_BUCKET:-gs://${PROJECT_ID}-staging}"
TEMP_BUCKET_NAME="${TEMP_BUCKET_NAME:-${PROJECT_ID}-temp}"
SA="${SA:-sa-dataproc@${PROJECT_ID}.iam.gserviceaccount.com}"
RUNTIME_VERSION="${RUNTIME_VERSION:-2.2}"

cd "$(dirname "$0")"

# Package the common module so jobs can `from common import spark_utils`.
ZIP_PATH="/tmp/dataproc_common.zip"
rm -f "$ZIP_PATH"
zip -r "$ZIP_PATH" common >/dev/null
gsutil cp "$ZIP_PATH" "${CODE_BUCKET}/dataproc/dataproc_common.zip" >/dev/null
gsutil cp "$JOB_PATH" "${CODE_BUCKET}/dataproc/$(basename "$JOB_PATH")" >/dev/null

gcloud dataproc batches submit pyspark \
  "${CODE_BUCKET}/dataproc/$(basename "$JOB_PATH")" \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --deps-bucket="${STAGING_BUCKET}" \
  --service-account="${SA}" \
  --version="${RUNTIME_VERSION}" \
  --py-files="${CODE_BUCKET}/dataproc/dataproc_common.zip" \
  --properties="spark.dynamicAllocation.enabled=true,spark.dynamicAllocation.minExecutors=2,spark.dynamicAllocation.maxExecutors=20" \
  -- \
  --project="${PROJECT_ID}" \
  --bronze_dataset="ride_bronze" \
  --silver_dataset="ride_silver" \
  --gold_dataset="ride_gold" \
  --temp_bucket="${TEMP_BUCKET_NAME}" \
  --fail_on_dq
