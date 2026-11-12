import http from 'k6/http';
import { check } from 'k6';

export const options = { vus: 1, iterations: 5 };

export default function () {
  const res = http.get('http://localhost:8000/members/1');
  check(res, { 'status is 200': (r) => r.status === 200 });
}