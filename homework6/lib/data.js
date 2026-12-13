export function randomInteger(minimum, maximum) {
  return Math.floor(Math.random() * (maximum - minimum + 1)) + minimum;
}

export function restrictions() {
  return {
    maxCaloriesPerSlice: randomInteger(400, 1200),
    mustBeVegetarian: Math.random() < 0.5,
    minNumberOfToppings: 2,
    maxNumberOfToppings: randomInteger(2, 6),
  };
}

export function credentials() {
  return { username: `k6_${Date.now().toString(36)}_${randomInteger(100000, 999999)}`,
    password: `K6-Local-Test-${randomInteger(100000, 999999)}!` };
}

export function validQuotes(body) {
  return body !== null && Array.isArray(body.quotes) && body.quotes.length > 0 &&
    body.quotes.every((quote) => typeof quote === 'string' || (quote && typeof quote.name === 'string'));
}

export function validRating(body) {
  return body !== null && Number.isInteger(body.id) && body.id > 0 &&
    Number.isInteger(body.pizza_id) && body.pizza_id > 0 &&
    Number.isInteger(body.stars) && body.stars >= 1 && body.stars <= 5;
}

export function validRatings(body) {
  return body !== null && Array.isArray(body.ratings) && body.ratings.every(validRating);
}

export function validPizza(body) {
  return body !== null && body.pizza && Number.isInteger(body.pizza.id) && body.pizza.id > 0 &&
    typeof body.pizza.name === 'string' && Array.isArray(body.pizza.ingredients) && body.pizza.ingredients.length > 0;
}
