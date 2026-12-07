param(
    [ValidateSet('ai-first', 'manual-first')]
    [string]$Order = 'ai-first',
    [string]$BaseUrl = 'http://localhost:8000'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$outputDir = Join-Path $root 'results/comparison'
$aiScript = Join-Path $root 'k6/comparison/ai-load-paced.js'
$manualScript = Join-Path $root 'k6/comparison/manual-load-paced.js'
$null = New-Item -ItemType Directory -Path $outputDir -Force

foreach ($scriptPath in @($aiScript, $manualScript)) {
    if (-not (Test-Path -LiteralPath $scriptPath)) {
        throw "Missing comparison script: $scriptPath"
    }
}

$runId = Get-Date -Format 'yyyyMMdd-HHmmss'
$transcriptPath = Join-Path $outputDir "paced-comparison-$runId-$Order.txt"
$hadBaseUrl = Test-Path Env:BASE_URL
$savedBaseUrl = $env:BASE_URL
$hadKeylog = Test-Path Env:SSLKEYLOGFILE
$savedKeylog = $env:SSLKEYLOGFILE
$runs = if ($Order -eq 'ai-first') {
    @(@{ Label = 'ai'; Script = $aiScript }, @{ Label = 'manual'; Script = $manualScript })
} else {
    @(@{ Label = 'manual'; Script = $manualScript }, @{ Label = 'ai'; Script = $aiScript })
}
$exitCodes = @{}

Start-Transcript -Path $transcriptPath
try {
    $env:BASE_URL = $BaseUrl
    Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
    Write-Host "Running paced comparison against $BaseUrl in order: $Order"
    Write-Host 'Each script runs for about two minutes, with at most 5 VUs and a 1-second pause per iteration.'

    $probeUrl = "$($BaseUrl.TrimEnd('/'))/members/1"
    try {
        $probe = Invoke-WebRequest -Uri $probeUrl -Method Get -UseBasicParsing -TimeoutSec 10
        if ($probe.StatusCode -ne 200) {
            throw "Expected HTTP 200, received $($probe.StatusCode)."
        }
        Write-Host "API preflight passed: GET $probeUrl returned HTTP 200."
    } catch {
        throw "API preflight failed for GET $probeUrl. Start the Member Service, confirm seeded member ID 1 is available, and retry. Details: $($_.Exception.Message)"
    }

    foreach ($run in $runs) {
        Write-Host "Inspecting $($run.Label) script before sending requests."
        k6 inspect $run.Script
        if ($LASTEXITCODE -ne 0) {
            throw "k6 inspect failed for $($run.Label): $($run.Script)"
        }
    }

    foreach ($run in $runs) {
        $summaryPath = Join-Path $outputDir "$($run.Label)-paced-$runId-summary.json"
        $k6LogPath = Join-Path $outputDir "$($run.Label)-paced-$runId-k6.log"
        Write-Host "Starting $($run.Label): $($run.Script)"
        k6 run --new-machine-readable-summary --summary-export $summaryPath $run.Script 2>&1 |
            Tee-Object -FilePath $k6LogPath
        $exitCodes[$run.Label] = $LASTEXITCODE
        Write-Host "$($run.Label) exit code: $($exitCodes[$run.Label])"
        Write-Host "Summary: $summaryPath"
        Write-Host "k6 log: $k6LogPath"
        if ($exitCodes[$run.Label] -ne 0) {
            throw "k6 run failed for $($run.Label) with exit code $($exitCodes[$run.Label]); stopping the pair so the failure can be diagnosed before another run."
        }
    }
} finally {
    if ($hadBaseUrl) { $env:BASE_URL = $savedBaseUrl } else { Remove-Item Env:BASE_URL -ErrorAction SilentlyContinue }
    if ($hadKeylog) { $env:SSLKEYLOGFILE = $savedKeylog } else { Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue }
    Stop-Transcript
}

Write-Host "Transcript: $transcriptPath"
if ($exitCodes.Values | Where-Object { $_ -ne 0 }) {
    exit 1
}
