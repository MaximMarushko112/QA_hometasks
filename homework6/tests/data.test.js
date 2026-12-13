import assert from 'node:assert/strict';
import test from 'node:test';
import { credentials, randomInteger, restrictions, validPizza, validQuotes, validRating, validRatings } from '../lib/data.js';

globalThis.__ENV = {};
const config = await import('../lib/config.js');

test('parameter ranges, types and min/max toppings remain valid', () => {
  for (let i = 0; i < 10000; i++) {
    const r = restrictions();
    assert.ok(Number.isInteger(r.maxCaloriesPerSlice) && r.maxCaloriesPerSlice >= 400 && r.maxCaloriesPerSlice <= 1200);
    assert.equal(typeof r.mustBeVegetarian, 'boolean');
    assert.equal(r.minNumberOfToppings, 2);
    assert.ok(Number.isInteger(r.maxNumberOfToppings) && r.maxNumberOfToppings >= 2 && r.maxNumberOfToppings <= 6);
    assert.ok(r.minNumberOfToppings <= r.maxNumberOfToppings);
    assert.ok(randomInteger(1, 5) >= 1 && randomInteger(1, 5) <= 5);
  }
});

test('new user fits the QuickPizza username length limit', () => {
  const c = credentials();
  assert.ok(c.username.length <= 32 && c.password.length > 0);
});

test('quote validator rejects empty and malformed payloads', () => {
  assert.equal(validQuotes(null), false);
  assert.equal(validQuotes({ quotes: [] }), false);
  assert.equal(validQuotes({ quotes: [42] }), false);
  assert.equal(validQuotes({ quotes: ['Pizza!'] }), true);
});

test('rating and ratings structure validators', () => {
  const r = { id: 1, pizza_id: 2, stars: 5 };
  assert.equal(validRating(r), true);
  assert.equal(validRating({ ...r, stars: 0 }), false);
  assert.equal(validRating({ ...r, pizza_id: '2' }), false);
  assert.equal(validRatings({ ratings: [] }), true);
  assert.equal(validRatings({ ratings: [r] }), true);
  assert.equal(validRatings({ ratings: [null] }), false);
});

test('pizza validator requires a usable ID and non-empty ingredients', () => {
  assert.equal(Boolean(validPizza({ pizza: { name: 'P', id: 1, ingredients: ['cheese'] } })), true);
  assert.equal(Boolean(validPizza({ pizza: { id: 1, ingredients: [] } })), false);
  assert.equal(Boolean(validPizza({ pizza: { name: 'P', id: '1', ingredients: ['cheese'] } })), false);
});

test('completion timestamps map to stable stage windows and the tail', () => {
  assert.deepEqual(config.timeTags(1000, 1000), { stage: 's1', window: 'transition' });
  assert.deepEqual(config.timeTags(1000, 6000), { stage: 's1', window: 'steady' });
  assert.deepEqual(config.timeTags(1000, 26000), { stage: 's2', window: 'transition' });
  assert.deepEqual(config.timeTags(1000, 31000), { stage: 's2', window: 'steady' });
  assert.deepEqual(config.timeTags(1000, 126000), { stage: 'tail', window: 'tail' });
});

test('profile has exactly five 25-second business stages and 2:1 reads/writes', () => {
  assert.equal(config.rateStages(.6).length, 10);
  assert.equal(config.PROFILE.rates.length, 5);
  assert.equal(config.PROFILE.stageSeconds, 25);
  assert.equal(config.PROFILE.expectedRps[4], config.RATES[4] * 1.2);
});
