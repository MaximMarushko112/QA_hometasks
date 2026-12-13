import http from 'k6/http';
import { check, sleep } from 'k6';
import { BASE_URL } from './lib/config.js';
import { validQuotes } from './lib/data.js';

// Блока options намеренно нет: 5 VU и 15s задаются флагами CLI.
export default function () {
  const response = http.get(`${BASE_URL}/api/quotes`, { redirects: 0, timeout: '10s' });
  let body = null;
  try { body = response.json(); } catch (_) { /* проверка тела упадёт */ }
  check(response, {
    'quotes: HTTP 200': (r) => r.status === 200,
    'quotes: non-empty quotes array': () => validQuotes(body),
  });
  sleep(1);
}
