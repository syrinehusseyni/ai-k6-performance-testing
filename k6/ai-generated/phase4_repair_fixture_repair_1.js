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
