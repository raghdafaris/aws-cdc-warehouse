# Writes the Redshift connection used by Airflow to orchestration/.env (git-ignored).
# Usage, from the repo root:   .\scripts\write_env.ps1
$out = terraform -chdir=terraform output -json | ConvertFrom-Json
$lines = @(
    "REDSHIFT_HOST=$($out.redshift_host.value)",
    "REDSHIFT_USER=$($out.redshift_user.value)",
    "REDSHIFT_PASSWORD=$($out.redshift_password.value)"
)
$path = Join-Path (Get-Location) "orchestration\.env"
# Unix line endings, because WSL reads this file.
[IO.File]::WriteAllText($path, ($lines -join "`n") + "`n")
Write-Host "Wrote $path"
