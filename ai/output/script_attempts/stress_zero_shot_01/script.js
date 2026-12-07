import http from 'k6/http';
import { check } from 'k6';

export const options = {
    scenarios: {
        stress: {
            executor: 'ramping-vus',
            startVUs: 0,
            gracefulRampDown: '10s',
            stages: [
                { duration: '1m', target: 25 },
                { duration: '2m', target: 50 },
                { duration: '2m', target: 100 },
                { duration: '2m', target: 150 },
                { duration: '1m', target: 0 },
            ],
        },
    },
    thresholds: {
        http_req_duration: ['p(95)<1500'],
        http_req_failed: ['rate<0.1'],
        checks: ['rate>0.99'],
    },
};

const baseUrl = (__ENV.BASE_URL || 'http://localhost:8000').replace(/\/$/, '');

const testValues = {
    memberId: '1',
    cin: 'E0000000',
    email: 'ens0@lab.tn',
    supervisorId: '1',
};

function pickOperation() {
    const rand = Math.random() * 100;
    if (rand < 27.78) {
        return 'findOneMemberById';
    } else if (rand < 27.78 + 16.67) {
        return 'findOneMemberByCin';
    } else if (rand < 27.78 + 16.67 + 16.67) {
        return 'findOneMemberByEmail';
    } else if (rand < 27.78 + 16.67 + 16.67 + 22.22) {
        return 'findEtudiantsByEncadrant';
    } else {
        return 'findMembers';
    }
}

export default function () {
    const op = pickOperation();
    let url = '';
    switch (op) {
        case 'findOneMemberById':
            url = `${baseUrl}/members/${encodeURIComponent(testValues.memberId)}`;
            break;
        case 'findOneMemberByCin':
            url = `${baseUrl}/members/search/cin?cin=${encodeURIComponent(testValues.cin)}`;
            break;
        case 'findOneMemberByEmail':
            url = `${baseUrl}/members/search/email?email=${encodeURIComponent(testValues.email)}`;
            break;
        case 'findEtudiantsByEncadrant':
            url = `${baseUrl}/members/enseignant/${encodeURIComponent(testValues.supervisorId)}/etudiants`;
            break;
        case 'findMembers':
            url = `${baseUrl}/members`;
            break;
    }

    const res = http.get(url, { tags: { operation: op } });

    check(res, {
        [`${op} status 200 and body not empty`]: (r) => r.status === 200 && r.body && r.body.length > 0,
    });
}
