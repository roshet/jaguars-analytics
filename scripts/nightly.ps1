# The scheduled morning run (M8): Task Scheduler starts this; `jax nightly` does the work.
# Its log is data/logs/nightly-YYYY-MM-DD.log; each run is a row in pipeline_runs.
# Exit codes: 0 rebuilt (and deployed), 1 a step failed, 3 the data audit blocked the rebuild.
#
# -Deploy publishes to Vercel production, which also points the public address at it. Leave it
# off until the site is meant to be public: the task then refreshes and rebuilds only.
param([switch]$Deploy)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

# A run started on wake can beat Wi-Fi back. nflverse's files are served from GitHub, so wait
# up to 3 minutes for github.com to resolve (a DNS lookup only). If it still fails, run anyway
# so the failure lands in the log.
$deadline = (Get-Date).AddMinutes(3)
while ((Get-Date) -lt $deadline) {
    try { [void][System.Net.Dns]::GetHostAddresses("github.com"); break }
    catch { Start-Sleep -Seconds 5 }
}

if ($Deploy) { & .\.venv\Scripts\python.exe -m jax.cli nightly --deploy }
else { & .\.venv\Scripts\python.exe -m jax.cli nightly }
exit $LASTEXITCODE
