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
            "p95_ms": metrics.get("http_req_duration", {}).get("p95"),
            "failed_rate": failed_rate,
            "checks_pass_rate": check_rate,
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
            if length < 0 or length > 16384:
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
