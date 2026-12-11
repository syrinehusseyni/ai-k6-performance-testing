# Final Demo and Remaining Project Work

This checklist is for completing the essential Project 10 presentation with the approved Member Service API.

## What is implemented

- A saved five-profile workload plan (smoke, load, stress, spike, soak) with justifications.
- JSON Schema and API-aware validation, plus deterministic rendering into five k6 scripts.
- A direct AI script-generation workflow that records prompts, responses, metadata and validation outcomes.
- k6 syntax inspection, smoke validation, and a bounded repair workflow.
- A hand-written load baseline and two completed paced AI/manual comparison pairs in opposite run orders.
- A localhost dashboard for viewing profiles/scripts/results, launching a selected k6 profile, starting validation or Groq generation, and running the paired comparison.

## Evidence to present

Direct AI generation: the recorded first-attempt validity result was 2/4 (50%) across the four documented API-generated attempts. All four passed `k6 inspect`; two met the recorded full validity criteria on their first attempt. Later revalidation is separate and must not overwrite this historical first-attempt metric.

The five deterministic generated scripts passed `k6 inspect` (5/5). The fresh generated smoke from 2026-12-01 passed its displayed thresholds, with 2,039 checks, zero HTTP failures and p95 of 142.23 ms.

Two valid paced AI/manual pairs completed on 2026-12-01. Throughput was nearly identical (about 2.83 requests/s), but p95 varied substantially with run order. The result does not identify a winner. Refer to `docs/EVALUATION_V0.md` for per-run values and artifact paths.

There are also invalid comparison attempts: one interrupted on 2026-12-01 and two on 2026-12-07 where both scripts had 100% failed HTTP requests (k6 exit code 99). They are not performance evidence. The updated runner now checks the API before launching k6 and stops after a failed run.

## Demo sequence

1. Start PostgreSQL and the Member Service API by following `docs/PHASE4_RUNBOOK.md`.
2. In another PowerShell window, go to the repository root and start the dashboard:

   ```powershell
   python .\ui\server.py
   ```

3. Open `http://127.0.0.1:8765`. The first tab **Créer un test** is the interactive demo workbench.
4. Show the selected `openapi.json`, the editable natural-language request and environment/SLA fields. Load the saved plan first if you want to avoid a provider call.
5. For a live AI step, confirm the Groq cost acknowledgement and click **Générer un plan avec Groq**. Inspect the returned JSON and validation status; activate only a valid plan.
6. Click **Générer les scripts k6**. Open **Profils & scripts** to preview the rendered scripts and use **Valider plan + scripts** for schema validation and `k6 inspect` (no API traffic).
7. In **Exécuter**, start with **Smoke**. Confirm the local API is ready, launch the profile, and present the metric cards and threshold indicators. Expand the logs only if you need to show raw k6 output. The runner checks `GET /members/1` before it starts k6.
8. Open **Historique** to show saved Smoke/Load/Stress/Spike/Soak runs, filter by profile, and explain passed versus missed thresholds. The page reads local summary artifacts; runs without a recorded exit code are marked for review.
9. In **Résultats comparatifs**, show the saved AI/manual pairs and explain why they do not establish a winner; failed/incomplete runs are marked separately. The table includes requests, throughput, average/p95 latency, errors, checks and received data.
10. Only if the API preflight is healthy and you want a live comparison, tick its confirmation and run one paced pair. The two scripts take about four minutes total and can receive hundreds of MB of response data.
11. Explain limits: one API, local machine/database, small AI-generation sample, no controlled Docker resource limits, no CPU/memory telemetry, and preliminary comparisons.

Avoid the optional Groq action during a graded demo unless you have confirmed the local `.env` is configured and accept that the provider request may incur cost. A saved candidate can be demonstrated without another LLM call.

## Recovering from a failed comparison

Run this first in a separate PowerShell window:

```powershell
Invoke-WebRequest -Uri 'http://localhost:8000/members/1' -Method Get -UseBasicParsing
```

Continue only when it returns HTTP 200 with the expected seeded member. If it fails, start/fix PostgreSQL and the Spring Boot API before using k6. Then run one order:

```powershell
.\tools\run_comparison.ps1 -Order ai-first
```

For an additional paired repetition, use the opposite order:

```powershell
.\tools\run_comparison.ps1 -Order manual-first
```

Accept a pair as comparison evidence only if both k6 processes exit 0, each reports passing thresholds, checks pass, and HTTP failures are zero. Keep the transcript, per-run k6 logs, and summaries under `results/comparison/`. The runner now stops before the test if the API preflight fails and stops the pair after a nonzero k6 result.

## Work still requiring human action

- Run the dashboard locally and confirm its profile runner/results render correctly on the presentation machine; this change has not been exercised here.
- Complete `docs/HUMAN_REVIEW_TEMPLATE.md` for the exact AI candidate used in the demo, review its safety, and record the candidate hash and reviewer decision.
- Verify `openapi.json` against the running Springdoc output, especially the manually added pagination path.
- If a new comparison is needed, run it after the API preflight and retain all artifacts; do not claim a winner from the current small sample.
- Use this checklist and `docs/EVALUATION_V0.md` to prepare the final report/slides and rehearse the demo.

Docker Compose limits, database reset automation, CPU/memory telemetry, and the synthetic repair fixture's second attempt are secondary unless the professor explicitly requires them.
