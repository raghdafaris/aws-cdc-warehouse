# Source system: the operational database of a (simulated) field-service business.
# Sized for the AWS Free plan: db.t4g.micro, single-AZ, 20 GB gp3.

resource "random_password" "source_db" {
  length  = 24
  special = false # avoids characters that break connection strings
}

resource "aws_db_subnet_group" "source" {
  name       = "${var.project}-source"
  subnet_ids = aws_subnet.public[*].id

  tags = { Name = "${var.project}-source" }
}

# Parameters required for a zero-ETL integration with Redshift (set together).
# Logical replication is what lets the integration read ongoing changes (CDC).
# All are applied at the next reboot (static ones can only be applied that way),
# so the database is rebooted once before the integration is created.
locals {
  zero_etl_parameters = {
    "rds.logical_replication"   = { value = "1", apply = "pending-reboot" }
    "rds.replica_identity_full" = { value = "1", apply = "pending-reboot" }
    "session_replication_role"  = { value = "origin", apply = "pending-reboot" }
    "wal_sender_timeout"        = { value = "0", apply = "pending-reboot" }
    "max_wal_senders"           = { value = "20", apply = "pending-reboot" }
    "max_replication_slots"     = { value = "20", apply = "pending-reboot" }
    # -1 = keep WAL until the integration has read it (AWS's recommendation:
    # a finite cap can invalidate the slot and the integration can't resume).
    # Watch FreeStorageSpace if the integration is ever stopped for long.
    "max_slot_wal_keep_size" = { value = "-1", apply = "pending-reboot" }
  }
}

resource "aws_db_parameter_group" "source" {
  name   = "${var.project}-source-pg17"
  family = "postgres17"

  dynamic "parameter" {
    for_each = local.zero_etl_parameters
    content {
      name         = parameter.key
      value        = parameter.value.value
      apply_method = parameter.value.apply
    }
  }

  tags = { Name = "${var.project}-source-pg17" }
}

resource "aws_db_instance" "source" {
  identifier     = "${var.project}-source"
  engine         = "postgres"
  engine_version = "17"
  instance_class = "db.t4g.micro"

  allocated_storage     = 20
  max_allocated_storage = 0 # no storage autoscaling
  storage_type          = "gp3"
  storage_encrypted     = true # AWS-managed key, no extra cost

  db_name  = "fieldops"
  username = "fieldops_admin"
  password = random_password.source_db.result
  port     = 5432

  db_subnet_group_name   = aws_db_subnet_group.source.name
  vpc_security_group_ids = [aws_security_group.source_db.id]
  publicly_accessible    = var.source_db_publicly_accessible
  multi_az               = false

  parameter_group_name = aws_db_parameter_group.source.name
  apply_immediately    = true

  backup_retention_period      = 1 # zero-ETL requires automated backups
  skip_final_snapshot          = true
  deletion_protection          = false
  performance_insights_enabled = false
  monitoring_interval          = 0
  auto_minor_version_upgrade   = true

  tags = { Name = "${var.project}-source" }
}
