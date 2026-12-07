Repair the invalid k6 script below. This is repair attempt 2 of 2.

Return exactly one fenced ```javascript code block and no commentary. Preserve the requested profile; only fix the reported validation failures. Each VU iteration must send exactly ONE request, selected using the operation weights below; do not loop through all operations and send one request to each. Do not introduce writes. Do not invent endpoints or test data.

Profile:
{
  "name": "smoke",
  "purpose": "Verify that all REST API endpoints are operational under minimal load and that the application returns correct HTTP responses before running larger tests.",
  "stages": [
    {
      "duration": "30s",
      "target": 1,
      "justification": "One virtual user is sufficient to verify basic functionality without generating significant database load."
    },
    {
      "duration": "30s",
      "target": 3,
      "justification": "Three virtual users provide a small concurrency check while keeping the test environment safe."
    }
  ],
  "thresholds": {
    "http_req_duration_p95_ms": 1000,
    "http_req_failed_rate": 0.05,
    "justification": "A 1000 ms p95 and 5% maximum error rate provide reasonable initial checks while allowing for application startup and database initialization."
  }
}

Allowed read-only operations:
[
  {
    "operationId": "findOneMemberById",
    "weight_percent": 27.78,
    "method": "GET",
    "path": "/members/{id}",
    "params": [
      {
        "name": "id",
        "in": "path",
        "required": true
      }
    ]
  },
  {
    "operationId": "findOneMemberByCin",
    "weight_percent": 16.67,
    "method": "GET",
    "path": "/members/search/cin",
    "params": [
      {
        "name": "cin",
        "in": "query",
        "required": true
      }
    ]
  },
  {
    "operationId": "findOneMemberByEmail",
    "weight_percent": 16.67,
    "method": "GET",
    "path": "/members/search/email",
    "params": [
      {
        "name": "email",
        "in": "query",
        "required": true
      }
    ]
  },
  {
    "operationId": "findEtudiantsByEncadrant",
    "weight_percent": 22.22,
    "method": "GET",
    "path": "/members/enseignant/{id}/etudiants",
    "params": [
      {
        "name": "id",
        "in": "path",
        "required": true
      }
    ]
  },
  {
    "operationId": "findMembers",
    "weight_percent": 16.67,
    "method": "GET",
    "path": "/members",
    "params": []
  }
]

Validation failures and evidence:
{
  "valid": false,
  "static_valid": false,
  "failures": [
    "smoke",
    "one_request_per_iteration"
  ],
  "requirements": {
    "k6_inspect": true,
    "smoke": false,
    "read_only": true,
    "paths_valid": true,
    "stages_match_plan": true,
    "thresholds_match_plan": true,
    "has_checks": true,
    "one_request_per_iteration": false,
    "all_operations_covered": true
  },
  "policy": {
    "has_base_url_env": true,
    "has_default_function": true,
    "has_checks": true,
    "uses_ramping_vus": true,
    "read_only": true,
    "one_request_per_iteration": false,
    "stages_match_plan": true,
    "stages_missing": [],
    "thresholds_match_plan": true,
    "invalid_paths": [],
    "paths_valid": true,
    "operation_coverage": 1.0,
    "operations_missing": []
  },
  "k6_inspect_log": "\n          \"duration\": \"30s\",\n          \"target\": 3\n        }\n      ],\n      \"gracefulRampDown\": \"10s\"\n    }\n  },\n  \"executionSegment\": null,\n  \"executionSegmentSequence\": null,\n  \"noSetup\": null,\n  \"setupTimeout\": null,\n  \"noTeardown\": null,\n  \"teardownTimeout\": null,\n  \"handleSummaryTimeout\": null,\n  \"rps\": null,\n  \"dns\": {\n    \"ttl\": null,\n    \"select\": null,\n    \"policy\": null\n  },\n  \"maxRedirects\": null,\n  \"userAgent\": null,\n  \"batch\": null,\n  \"batchPerHost\": null,\n  \"httpDebug\": null,\n  \"insecureSkipTLSVerify\": null,\n  \"tlsCipherSuites\": null,\n  \"tlsVersion\": null,\n  \"tlsAuth\": null,\n  \"tlsAIAFetch\": null,\n  \"throw\": null,\n  \"thresholds\": {\n    \"checks\": [\n      \"rate\\u003e0.99\"\n    ],\n    \"http_req_duration\": [\n      \"p(95)\\u003c1000\"\n    ],\n    \"http_req_failed\": [\n      \"rate\\u003c0.05\"\n    ]\n  },\n  \"blacklistIPs\": null,\n  \"blockHostnames\": null,\n  \"hosts\": null,\n  \"noConnectionReuse\": null,\n  \"noVUConnectionReuse\": null,\n  \"minIterationDuration\": null,\n  \"ext\": null,\n  \"summaryTrendStats\": null,\n  \"summaryTimeUnit\": null,\n  \"systemTags\": null,\n  \"tags\": null,\n  \"metricSamplesBufferSize\": null,\n  \"noCookiesReset\": null,\n  \"discardResponseBodies\": null,\n  \"features\": null\n}",
  "smoke_validation": "skipped"
}

Previous script:
```javascript
import http from 'k6/http';
import { check } from 'k6';

// Base URL taken from environment variable or default
const baseUrl = (__ENV.BASE_URL || 'http://localhost:8000').replace(/\/$/, '');

// List of all allowed read‑only operations
const operations = [
  { operationId: 'findMembers', path: '/members' },
  { operationId: 'findOneMemberById', path: '/members/1' },
  { operationId: 'findOneMemberByEmail', path: '/members/search/email?email=ens0%40lab.tn' },
  { operationId: 'findOneMemberByCin', path: '/members/search/cin?cin=E0000000' },
  { operationId: 'findEtudiantsByEncadrant', path: '/members/enseignant/1/etudiants' },
];

export const options = {
  scenarios: {
    smoke: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '30s', target: 1 },
        { duration: '30s', target: 3 },
      ],
      gracefulRampDown: '10s',
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<1000'],
    http_req_failed: ['rate<0.05'],
    checks: ['rate>0.99'],
  },
};

export default function () {
  // Iterate over each allowed operation and perform a GET request
  for (const op of operations) {
    const res = http.get(`${baseUrl}${op.path}`, {
      tags: { operation: op.operationId },
    });

    // Basic sanity check – the endpoint should respond with HTTP 200
    check(res, {
      [`${op.operationId} returns status 200`]: (r) => r.status === 200,
    });
  }
}

```
