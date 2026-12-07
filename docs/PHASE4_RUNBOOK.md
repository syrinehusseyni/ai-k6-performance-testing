# Phase 4 Runbook — Validate and Repair k6 Scripts

This is the user-run portion of Phase 4. It records the commands and evidence needed to validate a candidate and, if needed, repair it at most twice. You can inspect the prompt and import Claude's saved answer, or invoke Gemini directly after configuring its API key as described in the README. A Gemini call is a hosted request and may incur cost.

Run commands from the repository root in PowerShell. Keep the API, smoke, and repair outputs. Do not overwrite prior results.

## A. Start the local application

Start PostgreSQL using your normal local method. In PowerShell Terminal 1, set the DB password without putting the literal password into the command history, then start the API:

If a database password was ever committed to or pushed with this repository, change it in PostgreSQL before continuing. The application reads the password from `DB_PASSWORD`; do not put the password in `application.properties`.

```powershell
$secureDbPassword = Read-Host 'Database password' -AsSecureString
$env:DB_PASSWORD = [System.Net.NetworkCredential]::new('', $secureDbPassword).Password
.\mvnw.cmd spring-boot:run
```

Leave this terminal running. In Terminal 2, verify the API responds:

```powershell
Invoke-WebRequest -Uri 'http://localhost:8000/members/1' -Method Get
```

If this request fails, stop here and resolve the database/application startup issue. A failed connection is not a script-repair problem.

## B. Validate the saved plan and generated script syntax

```powershell
python tools/validate_plan.py
Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
.\tools\validate_k6.ps1
```

The validator saves a timestamped syntax report under `ai/evaluation/v0-syntax-validation-<run-id>.json`, so previous reports are preserved. This checks `k6 inspect` only; it does not call the API.

## C. Run the low-load smoke profile

Start a transcript before the run so the console thresholds and final process result are saved beside k6's summary/raw output:

```powershell
$runId = Get-Date -Format 'yyyyMMdd-HHmmss'
Start-Transcript -Path ".\results\smoke\phase4-$runId-console.txt"
.\tools\run_k6.ps1 -Profile smoke
Stop-Transcript
```

Check the console output and matching summary for all of the following:

- Was the process exit code zero?
- Did `checks` meet its threshold?
- Did `http_req_failed` meet its threshold?
- Did `http_req_duration` meet its p95 threshold?
- Does the saved summary agree with the console output?

If console and summary disagree, save both files and report the discrepancy. Do not describe the thresholds as passed until they agree.

## D. Prepare a repair prompt for a failed direct AI candidate

The recorded stress and `smoke_zero_shot_04` candidates have now both passed current revalidation, so neither needs repair. To exercise Phase 4's failure-and-repair branch without changing either candidate, run the synthetic, read-only fixture. It deliberately calls a nonexistent GET path and exists only to check that the tooling detects a failure and prepares a repair prompt:

```powershell
python tools/prepare_repair.py --attempt-dir ai/fixtures/repair_demo --smoke-seconds 20
```

The command checks syntax, policy and a short one-VU smoke variant. It should identify the invalid path and/or failing smoke, print repair ID `phase4_repair_fixture_repair_1`, and save a prompt at `ai/output/repair_attempts/phase4_repair_fixture_repair_1/prompt.md`. Validation is saved under `ai/output/validation_runs/`.

- This fixture is not a model-generation sample and must not be included in AI first-attempt validity metrics or performance comparison results.
- If it fails only because the API is unreachable, fix the API/DB startup first; do not ask Claude to repair a connection refusal.
- The full stress profile is **not** run by this command. The tool creates a temporary one-VU smoke variant and leaves the candidate script unchanged.

## E. Repair with Claude or Groq, then validate

1. Open the prompt saved by `prepare_repair.py`:

   ```powershell
   notepad .\ai\output\repair_attempts\phase4_repair_fixture_repair_1\prompt.md
   ```

2. Choose one of these ways to get the response:

   **Call Groq directly** (requires `GROQ_API_KEY` in the project-root `.env`; this makes a provider request):

   ```powershell
   python tools/apply_repair.py --repair-id phase4_repair_fixture_repair_1 --provider groq --model openai/gpt-oss-120b
   ```

   **Or use Claude/import mode:** copy the entire prompt into Claude and ask for one complete repaired k6 JavaScript script. Then open a new response file:

   `ai/prompts/outbox/phase4_repair_fixture_repair_1_response.txt`

   ```powershell
   notepad .\ai\prompts\outbox\phase4_repair_fixture_repair_1_response.txt
   ```

   Paste Claude's full answer into Notepad and save it. Keep the code fence if Claude included one; the tool extracts the JavaScript block.

3. Confirm the response file exists, then apply it and rerun validation:

   ```powershell
   Test-Path .\ai\prompts\outbox\phase4_repair_fixture_repair_1_response.txt
   python tools/apply_repair.py --repair-id phase4_repair_fixture_repair_1 --response-file ai/prompts/outbox/phase4_repair_fixture_repair_1_response.txt --source-label 'Claude response'
   ```

The tool saves the raw answer, extracted script, validation result and candidate hash. A script only counts as fully valid if syntax, policy, workload and smoke all pass. Static success with smoke skipped or failed is not acceptance.

The smoke validator's pass conditions are now strict: k6 exit code is 0, at least one request was sent, failed requests are 0, check pass rate is at least 99%, and there are no script or threshold errors. The measured values are saved in the validation metadata.

If a repair result reports an invalid path like `/,` while its saved smoke has exit code 0, recheck the saved candidate after updating the path scanner. This runs local `k6 inspect` and reuses its smoke evidence, avoiding another model request or HTTP smoke:

```powershell
python tools/revalidate_repair.py --repair-id phase4_repair_fixture_repair_1
```

This runs local `k6 inspect`, applies the corrected path policy, and reuses the saved smoke evidence. It writes a separate revalidation JSON and leaves the original repair result unchanged. It also checks that a VU iteration does not send requests inside a loop; the repaired fixture response must make one weighted operation choice per iteration, rather than request every endpoint in a loop.

## F. Use the second and final repair attempt if needed

If repair 1 produced a `script.js` but validation failed, prepare attempt 2 from that repaired candidate. For static-only prompt preparation (no extra HTTP traffic), use `--smoke-seconds 0`:

```powershell
python tools/prepare_repair.py --attempt-dir ai/output/repair_attempts/phase4_repair_fixture_repair_1 --smoke-seconds 0
```

Send the new prompt to Claude, save its response in a new file, then apply it:

```powershell
python tools/apply_repair.py --repair-id phase4_repair_fixture_repair_2 --response-file ai/prompts/outbox/phase4_repair_fixture_repair_2_response.txt --source-label 'Claude response'
```

Then use the new prompt and apply repair 2. A short 10-second smoke reduces response volume while validating the script:

```powershell
python tools/apply_repair.py --repair-id phase4_repair_fixture_repair_2 --provider groq --model openai/gpt-oss-120b --smoke-seconds 10
```

If repair 1 did not produce a `script.js` that can be checked, prepare attempt 2 using the original fixture directory instead. The tool counts repair directories under the original run ID and refuses a third attempt. Do not delete attempt folders to reset the counter.

## G. Evidence to keep and report

Keep all of these under their generated paths:

- Timestamped syntax validation report.
- Smoke console transcript, summary, and raw metrics.
- Each repair's `prepared.json`, `prompt.md`, `response_raw.txt`, `result.json`, and `script.js` when extracted.
- Matching candidate files under `k6/ai-generated/`.
- Append-only repair entries in `prompt-log.jsonl`.

Record the observed outcome accurately: original validity, repair attempt count, validation failures, whether smoke ran, and whether all thresholds passed. Claude responses imported from a text file are recorded as imported responses, with `--source-label` providing the human-entered label. Do not call them provider API runs.

After Phase 4, Phase 5 begins: complete a human review record and freeze the exact approved script hash before full load execution.
