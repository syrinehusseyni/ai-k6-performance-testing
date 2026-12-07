# Project 10 — Detailed Project Handoff for Claude

**Purpose:** Give Claude enough repository context to continue Project 10 without having to reconstruct earlier conversations.

**Repository:** `C:\Users\ASUS\Documents\workspace-spring-tools-for-eclipse-5.0.1.RELEASE\member-service-perf`

**Project:** AI-assisted performance-test generation and evaluation for the Spring Boot Member Service API.

**Status at handoff (updated 2026-12-01):** A functioning V0 and several experiments exist. A plan schema/semantic validator and an experimental bounded repair workflow are present. Five generated scripts passed syntax inspection and a fresh generated-profile smoke passed on 2026-12-01. Direct AI candidate repair and the full project remain unfinished. Read this document and inspect the current repository before editing anything.

---

## 1. Project objective and agreed scope

The project studies whether AI can help plan and generate performance tests for a REST API. The intended workflow is:

```text
OpenAPI specification + natural-language test request + environment facts
    -> structured performance plan
    -> schema/semantic validation
    -> k6 script generation
    -> syntax, policy and low-load execution validation
    -> at most two repair attempts, retaining every version
    -> human review and frozen/approved script
    -> controlled execution against the API and PostgreSQL
    -> k6 and resource measurements
    -> comparison with a hand-written baseline and evaluation report
```

The chosen system under test is **this repository's Spring Boot Member Service API**. The project is not currently intended to support every arbitrary API. General-purpose support is an optional extension only if the instructor requests it.

The initial k6 traffic is **read-only**. Do not add writes to performance tests unless they use an isolated test dataset and have a safe reset/cleanup process. The API's OpenAPI spec includes write endpoints, but the saved plan renderer intentionally filters write operations out of the generated V0 scripts.

---

## 2. What is currently implemented

### 2.1 Application under test

- Spring Boot Member Service source is under `src/main/java/com/example/`.
- The API is configured for port `8000` in the existing project setup.
- PostgreSQL is used as the application database. The README expects a local PostgreSQL database and `DB_PASSWORD` from the environment.
- `DataSeeder.java` seeds test records when the database meets its seed conditions. Verify current database state before testing; do not assume a fresh/known seed state.
- A pagination implementation has been added to the service/controller:
  - `GET /members/page?page=0&size=100`
  - Valid values in the controller: `page >= 0` and `1 <= size <= 500`.
  - The controller returns Spring Data `Page<Member>` and `MemberApplication.java` uses Spring Data page DTO serialization.
- This pagination change was made to the application as a separate API-performance experiment. Keep it separate from claims about AI test generation.

### 2.2 API specification

- `openapi.json` is the OpenAPI input used by the test generation workflow.
- The `/members/page` operation was **manually added** to `openapi.json` because the app was unavailable during the edit.
- Its endpoint parameters are represented, but its response schema is an inferred/manual description. It is not yet confirmed against a fresh springdoc export or live API response.
- Treat the current file as needing verification. Do not claim it is the authoritative generated spec until regenerated and compared with the running app.

### 2.3 Saved AI plan and deterministic V0 renderer

- `ai/output/profiles_v1.json` contains five profiles: `smoke`, `load`, `stress`, `spike`, and `soak`.
- The planner's original plan includes both reads and writes; the renderer only uses its supported read operations.
- `tools/generate_k6.py` validates basic plan fields and renders scripts to `k6/generated/`.
- Generated profile files present:
  - `k6/generated/smoke.js`
  - `k6/generated/load.js`
  - `k6/generated/stress.js`
  - `k6/generated/spike.js`
  - `k6/generated/soak.js`
- The saved V0 validation report, `ai/evaluation/v0-syntax-validation.json`, records that all five scripts passed `k6 inspect` on the first attempt. This metric means syntax/initialization pass only; it does not prove API correctness or successful thresholds.
- A committed plan schema exists at `ai/schemas/test-plan.schema.json`; API-aware semantic checks are in `tools/validate_plan.py`. The deterministic renderer calls the validator before generating output.
- The validator has not yet been exercised with malformed/edge-case fixtures. Add that before calling Phase 2 fully complete.

### 2.4 Direct LLM/import script generation

- `tools/generate_with_llm.py` supports API generation through Groq, Anthropic, Gemini, and importing a saved response. It supports `--prompt-only` to inspect/save a prompt without making a model call. Gemini provider support has been added but not exercised against a real provider/key.
- The tools read an optional project-root `.env`; `.gitignore` excludes `.env`. `.env.example` contains a placeholder for `GEMINI_API_KEY`. **Never display, copy into chat, or commit a real key.** Provider API calls may incur cost and transmit prompt/API information to that provider. Do not make a provider call unless specifically needed and clearly intended.
- Attempts are stored under `ai/output/script_attempts/<run-id>/`; candidates are stored under `k6/ai-generated/`; records are appended to `prompt-log.jsonl`.
- The generation tool performs `k6 inspect`, policy checks and optional short smoke validation. Historical generation attempts have `repair_attempts: 0`.
- New `tools/prepare_repair.py` and `tools/apply_repair.py` implement a two-step workflow: prepare and inspect the prompt, then apply and validate either an imported Claude response or a direct hosted-provider response (Gemini is now supported). `tools/repair_k6.py` remains a one-shot alternative.
- Repair attempts are written under `ai/output/repair_attempts/`, candidates under `k6/ai-generated/`, and records append to `prompt-log.jsonl`; retries are capped at two. The original candidate remains unchanged.
- Repair has not yet been exercised through the new prepare/apply flow or against a live API. Static-only pass is explicitly not accepted until a real smoke succeeds.
- The generator was recently tightened so newly recorded `first_try_valid` requires syntax, smoke, read-only traffic, valid paths, matching stages/thresholds, checks and full operation coverage. Historical attempt records predate this adjustment and should not be silently rewritten.
- Recorded direct API attempts (as of the current prompt log/report):
  - `smoke_zero_shot_04`: `first_try_valid=false`
  - `smoke_zero_shot_05`: `first_try_valid=true`
  - `load_zero_shot_01`: `first_try_valid=true`
  - `stress_zero_shot_01`: `first_try_valid=false` (policy/coverage issues)
  - Thus the recorded API sample is 2/4 first-try valid, a small sample only.
- `smoke_zero_shot_01` is an import-mode record and should not be counted as an API model-generation trial.
- Additional folders such as `smoke_zero_shot_02` and `_03` may contain prompt-only artifacts; inspect metadata before treating them as model calls.

### 2.5 Runtime results already saved

There are historical k6 summary/raw files under `results/` for smoke, load, stress, spike, soak and a pagination load experiment. The evaluation report contains these observations. Some headline figures include:

| Run | Requests | Approx. requests/s | p95 | Reported HTTP failures |
|---|---:|---:|---:|---:|
| `load_zero_shot_01` | 61,008 | 98.05 | 337.09 ms | 0.0082% |
| `stress_zero_shot_01` | 103,350 | 215.23 | 879.55 ms | 0% |
| `spike_generated_01` | 87,097 | 362.71 | 327.54 ms | 0% |
| `soak_generated_01` | 224,376 | 415.50 | 147.57 ms | 0% |
| `load_paginated_01` | 1,789,565 | 4,970.90 | 5.97 ms | 0% |

These are **historical local observations**, not a controlled AI-versus-human baseline study. The pagination comparison reflects a different endpoint/API implementation and must not be presented as an AI-generation performance improvement.

Important result caveats:

1. Saved k6 summary files mark thresholds false (e.g. `http_req_duration.thresholds` says `false`) even where the displayed p95 is numerically below its target. Some summaries also contain failed checks/requests that were obscured by rounded or earlier narrative summaries.
2. The old report cannot establish the reason for this contradiction. Do not claim threshold pass or clean exit code based solely on p95 values in the summary.
3. Several old scripts use zero think time. They are unpaced/saturation-oriented workloads and some generated very large data volumes (roughly tens of gigabytes). Describe this accurately; do not characterize them as realistic user-arrival models without qualification.
4. Smoke summaries are inconsistent and need a clean repeat with console output retained alongside the summary.
5. Most profiles have only one recorded run, so variability is unknown.

### 2.6 Baseline and human review

- A hand-written load comparator now exists at `k6/baseline/load.js`.
- It matches the direct AI load candidate's five read operations, relative mix, stages, thresholds and response checks closely enough to serve as the starting comparator.
- It has **not** been run as a controlled comparison. Existing load numbers are not proven to have come from this baseline script.
- `docs/HUMAN_REVIEW_TEMPLATE.md` exists, but there is no completed candidate-specific review record and no frozen approved script directory/version yet.
- The template says the reviewer should approve the exact script hash; any later edit requires another review.

### 2.7 Documentation already present

- `README.md`: current entry point and basic setup/run instructions; should stay aligned with actual scripts.
- `docs/PROJECT_PLAN.md`: project architecture, phases, status and next steps. It was updated to acknowledge current progress.
- `docs/EVALUATION_V0.md`: preliminary measurements and their limitations.
- `docs/HUMAN_REVIEW_TEMPLATE.md`: candidate review form.
- This handoff file supplements, rather than replaces, those documents.

---

## 3. Verification already performed

Offline checks previously performed in this workspace:

- Parsed `openapi.json` successfully as JSON.
- Parsed `tools/generate_with_llm.py` as Python syntax.
- Parsed the plan validator, renderer and repair tool as Python syntax; parsed the new plan schema as JSON.
- Ran `python tools/validate_plan.py`; the current saved plan passed schema-shape and API-specific semantic validation.
- Confirmed `read_operations()` sees `findMembersPaginated` at `/members/page` in the current OpenAPI file.
- Ran `k6 inspect` successfully for `k6/baseline/load.js` and `k6/ai-generated/load_zero_shot_01.js`. The first attempt was blocked by an inherited `SSLKEYLOGFILE` environment variable; clearing that variable for the command resolved the inspect issue.
- `git diff --check` passed for the handoff-related edited files; there were unrelated pre-existing whitespace/newline warnings in other user-modified files.
- At the time of inspection, no API ports (8000) or PostgreSQL port (5432) were listening, and Docker daemon was unavailable. Thus live springdoc export, smoke test and load runs were not performed in that session.
- Later, the user started PostgreSQL 18.1 and the Member Service on port 8000. The seed log said data already existed and seeding was skipped.
- The user ran `tools/validate_k6.ps1` on 2026-12-01: all five deterministic profiles passed `k6 inspect` (5/5).
- The user ran the generated smoke profile on 2026-12-01 (run `20261201-212517`): 2,039 requests, 2,039/2,039 checks passed, 0 HTTP failures, p95 142.23 ms, and k6 displayed all thresholds as passed. Console transcript: `results/smoke/phase4-20261201-212515-console.txt`; corresponding summary/raw expected at `results/smoke/20261201-212517-summary.json` and `results/smoke/20261201-212517-raw.json`. The run received 862 MB in about one minute, worth noting due to the full-list operation.
- The user ran one AI/manual load pair on 2026-12-01, run ID `20261201-220917`, after aligning the baseline operation weights with the AI candidate. Console metrics: AI 130,534 requests, 362.53 req/s, p95 159.06 ms, 0 failed requests, 100% checks, 54 GB received; manual 155,280 requests, 431.27 req/s, p95 142.15 ms, 0 failed requests, 100% checks, 63 GB received. Both console outputs showed all thresholds passed and both k6 exit codes were 0. Artifacts: `results/comparison/comparison-20261201-220917.txt`, `ai-20261201-220917-summary.json`, `manual-20261201-220917-summary.json`.
- The user reports k6 v2.3.0. The old summary-export files use the legacy root_group/flat-metrics shape and have false threshold fields despite console success; the exact cause is not confirmed. The paced runs use --new-machine-readable-summary; their actual version 1.0.0 summaries contain metric/check values but no separate threshold-status field. Use console thresholds and exit codes for threshold evidence.
- Safer follow-up copies are at `k6/comparison/ai-load-paced.js` and `k6/comparison/manual-load-paced.js`: matched operations/weights/checks/thresholds, 30-second stages, max 5 VUs, and a one-second pause per iteration. `tools/run_comparison.ps1` performs `k6 inspect`, then both runs, saves new-format summaries and transcripts, and accepts `-Order ai-first` or `-Order manual-first`.
- The user ran the paced AI-first pair, ID 20261201-223348. Both runs had 342 requests, 100% checks, 0 HTTP failures, all console thresholds passing and exit code 0. AI p95 94.75 ms / 2.8338 req/s / 152 MB received; manual p95 92.34 ms / 2.8334 req/s / 143 MB received. Artifacts are recorded in results/comparison/.
- The user ran the reversed paced pair, ID 20261201-224459. Manual-first: 340 requests, p95 162.55 ms, 2.8253 req/s, 130 MB; AI-second: 341 requests, p95 87.78 ms, 2.8385 req/s, 133 MB. Both had zero HTTP failures, 100% checks, all console thresholds passing and exit code 0. Artifacts: results/comparison/paced-comparison-20261201-224459-manual-first.txt and matching summary JSONs.
- Across two opposite-order pairs, throughput was nearly equal but p95 varied with run order. No winner is established; report individual runs and the small sample.
- The user then ran `tools/prepare_repair.py` against `stress_zero_shot_01`; it reported that the candidate passed current syntax, policy and smoke checks, so no repair prompt was needed. This is a later revalidation and does not overwrite the historical first-attempt `false` metadata. Before a follow-up code change, the success path did not save a standalone validation record; `prepare_repair.py` now saves future outcomes in `ai/output/validation_runs/` and appends to `prompt-log.jsonl`.
- The user also revalidated `smoke_zero_shot_04`; it also passed current syntax, policy and smoke checks. Neither candidate currently requires repair. Use the synthetic fixture at `ai/fixtures/repair_demo/` to exercise the repair failure branch without changing historic candidates. Do not count the fixture as an AI generation sample.
- The user exercised the synthetic fixture with Groq. Its candidate passed k6 inspect and smoke (1,025 requests, 100% checks, zero failed requests, exit code 0), but sends all five endpoint requests in a loop per VU iteration. This violates the intended one-request weighted workload and caused 503 MB to be received, so do not accept it. The path scanner's unrelated false positive `/,` is fixed. A new check detects HTTP requests inside loops, and repair prompts now include normalized operation weights and require one request per iteration. Run `tools/revalidate_repair.py` (local `k6 inspect`, reuses saved smoke; no provider call/HTTP run), then prepare attempt 2 with `--smoke-seconds 0`, then apply using Groq and a 10-second smoke. Keep this synthetic fixture outside AI-generation metrics.

Gemini provider support and the latest path/loop policy updates have not been exercised. The saved Groq repair used an earlier validator revision; the new `revalidate_repair.py` still needs a user run. These checks are not a substitute for rechecking the current state. The repository has uncommitted changes and may have evolved since these checks.

---

## 4. Work still required

### Priority 1 — Confirm current API and OpenAPI spec

1. Inspect the current application configuration and determine how PostgreSQL is expected to be started/configured. Do not print passwords or read secret files into logs.
2. Start PostgreSQL and the Member Service using the project's documented configuration.
3. Verify health and the known read endpoints with small requests.
4. Retrieve the app's springdoc OpenAPI document from the actual running app (commonly `/v3/api-docs`, but verify project configuration) and compare it with `openapi.json`.
5. Confirm `/members/page` response structure and invalid parameter behavior. If controller exceptions produce HTTP 500 instead of the documented 400, either fix the API behavior or document the actual behavior before updating the spec.
6. Regenerate/synchronize the checked-in spec and validate all paths/operation IDs. Record whether generated or manually edited.

### Priority 2 — Keep and review smoke evidence

1. The deterministic smoke run has passed and is documented. Confirm that the corresponding summary/raw files exist and match the transcript.
2. Keep the old contradictory smoke summaries as historical evidence; do not overwrite them.
3. Both the stress and `smoke_zero_shot_04` candidates have successful later validation. Use `ai/fixtures/repair_demo/` to check that the repair branch works; keep its results separate from AI generation metrics.
4. Investigate the large smoke response volume (862 MB in about a minute) before presenting it as a representative workload.

### Priority 3 — Review and freeze candidate scripts

1. Choose the AI candidate for the load profile and the hand-written comparator.
2. Inspect the diff and check OpenAPI paths, request data, read-only policy, stages, traffic mix, assertions and thresholds.
3. Complete a review record based on `docs/HUMAN_REVIEW_TEMPLATE.md`, including reviewer, time, decision and candidate SHA-256.
4. Put only approved, reviewed copies in a clear frozen/approved location (for example `k6/approved/`). Keep generated candidates immutable.
5. Do not fabricate a human reviewer or claim that Claude approval substitutes for the student's/team's review.

### Priority 4 — Complete the baseline evaluation write-up

1. Both paced comparison pairs are complete, in AI-first and manual-first order. Each run passed console thresholds/checks, had zero HTTP failures, and exited 0.
2. New machine-readable summary files contain metric/check values but no separate threshold status object. Use the console thresholds and exit codes as threshold evidence.
3. Throughput was nearly equal across all four runs (about 2.825–2.839 req/s), while p95 varied with run order. Report every run and do not claim either script is generally faster from this sample.
4. The paced pair transferred 130–152 MB per run. The original six-minute unpaced pair transferred 54–63 GB per run; do not repeat that profile as-is.
5. Finish the evaluation narrative, record the workload/environment limits, and keep artifacts under results/comparison/. More paired runs are optional if time/resources allow or the professor asks for stronger evidence.

### Priority 5 — Run and harden bounded repair workflow

1. Follow `docs/PHASE4_RUNBOOK.md` with the API running and validate the synthetic failure fixture. Both real historical candidates tested so far pass now.
2. Use the prepared prompt plus a saved Claude response to exercise the repair; label the result as a synthetic workflow fixture, not an AI-generation trial.
3. Verify repair success after attempt 1 or 2, failure after two attempts, preservation of the original, and append-only logs. No hosted provider call is required.
4. Verify static pass without a smoke does not mark a candidate accepted.
5. Confirm error categories are useful (syntax, path/method, bad data, checks, profile mismatch, unsafe write, execution failure) and improve them if needed.
6. Report initial validity separately from post-repair success.

### Priority 6 — Improve reproducibility and measurement

Determine what the instructor expects before implementing optional infrastructure. The roadmap currently proposes:

- Docker Compose with API/PostgreSQL versions, health checks and resource limits.
- Deterministic DB initialization, known seed data and safe reset process.
- Container CPU/memory sampling or other documented resource measurement.
- Pinned tool/runtime versions and a one-command run/export workflow.

These pieces do not currently exist as a complete controlled setup. If there is not time or a requirement for Docker, document the local environment precisely and state the limitation rather than adding an untested setup late.

### Priority 7 — Complete report and demo

Update the evaluation to include:

- Plan validity rate (once plan schema/semantic validation exists).
- First-attempt syntax and first-run executable rates.
- Repair success rate and attempts per candidate.
- Operation coverage and unsafe/incorrect outputs.
- Human review/correction time.
- Provider/model, model settings, generation latency and cost where recorded.
- Paired baseline performance with repeated-run variability.
- Environment, dataset, resource limits and limitations.

Then prepare a demo that shows an actual request, plan validation, generation, validation/repair, human review, execution, result artifacts and the evaluation. Clearly distinguish deterministic plan rendering, direct LLM code generation, API performance engineering, and the baseline comparison.

---

## 5. Recommended order of execution

1. Read git status and preserve all existing uncommitted files. Do not revert or clean the repo.
2. Finalize docs/EVALUATION_V0.md using the two opposite-order comparison pairs and their saved artifacts.
3. Complete a human review record for the exact script used in the demo; do not claim review approval until the team has done it.
4. Verify openapi.json against the running Springdoc output if it has not been refreshed.
5. Prepare the final README reproduction path and demo/presentation, showing AI input/output, k6 execution, evaluation metrics and limitations.
6. Add a third paced AI/manual pair only if time/resources allow or the professor requests stronger statistical evidence.
7. Treat synthetic repair attempt 2, Docker/resource telemetry and generalized API support as secondary unless the rubric requires them.

Do not start heavy stress/soak tests until hardware/DB limits and seed-data safety are confirmed. Do not make paid LLM calls merely to make the project appear more complete.

## 6. Important repository care and evidence rules

- The worktree has many uncommitted user/project changes. **Do not reset, checkout, clean, delete backups, rewrite the prompt log, or overwrite existing results.** Add new files/run IDs instead.
- Keep `prompt-log.jsonl` append-only. Do not amend historical model metadata or validation outcomes. If a correction is needed, append a correction record or document the caveat.
- Never read or print `.env` secret contents. Avoid placing API keys, database passwords, or other credentials in prompt logs, command output, artifacts, or Git.
- Do not make LLM provider calls unless needed and explicitly authorized for that specific call; they may cost money and transmit project information.
- Do not claim human approval unless a human reviewer actually completed it.
- Do not claim threshold pass from a displayed percentile alone. Check the threshold result and process exit code.
- Do not compare the paginated endpoint result to the original endpoint as evidence of AI test-generation quality.
- Two matched paced AI/manual pairs have been run, but the sample does not establish a performance winner; report the run-order variability.
- Keep generated candidates distinct from reviewed/approved frozen scripts.
- If implementation choices depend on professor requirements, inspect the supplied project brief (if available) before inventing requirements. Keep useful work independent of unanswered questions.

---

## 7. Key files

| Purpose | Path |
|---|---|
| Project overview and commands | `README.md` |
| Gemini key template (placeholder only) | `.env.example` |
| Current phase/status and roadmap | `docs/PROJECT_PLAN.md` |
| Preliminary evaluation and caveats | `docs/EVALUATION_V0.md` |
| Human review checklist/template | `docs/HUMAN_REVIEW_TEMPLATE.md` |
| OpenAPI input | `openapi.json` |
| Saved planner profiles | `ai/output/profiles_v1.json` |
| Deterministic renderer | `tools/generate_k6.py` |
| Direct LLM/import generator and validator | `tools/generate_with_llm.py` |
| Test-plan schema and validator | `ai/schemas/test-plan.schema.json`, `tools/validate_plan.py` |
| Phase 4 command guide | `docs/PHASE4_RUNBOOK.md` |
| Prepare/apply repair workflow | `tools/prepare_repair.py`, `tools/apply_repair.py` |
| One-shot repair alternative | `tools/repair_k6.py` |
| Static recheck using saved smoke evidence | `tools/revalidate_repair.py` |
| k6 run helper | `tools/run_k6.ps1` |
| Paced AI/manual comparison scripts and runner | `k6/comparison/`, `tools/run_comparison.ps1` |
| k6 profile validation helper | `tools/validate_k6.ps1` |
| AI/direct candidate scripts | `k6/ai-generated/` |
| Deterministically rendered scripts | `k6/generated/` |
| Hand-written load comparator | `k6/baseline/load.js` |
| Attempt metadata and responses | `ai/output/script_attempts/` |
| Append-only attempt log | `prompt-log.jsonl` |
| Historical runtime artifacts | `results/` |
| API controller/service | `src/main/java/com/example/controllers/MemberRestController.java`, `src/main/java/com/example/service/` |
| Application/database configuration | `src/main/resources/application.properties` (inspect carefully; do not expose credentials) |

---

## 8. Definition of project completion

The project can reasonably be called complete when:

- The selected system, test request, environment assumptions and API spec are verified and documented.
- A plan is schema/semantically validated, and generation is traceable to its inputs/model/settings.
- Scripts are checked for syntax, policy, intended operations and smoke behavior.
- Repair is bounded, reproducible and its successes/failures are measured (or the report explicitly justifies omitting repair if the instructor scope permits).
- Human review is completed and the exact approved script is frozen before full performance execution.
- AI and hand-written baseline workloads have controlled, repeatable runs with saved metadata and outputs.
- Results and conclusions are supported by the saved evidence and limitations are stated.
- The README and demo let another student reproduce the workflow without secret leakage or undocumented manual steps.
- Remaining unimplemented optional items are explicitly justified against the professor's rubric.

The repository currently meets some, but not all, of these conditions.
