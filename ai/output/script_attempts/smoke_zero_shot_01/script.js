import http from 'k6/http';
import { check } from 'k6';

const baseUrl = (__ENV.BASE_URL || 'http://localhost:8000').replace(/\/$/, '');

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

const operations = [
    {
        operationId: 'findOneMemberById',
        weight: 27.78,
        method: 'GET',
        url: `${baseUrl}/members/1`,
    },
    {
        operationId: 'findOneMemberByCin',
        weight: 16.67,
        method: 'GET',
        url: `${baseUrl}/members/search/cin?cin=${encodeURIComponent('E0000000')}`,
    },
    {
        operationId: 'findOneMemberByEmail',
        weight: 16.67,
        method: 'GET',
        url: `${baseUrl}/members/search/email?email=${encodeURIComponent('ens0@lab.tn')}`,
    },
    {
        operationId: 'findEtudiantsByEncadrant',
        weight: 22.22,
        method: 'GET',
        url: `${baseUrl}/members/enseignant/1/etudiants`,
    },
    {
        operationId: 'findMembers',
        weight: 16.67,
        method: 'GET',
        url: `${baseUrl}/members`,
    },
];

function selectOperation() {
    const random = Math.random() * 100;
    let cumulativeWeight = 0;

    for (const operation of operations) {
        cumulativeWeight += operation.weight;
        if (random < cumulativeWeight) {
            return operation;
        }
    }

    return operations[operations.length - 1];
}

export default function () {
    const operation = selectOperation();

    const response = http.get(operation.url, {
        tags: {
            operation: operation.operationId,
        },
    });

    check(response, {
        [`${operation.operationId}: status is 200`]: (res) => res.status === 200,
        [`${operation.operationId}: body is not empty`]: (res) =>
            res.body !== null && res.body.trim().length > 0,
    });
}
