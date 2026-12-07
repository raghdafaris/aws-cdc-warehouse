# Runbook

Windows PowerShell for Terraform, the simulator, dbt and the dashboard; WSL Ubuntu for Airflow.
Run commands from the repo root unless a step says otherwise.

## 0. Prerequisites
- AWS CLI configured for an IAM user that can create the resources (`aws sts get-caller-identity`).
- Terraform ≥ 1.9, Python 3.10+.
- Cost controls first: a zero-spend budget, and on the Paid plan a spend limit.
- `$env:AWS_PAGER = ""` so CLI output doesn't wait for a key press.

## 1. Phase 1: network and source database (Free plan works)
```powershell
cd terraform
$ip = (Invoke-RestMethod https://checkip.amazonaws.com).Trim()
"my_ip_cidr = `"$ip/32`"" | Out-File -Encoding ascii terraform.tfvars
terraform init
terraform apply
cd ..\source_db
pip install -r requirements.txt
python simulate.py init
python simulate.py seed
```

## 2. Apply the zero-ETL parameters
The parameter group applies on reboot. Reboot once before creating the integration:
```powershell
aws rds reboot-db-instance --db-instance-identifier fieldops-cdc-source
aws rds wait db-instance-available --db-instance-identifier fieldops-cdc-source
```

## 3. Phase 2: Redshift Serverless and the integration (Paid plan)
```powershell
cd terraform
Add-Content terraform.tfvars "`nenable_warehouse = true"
terraform apply
aws rds describe-integrations --query "Integrations[0].Status"   # wait for "active"
cd ..\warehouse
pip install -r requirements.txt
python zero_etl_check.py create-db
python zero_etl_check.py status      # until every table is Synced
python zero_etl_check.py compare     # "All tables match."
```
CDC test: in a second window `python source_db\simulate.py changes --minutes 5`, then `compare` again.

## 4. dbt
```powershell
Set-ExecutionPolicy -Scope Process Bypass
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dbt.txt
. .\scripts\dbt_env.ps1
cd dbt
dbt deps
dbt build
```

## 5. Airflow (WSL Ubuntu)
```powershell
.\scripts\write_env.ps1      # writes orchestration\.env (git-ignored)
wsl
```
```bash
cd '/mnt/c/<path to repo>'
sudo apt install -y python3-venv python3-pip
bash orchestration/setup_wsl.sh
bash orchestration/run_airflow.sh      # UI: http://localhost:8080, user admin
# password: cat ~/airflow/simple_auth_manager_passwords.json.generated
```
Unpause `fieldops_pipeline` and trigger it. **Stop Airflow (Ctrl+C) when done**: the hourly schedule
wakes Redshift every hour.

## 6. Dashboard
```powershell
pip install matplotlib
python warehouse\dashboard.py         # writes docs\dashboard.png
```

## 7. Teardown
1. Stop Airflow and any simulator.
2. `cd terraform; terraform destroy` and check the plan lists every resource.
3. Delete the IAM user's access key (IAM → Users → terraform-portfolio → Security credentials).
4. Next day: check Billing for any remaining charges.

## Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| `UnauthorizedOperation ... DescribeAvailabilityZones` | IAM user has no policy | Attach a policy to the user |
| Redshift / DMS calls rejected | Free plan: Redshift is Paid-plan only; DMS needs advanced features | Upgrade to Paid; use zero-ETL instead of DMS |
| Integration won't create | Parameters not applied, or backups off | Reboot after the parameter change; `backup_retention_period >= 1` |
| One table shows 0 rows right after `create-db` | Tables load one by one | Run `status` until all are Synced |
| `date_diff(... timestamp with time zone ...) does not exist` | Redshift DATEDIFF rejects TIMESTAMPTZ | Cast to TIMESTAMP first |
| Airflow parts fail with `No such file or directory: 'airflow'` | venv not on PATH for standalone's subprocesses | `run_airflow.sh` exports the venv `bin` on PATH |
| `-- More --` and the next command never runs | AWS CLI pager | `$env:AWS_PAGER = ""` |
| `SignatureDoesNotMatch: Signature not yet current` | PC clock more than 15 minutes off | Windows: Set time automatically → Sync now |
| `destroy` fails on the internet gateway: `mapped public address(es)` | Redshift's public addresses are still being released | Wait a few minutes and run `terraform destroy` again |
