# =============================================================================
# MAIN CONFIG: everything the platform needs in YOUR AWS account.
# State is stored remotely in the bucket created by terraform/bootstrap.
# =============================================================================

terraform {
  required_version = ">= 1.11"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }

  # Remote state in S3 (values come from backend.hcl)
  backend "s3" {}
}