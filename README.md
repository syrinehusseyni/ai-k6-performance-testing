# AI-assisted performance-test generation — Member Service

This repository is a scoped implementation of Project 10 for one system under test: the Spring Boot Member Service API. It demonstrates structured test planning, deterministic k6 rendering, direct LLM script attempts, validation, and initial measurements. It is not yet a general-purpose test generator for arbitrary APIs.

## Current implementation

- Saved AI plan with smoke, load, stress, spike and soak profiles, rendered by `tools/generate_k6.py` into `k6/generated/`.
- A committed plan JSON Schema and API-aware semantic validator at `ai/schemas/test-plan.schema.json` and `tools/validate_plan.py`; the deterministic renderer runs validation before rendering.
- Direct LLM/import generation workflow in `tools/generate_with_llm.py`; candidates and attempt metadata are retained under `ai/output/script_attempts/` and `k6/ai-generated/`.
- k6 inspect and optional low-load smoke validation for direct candidates. A prepare/apply repair workflow supports at most two immutable attempts and lets you inspect a prompt before sending it to Claude. Historical generation attempts still record zero repairs.
- Read-only test traffic for the original five GET operations. The documented paginated GET endpoint `/members/page` is also supported by the deterministic renderer with a bounded `page=0&size=100` request; keep pagination results separate when interpreting the earlier endpoint experiment.
- Existing k6 summaries/raw exports under `results/`, and an initial hand-written load comparator at `k6/baseline/load.js`.
- A human-review record template at `docs/HUMAN_REVIEW_TEMPLATE.md`.

See [the evaluation](docs/EVALUATION_V0.md) for results and evidence caveats, and [the project roadmap](docs/PROJECT_PLAN.md) for remaining work.
See the [final demo checklist](docs/FINAL_DEMO_CHECKLIST.md) for the presentation sequence, known failed comparison attempts, and remaining human tasks.

## Local demo interface

Start the dashboard from the repository root:

```powershell
python .\ui\server.py
```

Then open `http://127.0.0.1:8765`. It is an interactive demo workbench: enter a performance request and environment facts, ask Groq for a plan, inspect its validation, activate it, and render k6 scripts. It can also load the saved plan without an AI call, preview scripts, validate them, launch a selected k6 profile, and display readable metrics with threshold results. The **Historique** tab lists saved profile runs (smoke/load/stress/spike/soak) and their results. The interface binds to loopback only, so run it on the demo computer. Plan/script generation and offline validation do not require the Member API; live tests do. Each Groq action requires an explicit acknowledgement and may incur cost.

To run a profile from the interface, start PostgreSQL and Member Service first, open **Exécuter**, choose **Smoke**, confirm the local API/test traffic, then click **Lancer le profil**. The page shows request count/rate, average and p95 latency, HTTP errors, successful checks, received data, duration and VUs, plus a pass/fail result for each threshold. Expand **Afficher les logs complets k6** for raw console output. Summary and raw metric files are saved under `results/<profile>/`. Start with smoke; larger profiles may place significant load on your machine and database.

## Prerequisites

- Java 17 and the repository Maven wrapper.
- Python 3.10 or later.
- k6 available on `PATH`.
- PostgreSQL configured for the application. Supply the database password through `DB_PASSWORD`; never commit credentials.

## Start and run the API

In PowerShell, from the repository root:

```powershell
$env:DB_PASSWORD = 'your-local-postgres-password'
.\mvnw.cmd spring-boot:run
```

The API listens on `http://localhost:8000`. Check that the database and seeded records are ready before running k6.

## Generate and validate the deterministic profiles

```powershell
python tools/generate_k6.py
k6 inspect .\k6\generated\smoke.js
.\tools\validate_k6.ps1
```

Run a short test first:

```powershell
.\tools\run_k6.ps1 -Profile smoke
```

If the smoke run is healthy, a normal load profile can be run with:

```powershell
.\tools\run_k6.ps1 -Profile load
```

Stress, spike and soak profiles can create substantial traffic. Review their VU levels and machine/database capacity before executing them. Existing measurements were generated with zero think time, so their throughput represents an unpaced workload and can produce large response volumes.

## Direct LLM script generation

The tool supports Groq, Anthropic, Gemini, and import mode. For Groq, create an API key in your Groq account. In the repository root (the same folder as `pom.xml`), copy `.env.example` to `.env` if `.env` does not already exist, then add/update these values:

```dotenv
GROQ_API_KEY=your-real-key-goes-here
LLM_PROVIDER=groq
LLM_MODEL=openai/gpt-oss-120b
```

The `.env` file is listed in `.gitignore`. Do not paste the key into chat, a command, a prompt, or a committed file. If `.env` already exists, edit it and preserve its existing database settings; do not overwrite it with the example file.

Prompt-only example (does not call Groq):

```powershell
python tools/generate_with_llm.py --profile load --provider groq --model openai/gpt-oss-120b --prompt-only
```

To generate a script with Groq (this makes a provider request and may incur cost):

```powershell
python tools/generate_with_llm.py --profile load --provider groq --model openai/gpt-oss-120b
```

The request sends the prompt and API operation details to Groq. To evaluate a previously saved answer without a provider call:

```powershell
python tools/generate_with_llm.py --profile load --mode import --import-file .\path\to\answer.txt
```

The tool records attempts, does not repair scripts, and may run a short smoke validation unless `--smoke-seconds 0` is supplied. Only run candidates against the controlled local test API.

## Phase 4: validate and repair

Follow [the Phase 4 runbook](docs/PHASE4_RUNBOOK.md). It gives the commands for plan/syntax validation, a low-load smoke test, and two repair options: prepare the prompt, save a response from Claude and apply it, or send the prepared repair prompt directly to Groq:

```powershell
python tools/apply_repair.py --repair-id phase4_repair_fixture_repair_1 --provider groq --model openai/gpt-oss-120b
```

The direct Groq option requires `GROQ_API_KEY` in the project-root `.env`. It makes a hosted model request and may incur cost. The original candidate is preserved, retries are capped at two, and static success alone does not count as acceptance without a passing smoke run.

`tools/revalidate_repair.py` can recheck a saved repair candidate after a local validator correction, reusing its saved smoke evidence instead of making another model request or HTTP smoke run.

## Baseline comparison

`k6/baseline/load.js` is a hand-written comparator for the same five read operations, relative request mix, stages and thresholds as `k6/ai-generated/load_zero_shot_01.js`. Two paced AI/manual pairs were run in opposite orders using `k6/comparison/` scripts and `tools/run_comparison.ps1`; see `docs/EVALUATION_V0.md` for the metrics and artifacts. All four runs passed their console thresholds and checks with zero HTTP failures. Throughput was nearly identical, while p95 varied with run order, so the small sample does not show a clear performance winner. The original unpaced profile transferred 54–63 GB per run; the paced comparisons transferred 130–152 MB per run.

For another paired trial, reverse order on each repetition and preserve the console transcript and machine-readable summaries:

```powershell
.\tools\run_comparison.ps1 -Order ai-first
.\tools\run_comparison.ps1 -Order manual-first
```

The runner saves separate summaries and transcripts under `results/comparison/`. Current k6 2.3.0 summaries include metric/check values but no separate threshold-status entries; use the console threshold table and process exit code for threshold evidence.

## Results and limits

Run artifacts are retained under `results/<profile>/`. Some saved summaries show threshold outcomes that conflict with the displayed percentiles; those runs must be re-executed and verified before claiming threshold success. The existing figures are preliminary, local measurements, not production SLAs. Read-only test profiles protect seeded data; the pagination comparison is a separate API experiment, not evidence that AI generation improved performance.

Review candidates using `docs/HUMAN_REVIEW_TEMPLATE.md` before full load execution. See `docs/EVALUATION_V0.md` for the current measured values and limitations.
