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
