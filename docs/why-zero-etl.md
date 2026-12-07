# Why zero-ETL replaced AWS DMS in this project

## Context
The plan was to rebuild a familiar pattern in public: SQL database → **AWS DMS (full load + CDC)** →
Redshift. The project had one hard rule: it must cost nothing out of pocket.

The account is a new-experience AWS account protected by a **$20 monthly spend limit** and Free Tier
credits.

## What blocked DMS
- On this account type, DMS is on the unsupported list. It becomes available only after
  **"Activate advanced AWS features"**.
- Activation **cannot be reversed**, **removes the spend limit permanently**, and turns the account into
  the management account of an AWS Organization. AWS also states that Free Tier credits expire when an
  account joins an Organization.
- That would replace a hard cost cap with "you are responsible for all costs".

## Decision
Use the **RDS for PostgreSQL → Redshift zero-ETL integration** (supported for PostgreSQL 15.7+, 16.3+,
17.1+ and Redshift Serverless). Redshift is available on the Paid plan without advanced features, so the
spend limit stays.

## Trade-offs

| | AWS DMS | Zero-ETL |
|---|---|---|
| Servers to run | Replication instance (sized, patched, billed hourly) | None (managed) |
| Network | Instance in the VPC, security groups to source and target, S3 staging for Redshift | None to open |
| Transformations in flight | Table mappings, renames, filters, some transformations | Filters only (`include: db.schema.table`); transform afterwards in dbt |
| Sources / targets | Many engines, many targets | Specific source engines → Redshift (or SageMaker lakehouse) |
| Control | Task settings (LOBs, batch apply, error handling, validation) | Few settings; AWS manages the replication |
| Setup in this project | IAM roles with fixed names, subnet group, endpoints, task JSON | 7 DB parameters + backups + reboot, Redshift case sensitivity, resource policy |

**When DMS is still the right tool:** heterogeneous sources (e.g. SQL Server or Oracle into a non-Redshift
target), in-flight mappings, targets other than Redshift, or when you need DMS validation.

## Setup steps that zero-ETL needed (and that tripped the first attempt)
1. Source parameters set together: `rds.logical_replication=1`, `rds.replica_identity_full=1`,
   `session_replication_role=origin`, `wal_sender_timeout=0`, `max_wal_senders=20`,
   `max_replication_slots=20`, `max_slot_wal_keep_size=-1`.
2. Automated backups on (`backup_retention_period >= 1`).
3. **Reboot** the database so static parameters take effect, before creating the integration.
4. Redshift: `enable_case_sensitive_identifier=true` and a **resource policy** that authorizes only this
   database (`redshift:AuthorizeInboundIntegration`, condition on `aws:SourceArn`).
5. After the integration is active: `CREATE DATABASE fieldops_cdc FROM INTEGRATION '<id>' DATABASE fieldops;`

## Risk to watch
`max_slot_wal_keep_size=-1` keeps WAL until the integration reads it (AWS's recommendation, because a
finite cap can invalidate the slot). If the integration stops for a long time, watch `FreeStorageSpace`
on the source.
