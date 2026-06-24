# Remote state backend.
#
# Bootstrap once (cannot use variables here, so use a literal bucket name):
#   gsutil mb -l US gs://<PROJECT_ID>-tfstate
#   gsutil versioning set on gs://<PROJECT_ID>-tfstate
#
# Then initialize with a partial backend config:
#   terraform init -backend-config="bucket=<PROJECT_ID>-tfstate"
terraform {
  backend "gcs" {
    # bucket = "<PROJECT_ID>-tfstate"   # supplied via -backend-config
    prefix = "ride-platform/state"
  }
}
