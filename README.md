# Real-Time Ride Tracking & Analytics Platform

A production-grade, **event-driven** ride-tracking and analytics platform (Uber/Ola style) built on
**Google Cloud Platform**. It ingests ride lifecycle events in real time, processes them through a
**Medallion architecture** (RAW → BRONZE → SILVER → GOLD), and serves analytics, alerting, and ML.

---

## 1. Objective

Build an end-to-end event-driven data platform that processes the full ride lifecycle in **real-time**
and **batch** mode:

1. Ride Requests
2. Driver Assignment
3. Driver Arrival
4. Ride Start
5. GPS Tracking
6. Ride Completion
7. Payment Completion

---

## 2. Google Cloud Services

| Service                  | Role in the platform                                              |
|--------------------------|-------------------------------------------------------------------|
| **Cloud SQL**            | OLTP source-of-truth dimensions (drivers, vehicles, riders, cities) |
| **Cloud Storage (GCS)**  | RAW landing zone, data lake, code/artifact staging                |
| **Pub/Sub**              | Event ingestion backbone (`ride-events-topic`)                    |
| **Dataflow (Beam)**      | Streaming ingestion → validation → dedup → routing → Bronze       |
| **BigQuery**             | Warehouse for Bronze / Silver / Gold layers                       |
| **Dataproc Serverless**  | PySpark batch transforms (Bronze → Silver, Silver → Gold)         |
| **Cloud Functions**      | Real-time operational alerts                                      |
| **Cloud Composer**       | Airflow orchestration of batch pipelines                          |
| **Secret Manager**       | DB credentials, API keys, connection strings                      |
| **Cloud Monitoring**     | Dashboards, SLOs, alert policies                                  |
| **Cloud Logging**        | Centralized structured logs                                       |
| **Vertex AI** (optional) | Demand forecasting model                                          |

---

## 3. High-Level Architecture (Mermaid)

```mermaid
flowchart LR
    subgraph Sources
        APP["Rider / Driver Mobile Apps"]
        SQL[("Cloud SQL<br/>drivers, vehicles,<br/>riders, cities")]
    end

    subgraph Ingest["Event Ingestion"]
        PS["Pub/Sub<br/>ride-events-topic"]
        DLQ["Pub/Sub DLQ<br/>ride-events-dlq"]
    end

    subgraph Stream["Streaming (Dataflow / Beam)"]
        DF["Dataflow Streaming Job<br/>validate • dedup • route"]
    end

    subgraph Lake["Cloud Storage Data Lake"]
        RAW["RAW zone<br/>gs://.../raw"]
    end

    subgraph Warehouse["BigQuery (Medallion)"]
        BRZ[("BRONZE<br/>ride_bronze")]
        SLV[("SILVER<br/>ride_silver")]
        GLD[("GOLD<br/>ride_gold")]
    end

    subgraph Batch["Dataproc Serverless (PySpark)"]
        SP_SILVER["Silver Jobs"]
        SP_GOLD["Gold Jobs"]
    end

    subgraph Orchestrate["Cloud Composer (Airflow)"]
        DAG["ride_analytics_batch DAG"]
    end

    subgraph Serve["Serving & Ops"]
        LOOK["Looker Dashboards"]
        CF["Cloud Functions<br/>Real-time Alerts"]
        VTX["Vertex AI<br/>Demand Forecast"]
        MON["Cloud Monitoring<br/>+ Logging"]
    end

    APP -->|events| PS
    PS --> DF
    DF -->|invalid| DLQ
    DF -->|raw copy| RAW
    DF -->|bronze| BRZ
    SQL -->|batch load| BRZ

    DAG --> SP_SILVER
    SP_SILVER --> SLV
    DAG --> SP_GOLD
    SP_GOLD --> GLD
    BRZ --> SP_SILVER
    SLV --> SP_GOLD

    GLD --> LOOK
    GLD --> VTX
    PS --> CF
    SLV --> CF
    DF -.metrics.-> MON
    SP_SILVER -.metrics.-> MON
    DAG -.metrics.-> MON
```

---

## 4. Medallion Data Architecture

```mermaid
flowchart LR
    RAW["RAW<br/>(GCS JSON, immutable)"] --> BRONZE
    BRONZE["BRONZE<br/>(BigQuery, typed, append-only)"] --> SILVER
    SILVER["SILVER<br/>(cleaned, deduped, conformed)"] --> GOLD
    GOLD["GOLD<br/>(business aggregates / marts)"]
```

| Layer  | Storage              | Purpose                                                      |
|--------|----------------------|--------------------------------------------------------------|
| RAW    | GCS (JSON)           | Immutable landing copy of every event, replayable           |
| BRONZE | BigQuery             | Typed, lightly-validated event tables, partitioned by date  |
| SILVER | BigQuery             | Deduplicated, business-ruled, conformed entities + audit    |
| GOLD   | BigQuery             | Curated business marts for BI / ML                          |

---

## 5. Repository Structure

```text
event_driven/
├── README.md
├── docs/
│   ├── architecture.md
│   ├── deployment.md
│   └── testing-strategy.md
├── infra/terraform/            # Phase 2 — IaC
│   ├── main.tf
│   ├── variables.tf
│   ├── outputs.tf
│   ├── backend.tf
│   ├── environments/
│   └── modules/
│       ├── pubsub/
│       ├── bigquery/
│       ├── storage/
│       ├── service_accounts/
│       ├── composer/
│       ├── dataproc/
│       └── cloud_functions/
├── sql/
│   ├── cloud_sql/              # Phase 3 — source DDL + seed data
│   ├── bronze/                 # Phase 4 — Bronze DDL
│   ├── silver/                 # Phase 5 — Silver DDL
│   └── gold/                   # Phase 6 — Gold DDL + SQL transforms
├── schemas/                    # Phase 3 — JSON event schemas + samples
│   ├── events/
│   └── samples/
├── pubsub/                     # Phase 3 — deploy commands
├── dataflow/                   # Phase 3 — Apache Beam streaming pipeline
│   └── ride_pipeline/
├── dataproc/                   # Phases 5 & 6 — PySpark jobs
│   ├── silver/
│   ├── gold/
│   └── common/
├── cloud_functions/            # Phase 7 — real-time alerts
│   └── ride_alerts/
├── composer/                   # Phase 8 — Airflow DAGs
│   └── dags/
├── cicd/                       # Phase 9 — Cloud Build
├── monitoring/                 # Phase 10 — dashboards + alert policies
├── looker/                     # Phase 10 — dashboard specifications
├── data_generator/             # Event simulator for testing
└── scripts/                    # helper deploy scripts
```

---

## 6. Build Phases

| Phase | Area                | Location                          |
|-------|---------------------|-----------------------------------|
| 1     | Architecture        | `README.md`, `docs/`              |
| 2     | Infrastructure (IaC)| `infra/terraform/`                |
| 3     | Streaming Pipeline  | `sql/cloud_sql/`, `schemas/`, `pubsub/`, `dataflow/` |
| 4     | Bronze Layer        | `sql/bronze/`                     |
| 5     | Silver Layer        | `dataproc/silver/`, `sql/silver/` |
| 6     | Gold Layer          | `dataproc/gold/`, `sql/gold/`     |
| 7     | Alerting            | `cloud_functions/`                |
| 8     | Composer            | `composer/dags/`                  |
| 9     | CI/CD               | `cicd/`                           |
| 10    | Monitoring + BI     | `monitoring/`, `looker/`          |

See [`docs/runbook.md`](docs/runbook.md) for the **step-by-step operational runbook**
(deploy → validate → operate → incident response → teardown),
[`docs/deployment.md`](docs/deployment.md) for end-to-end deployment commands, and
[`docs/testing-strategy.md`](docs/testing-strategy.md) for the per-phase testing approach.

---

## 7. Quick Start

```bash
# 0. Prereqs: gcloud, terraform >= 1.5, python >= 3.10, a GCP project + billing
export PROJECT_ID="my-ride-platform"
export REGION="us-central1"
gcloud config set project "$PROJECT_ID"

# 1. Provision infrastructure
cd infra/terraform
terraform init && terraform apply -var="project_id=$PROJECT_ID" -var="region=$REGION"

# 2. Create source schema + seed data (Cloud SQL)
#    see sql/cloud_sql/README and scripts/

# 3. Deploy Pub/Sub (if not via Terraform)
bash pubsub/deploy_pubsub.sh

# 4. Launch the streaming Dataflow job
bash dataflow/deploy_dataflow.sh

# 5. Start emitting test events
python data_generator/generate_events.py --project "$PROJECT_ID" --rate 20

# 6. Deploy alerts, Composer DAGs, monitoring (see docs/deployment.md)
```

---

## 8. Conventions

- **Naming**: `snake_case` for datasets/tables/columns; `kebab-case` for GCP resource ids.
- **Audit columns** on Silver+: `_ingested_at`, `_processed_at`, `_source_file`, `_record_hash`, `_dq_status`.
- **Idempotency**: every event carries a unique `event_id`; pipelines dedupe on it.
- **Secrets**: never hard-coded — always via Secret Manager.
- **IaC first**: all cloud resources defined in Terraform; scripts are convenience wrappers.
