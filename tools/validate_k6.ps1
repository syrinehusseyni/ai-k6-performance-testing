$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$generated = Join-Path $root 'k6/generated'
$reportDir = Join-Path $root 'ai/evaluation'
$null = New-Item -ItemType Directory -Path $reportDir -Force

if (-not (Test-Path -LiteralPath $generated)) {
    throw 'Generated scripts not found. Run: python tools/generate_k6.py'
}

# Preserve and clear a machine-level key log setting that can prevent k6 startup.
$hadKeylog = Test-Path Env:SSLKEYLOGFILE
$savedKeylog = $env:SSLKEYLOGFILE
Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
try {
    $checks = @()
    Get-ChildItem -LiteralPath $generated -Filter '*.js' | Sort-Object Name | ForEach-Object {
        k6 inspect $_.FullName *> $null
        $checks += [PSCustomObject]@{
            profile = $_.BaseName
            check = 'k6 inspect'
            passed = ($LASTEXITCODE -eq 0)
        }
    }
} finally {
    if ($hadKeylog) { $env:SSLKEYLOGFILE = $savedKeylog }
}

$passed = @($checks | Where-Object passed).Count
$total = $checks.Count
$report = [PSCustomObject]@{
    run_id = (Get-Date -Format 'yyyyMMdd-HHmmss')
    metric = 'first_attempt_syntax_pass_rate'
    numerator = $passed
    denominator = $total
    percent = if ($total -gt 0) { [math]::Round(100 * $passed / $total, 1) } else { 0 }
    method = 'Generated each profile once from the saved plan, then ran k6 inspect before any repair.'
    note = 'Syntax/initialization validity only; this does not prove the API is reachable or that HTTP checks pass.'
    profiles = $checks
}
$path = Join-Path $reportDir ("v0-syntax-validation-{0}.json" -f $report.run_id)
$report | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $path -Encoding utf8
$report | ConvertTo-Json -Depth 5
Write-Host "Saved $path"
if ($passed -ne $total) { exit 1 }
