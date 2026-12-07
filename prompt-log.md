# Prompt and Generation Log

This document is a readable summary of `prompt-log.jsonl`. The JSONL file remains the detailed machine-readable record.

## 1. Structured planner

- Date: 2026-11-12
- Input: `ai/prompts/profiles_v1_filled.md`
- Raw output: `ai/output/profiles_v1_raw.txt`
- Parsed output: `ai/output/profiles_v1.json`
- Model: Not captured
- Settings: Not captured
- Output: Five profiles (smoke, load, stress, spike, soak)
- Decision: Exclude write operations in the V0 renderer to protect seeded records.

## 2. Deterministic script generation

- Date: 2026-11-15
- Input: `ai/output/profiles_v1.json`
- Renderer: `tools/generate_k6.py`
- Validation: `tools/validate_k6.ps1`
- Validation tool: `k6 inspect`
- Result: 5/5 generated profiles passed first-attempt syntax/initialization validation.
- Important distinction: The AI generated the profile plan; the Python renderer generated the JavaScript scripts.

## 3. Direct AI-generated scripts

Provider: Groq  
Model: `openai/gpt-oss-120b`

| Run ID | Profile | Input tokens | Output tokens | Generation time | k6 inspect | First try valid |
|---|---|---:|---:|---:|---:|---:|
| smoke_zero_shot_04 | Smoke | 876 | 1,053 | 3.98 s | Pass | No |
| smoke_zero_shot_05 | Smoke | 876 | 1,369 | 4.03 s | Pass | Yes |
| load_zero_shot_01 | Load | 897 | 1,524 | 9.08 s | Pass | Yes |
| stress_zero_shot_01 | Stress | 910 | 1,468 | 3.73 s | Pass | No |

Recorded first-attempt validity: 2/4 (50%).

The journal also contains an earlier smoke import-mode record (`smoke_zero_shot_01`). Its exact model name was not captured. It is kept separate from the four API-generated runs above.

## 4. Interpretation

- `k6_inspect_ok` records syntax/initialization inspection.
- `first_try_valid` is a separate recorded validation outcome.
- The two measures must not be treated as interchangeable.
- No automatic repair attempts are recorded for these four API generations.
- The sample is too small to establish general model reliability.

## 5. Reproducibility

Use the JSONL journal for exact timestamps, prompt hashes, script hashes, token counts, and per-run metadata. Do not replace or discard the original records when adding future experiments.