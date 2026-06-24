#!/usr/bin/env bash
# =============================================================================
# Deploy the ride alerts Cloud Functions (Gen2).
#
# Usage:
#   PROJECT_ID=my-proj REGION=us-central1 bash deploy.sh
# =============================================================================
set -euo pipefail

PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID}"
REGION="${REGION:-us-central1}"
SA="${SA:-sa-functions@${PROJECT_ID}.iam.gserviceaccount.com}"
EVENTS_TOPIC="ride-events-topic"
ALERTS_TOPIC="ride-alerts-topic"

cd "$(dirname "$0")"

echo "==> Deploying ride-alerts (event-driven)"
gcloud functions deploy ride-alerts \
  --gen2 --project="${PROJECT_ID}" --region="${REGION}" \
  --runtime=python311 --source=. --entry-point=handle_event \
  --trigger-topic="${EVENTS_TOPIC}" \
  --service-account="${SA}" \
  --memory=512Mi --timeout=120s --max-instances=20 \
  --set-env-vars="PROJECT_ID=${PROJECT_ID},ALERT_TOPIC=${ALERTS_TOPIC}"

echo "==> Deploying ride-missing-payment-sweep (scheduled)"
gcloud functions deploy ride-missing-payment-sweep \
  --gen2 --project="${PROJECT_ID}" --region="${REGION}" \
  --runtime=python311 --source=. --entry-point=check_missing_payments \
  --trigger-topic="ride-payment-sweep-topic" \
  --service-account="${SA}" \
  --memory=256Mi --timeout=300s --max-instances=2 \
  --set-env-vars="PROJECT_ID=${PROJECT_ID},ALERT_TOPIC=${ALERTS_TOPIC}"

echo "==> Creating scheduler (every 5 min) for missing-payment sweep"
gcloud pubsub topics create ride-payment-sweep-topic --project="${PROJECT_ID}" 2>/dev/null || true
gcloud scheduler jobs create pubsub ride-payment-sweep-job \
  --project="${PROJECT_ID}" --location="${REGION}" \
  --schedule="*/5 * * * *" \
  --topic="ride-payment-sweep-topic" \
  --message-body="sweep" 2>/dev/null || echo "scheduler job already exists"
