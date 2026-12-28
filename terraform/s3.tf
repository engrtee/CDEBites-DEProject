# =============================================================================
# RAW DATA LAKE BUCKET: extractors write Parquet here; Redshift COPY reads here.
# =============================================================================


data "aws_caller_identity" "current" {}

resource "aws_s3_bucket" "raw" {
  bucket = "${var.project}-raw-${data.aws_caller_identity.current.account_id}"

  # DECISION: force_destroy = true so `terraform destroy` can remove the bucket
  # even when it holds data (easy teardown to control cost on a project).
  # In production this would be false: raw data is the source of truth.
  force_destroy = true
}

# Versioning protects against accidental overwrites/deletes of raw files.
resource "aws_s3_bucket_versioning" "raw" {
  bucket = aws_s3_bucket.raw.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "raw" {
  bucket = aws_s3_bucket.raw.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "raw" {
  bucket                  = aws_s3_bucket.raw.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
