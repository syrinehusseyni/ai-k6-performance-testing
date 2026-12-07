// Evaluation copy of the direct AI load candidate.
// Relative endpoint weights, checks, and thresholds are unchanged.
// This short, paced profile is for a safer comparison run; it does not
// replace or modify the original AI-generated candidate.
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  scenarios: {
    load: {
      executor: 'ramping-vus',
      startVUs: 0,
      gracefulRampDown: '10s',
      stages: [
        { duration: '30s', target: 2 },
        { duration: '30s', target: 5 },
        { duration: '30s', target: 5 },
        { duration: '30s', target: 0 },
      ],
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<500'],
    http_req_failed: ['rate<0.01'],
    checks: ['rate>0.99'],
  },
};

const baseUrl = (__ENV.BASE_URL || 'http://localhost:8000').replace(/\/$/, '');
const operations = [
  { operationId: 'findOneMemberById', weight: 27.78, url: () => `${baseUrl}/members/1` },
  { operationId: 'findOneMemberByCin', weight: 16.67, url: () => `${baseUrl}/members/search/cin?cin=${encodeURIComponent('E0000000')}` },
  { operationId: 'findOneMemberByEmail', weight: 16.67, url: () => `${baseUrl}/members/search/email?email=${encodeURIComponent('ens0@lab.tn')}` },
  { operationId: 'findEtudiantsByEncadrant', weight: 22.22, url: () => `${baseUrl}/members/enseignant/1/etudiants` },
  { operationId: 'findMembers', weight: 16.67, url: () => `${baseUrl}/members` },
];

function pickOperation() {
  const draw = Math.random() * 100;
  let cumulative = 0;
  for (const operation of operations) {
    cumulative += operation.weight;
    if (draw < cumulative) return operation;
  }
  return operations[operations.length - 1];
}

export default function () {
  const operation = pickOperation();
  const response = http.get(operation.url(), {
    tags: { operation: operation.operationId },
  });
  check(response, {
    [`${operation.operationId} ok`]: (res) => res.status === 200 && res.body && res.body.length > 0,
  });
  sleep(1);
}
