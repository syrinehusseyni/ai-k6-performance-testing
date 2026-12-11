param(
    [ValidateSet('smoke', 'load', 'stress', 'spike', 'soak')]
    [string]$Profile = 'smoke',
    [string]$BaseUrl = 'http://localhost:8000',
    [ValidatePattern('^\d{8}-\d{6}$')]
    [string]$RunId = (Get-Date -Format 'yyyyMMdd-HHmmss')
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$script = Join-Path $root "k6/generated/$Profile.js"
$results = Join-Path $root "results/$Profile"
$null = New-Item -ItemType Directory -Path $results -Force

if (-not (Test-Path -LiteralPath $script)) {
    throw "Missing generated script. Run: python tools/generate_k6.py"
}

$stamp = $RunId
$hadBaseUrl = Test-Path Env:BASE_URL
$savedBaseUrl = $env:BASE_URL
$env:BASE_URL = $BaseUrl
$summary = Join-Path $results "$stamp-summary.json"
$raw = Join-Path $results "$stamp-raw.json"
$console = Join-Path $results "$stamp-console.txt"

Write-Host "Running $Profile against $BaseUrl"
$probeUrl = "$($BaseUrl.TrimEnd('/'))/members/1"
$hadKeylog = Test-Path Env:SSLKEYLOGFILE
$savedKeylog = $env:SSLKEYLOGFILE
try {
    try {
        $probe = Invoke-WebRequest -Uri $probeUrl -Method Get -UseBasicParsing -TimeoutSec 10
        if ($probe.StatusCode -ne 200) { throw "Expected HTTP 200, got $($probe.StatusCode)." }
        Write-Host "API preflight passed: GET $probeUrl returned HTTP 200."
    } catch {
        throw "API preflight failed for GET $probeUrl. Start the Member Service and confirm seeded member ID 1 exists. Details: $($_.Exception.Message)"
    }
    # Some managed Windows environments set SSLKEYLOGFILE to an inaccessible proxy path.
    Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
    # k6 v2's legacy summary export can be misleading; request its current
    # machine-readable summary format for future saved summaries.
    $savedNativePreference = $null
    $hasNativePreference = Test-Path Variable:PSNativeCommandUseErrorActionPreference
    if ($hasNativePreference) { $savedNativePreference = $PSNativeCommandUseErrorActionPreference }
    $savedErrorActionPreference = $ErrorActionPreference
    try {
        # In PowerShell 7, native nonzero exits can become terminating errors
        # before $LASTEXITCODE is read. Keep the output visible and capture k6's
        # real exit code explicitly, including threshold exit code 99.
        $ErrorActionPreference = 'Continue'
        if ($hasNativePreference) { $PSNativeCommandUseErrorActionPreference = $false }
        k6 run --new-machine-readable-summary --summary-export $summary --out "json=$raw" $script 2>&1 |
            Tee-Object -FilePath $console
        $k6ExitCode = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $savedErrorActionPreference
        if ($hasNativePreference) { $PSNativeCommandUseErrorActionPreference = $savedNativePreference }
    }
    [System.IO.File]::AppendAllText($console, "`r`nRUN_EXIT_CODE=$k6ExitCode`r`n", [System.Text.Encoding]::UTF8)
    Write-Host "RUN_EXIT_CODE=$k6ExitCode"
    if ($k6ExitCode -ne 0) {
        throw "k6 exited with code $k6ExitCode. Results: $results"
    }
} finally {
    if ($hadBaseUrl) { $env:BASE_URL = $savedBaseUrl } else { Remove-Item Env:BASE_URL -ErrorAction SilentlyContinue }
    if ($hadKeylog) { $env:SSLKEYLOGFILE = $savedKeylog }
}
Write-Host "SUMMARY_PATH=$summary"
Write-Host "CONSOLE_PATH=$console"
Write-Host "RAW_PATH=$raw"
Write-Host "Saved summary and raw metrics under $results"
