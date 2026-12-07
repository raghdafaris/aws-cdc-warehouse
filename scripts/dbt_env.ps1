# Sets the Redshift connection for dbt from Terraform outputs (current window only).
# Usage, from the repo root:   . .\scripts\dbt_env.ps1
$out = terraform -chdir=terraform output -json | ConvertFrom-Json
$env:REDSHIFT_HOST     = $out.redshift_host.value
$env:REDSHIFT_USER     = $out.redshift_user.value
$env:REDSHIFT_PASSWORD = $out.redshift_password.value
$env:DBT_PROFILES_DIR  = (Resolve-Path "dbt").Path
Write-Host "Redshift connection set for dbt: $($env:REDSHIFT_HOST)"
