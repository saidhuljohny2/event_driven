# CI/CD — Cloud Build

Two pipelines:

| File                  | Trigger          | Purpose                                              |
|-----------------------|------------------|------------------------------------------------------|
| `cloudbuild-ci.yaml`  | Pull request     | Unit tests, syntax/JSON checks, `terraform validate` |
| `cloudbuild.yaml`     | Merge to `main`  | Test + stage code + deploy Dataflow/Functions/DAGs + apply BQ DDL |

## Set up triggers

```bash
# PR validation
gcloud builds triggers create github \
  --name=ride-ci \
  --repo-name=event_driven --repo-owner=<org> \
  --pull-request-pattern='.*' \
  --build-config=cicd/cloudbuild-ci.yaml

# Deploy on merge to main
gcloud builds triggers create github \
  --name=ride-deploy \
  --repo-name=event_driven --repo-owner=<org> \
  --branch-pattern='^main$' \
  --build-config=cicd/cloudbuild.yaml \
  --substitutions=_PROJECT_ID=$PROJECT_ID,_REGION=$REGION,_CODE_BUCKET=${PROJECT_ID}-code
```

## Run ad-hoc

```bash
gcloud builds submit --config=cicd/cloudbuild.yaml \
  --substitutions=_PROJECT_ID=$PROJECT_ID,_REGION=$REGION
```

## Cloud Build service account permissions

Grant the Cloud Build SA: `roles/dataflow.developer`, `roles/cloudfunctions.developer`,
`roles/composer.user`, `roles/bigquery.dataEditor`, `roles/bigquery.jobUser`,
`roles/storage.objectAdmin`, and `roles/iam.serviceAccountUser` on the component SAs.
