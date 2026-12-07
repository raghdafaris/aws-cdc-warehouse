output "vpc_id" {
  value = aws_vpc.main.id
}

output "source_db_host" {
  value = aws_db_instance.source.address
}

output "source_db_port" {
  value = aws_db_instance.source.port
}

output "source_db_name" {
  value = aws_db_instance.source.db_name
}

output "source_db_user" {
  value = aws_db_instance.source.username
}

output "source_db_password" {
  value     = random_password.source_db.result
  sensitive = true
}

output "redshift_host" {
  value = var.enable_warehouse ? aws_redshiftserverless_workgroup.main[0].endpoint[0].address : null
}

output "redshift_user" {
  value = var.enable_warehouse ? local.redshift_admin_user : null
}

output "redshift_password" {
  value     = var.enable_warehouse ? random_password.redshift[0].result : null
  sensitive = true
}

output "zero_etl_integration_arn" {
  value = var.enable_warehouse ? aws_rds_integration.source_to_redshift[0].arn : null
}
