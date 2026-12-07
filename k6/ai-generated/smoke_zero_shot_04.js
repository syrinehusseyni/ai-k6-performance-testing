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

export default function () {
    const rand = Math.random() * 100;
    let url, operationId;

    if (rand < 27.78) {
        // findOneMemberById
        operationId = 'findOneMemberById';
        url = `${baseUrl}/members/1`;
    } else if (rand < 27.78 + 16.67) {
        // findOneMemberByCin
        operationId = 'findOneMemberByCin';
        const cin = encodeURIComponent('E0000000');
        url = `${baseUrl}/members/search/cin?cin=${cin}`;
    } else if (rand < 27.78 + 16.67 + 16.67) {
        // findOneMemberByEmail
        operationId = 'findOneMemberByEmail';
        const email = encodeURIComponent('ens0@lab.tn');
        url = `${baseUrl}/members/search/email?email=${email}`;
    } else if (rand < 27.78 + 16.67 + 16.67 + 22.22) {
        // findEtudiantsByEncadrant
        operationId = 'findEtudiantsByEncadrant';
        url = `${baseUrl}/members/enseignant/1/etudiants`;
    } else {
        // findMembers
        operationId = 'findMembers';
        url = `${baseUrl}/members`;
    }

    const res = http.get(url, { tags: { operation: operationId } });

    check(res, {
        [`${operationId} status 200 and body not empty`]: (r) =>
            r.status === 200 && r.body && r.body.length > 0,
    });
}
