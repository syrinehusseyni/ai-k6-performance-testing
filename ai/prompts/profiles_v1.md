# Prompt P1 – load profiles (v1)

## System
You are a performance test engineer. You design load test profiles for a REST API.
Return ONLY valid JSON matching the schema given. No markdown, no commentary.
Every numeric parameter must have a short justification.

## User
SYSTEM UNDER TEST
- Base URL: http://localhost:8000
- OpenAPI spec:
<<<
{{PASTE openapi.json HERE}}
>>>

ENVIRONMENT FACTS
- Database: PostgreSQL, 500 teachers (ids 1-500) and 5000 students (ids 501-5500).
- Existing cin values: E0000000..E0000499 (teachers), S0000000..S0004999 (students).
- Existing emails: ens{i}@lab.tn (i 0..499), etu{i}@lab.tn (i 0..4999).
- Teacher i has id i+1; student i has id i+501.
- cin and email must be unique when creating members.
- Single machine, no authentication.

EXPECTED TRAFFIC
Internal website of a research lab. Mostly read traffic (member lookup by id,
search by cin or email, list of students of a supervisor), with occasional
creation, update and deletion of members by administrators.

TASK
Produce 5 test profiles: smoke, load, stress, spike, soak.
For each profile give: purpose, stages (duration + target VUs), a traffic mix
(operationId -> percentage, summing to 100), thresholds
(p95 latency in ms, max error rate), and a justification for each parameter.
Keep soak under 10 minutes for this lab environment.

JSON SCHEMA
{
  "profiles": [
    {
      "name": "smoke|load|stress|spike|soak",
      "purpose": "string",
      "stages": [{"duration": "30s", "target": 10, "justification": "string"}],
      "traffic_mix": [{"operationId": "string", "percent": 0, "justification": "string"}],
      "thresholds": {"http_req_duration_p95_ms": 0, "http_req_failed_rate": 0.0, "justification": "string"}
    }
  ]
}