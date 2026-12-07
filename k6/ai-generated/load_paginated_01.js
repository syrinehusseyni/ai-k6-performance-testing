import http from 'k6/http';
import { check } from 'k6';

export const options = {
    scenarios: {
        load: {
            executor: 'ramping-vus',
            startVUs: 0,
            gracefulRampDown: '10s',
            stages: [
                { duration: '1m', target: 10 },
                { duration: '3m', target: 25 },
                { duration: '1m', target: 25 },
                { duration: '1m', target: 0 },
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
    {
        operationId: 'findOneMemberById',
        weight: 27.78,
        url: () => `${baseUrl}/members/1`,
    },
    {
        operationId: 'findOneMemberByCin',
        weight: 16.67,
        url: () => `${baseUrl}/members/search/cin?cin=${encodeURIComponent('E0000000')}`,
    },
    {
        operationId: 'findOneMemberByEmail',
        weight: 16.67,
        url: () => `${baseUrl}/members/search/email?email=${encodeURIComponent('ens0@lab.tn')}`,
    },
    {
        operationId: 'findEtudiantsByEncadrant',
        weight: 22.22,
        url: () => `${baseUrl}/members/enseignant/1/etudiants`,
    },
    {
        operationId: 'findMembersPaginated',
        weight: 16.67,
        url: () => `${baseUrl}/members/page?page=0&size=100`,
    },
];

function pickOperation() {
    const r = Math.random() * 100;
    let cum = 0;

    for (const op of operations) {
        cum += op.weight;
        if (r < cum) {
            return op;
        }
    }

    return operations[operations.length - 1];
}

export default function () {
    const op = pickOperation();
    const response = http.get(op.url(), {
        tags: { operation: op.operationId },
    });

    check(response, {
        [`${op.operationId} ok`]: (r) =>
            r.status === 200 && r.body && r.body.length > 0,
    });
}
