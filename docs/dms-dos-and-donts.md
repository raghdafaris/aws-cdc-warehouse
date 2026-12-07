# AWS DMS: do's and don'ts for full load + CDC

General lessons for moving a relational database into a warehouse with AWS DMS. This project ended up
using zero-ETL (see [why-zero-etl.md](why-zero-etl.md)); these notes are for when DMS is the right tool.

## Before you start
- **Do audit the source for CDC readiness first.** List tables without primary keys, unsupported data
  types and features (for SQL Server: column sets, sparse columns, certain LOB types). Fix or exclude them
  before the first task, not after it fails.
- **Do give every table a primary key** (or a unique index DMS can use). Without one, updates and deletes
  can't be applied reliably and batch apply is slower or unavailable.
- **Do turn on the source's change capture correctly.** SQL Server: MS-CDC or MS-Replication plus
  appropriate retention; PostgreSQL: logical replication and a replication slot; MySQL: binary logging in
  row format with enough retention.
- **Do size retention for outages.** If the source deletes change history (CDC retention, binlogs, WAL)
  before DMS reads it, the task can't resume and you need a new full load.
- **Don't run DMS with an admin account you also use for people.** Create a dedicated user with only the
  permissions DMS needs on source and target.

## Task design
- **Do choose full load + CDC on purpose.** Full load first, cached changes applied, then ongoing
  replication. Know which tables need history and which can be reloaded.
- **Do split very large tables.** Use parallel load (ranges/partitions) for the biggest tables and keep
  small tables in their own task so one slow table doesn't hold everything back.
- **Do set LOB handling deliberately.** Limited LOB mode with a realistic max size is much faster; full LOB
  mode is slow. Check the real maximum size of LOB columns before choosing.
- **Do enable batch apply for warehouse targets** like Redshift; row-by-row apply can't keep up.
- **Do keep table mappings in code** (JSON in version control or Terraform), including schema renames
  into a raw/landing schema that downstream models never write to.
- **Don't let DMS create your final tables.** Land raw data, then model it (dbt or SQL). DMS-created types
  and defaults are rarely what the warehouse needs.

## Operations
- **Do monitor with CloudWatch:** CDC latency (source and target), throughput, errors, and replication
  instance CPU, memory and free storage. Alert on latency, not just failures.
- **Do enable task logging** and keep the IAM roles DMS expects (`dms-vpc-role`,
  `dms-cloudwatch-logs-role`, and for Redshift `dms-access-for-endpoint`) in infrastructure code; DMS looks
  them up by exact name.
- **Do validate.** Use DMS data validation or your own row-count and checksum comparisons per table after
  the full load and periodically during CDC.
- **Do watch replication instance storage.** Cached changes and logs fill it during long full loads.
- **Don't assume a task restart is free.** Know which restarts resume from a checkpoint and which reload
  everything.

## Cost
- **Do stop or delete replication instances you aren't using**; they bill by the hour.
- **Do put DMS in private subnets** and reach S3 through a gateway endpoint instead of a NAT gateway.
- **Don't oversize the instance for the steady state** because the full load needed more; resize after
  the initial load.
