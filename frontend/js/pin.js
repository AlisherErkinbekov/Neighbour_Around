/* Проверка ПИН Кыргызстана — та же логика, что в backend/app/pin.py.
   ПИН: 14 цифр. 1-я — пол (1 — женский, 2 — мужской), 2–9-я — дата рождения ДДММГГГГ.
   Пенсионный возраст: мужчины — 63, женщины — 58. Общие тесты: backend/tests/pin_cases.json. */
(function (root) {
  const PENSION = { m: 63, f: 58 };
  const ageOn = (b, t) => t.getFullYear() - b.getFullYear() - ((t.getMonth() < b.getMonth() || (t.getMonth() === b.getMonth() && t.getDate() < b.getDate())) ? 1 : 0);

  /** → {valid, gender, birth:'ГГГГ-ММ-ДД', age, pensioner, error}; error: empty | length | gender | date */
  function validate(raw, today) {
    today = today || new Date();
    if (raw == null || !String(raw).trim()) return { valid: false, error: 'empty' };
    const d = String(raw).replace(/[\s-]/g, '');
    if (!/^\d{14}$/.test(d)) return { valid: false, error: 'length' };
    const gender = { 1: 'f', 2: 'm' }[d[0]];
    if (!gender) return { valid: false, error: 'gender' };
    const dd = +d.slice(1, 3), mm = +d.slice(3, 5), yy = +d.slice(5, 9);
    const b = new Date(yy, mm - 1, dd);
    if (b.getFullYear() !== yy || b.getMonth() !== mm - 1 || b.getDate() !== dd) return { valid: false, error: 'date' };
    const t = new Date(today.getFullYear(), today.getMonth(), today.getDate());
    const age = ageOn(b, t);
    if (b > t || yy < 1900 || age > 120) return { valid: false, error: 'date' };
    const birth = `${yy}-${String(mm).padStart(2, '0')}-${String(dd).padStart(2, '0')}`;
    return { valid: true, gender, birth, age, pensioner: age >= PENSION[gender], error: null };
  }

  const api = { validate, PENSION };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.KGPin = api;
})(typeof self !== 'undefined' ? self : this);
