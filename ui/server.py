"""Local dashboard for the Project 10 Member Service performance demo.

The server binds to loopback only. It exposes a small, fixed set of read and
action routes; no route accepts a filesystem path or arbitrary command.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
import uuid
import os
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "ui"
PORT = 8765
PROFILES = ("smoke", "load", "stress", "spike", "soak")
jobs: dict[str, dict] = {}
jobs_lock = threading.Lock()


def plan_prompt(spec: dict, request: str, expected_users: str, sla: str, hardware: str) -> str:
    schema = json_file(ROOT / "ai" / "schemas" / "test-plan.schema.json", {})
    operations = []
    for path, item in spec.get("paths", {}).items():
        for method, operation in item.items():
            if method.lower() == "get" and isinstance(operation, dict) and operation.get("operationId"):
                operations.append({"operationId": operation["operationId"], "method": method.upper(), "path": path})
    return "\n".join([
        "You are a performance test engineer. Return only one JSON object, with no markdown or commentary.",
        "Create exactly five profiles named smoke, load, stress, spike, and soak, matching the supplied JSON Schema.",
        "Use only the read-only GET operations listed below. Each profile's percentages must total 100. Keep soak below 10 minutes.",
        "Every stage, traffic item, and threshold needs a concise justification. Use realistic, conservative single-machine values.",
        "The V0 renderer supports read-only operations only; never plan POST, PUT, PATCH, or DELETE traffic.",
        "\nOPENAPI SPECIFICATION:\n" + json.dumps(spec, ensure_ascii=False, indent=2),
        "\nREAD-ONLY OPERATIONS:\n" + json.dumps(operations, ensure_ascii=False, indent=2),
        "\nUSER PERFORMANCE REQUEST:\n" + request.strip(),
        "\nEXPECTED USERS / TRAFFIC:\n" + expected_users.strip(),
        "\nSLA / LATENCY TARGETS:\n" + sla.strip(),
        "\nHARDWARE / ENVIRONMENT LIMITS:\n" + hardware.strip(),
        "\nOUTPUT JSON SCHEMA:\n" + json.dumps(schema, ensure_ascii=False, indent=2),
    ])


def generate_plan_worker(job_id: str, inputs: dict):
    attempt_id = "plan_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    attempt_dir = ROOT / "ai" / "output" / "plan_attempts" / attempt_id
    try:
        sys.path.insert(0, str(ROOT / "tools"))
        from generate_with_llm import call_api, load_env
        from validate_plan import validate_plan

        load_env()
        if not os.environ.get("GROQ_API_KEY"):
            raise RuntimeError("GROQ_API_KEY is not configured. Add it to the local .env file and restart the dashboard.")
        spec = json_file(ROOT / "openapi.json")
        schema = json_file(ROOT / "ai" / "schemas" / "test-plan.schema.json")
        if not spec or not schema:
            raise RuntimeError("The project OpenAPI specification or plan schema could not be read.")
        prompt = plan_prompt(spec, inputs["request"], inputs["expected_users"], inputs["sla"], inputs["hardware"])
        attempt_dir.mkdir(parents=True, exist_ok=False)
        (attempt_dir / "prompt.md").write_text(prompt, encoding="utf-8")
        response, usage = call_api("groq", prompt, "openai/gpt-oss-120b", None)
        (attempt_dir / "response_raw.txt").write_text(response, encoding="utf-8")
        content = response.strip()
        if content.startswith("```"):
            content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.IGNORECASE)
        plan = json.loads(content)
        errors = validate_plan(plan, schema, spec)
        read_ids = {op["operationId"] for path in spec.get("paths", {}).values() for method, op in path.items()
                    if method.lower() == "get" and isinstance(op, dict) and op.get("operationId")}
        for profile in plan.get("profiles", []) if isinstance(plan, dict) else []:
            for item in profile.get("traffic_mix", []):
                if item.get("operationId") not in read_ids:
                    errors.append(f"{profile.get('name')}: {item.get('operationId')} is not a read-only GET operation")
        (attempt_dir / "plan.json").write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
        validation = {"valid": not errors, "errors": errors, "model": "openai/gpt-oss-120b", "provider": "groq", **usage}
        (attempt_dir / "validation.json").write_text(json.dumps(validation, indent=2, ensure_ascii=False), encoding="utf-8")
        with jobs_lock:
            jobs[job_id].update(status="complete" if not errors else "failed", exit_code=0 if not errors else 1,
                                output="Plan generated and validated." if not errors else "Plan generated but validation failed.",
                                result={"attempt_id": attempt_id, "validation": validation, "plan": plan})
    except (SystemExit, Exception) as exc:
        message = str(exc) or "The AI plan request failed."
        if attempt_dir.exists():
            validation = {"valid": False, "errors": [message[-3000:]], "provider": "groq", "model": "openai/gpt-oss-120b"}
            (attempt_dir / "validation.json").write_text(json.dumps(validation, indent=2, ensure_ascii=False), encoding="utf-8")
            result = {"attempt_id": attempt_id, "validation": validation, "plan": None}
        else:
            result = None
        with jobs_lock:
            jobs[job_id].update(status="failed", exit_code=1, output=message[-3000:], result=result)


def activate_plan(attempt_id: str):
    if not re.fullmatch(r"plan_\d{8}T\d{12}Z", attempt_id):
        raise ValueError("Invalid plan attempt ID.")
    attempt_dir = ROOT / "ai" / "output" / "plan_attempts" / attempt_id
    plan_path = attempt_dir / "plan.json"
    validation = json_file(attempt_dir / "validation.json", {})
    if validation.get("valid") is not True or not plan_path.is_file():
        raise ValueError("Only a successfully validated AI plan can be activated.")
    current = ROOT / "ai" / "output" / "profiles_v1.json"
    backup_dir = ROOT / "ai" / "output" / "plan_backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    if current.exists():
        shutil.copy2(current, backup_dir / f"profiles_v1_{stamp}.json")
    temp = current.with_suffix(".json.tmp")
    shutil.copyfile(plan_path, temp)
    temp.replace(current)
    return {"active_plan": "ai/output/profiles_v1.json", "backup": str((backup_dir / f"profiles_v1_{stamp}.json").relative_to(ROOT)) if current.exists() else None}


def render_active_plan():
    python = shutil.which("python") or shutil.which("py")
    if not python:
        return {"ok": False, "output": "Python was not found on PATH."}
    try:
        result = subprocess.run([python, str(ROOT / "tools" / "generate_k6.py")], cwd=ROOT,
                                capture_output=True, text=True, timeout=90, shell=False)
        return {"ok": result.returncode == 0, "output": (result.stdout + result.stderr).strip()}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "output": str(exc)}


def metric_values(summary: dict, name: str):
    results = summary.get("results", {})
    if isinstance(results.get("metrics"), list):
        for metric in results["metrics"]:
            if metric.get("name") == name:
                return metric.get("values", {})
        return {}
    return summary.get("metrics", {}).get(name, {})


def checks_values(summary: dict):
    checks = summary.get("results", {}).get("checks", {})
    if isinstance(checks.get("metrics"), list):
        for metric in checks["metrics"]:
            if metric.get("name") == "checks_succeeded":
                return metric.get("values", {})
    if isinstance(checks, dict) and any(key in checks for key in ("rate", "passes", "fails")):
        return checks
    return metric_values(summary, "checks")


def profile_result(profile: str, run_id: str, process_code: int):
    folder = ROOT / "results" / profile
    summary_path = folder / f"{run_id}-summary.json"
    console_path = folder / f"{run_id}-console.txt"
    raw_path = folder / f"{run_id}-raw.json"
    summary = json_file(summary_path, {})
    if not summary:
        return {"ok": False, "message": "No k6 summary was saved. Check the run log.",
                "exit_code": process_code, "console_path": str(console_path.relative_to(ROOT))}
    plan = json_file(ROOT / "ai" / "output" / "profiles_v1.json", {"profiles": []})
    selected = next((p for p in plan.get("profiles", []) if p.get("name") == profile), {})
    limits = selected.get("thresholds", {})
    duration = summary.get("config", {}).get("duration")
    if duration is None:
        duration = sum(parse_duration_seconds(s.get("duration", "0s")) for s in selected.get("stages", []))
    requests = metric_values(summary, "http_reqs")
    latency = metric_values(summary, "http_req_duration")
    failed = metric_values(summary, "http_req_failed")
    received = metric_values(summary, "data_received")
    checks = checks_values(summary)
    vus = metric_values(summary, "vus")
    vus_max = metric_values(summary, "vus_max")
    request_count = requests.get("count")
    request_rate = requests.get("rate")
    p95 = latency.get("p95") or latency.get("p(95)")
    if isinstance(duration, (int, float)) and duration > 0 and request_rate is None and request_count is not None:
        request_rate = request_count / duration
    failed_rate = failed.get("rate", failed.get("value"))
    check_rate = checks.get("rate", checks.get("value"))
    max_vus = vus_max.get("max", vus_max.get("value"))
    if max_vus is None:
        max_vus = vus.get("max")
    p95_limit = limits.get("http_req_duration_p95_ms")
    error_limit = limits.get("http_req_failed_rate")
    p95_ok = p95 is not None and p95_limit is not None and p95 < p95_limit
    errors_ok = failed_rate is not None and error_limit is not None and failed_rate < error_limit
    checks_ok = check_rate is not None and check_rate > 0.99
    passed = process_code == 0 and p95_ok and errors_ok and checks_ok
    return {
        "ok": passed, "profile": profile, "run_id": run_id, "exit_code": process_code,
        "status": "PASSED" if passed else "FAILED",
        "requests": request_count, "requests_per_second": request_rate,
        "p95_ms": p95, "average_ms": latency.get("avg"),
        "http_failed_rate": failed_rate, "checks_pass_rate": check_rate,
        "data_received_bytes": received.get("count"), "duration_s": duration, "max_vus": max_vus,
        "thresholds": {"p95_ms": p95_limit, "http_failed_rate": error_limit, "checks_pass_rate": 0.99},
        "thresholds_passed": {"p95": p95_ok, "http_errors": errors_ok, "checks": checks_ok},
        "summary_path": str(summary_path.relative_to(ROOT)),
        "console_path": str(console_path.relative_to(ROOT)),
        "raw_path": str(raw_path.relative_to(ROOT)),
    }


def profile_run_worker(job_id: str, profile: str):
    shell = shutil.which("powershell.exe") or shutil.which("pwsh")
    if not shell:
        with jobs_lock:
            jobs[job_id].update(status="failed", output="PowerShell was not found on PATH.")
        return
    run_id = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    command = [shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
               str(ROOT / "tools" / "run_k6.ps1"), "-Profile", profile, "-RunId", run_id]
    try:
        process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, encoding="utf-8", errors="replace", shell=False, bufsize=1)
        assert process.stdout is not None
        for line in process.stdout:
            with jobs_lock:
                if job_id in jobs:
                    jobs[job_id]["output"] = (jobs[job_id]["output"] + line)[-30000:]
        shell_code = process.wait(timeout=1200)
        console_path = ROOT / "results" / profile / f"{run_id}-console.txt"
        console = console_path.read_text(encoding="utf-8-sig", errors="replace") if console_path.exists() else ""
        code_match = re.search(r"(?im)^\s*RUN_EXIT_CODE=(-?\d+)", console)
        code = int(code_match.group(1)) if code_match else shell_code
        if not code_match:
            console_path.parent.mkdir(parents=True, exist_ok=True)
            with console_path.open("a", encoding="utf-8") as stream:
                stream.write(f"\nRUN_EXIT_CODE={code}\n")
        result = profile_result(profile, run_id, code)
        with jobs_lock:
            jobs[job_id].update(status="complete" if code == 0 else "failed", exit_code=code, result=result)
    except Exception as exc:
        with jobs_lock:
            jobs[job_id].update(status="failed", output=(jobs[job_id]["output"] + f"\n{exc}")[-30000:])


def profile_run_history():
    history = []
    for profile in PROFILES:
        folder = ROOT / "results" / profile
        for summary_path in sorted(folder.glob("*-summary.json"), reverse=True):
            run_id = summary_path.name.removesuffix("-summary.json")
            console_path = folder / f"{run_id}-console.txt"
            console = console_path.read_text(encoding="utf-8-sig", errors="replace") if console_path.exists() else ""
            code_match = re.search(r"(?im)^\ufeff?\s*RUN_EXIT_CODE=(-?\d+)", console)
            exit_code = int(code_match.group(1)) if code_match else None
            result = profile_result(profile, run_id, exit_code if exit_code is not None else 0)
            if result.get("message"):
                continue
            passed = result.get("thresholds_passed", {})
            threshold_miss = (
                (result.get("p95_ms") is not None and passed.get("p95") is False)
                or (result.get("http_failed_rate") is not None and passed.get("http_errors") is False)
                or (result.get("checks_pass_rate") is not None and passed.get("checks") is False)
            )
            thresholds_known = all(value is not None for value in (
                result.get("p95_ms"), result.get("http_failed_rate"), result.get("checks_pass_rate")
            ))
            if exit_code is not None and exit_code != 0:
                outcome = f"Échec · code {exit_code}"
            elif threshold_miss:
                outcome = "Seuil non respecté" if exit_code is not None else "Seuil non respecté · code non archivé"
            elif exit_code == 0 and thresholds_known and all(passed.values()):
                outcome = "Réussi · seuils respectés"
            elif thresholds_known and all(passed.values()):
                outcome = "Seuils respectés · code non archivé"
            else:
                outcome = "À vérifier · code de sortie absent"
            stamp = run_id
            try:
                stamp = datetime.strptime(run_id, "%Y%m%d-%H%M%S").replace(tzinfo=timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:
                pass
            history.append({
                "profile": profile, "run_id": run_id, "started_at": stamp,
                "duration_s": result.get("duration_s"), "max_vus": result.get("max_vus"),
                "requests": result.get("requests"), "requests_per_second": result.get("requests_per_second"),
                "p95_ms": result.get("p95_ms"), "http_failed_rate": result.get("http_failed_rate"),
                "checks_pass_rate": result.get("checks_pass_rate"),
                "data_received_bytes": result.get("data_received_bytes"),
                "thresholds_passed": result.get("thresholds_passed"),
                "exit_code": exit_code, "outcome": outcome,
                "summary_path": result.get("summary_path"), "console_path": result.get("console_path"),
            })
    return sorted(history, key=lambda item: item["run_id"], reverse=True)


def parse_duration_seconds(value: str) -> int:
    match = re.fullmatch(r"(\d+)(s|m)", value)
    if not match:
        return 0
    amount, unit = match.groups()
    return int(amount) * (60 if unit == "m" else 1)


def json_file(path: Path, fallback=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return fallback


def comparison_runs():
    items = []
    folder = ROOT / "results" / "comparison"
    for path in sorted(folder.glob("*-paced-*-summary.json"), reverse=True):
        data = json_file(path, {})
        metrics = {m.get("name"): m.get("values", {}) for m in data.get("results", {}).get("metrics", [])}
        checks = {m.get("name"): m.get("values", {}) for m in data.get("results", {}).get("checks", {}).get("metrics", [])}
        label = "AI" if path.name.startswith("ai-") else "Manual"
        run_id = path.name.removeprefix(f"{label.lower()}-paced-").removesuffix("-summary.json")
        exit_code = None
        for transcript in folder.glob(f"paced-comparison-{run_id}-*.txt"):
            match = re.search(rf"(?im)^\s*{label.lower()} exit code:\s*(-?\d+)", transcript.read_text(encoding="utf-8", errors="replace"))
            if match:
                exit_code = int(match.group(1))
                break
        failed_rate = metrics.get("http_req_failed", {}).get("rate")
        check_rate = checks.get("checks_succeeded", {}).get("rate")
        received = metrics.get("data_received", {}).get("count")
        data_status = (
            "Run incomplete: no exit code recorded" if exit_code is None
            else f"k6 exited {exit_code}" if exit_code != 0
            else "All requests failed" if failed_rate == 1
            else "HTTP errors present" if (failed_rate or 0) > 0
            else "Checks failed" if (check_rate is not None and check_rate < 1)
            else "k6 exited 0; see console for thresholds"
        )
        items.append({
            "run": path.name.removesuffix("-summary.json"), "kind": label,
            "exit_code": exit_code,
            "duration_s": data.get("config", {}).get("duration"),
            "requests": metrics.get("http_reqs", {}).get("count"),
            "requests_per_second": metrics.get("http_reqs", {}).get("rate"),
            "p95_ms": metrics.get("http_req_duration", {}).get("p95"),
            "average_ms": metrics.get("http_req_duration", {}).get("avg"),
            "failed_rate": failed_rate,
            "checks_pass_rate": check_rate,
            "data_received_bytes": received,
            "data_status": data_status,
            "k6_version": data.get("metadata", {}).get("k6_version"),
        })
    return items


def status_data():
    plan = json_file(ROOT / "ai" / "output" / "profiles_v1.json", {"profiles": []})
    return {
        "project": "Project 10 — AI-assisted performance testing",
        "system": "Spring Boot Member Service API",
        "api_url": "http://localhost:8000",
        "profiles": plan.get("profiles", []),
        "profile_runs": profile_run_history(),
        "comparisons": comparison_runs(),
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def run_validation():
    python = shutil.which("python") or shutil.which("py")
    k6 = shutil.which("k6")
    if not python:
        return {"ok": False, "output": "Python was not found on PATH."}
    commands = [[python, str(ROOT / "tools" / "validate_plan.py")]]
    if not k6:
        return {"ok": False, "output": "k6 was not found on PATH. Install k6, then restart this dashboard."}
    commands.extend([[k6, "inspect", str(ROOT / "k6" / "generated" / f"{name}.js")] for name in PROFILES])
    messages = []
    for command in commands:
        try:
            result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=60, shell=False)
            output = (result.stdout + result.stderr).strip()
            messages.append(f"$ {' '.join(command[0:2])}\n{output or '(no output)'}")
            if result.returncode:
                return {"ok": False, "output": "\n\n".join(messages)}
        except (OSError, subprocess.TimeoutExpired) as exc:
            messages.append(str(exc))
            return {"ok": False, "output": "\n\n".join(messages)}
    return {"ok": True, "output": "\n\n".join(messages)}


def comparison_worker(job_id: str, order: str):
    shell = shutil.which("powershell.exe") or shutil.which("pwsh")
    if not shell:
        with jobs_lock:
            jobs[job_id].update(status="failed", output="PowerShell was not found on PATH.")
        return
    command = [shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
               str(ROOT / "tools" / "run_comparison.ps1"), "-Order", order]
    try:
        process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, encoding="utf-8", errors="replace", shell=False,
                                   bufsize=1)
        assert process.stdout is not None
        for line in process.stdout:
            with jobs_lock:
                job = jobs.get(job_id)
                if job is not None:
                    job["output"] = (job["output"] + line)[-30000:]
        code = process.wait(timeout=900)
        with jobs_lock:
            jobs[job_id].update(status="complete" if code == 0 else "failed", exit_code=code)
    except Exception as exc:  # surfaced in the dashboard's job log
        with jobs_lock:
            jobs[job_id].update(status="failed", output=(jobs[job_id]["output"] + f"\n{exc}")[-30000:])


def generation_worker(job_id: str, profile: str):
    python = shutil.which("python") or shutil.which("py")
    if not python:
        with jobs_lock:
            jobs[job_id].update(status="failed", output="Python was not found on PATH.")
        return
    command = [python, str(ROOT / "tools" / "generate_with_llm.py"), "--profile", profile,
               "--provider", "groq", "--smoke-seconds", "0"]
    try:
        process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, encoding="utf-8", errors="replace", shell=False, bufsize=1)
        assert process.stdout is not None
        for line in process.stdout:
            with jobs_lock:
                job = jobs.get(job_id)
                if job is not None:
                    job["output"] = (job["output"] + line)[-30000:]
        code = process.wait(timeout=300)
        with jobs_lock:
            jobs[job_id].update(status="complete" if code == 0 else "failed", exit_code=code)
    except Exception as exc:
        with jobs_lock:
            jobs[job_id].update(status="failed", output=(jobs[job_id]["output"] + f"\n{exc}")[-30000:])


class Handler(BaseHTTPRequestHandler):
    server_version = "MemberPerfDashboard/1.0"

    def send_bytes(self, body: bytes, content_type: str, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, value, status=200):
        self.send_bytes(json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", status)

    def do_GET(self):
        route = urlparse(self.path).path
        if route == "/":
            try:
                self.send_bytes((UI / "index.html").read_bytes(), "text/html; charset=utf-8")
            except OSError:
                self.send_error(404)
        elif route == "/api/status":
            self.send_json(status_data())
        elif route == "/api/spec-info":
            spec = json_file(ROOT / "openapi.json", {})
            operations = [{"method": method.upper(), "path": path, "operationId": op.get("operationId")}
                          for path, item in spec.get("paths", {}).items()
                          for method, op in item.items() if isinstance(op, dict) and op.get("operationId")]
            self.send_json({"file": "openapi.json", "title": spec.get("info", {}).get("title", "Member Service API"),
                            "version": spec.get("info", {}).get("version", ""), "operations": operations})
        elif route == "/api/plan/current":
            plan = json_file(ROOT / "ai" / "output" / "profiles_v1.json")
            if plan is None:
                self.send_json({"error": "No saved active plan."}, 404)
            else:
                self.send_json({"plan": plan, "source": "ai/output/profiles_v1.json"})
        elif route in ("/docs/status", "/docs/evaluation", "/docs/runbook"):
            docs = {
                "/docs/status": ROOT / "PROJECT_STATUS_AND_COMPONENTS.md",
                "/docs/evaluation": ROOT / "docs" / "EVALUATION_V0.md",
                "/docs/runbook": ROOT / "docs" / "PHASE4_RUNBOOK.md",
            }
            try:
                self.send_bytes(docs[route].read_bytes(), "text/markdown; charset=utf-8")
            except OSError:
                self.send_error(404)
        elif route == "/api/script":
            profile = parse_qs(urlparse(self.path).query).get("profile", [""])[0]
            if profile not in PROFILES:
                self.send_json({"error": "Unknown profile."}, 400)
                return
            try:
                code = (ROOT / "k6" / "generated" / f"{profile}.js").read_text(encoding="utf-8")
                self.send_json({"profile": profile, "script": code})
            except OSError as exc:
                self.send_json({"error": str(exc)}, 404)
        elif route.startswith("/api/jobs/"):
            job_id = route.removeprefix("/api/jobs/")
            with jobs_lock:
                job = jobs.get(job_id)
                self.send_json(job if job else {"error": "Unknown job."}, 200 if job else 404)
        else:
            self.send_error(404)

    def post_body(self):
        if self.headers.get("Origin") not in (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"):
            self.send_json({"error": "Request origin rejected."}, 403)
            return None
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0 or length > 65536:
                raise ValueError("Request is too large.")
            return json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError) as exc:
            self.send_json({"error": f"Invalid request: {exc}"}, 400)
            return None

    def do_POST(self):
        route = urlparse(self.path).path
        data = self.post_body()
        if data is None:
            return
        if route == "/api/validate":
            self.send_json(run_validation())
        elif route == "/api/run-profile":
            profile = data.get("profile")
            if profile not in PROFILES or data.get("confirmed") is not True:
                self.send_json({"error": "Choose a profile and confirm that you want to send test traffic."}, 400)
                return
            job_id = uuid.uuid4().hex[:12]
            with jobs_lock:
                jobs[job_id] = {"status": "running", "output": f"Starting {profile} k6 profile…\n"}
            threading.Thread(target=profile_run_worker, args=(job_id, profile), daemon=True).start()
            self.send_json({"job_id": job_id})
        elif route == "/api/generate-plan":
            fields = ("request", "expected_users", "sla", "hardware")
            inputs = {key: str(data.get(key, "")).strip() for key in fields}
            if not inputs["request"] or any(len(value) > 3000 for value in inputs.values()):
                self.send_json({"error": "Enter a request and keep each input under 3,000 characters."}, 400)
                return
            if data.get("confirmed") is not True:
                self.send_json({"error": "Confirm the Groq request before generating a plan."}, 400)
                return
            job_id = uuid.uuid4().hex[:12]
            with jobs_lock:
                jobs[job_id] = {"status": "running", "output": "Sending the confirmed request to Groq…\n"}
            threading.Thread(target=generate_plan_worker, args=(job_id, inputs), daemon=True).start()
            self.send_json({"job_id": job_id})
        elif route == "/api/plan/activate":
            try:
                result = activate_plan(str(data.get("attempt_id", "")))
                self.send_json({"ok": True, **result})
            except (OSError, ValueError) as exc:
                self.send_json({"error": str(exc)}, 400)
        elif route == "/api/render":
            self.send_json(render_active_plan())
        elif route == "/api/comparison":
            order = data.get("order")
            if order not in ("ai-first", "manual-first"):
                self.send_json({"error": "Choose ai-first or manual-first."}, 400)
                return
            job_id = uuid.uuid4().hex[:12]
            with jobs_lock:
                jobs[job_id] = {"status": "running", "output": "Starting comparison...\n"}
            threading.Thread(target=comparison_worker, args=(job_id, order), daemon=True).start()
            self.send_json({"job_id": job_id})
        elif route == "/api/generate":
            profile = data.get("profile")
            if data.get("confirmed") is not True or profile not in PROFILES:
                self.send_json({"error": "Confirm the Groq request and choose a valid profile."}, 400)
                return
            job_id = uuid.uuid4().hex[:12]
            with jobs_lock:
                jobs[job_id] = {"status": "running", "output": "Sending the explicitly approved Groq request…\n"}
            threading.Thread(target=generation_worker, args=(job_id, profile), daemon=True).start()
            self.send_json({"job_id": job_id})
        else:
            self.send_error(404)

    def log_message(self, fmt, *args):
        print(f"[{self.log_date_time_string()}] {fmt % args}")


if __name__ == "__main__":
    print(f"Project 10 dashboard: http://127.0.0.1:{PORT}")
    print("Loopback only. Opening the page does not call an LLM or run a test.")
    try:
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard stopped.")
