# Monitoring & Observability

Cloud Monitoring dashboards, alert policies, and log-based metrics for the platform.

## Contents

```text
monitoring/
├── dashboards/
│   └── ride_platform_overview.json   # pipeline health dashboard
├── alert_policies/
│   ├── pubsub_backlog.json           # subscription backlog / oldest unacked age
│   ├── dataflow_failures.json        # streaming system lag
│   ├── pipeline_failures.json        # log-based ERROR detection (DF/Dataproc/Composer)
│   └── bigquery_load_failures.json   # failed BQ jobs
└── log_based_metrics.yaml            # DLQ count, alerts fired, Composer failures
```

## What's covered

| Concern                | Signal                                                       |
|------------------------|--------------------------------------------------------------|
| Pipeline failures      | `pipeline_failures.json` (log ERROR across components)       |
| Pub/Sub backlog        | `pubsub_backlog.json` (oldest unacked age + backlog tile)    |
| Dataflow failures      | `dataflow_failures.json` (system lag) + DLQ tile             |
| BigQuery load failures | `bigquery_load_failures.json` (num_failed jobs)              |

## Deploy

```bash
# Notification channel (email example) — capture the channel id.
CHANNEL=$(gcloud beta monitoring channels create \
  --display-name="Data On-Call" --type=email \
  --channel-labels=email_address=data-oncall@example.com --format='value(name)')

# Alert policies (attach the channel)
for f in monitoring/alert_policies/*.json; do
  gcloud alpha monitoring policies create --policy-from-file="$f" \
    --notification-channels="$CHANNEL"
done

# Dashboard
gcloud monitoring dashboards create \
  --config-from-file=monitoring/dashboards/ride_platform_overview.json
```

## SLOs (recommended)

- **Freshness**: 99% of events land in Bronze within 2 minutes of publish.
- **Availability**: streaming job system lag < 120s for 99% of 5-min windows.
- **Quality**: < 0.5% of events dead-lettered per day.
