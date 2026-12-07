// Evaluation copy of the hand-written comparator.
// It matches ai-load-paced.js in workload, stages, pacing, checks, and thresholds.
// This short, paced profile is for a safer comparison run; it does not
// replace or modify k6/baseline/load.js.
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  scenarios: {
    load: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '30s', target: 2 },
        { duration: '30s', target: 5 },
        { duration: '30s', target: 5 },
        { duration: '30s', target: 0 },
      ],
      gracefulRampDown: '10s',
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
  { operationId: 'findOneMemberById', weight: 27.78, path: '/members/1' },
  { operationId: 'findOneMemberByCin', weight: 16.67, path: '/members/search/cin?cin=E0000000' },
  { operationId: 'findOneMemberByEmail', weight: 16.67, path: '/members/search/email?email=ens0%40lab.tn' },
  { operationId: 'findEtudiantsByEncadrant', weight: 22.22, path: '/members/enseignant/1/etudiants' },
  { operationId: 'findMembers', weight: 16.67, path: '/members' },
];

function chooseOperation() {
  const draw = Math.random() * 100;
  let cumulative = 0;
  for (const operation of operations) {
    cumulative += operation.weight;
    if (draw < cumulative) return operation;
  }
  return operations[operations.length - 1];
}

export default function () {
  const operation = chooseOperation();
  const response = http.get(`${baseUrl}${operation.path}`, {
    tags: { operation: operation.operationId },
  });
  check(response, {
    [`${operation.operationId} returns HTTP 200 with a body`]:
      (res) => res.status === 200 && res.body !== null && res.body.length > 0,
  });
  sleep(1);
}
