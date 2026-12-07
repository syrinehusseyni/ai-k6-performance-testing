Repair the invalid k6 script below. This is repair attempt 1 of 2.

Return exactly one fenced ```javascript code block and no commentary. Preserve the requested profile; only fix the reported validation failures. Do not introduce writes. Do not invent endpoints or test data.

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
    "operationId": "findMembers",
    "method": "GET",
    "path": "/members",
    "params": []
  },
  {
    "operationId": "findOneMemberById",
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
    "operationId": "findOneMemberByEmail",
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
    "operationId": "findOneMemberByCin",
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
    "operationId": "findEtudiantsByEncadrant",
    "method": "GET",
    "path": "/members/enseignant/{id}/etudiants",
    "params": [
      {
        "name": "id",
        "in": "path",
        "required": true
      }
    ]
  }
]

Validation failures and evidence:
{
  "valid": false,
  "static_valid": false,
  "failures": [
    "smoke",
    "paths_valid"
  ],
  "requirements": {
    "k6_inspect": true,
    "smoke": false,
    "read_only": true,
    "paths_valid": false,
    "stages_match_plan": true,
    "thresholds_match_plan": true,
    "has_checks": true,
    "all_operations_covered": true
  },
  "policy": {
    "has_base_url_env": true,
    "has_default_function": true,
    "has_checks": true,
    "uses_ramping_vus": true,
    "read_only": true,
    "stages_match_plan": true,
    "stages_missing": [],
    "thresholds_match_plan": true,
    "invalid_paths": [
      "/,",
      "/__phase4_invalid_fixture__"
    ],
    "paths_valid": false,
    "operation_coverage": 1.0,
    "operations_missing": []
  },
  "k6_inspect_log": "\n          \"duration\": \"30s\",\n          \"target\": 3\n        }\n      ],\n      \"gracefulRampDown\": \"10s\"\n    }\n  },\n  \"executionSegment\": null,\n  \"executionSegmentSequence\": null,\n  \"noSetup\": null,\n  \"setupTimeout\": null,\n  \"noTeardown\": null,\n  \"teardownTimeout\": null,\n  \"handleSummaryTimeout\": null,\n  \"rps\": null,\n  \"dns\": {\n    \"ttl\": null,\n    \"select\": null,\n    \"policy\": null\n  },\n  \"maxRedirects\": null,\n  \"userAgent\": null,\n  \"batch\": null,\n  \"batchPerHost\": null,\n  \"httpDebug\": null,\n  \"insecureSkipTLSVerify\": null,\n  \"tlsCipherSuites\": null,\n  \"tlsVersion\": null,\n  \"tlsAuth\": null,\n  \"tlsAIAFetch\": null,\n  \"throw\": null,\n  \"thresholds\": {\n    \"checks\": [\n      \"rate\\u003e0.99\"\n    ],\n    \"http_req_duration\": [\n      \"p(95)\\u003c1000\"\n    ],\n    \"http_req_failed\": [\n      \"rate\\u003c0.05\"\n    ]\n  },\n  \"blacklistIPs\": null,\n  \"blockHostnames\": null,\n  \"hosts\": null,\n  \"noConnectionReuse\": null,\n  \"noVUConnectionReuse\": null,\n  \"minIterationDuration\": null,\n  \"ext\": null,\n  \"summaryTrendStats\": null,\n  \"summaryTimeUnit\": null,\n  \"systemTags\": null,\n  \"tags\": null,\n  \"metricSamplesBufferSize\": null,\n  \"noCookiesReset\": null,\n  \"discardResponseBodies\": null,\n  \"features\": null\n}",
  "smoke_validation": {
    "seconds": 20,
    "stages_replaced_for_validation": true,
    "requests": 7214,
    "check_pass_rate": 0.0,
    "failed_requests": 7214,
    "exit_code": 99,
    "threshold_failures": [
      "time=\"2026-12-01T21:36:35+01:00\" level=error msg=\"thresholds on metrics 'checks, http_req_failed' have been crossed\""
    ],
    "script_errors": [],
    "log_tail": "ms p(95)=3.34ms\n    iterations...........: 7214    450.818665/s\n    vus..................: 1       min=0            max=1\n    vus_max..............: 1       min=1            max=1\n\n    NETWORK\n    data_received........: 28 MB   1.8 MB/s\n    data_sent............: 693 kB  43 kB/s\n\n\n\ntime=\"2026-12-01T21:36:35+01:00\" level=error msg=\"thresholds on metrics 'checks, http_req_failed' have been crossed\"\n"
  }
}

Previous script:
```javascript
// Synthetic Phase 4 fixture, NOT a model-generated project candidate.
// The five valid API paths are listed so operation-coverage checks can inspect them.
// The request deliberately uses a nonexistent read-only route to trigger validation.
import http from 'k6/http';
import { check } from 'k6';

const baseUrl = (__ENV.BASE_URL || 'http://localhost:8000').replace(/\/$/, '');
const operations = [
  { operationId: 'findOneMemberById', path: '/members/1' },
  { operationId: 'findOneMemberByCin', path: '/members/search/cin?cin=E0000000' },
  { operationId: 'findOneMemberByEmail', path: '/members/search/email?email=ens0%40lab.tn' },
  { operationId: 'findEtudiantsByEncadrant', path: '/members/enseignant/1/etudiants' },
  { operationId: 'findMembers', path: '/members' },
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
  const response = http.get(`${baseUrl}/__phase4_invalid_fixture__`, {
    tags: { operation: 'intentionalInvalidFixturePath' },
  });
  check(response, {
    'fixture route should be repaired to a documented operation': (r) => r.status === 200,
  });
}

```
