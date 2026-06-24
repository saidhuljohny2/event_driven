#!/usr/bin/env bash
# =============================================================================
# Deploy Pub/Sub topics + subscriptions for the ride platform.
# Idempotent: skips resources that already exist.
#
# Usage:
#   PROJECT_ID=my-proj bash pubsub/deploy_pubsub.sh
# =============================================================================
set -euo pipefail

PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID}"
EVENTS_TOPIC="ride-events-topic"
DLQ_TOPIC="ride-events-dlq"
ALERTS_TOPIC="ride-alerts-topic"
EVENTS_SUB="ride-events-sub"
DLQ_SUB="ride-events-dlq-sub"
MAX_DELIVERY_ATTEMPTS=5

create_topic() {
  local topic="$1"
  if gcloud pubsub topics describe "$topic" --project="$PROJECT_ID" >/dev/null 2>&1; then
    echo "topic $topic already exists"
  else
    gcloud pubsub topics create "$topic" --project="$PROJECT_ID" \
      --message-retention-duration=24h
    echo "created topic $topic"
  fi
}

echo "==> Creating topics"
create_topic "$EVENTS_TOPIC"
create_topic "$DLQ_TOPIC"
create_topic "$ALERTS_TOPIC"

echo "==> Creating main subscription with DLQ"
if gcloud pubsub subscriptions describe "$EVENTS_SUB" --project="$PROJECT_ID" >/dev/null 2>&1; then
  echo "subscription $EVENTS_SUB already exists"
else
  gcloud pubsub subscriptions create "$EVENTS_SUB" \
    --project="$PROJECT_ID" \
    --topic="$EVENTS_TOPIC" \
    --ack-deadline=60 \
    --message-retention-duration=7d \
    --min-retry-delay=10s \
    --max-retry-delay=600s \
    --dead-letter-topic="$DLQ_TOPIC" \
    --max-delivery-attempts="$MAX_DELIVERY_ATTEMPTS"
  echo "created subscription $EVENTS_SUB"
fi

echo "==> Creating DLQ subscription"
if gcloud pubsub subscriptions describe "$DLQ_SUB" --project="$PROJECT_ID" >/dev/null 2>&1; then
  echo "subscription $DLQ_SUB already exists"
else
  gcloud pubsub subscriptions create "$DLQ_SUB" \
    --project="$PROJECT_ID" \
    --topic="$DLQ_TOPIC" \
    --message-retention-duration=7d
  echo "created subscription $DLQ_SUB"
fi

echo "==> Granting Pub/Sub service agent permission to publish to DLQ"
PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"
PUBSUB_SA="service-${PROJECT_NUMBER}@gcp-sa-pubsub.iam.gserviceaccount.com"
gcloud pubsub topics add-iam-policy-binding "$DLQ_TOPIC" \
  --project="$PROJECT_ID" \
  --member="serviceAccount:${PUBSUB_SA}" \
  --role="roles/pubsub.publisher" >/dev/null
gcloud pubsub subscriptions add-iam-policy-binding "$EVENTS_SUB" \
  --project="$PROJECT_ID" \
  --member="serviceAccount:${PUBSUB_SA}" \
  --role="roles/pubsub.subscriber" >/dev/null

echo "==> Pub/Sub deployment complete"
