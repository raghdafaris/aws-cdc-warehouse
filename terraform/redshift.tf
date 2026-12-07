# Warehouse: Redshift Serverless at the smallest base capacity.
# Serverless bills compute only while queries run. max_capacity caps scaling.

resource "random_password" "redshift" {
  count       = local.wh
  length      = 24
  special     = false
  min_upper   = 2
  min_lower   = 2
  min_numeric = 2
}

locals {
  wh                  = var.enable_warehouse ? 1 : 0
  redshift_admin_user = "warehouse_admin"
}

resource "aws_security_group" "redshift" {
  count       = local.wh
  name        = "${var.project}-redshift"
  description = "Redshift Serverless workgroup"
  vpc_id      = aws_vpc.main.id
  tags        = { Name = "${var.project}-redshift" }
}

resource "aws_vpc_security_group_ingress_rule" "redshift_from_my_ip" {
  count             = local.wh
  security_group_id = aws_security_group.redshift[0].id
  description       = "Redshift from your laptop (dbt, checks)"
  cidr_ipv4         = var.my_ip_cidr
  ip_protocol       = "tcp"
  from_port         = 5439
  to_port           = 5439
}

resource "aws_redshiftserverless_namespace" "main" {
  count               = local.wh
  namespace_name      = "${var.project}-ns"
  db_name             = "warehouse"
  admin_username      = local.redshift_admin_user
  admin_user_password = random_password.redshift[0].result
}

resource "aws_redshiftserverless_workgroup" "main" {
  count               = local.wh
  workgroup_name      = "${var.project}-wg"
  namespace_name      = aws_redshiftserverless_namespace.main[0].namespace_name
  base_capacity       = var.redshift_base_rpu
  max_capacity        = 8
  publicly_accessible = true
  subnet_ids          = aws_subnet.public[*].id
  security_group_ids  = [aws_security_group.redshift[0].id]

  # Zero-ETL needs case-sensitive identifiers on the target.
  config_parameter {
    parameter_key   = "enable_case_sensitive_identifier"
    parameter_value = "true"
  }
}
