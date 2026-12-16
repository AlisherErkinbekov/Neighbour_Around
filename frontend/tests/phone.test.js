// Запуск: node --test frontend/tests/phone.test.js (нужен только Node.js, без установки пакетов)
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { validate, format } = require('../js/phone.js');
const cases = require(path.join(__dirname, '../../backend/tests/phone_cases.json'));

for (const [raw, e164, kind] of cases.valid) {
  test(`верный: ${raw}`, () => {
    const r = validate(raw);
    assert.equal(r.valid, true);
    assert.equal(r.e164, e164);
    assert.equal(r.kind, kind);
  });
}
for (const [raw, error] of cases.invalid) {
  test(`неверный: «${raw}» → ${error}`, () => {
    const r = validate(raw);
    assert.equal(r.valid, false);
    assert.equal(r.error, error);
  });
}
test('форматирование при вводе', () => {
  assert.equal(format('0555123456'), '0555 123 456');
  assert.equal(format('+996555123456'), '+996 555 123 456');
  assert.equal(format('996555123456'), '+996 555 123 456');
  assert.equal(format('555123'), '555 123');
  assert.equal(format('+99'), '+99');
});
test('форматирование не ломает номер', () => {
  for (const [raw] of cases.valid) assert.equal(validate(format(raw)).e164, validate(raw).e164, raw);
});
