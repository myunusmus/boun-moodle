# Run the API locally against Cloud SQL (PowerShell)
#
#   .\scripts\run-local-cloud.ps1
#
# Needs two things running beforehand:
#   1. the Cloud SQL Auth Proxy on 127.0.0.1:5433 (see docs/DEPLOYMENT.md section 2)
#   2. a .env with MOODLE_APP_PASSWORD (generated when the policies were applied)
#
# AUTH_DEV_MODE=true is set for this process only, so Postman can use JWT login
# and the X-Dev-User-Id header both work. Never set this on Cloud Run.

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path ".env")) {
    throw "No .env in $root. It must define MOODLE_APP_PASSWORD (see docs/DEPLOYMENT.md)."
}

Get-Content ".env" | ForEach-Object {
    if ($_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
        [Environment]::SetEnvironmentVariable($matches[1], $matches[2].Trim(), "Process")
    }
}

if (-not $env:MOODLE_APP_PASSWORD) {
    throw "MOODLE_APP_PASSWORD is missing from .env"
}

$env:DATABASE_URL = "postgresql+psycopg2://moodle_app:$($env:MOODLE_APP_PASSWORD)@127.0.0.1:5433/boun_moodle"
$env:AUTH_DEV_MODE = "true"

$client = New-Object System.Net.Sockets.TcpClient
try {
    $client.Connect("127.0.0.1", 5433)
    $client.Close()
} catch {
    Write-Warning "Nothing is listening on 127.0.0.1:5433 - is the Cloud SQL Auth Proxy running?"
}

Write-Host "Starting http://127.0.0.1:5000 against Cloud SQL (boun_moodle as moodle_app)" -ForegroundColor Green
& "$root\.venv\Scripts\flask.exe" --app wsgi run --host 127.0.0.1 --port 5000
