# The scheduled morning run (M8): Task Scheduler starts this; `jax nightly` does the work.
# Its log is data/logs/nightly-YYYY-MM-DD.log; each run is a row in pipeline_runs.
# Exit codes: 0 rebuilt (and deployed), 1 a step failed, 3 the data audit blocked the rebuild.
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

& .\.venv\Scripts\python.exe -m jax.cli nightly --deploy
exit $LASTEXITCODE
