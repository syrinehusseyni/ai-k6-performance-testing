# V0 Experimental Evaluation

Evidence captured: 2026-11-15 onward. Documentation reviewed: 2026-12-01.

## 1. Objective

Evaluate an AI-assisted workflow for generating executable k6 performance tests from structured performance-test profiles. The workflow uses an AI-generated plan, a deterministic Python renderer, k6 validation, and runtime measurements against a Spring Boot Member REST API.

## 2. System under test

- Application: Spring Boot Member REST API
- Base URL: http://localhost:8000
- Database: PostgreSQL, database `membre_perf`
- Dataset: 5,500 member records
- Workload: five read-only API operations:
  - Find member by ID
  - Find member by CIN
  - Find member by email
  - Find students by supervisor
  - List members

The generated V0 workload deliberately excludes create, update, and delete operations to preserve seeded data.

## 3. AI generation and validation

### Structured-plan generation

The saved AI plan defines five profiles: smoke, load, stress, spike, and soak. A deterministic Python renderer converts the plan into k6 JavaScript files.

The AI generated the structured plan, not the final JavaScript directly. This distinction is important when interpreting the results.

### Generated profile syntax validation

The initial validation report records:

| Metric | Result |
|---|---:|
| Generated profiles | 5 |
| First-attempt k6 inspect passes | 5 |
| First-attempt syntax/initialization pass rate | 100% |

This validates script syntax and initialization only. It does not establish endpoint correctness or successful runtime execution.

### Direct AI-generated scripts

Four API-generated scripts are recorded in `prompt-log.jsonl`.

| Run | Profile | k6 inspect | Recorded first_try_valid |
|---|---|---:|---:|
| smoke_zero_shot_04 | Smoke | Pass | No |
| smoke_zero_shot_05 | Smoke | Pass | Yes |
| load_zero_shot_01 | Load | Pass | Yes |
| stress_zero_shot_01 | Stress | Pass | No |

Recorded first-attempt validity: 2/4 (50%).

All four passed k6 inspection, but the journal's `first_try_valid` field records a separate validation outcome. The sample is small and should not be generalized to other models or prompts.

### Later revalidation of a historical candidate

On 2026-12-01, the user ran `tools/prepare_repair.py` against `stress_zero_shot_01` with the API online. The tool reported that the existing candidate passed current syntax, policy, and smoke validation, and correctly created no repair prompt. This is a later revalidation; it does not change the historical `first_try_valid=false` attempt record or the 2/4 first-attempt result. At the time of that run, the success path did not save a standalone validation record; `prepare_repair.py` has since been updated to persist future revalidation outcomes.

The user also revalidated `smoke_zero_shot_04`; it likewise passed current syntax, policy, and smoke validation, so no repair was needed. Its original historical first-attempt record remains unchanged. The updated helper saved `ai/output/validation_runs/smoke_zero_shot_04_validation_20261201T203135259821Z/validation.json`. The earlier stress revalidation preceded this persistence change, so it has no corresponding standalone validation JSON yet.

### Synthetic repair workflow exercise (not an AI quality result)

The user exercised the repair prompt with Groq on the synthetic `phase4_repair_fixture`. Groq returned a script that passed `k6 inspect` and a 20-second smoke with 1,025 requests, 100% checks, 0 failed requests, and exit code 0. It nevertheless sent all five GET requests in a loop on every VU iteration, rather than selecting exactly one operation according to the planned mix, and transferred 503 MB. The result must not be counted as a valid repaired workload or as a direct AI-generated attempt. An earlier static path scanner also falsely flagged `/,` from JavaScript regex syntax; route extraction has been corrected, and a request-inside-loop policy check was added. Revalidation against the saved smoke evidence and the second repair attempt are pending. Keep this synthetic fixture exercise separate from AI-generation metrics and API performance comparisons.

## 4. Runtime performance results

The following results were captured from completed k6 executions.

| Scenario | Requests | Throughput | Average latency | p95 latency | HTTP failures |
|---|---:|---:|---:|---:|---:|
| AI-generated load candidate | 61,008 | 98.05 req/s | 84.69 ms | 337.09 ms | 0.0082% |
| Stress | 103,350 | 215.23 req/s | 323.77 ms | 879.55 ms | 0% |
| Generated spike | 87,097 | 362.71 req/s | 116.64 ms | 327.54 ms | 0% |
| Generated soak | 224,376 | 415.50 req/s | 32.43 ms | 147.57 ms | 0% |

### Threshold evidence requires revalidation

The saved summaries report p95 values below the configured targets for load, stress, spike and soak, but their `http_req_duration.thresholds` entries say `false`. The load and stress summaries also show at least one failing check, despite rounded aggregate descriptions that can obscure it. The summary files do not establish why these values conflict. Therefore the p95 values below are observations only; **threshold success and clean exit status are not claimed** until fresh console output and summaries are captured together and reconciled.

The historical scripts have zero think time, which makes the workload unpaced. The large response volumes (roughly 25–92 GB in several saved runs) indicate that output/network cost is material. Treat these as local saturation-oriented measurements, not a realistic user arrival model.

## 5. Pagination comparison

A separate load experiment compared the original member-list endpoint with the paginated endpoint.

| Metric | Original endpoint | Paginated endpoint |
|---|---:|---:|
| Throughput | 98.05 req/s | 4,970.9 req/s |
| p95 latency | 337.09 ms | 5.97 ms |
| HTTP failures | 0.0082% | 0% |

Observed differences:
- Approximately 50.7 times the measured throughput.
- Approximately 98.2% lower p95 latency.

This is an observed comparison between separate test runs, not a controlled repeated experiment. Machine conditions and run-to-run variation may affect the results. The pagination experiment is a separate API performance comparison; it is not evidence that AI generation itself caused the improvement. The paginated route was added in Java and manually added to `openapi.json`; regenerate the spec from springdoc and verify the response shape before relying on that manual spec entry.

## 6. Hand-written baseline status

A hand-written load comparator exists at `k6/baseline/load.js`. Its operations, relative weights, stages, thresholds and response checks align with the direct AI load candidate. The baseline weights were aligned before this comparison.

### First AI-versus-manual load pair (2026-12-01)

The user ran the AI candidate first, then the hand-written baseline, against the local API. Both used the same six-minute, ramping-VU profile (maximum 25 VUs), operation mix, thresholds, base URL and database state as far as captured. The run ID is `20261201-220917`.

| Console metric | AI load candidate | Hand-written baseline |
|---|---:|---:|
| Requests | 130,534 | 155,280 |
| Throughput | 362.53 req/s | 431.27 req/s |
| p95 latency | 159.06 ms | 142.15 ms |
| HTTP failures | 0 (0%) | 0 (0%) |
| Checks | 130,534/130,534 (100%) | 155,280/155,280 (100%) |
| Data received | 54 GB | 63 GB |
| k6 process exit code | 0 | 0 |
| Console threshold display | All passed | All passed |

Artifacts:

- Console transcript: `results/comparison/comparison-20261201-220917.txt`
- AI summary export: `results/comparison/ai-20261201-220917-summary.json`
- Baseline summary export: `results/comparison/manual-20261201-220917-summary.json`

This single sequential pair is preliminary, not a repeated experiment. The manual run followed the AI run, so warm-up/order effects may favor the second run. The console numbers show the baseline at about 10.6% lower p95 and 19.0% higher throughput in this pair; this does **not** establish that the hand-written script or AI-generated script is generally better.

The original summary inconsistency is likely related to the export format. The user reports k6 v2.3.0, and those commands used `--summary-export` without `--new-machine-readable-summary`; the resulting JSON has the older `root_group`/flat-metrics shape. Preserve those files as historical outputs. The console showed all thresholds passing and each process exited 0. The paced runs used `--new-machine-readable-summary`; their version 1.0.0 summaries contain metrics/checks but no separate threshold-status field in the actual saved files. Therefore use the console threshold display and exit code for threshold evidence, and use machine-readable summaries for metric/check values. The exact reason the old-format flags were false has not been independently reproduced.

The original runs transferred 54–63 GB each in six minutes. The paced comparison copies under `k6/comparison/` use at most 5 VUs, a one-second pause after each iteration, identical operation weights/checks/thresholds, and shorter stages. The original AI and baseline scripts remain unchanged. `tools/run_comparison.ps1` runs `k6 inspect` first and then executes both copies with `--new-machine-readable-summary`. Two opposite-order pairs have now been completed; their received data was 130–152 MB per run. Keep the original high-volume profile separate from the paced evaluation workload.

### Paced comparison pair (2026-12-01)

The user ran `tools/run_comparison.ps1 -Order ai-first`, run ID `20261201-223348`. Both evaluation copies passed `k6 inspect`, then ran for about two minutes each with the same stages (maximum 5 VUs), endpoint mix, checks, thresholds and one-second pause per iteration.

| Console / machine-readable metric | Paced AI copy | Paced manual copy |
|---|---:|---:|
| Requests / iterations | 342 | 342 |
| Throughput | 2.8338 req/s | 2.8334 req/s |
| p95 latency | 94.75 ms | 92.34 ms |
| HTTP failures | 0 (0%) | 0 (0%) |
| Checks | 342/342 (100%) | 342/342 (100%) |
| Data received | 152 MB | 143 MB |
| k6 exit code | 0 | 0 |
| Console thresholds | All passed | All passed |

Artifacts:

- Transcript: `results/comparison/paced-comparison-20261201-223348-ai-first.txt`
- AI summary: `results/comparison/ai-paced-20261201-223348-summary.json`
- Manual summary: `results/comparison/manual-paced-20261201-223348-summary.json`

The summaries are k6 machine-readable summary version `1.0.0`, and their metrics/check values agree with the console. They contain no separate threshold status objects in these actual files; use the console threshold table and k6 exit code for threshold evidence. The legacy summary export mismatch above is consistent with an old-format/export issue, but the precise cause has not been independently reproduced.

In this single paced pair, p95 differed by 2.41 ms (about 2.5%) and throughput was effectively equal. This was too small a sample to conclude that one script performs better, so the user ran the same pair in reversed order.

### Reversed-order paced comparison pair (2026-12-01)

The user ran `tools/run_comparison.ps1 -Order manual-first`, run ID `20261201-224459`, with the same scripts and settings as the first paced pair.

| Console / machine-readable metric | Paced manual copy (first) | Paced AI copy (second) |
|---|---:|---:|
| Requests / iterations | 340 | 341 |
| Throughput | 2.8253 req/s | 2.8385 req/s |
| p95 latency | 162.55 ms | 87.78 ms |
| HTTP failures | 0 (0%) | 0 (0%) |
| Checks | 340/340 (100%) | 341/341 (100%) |
| Data received | 130 MB | 133 MB |
| k6 exit code | 0 | 0 |
| Console thresholds | All passed | All passed |

Artifacts:

- Transcript: `results/comparison/paced-comparison-20261201-224459-manual-first.txt`
- Manual summary: `results/comparison/manual-paced-20261201-224459-summary.json`
- AI summary: `results/comparison/ai-paced-20261201-224459-summary.json`

The reversed-order pair again had zero HTTP failures and 100% checks. The k6 machine-readable summaries agree with request counts, failure rates and percentiles; as in the first paced pair, they do not expose a separate threshold-status object, so threshold pass evidence is the console display and exit code.

### Interpretation of the two paced pairs

The paced results do not establish a winner. Throughput was nearly identical in all four runs (about 2.825–2.839 requests/s). The p95 ordering changed with run order: in the AI-first pair the scripts were close (AI 94.75 ms, manual 92.34 ms); in the manual-first pair the first manual run was 162.55 ms and the second AI run 87.78 ms. This points to substantial run-to-run/order variation, so do not claim the AI or manual script is faster from these two pairs. Report each run and the limitation; a third or more paired trials would strengthen any performance conclusion if time and resource limits allow.

The paced runs received 130–152 MB each, a large reduction from 54–63 GB in the original unpaced profile. The two-minute paced workload is the safer comparison workload used for the current evaluation.

### Later interrupted/failed attempts (not comparison evidence)

- Run `20261201-232810` was interrupted shortly after the AI script started when the dashboard was stopped. Its AI summary contains only 12 requests; no manual summary was produced. Do not count it as a pair.
- Run `20261207-201117` produced summaries for both scripts, but each k6 process exited with code 99. Each summary records 345 requests, a 100% HTTP failure rate, zero received data, and zero successful checks. This is not performance evidence and strongly suggests the API was not responding at the configured address at that time; the exact connection error is not preserved in the summary. Verify `GET http://localhost:8000/members/1` returns HTTP 200 before retrying.
- A manual-first attempt `20261207-201543` also completed with both k6 processes exiting 99. Both summaries record 345 requests, a 100% HTTP failure rate, zero received data, and zero successful checks. Do not count it as a completed pair.

The comparison runner now has an API preflight, saves each k6 console stream to a per-run log, and stops after the first nonzero k6 exit code. These safeguards were added after the recorded failed attempts. Re-run only after the local API and seeded member are confirmed available.

## 7. Smoke-test evidence and limitations

### Fresh verified smoke (2026-12-01)

The deterministic generated smoke profile was rerun with the API available. The console transcript, summary, and raw k6 JSON were saved:

- Run ID: `20261201-212517`
- Console transcript: `results/smoke/phase4-20261201-212515-console.txt`
- Summary/raw output: `results/smoke/20261201-212517-summary.json` and `results/smoke/20261201-212517-raw.json`
- Duration: 1m 0.2s; configured maximum 3 VUs, observed maximum 2
- Requests: 2,039 (33.90 requests/s)
- Checks: 2,039/2,039 passed (100%)
- HTTP failures: 0/2,039 (0%)
- p95 latency: 142.23 ms, below the configured 1,000 ms target
- k6 displayed all three thresholds as passed and marked the scenario `smoke ✓`.

This supports a smoke-success claim for this run. It does not verify direct AI-generated candidates, repair behavior, sustained load performance, or the old summaries below.

### Historical smoke limitations

Several older smoke summary files contain inconsistent or contradictory threshold and HTTP-failure fields. Keep those files and do not use them as aggregate evidence. The fresh successful run above is separate evidence; it does not resolve the old exports' discrepancies.

The smoke returned 862 MB in about one minute. This is a substantial response volume for a low-load smoke and should be investigated/mentioned when discussing the `/members` full-list response and the cost of unpaced tests.

## 8. Critical analysis

### Strengths

- Five distinct workload profiles were defined.
- All five renderer-generated scripts passed first-attempt syntax and initialization validation.
- Direct AI-generated scripts were also evaluated and their first-attempt outcomes recorded.
- Runtime measurements cover load, stress, spike, and soak scenarios.
- A like-for-like hand-written load script and two completed paced comparison pairs are available; the small sample has not established a performance winner. Later attempts were interrupted or failed because all requests failed and are excluded.
- The generated workload is read-only, reducing the risk of corrupting seeded test data.
- Both summary and raw k6 outputs are retained.

### Limitations

- Only four direct API-generated scripts are recorded; this is a small sample.
- The original planner model and settings were not captured.
- The saved AI plan is converted through a deterministic renderer, so the final scripts are not direct LLM code-generation outputs.
- Some historical smoke/load summary data requires verification; the fresh generated-profile smoke and two completed paced comparisons passed their console thresholds.
- Older saved threshold booleans conflict with displayed percentiles; preserve this caveat for those historical results and do not generalize their threshold outcomes.
- The bounded repair tool was exercised on a synthetic fixture, but Groq repair 1 failed the one-request-per-iteration workload policy and repair 2 is pending; no completed human-review records are present yet.
- Historical workloads have no think time and generated very large response volumes.
- The pagination OpenAPI entry was manually synchronized and needs regeneration from springdoc.
- The original six-minute pair was run once in AI-first order and transferred 54–63 GB per run; it is historical evidence, not the current comparison workload.
- Two paced pairs were run in opposite orders. The p95 result changed with ordering, so the small sample does not identify a performance winner.
- New machine-readable summaries contain metrics/checks but no separate threshold-status object in these output files; console threshold results and zero exit code are the recorded threshold evidence.
- The paced profile transferred 130–152 MB per two-minute run; still disclose that this is a local unpaced API response workload apart from the explicit one-second VU pause.
- Results depend on the local machine, database, and application configuration.
- Profile thresholds are experimental targets, not production SLAs.
- The AI plan originally proposed write operations, which the V0 renderer excludes.

## 9. Conclusion

The V0 workflow demonstrates that structured AI-generated performance plans can be converted into executable k6 scripts and validated systematically. The renderer-generated profiles achieved a 5/5 first-attempt syntax/initialization pass rate. Direct AI-generated scripts had a 2/4 recorded first-attempt validity rate, despite all four passing k6 inspection.

The saved historical profiles provide preliminary runtime observations, with caveats for older summary exports. Two safer, paced AI/manual pairs completed successfully in opposite orders. All four console runs passed their displayed thresholds, checks and HTTP failure criteria, with exit code 0. Throughput was nearly identical, while p95 varied substantially with run order; these results do not establish that either script is faster. Later interrupted and API-unavailable attempts are recorded separately and excluded from the comparison. The essential comparison is demonstrated at a small scale. Remaining work is the human review record, final demo/report, and OpenAPI verification. More repetitions are optional if time permits or the professor expects stronger evidence. Synthetic repair attempt 2 and Docker infrastructure are secondary unless required by the instructor.
