# Security groups
# The databases accept connections only from your IP. Zero-ETL replication runs
# inside AWS's managed service, so it needs no network rules.

resource "aws_security_group" "source_db" {
  name        = "${var.project}-source-db"
  description = "Source PostgreSQL database"
  vpc_id      = aws_vpc.main.id

  tags = { Name = "${var.project}-source-db" }
}

resource "aws_vpc_security_group_ingress_rule" "source_db_from_my_ip" {
  security_group_id = aws_security_group.source_db.id
  description       = "PostgreSQL from your laptop (simulator, checks)"
  cidr_ipv4         = var.my_ip_cidr
  ip_protocol       = "tcp"
  from_port         = 5432
  to_port           = 5432
}
