"""Render the saved AI load plan into safe, read-only k6 V0 scripts."""

import json
import re
import sys
from pathlib import Path
from validate_plan import validate_plan_file

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "ai" / "output" / "profiles_v1.json"
OUT = ROOT / "k6" / "generated"

# V0 only uses deterministic GET operations so repeated runs cannot alter seed data.
READS = {
    "findOneMemberById": ("GET", "/members/1"),
    "findOneMemberByCin": ("GET", "/members/search/cin?cin=E0000000"),
    "findOneMemberByEmail": ("GET", "/members/search/email?email=ens0%40lab.tn"),
    "findEtudiantsByEncadrant": ("GET", "/members/enseignant/1/etudiants"),
    "findMembers": ("GET", "/members"),
    # Present in the project's OpenAPI file and controller; keep a bounded page size.
    "findMembersPaginated": ("GET", "/members/page?page=0&size=100"),
}
KNOWN_OPERATIONS = set(READS) | {
    "addMember", "addMember_1", "updateMember", "updateMember_1", "deleteMember"
}
EXPECTED_PROFILES = {"smoke", "load", "stress", "spike", "soak"}


def duration_seconds(value: str) -> int:
    match = re.fullmatch(r"(\d+)(s|m)", value)
    if not match:
        raise ValueError(f"Unsupported stage duration: {value!r} (use e.g. 30s or 2m)")
    amount, unit = match.groups()
    return int(amount) * (60 if unit == "m" else 1)


def render(profile: dict) -> str:
    stages = profile.get("stages", [])
    traffic = profile.get("traffic_mix", [])
    thresholds = profile.get("thresholds", {})
    if not stages or not traffic:
        raise ValueError(f"Profile {profile.get('name')} must include stages and traffic_mix")

    selected = [item for item in traffic if item.get("operationId") in READS and item.get("percent", 0) > 0]
    if not selected:
        raise ValueError(f"Profile {profile.get('name')} has no supported read operations")
    total = sum(item["percent"] for item in selected)
    cumulative = 0
    cases = []
    for item in selected:
        operation = item["operationId"]
        cumulative += item["percent"]
        method, path = READS[operation]
        cases.append(f"  if (draw < {cumulative}) return {{ operation: {json.dumps(operation)}, method: {json.dumps(method)}, path: {json.dumps(path)} }};")
    cases[-1] = cases[-1].replace(f"draw < {cumulative}", "draw < total")

    stage_lines = []
    for stage in stages:
        duration_seconds(stage["duration"])
        stage_lines.append(
            "      { duration: %s, target: %d }," % (json.dumps(stage["duration"]), int(stage["target"]))
        )
    p95 = int(thresholds["http_req_duration_p95_ms"])
    error_rate = float(thresholds["http_req_failed_rate"])
    name = profile["name"]

    return f'''// Generated from ai/output/profiles_v1.json by tools/generate_k6.py.
// V0 safety scope: read operations only. AI write traffic is excluded to protect seed data.
import http from 'k6/http';
import {{ check }} from 'k6';

const baseUrl = (__ENV.BASE_URL || 'http://localhost:8000').replace(/\\/$/, '');
const total = {total};

export const options = {{
  scenarios: {{
    {name}: {{
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
{chr(10).join(stage_lines)}
      ],
      gracefulRampDown: '10s',
    }},
  }},
  thresholds: {{
    http_req_duration: ['p(95)<{p95}'],
    http_req_failed: ['rate<{error_rate}'],
    checks: ['rate>0.99'],
  }},
}};

function chooseOperation() {{
  const draw = Math.random() * total;
{chr(10).join(cases)}
}}

export default function () {{
  const op = chooseOperation();
  const response = http.request(op.method, `${{baseUrl}}${{op.path}}`, null, {{ tags: {{ operation: op.operation }} }});
  check(response, {{ [`${{op.operation}} returns HTTP 200`]: (r) => r.status === 200 }});
}}
'''


def main() -> int:
    try:
        data = validate_plan_file()
        profiles = data.get("profiles")
        if not isinstance(profiles, list) or not profiles:
            raise ValueError("plan must contain a non-empty profiles array")
        names = set()
        for profile in profiles:
            name = profile.get("name")
            if name not in EXPECTED_PROFILES:
                raise ValueError(f"unknown profile name: {name}")
            if name in names:
                raise ValueError(f"duplicate profile name: {name}")
            names.add(name)
            mix = profile.get("traffic_mix", [])
            for item in mix:
                operation = item.get("operationId")
                percent = item.get("percent")
                if operation not in KNOWN_OPERATIONS:
                    raise ValueError(f"{name}: unknown operationId: {operation}")
                if not isinstance(percent, (int, float)) or percent < 0:
                    raise ValueError(f"{name}: invalid percentage for {operation}")
            if not mix or sum(item.get("percent", 0) for item in mix) != 100:
                raise ValueError(f"{name}: traffic_mix percentages must sum to 100")
            thresholds = profile.get("thresholds", {})
            if int(thresholds.get("http_req_duration_p95_ms", 0)) <= 0:
                raise ValueError(f"{name}: p95 threshold must be positive")
            error_rate = float(thresholds.get("http_req_failed_rate", -1))
            if not 0 <= error_rate <= 1:
                raise ValueError(f"{name}: error-rate threshold must be between 0 and 1")
            for stage in profile.get("stages", []):
                duration_seconds(stage["duration"])
                if int(stage["target"]) < 0:
                    raise ValueError(f"{name}: stage targets cannot be negative")
            if name == "soak" and sum(duration_seconds(s["duration"]) for s in profile["stages"]) >= 600:
                raise ValueError("soak profile must be under 10 minutes")
        if names != EXPECTED_PROFILES:
            raise ValueError(f"plan profiles must be exactly: {', '.join(sorted(EXPECTED_PROFILES))}")
        OUT.mkdir(parents=True, exist_ok=True)
        for profile in profiles:
            destination = OUT / f"{profile['name']}.js"
            destination.write_text(render(profile), encoding="utf-8")
            print(f"Generated {destination.relative_to(ROOT)}")
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        print(f"Plan generation failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
