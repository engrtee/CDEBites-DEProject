# =============================================================================
# IAM: the two identities Terraform creates (from docs/iam_matrix.md).
#   1. Pipeline IAM USER  - used by the extractors/loader on your laptop & Docker.
#   2. Redshift IAM ROLE  - assumed by the Redshift service to run COPY from S3.
# The CDE user (source access) is NOT here: it lives in CDE's account.
# =============================================================================

# ---------------------------------------------------------------------------
# 1. PIPELINE USER
# A USER (not a role) because the code runs on a laptop / in Docker, where
# there's nothing to assume a role from. Future improvement: if deployed on AWS
# compute, replace with a role (no long-lived keys).
# NOTE: the access key is created in the console AFTER apply, not here,
# so the secret never ends up in the Terraform state file.
# ---------------------------------------------------------------------------
resource "aws_iam_user" "pipeline" {
  name = "${var.project}-pipeline"
}

data "aws_iam_policy_document" "pipeline" {
  # List the raw bucket (needed for incremental logic: "what's already loaded?")
  statement {
    sid       = "ListRawBucket"
    actions   = ["s3:ListBucket", "s3:GetBucketLocation"]
    resources = [aws_s3_bucket.raw.arn]
  }

  # Read/write/delete objects inside the raw bucket ONLY.
  # Delete is needed so a rerun can overwrite a partition (idempotency).
  statement {
    sid       = "ReadWriteRawObjects"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["${aws_s3_bucket.raw.arn}/*"]
  }

  # Read the Redshift admin password that Redshift stores in Secrets Manager,
  # so the loader/dbt can fetch it at runtime instead of hard-coding it.
  statement {
    sid       = "ReadRedshiftSecret"
    actions   = ["secretsmanager:GetSecretValue", "secretsmanager:DescribeSecret"]
    resources = [aws_redshiftserverless_namespace.this.admin_password_secret_arn]
  }
}

resource "aws_iam_policy" "pipeline" {
  name   = "${var.project}-pipeline-policy"
  policy = data.aws_iam_policy_document.pipeline.json
}

resource "aws_iam_user_policy_attachment" "pipeline" {
  user       = aws_iam_user.pipeline.name
  policy_arn = aws_iam_policy.pipeline.arn
}

# ---------------------------------------------------------------------------
# 2. REDSHIFT ROLE
# Two parts:
#   - TRUST policy: WHO may assume the role -> the Redshift service.
#   - PERMISSIONS policy: WHAT the role may do -> read the raw bucket.
# ---------------------------------------------------------------------------
data "aws_iam_policy_document" "redshift_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type = "Service"
      identifiers = [
        "redshift.amazonaws.com",
        "redshift-serverless.amazonaws.com",
      ]
    }
  }
}

resource "aws_iam_role" "redshift" {
  name               = "${var.project}-redshift-s3-read"
  assume_role_policy = data.aws_iam_policy_document.redshift_trust.json
}

data "aws_iam_policy_document" "redshift_s3_read" {
  statement {
    sid       = "ListRawBucket"
    actions   = ["s3:ListBucket", "s3:GetBucketLocation"]
    resources = [aws_s3_bucket.raw.arn]
  }
  statement {
    sid       = "ReadRawObjects"
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.raw.arn}/*"]
  }
}

resource "aws_iam_role_policy" "redshift_s3_read" {
  name   = "${var.project}-redshift-s3-read"
  role   = aws_iam_role.redshift.id
  policy = data.aws_iam_policy_document.redshift_s3_read.json
}
