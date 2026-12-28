variable "aws_profile" {
  description = "Named AWS CLI profile for YOUR own AWS account."
  type        = string
}

variable "aws_region" {
  description = "AWS region. Frankfurt, same as the CDE source (faster, cheaper transfers)."
  type        = string
  default     = "eu-central-1"
}

variable "project" {
  description = "Short project name, used as a prefix in resource names."
  type        = string
  default     = "cdebite"
}

variable "my_ip_cidr" {
  description = "Your public IP as a /32 (e.g. 102.89.10.20/32). Only this IP can reach Redshift."
  type        = string
}

variable "redshift_base_rpu" {
  description = "Redshift Serverless base capacity. 8 is the smallest (cheapest)."
  type        = number
  default     = 8
}

variable "redshift_db_name" {
  description = "Name of the first database created in Redshift."
  type        = string
  default     = "cdebite"
}

variable "redshift_admin_username" {
  description = "Redshift admin username. The password is generated and stored in Secrets Manager."
  type        = string
  default     = "cdebite_admin"
}
