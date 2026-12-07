#!/usr/bin/env bash
# One-time setup inside WSL Ubuntu: Airflow and dbt in separate virtual environments.
# Needs python3-venv first:  sudo apt update && sudo apt install -y python3-venv python3-pip
set -euo pipefail

PY_VERSION="$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
AIRFLOW_VERSION="3.1.0"
CONSTRAINTS="https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PY_VERSION}.txt"

echo "Python ${PY_VERSION}: installing Airflow ${AIRFLOW_VERSION} into ~/airflow-venv"
python3 -m venv ~/airflow-venv
~/airflow-venv/bin/pip install --upgrade pip
~/airflow-venv/bin/pip install "apache-airflow==${AIRFLOW_VERSION}" --constraint "${CONSTRAINTS}"
~/airflow-venv/bin/pip install redshift_connector

echo "Installing dbt into ~/dbt-venv"
python3 -m venv ~/dbt-venv
~/dbt-venv/bin/pip install --upgrade pip
~/dbt-venv/bin/pip install "dbt-core>=1.8,<2.0" "dbt-redshift>=1.8,<2.0"

echo "Done. Start Airflow with:  bash orchestration/run_airflow.sh"
