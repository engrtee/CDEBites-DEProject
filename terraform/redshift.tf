# =============================================================================
# REDSHIFT SERVERLESS
#   namespace = the database side (databases, users, the attached IAM role)
#   workgroup = the compute side (capacity, network, security group)
# DECISION: Serverless over a provisioned cluster: you pay only while queries
# run, smallest size is 8 RPU, and new accounts get a free-trial credit.
# =============================================================================

resource "aws_redshiftserverless_namespace" "this" {
  namespace_name = "${var.project}-ns"
  db_name        = var.redshift_db_name
  admin_username = var.redshift_admin_username

  # Redshift generates the admin password and stores it in Secrets Manager.
  # The password never appears in code, .tfvars or the state file.
  manage_admin_password = true

  # Attach the S3-read role so COPY can use it.
  iam_roles            = [aws_iam_role.redshift.arn]
  default_iam_role_arn = aws_iam_role.redshift.arn
}

resource "aws_redshiftserverless_workgroup" "this" {
  namespace_name = aws_redshiftserverless_namespace.this.namespace_name
  workgroup_name = "${var.project}-wg"
  base_capacity  = var.redshift_base_rpu

  # DECISION: publicly accessible so your laptop and local Docker/Airflow can
  # connect. Protected by the security group, which only allows YOUR IP.
  publicly_accessible = true
  subnet_ids          = data.aws_subnets.default.ids
  security_group_ids  = [aws_security_group.redshift.id]
}
