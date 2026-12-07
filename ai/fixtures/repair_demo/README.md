# Phase 4 repair fixture

This is a synthetic, intentionally invalid **read-only** candidate used to exercise the prepare/apply repair tooling. It is not an AI-generated run and must not be included in the model's first-attempt validity denominator or the project's runtime results.

The fixture lists the five documented GET operations for policy coverage, but requests only `/__phase4_invalid_fixture__`. That nonexistent GET route should make the short smoke check fail safely without mutating the database. A repair response should select only the allowed GET routes, use the profile stages and thresholds, check HTTP 200, and pass the short smoke.

The tool writes its validation and repair artifacts under `ai/output/validation_runs/`, `ai/output/repair_attempts/`, and `k6/ai-generated/`. The fixture itself remains unchanged.
