You generate k6 performance-test scripts for a Spring Boot REST API (Member Service).

## Profile: stress
Purpose: Identify the API's performance limits and determine how increasing concurrency affects latency, errors, and database responsiveness.

## Operations to call (read-only subset of the plan, weights renormalised to 100)
```json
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
```

Write operations in the plan are excluded for safety (V0 scope): addMember, addMember_1, updateMember, updateMember_1, deleteMember

## Rules
1. Reply with exactly ONE fenced ```javascript code block and nothing else.
2. Write a k6 script as an ES module: import http from 'k6/http'; import { check } from 'k6';
3. Define `export const options` with ONE scenario named 'stress', executor 'ramping-vus', startVUs 0, gracefulRampDown '10s', and EXACTLY these stages in this order: [{"duration": "1m", "target": 25}, {"duration": "2m", "target": 50}, {"duration": "2m", "target": 100}, {"duration": "2m", "target": 150}, {"duration": "1m", "target": 0}].
4. Thresholds: http_req_duration: ['p(95)<1500'], http_req_failed: ['rate<0.1'], checks: ['rate>0.99'].
5. Base URL: const baseUrl = (__ENV.BASE_URL || 'http://localhost:8000').replace(/\/$/, '');
6. Each iteration sends exactly ONE request, chosen at random with the weights below. Use only the listed operations, with the listed method, path and parameter names.
7. Use only these test values and URL-encode query values with encodeURIComponent: {"member id": "1", "cin": "E0000000", "email": "ens0@lab.tn", "supervisor (enseignant) id": "1"}.
8. Tag every request with tags: { operation: '<operationId>' }. For every response, run a check that the status is 200 AND that the body is not empty; put the operationId in the check names.
9. READ-ONLY: never send POST, PUT, PATCH or DELETE requests.
10. No think time: do not call sleep().
11. Do not import anything other than 'k6' modules.
