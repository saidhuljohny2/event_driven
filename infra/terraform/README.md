# Terraform — Infrastructure as Code

Reusable Terraform modules that provision the platform's GCP resources.

## Modules

| Module             | Provisions                                                        |
|--------------------|-------------------------------------------------------------------|
| `service_accounts` | Least-privilege SAs for Dataflow, Dataproc, Functions, Composer   |
| `storage`          | RAW/lake/code/staging/temp buckets w/ lifecycle + versioning      |
| `pubsub`           | `ride-events-topic`, `ride-events-sub`, DLQ, `ride-alerts-topic`  |
| `bigquery`         | `ride_bronze`, `ride_silver`, `ride_gold` datasets + IAM          |
| `dataproc`         | Serverless batch runtime config + optional history server         |
| `cloud_functions`  | Gen2 alerts function (Pub/Sub triggered)                          |
| `composer`         | Cloud Composer 2 environment (optional)                           |

## Usage

```bash
# Bootstrap remote state (one-time)
gsutil mb -l US gs://${PROJECT_ID}-tfstate
gsutil versioning set on gs://${PROJECT_ID}-tfstate

terraform init -backend-config="bucket=${PROJECT_ID}-tfstate"

# Plan/apply against an environment
terraform plan  -var="project_id=${PROJECT_ID}" -var-file=environments/dev.tfvars
terraform apply -var="project_id=${PROJECT_ID}" -var-file=environments/dev.tfvars
```

## Notes

- `create_composer=false` by default (slow/expensive). Set true for prod.
- Cloud Functions deploy is gated by `deploy_function` (needs the source zip uploaded
  to the code bucket first); CI/CD typically deploys the function via `gcloud`.
- Table DDL is intentionally NOT in Terraform — see `sql/` so analysts can iterate
  on schemas without infra applies.

## Testing

```bash
terraform fmt -check -recursive
terraform validate
tflint
checkov -d .
```
