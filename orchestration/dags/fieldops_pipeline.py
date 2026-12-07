"""Hourly warehouse run: check CDC replication -> check source freshness -> dbt build.

Runs in Airflow (WSL Ubuntu). dbt has its own virtual environment (~/dbt-venv) so
its dependencies never conflict with Airflow's.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG, task

PROJECT_DIR = os.environ["FIELDOPS_PROJECT_DIR"]
DBT_DIR = f"{PROJECT_DIR}/dbt"
DBT_BIN = os.path.expanduser("~/dbt-venv/bin/dbt")


def dbt(args: str) -> str:
    return f'cd "{DBT_DIR}" && "{DBT_BIN}" {args} --profiles-dir "{DBT_DIR}"'


with DAG(
    dag_id="fieldops_pipeline",
    description="Zero-ETL replication check, source freshness, dbt build (models, snapshot, tests)",
    schedule="0 * * * *",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    max_active_runs=1,
    default_args={"owner": "data-eng", "retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["fieldops", "dbt", "redshift", "zero-etl"],
) as dag:

    @task
    def check_replication() -> str:
        """Fail fast if the zero-ETL integration is not replicating or any table failed."""
        import redshift_connector

        conn = redshift_connector.connect(
            host=os.environ["REDSHIFT_HOST"], port=5439, database="warehouse",
            user=os.environ["REDSHIFT_USER"], password=os.environ["REDSHIFT_PASSWORD"], ssl=True,
        )
        try:
            cur = conn.cursor()
            cur.execute("SELECT trim(state), total_tables_failed FROM svv_integration "
                        "WHERE trim(target_database) = 'fieldops_cdc'")
            row = cur.fetchone()
        finally:
            conn.close()
        if row is None:
            raise RuntimeError("No zero-ETL integration found for database fieldops_cdc")
        state, failed = row
        if failed:
            raise RuntimeError(f"{failed} replicated table(s) failed (state={state})")
        if state not in ("CdcRefreshState", "Active"):
            raise RuntimeError(f"Integration not replicating: state={state}")
        return state

    source_freshness = BashOperator(task_id="source_freshness", bash_command=dbt("source freshness"))
    dbt_build = BashOperator(task_id="dbt_build", bash_command=dbt("build"))

    check_replication() >> source_freshness >> dbt_build
