"""Finish and verify the zero-ETL integration.

Commands
    python zero_etl_check.py create-db   create the Redshift database that receives the
                                         replicated data (one-time, after the integration
                                         status is "active")
    python zero_etl_check.py status      integration state, lag and per-table state
    python zero_etl_check.py compare     row counts: source PostgreSQL vs Redshift

Connection details come from `terraform output -json` in ../terraform.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import psycopg
import redshift_connector

TERRAFORM_DIR = Path(__file__).resolve().parent.parent / "terraform"
TARGET_DB = "fieldops_cdc"  # Redshift database created from the integration
TABLES = ["customers", "technicians", "jobs", "invoices", "payments"]


def tf_outputs() -> dict:
    raw = subprocess.run(["terraform", f"-chdir={TERRAFORM_DIR}", "output", "-json"],
                         check=True, capture_output=True, text=True).stdout
    return {k: v["value"] for k, v in json.loads(raw).items()}


def redshift(out: dict) -> redshift_connector.Connection:
    conn = redshift_connector.connect(
        host=out["redshift_host"], port=5439, database="warehouse",
        user=out["redshift_user"], password=out["redshift_password"], ssl=True, timeout=30,
    )
    conn.autocommit = True  # CREATE DATABASE can't run inside a transaction
    return conn


def source(out: dict) -> psycopg.Connection:
    return psycopg.connect(
        host=out["source_db_host"], port=out["source_db_port"], dbname=out["source_db_name"],
        user=out["source_db_user"], password=out["source_db_password"], sslmode="require",
    )


def integration_id(out: dict) -> str:
    return out["zero_etl_integration_arn"].rsplit(":", 1)[1]


def cmd_create_db(out: dict) -> None:
    with redshift(out) as conn:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM svv_redshift_databases WHERE database_name = %s", (TARGET_DB,))
        if cur.fetchone():
            print(f"Database {TARGET_DB} already exists.")
            return
        cur.execute(f"CREATE DATABASE {TARGET_DB} FROM INTEGRATION '{integration_id(out)}' DATABASE fieldops")
        print(f"Created {TARGET_DB}. The initial load starts now; run `status` to follow it.")


def cmd_status(out: dict) -> None:
    with redshift(out) as conn:
        cur = conn.cursor()
        cur.execute("SELECT state, current_lag, total_tables_replicated, total_tables_failed "
                    "FROM svv_integration WHERE integration_id = %s", (integration_id(out),))
        row = cur.fetchone()
        if not row:
            sys.exit("Integration not visible in Redshift yet. Check that its status is 'active' and run create-db.")
        state, lag, ok, failed = row
        print(f"state={str(state).strip()}  lag={lag}  tables replicated={ok}  failed={failed}")
        cur.execute("SELECT schema_name, table_name, table_state, table_last_replicated_checkpoint, reason "
                    "FROM svv_integration_table_state WHERE integration_id = %s ORDER BY table_name",
                    (integration_id(out),))
        for schema, table, tstate, checkpoint, reason in cur.fetchall():
            # Redshift system views pad text columns with spaces.
            schema, table, tstate = (str(x).strip() for x in (schema, table, tstate))
            line = f"  {schema}.{table:<12} {tstate:<10} {str(checkpoint).strip()}"
            if reason and reason.strip():
                line += f"  reason: {reason.strip()}"
            print(line)


def cmd_compare(out: dict) -> None:
    with source(out) as src, redshift(out) as rs:
        rcur = rs.cursor()
        print(f"{'table':<12}{'postgres':>10}{'redshift':>10}  match")
        all_ok = True
        for t in TABLES:
            s = src.execute(f"SELECT count(*) FROM ops.{t}").fetchone()[0]
            rcur.execute(f'SELECT count(*) FROM {TARGET_DB}.ops.{t}')
            r = rcur.fetchone()[0]
            ok = s == r
            all_ok &= ok
            print(f"{t:<12}{s:>10,}{r:>10,}  {'yes' if ok else 'NO'}")
        print("All tables match." if all_ok else
              "Counts differ: if the simulator is running, that is replication lag; run compare again.")


def main() -> None:
    cmds = {"create-db": cmd_create_db, "status": cmd_status, "compare": cmd_compare}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    cmds[sys.argv[1]](tf_outputs())


if __name__ == "__main__":
    main()
