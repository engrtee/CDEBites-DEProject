terraform {
  required_version = ">= 1.11" # 1.11+ is needed for native S3 state locking (use_lockfile) in the main config

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  profile = var.aws_profile # YOUR account's named profile, never the CDE one
  region  = var.aws_region

  # Every resource gets these tags automatically (cost tracking / ownership).
  default_tags {
    tags = {
      Project   = var.project
      ManagedBy = "terraform"
      Component = "bootstrap"
    }
  }
}

data "aws_caller_identity" "current" {}


resource "aws_s3_bucket" "tf-state" {
  bucket = "${var.project}-tf-state-${data.aws_caller_identity.current.account_id}"

}


# Versioning: every change to the state file is kept, so a corrupted or bad
# state can be rolled back to an earlier version.
resource "aws_s3_bucket_versioning" "tf-state" {
  bucket = aws_s3_bucket.tf-state.id
  versioning_configuration {
    status = "Enabled"
  }
}

# Encryption at rest. State files can contain sensitive values.
resource "aws_s3_bucket_server_side_encryption_configuration" "tf-state" {
  bucket = aws_s3_bucket.tf-state.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# Nobody on the internet can ever read this bucket.
resource "aws_s3_bucket_public_access_block" "tf-state" {
  bucket                  = aws_s3_bucket.tf-state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
