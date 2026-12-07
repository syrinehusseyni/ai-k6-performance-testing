#!/usr/bin/env python3
"""Repair one invalid k6 candidate, preserving all versions; hard limit is two attempts.

Import mode accepts saved model responses and does not call a provider:
  python tools/repair_k6.py --attempt-dir ai/output/script_attempts/load_zero_shot_01 \
      --mode import --repair-files repair1.txt repair2.txt --smoke-seconds 0

API mode sends the prompt and source script to the selected provider and may incur
provider cost. A smoke run is required for a candidate to be accepted as valid.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import generate_with_llm as generator

ROOT = Path(__file__).resolve().parents[1]
REPAIRS = ROOT / "ai" / "output" / "repair_attempts"
LOG = ROOT / "prompt-log.jsonl"
MAX_REPAIRS = 2


def failure_reasons(script_path, profile, operations, smoke_seconds, base_url, outdir):
    code = script_path.read_text(encoding="utf-8")
    checks = generator.policy_checks(code, profile, operations)
    inspect_ok, inspect_log = generator.k6_inspect(script_path)
    smoke_ok, smoke_info = (None, "skipped")
    if smoke_seconds > 0 and inspect_ok:
        smoke_ok, smoke_info = generator.k6_smoke(script_path, outdir, smoke_seconds, base_url)
    requirements = {
        "k6_inspect": inspect_ok is True,
        "smoke": smoke_ok is True,
        "read_only": checks["read_only"],
        "paths_valid": checks["paths_valid"],
        "stages_match_plan": checks["stages_match_plan"],
        "thresholds_match_plan": checks["thresholds_match_plan"],
        "has_checks": checks["has_checks"],
        "one_request_per_iteration": checks["one_request_per_iteration"],
        "all_operations_covered": checks["operation_coverage"] == 1.0,
    }
    static_valid = all(value for key, value in requirements.items() if key != "smoke")
    failures = [name for name, passed in requirements.items() if not passed]
    return {
        "valid": not failures,
        "static_valid": static_valid,
        "failures": failures,
        "requirements": requirements,
        "policy": checks,
        "k6_inspect_log": inspect_log,
        "smoke_validation": smoke_info,
    }


def repair_prompt(profile, operations, previous_code, validation, attempt_number):
    read_mix = [item for item in profile["traffic_mix"] if item["operationId"] in operations]
    read_total = sum(item["percent"] for item in read_mix)
    available = [
        {
            "operationId": item["operationId"],
            "weight_percent": round(100 * item["percent"] / read_total, 2),
            **operations[item["operationId"]],
        }
        for item in read_mix
    ]
    return f"""Repair the invalid k6 script below. This is repair attempt {attempt_number} of {MAX_REPAIRS}.

Return exactly one fenced ```javascript code block and no commentary. Preserve the requested profile; only fix the reported validation failures. Each VU iteration must send exactly ONE request, selected using the operation weights below; do not loop through all operations and send one request to each. Do not introduce writes. Do not invent endpoints or test data.

Profile:
{json.dumps({k: profile[k] for k in ('name', 'purpose', 'stages', 'thresholds')}, indent=2)}

Allowed read-only operations:
{json.dumps(available, indent=2)}

Validation failures and evidence:
{json.dumps(validation, indent=2, ensure_ascii=False)}

Previous script:
```javascript
{previous_code}
```
"""


def next_repair_number(attempt_id):
    existing = []
    for path in REPAIRS.glob(f"{attempt_id}_repair_*"):
        match = re.search(r"_repair_(\d+)$", path.name)
        if match:
            existing.append(int(match.group(1)))
    return max(existing, default=0) + 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--attempt-dir", required=True, help="original generation attempt directory")
    parser.add_argument("--mode", choices=["import", "api"], default="import")
    parser.add_argument("--repair-files", nargs="+", help="saved responses for import mode (maximum two)")
    parser.add_argument("--provider", choices=["groq", "anthropic", "gemini"], default="groq")
    parser.add_argument("--model", default=None)
    parser.add_argument("--temperature", type=float, default=None)
    parser.add_argument("--smoke-seconds", type=int, default=20)
    parser.add_argument("--base-url", default="http://localhost:8000")
    args = parser.parse_args()

    if args.smoke_seconds < 0:
        parser.error("--smoke-seconds must be >= 0")
    if args.mode == "import" and not args.repair_files:
        parser.error("import mode requires --repair-files")
    if args.repair_files and len(args.repair_files) > MAX_REPAIRS:
        parser.error(f"at most {MAX_REPAIRS} repair files are allowed")

    original_dir = Path(args.attempt_dir)
    if not original_dir.is_absolute():
        original_dir = ROOT / original_dir
    original_dir = original_dir.resolve()
    original_meta = json.loads((original_dir / "meta.json").read_text(encoding="utf-8"))
    original_script = original_dir / "script.js"
    if not original_script.is_file():
        parser.error(f"original script not found: {original_script}")
    attempt_id = original_meta.get("run_id", original_dir.name)
    profile_name = original_meta["profile"]
    plan = json.loads(generator.PLAN.read_text(encoding="utf-8"))
    profile = next(item for item in plan["profiles"] if item["name"] == profile_name)
    operations = generator.read_operations(json.loads(generator.SPEC.read_text(encoding="utf-8")))

    if args.mode == "api":
        generator.load_env()
    model = args.model or os.environ.get("LLM_MODEL") or (
        "gemini-3.8-flash" if args.provider == "gemini" else "openai/gpt-oss-120b"
    )
    current_script = original_script
    current_code = current_script.read_text(encoding="utf-8")
    current_validation = failure_reasons(current_script, profile, operations, args.smoke_seconds, args.base_url, original_dir)
    if current_validation["valid"]:
        print("Original candidate already passes configured validation; no repair was created.")
        return 0

    REPAIRS.mkdir(parents=True, exist_ok=True)
    saved_responses = [Path(item) for item in (args.repair_files or [])]
    if args.mode == "import":
        saved_responses = [path if path.is_absolute() else ROOT / path for path in saved_responses]
    first_number = next_repair_number(attempt_id)
    remaining = max(0, MAX_REPAIRS - first_number + 1)
    if remaining == 0:
        print(f"Repair limit already reached ({MAX_REPAIRS} attempts) for {attempt_id}.", file=sys.stderr)
        return 1
    if args.mode == "import" and len(saved_responses) > remaining:
        parser.error(f"only {remaining} repair response file(s) remain under the {MAX_REPAIRS}-attempt limit")

    for number in range(first_number, MAX_REPAIRS + 1):
        response_index = number - first_number
        if args.mode == "import" and response_index >= len(saved_responses):
            break
        repair_id = f"{attempt_id}_repair_{number}"
        repair_dir = REPAIRS / repair_id
        repair_dir.mkdir(parents=False, exist_ok=False)
        prompt = repair_prompt(profile, operations, current_code, current_validation, number)
        (repair_dir / "prompt.md").write_text(prompt, encoding="utf-8")

        if args.mode == "api":
            provider = args.provider
            try:
                raw, usage = generator.call_api(args.provider, prompt, model, args.temperature)
            except SystemExit as exc:
                error_text = str(exc)
                (repair_dir / "provider_error.txt").write_text(error_text + "\n", encoding="utf-8")
                timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
                failed_meta = {
                    "repair_id": repair_id,
                    "original_run_id": attempt_id,
                    "attempt_number": number,
                    "max_attempts": MAX_REPAIRS,
                    "timestamp_utc": timestamp,
                    "profile": profile_name,
                    "mode": "api",
                    "provider": provider,
                    "model": model,
                    "prompt_sha256": generator.sha(prompt),
                    "provider_error": error_text,
                    "validation": {"valid": False, "static_valid": False, "failures": ["provider_error"]},
                }
                (repair_dir / "meta.json").write_text(json.dumps(failed_meta, indent=2, ensure_ascii=False), encoding="utf-8")
                with LOG.open("a", encoding="utf-8") as log:
                    log.write(json.dumps({
                        "timestamp_utc": timestamp, "run_id": repair_id, "original_run_id": attempt_id,
                        "profile": profile_name, "kind": "repair", "attempt_number": number,
                        "mode": "api", "provider": provider, "model": model,
                        "prompt_sha256": failed_meta["prompt_sha256"], "repair_valid": False,
                        "provider_error": error_text,
                    }, ensure_ascii=False) + "\n")
                print(f"Repair provider call failed; attempt evidence saved in {repair_dir}: {error_text}", file=sys.stderr)
                return 1
        else:
            response_path = saved_responses[response_index]
            raw = response_path.read_text(encoding="utf-8")
            usage = {"input_tokens": None, "output_tokens": None, "latency_s": None}
            provider = "import"
            model = None
        (repair_dir / "response_raw.txt").write_text(raw, encoding="utf-8")
        repaired_code = generator.extract_code(raw)
        metadata = {
            "repair_id": repair_id,
            "original_run_id": attempt_id,
            "attempt_number": number,
            "max_attempts": MAX_REPAIRS,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "profile": profile_name,
            "mode": args.mode,
            "provider": provider,
            "model": model,
            "input_sha256": generator.sha(current_code),
            "prompt_sha256": generator.sha(prompt),
            "response_sha256": generator.sha(raw),
            **usage,
        }

        if repaired_code is None:
            metadata.update(code_extracted=False, validation={"valid": False, "failures": ["no_javascript_code_extracted"]})
        else:
            script_path = repair_dir / "script.js"
            script_path.write_text(repaired_code, encoding="utf-8")
            candidate = generator.CANDIDATES / f"{repair_id}.js"
            generator.CANDIDATES.mkdir(parents=True, exist_ok=True)
            candidate.write_text(repaired_code, encoding="utf-8")
            metadata["code_extracted"] = True
            metadata["script_sha256"] = generator.sha(repaired_code)
            metadata["candidate"] = str(candidate.relative_to(ROOT))
            metadata["validation"] = failure_reasons(script_path, profile, operations, args.smoke_seconds, args.base_url, repair_dir)

        (repair_dir / "meta.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
        with LOG.open("a", encoding="utf-8") as log:
            log.write(json.dumps({
                "timestamp_utc": metadata["timestamp_utc"],
                "run_id": repair_id,
                "original_run_id": attempt_id,
                "profile": profile_name,
                "kind": "repair",
                "attempt_number": number,
                "mode": args.mode,
                "provider": provider,
                "model": model,
                "prompt_sha256": metadata["prompt_sha256"],
                "script_sha256": metadata.get("script_sha256"),
                "k6_inspect_ok": metadata.get("validation", {}).get("requirements", {}).get("k6_inspect"),
                "smoke_validation_ok": metadata.get("validation", {}).get("requirements", {}).get("smoke"),
                "repair_valid": metadata.get("validation", {}).get("valid", False),
            }, ensure_ascii=False) + "\n")

        print(f"{repair_id}: valid={metadata.get('validation', {}).get('valid', False)}")
        if metadata.get("validation", {}).get("valid", False):
            print(f"Accepted candidate: {metadata['candidate']}")
            return 0
        if metadata.get("validation", {}).get("static_valid") and args.smoke_seconds == 0:
            print(f"Static checks passed for {metadata['candidate']}; candidate is NOT accepted until a smoke run passes.")
            return 2
        if repaired_code is None:
            current_validation = metadata["validation"]
        else:
            current_script = repair_dir / "script.js"
            current_code = repaired_code
            current_validation = metadata["validation"]

    print(f"Repair stopped after at most {MAX_REPAIRS} attempt(s); no valid repaired candidate.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
