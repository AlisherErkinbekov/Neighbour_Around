/* Проверка телефонных номеров Кыргызстана — та же логика, что в backend/app/phone.py.
   Номер = +996 и 9 цифр. Мобильные начинаются с кода оператора (MOBILE),
   городские — с 3 (312 — Бишкек). Общие тесты: backend/tests/phone_cases.json. */
(function (root) {
  const CC = '996', LEN = 9;
  const MOBILE = ['20', '22', '50', '51', '55', '56', '57', '70', '75', '77', '88', '99'];

  function national(raw) {
    const d = raw.replace(/\D/g, '');
    if (raw.trim().startsWith('+')) return d.startsWith(CC) ? d.slice(3) : null;
    if (d.startsWith('00' + CC)) return d.slice(5);
    if (d.startsWith(CC) && d.length === 3 + LEN) return d.slice(3);
    if (d.startsWith('0')) return d.slice(1);
    return d;
  }

  /** → {valid, e164, display, kind, error}; error: empty | chars | country | length | prefix */
  function validate(raw) {
    if (raw == null || !String(raw).trim()) return { valid: false, error: 'empty' };
    raw = String(raw);
    if (!/^\+?[\d\s\-().]+$/.test(raw.trim())) return { valid: false, error: 'chars' };
    const n = national(raw);
    if (n == null) return { valid: false, error: 'country' };
    if (n.length !== LEN) return { valid: false, error: 'length' };
    let kind;
    if (MOBILE.includes(n.slice(0, 2))) kind = 'mobile';
    else if (n[0] === '3') kind = 'landline';
    else return { valid: false, error: 'prefix' };
    return { valid: true, e164: '+' + CC + n, display: `+${CC} ${n.slice(0, 3)} ${n.slice(3, 6)} ${n.slice(6)}`, kind, error: null };
  }

  /** Мягкое форматирование во время ввода: «0555123456» → «0555 123 456», «+996555…» → «+996 555 123 456». */
  function format(raw) {
    const plus = raw.trim().startsWith('+'), d = raw.replace(/\D/g, '');
    const grp = (s, sizes) => { const out = []; let i = 0; for (const z of sizes) { if (i >= s.length) break; out.push(s.slice(i, i + z)); i += z } if (i < s.length) out.push(s.slice(i)); return out.join(' ') };
    if (plus || (d.startsWith(CC) && d.length > LEN)) return '+' + grp(d, [3, 3, 3, 3]);
    if (d.startsWith('0')) return grp(d, [4, 3, 3]);
    return grp(d, [3, 3, 3]);
  }

  const api = { validate, format, MOBILE };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.KGPhone = api;
})(typeof self !== 'undefined' ? self : this);
