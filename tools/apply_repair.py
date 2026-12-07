#!/usr/bin/env python3
"""Apply a saved repair response (or optional provider response) and validate it."""
import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import generate_with_llm as generator
import repair_k6 as repair

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "prompt-log.jsonl"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repair-id", required=True, help="prepared repair ID, e.g. load_zero_shot_01_repair_1")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--response-file", help="saved Claude/model response; no provider call")
    source.add_argument("--provider", choices=["groq", "anthropic", "gemini"], help="call a hosted provider (may cost money)")
    parser.add_argument("--model", default=None)
    parser.add_argument("--source-label", help="label an imported answer, e.g. Claude (user-supplied)")
    parser.add_argument("--temperature", type=float, default=None)
    parser.add_argument("--smoke-seconds", type=int, default=20)
    parser.add_argument("--base-url", default="http://localhost:8000")
    args = parser.parse_args()
    if args.smoke_seconds < 0:
        parser.error("--smoke-seconds must be >= 0")

    repair_dir = (repair.REPAIRS / args.repair_id).resolve()
    prepared_path = repair_dir / "prepared.json"
    if not prepared_path.is_file():
        parser.error(f"prepared repair not found: {args.repair_id}")
    if (repair_dir / "result.json").exists():
        parser.error("this repair already has a result; create the next prompt from its script.js if another attempt remains")
    prepared = json.loads(prepared_path.read_text(encoding="utf-8"))
    if prepared.get("status") != "awaiting_repair_response":
        parser.error("repair is not awaiting a response")

    source_path = ROOT / prepared["source_script"]
    source_code = source_path.read_text(encoding="utf-8")
    if generator.sha(source_code) != prepared["source_sha256"]:
        parser.error("source script changed after prompt preparation; prepare a new repair from the current script")
    prompt = (repair_dir / "prompt.md").read_text(encoding="utf-8")

    if args.response_file:
        response_path = Path(args.response_file)
        if not response_path.is_absolute():
            response_path = ROOT / response_path
        if not response_path.is_file():
            print(
                f"Response file not found: {response_path}\n"
                "Open the saved prompt, send it to Claude, save Claude's full response to this path, then run apply_repair.py again.",
                file=sys.stderr,
            )
            return 1
        raw = response_path.read_text(encoding="utf-8")
        usage = {"input_tokens": None, "output_tokens": None, "latency_s": None}
        mode, provider, model = "import", "import", args.source_label or "external-response"
    else:
        generator.load_env()
        provider = args.provider
        model = args.model or os.environ.get("LLM_MODEL") or (
            "gemini-3.8-flash" if provider == "gemini" else "openai/gpt-oss-120b"
        )
        mode = "api"
        try:
            raw, usage = generator.call_api(provider, prompt, model, args.temperature)
        except SystemExit as exc:
            print(f"Provider call failed: {exc}", file=sys.stderr)
            return 1

    response_path_out = repair_dir / "response_raw.txt"
    response_path_out.write_text(raw, encoding="utf-8")
    code = generator.extract_code(raw)
    result = {
        "repair_id": args.repair_id,
        "original_run_id": prepared["original_run_id"],
        "attempt_number": prepared["attempt_number"],
        "max_attempts": repair.MAX_REPAIRS,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "profile": prepared["profile"],
        "mode": mode,
        "provider": provider,
        "model": model,
        "source_sha256": prepared["source_sha256"],
        "prompt_sha256": prepared["prompt_sha256"],
        "response_sha256": generator.sha(raw),
        **usage,
    }
    if code is None:
        result.update(code_extracted=False, validation={"valid": False, "static_valid": False, "failures": ["no_javascript_code_extracted"]})
    else:
        script_path = repair_dir / "script.js"
        script_path.write_text(code, encoding="utf-8")
        candidate = generator.CANDIDATES / f"{args.repair_id}.js"
        generator.CANDIDATES.mkdir(parents=True, exist_ok=True)
        candidate.write_text(code, encoding="utf-8")
        plan = json.loads(generator.PLAN.read_text(encoding="utf-8"))
        profile = next(item for item in plan["profiles"] if item["name"] == prepared["profile"])
        operations = generator.read_operations(json.loads(generator.SPEC.read_text(encoding="utf-8")))
        result["code_extracted"] = True
        result["script_sha256"] = generator.sha(code)
        result["candidate"] = str(candidate.relative_to(ROOT))
        result["validation"] = repair.failure_reasons(
            script_path, profile, operations, args.smoke_seconds, args.base_url, repair_dir
        )

    result_path = repair_dir / "result.json"
    with result_path.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2, ensure_ascii=False)
    with LOG.open("a", encoding="utf-8") as log:
        log.write(json.dumps({
            "timestamp_utc": result["timestamp_utc"],
            "run_id": args.repair_id,
            "original_run_id": prepared["original_run_id"],
            "profile": prepared["profile"],
            "kind": "repair_result",
            "attempt_number": prepared["attempt_number"],
            "mode": mode,
            "provider": provider,
            "model": model,
            "prompt_sha256": prepared["prompt_sha256"],
            "script_sha256": result.get("script_sha256"),
            "validation": result["validation"],
        }, ensure_ascii=False) + "\n")

    validation = result["validation"]
    print(f"Repair static checks passed: {validation.get('static_valid', False)}")
    print(f"Repair fully valid (including smoke): {validation.get('valid', False)}")
    print(f"Result saved: {result_path.relative_to(ROOT)}")
    if result.get("candidate"):
        print(f"Candidate: {result['candidate']}")
    if validation.get("static_valid") and not validation.get("valid"):
        print("Static checks pass, but candidate is not accepted until smoke validation passes.")
    return 0 if validation.get("valid") else 1


if __name__ == "__main__":
    raise SystemExit(main())
