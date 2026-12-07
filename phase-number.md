# Project 10 — Phase-by-Phase Handoff for Claude

**Purpose:** This file is a continuation brief for another coding assistant. It records what exists, what has actually been demonstrated, what remains, and the exact next step. Read this together with `README.md`, `docs/PROJECT_PLAN.md`, `docs/EVALUATION_V0.md`, `docs/CLAUDE_HANDOFF.md`, and `docs/PHASE4_RUNBOOK.md`.

**Project:** AI-assisted performance-test generation, Project 10, scoped to the Spring Boot Member Service in this repository.

**Status snapshot date:** 2026-12-01.

**Repository root:** `C:\Users\ASUS\Documents\workspace-spring-tools-for-eclipse-5.0.1.RELEASE\member-service-perf`.

**Important collaboration preference:** The user wants the assistant to inspect and modify project files, but to tell the user when commands, API calls, or tests need to be run. Do not run the Spring service, k6 against the API, smoke tests, performance profiles, or hosted LLM requests on the user's behalf unless explicitly asked. Provide PowerShell commands and interpret output the user shares. Reading project files and making ordinary workspace edits is okay.

---

## 1. Goal and intended architecture

Build a reproducible workflow for one selected API that accepts:

1. An OpenAPI specification (currently `openapi.json`, intended to come from Springdoc).
2. A natural-language performance-test request.
3. Environment assumptions such as expected users, SLA/latency targets, hardware limits and test-data rules.

The workflow should create a structured performance plan, validate it, generate one k6 script per profile, statically validate each script, run a low-load smoke test, repair failures at most twice, require human review before full performance execution, collect measurements, compare an AI-generated script with a hand-written baseline, and report AI quality separately from API performance.

The current implementation is scoped to **this Member Service**, not arbitrary APIs. General arbitrary-API support is an optional extension unless the professor's rubric says otherwise.

Intended flow:

```text
OpenAPI + natural-language request + environment facts
  -> structured plan (JSON Schema + semantic validation)
  -> deterministic k6 profile scripts and/or direct LLM script candidates
  -> syntax and policy checks
  -> low-load smoke validation
  -> at most two immutable repair attempts when required
  -> human review and frozen approved script
  -> controlled execution against API + PostgreSQL
  -> k6 metrics and host/container resource data
  -> repeated AI-versus-manual baseline evaluation
  -> report, demo, prompts, scripts and run artifacts
```

---

## 2. Executive status

There is a functioning **V0** plus experimental additions. The full project is **not complete**.

| Phase | Work state | What can currently be claimed |
|---|---|---|
| 0 — Scope | Established for target selection | User confirms the professor approved the Member Service as the system under test. Read-only V0 workload and five profiles are documented; final environment assumptions still need recording. |
| 1 — Reproducible system under test | Partial | A local Spring Boot + PostgreSQL setup has run. A fully controlled Docker Compose environment, resource limits and deterministic reset procedure are not established. |
| 2 — Plan and validation | Implemented baseline; needs validation coverage | Saved plan, JSON Schema and semantic validator exist and are integrated into deterministic rendering. Valid/invalid fixture coverage and authoritative OpenAPI sync still need user execution/review. |
| 3 — Script generation | Implemented baseline | Five deterministic profiles exist. Direct LLM/import candidate generation is implemented experimentally. Keep these two methods distinct in results. |
| 4 — Validation and repair | In progress | Deterministic syntax validation and a real smoke have passed. Existing direct candidates were later revalidated. A synthetic Groq repair attempt failed the new workload policy and repair 2 is pending. |
| 5 — Human review and freeze | Not complete | A review template exists. No completed candidate-specific approval/frozen script record is evidenced. |
| 6 — Measured execution | Partial; comparison runs captured | Smoke and two paced AI/manual pairs ran locally with passing console thresholds, 100% checks and zero HTTP failures. No CPU/memory telemetry; the original unpaced runs transferred 54–63 GB. |
| 7 — Baseline and evaluation | Comparison demonstrated; conclusion limited | Two paced pairs ran in opposite orders. Throughput was nearly equal, but p95 varied with run order, so no winner is established. Results are documented; more repeats are optional if a stronger conclusion is needed. |
| 8 — Final report/demo/reproducibility | In progress | README, plan, runbook, evaluation and handoff docs exist. Final reproducibility pass, report/demo and evidence consolidation remain. |

Do not state that the full project is finished. A reasonable current characterization is: **working V0 with two paired AI/manual comparisons complete; final evaluation, human review, report/demo and reproducibility remain. Synthetic repair is pending but secondary unless required by the rubric.** Exact percentage depends on the grading rubric; do not invent precision.

### Minimum essentials from the professor's catalogue (prioritize these)

The catalogue's common required deliverables and Project 10 description should govern scope. Finish these before optional infrastructure or advanced workflow work:

1. **Approved system under test:** the user confirms the professor approved the Member Service API. Keep its API specification and actual service behavior aligned.
2. **AI genuinely proposes the performance test:** provide API context plus a clear natural-language performance request/environment assumptions; generate executable k6 script(s) and load profiles. Preserve justifications for VUs, ramp/stages, duration and thresholds. The project already has a saved five-profile plan and deterministic renderer; the direct LLM script workflow is an experimental additional path. Make the AI contribution and the chosen end-to-end path clear in the demo/report.
3. **Run the generated output in k6:** show at least a safe smoke execution and a representative load execution with saved console/summary/raw artifacts. Run stress/spike/soak only if capacity and data safety are understood; do not create unnecessary heavy runs merely to tick names in a list.
4. **Quantitatively evaluate AI output:** report first-attempt validity (the current historical direct-script result is 2/4, with the small-sample caveat), and compare execution results. Two paced AI/manual pairs have now run in opposite orders. Throughput is nearly equal, but p95 varied substantially with order; report the individual runs and do not claim a winner. Keep script-quality metrics separate from API-performance metrics.
5. **Keep the prompt journal:** retain prompt, model/provider, candidate, validations and outcomes while redacting all secrets. `prompt-log.jsonl` is intended to be append-only.
6. **Reproducible Git/README + demo/presentation:** document the shortest clean reproduction path and demonstrate generation, execution, metrics, limitations and one model error or failure if available. The catalogue explicitly expects a final presentation and demonstration of the evaluation.

**Defer unless the professor specifically requires them or time remains:** arbitrary-API generalization, multi-agent orchestration, Docker Compose/resource dashboards, elaborate automatic repair, large stress/soak campaigns, broad CI integration, and extra endpoints such as pagination. Repair is useful evidence but not listed as a mandatory Project 10 deliverable in the provided catalogue. Do not let repair 2 block completing the core run/evaluation/report if repair is outside the rubric; document its current status honestly.

**Essential completion gap today:** the project has the approved system, V0 profile/scripts, prompt records, validation evidence, a successful smoke run, and two paced AI/manual pairs in opposite orders. The main remaining essentials are to finalize the evaluation narrative, complete a real human review record, verify the OpenAPI input as needed, and prepare the reproducible demo/presentation. A third pair is optional; synthetic repair attempt 2 and Docker infrastructure are secondary unless required by the rubric.

---

## 3. Phase-by-phase work and remaining steps

### Phase 0 — Select scope and experiment assumptions

**Done/documented**

- The system under test is the repository's Spring Boot Member REST API.
- The initial workload is five read-only operations: member by ID, CIN, email, students by supervisor, and list members.
- Profiles include smoke, load, stress, spike and soak.
- Mutating operations are excluded from the initial performance workload to protect seeded records.
- The project plan explains that thresholds and expected traffic are experimental assumptions until justified.

**Still to do**

- The professor approved this API as the system under test. Confirm whether Docker/repair/repeated baselines are required only if the rubric is unclear.
- Record realistic user counts, SLA targets, workload assumptions, host limits and endpoint/data restrictions.
- Keep the initial scope fixed for the comparison; treat pagination (`/members/page`) as a separate API experiment.

**Evidence/files**: `README.md`, `docs/PROJECT_PLAN.md`, `docs/EVALUATION_V0.md`.

### Phase 1 — Make the system under test reproducible

**Done/evidenced**

- The user ran the Member service locally on port 8000 with PostgreSQL database `membre_perf` (reported PostgreSQL 18.1).
- Spring Boot started and the seed initializer reported data already present.
- Existing scripts/docs use the local API and database for k6.
- The root `.env.example` was changed to Groq placeholders and must contain placeholders only; actual `.env` is intended to remain ignored by Git.

**Still to do**

- Verify the current API config and service startup procedure without exposing passwords.
- Establish a deterministic database seed/reset process and document how to restore the known dataset.
- Decide whether Docker Compose with health checks and resource limits is required by the professor. It is not currently a complete, proven setup.
- Pin and record Java, Spring Boot, PostgreSQL, Python and k6 versions for final runs.
- Confirm `.env.example` has no secrets and `.env` remains ignored. Never paste keys/passwords into the chat, prompt logs or committed files.

**Evidence/files**: `src/main/resources/application.properties`, `src/main/java/`, `.env.example`, `.gitignore`, `README.md`.

### Phase 2 — Plan and validate test profiles

**Implemented**

- Saved profile plan is under `ai/output/profiles_v1.json`.
- Versioned JSON Schema exists at `ai/schemas/test-plan.schema.json`.
- Semantic/API-aware validator exists at `tools/validate_plan.py`.
- `tools/generate_k6.py` validates plan data before deterministic rendering.
- Five generated profiles are present under `k6/generated/`.

**Still to do**

- User should run `python tools/validate_plan.py` and retain the output as evidence.
- Add/use valid and invalid fixtures proving the schema and semantic rules reject malformed profiles, unknown operations and invalid weights/durations.
- Refresh `openapi.json` from the running Springdoc endpoint (commonly `/v3/api-docs`) and compare it to the current controller, especially the experimental pagination route. The project notes say the spec was manually synchronized because the app was unavailable for live export; do not call it authoritative until checked.
- Make sure profile traffic weights, thresholds, operation IDs and stage durations match the accepted assumptions and validator.

**Evidence/files**: `openapi.json`, `ai/schemas/test-plan.schema.json`, `ai/output/profiles_v1.json`, `tools/validate_plan.py`, `tools/generate_k6.py`.

### Phase 3 — Generate k6 scripts

**Implemented**

- Deterministic rendering creates one script for each of smoke/load/stress/spike/soak under `k6/generated/`.
- Direct LLM/import generation exists in `tools/generate_with_llm.py`; attempts and candidate scripts are kept under `ai/output/script_attempts/` and `k6/ai-generated/`.
- The implementation supports provider options including Groq, Anthropic, Gemini and import mode. The user chose Groq (`openai/gpt-oss-120b`) for continued hosted calls.
- The AI may generate a script directly, while the deterministic V0 path generates JavaScript from a saved plan. These are different experimental paths and must not be conflated in evaluation.
- Prompt/attempt traceability uses `prompt-log.jsonl` and other prompt artifacts. Keep logs append-only and scrub secrets.

**Still to do**

- Review candidate output against the current OpenAPI spec, traffic profile, valid seeded data, read-only requirement and operation-mix requirement.
- Record model/settings, generation latency/cost if available, candidate hash, and the exact input plan/spec for each trial.
- Keep generated candidates distinct from human-approved scripts.

**Evidence/files**: `tools/generate_with_llm.py`, `tools/generate_k6.py`, `ai/prompts/`, `ai/output/script_attempts/`, `k6/generated/`, `k6/ai-generated/`, `prompt-log.jsonl`.

### Phase 4 — Validate and repair scripts (CURRENT ACTIVE PHASE)

#### Work already demonstrated by the user

- `tools/validate_k6.ps1` ran on 2026-12-01 and reported all five deterministic profile scripts passed `k6 inspect` (5/5, 100%). This proves syntax/initialization only; not API reachability or correctness.
- The user ran the generated smoke profile against the local API. Reported result: 2,039 checks, 100% checks passed, zero failed HTTP requests, k6 exit/smoke success, p95 142.23 ms, and the displayed thresholds passed. Artifacts were saved under `results/smoke/`; transcript path reported as `results/smoke/phase4-20261201-212515-console.txt` and raw/summary data under timestamped folders.
- The smoke transferred 862 MB in about one minute despite low VUs. Earlier smoke also transferred about 1 GB. Treat response volume as a workload concern and avoid assuming that this is representative production traffic.
- Direct candidates `stress_zero_shot_01` and `smoke_zero_shot_04` were later tested by the user with `tools/prepare_repair.py`; both passed current syntax/policy/smoke checks, so no repair prompt was needed. Their historical `first_try_valid` values remain unchanged. Do not rewrite old outcome records.

#### Current synthetic fixture repair state — exact

- Fixture source: `ai/fixtures/repair_demo/` (deliberately invalid/read-only test input; not a real AI generation sample).
- Repair 1 ID: `phase4_repair_fixture_repair_1`.
- The user ran `tools/prepare_repair.py`, obtained a repair prompt, then applied the Groq result with model `openai/gpt-oss-120b`.
- Saved candidate: `k6/ai-generated/phase4_repair_fixture_repair_1.js`; repair artifacts are under `ai/output/repair_attempts/phase4_repair_fixture_repair_1/`.
- Groq repair 1 output reported `Repair static checks passed: False` and `Repair fully valid (including smoke): False`; result saved in `result.json`.
- The candidate passed `k6 inspect` and the short smoke reported in the saved result: 1,025 requests, 100% checks, zero failed requests, exit code 0. However, it makes five endpoint calls per VU iteration by looping through the operation set. Required workload model is **exactly one weighted endpoint request per iteration**, matching the plan. The smoke pass does not make this candidate acceptable. The run transferred about 503 MB.
- An old static path scanner also flagged `/,`, apparently due to a false positive. The scanner has been narrowed to inspect path literals. A new `one_request_per_iteration` policy check was added to catch HTTP requests inside loops. Repair prompt now explicitly tells the model to make one weighted operation choice per iteration and includes operation weights.
- `tools/revalidate_repair.py` was added/updated to rerun local `k6 inspect`, re-evaluate static policy, and reuse prior smoke evidence without contacting Groq or sending new HTTP smoke traffic. It should report the path check now and catch the loop violation. It writes a new revalidation artifact and does not mutate the original result.
- **Repair 1 is rejected/not accepted. Repair attempt 2 is pending.** Do not count this fixture attempt as an AI-generated test trial or performance comparison result.

#### User's next commands (run in PowerShell at repository root)

1. Re-evaluate the saved repair 1 candidate. This is local inspect + saved evidence reuse, no LLM/API smoke request:

   ```powershell
   python tools/revalidate_repair.py --repair-id phase4_repair_fixture_repair_1
   ```

   Expect the corrected path scanner to stop treating `/,` as a path, while the loop policy rejects the five-request iteration. Share the output if it differs.

2. Prepare repair 2 from repair 1 with no additional HTTP smoke traffic:

   ```powershell
   python tools/prepare_repair.py --attempt-dir ai/output/repair_attempts/phase4_repair_fixture_repair_1 --smoke-seconds 0
   ```

   It should generate repair ID `phase4_repair_fixture_repair_2` and save its prompt under `ai/output/repair_attempts/phase4_repair_fixture_repair_2/prompt.md`.

3. Use Groq for repair 2 and run only the configured short 10-second smoke:

   ```powershell
   python tools/apply_repair.py --repair-id phase4_repair_fixture_repair_2 --provider groq --model openai/gpt-oss-120b --smoke-seconds 10
   ```

   This makes a hosted Groq request and a local API smoke run. User should run it. Acceptance requires syntax, policy, one-request-per-iteration, planned stages/thresholds, operation coverage, and smoke validation all to pass. If it fails, do not attempt a third repair; the cap is two. Save and report the failure evidence.

**Phase 4 implementation files**: `tools/prepare_repair.py`, `tools/apply_repair.py`, `tools/repair_k6.py`, `tools/revalidate_repair.py`, `tools/generate_with_llm.py`, `docs/PHASE4_RUNBOOK.md`.

### Phase 5 — Human review and freeze

**Done**: Review template exists at `docs/HUMAN_REVIEW_TEMPLATE.md`.

**Not done**

- Select the candidate that will represent the AI load profile and the matching manual baseline.
- Review endpoint paths/methods, test data, one-request iteration behavior, relative mix, stages, thresholds, read-only safety, and script diff.
- Have a real team member record reviewer identity, decision, comments, and active review/correction time. Do not fabricate the review or treat an AI response as approval.
- Record the approved file hash and freeze the exact reviewed script in a clear approved location (for example `k6/approved/`). Keep original generated artifacts immutable.
- Only reviewed/frozen scripts should be used for full-load experiments.

**Evidence/files**: `docs/HUMAN_REVIEW_TEMPLATE.md`, candidate scripts under `k6/ai-generated/`, eventual approved script/review record.

### Phase 6 — Controlled execution and measurements

**Existing evidence**

- Smoke run and historical load/profile artifacts exist under `results/`.
- Current direct AI smoke evidence above is local and preliminary.

**Remaining**

- Check console exit status, k6 summary thresholds and raw exports together. The project documents that some older summary artifacts have threshold outcomes inconsistent with displayed percentiles; retain as history, investigate, and do not claim them as verified successes.
- Define a safe order: smoke, normal load, and only then stress/spike/soak after capacity and DB safety review. Do not begin heavy tests blindly.
- Run scripts with identical API build, database seed, host/resource limits, k6 version, duration, and workload.
- Save a unique run folder with command, profile, API/build, script SHA, Git revision, seed/reset state, versions, host limits, exit code, console transcript, summary and raw JSON.
- Capture CPU/memory data (Docker stats if containerized or a documented equivalent) with timestamps.
- Consider repeat trials and preserve each raw run; do not overwrite previous artifacts.
- Investigate the very large response sizes (862 MB in 60 seconds, 503 MB in a short repair smoke) and add realistic pacing/think time or response-size controls only if consistent with the experiment requirements. Then keep the same workload for AI/manual comparisons.

### Phase 7 — Manual baseline and evaluation

**Implemented**: `k6/baseline/load.js` is a hand-written comparator matching the AI load profile across the same five read operations, mix, stages and thresholds. The user ran two paced pairs on 2026-12-01, once AI-first and once manual-first. All four runs passed console thresholds/checks with exit code 0. Exact results and artifacts are recorded in `docs/EVALUATION_V0.md`.

**Not demonstrated**

- The original unpaced pair moved 54–63 GB per run, so it remains historical and should not be repeated as-is.
- Two safer, matched two-minute pairs were run in opposite orders. They use at most 5 VUs and one second of pacing; all console thresholds/checks passed. The machine-readable summaries contain metrics/checks but no separate threshold status object.
- Throughput was about 2.825–2.839 req/s across runs. p95 shifted from 87.78–94.75 ms for AI and 92.34–162.55 ms for manual, with the largest shift tied to run order. Do not claim a winner from this sample. Report each run and the variability; add a third pair only if required or useful.
- Complete the evaluation write-up with p95, request rate, HTTP failure rate, checks and received data. CPU/memory telemetry is optional unless the professor's rubric requires it. Keep AI script-quality metrics separate from API runtime performance.
- Include plan validity, first-attempt syntax pass, first-run executable rate, repair success/attempt count, operation coverage, error categories, human review time, and provider latency/cost when data exists.
- Keep the synthetic repair fixture out of the generation denominator.
- Use saved evidence only. Clearly label small sample sizes, unpaced workloads, API-specific scope and run-to-run noise.

### Phase 8 — Report, demo and reproducibility

**Existing materials**: `README.md`, `docs/PROJECT_PLAN.md`, `docs/EVALUATION_V0.md`, `docs/CLAUDE_HANDOFF.md`, `docs/PHASE4_RUNBOOK.md`, prompt logs and output artifacts.

**Remaining**

- Update docs with repair 2's actual result when the user runs it; keep dates, attempt IDs and caveats accurate.
- Finish/report all required phases according to the professor's rubric. Prepare a demo: prompt/request -> valid plan -> generated script -> validation/repair -> human review -> controlled execution -> evaluation.
- Make a clean reproduction pass from documented commands without deleting or resetting valuable historical user artifacts.
- Keep prompt logs append-only, remove/redact credentials, and label provider call vs imported response correctly.
- Include limitations and justify optional/unimplemented Docker, resource telemetry or generalized API support against the course requirements.

---

## 4. Important measured facts and interpretation

1. Deterministic profile syntax validation: 5/5 `k6 inspect` passes on 2026-12-01. Syntax only.
2. User's generated smoke: 2,039 checks, all passed; zero HTTP failures; p95 142.23 ms; thresholds shown as passed; 862 MB received in about one minute. This is a local run, not an SLA guarantee.
3. Earlier direct-generation journal: four candidates and historically recorded `first_try_valid` 2/4 (50%); later successful revalidation of two candidates must not rewrite that first-attempt metric.
4. Repair fixture Groq repair 1: smoke technically passed but workload policy failed (five calls per iteration), plus old path scanner false positive. Not accepted and not an AI-generation success.
5. Two paced AI/manual pairs have been run in opposite orders. All console thresholds passed; new summaries agree on metrics/checks. Results show nearly equal throughput but order-sensitive p95, so there is no supported winner claim.
6. Some historical result summaries may disagree with displayed threshold/percentile values. Keep them, investigate, and avoid making unsupported claims.

---

## 5. Repository and safety instructions for Claude

- Start with `git status --short` and inspect files; this working tree has many existing uncommitted user/project changes and backups. **Do not reset, clean, checkout, delete, or overwrite them.**
- Read the current docs and code before changing behavior. Some documentation and artifacts may have evolved; this handoff is a snapshot.
- Do not reveal `.env` contents. Never put API keys/passwords into prompts, generated artifacts, command output, README, or Git. `.env.example` should use placeholders only.
- A Gemini-looking credential had been accidentally placed in `.env.example` and has been removed in the current workspace. If that was a live key, the user should revoke/rotate it through Google AI Studio; removing the text is not revocation. Do not copy the credential into any response or artifact.
- User prefers to run server/API/k6/test/LLM commands locally. Do not initiate paid Groq or other hosted model calls without their explicit request. Give exact commands and wait for their output.
- Do not use stress/soak profiles until load limits and data safety are confirmed.
- Preserve append-only `prompt-log.jsonl`; do not edit historical metrics to make them agree with new checks. Add new run/revalidation records instead.
- Do not claim human review, Docker reproducibility, statistical certainty, or project completion unless corresponding saved evidence exists. The two-pair comparison is preliminary and shows run-order variability.
- After implementation edits, distinguish code changes from checks. The assistant has not run project tests or API tests for the changes described here; user should run the prescribed checks.

---

## 6. Immediate next action

The two paced comparison pairs are complete. The essential next work is to finalize the evaluation narrative in docs/EVALUATION_V0.md, complete a human review record for the exact script used in the demo, verify the OpenAPI input if it has not been regenerated from the running service, and prepare the final reproducible demo/presentation.

A third paired comparison is optional: the two pairs used opposite order but showed p95 variation. Run another pair only if time allows or the professor expects stronger evidence. Do not repeat the original six-minute unpaced profile. Synthetic repair attempt 2 remains secondary unless the rubric requires repair behavior.

**Current state in one sentence:** V0 and two paced AI/manual pairs are complete; report/demo and human review remain, and the comparison shows similar throughput but order-sensitive p95 rather than a clear winner.
