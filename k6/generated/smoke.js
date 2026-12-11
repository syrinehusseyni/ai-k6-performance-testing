// Generated from ai/output/profiles_v1.json by tools/generate_k6.py.
// V0 safety scope: read operations only. AI write traffic is excluded to protect seed data.
import http from 'k6/http';
import { check } from 'k6';

const baseUrl = (__ENV.BASE_URL || 'http://localhost:8000').replace(/\/$/, '');
const total = 100;

export const options = {
  scenarios: {
    smoke: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
      { duration: "1m", target: 5 },
      ],
      gracefulRampDown: '10s',
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<1000'],
    http_req_failed: ['rate<0.01'],
    checks: ['rate>0.99'],
  },
};

function chooseOperation() {
  const draw = Math.random() * total;
  if (draw < 70) return { operation: "findMembers", method: "GET", path: "/members" };
  if (draw < 85) return { operation: "findOneMemberById", method: "GET", path: "/members/1" };
  if (draw < 95) return { operation: "findMembersPaginated", method: "GET", path: "/members/page?page=0&size=100" };
  if (draw < total) return { operation: "findOneMemberByEmail", method: "GET", path: "/members/search/email?email=ens0%40lab.tn" };
}

export default function () {
  const op = chooseOperation();
  const response = http.request(op.method, `${baseUrl}${op.path}`, null, { tags: { operation: op.operation } });
  check(response, { [`${op.operation} returns HTTP 200`]: (r) => r.status === 200 });
}
