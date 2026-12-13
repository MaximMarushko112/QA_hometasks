export const BASE_URL = (__ENV.BASE_URL || 'http://localhost:3333').replace(/\/$/, '');
// В этом задании разрешён только собственный локальный стенд.
if (!/^http:\/\/(localhost|127\.0\.0\.1|\[::1\]):3333$/.test(BASE_URL)) {
  throw new Error('BASE_URL must be http://localhost:3333 (or loopback equivalent)');
}

export const RATES = (__ENV.RATES || '10,40,160,640,2560').split(',').map(Number);
export const STAGE_SECONDS = Number(__ENV.STAGE_SECONDS || 25);
export const SETTLE_SECONDS = Number(__ENV.SETTLE_SECONDS || 5);
export const SUMMARY_PATH = __ENV.SUMMARY_PATH || 'results/summary.json';
export const VERIFY_ONLY = __ENV.VERIFY_ONLY === '1';
if (RATES.length !== 5 || RATES.some((v) => !Number.isInteger(v) || v < 5 || v > 10000 || v % 5)) {
  throw new Error('RATES must contain five positive multiples of 5, at most 10000');
}
if (RATES.some((v, index) => index > 0 && v <= RATES[index - 1])) {
  throw new Error('RATES must be strictly increasing');
}
if (!Number.isInteger(STAGE_SECONDS) || STAGE_SECONDS < 5 || STAGE_SECONDS > 30 ||
    !Number.isInteger(SETTLE_SECONDS) || SETTLE_SECONDS < 1 || SETTLE_SECONDS >= STAGE_SECONDS) {
  throw new Error('Invalid stage/settle duration');
}
if (!VERIFY_ONLY && (STAGE_SECONDS < 20 || STAGE_SECONDS > 30)) {
  throw new Error('The assignment requires 20–30 seconds per capacity stage');
}

export const ENDPOINTS = ['quotes', 'ratings_read', 'pizza', 'ratings_write'];
export const PROFILE = {
  rates: RATES, stageSeconds: STAGE_SECONDS, settleSeconds: SETTLE_SECONDS,
  steadySeconds: STAGE_SECONDS - SETTLE_SECONDS,
  iterationShares: { quotes: 0.6, ratings_read: 0.2, pizza_and_rating: 0.2 },
  expectedRps: RATES.map((rate) => rate * 1.2),
  verifyOnly: VERIFY_ONLY,
};

export function rateStages(share) {
  return RATES.flatMap((rate) => [
    { duration: '1s', target: rate * share },
    { duration: `${STAGE_SECONDS - 1}s`, target: rate * share },
  ]);
}

export function timeTags(originMs, nowMs) {
  const elapsed = Math.max(0, (nowMs - originMs) / 1000);
  if (elapsed >= RATES.length * STAGE_SECONDS) return { stage: 'tail', window: 'tail' };
  const index = Math.floor(elapsed / STAGE_SECONDS);
  return { stage: `s${index + 1}`, window: elapsed % STAGE_SECONDS < SETTLE_SECONDS ? 'transition' : 'steady' };
}
