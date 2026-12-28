# These values go into your .env after apply.

output "raw_bucket_name" {
  description = "-> RAW_BUCKET_NAME in .env"
  value       = aws_s3_bucket.raw.bucket
}

output "pipeline_user_name" {
  description = "Create this user's access key in the console, then: aws configure --profile cdebite-pipeline"
  value       = aws_iam_user.pipeline.name
}

output "redshift_role_arn" {
  description = "-> used in COPY ... IAM_ROLE '<this>'"
  value       = aws_iam_role.redshift.arn
}

output "redshift_host" {
  description = "-> REDSHIFT_HOST in .env"
  value       = aws_redshiftserverless_workgroup.this.endpoint[0].address
}

output "redshift_port" {
  value = aws_redshiftserverless_workgroup.this.endpoint[0].port
}

output "redshift_database" {
  value = var.redshift_db_name
}

output "redshift_admin_secret_arn" {
  description = "-> REDSHIFT_SECRET_ARN in .env (the password lives in Secrets Manager)"
  value       = aws_redshiftserverless_namespace.this.admin_password_secret_arn
}
