import http from 'k6/http';
import { check } from 'k6';
import exec from 'k6/execution';
import { Counter, Gauge, Rate, Trend } from 'k6/metrics';
import { BASE_URL, timeTags } from './config.js';

const latency = new Trend('load_duration', true);
const failures = new Rate('load_http_failed');
const requests = new Counter('load_requests');
const origin = new Gauge('load_origin_ms');
export const skippedRatings = new Counter('rating_write_skipped');

export function jsonBody(response) {
  try { return response.json(); } catch (_) { return null; }
}

export function request(method, path, body, token, endpoint, expected, valid, phase = 'load') {
  const params = {
    redirects: 0,
    timeout: '10s',
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Token ${token}` } : {}) },
    tags: { name: `${method} ${path}`, phase, endpoint },
    responseCallback: http.expectedStatuses(expected),
  };
  const response = http.request(method, `${BASE_URL}${path}`, body === null ? null : JSON.stringify(body), params);
  const completedAt = Date.now();
  const parsed = jsonBody(response);
  let tags = { phase, endpoint };
  if (phase === 'load') {
    const start = exec.scenario.startTime;
    if (exec.vu.iterationInScenario === 0) origin.add(start);
    // Метрики ступени группируются по моменту завершения запроса, как RPS и CPU.
    tags = { ...tags, ...timeTags(start, completedAt) };
    latency.add(response.timings.duration, tags);
    failures.add(response.status !== expected, tags);
    requests.add(1, tags);
  }
  const passed = check(response, {
    [`${endpoint}: HTTP ${expected}`]: (r) => r.status === expected,
    [`${endpoint}: valid JSON body`]: () => valid(parsed),
  }, tags);
  return { response, body: parsed, passed };
}
