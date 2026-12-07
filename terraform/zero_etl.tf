# Ingestion: RDS for PostgreSQL -> Redshift zero-ETL integration.
# AWS runs the full load and the ongoing change capture (CDC) as a managed
# service: no replication servers, no S3 staging, no network rules to open.
#
# Why zero-ETL instead of AWS DMS: on this account type DMS needs "advanced
# features", which removes the spend limit permanently. Zero-ETL delivers the
# same full load + CDC pattern while keeping the account capped.

data "aws_caller_identity" "current" {}

# The warehouse must explicitly allow this database to send it data,
# and allow this account to create the integration.
resource "aws_redshift_resource_policy" "allow_source" {
  count        = local.wh
  resource_arn = aws_redshiftserverless_namespace.main[0].arn

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect    = "Allow"
        Principal = { Service = "redshift.amazonaws.com" }
        Action    = "redshift:AuthorizeInboundIntegration"
        Condition = { StringEquals = { "aws:SourceArn" = aws_db_instance.source.arn } }
      },
      {
        Effect    = "Allow"
        Principal = { AWS = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:root" }
        Action    = "redshift:CreateInboundIntegration"
      }
    ]
  })
}

resource "aws_rds_integration" "source_to_redshift" {
  count            = local.wh
  integration_name = "${var.project}-zero-etl"
  source_arn       = aws_db_instance.source.arn
  target_arn       = aws_redshiftserverless_namespace.main[0].arn

  # Replicate only the ops schema of the fieldops database.
  data_filter = "include: fieldops.ops.*"

  depends_on = [
    aws_redshift_resource_policy.allow_source,
    aws_redshiftserverless_workgroup.main,
  ]
}
