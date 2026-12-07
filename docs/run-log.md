# Run log (6 Dec 2026)

Console output from the live run, copied from the terminal. The AWS account ID is replaced with
`<account-id>`; passwords were never printed (Terraform marks them sensitive).

## Phase 1: network and source database

```text
Apply complete! Resources: 20 added, 0 changed, 0 destroyed.

Outputs:
source_db_host = "fieldops-cdc-source.<id>.us-east-2.rds.amazonaws.com"
source_db_name = "fieldops"
source_db_password = <sensitive>
source_db_port = 5432
source_db_user = "fieldops_admin"
```

```text
$ terraform plan
No changes. Your infrastructure matches the configuration.
```

Seed (`python simulate.py counts`) and CDC readiness:

```text
customers        3,000
technicians         40
jobs            20,000
invoices        18,533
payments        17,317

('logical',)                 # wal_level
```

## Zero-ETL prerequisites

```text
Apply complete! Resources: 0 added, 2 changed, 5 destroyed.    # parameters + backups; removed unused DMS pieces

"DBInstanceStatus": "rebooting"
"BackupRetentionPeriod": 1
"ParameterApplyStatus": "in-sync"

('20',) ('on',)              # max_replication_slots, rds.replica_identity_full after reboot
```

## Phase 2: Redshift Serverless and the zero-ETL integration

```text
Plan: 7 to add, 0 to change, 0 to destroy.
Apply complete! Resources: 7 added, 0 changed, 0 destroyed.

redshift_host = "fieldops-cdc-wg.<account-id>.us-east-2.redshift-serverless.amazonaws.com"
redshift_user = "warehouse_admin"
zero_etl_integration_arn = "arn:aws:rds:us-east-2:<account-id>:integration:<id>"
```

Integration state after `CREATE DATABASE ... FROM INTEGRATION` (`python warehouse/zero_etl_check.py status`):

```text
state=CdcRefreshState  tables replicated=5  failed=0
  ops.customers     Synced
  ops.invoices      Synced
  ops.jobs          Synced
  ops.payments      Synced
  ops.technicians   Synced
```

## CDC test

```text
$ python simulate.py changes --minutes 5
Events applied: {
  "book_job": 100, "cancel_job": 10, "complete_job": 83, "customer_moves": 17,
  "delete_draft": 16, "new_customer": 37, "pay_invoice": 76, "rate_change": 4,
  "send_invoice": 52, "start_job": 62
}

$ python warehouse/zero_etl_check.py compare
table         postgres  redshift  match
customers        3,037     3,037  yes
technicians         40        40  yes
jobs            20,100    20,100  yes
invoices        18,579    18,579  yes
payments        17,393    17,393  yes
All tables match.
```

## dbt

```text
Found 13 models, 1 snapshot, 41 data tests, 5 sources
Finished running 1 incremental model, 1 snapshot, 6 table models, 41 data tests, 6 view models in 0 hours 2 minutes and 42.24 seconds (162.24s).
Completed successfully
Done. PASS=55 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=55
```

## Airflow

All three tasks of `fieldops_pipeline` succeeded: see [airflow_graph.png](airflow_graph.png).

## Teardown

```text
$ terraform destroy
Plan: 0 to add, 0 to change, 22 to destroy.
aws_rds_integration.source_to_redshift[0]: Destruction complete after 6m8s
aws_redshiftserverless_workgroup.main[0]: Destruction complete after 14s
aws_redshiftserverless_namespace.main[0]: Destruction complete after 54s
aws_db_instance.source: Destruction complete after 2m42s
Error: deleting EC2 Internet Gateway: DependencyViolation: Network vpc-... has some mapped public address(es).

$ terraform destroy          # a few minutes later, once Redshift's public addresses were released
Plan: 0 to add, 0 to change, 2 to destroy.
Destroy complete! Resources: 2 destroyed.
```

Lesson: after deleting a publicly accessible Redshift Serverless workgroup, AWS takes a few minutes to
release its public addresses; detaching the internet gateway fails until then. Re-running `destroy` finishes it.
