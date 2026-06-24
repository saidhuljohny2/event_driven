# Testing Strategy

A per-phase testing approach covering unit, integration, data-quality, and end-to-end tests.

## Test Pyramid

```mermaid
flowchart TB
    E2E["E2E / smoke (few)"] --> INT["Integration (some)"]
    INT --> DQ["Data Quality (many)"]
    DQ --> UNIT["Unit (most)"]
```

## Phase 2 — Infrastructure
- `terraform validate` + `terraform plan` in CI (no drift, no surprises).
- `tflint` / `checkov` for security posture.
- Post-apply smoke: assert buckets/topics/datasets exist via `gcloud`.

## Phase 3 — Streaming Pipeline
- **Unit**: `dataflow/tests/test_transforms.py` exercises ParseEvent, Validate, Dedup, Route DoFns with the Beam `TestPipeline` and `assert_that`.
- **Schema**: validate sample payloads in `schemas/samples/` against JSON Schemas in `schemas/events/`.
- **Integration**: publish sample events to a test topic, run pipeline with `DirectRunner`, assert rows land in a temp BQ dataset and DLQ gets malformed messages.

```bash
cd dataflow && pip install -r requirements.txt -r requirements-dev.txt
pytest tests/ -v
python -m pytest tests/test_schema_validation.py
```

## Phase 4 — Bronze Layer
- DDL applies cleanly to an ephemeral dataset.
- Partition/cluster config asserted via `bq show --format=prettyjson`.
- Row-count + not-null checks after first load.

## Phase 5 — Silver Layer (PySpark)
- **Unit**: `dataproc/tests/test_silver_transforms.py` runs transforms on a local `SparkSession` with small DataFrames.
- **DQ**: assert dedup removes duplicate `event_id`, audit columns populated, invalid rows quarantined.

```bash
cd dataproc && pip install -r requirements.txt
pytest tests/ -v
```

## Phase 6 — Gold Layer
- Reconciliation: SUM(revenue) in gold == SUM in silver for the same date.
- Snapshot tests on aggregate outputs for a fixed seed dataset.

## Phase 7 — Cloud Functions
- **Unit**: invoke `handle_event` with synthetic CloudEvents; assert alert publish calls are made for each scenario and suppressed otherwise.

```bash
cd cloud_functions/ride_alerts && pip install -r requirements.txt
pytest tests/ -v
```

## Phase 8 — Composer
- `python -c "import ast; ast.parse(open('composer/dags/ride_analytics_batch_dag.py').read())"` for syntax.
- DAG import test: `pytest composer/tests/test_dag_integrity.py` (no import errors, no cycles, tasks wired).

## Phase 9 — CI/CD
- Lint the Cloud Build YAML; dry-run with `gcloud builds submit --no-source` style validation.

## Phase 10 — Monitoring
- Validate alert policy + dashboard JSON parse and required fields present.

## End-to-End Smoke
1. `data_generator/generate_events.py` emits a synthetic ride lifecycle.
2. Verify RAW objects in GCS, Bronze rows in BQ within N seconds.
3. Trigger Composer DAG; verify Silver + Gold populated.
4. Force an anomaly (stationary driver) and verify Cloud Function alert fires.
