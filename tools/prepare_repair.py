#!/usr/bin/env python3
"""Validate a failed candidate and save the next bounded repair prompt for review."""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import generate_with_llm as generator
import repair_k6 as repair

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "prompt-log.jsonl"
VALIDATIONS = ROOT / "ai" / "output" / "validation_runs"


def load_source(attempt_dir):
    source_dir = Path(attempt_dir)
    if not source_dir.is_absolute():
        source_dir = ROOT / source_dir
    source_dir = source_dir.resolve()
    metadata_path = source_dir / "meta.json"
    if metadata_path.is_file():
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    elif (source_dir / "prepared.json").is_file() and (source_dir / "result.json").is_file():
        metadata = json.loads((source_dir / "prepared.json").read_text(encoding="utf-8"))
        metadata.update(json.loads((source_dir / "result.json").read_text(encoding="utf-8")))
    else:
        raise ValueError(f"No generation or completed-repair metadata in {source_dir}")
    script_path = source_dir / "script.js"
    if not script_path.is_file():
        raise ValueError(f"No script.js in {source_dir}")
    original_id = metadata.get("original_run_id") or metadata.get("run_id") or source_dir.name
    return source_dir, metadata, script_path, original_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--attempt-dir", required=True, help="original attempt or latest failed repair directory")
    parser.add_argument("--smoke-seconds", type=int, default=20)
    parser.add_argument("--base-url", default="http://localhost:8000")
    args = parser.parse_args()
    if args.smoke_seconds < 0:
        parser.error("--smoke-seconds must be >= 0")

    try:
        source_dir, source_meta, script_path, original_id = load_source(args.attempt_dir)
        profile_name = source_meta["profile"]
        plan = json.loads(generator.PLAN.read_text(encoding="utf-8"))
        profile = next(item for item in plan["profiles"] if item["name"] == profile_name)
        operations = generator.read_operations(json.loads(generator.SPEC.read_text(encoding="utf-8")))
        validation = repair.failure_reasons(
            script_path, profile, operations, args.smoke_seconds, args.base_url, source_dir
        )
    except (OSError, KeyError, ValueError, json.JSONDecodeError, StopIteration) as exc:
        print(f"Cannot prepare repair: {exc}", file=sys.stderr)
        return 1

    if validation["valid"]:
        print("Candidate passes syntax, policy, and smoke validation; no repair prompt needed.")
    if validation["static_valid"] and args.smoke_seconds == 0:
        print("Static checks pass, but no smoke was run. Start the API and run a smoke before preparing a repair.")
        return 2

    repair.REPAIRS.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    validation_id = f"{original_id}_validation_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}"
    validation_dir = VALIDATIONS / validation_id
    validation_dir.mkdir(parents=True, exist_ok=False)
    validation_record = {
        "validation_id": validation_id,
        "timestamp_utc": timestamp,
        "source_run_id": original_id,
        "profile": profile_name,
        "source_script": str(script_path.relative_to(ROOT)),
        "source_sha256": generator.sha(script_path.read_text(encoding="utf-8")),
        "validation": validation,
    }
    (validation_dir / "validation.json").write_text(
        json.dumps(validation_record, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    with LOG.open("a", encoding="utf-8") as log:
        log.write(json.dumps({
            "timestamp_utc": timestamp,
            "run_id": validation_id,
            "source_run_id": original_id,
            "profile": profile_name,
            "kind": "candidate_revalidation",
            "source_sha256": validation_record["source_sha256"],
            "validation": validation,
        }, ensure_ascii=False) + "\n")
    print(f"Validation record saved: {validation_dir.relative_to(ROOT) / 'validation.json'}")
    if validation["valid"]:
        return 0

    number = repair.next_repair_number(original_id)
    if number > repair.MAX_REPAIRS:
        print(f"Repair limit already reached ({repair.MAX_REPAIRS}) for {original_id}.", file=sys.stderr)
        return 1
    repair_id = f"{original_id}_repair_{number}"
    repair_dir = repair.REPAIRS / repair_id
    repair_dir.mkdir(exist_ok=False)
    code = script_path.read_text(encoding="utf-8")
    prompt = repair.repair_prompt(profile, operations, code, validation, number)
    prompt_path = repair_dir / "prompt.md"
    prompt_path.write_text(prompt, encoding="utf-8")
    prepared = {
        "repair_id": repair_id,
        "original_run_id": original_id,
        "attempt_number": number,
        "max_attempts": repair.MAX_REPAIRS,
        "timestamp_utc": timestamp,
        "profile": profile_name,
        "source_dir": str(source_dir.relative_to(ROOT)),
        "source_script": str(script_path.relative_to(ROOT)),
        "source_sha256": generator.sha(code),
        "prompt_sha256": generator.sha(prompt),
        "validation": validation,
        "status": "awaiting_repair_response",
    }
    (repair_dir / "prepared.json").write_text(json.dumps(prepared, indent=2, ensure_ascii=False), encoding="utf-8")
    with LOG.open("a", encoding="utf-8") as log:
        log.write(json.dumps({
            "timestamp_utc": timestamp,
            "run_id": repair_id,
            "original_run_id": original_id,
            "profile": profile_name,
            "kind": "repair_prompt_prepared",
            "attempt_number": number,
            "prompt_sha256": prepared["prompt_sha256"],
            "source_sha256": prepared["source_sha256"],
            "validation_failures": validation["failures"],
        }, ensure_ascii=False) + "\n")
    print(f"Repair prompt prepared: {prompt_path.relative_to(ROOT)}")
    print(f"Send that prompt to Claude, save its full response, then use repair ID: {repair_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
