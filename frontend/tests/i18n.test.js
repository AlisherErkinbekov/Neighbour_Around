// Все три словаря (ru, ky, en) должны содержать одни и те же ключи, с теми же типами.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ctx = {};
vm.createContext(ctx);
for (const f of ['i18n.js', 'i18n-pages.js', 'i18n-en.js'])
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'js', f), 'utf8').replace(/^const (DIST|I)=/gm, 'var $1='), ctx);
const { I } = ctx;

function shape(o, pre = '') {
  return Object.entries(o).flatMap(([k, v]) => {
    const key = pre + k;
    if (Array.isArray(v)) return [[key, 'array:' + v.length], ...(v.length && typeof v[0] === 'object' && !Array.isArray(v[0]) ? v.flatMap((x, i) => shape(x, key + '.' + i + '.')) : [])];
    if (v && typeof v === 'object') return shape(v, key + '.');
    return [[key, typeof v]];
  });
}

for (const lang of ['ky', 'en']) {
  test(`${lang}: те же ключи и типы, что в ru`, () => {
    const ru = new Map(shape(I.ru)), other = new Map(shape(I[lang]));
    const missing = [...ru.keys()].filter(k => !other.has(k));
    const extra = [...other.keys()].filter(k => !ru.has(k));
    const wrong = [...ru].filter(([k, t]) => other.has(k) && other.get(k) !== t).map(([k]) => k);
    assert.deepStrictEqual({ missing, extra, wrong }, { missing: [], extra: [], wrong: [] });
  });
}

test('en: функции дают английский текст без кириллицы', () => {
  const en = I.en;
  const out = [en.dist('len'), en.n(1), en.n(5), en.hm.welcome('Aiperi'), en.nd.pinOk('f', 70, true), en.me.toNext(3, 'Helper'), en.co.age('m', 64), en.me.calls(2)];
  for (const s of out) assert.ok(!/[а-яё]/i.test(s), s);
  assert.strictEqual(en.n(1), '1 request');
});
