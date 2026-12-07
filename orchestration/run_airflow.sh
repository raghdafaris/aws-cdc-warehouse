#!/usr/bin/env bash
# Starts Airflow (web UI on http://localhost:8080) with this project's DAGs.
# Redshift credentials come from orchestration/.env (written by scripts/write_env.ps1, git-ignored).
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${PROJECT_DIR}/orchestration/.env"
[[ -f "${ENV_FILE}" ]] || { echo "Missing ${ENV_FILE}. Run scripts/write_env.ps1 in PowerShell first."; exit 1; }

set -a
# shellcheck disable=SC1090
source <(tr -d '\r' < "${ENV_FILE}")
set +a

export FIELDOPS_PROJECT_DIR="${PROJECT_DIR}"
export AIRFLOW_HOME="${HOME}/airflow"
export AIRFLOW__CORE__DAGS_FOLDER="${PROJECT_DIR}/orchestration/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES="False"

# standalone starts its parts (api-server, scheduler, ...) as separate `airflow`
# processes, so the venv's bin folder must be on PATH.
export PATH="${HOME}/airflow-venv/bin:${PATH}"

exec airflow standalone
