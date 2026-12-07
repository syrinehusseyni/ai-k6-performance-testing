import http from 'k6/http';
import { check, sleep } from 'k6';

// Base URL taken from environment variable or default
const BASE_URL = (__ENV.BASE_URL || 'http://localhost:8000').replace(/\/$/, '');

// Define the allowed read‑only operations with their weights and path builders
const operations = [
  {
    operationId: 'findOneMemberById',
    weight: 27.78,
    method: 'GET',
    buildPath: () => `/members/1`,
  },
  {
    operationId: 'findOneMemberByCin',
    weight: 16.67,
    method: 'GET',
    buildPath: () => `/members/search/cin?cin=E0000000`,
  },
  {
    operationId: 'findOneMemberByEmail',
    weight: 16.67,
    method: 'GET',
    buildPath: () => `/members/search/email?email=ens0%40lab.tn`,
  },
  {
    operationId: 'findEtudiantsByEncadrant',
    weight: 22.22,
    method: 'GET',
    buildPath: () => `/members/enseignant/1/etudiants`,
  },
  {
    operationId: 'findMembers',
    weight: 16.67,
    method: 'GET',
    buildPath: () => `/members`,
  },
];

// Pre‑compute cumulative weights for random selection
const cumulative = [];
let sum = 0;
for (const op of operations) {
  sum += op.weight;
  cumulative.push({ op, limit: sum });
}
const totalWeight = sum;

// Select a single operation according to the defined weights
function pickOperation() {
  const r = Math.random() * totalWeight;
  for (const entry of cumulative) {
    if (r < entry.limit) {
      return entry.op;
    }
  }
  // Fallback (should never happen)
  return operations[operations.length - 1];
}

export const options = {
  stages: [
    { duration: '30s', target: 1 },
    { duration: '30s', target: 3 },
  ],
  thresholds: {
    http_req_duration: ['p(95)<1000'],
    http_req_failed: ['rate<0.05'],
    checks: ['rate>0.99'],
  },
};

export default function () {
  const op = pickOperation();
  const url = `${BASE_URL}${op.buildPath()}`;

  const res = http.request(op.method, url, null, {
    tags: { operation: op.operationId },
  });

  check(res, {
    [`${op.operationId} returns status 200`]: (r) => r.status === 200,
  });

  // Small pause to avoid hammering the service within a single VU iteration
  sleep(0.1);
}
