// Запуск: node --test frontend/tests/pin.test.js
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { validate } = require('../js/pin.js');
const cases = require(path.join(__dirname, '../../backend/tests/pin_cases.json'));
const [y, m, d] = cases.today.split('-').map(Number);
const today = new Date(y, m - 1, d);

for (const [raw, gender, birth, age, pens] of cases.valid) {
  test(`верный ПИН: ${raw}`, () => {
    const r = validate(raw, today);
    assert.equal(r.valid, true);
    assert.deepEqual([r.gender, r.birth, r.age, r.pensioner], [gender, birth, age, pens]);
  });
}
for (const [raw, error] of cases.invalid) {
  test(`неверный ПИН: «${raw}» → ${error}`, () => {
    const r = validate(raw, today);
    assert.equal(r.valid, false);
    assert.equal(r.error, error);
  });
}
