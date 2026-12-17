/* Связь с сервером (backend/). Если сервера нет — например, страницу открыли
   двойным щелчком или с обычного хостинга — сайт работает в демо-режиме
   и хранит данные в браузере (localStorage).
   Адрес сервера: <meta name="api-base" content="https://…"> в index.html;
   пусто — тот же адрес, с которого открыт сайт. */
const API = (() => {
  const base = (document.querySelector('meta[name=api-base]')?.content || '').replace(/\/$/, '');
  let online = false;

  async function req(method, path, body, token) {
    const headers = {};
    if (body) headers['Content-Type'] = 'application/json';
    // token: строка — токен волонтёра; объект — свои заголовки (X-Recipient-Token, X-Coordinator-Key)
    if (token && typeof token === 'object') Object.assign(headers, token);
    else if (token) headers['X-Volunteer-Token'] = token;
    const r = await fetch(base + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
    if (r.status === 204) return null;
    let data = null;
    try { data = await r.json(); } catch (e) { /* не JSON */ }
    if (!r.ok) {
      const err = new Error(data?.error || data?.detail || 'HTTP ' + r.status);
      err.status = r.status;
      err.field = data?.field || null;
      throw err;
    }
    return data;
  }

  async function detect() {
    if (location.protocol === 'file:') return (online = false);
    const ctl = new AbortController();
    const timer = setTimeout(() => ctl.abort(), 2500);
    try {
      const r = await fetch(base + '/api/health', { signal: ctl.signal, cache: 'no-store' });
      online = r.ok && (await r.json()).ok === true;
    } catch (e) {
      online = false;
    } finally {
      clearTimeout(timer);
    }
    return online;
  }

  return { req, detect, get online() { return online; } };
})();
