#!/usr/bin/env python3
"""Generate ONE k6 script for ONE profile with an LLM, check it, and log everything.

Input : ai/output/profiles_v1.json (plan) + openapi.json (real operations)
Output: ai/output/script_attempts/<profile>_<strategy>_<NN>/  (prompt, raw response, script, meta)
        k6/ai-generated/<profile>_<strategy>_<NN>.js          (candidate, NEVER edited by this tool)
        prompt-log.jsonl                                       (one JSON line appended per attempt)

Ways to get the model's answer:
  --provider groq     calls Groq Chat Completions (needs GROQ_API_KEY in environment or .env)
  --provider anthropic calls Anthropic Messages API (needs ANTHROPIC_API_KEY)
  --provider gemini   calls Gemini generateContent (needs GEMINI_API_KEY)
  --mode import        imports an answer saved in a text file
Use --prompt-only to just print/save the prompt (no attempt is recorded).

Checks recorded (nothing is edited or repaired here):
  k6 inspect (syntax) | short smoke run | read-only | valid paths | plan conformity | operation coverage
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "ai" / "output" / "profiles_v1.json"
SPEC = ROOT / "openapi.json"
ATTEMPTS = ROOT / "ai" / "output" / "script_attempts"
CANDIDATES = ROOT / "k6" / "ai-generated"
OUTBOX = ROOT / "ai" / "prompts" / "outbox"
LOG = ROOT / "prompt-log.jsonl"

# Values copied from the existing generated scripts (k6/generated/load.js), so every script uses the same data.
TEST_DATA = {"member id": "1", "cin": "E0000000", "email": "ens0@lab.tn", "supervisor (enseignant) id": "1"}

EXAMPLE = """```javascript
import http from 'k6/http';
import { check } from 'k6';
const baseUrl = (__ENV.BASE_URL || 'http://localhost:8000').replace(/\\/$/, '');
export const options = {
  scenarios: { demo: { executor: 'ramping-vus', startVUs: 0,
    stages: [ { duration: '30s', target: 5 }, { duration: '30s', target: 0 } ], gracefulRampDown: '10s' } },
  thresholds: { http_req_duration: ['p(95)<800'], http_req_failed: ['rate<0.02'], checks: ['rate>0.99'] },
};
const ops = [ { name: 'listItems', weight: 60, path: '/items' }, { name: 'getItem', weight: 40, path: '/items/7' } ];
export default function () {
  let r = Math.random() * 100, acc = 0, op = ops[ops.length - 1];
  for (const o of ops) { acc += o.weight; if (r < acc) { op = o; break; } }
  const res = http.get(`${baseUrl}${op.path}`, { tags: { operation: op.name } });
  check(res, { [`${op.name} status 200`]: (x) => x.status === 200, [`${op.name} body not empty`]: (x) => !!x.body && x.body.length > 0 });
}
```"""


def load_env():
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def resolve(spec, p):
    if "$ref" in p:
        node = spec
        for part in p["$ref"].lstrip("#/").split("/"):
            node = node[part]
        return node
    return p


def read_operations(spec):
    ops = {}
    for path, item in spec["paths"].items():
        for method, op in item.items():
            if method.lower() != "get" or not isinstance(op, dict):
                continue
            params = [resolve(spec, p) for p in item.get("parameters", []) + op.get("parameters", [])]
            ops[op["operationId"]] = {"method": "GET", "path": path,
                                      "params": [{"name": p["name"], "in": p["in"], "required": p.get("required", False)} for p in params]}
    return ops


def build_prompt(profile, ops, strategy, think):
    read_mix = [m for m in profile["traffic_mix"] if m["operationId"] in ops]
    excluded = [m["operationId"] for m in profile["traffic_mix"] if m["operationId"] not in ops]
    total = sum(m["percent"] for m in read_mix)
    mix = [{"operationId": m["operationId"], "weight_percent": round(100 * m["percent"] / total, 2), **ops[m["operationId"]]} for m in read_mix]
    stages = [{"duration": s["duration"], "target": s["target"]} for s in profile["stages"]]
    th = profile["thresholds"]
    rules = [
        "Reply with exactly ONE fenced ```javascript code block and nothing else.",
        "Write a k6 script as an ES module: import http from 'k6/http'; import { check } from 'k6';" + (" import { sleep } from 'k6';" if think else ""),
        f"Define `export const options` with ONE scenario named '{profile['name']}', executor 'ramping-vus', startVUs 0, gracefulRampDown '10s', and EXACTLY these stages in this order: {json.dumps(stages)}.",
        f"Thresholds: http_req_duration: ['p(95)<{th['http_req_duration_p95_ms']}'], http_req_failed: ['rate<{th['http_req_failed_rate']}'], checks: ['rate>0.99'].",
        "Base URL: const baseUrl = (__ENV.BASE_URL || 'http://localhost:8000').replace(/\\/$/, '');",
        "Each iteration sends exactly ONE request, chosen at random with the weights below. Use only the listed operations, with the listed method, path and parameter names.",
        "Use only these test values and URL-encode query values with encodeURIComponent: " + json.dumps(TEST_DATA) + ".",
        "Tag every request with tags: { operation: '<operationId>' }. For every response, run a check that the status is 200 AND that the body is not empty; put the operationId in the check names.",
        "READ-ONLY: never send POST, PUT, PATCH or DELETE requests.",
        (f"After each request call sleep({think})." if think else "No think time: do not call sleep()."),
        "Do not import anything other than 'k6' modules.",
    ]
    parts = [
        f"You generate k6 performance-test scripts for a Spring Boot REST API (Member Service).\n\n## Profile: {profile['name']}\nPurpose: {profile['purpose']}",
        "## Operations to call (read-only subset of the plan, weights renormalised to 100)\n```json\n" + json.dumps(mix, indent=1) + "\n```",
        "Write operations in the plan are excluded for safety (V0 scope): " + (", ".join(excluded) or "none"),
        "## Rules\n" + "\n".join(f"{i}. {r}" for i, r in enumerate(rules, 1)),
    ]
    if strategy == "few_shot":
        parts.append("## Style example (a DIFFERENT API; follow the structure, not the content)\n" + EXAMPLE)
    return "\n\n".join(parts) + "\n"


def call_api(provider, prompt, model, temperature):
    """Call the selected hosted model and return (text, usage metadata)."""
    t0 = time.time()

    if provider == "groq":
        key = os.environ.get("GROQ_API_KEY")
        if not key:
            sys.exit("GROQ_API_KEY is not set (environment or .env). Add it to .env and retry.")
        body = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_completion_tokens": 4000,
            "stream": False,
        }
        if temperature is not None:
            body["temperature"] = temperature
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "content-type": "application/json",
                "authorization": f"Bearer {key}",
                # Cloudflare may block urllib's default Python-urllib user agent.
                "User-Agent": "member-service-perf/1.0 (k6-script-generator)",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                data = json.load(r)
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:1000]
            sys.exit(f"Groq API error {e.code}: {detail}")
        except urllib.error.URLError as e:
            sys.exit(f"Could not reach Groq API: {e}")

        choices = data.get("choices", [])
        if not choices:
            sys.exit(f"Groq returned no choices: {json.dumps(data)[:1000]}")
        content = choices[0].get("message", {}).get("content")
        if not isinstance(content, str) or not content.strip():
            sys.exit("Groq returned an empty response. Try again or choose another model.")
        u = data.get("usage", {})
        return content, {
            "input_tokens": u.get("prompt_tokens"),
            "output_tokens": u.get("completion_tokens"),
            "latency_s": round(time.time() - t0, 2),
        }

    if provider == "anthropic":
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            sys.exit("ANTHROPIC_API_KEY is not set (environment or .env).")
        body = {"model": model, "max_tokens": 4000, "messages": [{"role": "user", "content": prompt}]}
        if temperature is not None:
            body["temperature"] = temperature
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages", data=json.dumps(body).encode("utf-8"),
            headers={"content-type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"},
        )
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                data = json.load(r)
        except urllib.error.HTTPError as e:
            sys.exit(f"Anthropic API error {e.code}: {e.read().decode(errors='replace')[:1000]}")
        except urllib.error.URLError as e:
            sys.exit(f"Could not reach Anthropic API: {e}")
        content = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        u = data.get("usage", {})
        return content, {
            "input_tokens": u.get("input_tokens"),
            "output_tokens": u.get("output_tokens"),
            "latency_s": round(time.time() - t0, 2),
        }

    if provider == "gemini":
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            sys.exit("GEMINI_API_KEY is not set (environment or project-root .env).")
        model_name = urllib.parse.quote(model, safe="-")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
        generation_config = {"maxOutputTokens": 4000}
        if temperature is not None:
            generation_config["temperature"] = temperature
        body = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": generation_config,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "content-type": "application/json",
                "x-goog-api-key": key,
                "User-Agent": "member-service-perf/1.0 (k6-script-generator)",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=180) as response:
                data = json.load(response)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:1000]
            sys.exit(f"Gemini API error {exc.code}: {detail}")
        except urllib.error.URLError as exc:
            sys.exit(f"Could not reach Gemini API: {exc.reason}")

        candidates = data.get("candidates", [])
        parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
        content = "".join(part.get("text", "") for part in parts if isinstance(part, dict))
        if not content.strip():
            feedback = data.get("promptFeedback", {})
            sys.exit(f"Gemini returned no text candidate. Prompt feedback: {json.dumps(feedback)[:800]}")
        usage = data.get("usageMetadata", {})
        return content, {
            "input_tokens": usage.get("promptTokenCount"),
            "output_tokens": usage.get("candidatesTokenCount"),
            "latency_s": round(time.time() - t0, 2),
        }

    sys.exit(f"Unsupported provider: {provider}")


def extract_code(text):
    m = re.search(r"```(?:javascript|js|typescript)?\s*\n(.*?)```", text, re.S | re.I)
    if m:
        return m.group(1).strip() + "\n"
    return text.strip() + "\n" if "import http" in text else None


def template_regex(path):
    return re.compile("^" + re.sub(r"\\\{[^/]*?\\\}", "[^/]+", re.escape(path)) + "$")


def _mask_js_strings_and_comments(code):
    """Blank non-code text while preserving offsets/braces for simple loop checks."""
    chars = list(code)
    state = "code"
    i = 0
    while i < len(chars):
        ch = chars[i]
        nxt = chars[i + 1] if i + 1 < len(chars) else ""
        if state == "code":
            if ch == "'":
                state = "single"
                chars[i] = " "
            elif ch == '"':
                state = "double"
                chars[i] = " "
            elif ch == "`":
                state = "template"
                chars[i] = " "
            elif ch == "/" and nxt == "/":
                state = "line_comment"
                chars[i] = chars[i + 1] = " "
                i += 1
            elif ch == "/" and nxt == "*":
                state = "block_comment"
                chars[i] = chars[i + 1] = " "
                i += 1
        elif state in ("single", "double", "template"):
            quote = {"single": "'", "double": '"', "template": "`"}[state]
            if ch == "\\":
                chars[i] = " " if ch != "\n" else ch
                if i + 1 < len(chars):
                    chars[i + 1] = " " if chars[i + 1] != "\n" else "\n"
                    i += 1
            elif ch == quote:
                chars[i] = " "
                state = "code"
            elif ch != "\n":
                chars[i] = " "
        elif state == "line_comment":
            if ch == "\n":
                state = "code"
            else:
                chars[i] = " "
        elif state == "block_comment":
            if ch == "*" and nxt == "/":
                chars[i] = chars[i + 1] = " "
                i += 1
                state = "code"
            elif ch != "\n":
                chars[i] = " "
        i += 1
    return "".join(chars)


def _http_request_inside_loop(code):
    """Heuristic policy guard: reject direct k6 HTTP calls inside for/while/do loops."""
    clean = _mask_js_strings_and_comments(code)
    loop_start = re.compile(r"\b(?:for|while)\s*\([^)]*\)\s*\{|\bdo\s*\{")
    request = re.compile(r"\bhttp\.(?:get|request|post|put|patch|del|delete)\s*\(", re.I)
    for match in loop_start.finditer(clean):
        open_brace = clean.find("{", match.start(), match.end())
        depth = 1
        i = open_brace + 1
        while i < len(clean) and depth:
            if clean[i] == "{":
                depth += 1
            elif clean[i] == "}":
                depth -= 1
            i += 1
        if depth == 0 and request.search(clean, open_brace + 1, i - 1):
            return True
    return False


def policy_checks(code, profile, ops):
    res = {}
    res["has_base_url_env"] = "__ENV.BASE_URL" in code
    res["has_default_function"] = "export default function" in code
    res["has_checks"] = "check(" in code
    res["uses_ramping_vus"] = "ramping-vus" in code
    res["read_only"] = not (re.search(r"http\.(post|put|patch|del|delete)\s*\(", code, re.I) or re.search(r"""['"](POST|PUT|PATCH|DELETE)['"]""", code))
    res["one_request_per_iteration"] = not _http_request_inside_loop(code)
    miss = []
    for s in profile["stages"]:
        d, t = re.escape(s["duration"]), s["target"]
        if not (re.search(rf"""duration\s*:\s*['"]{d}['"]\s*,\s*target\s*:\s*{t}\b""", code) or re.search(rf"""target\s*:\s*{t}\s*,\s*duration\s*:\s*['"]{d}['"]""", code)):
            miss.append(f"{s['duration']}->{s['target']}")
    res["stages_match_plan"] = not miss
    res["stages_missing"] = miss
    th = profile["thresholds"]
    p95 = [float(x) for x in re.findall(r"p\(95\)\s*<\s*([0-9.]+)", code)]
    rates = [float(x) for x in re.findall(r"rate\s*<\s*([0-9.]+)", code)]
    res["thresholds_match_plan"] = th["http_req_duration_p95_ms"] in p95 and th["http_req_failed_rate"] in rates
    # Inspect route strings and template-literal route segments, not arbitrary slash
    # characters. Scanning all slashes misclassified regex literals such as /\/$/ as
    # a route (the false `/,` reported for a valid repaired candidate).
    path_literals = re.findall(r"['\"](/[^'\"\s]*)['\"]", code)
    path_literals.extend(re.findall(r"`(/[^`\s]*)`", code))
    path_literals.extend(re.findall(r"`[^`]*?\$\{[^}]+\}(/[^`]*)`", code))
    lits = [re.sub(r"\$\{.*?\}", "x", path).split("?")[0] for path in path_literals]
    regs = {k: template_regex(v["path"]) for k, v in ops.items()}
    bad = [l for l in lits if not any(r.match(l) for r in regs.values())
           and not (l.endswith("/") and any(v["path"].startswith(l) for v in ops.values()))]
    res["invalid_paths"] = sorted(set(bad))
    res["paths_valid"] = not bad and bool(lits)
    planned = [m["operationId"] for m in profile["traffic_mix"] if m["operationId"] in ops]
    covered = [o for o in planned if any(regs[o].match(l) for l in lits)]
    res["operation_coverage"] = round(len(covered) / len(planned), 2) if planned else None
    res["operations_missing"] = [o for o in planned if o not in covered]
    return res


def k6_inspect(script):
    k6 = shutil.which("k6")
    if not k6:
        return None, "k6 not found on PATH"
    env = {key: value for key, value in os.environ.items() if key != "SSLKEYLOGFILE"}
    r = subprocess.run([k6, "inspect", str(script)], capture_output=True, text=True, timeout=60, env=env)
    return r.returncode == 0, (r.stdout + r.stderr)[-1200:]


def k6_smoke(script, outdir, seconds, base_url):
    """Short validation run on a TEMPORARY COPY whose stages are replaced by 1 VU for a few seconds.
    (A real smoke/load ramp starts at 0 VUs, so a short window of the original would send no request.)
    The candidate file itself is never modified."""
    k6 = shutil.which("k6")
    if not k6:
        return None, "k6 not found on PATH"
    src = Path(script).read_text(encoding="utf-8")
    quick = f"stages: [ {{ duration: '1s', target: 1 }}, {{ duration: '{max(seconds - 5, 3)}s', target: 1 }} ]"
    variant, n = re.subn(r"stages\s*:\s*\[.*?\]", quick, src, count=1, flags=re.S)
    tmp = Path(outdir) / "smoke_validation_variant.js"
    tmp.write_text(variant, encoding="utf-8")
    outfile = Path(outdir) / "smoke_validation_raw.json"
    env = {key: value for key, value in os.environ.items() if key != "SSLKEYLOGFILE"}
    env["BASE_URL"] = base_url
    cmd = [k6, "run", "--quiet", "--out", f"json={outfile}", str(tmp)]
    returncode = None
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=seconds + 25, env=env)
        log = r.stdout + r.stderr
        returncode = r.returncode
    except subprocess.TimeoutExpired as e:
        dec = lambda x: x.decode(errors="ignore") if isinstance(x, bytes) else (x or "")
        log = dec(e.stdout) + dec(e.stderr)
    reqs = chk_n = chk_ok = failed_bad = 0
    try:
        with open(outfile, encoding="utf-8", errors="ignore") as f:
            for line in f:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                if o.get("type") != "Point":
                    continue
                m, v = o.get("metric"), o["data"].get("value")
                if m == "http_reqs":
                    reqs += 1
                elif m == "checks":
                    chk_n += 1
                    chk_ok += 1 if v == 1 else 0
                elif m == "http_req_failed" and v == 1:
                    failed_bad += 1
    except FileNotFoundError:
        pass
    err_lines = [l for l in log.splitlines() if re.search(r"level=error|GoError|Uncaught|ReferenceError|TypeError|SyntaxError", l)
                 and "thresholds on metrics" not in l]
    threshold_lines = [l for l in log.splitlines() if "thresholds on metrics" in l.lower()]
    rate = (chk_ok / chk_n) if chk_n else 0.0
    ok = (returncode == 0 and reqs >= 1 and rate >= 0.99 and failed_bad == 0
          and not err_lines and not threshold_lines)
    return ok, {"seconds": seconds, "stages_replaced_for_validation": n == 1, "requests": reqs,
                "check_pass_rate": round(rate, 4), "failed_requests": failed_bad,
                "exit_code": returncode, "threshold_failures": threshold_lines[:3],
                "script_errors": err_lines[:3], "log_tail": log[-400:]}


def next_index(profile, strategy):
    ATTEMPTS.mkdir(parents=True, exist_ok=True)
    nums = [int(m.group(1)) for d in ATTEMPTS.glob(f"{profile}_{strategy}_*") if (m := re.search(r"_(\d+)$", d.name))]
    return max(nums, default=0) + 1


def main():
    load_env()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", required=True, choices=["smoke", "load", "stress", "spike", "soak"])
    ap.add_argument("--strategy", default="zero_shot", choices=["zero_shot", "few_shot"])
    ap.add_argument("--mode", default="api", choices=["api", "import"])
    ap.add_argument("--provider", default=os.environ.get("LLM_PROVIDER", "groq"), choices=["groq", "anthropic", "gemini"],
                    help="hosted API provider (default: groq; ignored in import mode)")
    ap.add_argument("--import-file", help="file holding the model's answer (mode import)")
    ap.add_argument("--model", default=None,
                    help="provider model ID; defaults to Gemini gemini-3.8-flash or Groq openai/gpt-oss-120b")
    ap.add_argument("--temperature", type=float, default=None)
    ap.add_argument("--think", type=float, default=0, help="think time in seconds after each request (default 0, same as V0)")
    ap.add_argument("--smoke-seconds", type=int, default=20, help="length of the validation run, 0 = skip")
    ap.add_argument("--base-url", default="http://localhost:8000")
    ap.add_argument("--prompt-only", action="store_true")
    a = ap.parse_args()
    a.model = a.model or os.environ.get("LLM_MODEL") or (
        "gemini-3.8-flash" if a.provider == "gemini" else "openai/gpt-oss-120b"
    )

    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    profile = next(p for p in plan["profiles"] if p["name"] == a.profile)
    ops = read_operations(json.loads(SPEC.read_text(encoding="utf-8")))
    prompt = build_prompt(profile, ops, a.strategy, a.think)

    if a.prompt_only:
        OUTBOX.mkdir(parents=True, exist_ok=True)
        f = OUTBOX / f"{a.profile}_{a.strategy}_prompt.md"
        f.write_text(prompt, encoding="utf-8")
        print(prompt); print(f"\n[prompt saved to {f}]")
        return

    idx = next_index(a.profile, a.strategy)
    run_id = f"{a.profile}_{a.strategy}_{idx:02d}"
    adir = ATTEMPTS / run_id
    adir.mkdir(parents=True)
    (adir / "prompt.md").write_text(prompt, encoding="utf-8")

    if a.mode == "api":
        raw, usage = call_api(a.provider, prompt, a.model, a.temperature)
    else:
        if not a.import_file:
            sys.exit("--mode import needs --import-file")
        raw, usage = Path(a.import_file).read_text(encoding="utf-8"), {"input_tokens": None, "output_tokens": None, "latency_s": None}
    (adir / "response_raw.txt").write_text(raw, encoding="utf-8")

    code = extract_code(raw)
    meta = {"run_id": run_id, "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "profile": a.profile,
            "strategy": a.strategy, "mode": a.mode, "provider": a.provider if a.mode == "api" else "import",
            "model": a.model, "temperature": a.temperature, "think_time_s": a.think,
            "prompt_sha256": sha(prompt), "response_sha256": sha(raw), **usage,
            "plan_file": str(PLAN.relative_to(ROOT)), "human_edited": None, "repair_attempts": 0}
    if code is None:
        meta.update(code_extracted=False, first_try_valid=False)
        print("No code block found in the response.")
    else:
        CANDIDATES.mkdir(parents=True, exist_ok=True)
        cand = CANDIDATES / f"{run_id}.js"
        cand.write_text(code, encoding="utf-8")
        (adir / "script.js").write_text(code, encoding="utf-8")
        meta.update(code_extracted=True, script_sha256=sha(code), candidate=str(cand.relative_to(ROOT)))
        pol = policy_checks(code, profile, ops)
        ins_ok, ins_log = k6_inspect(cand)
        meta["policy"] = pol
        meta["k6_inspect_ok"], meta["k6_inspect_log"] = ins_ok, ins_log
        smoke_ok, smoke = (None, "skipped")
        if a.smoke_seconds > 0 and ins_ok:
            smoke_ok, smoke = k6_smoke(cand, adir, a.smoke_seconds, a.base_url)
        meta["smoke_validation_ok"], meta["smoke_validation"] = smoke_ok, smoke
        if ins_ok is None:
            meta["first_try_valid"] = None
        else:
            # A candidate is valid only when it executes and conforms to the requested
            # workload, not merely when its syntax and paths look plausible.
            meta["first_try_valid"] = bool(
                ins_ok
                and smoke_ok
                and pol["read_only"]
                and pol["paths_valid"]
                and pol["stages_match_plan"]
                and pol["thresholds_match_plan"]
                and pol["has_checks"]
                and pol["one_request_per_iteration"]
                and pol["operation_coverage"] == 1.0
            )
    (adir / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({k: meta.get(k) for k in ["timestamp_utc", "run_id", "profile", "strategy", "mode", "provider", "model", "temperature",
                "prompt_sha256", "script_sha256", "input_tokens", "output_tokens", "latency_s", "k6_inspect_ok",
                "smoke_validation_ok", "first_try_valid", "human_edited", "repair_attempts"]}, ensure_ascii=False) + "\n")

    pol = meta.get("policy", {})
    print(f"\n=== {run_id} ===")
    for k in ["k6_inspect_ok", "smoke_validation_ok", "first_try_valid"]:
        print(f"{k:24}: {meta.get(k)}")
    for k in ["read_only", "paths_valid", "stages_match_plan", "thresholds_match_plan", "operation_coverage", "has_checks"]:
        print(f"{k:24}: {pol.get(k)}")
    if pol.get("invalid_paths"): print("invalid paths           :", pol["invalid_paths"])
    if pol.get("operations_missing"): print("operations missing      :", pol["operations_missing"])
    if pol.get("stages_missing"): print("stages missing          :", pol["stages_missing"])
    print(f"details: {adir / 'meta.json'}")


if __name__ == "__main__":
    main()

