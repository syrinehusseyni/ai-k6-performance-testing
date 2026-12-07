# Project 10: AI-Assisted Performance Test Generation

## 1. Objective

Build and evaluate a reproducible workflow that accepts an API specification, a natural-language performance-test request, and environment facts; uses an AI model to plan and generate k6 tests; validates and repairs generated scripts; runs reviewed tests against the Member Service API; and compares the AI-generated tests with a hand-written baseline.

The project is scoped to the Spring Boot Member Service API in this repository. Supporting arbitrary APIs is an optional extension, not a core requirement.

## 2. End-to-end architecture

```text
OpenAPI spec + natural-language request + environment facts
                         |
                         v
[1 Planner] -> structured plan -> schema and semantic validation
                         |
                         v
[2 Generator] -> one k6 script per selected profile
                         |
                         v
[3 Automatic validation] -> syntax check -> low-load smoke run
                         |                         |
                       pass                     failure
                         |                         v
                         |                 [4 Repair, max 2 attempts]
                         |                         |
                         +-----------<-------------+
                         v
[5 Human review] -> review diff, decision and correction time -> frozen script
                         |
                         v
[6 Execution] -> k6 -> Spring Boot API -> PostgreSQL
                 Docker Compose, limits, known seed data, reset procedure
                         |
                         v
[7 Measurements] -> k6 summaries/JSON + container CPU and memory
                         |
                         v
[8 Evaluation] -> AI vs handwritten baseline, metrics, error taxonomy, effort
                         |
                         v
             Report, prompt log, scripts and results
```

The model proposes plans and code. Schema checks, script checks and recorded human review determine what is eligible to run. Performance execution should use the same API build, database seed, machine limits and workload for AI and baseline comparisons.

## 3. Current implementation status (2026-12-01)

| Project part | Status | Evidence / remaining gap |
|---|---|---|
| Scope and target API | Implemented for the Member Service only | Scope is documented; arbitrary API support is intentionally outside current scope. |
| API specification | In progress | `openapi.json` now includes `/members/page`, manually synchronized because the API was unavailable for live springdoc export. Regenerate and compare from the running app before treating it as authoritative. |
| Planner output and deterministic renderer | Implemented baseline | Saved plan and five generated k6 profiles exist. `ai/schemas/test-plan.schema.json` and `tools/validate_plan.py` validate shape and API-specific semantics before rendering. Add fixture-based checks and extend rules as requirements become clearer. |
| Direct LLM generation | Implemented experimentally | `tools/generate_with_llm.py` supports Groq, Anthropic, Gemini and import modes and logs attempts. Gemini support was added but has not been exercised with a real key/provider call. Only a small sample is recorded. |
| Automatic validation | Partial | All five deterministic profile scripts passed `k6 inspect` on 2026-12-01. A fresh 1-minute generated smoke passed all displayed thresholds (2,039 checks, 0 HTTP failures, p95 142.23 ms). The stress and `smoke_zero_shot_04` AI candidates later passed syntax, policy and short-smoke revalidation; neither needed repair. Use the synthetic fixture to exercise the failure branch. Older summary discrepancies remain unresolved. |
| Bounded automatic repair | Implemented; fixture repair attempt 2 is pending | Groq repair 1 passed k6 inspect and its smoke (1,025 requests, 100% checks, 0 failed requests, exit code 0), but the response loops through all five operations each iteration, violating the one-request traffic model and transferring 503 MB. An unrelated `/,` false positive was fixed in the path scanner. Static revalidation and the second capped repair attempt remain. Keep the fixture outside AI-generation metrics. |
| Human review and freeze | Partial | Review template exists; candidate-specific completed approval records and a frozen approved directory are still needed. |
| Controlled environment | Not implemented | Docker Compose limits, deterministic database reset/seed, and resource telemetry remain open. Existing measurements used a local setup. |
| Runtime measurements | Partial; core comparisons captured | The smoke and two paced AI/manual pairs passed console thresholds/checks with exit code 0. Some older summary exports remain inconsistent and should be labelled historical; CPU/memory telemetry and stronger repetition are optional unless required by the rubric. |
| Hand-written baseline | Two paced pairs captured; comparison demonstrated, conclusions limited | AI-first and manual-first pairs both passed console thresholds/checks with zero failures and exit codes 0. Throughput stayed around 2.83 req/s, but p95 changed with run order, so no performance winner is established. Record the sample limits in the report; further paired repetitions are optional if time/resources permit. |
| Evaluation/report | Partial | `docs/EVALUATION_V0.md` records AI validity and two opposite-order paced baseline pairs. It must now clearly explain p95 variability, small sample size, repair limitations, human review effort, and remaining constraints in the final presentation/report. |

The repository therefore has a working V0 and experimental extensions, but the full project is not complete. Do not describe the historical baseline-load row as a hand-written comparator run; its script identity is not established in the saved artifacts.

## 4. Phased realization plan

### Phase 0 — Freeze scope and define the experiment

**Work**

- Confirm with the instructor that this API is an acceptable system under test.
- Freeze the initial endpoint scope and five profile types.
- Record machine limits, Java/PostgreSQL versions, expected traffic, and realistic service targets. Treat targets as experiment assumptions until justified by requirements or instructor feedback.
- Decide which endpoints are read-only for repeatable load and define isolated records plus reset rules for writes.

**Deliverables**

- Scope and assumptions in this document or report.
- A stable list of API operations and test data IDs.

**Exit gate**: a teammate can describe exactly what is under test and how test data is restored.

### Phase 1 — Make the system under test reproducible

**Work**

- Create Docker Compose services for the API and PostgreSQL, with explicit image/build versions, health checks, configuration through environment variables, and resource limits.
- Make database initialization deterministic: schema migration/creation, seed dataset, and a documented reset command.
- Ensure tests do not delete or mutate shared seed records. Prefer read-only profiles first; use a reserved write-test dataset when writes are needed.
- Keep credentials out of Git and provide an example environment file with placeholders only.

**Deliverables**

- `docker-compose.yml` and container build configuration as needed.
- Reproducible seed/reset scripts and environment example.
- Documented start, health-check and reset commands.

**Exit gate**: a clean start/reset produces the same known API data and the API health check succeeds.

### Phase 2 — Specify and validate planner output

**Work**

- Define a versioned JSON Schema for the test plan.
- Require profile name, purpose, stages, traffic mix, thresholds and parameter justifications.
- Include operation IDs and methods from the OpenAPI document; reject unknown operations and invalid percentages or durations.
- Validate that traffic percentages total 100%, profile stages are coherent, thresholds have units, and soak duration stays within the agreed limit.
- Save the planner prompt, model/version/settings, raw response, validation result and accepted plan.

**Deliverables**

- `ai/schemas/test-plan.schema.json`.
- Plan validator and at least one accepted plan fixture.
- Planner prompt and prompt-log record.

**Exit gate**: valid plan is accepted; malformed JSON and semantically invalid plans are rejected with useful errors.

### Phase 3 — Generate one k6 script per profile

**Work**

- Define the generator prompt using the validated plan, OpenAPI spec, API base URL and test-data rules.
- Generate a script per profile, with profile stages, traffic mix, response checks and thresholds reflected in k6 options.
- Keep generated output separate from human-approved/frozen scripts.
- Ensure writes are either excluded from initial runs or use unique data and cleanup that cannot affect seed records.

**Deliverables**

- Generator prompt/template.
- `k6/generated/` output area and a small representative generated script for each profile.
- Metadata linking each script to its plan and generation attempt.

**Exit gate**: scripts correspond to the plan and only call documented endpoints with valid request data.

### Phase 4 — Automatic validation and bounded repair

**Work**

- Run a k6 syntax/parse check before any API execution.
- Run a short, low-VU smoke validation against the local test environment.
- On failure, pass the script, validator output and relevant API facts to the repair prompt.
- Allow at most two repair attempts. Preserve every version and error; never overwrite the initial output.
- Record first-attempt validation separately from repaired success.

**Deliverables**

- Validation/repair runner and machine-readable attempt records.
- Error categories such as malformed script, wrong endpoint/method, invalid data, bad checks, and profile mismatch.

**Exit gate**: success and failure paths both produce traceable artifacts; repair stops after two attempts.

### Phase 5 — Human review and freeze

**Work**

- Show the generated script diff against the previous attempt or an empty baseline.
- Have a reviewer check endpoint correctness, data safety, workload settings and thresholds.
- Record reviewer, decision, requested changes, diff and active correction/review time.
- Freeze the reviewed script under version control with a link to its plan and generation record.

**Deliverables**

- Review record and frozen runnable script.
- Reproducible Git revision for each experiment.

**Exit gate**: only approved frozen scripts can enter full load execution.

### Phase 6 — Execute tests and collect measurements

**Work**

- Run in order: smoke, normal load, then stress/spike/soak after safe limits are established.
- Use the same container limits, seed state and run conditions for AI and baseline tests.
- Export k6 summary and raw JSON where practical; capture container CPU/memory with timestamped samples.
- Save run metadata: commit, plan/script IDs, date, profile, environment, reset state and command.
- Repeat runs enough times to distinguish consistent behavior from one-off noise; set the repeat count in the experiment protocol.

**Deliverables**

- `results/<run-id>/` containing summary, raw metrics, resource samples and metadata.
- One-command runner for setup/reset/run/export, with profile selection.

**Exit gate**: a second person can reproduce a run from the README and obtain the same artifact types.

### Phase 7 — Compare with a hand-written baseline and evaluate AI

**Work**

- Write a small reference k6 script/profile manually using the same API operations and workload.
- Compare only like-for-like runs: same profile, data, API build, hardware/container limits and measurement window.
- Report generation and repair quality separately from API performance.
- Analyze incorrect or unsafe model suggestions and identify where human review was needed.

**Core metrics**

- **Plan validity rate** = schema and semantic-valid plans / plans generated.
- **Script syntax pass rate** = scripts passing parse check on first attempt / scripts generated.
- **First-run executable rate** = scripts passing smoke without edits or repair / scripts generated.
- **Repair success rate** = scripts passing after repair / scripts sent for repair; also report number of attempts.
- **Operation coverage** = valid intended operations represented / operations required by the scenario.
- **Human effort** = review/correction minutes per script.
- **Performance** = p95 latency, request rate and failed-request rate (plus resource use).
- **Cost/latency of generation** where available from the chosen model provider.

**Deliverables**

- Evaluation table, charts where useful, error taxonomy and limitations.
- Baseline comparison under matching conditions.

**Exit gate**: conclusions are supported by saved run data and distinguish AI script quality from API performance.

### Phase 8 — Report, demo and final reproducibility pass

**Work**

- Complete README with prerequisites, environment setup, AI generation, validation/repair, review, run commands and results locations.
- Maintain append-only JSONL prompt/generation/review/run logs, with secrets removed.
- Prepare a demo showing a request, plan validation, script generation, a validation failure/repair example if available, human approval, a run and evaluation results.
- Document limits: one target API, selected workloads, machine constraints, model variability and run-to-run noise.

**Deliverables**

- README, prompt log, report, presentation/demo and tagged repository revision.

**Exit gate**: all required project artifacts are committed and the demonstration can be reproduced from a clean setup.

## 5. Suggested repository layout

```text
member-service-perf/
├── src/                         # Spring Boot system under test
├── openapi.json                 # Input specification
├── docker-compose.yml           # API and PostgreSQL test environment
├── ai/
│   ├── prompts/                 # Planner, generator and repair prompts
│   ├── schemas/                 # Versioned plan/output schemas
│   ├── output/                  # Raw model outputs, immutable per attempt
│   └── evaluation/              # Attempts, reviews and metric summaries
├── k6/
│   ├── generated/               # AI-produced scripts, before review
│   ├── approved/                # Reviewed/frozen scripts
│   └── baseline/                # Hand-written comparator
├── scripts/                     # Validate, seed/reset, run and collect helpers
├── results/<run-id>/            # Run output, environment metadata, resources
├── docs/                        # Plan, experiment protocol, report materials
├── prompt-log.jsonl
└── README.md
```

## 6. Cross-cutting rules

- **Traceability:** every output and run has IDs and references its inputs and Git commit.
- **Reproducibility:** pin tool/container versions and record environment settings.
- **Safety:** keep performance tests on the local/controlled target; cap VUs and duration; protect seed data.
- **Secrets:** never commit credentials or API keys; redact them from prompts and logs.
- **Fair evaluation:** do not compare runs with different workloads or environment settings.
- **Honest metrics:** report first-attempt outcomes before repair as well as final repaired outcomes.

## 7. Next milestones in order

1. Regenerate `openapi.json` from the running springdoc endpoint and verify the pagination route and response shape.
2. Preserve contradictory legacy summary files as historical; use the console threshold table/exit code and current metric/check exports for new runs. The smoke and paced comparison runs now provide current passing evidence.
3. Follow `docs/PHASE4_RUNBOOK.md` to exercise bounded repair (maximum two immutable attempts) with the synthetic invalid fixture and a saved Claude response; no hosted provider call is required, and the fixture must not be counted as an AI generation trial.
4. Review the candidates and save a completed review record; freeze the exact approved script hash before full execution.
5. Establish repeatable database seed/reset and controlled resource limits. Add container CPU/memory capture if Docker is part of the final experiment.
6. Two paced AI/manual pairs in opposite orders have been run. Report per-run variability and avoid a winner claim unless additional repeated evidence supports it; keep pagination experiments separate.
7. Complete evaluation: first-try validity, repair success, operation coverage, review effort, generation cost/latency, performance and error categories.
8. Reproduce the workflow from the README and prepare the final demo/report.

Do not begin heavy stress/soak execution until machine capacity and database/test-data safety are confirmed.
