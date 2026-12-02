# Run the full stack locally with Docker Desktop.
#
# Why a copy? If this repo lives inside OneDrive, its files are "cloud placeholders"
# (reparse points) and Docker cannot read them ("invalid file request"). This script
# mirrors the repo to a plain local folder and runs Docker Compose from there.
#
# Usage (from the repo root):   powershell -File deploy/local/run_stack.ps1 [-Monitoring] [-Down]
param([switch]$Monitoring, [switch]$Down, [string]$Target = "C:\cloud-ids-run")

$src = (Resolve-Path "$PSScriptRoot\..\..").Path
New-Item -ItemType Directory -Force $Target | Out-Null
robocopy $src $Target /MIR /XD .git venv .venv node_modules __pycache__ raw processed .vercel `
    /XF *.pyc .env /NFL /NDL /NJH /NJS /NP | Out-Null
New-Item -ItemType Directory -Force "$Target\saved_models" | Out-Null

Push-Location $Target
$profileArgs = if ($Monitoring) { @("--profile", "monitoring") } else { @() }
if ($Down) { docker compose @profileArgs down; Pop-Location; return }
docker compose @profileArgs up --build -d
docker compose ps
Pop-Location
Write-Host "`nConsole:  http://localhost/app/   (site: http://localhost/)"
