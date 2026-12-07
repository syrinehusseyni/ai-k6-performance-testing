param(
    [ValidateSet('smoke', 'load', 'stress', 'spike', 'soak')]
    [string]$Profile = 'smoke',
    [string]$BaseUrl = 'http://localhost:8000'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$script = Join-Path $root "k6/generated/$Profile.js"
$results = Join-Path $root "results/$Profile"
$null = New-Item -ItemType Directory -Path $results -Force

if (-not (Test-Path -LiteralPath $script)) {
    throw "Missing generated script. Run: python tools/generate_k6.py"
}

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$env:BASE_URL = $BaseUrl
$summary = Join-Path $results "$stamp-summary.json"
$raw = Join-Path $results "$stamp-raw.json"

Write-Host "Running $Profile against $BaseUrl"
$hadKeylog = Test-Path Env:SSLKEYLOGFILE
$savedKeylog = $env:SSLKEYLOGFILE
try {
    # Some managed Windows environments set SSLKEYLOGFILE to an inaccessible proxy path.
    Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
    # k6 v2's legacy summary export can be misleading; request its current
    # machine-readable summary format for future saved summaries.
    k6 run --new-machine-readable-summary --summary-export $summary --out "json=$raw" $script
    if ($LASTEXITCODE -ne 0) {
        throw "k6 exited with code $LASTEXITCODE. Results: $results"
    }
} finally {
    if ($hadKeylog) { $env:SSLKEYLOGFILE = $savedKeylog }
}
Write-Host "Saved summary and raw metrics under $results"
