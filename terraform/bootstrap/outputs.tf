# Copy this value into terraform/backend.hcl (bucket = "...") after apply.
output "state_bucket_name" {
  description = "Name of the S3 bucket that holds the main Terraform state."
  value       = aws_s3_bucket.tf-state.bucket
}
