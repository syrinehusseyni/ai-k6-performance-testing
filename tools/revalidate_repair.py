#!/usr/bin/env python3
"""Recheck a repaired script statically and reuse its saved smoke evidence.

This avoids another model call or HTTP smoke run when a validator bug is fixed.
It runs only local k6 inspect; the prior smoke evidence is copied by reference.
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import generate_with_llm as generator
import repair_k6 as repair

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "prompt-log.jsonl"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repair-id", required=True)
    args = parser.parse_args()

    repair_dir = repair.REPAIRS / args.repair_id
    prepared_path = repair_dir / "prepared.json"
    result_path = repair_dir / "result.json"
    script_path = repair_dir / "script.js"
    for path in (prepared_path, result_path, script_path):
        if not path.is_file():
            parser.error(f"required repair artifact is missing: {path.relative_to(ROOT)}")

    prepared = json.loads(prepared_path.read_text(encoding="utf-8"))
    original_result = json.loads(result_path.read_text(encoding="utf-8"))
    plan = json.loads(generator.PLAN.read_text(encoding="utf-8"))
    profile = next(item for item in plan["profiles"] if item["name"] == prepared["profile"])
    operations = generator.read_operations(json.loads(generator.SPEC.read_text(encoding="utf-8")))
    code = script_path.read_text(encoding="utf-8")
    policy = generator.policy_checks(code, profile, operations)
    inspect_ok, inspect_log = generator.k6_inspect(script_path)
    requirements = {
        "k6_inspect": inspect_ok is True,
        "read_only": policy["read_only"],
        "paths_valid": policy["paths_valid"],
        "stages_match_plan": policy["stages_match_plan"],
        "thresholds_match_plan": policy["thresholds_match_plan"],
        "has_checks": policy["has_checks"],
        "one_request_per_iteration": policy["one_request_per_iteration"],
        "all_operations_covered": policy["operation_coverage"] == 1.0,
    }
    static_valid = all(requirements.values())
    saved_smoke = original_result.get("validation", {}).get("smoke_validation", {})
    smoke_valid = bool(
        saved_smoke.get("exit_code") == 0
        and saved_smoke.get("requests", 0) >= 1
        and saved_smoke.get("failed_requests") == 0
        and saved_smoke.get("check_pass_rate", 0) >= 0.99
        and not saved_smoke.get("threshold_failures")
        and not saved_smoke.get("script_errors")
    )
    validation = {
        "valid": static_valid and smoke_valid,
        "static_valid": static_valid,
        "smoke_valid_from_saved_run": smoke_valid,
        "requirements": requirements,
        "policy": policy,
        "k6_inspect_log": inspect_log,
        "reused_smoke_validation_from": str(result_path.relative_to(ROOT)),
        "smoke_validation": saved_smoke,
    }
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    validation_id = f"{args.repair_id}_revalidation_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}"
    report = {
        "validation_id": validation_id,
        "timestamp_utc": timestamp,
        "repair_id": args.repair_id,
        "original_run_id": prepared["original_run_id"],
        "profile": prepared["profile"],
        "candidate": str(script_path.relative_to(ROOT)),
        "candidate_sha256": generator.sha(code),
        "previous_result_sha256": generator.sha(result_path.read_text(encoding="utf-8")),
        "validation": validation,
    }
    report_path = repair_dir / f"{validation_id}.json"
    with report_path.open("x", encoding="utf-8") as out:
        json.dump(report, out, indent=2, ensure_ascii=False)
    with LOG.open("a", encoding="utf-8") as log:
        log.write(json.dumps({
            "timestamp_utc": timestamp,
            "run_id": validation_id,
            "original_run_id": prepared["original_run_id"],
            "profile": prepared["profile"],
            "kind": "repair_revalidation",
            "candidate_sha256": report["candidate_sha256"],
            "reused_smoke_validation_from": str(result_path.relative_to(ROOT)),
            "validation": validation,
        }, ensure_ascii=False) + "\n")

    print(f"Static checks passed: {static_valid}")
    print(f"Saved smoke evidence passed: {smoke_valid}")
    print(f"Repair candidate fully valid: {validation['valid']}")
    print(f"Revalidation record: {report_path.relative_to(ROOT)}")
    return 0 if validation["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
