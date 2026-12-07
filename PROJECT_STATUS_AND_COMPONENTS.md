# Project 10 — Project Status and Main Components

**Project:** AI-assisted generation of performance scripts and load profiles  
**System under test:** Spring Boot Member Service API (approved by the professor)  
**Tool:** k6  
**Status snapshot:** 2026-12-01  
**Scope:** One approved API. This is not a general-purpose generator for arbitrary APIs.

This document summarizes the project's objective, architecture, repository components, work completed, evidence, limitations, and next steps. It is intended to help the project team, professor, or a new assistant understand the actual repository state.

## Local demonstration interface

The localhost UI lives in `ui/`. Start it from the repository root with `python .\ui\server.py`, then open `http://127.0.0.1:8765`. Its first tab is an interactive workflow: enter a request and environment facts, send them with the project's OpenAPI file to Groq for a five-profile plan, validate the candidate, activate it, and render deterministic k6 scripts. It also loads the saved plan without a provider call, previews scripts, validates plan/scripts, and shows recorded comparison metrics. Groq requests require explicit acknowledgement; live comparisons require the API and a separate traffic confirmation. The UI binds only to loopback. The user should run the application and verify the demo flow locally; no UI or provider action has been run by the assistant.

---

## 1. Project objective

Project 10 asks for AI-generated performance scripts and workload profiles based on a natural-language request and/or API specification. The generated profiles should define and justify parameters such as users, ramp-up, duration, and thresholds. The scripts must be run in a real performance-testing tool, and the team must evaluate the quality and execution results quantitatively.

The project uses the existing Member Service API as the system under test. The professor approved this choice. The initial workload uses read-only API operations so performance tests do not alter the seeded data.

The project demonstrates two related paths:

1. **Structured plan path:** an AI-authored performance plan is saved as JSON, checked against a JSON Schema and API-aware rules, then converted by a deterministic Python renderer into k6 scripts.
2. **Direct script path:** an LLM can generate a k6 JavaScript candidate for a selected profile. Candidates are recorded, checked, and optionally smoke-tested.

These paths must remain distinct in the evaluation. In the first path, the AI proposes the plan and the Python renderer produces JavaScript. In the direct path, the LLM produces the JavaScript candidate.

---

## 2. Architecture

```text
Member Service OpenAPI spec + performance request + environment assumptions
                                |
                                v
       AI profile plan (smoke, load, stress, spike, soak)
                                |
                                v
      JSON Schema validation + API-aware semantic validation
                                |
                                v
           Deterministic k6 renderer -> five profile scripts
                                |
      Optional direct LLM generation of a profile script
                                |
                                v
    k6 inspect + policy checks + low-load smoke validation
                                |
        failure -> bounded repair workflow (max two attempts)
                                |
                                v
       Human review and approval before full performance use
                                |
                                v
 k6 -> Spring Boot Member Service -> PostgreSQL seeded database
                                |
                                v
       Console output + machine-readable summaries + logs
                                |
                                v
      AI candidate vs hand-written baseline evaluation
                                |
                                v
          Report, demo, prompt log, and run artifacts
```

The repair workflow is an experimental/secondary component for this assignment. The core Project 10 requirements are generation, execution in k6, quantitative evaluation, a prompt journal, a reproducible repository/README, and a final demonstration of the evaluation.

---

## 3. Main components and repository locations

### 3.1 System under test

- `src/main/java/` contains the Spring Boot Member Service application, REST controller, and service implementation.
- `src/main/resources/application.properties` contains application/database configuration. Do not copy credentials from local configuration into documentation.
- The application has been run locally at `http://localhost:8000` with PostgreSQL database `membre_perf`.
- The recorded V0 load exercises five read-only operations:
  - `findOneMemberById`
  - `findOneMemberByCin`
  - `findOneMemberByEmail`
  - `findEtudiantsByEncadrant`
  - `findMembers`
- The `/members/page` pagination endpoint is an additional experiment. Its entry in `openapi.json` was manually synchronized and still needs verification from the live Springdoc document before it is treated as authoritative.

### 3.2 API specification and AI profile plan

- `openapi.json` is the API description used by the workflow. It should be compared with the running API's Springdoc output before final submission, especially for manually added routes.
- `ai/prompts/profiles_v1.md` contains the prompt for proposing the five workload profiles and parameter justifications.
- `ai/output/profiles_v1.json` stores the profile plan.
- `ai/schemas/test-plan.schema.json` defines the plan structure.
- `tools/validate_plan.py` validates plan shape and API-aware semantic rules such as valid operation IDs and profile values.

The plan defines smoke, load, stress, spike, and soak profiles. The profiles include stages, traffic mixes, thresholds, and written justifications. These targets are experiment assumptions, not production SLAs.

### 3.3 Deterministic k6 generation

- `tools/generate_k6.py` validates the saved plan and renders JavaScript.
- `k6/generated/` contains the deterministic profile scripts.
- `tools/validate_k6.ps1` runs `k6 inspect` on the generated profiles and stores a syntax-validation report.
- `tools/run_k6.ps1` runs a selected deterministic profile and saves summary and raw metrics. It uses `--new-machine-readable-summary` for future saved summaries.

All five deterministic profile scripts passed `k6 inspect` in the recorded validation on 2026-12-01. This is evidence of syntax/initialization validity, not runtime correctness.

### 3.4 Direct LLM generation

- `tools/generate_with_llm.py` supports hosted-provider and import modes for generating a k6 script candidate for a selected profile.
- The saved attempt prompts, responses, candidate metadata, validation results, and candidate scripts are kept under `ai/output/script_attempts/` and `k6/ai-generated/`.
- Provider and model information is recorded in `prompt-log.jsonl` and related artifacts.
- The current selected provider is Groq with model `openai/gpt-oss-120b`. The `.env.example` file has placeholders; the real `.env` is ignored by Git.
- Never put a real API key or database password in this Markdown file, prompt logs, command history, or committed files.

Four direct API-generated scripts are recorded in the historical evaluation. Their recorded first-attempt validity was 2/4 (50%). This is a small sample. Later revalidation success does not change the historical first-attempt metric.

### 3.5 Validation and bounded repair

- `tools/prepare_repair.py` validates a candidate and prepares a repair prompt only when required.
- `tools/apply_repair.py` applies an imported response or calls a configured provider, then validates the result.
- `tools/repair_k6.py` builds/validates repair prompts.
- `tools/revalidate_repair.py` reruns local static checks and reuses saved smoke evidence after a validator correction.
- Repair artifacts are saved under `ai/output/repair_attempts/`, with candidate files in `k6/ai-generated/`.
- At most two repair attempts are permitted; initial candidates and prior repair artifacts are preserved.

The synthetic fixture repair `phase4_repair_fixture_repair_1` was not accepted. Its smoke run passed, but the candidate sent a request to all five endpoints in every VU iteration instead of choosing one weighted operation. That violates the intended workload. Repair attempt 2 is pending. This synthetic fixture must not be counted as an AI-generated test trial or as a baseline performance run. Repair is not explicitly required by the provided Project 10 description, so it is secondary unless the professor's rubric requires it.

### 3.6 Human review

- `docs/HUMAN_REVIEW_TEMPLATE.md` provides a review record template.
- A completed candidate-specific human approval record and frozen/approved script copy have not yet been evidenced.
- The team must review the exact script hash used in its demo and record the reviewer, decision, date, findings, and final approved file/hash. Do not claim human approval until a team member actually completes the review.

### 3.7 AI/manual comparison

- `k6/baseline/load.js` is the hand-written comparator for `k6/ai-generated/load_zero_shot_01.js`.
- Its traffic weights were aligned to the AI candidate before the comparison.
- The original scripts have a six-minute profile and no think time. Running them produced very large response volume, so they were not used for the safer repeated comparison.
- `k6/comparison/ai-load-paced.js` and `k6/comparison/manual-load-paced.js` are separate evaluation copies. Both use the same operations/weights, checks, thresholds, short stages, maximum 5 VUs, and a one-second pause after each iteration. The original AI/baseline scripts were left unchanged.
- `tools/run_comparison.ps1` inspects both comparison copies, then runs them in the chosen order. It writes separate machine-readable summaries and console transcripts under `results/comparison/`. Use `-Order ai-first` and `-Order manual-first` to record the two orders.

### 3.8 Logs, results, and reports

- `prompt-log.jsonl` is intended to be append-only and records generation/validation attempts. Do not rewrite historical entries to improve metrics.
- `results/smoke/` contains smoke console transcripts and k6 result exports.
- `results/comparison/` contains original high-volume comparison artifacts and the two paced comparison pairs.
- `docs/EVALUATION_V0.md` contains the measured results and caveats.
- `docs/PROJECT_PLAN.md` contains the roadmap.
- `docs/PHASE4_RUNBOOK.md` contains user-run repair instructions.
- `phase-number.md` contains the detailed phase-by-phase handoff.

---

## 4. Work completed and evidence

### System and profile setup

- The professor approved the Member Service API as the system under test.
- A plan with five profiles and parameter justifications exists.
- A schema and semantic validator are integrated into the deterministic renderer.
- Five deterministic profile scripts were generated.
- All five passed `k6 inspect` in the recorded validation.
- The smoke profile was run by the user and displayed passing thresholds: 2,039 checks, 0 HTTP failures, p95 142.23 ms, exit/smoke success. It received 862 MB in about one minute.

### Direct AI script validity

- Four direct LLM-generated scripts have historical records.
- Recorded first-attempt validity is 2/4 (50%).
- Two candidates that initially had invalid first-try records later passed current syntax/policy/smoke revalidation. This does not retroactively change the original 2/4 rate.

### Original unpaced baseline comparison

One six-minute AI-first pair was run on 2026-12-01, with a maximum of 25 VUs:

| Run | Requests | Throughput | p95 | HTTP failures | Checks | Data received |
|---|---:|---:|---:|---:|---:|---:|
| AI candidate | 130,534 | 362.53 req/s | 159.06 ms | 0 | 100% | 54 GB |
| Hand-written | 155,280 | 431.27 req/s | 142.15 ms | 0 | 100% | 63 GB |

Both console outputs displayed thresholds as passed and the user recorded exit code 0. The pair was sequential, unpaced, and very high volume. Treat it as historical observation, not a conclusive comparison. Its older summary JSON has inconsistent threshold fields; preserve those files and rely on the recorded console/exit code rather than altering historical data.

### Two completed paced comparison pairs

Both pairs used the same two-minute profile, a maximum of 5 VUs, and one-second pacing, with the same endpoint mix/checks/thresholds. Both console runs in each pair showed passing thresholds, 100% checks, zero HTTP failures, and exit code 0.

| Pair order | AI requests | AI throughput | AI p95 | AI data | Manual requests | Manual throughput | Manual p95 | Manual data |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| AI first (`20261201-223348`) | 342 | 2.8338 req/s | 94.75 ms | 152 MB | 342 | 2.8334 req/s | 92.34 ms | 143 MB |
| Manual first (`20261201-224459`) | 341 | 2.8385 req/s | 87.78 ms | 133 MB | 340 | 2.8253 req/s | 162.55 ms | 130 MB |

The new machine-readable summary files agree with the console on metrics and checks but do not contain a separate threshold-status object in these actual outputs. The console threshold table and process exit code are the recorded threshold evidence.

**Interpretation:** throughput was nearly identical across all four runs (about 2.825–2.839 req/s). p95 varied with the run order; the manual script was close to AI in the AI-first pair but had a much higher p95 when it ran first. These results do not establish a winner. Report the individual runs and order variability. A third pair is optional if the team wants more evidence or the professor expects stronger repetition.

### Later invalid attempts

- `20261201-232810`: interrupted after the AI script began; only 12 AI requests were recorded and no manual summary exists.
- `20261207-201117`: both scripts exited 99; each recorded 345 requests, 100% HTTP failures, zero data received and zero successful checks. Treat this as an API availability failure, not a performance measurement. The exact connection error is not present in the saved summary.
- `20261207-201543`: manual-first attempt; both scripts exited 99, with all 345 requests failing and no data received.

The comparison runner now performs a GET `/members/1` preflight before generating load, saves each k6 console stream to a separate log, and stops the pair after a nonzero k6 exit. These safeguards were added after the failed attempts.

---

## 5. Current status

### Completed for the core Project 10 workflow

- Approved system under test.
- Five-profile plan with justifications.
- JSON Schema and API-aware plan validation.
- Deterministic generation of five k6 profile scripts.
- Direct LLM script-generation experiment and historical first-attempt metric.
- k6 syntax validation and a user-run successful smoke test.
- Two matched AI/manual comparison pairs run in opposite order.
- Prompt journal, results artifacts, README, project plan, evaluation notes, and repair runbook.

### Remaining essentials

1. Complete a human review record for the exact candidate/script used in the presentation and note its hash.
2. Finalize the report/evaluation: explain first-attempt validity, the two successful comparison pairs, failed attempts, p95 variability, throughput similarity, local environment, limitations, and why no winner is claimed.
3. Verify `openapi.json` against the running service's Springdoc output, especially the manually added pagination route, if this has not already been done.
4. Prepare the reproducible demo/presentation using `docs/FINAL_DEMO_CHECKLIST.md`: request/AI plan -> validation -> generated profile/script -> k6 run -> results -> critical evaluation.
5. Make sure the README commands and paths reflect the current repository, and keep credentials out of examples/logs.

### Secondary/optional work unless the rubric requires it

- Complete synthetic fixture repair attempt 2 and verify the two-attempt cap.
- Add Docker Compose, deterministic reset/seed, container resource limits, and CPU/memory telemetry.
- Run a third or additional paired comparison for stronger statistics.
- Generalize the generator to arbitrary APIs or add multi-agent orchestration.
- Execute more stress/spike/soak tests. Do this only if machine/database capacity and data safety are established.

---

## 6. Reproduction commands

Run commands from the repository root in PowerShell. Start PostgreSQL and the Member Service first, and use local credentials through the environment without committing secrets.

Check/render the plan and deterministic scripts:

```powershell
python tools/validate_plan.py
python tools/generate_k6.py
.\tools\validate_k6.ps1
```

Run the deterministic smoke profile:

```powershell
.\tools\run_k6.ps1 -Profile smoke
```

The two paced AI/manual pairs have already been run. To reproduce them, run each order and retain its transcript and summary artifacts:

```powershell
.\tools\run_comparison.ps1 -Order ai-first
.\tools\run_comparison.ps1 -Order manual-first
```

Do not repeat the original six-minute unpaced comparison profile as-is; it transferred 54–63 GB per run. The paced copies transferred 130–152 MB per run.

---

## 7. Evidence and claim rules

- Keep original run artifacts and append to prompt logs; do not rewrite historical results.
- Distinguish deterministic plan rendering from direct LLM JavaScript generation.
- Keep first-attempt validity separate from later successful revalidation.
- Do not count the synthetic fixture repair as an AI-generated test sample.
- Do not claim the AI script is faster or slower based on the two paced pairs; p95 varied with order and the sample is small.
- Treat the 2/4 first-attempt validity as a small historical sample, not a general model-quality estimate.
- Label the current measurements as local results under the documented machine/database/workload, not production SLA evidence.
- Do not claim a completed human review, controlled Docker environment, CPU/memory telemetry, or final project completion without those artifacts.
- Keep `.env` secret values private and `.env.example` placeholders only.

---

## 8. Primary reference documents

- `README.md` — setup and reproduction commands.
- `docs/EVALUATION_V0.md` — detailed metrics and evidence caveats.
- `docs/PROJECT_PLAN.md` — architecture and full phased roadmap.
- `docs/HUMAN_REVIEW_TEMPLATE.md` — review/freeze record template.
- `docs/PHASE4_RUNBOOK.md` — repair workflow instructions.
- `phase-number.md` — detailed phase-by-phase handoff.
