# =============================================================================
# NETWORKING
# DECISION: use the account's DEFAULT VPC (already exists, has an internet
# gateway and one public subnet per Availability Zone) to save time.
# We READ it with data sources (create nothing) and CREATE only the security
# group. Future improvement: a dedicated VPC with private subnets + a bastion.
# =============================================================================

data "aws_vpc" "default" {
  default = true
}

# All subnets in the default VPC (eu-central-1 has 3, one per AZ).
# Redshift Serverless needs subnets spanning multiple AZs.
data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
}

resource "aws_security_group" "redshift" {
  name        = "${var.project}-redshift-sg"
  description = "Allow Redshift (5439) only from my IP"
  vpc_id      = data.aws_vpc.default.id
}

# Inbound: ONLY your IP, ONLY the Redshift port.
resource "aws_vpc_security_group_ingress_rule" "redshift_from_me" {
  security_group_id = aws_security_group.redshift.id
  description       = "Redshift from my IP"
  cidr_ipv4         = "102.88.107.66/32"
  from_port         = 5439
  to_port           = 5439
  ip_protocol       = "tcp"
}

# Outbound: allow all (Redshift needs to reach S3 for COPY).
resource "aws_vpc_security_group_egress_rule" "all_out" {
  security_group_id = aws_security_group.redshift.id
  description       = "All outbound"
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}
