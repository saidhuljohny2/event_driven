#!/usr/bin/env bash
# =============================================================================
# Launch the ride events streaming pipeline on Dataflow.
#
# Usage:
#   PROJECT_ID=my-proj REGION=us-central1 bash dataflow/deploy_dataflow.sh
# =============================================================================
set -euo pipefail

PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID}"
REGION="${REGION:-us-central1}"
JOB_NAME="ride-events-streaming-$(date +%Y%m%d-%H%M%S)"
STAGING_BUCKET="${STAGING_BUCKET:-gs://${PROJECT_ID}-staging}"
TEMP_BUCKET="${TEMP_BUCKET:-gs://${PROJECT_ID}-temp}"
RAW_BUCKET="${RAW_BUCKET:-gs://${PROJECT_ID}-raw}"
SERVICE_ACCOUNT="${SERVICE_ACCOUNT:-sa-dataflow@${PROJECT_ID}.iam.gserviceaccount.com}"
MAX_WORKERS="${MAX_WORKERS:-5}"

cd "$(dirname "$0")"

python -m ride_pipeline.main \
  --runner=DataflowRunner \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --job_name="${JOB_NAME}" \
  --temp_location="${TEMP_BUCKET}/dataflow/temp" \
  --staging_location="${STAGING_BUCKET}/dataflow/staging" \
  --service_account_email="${SERVICE_ACCOUNT}" \
  --setup_file=./setup.py \
  --streaming \
  --enable_streaming_engine \
  --autoscaling_algorithm=THROUGHPUT_BASED \
  --max_num_workers="${MAX_WORKERS}" \
  --input_subscription="projects/${PROJECT_ID}/subscriptions/ride-events-sub" \
  --dlq_topic="projects/${PROJECT_ID}/topics/ride-events-dlq" \
  --raw_output_path="${RAW_BUCKET}/raw/ride_events" \
  --bronze_dataset="ride_bronze"

echo "Submitted Dataflow job: ${JOB_NAME}"
