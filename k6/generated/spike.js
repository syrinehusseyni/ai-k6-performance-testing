// Generated from ai/output/profiles_v1.json by tools/generate_k6.py.
// V0 safety scope: read operations only. AI write traffic is excluded to protect seed data.
import http from 'k6/http';
import { check } from 'k6';

const baseUrl = (__ENV.BASE_URL || 'http://localhost:8000').replace(/\/$/, '');
const total = 90;

export const options = {
  scenarios: {
    spike: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
      { duration: "1m", target: 10 },
      { duration: "30s", target: 100 },
      { duration: "1m", target: 100 },
      { duration: "30s", target: 10 },
      { duration: "1m", target: 10 },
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

function chooseOperation() {
  const draw = Math.random() * total;
  if (draw < 25) return { operation: "findOneMemberById", method: "GET", path: "/members/1" };
  if (draw < 40) return { operation: "findOneMemberByCin", method: "GET", path: "/members/search/cin?cin=E0000000" };
  if (draw < 55) return { operation: "findOneMemberByEmail", method: "GET", path: "/members/search/email?email=ens0%40lab.tn" };
  if (draw < 75) return { operation: "findEtudiantsByEncadrant", method: "GET", path: "/members/enseignant/1/etudiants" };
  if (draw < total) return { operation: "findMembers", method: "GET", path: "/members" };
}

export default function () {
  const op = chooseOperation();
  const response = http.request(op.method, `${baseUrl}${op.path}`, null, { tags: { operation: op.operation } });
  check(response, { [`${op.operation} returns HTTP 200`]: (r) => r.status === 200 });
}
