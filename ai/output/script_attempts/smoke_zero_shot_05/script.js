import http from 'k6/http';
import { check } from 'k6';

export const options = {
    scenarios: {
        smoke: {
            executor: 'ramping-vus',
            startVUs: 0,
            gracefulRampDown: '10s',
            stages: [
                { duration: '30s', target: 1 },
                { duration: '30s', target: 3 },
            ],
        },
    },
    thresholds: {
        http_req_duration: ['p(95)<1000'],
        http_req_failed: ['rate<0.05'],
        checks: ['rate>0.99'],
    },
};

const baseUrl = (__ENV.BASE_URL || 'http://localhost:8000').replace(/\/$/, '');

const operations = [
    {
        id: 'findOneMemberById',
        weight: 27.78,
        method: 'GET',
        url: () => `${baseUrl}/members/1`,
    },
    {
        id: 'findOneMemberByCin',
        weight: 16.67,
        method: 'GET',
        url: () => `${baseUrl}/members/search/cin?cin=${encodeURIComponent('E0000000')}`,
    },
    {
        id: 'findOneMemberByEmail',
        weight: 16.67,
        method: 'GET',
        url: () => `${baseUrl}/members/search/email?email=${encodeURIComponent('ens0@lab.tn')}`,
    },
    {
        id: 'findEtudiantsByEncadrant',
        weight: 22.22,
        method: 'GET',
        url: () => `${baseUrl}/members/enseignant/1/etudiants`,
    },
    {
        id: 'findMembers',
        weight: 16.67,
        method: 'GET',
        url: () => `${baseUrl}/members`,
    },
];

function chooseOperation() {
    const rand = Math.random() * 100;
    let cum = 0;
    for (const op of operations) {
        cum += op.weight;
        if (rand < cum) {
            return op;
        }
    }
    // Fallback (should not happen)
    return operations[operations.length - 1];
}

export default function () {
    const op = chooseOperation();
    const res = http.request(op.method, op.url(), null, {
        tags: { operation: op.id },
    });

    check(res, {
        [`${op.id} status 200 and body not empty`]: (r) =>
            r.status === 200 && r.body && r.body.length > 0,
    });
}
