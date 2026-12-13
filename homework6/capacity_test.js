import { fail } from 'k6';
import { ENDPOINTS, PROFILE, RATES, SUMMARY_PATH, rateStages } from './lib/config.js';
import { credentials, randomInteger, restrictions, validPizza, validQuotes, validRating, validRatings } from './lib/data.js';
import { request, skippedRatings } from './lib/client.js';

const thresholds = {
  http_req_duration: ['p(95)<150', 'p(99)<300'],
  http_req_failed: ['rate<0.01'],
  checks: ['rate>0.99'],
  dropped_iterations: ['count==0'],
};
for (let index = 0; index < RATES.length; index++) {
  const tags = `stage:s${index + 1},window:steady`;
  thresholds[`load_duration{${tags}}`] = ['p(95)<150', 'p(99)<300'];
  thresholds[`load_http_failed{${tags}}`] = ['rate<0.01'];
  thresholds[`load_requests{${tags}}`] = ['count>0'];
  thresholds[`checks{phase:load,${tags}}`] = ['rate>0.99'];
  for (const endpoint of ENDPOINTS) {
    thresholds[`load_duration{endpoint:${endpoint},${tags}}`] = ['p(99)>=0'];
    thresholds[`load_http_failed{endpoint:${endpoint},${tags}}`] = ['rate>=0'];
    thresholds[`checks{phase:load,endpoint:${endpoint},${tags}}`] = ['rate>=0'];
  }
}

function scenario(execName, share, initialVUs, maximumVUs) {
  return {
    executor: 'ramping-arrival-rate', exec: execName, timeUnit: '1s',
    startRate: RATES[0] * share,
    stages: rateStages(share),
    preAllocatedVUs: initialVUs, maxVUs: maximumVUs, gracefulStop: '15s',
  };
}

export const options = {
  scenarios: {
    quotes: scenario('readQuotes', 0.6, 50, 800),
    ratings: scenario('readRatings', 0.2, 30, 400),
    pizza_rating: scenario('createPizzaAndRate', 0.2, 50, 800),
  },
  thresholds,
  summaryTrendStats: ['avg', 'min', 'med', 'max', 'p(95)', 'p(99)'],
  setupTimeout: '30s',
};

export function setup() {
  const user = credentials();
  const registered = request('POST', '/api/users', user, null, 'register', 201,
    (body) => body && Number.isInteger(body.id) && body.username === user.username, 'setup');
  if (!registered.passed) fail(`Registration failed: HTTP ${registered.response.status}`);
  const login = request('POST', '/api/users/token/login', user, null, 'login', 200,
    (body) => body && typeof body.token === 'string' && body.token.length > 0, 'setup');
  if (!login.passed) fail(`Login failed: HTTP ${login.response.status}`);
  // Корреляция №1: фактический токен ответа передаётся всем VU.
  return { token: login.body.token };
}

export function readQuotes() {
  request('GET', '/api/quotes', null, null, 'quotes', 200, validQuotes);
}

export function readRatings(data) {
  request('GET', '/api/ratings', null, data.token, 'ratings_read', 200, validRatings);
}

export function createPizzaAndRate(data) {
  const pizza = request('POST', '/api/pizza', restrictions(), data.token, 'pizza', 200, validPizza);
  if (!pizza.passed) {
    // Не отправляем выдуманный ID: сбой генерации и пропуск зависимой записи видны отдельно.
    skippedRatings.add(1);
    return;
  }
  const stars = randomInteger(1, 5);
  const pizzaId = pizza.body.pizza.id;
  // Корреляция №2: rating ссылается именно на pizza.id предыдущего ответа.
  request('POST', '/api/ratings', { pizza_id: pizzaId, stars }, data.token, 'ratings_write', 201,
    (body) => validRating(body) && body.pizza_id === pizzaId && body.stars === stars);
}

export function handleSummary(data) {
  // В k6 summary может присутствовать setup_data с токеном. В файл он не попадает.
  const { setup_data, ...publicData } = data;
  return { [SUMMARY_PATH]: JSON.stringify({ profile: PROFILE, ...publicData }, null, 2) };
}
