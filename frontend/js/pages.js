/* Страницы сайта, кроме анкеты волонтёра и карты (они в app.js):
     #home      — заглавная с выбором роли
     #need      — регистрация нуждающегося (ПИН, инвалидность, адрес) и его кабинет
     #me        — профиль волонтёра: путь, обучение и тест, фото документа, уровень, бонусы, рейтинг, сертификат
     #partners  — «Забота» для родственников, компании, государство, форма заявки (#family — то же, сразу к «Заботе»)
     #coord     — кабинет координатора: проверка людей и волонтёров, заявки партнёров
   Общие функции (переводы, телефон, геоданные) приходят из app.js через PAGES.init(APP). */
const PAGES = (() => {
  let A = null, cur = null, curArg = '';
  const $ = s => document.querySelector(s);
  const L = k => A.T(k);
  const esc = s => A.esc(s);
  const hot = () => (document.querySelector('meta[name=hotline]')?.content || '').trim();
  const RKEY = 'vol-recipient-v1';
  const ss = { get(k) { try { return sessionStorage.getItem(k) } catch (e) { return null } }, set(k, v) { try { v == null ? sessionStorage.removeItem(k) : sessionStorage.setItem(k, v) } catch (e) {} } };
  let coordKey = ss.get('vol-coord'), coordDemo = ss.get('vol-coord-demo') == '1';
  let opRec = null;            // токен человека, которого оператор только что зарегистрировал (только в памяти)
  let nPhoto = null, vPhoto = null, delArm = false;
  const LV = ['novice', 'helper', 'mentor', 'ambassador'];

  const getRT = () => A.store.get(RKEY)?.token || null;
  const setRT = t => t ? A.store.set(RKEY, { token: t }) : (() => { try { localStorage.removeItem(RKEY) } catch (e) {} })();
  const RH = t => ({ 'X-Recipient-Token': t });
  const CH = () => ({ 'X-Coordinator-Key': coordKey });
  const when = t => new Date(t).toLocaleString(A.lang == 'ky' ? 'ky-KG' : 'ru-RU', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
  const ico = d => `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
  const ICONS = {
    need: '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10Z"/>',
    family: '<path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z"/>',
    vol: '<circle cx="9" cy="8" r="3.5"/><path d="M3 20c0-3.5 2.7-6 6-6s6 2.5 6 6M18 8v6M15 11h6"/>',
    org: '<path d="M4 20V6l8-3v17M12 9h8v11M7 9h2M7 13h2M15 13h2M15 16h2"/>',
  };

  /* сохранить введённое при перерисовке (например, при смене языка) */
  function keepInputs(el, render) {
    const saved = [...el.querySelectorAll('input,textarea,select')].filter(x => x.id || x.name)
      .map(x => [x.id, x.name, x.value, x.checked, x.type]);
    render();
    for (const [id, name, value, checked, type] of saved) {
      const x = id ? el.querySelector('#' + id) : el.querySelector(`[name="${name}"][value="${CSS.escape(value)}"]`);
      if (!x || type == 'file') continue;
      if (type == 'checkbox' || type == 'radio') x.checked = checked; else x.value = value;
    }
  }

  function readPhoto(file) {
    return new Promise((res, rej) => {
      const img = new Image(), url = URL.createObjectURL(file);
      img.onload = () => {
        const k = Math.min(1, 1280 / Math.max(img.width, img.height)), c = document.createElement('canvas');
        c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
        c.getContext('2d').drawImage(img, 0, 0, c.width, c.height); URL.revokeObjectURL(url);
        res(c.toDataURL('image/jpeg', 0.82));
      };
      img.onerror = () => { URL.revokeObjectURL(url); rej(new Error('image')) };
      img.src = url;
    });
  }

  function phoneField(input, hint, required) {
    const check = final => {
      const v = input.value, r = KGPhone.validate(v);
      if (!v.trim()) { hint.textContent = ''; hint.className = 'hint'; input.removeAttribute('aria-invalid'); return required ? r : { valid: true, e164: null } }
      if (!final && !r.valid && r.error != 'chars' && r.error != 'country') { hint.textContent = A.T('phHint'); hint.className = 'hint'; return r }
      hint.textContent = r.valid ? A.T('phOk')(r.display, r.kind) : A.T('ePh')[r.error];
      hint.className = 'hint ' + (r.valid ? 'ok' : 'bad'); input.setAttribute('aria-invalid', !r.valid); return r;
    };
    input.addEventListener('input', e => { if (input.selectionStart == input.value.length && e.inputType != 'deleteContentBackward') input.value = KGPhone.format(input.value); check(false) });
    input.addEventListener('blur', () => { if (input.value.trim()) check(true) });
    return check;
  }

  /* ================= заглавная =================
     Как во ВКонтакте: слева — о проекте, справа — карточка регистрации.
     Пока человек не зарегистрирован, карта заявок и нижнее меню скрыты. */
  let pre = null;   // имя и телефон из карточки — подставляются в анкету
  const guest = () => !A.prof && !getRT() && !coordKey;
  function mark() { document.body.classList.toggle('guest', guest()); nav() }

  /* ---------- меню в красной шапке ---------- */
  function nav() {
    const box = $('#topnav'); if (!box) return;
    const t = L('nav'), p = A.prof, rt = getRT(), h = location.hash.slice(1) || 'home';
    const on = (...ks) => ks.includes(h) ? ' aria-current="page"' : '';
    const a = (href, label, ks) => `<a href="#${href}"${on(...ks)}>${label}</a>`;
    box.innerHTML = [
      a('home', t.home, ['home', '']),
      p ? a('app', t.map, ['app']) : '',
      p ? a('me', t.prof, ['me', 'volunteer']) : '',
      rt ? a('need', t.need, ['need']) : '',
      a('partners', t.part, ['partners', 'family']),
      coordKey ? a('coord', t.coord, ['coord']) : '',
      (p || rt) ? `<button type="button" class="out" id="navOut">${t.logout}</button>` : `<a class="in" href="#login"${on('login')}>${t.login}</a>`,
    ].join('');
    const out = $('#navOut'); if (out) out.onclick = logout;
  }

  function logout() {
    const t = L('nav'), p = A.prof, r = A.store.get(RKEY);
    const noPw = (p && p.has_pw === false) || (r && r.has_pw === false);
    if (noPw && !confirm(t.noPw)) return;
    A.setProf(null); setRT(null); A.resetForm();
    coordKey = null; coordDemo = false; opRec = null; pre = null; nPhoto = null;
    ss.set('vol-coord', null); ss.set('vol-coord-demo', null);
    A.toast(t.bye);
    if (location.hash == '#home') A.route(); else location.hash = 'home';
  }

  /* ---------- вход по телефону и паролю ---------- */
  function login() {
    const el = $('#login'), t = L('lg');
    if (!API.online) { el.innerHTML = `<div class="narrow"><h2>${t.h}</h2><p class="lead">${L('nd').off}</p></div>`; return }
    keepInputs(el, () => {
      el.innerHTML = `<div class="narrow slim"><form class="authc" id="lgF" novalidate>
        <h3>${t.h}</h3><p class="sub">${t.lead}</p>
        <label for="lgPhone"><span>${L('hm').phone}</span><input id="lgPhone" type="tel" inputmode="tel" autocomplete="tel" placeholder="+996 555 123 456"><span class="hint" id="lgHint"></span></label>
        <label for="lgPw"><span>${t.pw}</span><input id="lgPw" type="password" autocomplete="current-password" maxlength="100"></label>
        <p class="err" id="lgErr" hidden></p>
        <button class="p wide" type="submit" id="lgGo">${t.go}</button>
        <p class="sub small">${t.none} <a href="#home">${t.reg}</a></p>
        <p class="sub small">${t.forgot}</p>
      </form></div>`;
    });
    const phone = phoneField($('#lgPhone'), $('#lgHint'), true);
    const err = m => { $('#lgErr').hidden = !m; $('#lgErr').textContent = m || '' };
    $('#lgF').onsubmit = async e => {
      e.preventDefault();
      const r = phone(true), pw = $('#lgPw').value;
      if (!r.valid) { err(A.T('ePh')[r.error]); $('#lgPhone').focus(); return }
      if (!pw) { err(t.ePw); $('#lgPw').focus(); return }
      err(''); const b = $('#lgGo'); b.disabled = true;
      try {
        const x = await API.req('POST', '/api/login', { phone: r.e164, password: pw });
        $('#lgPw').value = '';
        if (x.role == 'volunteer') {
          const v = x.volunteer;
          A.setProf({ name: v.name, phone: KGPhone.validate(v.phone).display, dists: v.districts, help: v.help, days: v.days,
            team: v.team, at: v.created_at, token: x.token, status: v.status, has_pw: true });
          A.toast(t.hi(esc(v.name.split(' ')[0])));
          location.hash = v.status == 'verified' ? 'app' : 'me';
        } else {
          A.store.set(RKEY, { token: x.token, name: x.recipient.name, has_pw: true });
          A.toast(t.hi(esc(x.recipient.name.split(' ')[0])));
          location.hash = 'need';
        }
      } catch (x) { err(x.status == 401 ? t.bad : x.status == 429 || x.status == 422 ? x.message : A.T('netErr')); b.disabled = false }
    };
  }

  function home() {
    const h = L('hm'), el = $('#home'), p = A.prof, rt = getRT();
    const feat = [h.f1, h.f2, h.f3].map(x => `<li>${ico('<path d="M5 12.5l4.5 4.5L19 7.5"/>')}<span>${x}</span></li>`).join('');
    const roles = [['vol', 'vol', h.r3, h.r3s], ['need', 'need', h.r1, h.r1s], ['family', 'family', h.r2, h.r2s], ['partners', 'org', h.r4, h.r4s]];
    const card = (p || rt) ? `<div class="authc">
        <h3>${h.welcome(esc((p?.name || A.store.get(RKEY)?.name || '').split(' ')[0]))}</h3>
        <p class="sub">${h.back}</p>
        <div class="fa col">
          ${p ? `<a class="btnlike p" href="#app">${h.toMap}</a><a class="btnlike" href="#me">${h.toMe}</a>` : ''}
          ${rt ? `<a class="btnlike ${p ? '' : 'p'}" href="#need">${h.toNeed}</a>` : ''}
        </div></div>`
      : keepCard(h, roles);
    el.innerHTML = `<div class="auth">
      <div class="authl">
        <h2>${h.h}</h2><p class="lead">${h.lead}</p>
        <ul class="feat">${feat}</ul>
        <div class="tiles" id="hmStats" hidden></div>
        ${hot() ? `<p class="hot">${h.hot(`<a href="tel:${esc(hot().replace(/[^\d+]/g, ''))}">${esc(hot())}</a>`)}</p>` : ''}
      </div>
      ${card}
    </div>
    <h3 class="sec">${h.howT}</h3>
    <ol class="steps3"><li>${h.s1}</li><li>${h.s2}</li><li>${h.s3}</li></ol>`;
    if (!p && !rt) bindCard(h);
    if (API.online) API.req('GET', '/api/stats').then(s => {
      const box = $('#hmStats'); if (!box) return;
      box.innerHTML = [[s.open, h.open], [s.done, h.done], [s.volunteers, h.vols]].map(([n, t]) => `<div class="tile"><b>${n}</b><span>${t}</span></div>`).join('');
      box.hidden = false;
    }).catch(() => {});
  }

  function keepCard(h, roles) {
    const sel = $('#home [name=hr]:checked')?.value || 'vol';
    return `<form class="authc" id="hf" novalidate>
      <h3>${h.regT}</h3><p class="sub">${h.regS}</p>
      <fieldset class="rolepick"><legend>${h.who}</legend>
        ${roles.map(([v, i, t, s]) => `<label class="rp"><input type="radio" name="hr" value="${v}" ${v == sel ? 'checked' : ''}>${ico(ICONS[i])}<span><b>${t}</b><small>${s}</small></span></label>`).join('')}
      </fieldset>
      <div id="hfWho">
        <label for="hName"><span>${h.name}</span><input id="hName" autocomplete="name" maxlength="80" placeholder="${h.namePh}"></label>
        <label for="hPhone"><span>${h.phone}</span><input id="hPhone" type="tel" inputmode="tel" autocomplete="tel" placeholder="+996 555 123 456"><span class="hint" id="hPhHint"></span></label>
      </div>
      <p class="err" id="hErr" hidden></p>
      <button class="p wide" type="submit" id="hGo">${h.go}</button>
      <p class="haveacc">${L('lg').have} <a href="#login">${L('nav').login}</a></p>
      <p class="sub small links"><a href="#partners">${L('fPart')}</a> · <a href="#coord">${L('fCoord')}</a></p>
    </form>`;
  }

  function bindCard(h) {
    const form = $('#hf'), phone = phoneField($('#hPhone'), $('#hPhHint'), true);
    if (pre) { $('#hName').value = pre.name || ''; $('#hPhone').value = pre.phoneRaw || '' }
    const sync = () => {
      const v = form.querySelector('[name=hr]:checked').value, people = v == 'vol' || v == 'need';
      $('#hfWho').hidden = !people;
      $('#hGo').textContent = v == 'family' ? h.goFam : v == 'partners' ? h.goPart : h.go;
    };
    form.addEventListener('change', e => { if (e.target.name == 'hr') sync() }); sync();
    form.onsubmit = e => {
      e.preventDefault();
      const v = form.querySelector('[name=hr]:checked').value;
      if (v == 'family' || v == 'partners') { location.hash = v; return }
      const name = $('#hName').value.trim(), r = phone(true);
      const m = name.length < 2 ? h.eName : !r.valid ? A.T('ePh')[r.error] : '';
      $('#hErr').hidden = !m; $('#hErr').textContent = m;
      if (m) { (name.length < 2 ? $('#hName') : $('#hPhone')).focus(); return }
      pre = { name, phone: r.e164, phoneRaw: $('#hPhone').value };
      if (v == 'vol') {
        $('#rName').value = name; $('#rPhone').value = r.display;
        location.hash = 'volunteer';
        setTimeout(() => { $('#rPhone').dispatchEvent(new Event('blur')); $('#rName').closest('form')?.querySelector('[name=rd]')?.focus() }, 50);
      } else location.hash = 'need';
    };
  }

  /* ================= нуждающиеся ================= */
  async function need() {
    const el = $('#need'), n = L('nd');
    if (!API.online) { el.innerHTML = `<div class="narrow"><h2>${n.h}</h2><p class="lead">${n.off}</p>${hot() ? `<p class="hot">${L('hm').hot(esc(hot()))}</p>` : ''}</div>`; return }
    const tok = coordKey ? opRec : getRT();
    if (tok) return cabinet(tok);
    keepInputs(el, () => needForm(el, n));
    if (pre && !$('#nName').value) { $('#nName').value = pre.name; $('#nPhone').value = pre.phoneRaw }
    bindNeedForm(n);
    if ($('#nPhone').value) $('#nPhone').dispatchEvent(new Event('blur'));
  }

  function needForm(el, n) {
    const radio = (name, v, label, cls, checked) => `<label class="${cls || ''}"><input type="radio" name="${name}" value="${v}" ${checked ? 'checked' : ''}>${label}</label>`;
    el.innerHTML = `<div class="narrow">
      <h2>${n.h}</h2><p class="lead">${n.lead}</p>
      ${coordKey ? `<p class="note">${n.op}</p>` : ''}
      <form class="rf" id="nf" novalidate>
        <fieldset><legend>${n.s1}</legend>
          <div class="chips">${radio('nBy', 'self', n.self, '', true)}${radio('nBy', 'relative', n.rel)}</div>
          <label for="nName"><span>${n.name}</span><input id="nName" autocomplete="name" maxlength="80" placeholder="${n.namePh}"></label>
          <label for="nPhone"><span>${n.phone}</span><input id="nPhone" type="tel" inputmode="tel" autocomplete="tel" placeholder="+996 555 123 456"><span class="hint" id="nPhHint"></span></label>
          ${coordKey ? '' : `<label for="nPw"><span>${n.pw}</span><input id="nPw" type="password" autocomplete="new-password" maxlength="100"><span class="hint">${n.pwHint}</span></label>`}
        </fieldset>
        <fieldset><legend>${n.s2}</legend>
          <label for="nPin"><span>${n.pin}</span><input id="nPin" inputmode="numeric" autocomplete="off" maxlength="20" placeholder="${n.pinPh}"><span class="hint" id="nPinHint">${n.pinHint}</span></label>
          <div class="grp"><span class="lbl">${n.dis}</span><div class="chips" id="nDis">${radio('nDis', 0, n.dis0, '', true)}${[1, 2, 3].map(g => radio('nDis', g, n.disG(g))).join('')}</div></div>
          <div class="grp"><span class="lbl">${n.photo}</span><p class="sub">${n.photoS}</p>
            <div class="upl"><label class="btnlike" for="nPhoto">${n.photoB}</label><input type="file" accept="image/*" id="nPhoto" class="vh">
            <span id="nPhotoSt">${nPhoto ? `<img class="thumb" src="${nPhoto}" alt=""> ${n.photoOk} <button type="button" class="danger" id="nPhotoDel">${n.photoDel}</button>` : ''}</span></div></div>
        </fieldset>
        <fieldset><legend>${n.s3}</legend>
          <div class="grp"><span class="lbl">${n.dist}</span><div class="chips" id="nDist">${Object.keys(A.DIST).map(k => radio('nDist', k, A.T('dist')(k), 'd-' + k)).join('')}</div></div>
          <label for="nPlace"><span>${n.place}</span><input id="nPlace" list="nPlaces" autocomplete="off" maxlength="120" placeholder="${n.placePh}"><datalist id="nPlaces"></datalist></label>
          <label for="nAddr"><span>${n.addr}</span><input id="nAddr" maxlength="200" placeholder="${n.addrPh}"></label>
        </fieldset>
        <fieldset><legend>${n.s4}</legend><p class="sub">${n.s4s}</p>
          <div class="two">
            <label for="nTName"><span>${n.tName}</span><input id="nTName" maxlength="80"></label>
            <label for="nTPhone"><span>${n.tPhone}</span><input id="nTPhone" type="tel" inputmode="tel" placeholder="+996 700 123 456"><span class="hint" id="nTHint"></span></label>
          </div>
        </fieldset>
        <label class="chk" for="nOk"><input type="checkbox" id="nOk"><span>${n.ok}</span></label>
        <p class="err" id="nErr" hidden></p>
        <div class="fa"><button class="p" type="submit" id="nGo">${n.go}</button></div>
      </form></div>`;
  }

  function bindNeedForm(n) {
    const phone = phoneField($('#nPhone'), $('#nPhHint'), true), tphone = phoneField($('#nTPhone'), $('#nTHint'), false);
    const pin = final => {
      const v = $('#nPin').value, r = KGPin.validate(v), h = $('#nPinHint');
      if (r.valid) { h.textContent = n.pinOk(r.gender, r.age, r.pensioner); h.className = 'hint ' + (r.pensioner ? 'ok' : 'warn') }
      else if (final && v.trim()) { h.textContent = n.pinE[r.error]; h.className = 'hint bad' }
      else { h.textContent = n.pinHint; h.className = 'hint' }
      return r;
    };
    $('#nPin').addEventListener('input', () => pin(false));
    $('#nPin').addEventListener('blur', () => pin(true));
    if ($('#nPin').value) pin(false);
    const places = () => {
      const k = document.querySelector('[name=nDist]:checked')?.value; if (!k) return;
      const names = [...new Set(A.PL.filter(p => A.distOf(p.x, p.y) == k).map(p => p.n))].sort((a, b) => a.localeCompare(b, 'ru'));
      $('#nPlaces').innerHTML = names.map(x => `<option value="${esc(x)}">`).join('');
    };
    $('#nDist').addEventListener('change', places); places();
    $('#nPhoto').addEventListener('change', async e => {
      const f = e.target.files[0]; if (!f) return;
      try { nPhoto = await readPhoto(f) } catch (x) { nPhoto = null }
      need();
    });
    $('#nPhotoDel')?.addEventListener('click', () => { nPhoto = null; need() });
    const err = (m, f) => { $('#nErr').hidden = !m; $('#nErr').textContent = m || ''; if (m && f) $(f)?.focus() };
    $('#nf').onsubmit = async e => {
      e.preventDefault();
      const by = document.querySelector('[name=nBy]:checked').value, name = $('#nName').value.trim(), ph = phone(true), pr = pin(true);
      const dis = +document.querySelector('[name=nDis]:checked').value, dist = document.querySelector('[name=nDist]:checked')?.value;
      const tname = $('#nTName').value.trim(), tp = tphone(true);
      const [m, f] = !name ? [n.eName, '#nName'] : !ph.valid ? [A.T('ePh')[ph.error], '#nPhone'] : !pr.valid ? [n.pinE[pr.error], '#nPin']
        : (!pr.pensioner && !dis) ? [n.eNotEl] : !dist ? [n.eDist] : !tp.valid ? [A.T('ePh')[tp.error], '#nTPhone']
        : (by == 'relative' && (!tname || !tp.e164)) ? [n.eTrust, '#nTName'] : (!coordKey && $('#nPw').value.length < 6) ? [n.ePw, '#nPw'] : !$('#nOk').checked ? [n.eOk, '#nOk'] : [''];
      err(m, f); if (m) return;
      const place = $('#nPlace').value.trim();
      const xy = (place && A.atPlace(place, Date.now() % 100000)) || [A.DIST[dist].x, A.DIST[dist].y];
      const [lat, lon] = A.ll(xy[0], xy[1]);
      const body = { name, phone: ph.e164, pin: $('#nPin').value, disability: dis || null, doc_photo: nPhoto, district: dist, place: place || null,
        address: $('#nAddr').value.trim(), lat: +lat.toFixed(6), lon: +lon.toFixed(6), trusted_name: tname || null, trusted_phone: tp.e164 || null,
        registered_by: by, password: coordKey ? null : $('#nPw').value, consent: true };
      const b = $('#nGo'); b.disabled = true; b.textContent = n.sending;
      try {
        const r = await API.req('POST', '/api/recipients', body, coordKey ? CH() : null);
        nPhoto = null;
        if (coordKey) opRec = r.token; else A.store.set(RKEY, { token: r.token, name: body.name, has_pw: true });
        mark();
        window.scrollTo(0, 0); need();
      } catch (x) { err(x.status == 422 ? x.message : A.T('netErr')); b.disabled = false; b.textContent = n.go }
    };
  }

  async function cabinet(tok) {
    const el = $('#need'), n = L('nd');
    let me;
    try { me = await API.req('GET', '/api/recipients/me', null, RH(tok)) }
    catch (e) { if (e.status == 401) { if (coordKey) opRec = null; else setRT(null); return need() } el.innerHTML = `<div class="narrow"><p class="err">${A.T('netErr')}</p></div>`; return }
    if (!opRec) { const r = A.store.get(RKEY); if (r && r.has_pw !== me.has_pw) { A.store.set(RKEY, { ...r, name: me.name, has_pw: me.has_pw }); nav() } }
    const vt = `<span class="tag v-${me.verify}">${A.T('v_' + me.verify)}</span>`;
    const item = c => `<li class="call ${c.status == 'done' ? 'done' : ''}"><span class="nm">${esc(c.need)}</span><span class="tm">${when(c.created_at)}</span>
      <span class="ds">${c.status == 'work' ? n.cst.work(esc(c.volunteer || '')) : n.cst[c.status]}${c.urgent ? ` · <span class="tag urg">${A.T('urg')}</span>` : ''}</span>
      ${c.status == 'done' ? `<span class="row">${c.thanks ? `<span class="tag ok">${n.thanked}</span>` : `<button type="button" class="p" data-thx="${c.id}">${n.thanks}</button>`}</span>` : ''}</li>`;
    keepInputs(el, () => {
      el.innerHTML = `<div class="narrow">
        <h2>${n.hi(esc(me.name.split(' ')[0]))}</h2>
        ${opRec ? `<p class="note">${n.op}</p>` : ''}
        <div class="card stcard st-${me.status}">${vt}<p>${n.st[me.status]}</p></div>
        ${!me.has_pw && !opRec ? `<form class="card" id="spF" novalidate><h3>${n.setPwT}</h3><p class="sub">${n.setPwS}</p>
          <label for="spPw" class="vh">${n.pw}</label><input id="spPw" type="password" autocomplete="new-password" maxlength="100" placeholder="${n.pwHint}">
          <p class="err" id="spErr" hidden></p><div class="fa"><button class="p" type="submit">${n.setPwGo}</button></div></form>` : ''}
        ${me.status != 'rejected' ? `<form class="rf" id="rqf" novalidate><h3>${n.newT}</h3>
          <div class="chips" id="rqQuick">${Object.entries(n.quick).map(([k, v]) => `<button type="button" class="chipb" data-q="${k}">${v}</button>`).join('')}</div>
          <label for="rqNeed" class="vh">${n.newT}</label><textarea id="rqNeed" maxlength="1000" placeholder="${n.needPh}"></textarea>
          <label class="chk" for="rqUrg"><input type="checkbox" id="rqUrg"><span>${n.urgent}</span></label>
          <p class="err" id="rqErr" hidden></p>
          <div class="fa"><button class="p" type="submit" id="rqGo">${n.send}</button></div></form>` : ''}
        <h3 class="sec">${n.mine}</h3>
        <ul class="calls">${me.calls.length ? me.calls.map(item).join('') : `<li class="empty">${n.none}</li>`}</ul>
        <div class="fa" style="margin-top:20px">${opRec ? `<button type="button" class="p" id="rqNext">${n.next}</button>` : `<button type="button" class="danger" id="rqDel">${delArm ? n.delSure : n.del}</button>`}</div>
      </div>`;
    });
    $('#rqQuick')?.addEventListener('click', e => { const b = e.target.closest('[data-q]'); if (!b) return; const t = $('#rqNeed'); t.value = (t.value.trim() ? t.value.trim() + '. ' : '') + b.textContent; t.focus() });
    if ($('#rqf')) $('#rqf').onsubmit = async e => {
      e.preventDefault(); const need = $('#rqNeed').value.trim();
      if (need.length < 3) { $('#rqErr').hidden = false; $('#rqErr').textContent = n.eNeed; return }
      $('#rqGo').disabled = true;
      try { await API.req('POST', '/api/recipients/me/calls', { need, urgent: $('#rqUrg').checked }, RH(tok)); $('#rqNeed').value = ''; $('#rqUrg').checked = false; A.toast(n.sent); A.loadCalls(); cabinet(tok) }
      catch (x) { $('#rqErr').hidden = false; $('#rqErr').textContent = x.status ? x.message : A.T('netErr'); $('#rqGo').disabled = false }
    };
    el.querySelectorAll('[data-thx]').forEach(b => b.onclick = async () => {
      b.disabled = true;
      try { await API.req('POST', `/api/recipients/me/calls/${b.dataset.thx}/thanks`, null, RH(tok)); cabinet(tok) } catch (x) { A.toast(x.message); b.disabled = false }
    });
    if ($('#spF')) $('#spF').onsubmit = async e => {
      e.preventDefault(); const pw = $('#spPw').value;
      if (pw.length < 6) { $('#spErr').hidden = false; $('#spErr').textContent = n.ePw; return }
      try { await API.req('POST', '/api/recipients/me/password', { password: pw }, RH(tok)); A.toast(n.setPwOk); cabinet(tok) }
      catch (x) { $('#spErr').hidden = false; $('#spErr').textContent = x.status ? x.message : A.T('netErr') }
    };
    if ($('#rqNext')) $('#rqNext').onclick = () => { opRec = null; need() };
    if ($('#rqDel')) $('#rqDel').onclick = async () => {
      if (!delArm) { delArm = true; return cabinet(tok) }
      delArm = false;
      try { await API.req('DELETE', '/api/recipients/me', null, RH(tok)) } catch (x) { if (x.status != 401) { A.toast(A.T('netErr')); return } }
      setRT(null); A.toast(A.T('deleted')); mark(); need();
    };
  }

  /* ================= профиль волонтёра ================= */
  async function me() {
    const el = $('#me'), m = L('me'), lv = L('lvl'), p = A.prof;
    if (!p) { location.hash = 'volunteer'; return }
    let v = null, board = null;
    if (API.online && p.token) {
      try {
        [v, board] = await Promise.all([API.req('GET', '/api/volunteers/me', null, p.token), API.req('GET', '/api/leaderboard')]);
        p.status = v.status; p.team = v.team; p.has_pw = v.has_pw; A.setProf(p); nav();
      } catch (e) { if (e.status == 401) { p.token = null; A.setProf(p) } }
    }
    const s = v?.stats || { done: 0, hours: 0, thanks: 0, active: 0, level: 'novice', level_from: 0, next: 'helper', next_at: 10 };
    const st = v?.status;
    const pct = s.next ? Math.round(100 * (s.hours - s.level_from) / (s.next_at - s.level_from)) : 100;
    const doneN = { new: 1, trained: 2, review: 3, verified: 5, rejected: 3 }[st] || 1;
    const steps = [m.p1, m.p2, m.p3, m.p4, m.p5].map((t, i) => `<li class="${i < doneN ? 'ok' : i == doneN ? 'now' : ''} ${st == 'rejected' && i == 3 ? 'bad' : ''}">${t}</li>`).join('');
    const tile = (n, t) => `<div class="tile"><b>${n}</b><span>${t}</span></div>`;
    const lvIdx = LV.indexOf(s.level);
    const list = (rows, f) => rows.length ? `<ol class="board">${rows.map(f).join('')}</ol>` : `<p class="sub">${m.boardNone}</p>`;
    el.innerHTML = `<div class="narrow wide2">
      <section class="card mehead">
        <div class="mtop"><div><h2>${esc(p.name)}</h2>${p.team ? `<p class="sub">${m.team(esc(p.team))}</p>` : ''}</div><span class="lvpill lv-${s.level}">${lv[s.level]}</span></div>
        <div class="prog" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100"><div style="width:${pct}%"></div></div>
        <p class="sub">${s.next ? m.toNext(s.next_at - s.hours, lv[s.next]) : m.maxL}</p>
        <div class="tiles">${tile(s.done, m.tDone)}${tile(s.hours, m.tHours)}${tile(s.thanks, m.tThanks)}${tile(s.active, m.tWork)}</div>
        <div class="fa"><button type="button" class="p" id="meMap">${m.map}</button><button type="button" id="meEdit">${m.edit}</button><button type="button" id="meCert">${m.cert}</button></div>
      </section>
      ${v && !v.has_pw ? `<p class="note warn">${m.noPw} <a href="#volunteer">${m.edit}</a></p>` : ''}
      ${!v ? `<p class="note">${m.off}</p>` : `<section class="card"><h3>${m.path}</h3><ol class="path">${steps}</ol>
        <p class="stnote st-${st}">${m.st[st]}</p>
        <div class="fa">
          ${st == 'new' || st == 'rejected' ? `<button type="button" class="p" id="meLearnB">${m.learn}</button>` : ''}
          ${st == 'trained' || st == 'review' ? `<label class="btnlike ${st == 'trained' ? 'p' : ''}" for="mePhoto">${m.photo}</label><input type="file" accept="image/*" id="mePhoto" class="vh">` : ''}
        </div>
        ${st == 'trained' ? `<p class="sub">${m.photoS}</p>` : ''}
        <div id="meLearn"></div></section>`}
      <div class="two">
        <section class="card"><h3>${m.bonusT}</h3><ul class="bonus">${m.bonus.map(([lvl, t]) => {
          const on = lvIdx >= LV.indexOf(lvl);
          return `<li class="${on ? 'on' : ''}"><span>${t}</span>${on ? '' : `<small>${m.locked(lv[lvl])}</small>`}</li>`;
        }).join('')}</ul></section>
        <section class="card"><h3>${m.boardT}</h3>
          <h4>${m.boardTeams}</h4>${list(board?.teams || [], r => `<li><span>${esc(r.team)}</span><b>${m.calls(r.done)}</b></li>`)}
          <h4>${m.boardPeople}</h4>${list(board?.people || [], r => `<li><span>${esc(r.name)}${r.team ? ` <small>${esc(r.team)}</small>` : ''}</span><b>${m.calls(r.done)}</b></li>`)}
        </section>
      </div></div>
      <div class="certwrap" id="certBox" hidden>
        <div class="cert" id="certDoc">
          <svg viewBox="0 0 512 512" width="64" height="64" aria-hidden="true"><rect width="512" height="512" rx="112" fill="#e5412d"/><path d="M256 440C214 362 136 318 136 226a120 120 0 0 1 240 0c0 92-78 136-120 214Z" fill="#fff"/><path d="M256 290s-62-36-62-78a34 34 0 0 1 62-19 34 34 0 0 1 62 19c0 42-62 78-62 78Z" fill="#e5412d"/></svg>
          <p class="ctitle">${m.certT}</p><p class="cname">${esc(p.name)}</p>
          <p class="cbody">${m.certBody(esc(p.name.split(' ')[0]), s.hours, s.done)}</p>
          <p class="clevel">${lv[s.level]}${p.team ? ' · ' + esc(p.team) : ''}</p>
          <div class="csign"><span>${new Date().toLocaleDateString(A.lang == 'ky' ? 'ky-KG' : 'ru-RU')}</span><span>${m.certSign}</span></div>
        </div>
        <div class="fa noprint"><button type="button" class="p" id="certPrint">${m.print}</button><button type="button" id="certClose">${m.close}</button></div>
      </div>`;
    $('#meMap').onclick = () => { location.hash = 'app' };
    $('#meEdit').onclick = () => { location.hash = 'volunteer' };
    $('#meCert').onclick = () => { $('#certBox').hidden = false; $('#certBox').scrollIntoView({ block: 'start' }) };
    $('#certClose').onclick = () => { $('#certBox').hidden = true };
    $('#certPrint').onclick = () => { document.body.classList.add('pc'); window.print(); setTimeout(() => document.body.classList.remove('pc'), 500) };
    if ($('#meLearnB')) $('#meLearnB').onclick = () => lessons(p);
    if ($('#mePhoto')) $('#mePhoto').onchange = async e => {
      const f = e.target.files[0]; if (!f) return;
      try { vPhoto = await readPhoto(f); await API.req('POST', '/api/volunteers/me/photo', { photo: vPhoto }, p.token); A.toast(m.photoSent); me() }
      catch (x) { A.toast(x.status ? x.message : A.T('netErr')) }
    };
  }

  function lessons(p) {
    const m = L('me'), ls = L('lessons'), box = $('#meLearn');
    box.innerHTML = ls.map((l, i) => `<article class="lesson" id="ls${i}"><h4>${i + 1}. ${l.t}</h4><p>${l.x}</p>
      <fieldset><legend>${l.q}</legend>${l.a.map((a, j) => `<label class="chk"><input type="radio" name="q${i}" value="${j}"><span>${a}</span></label>`).join('')}</fieldset></article>`).join('') +
      `<p class="err" id="lsErr" hidden></p><div class="fa"><button type="button" class="p" id="lsGo">${m.check}</button></div><p id="lsRes" class="stnote" hidden></p>`;
    box.scrollIntoView({ block: 'start', behavior: 'smooth' });
    $('#lsGo').onclick = async () => {
      const ans = ls.map((_, i) => document.querySelector(`[name=q${i}]:checked`)?.value);
      if (ans.some(a => a == null)) { $('#lsErr').hidden = false; $('#lsErr').textContent = m.eAll; return }
      $('#lsErr').hidden = true; $('#lsGo').disabled = true;
      try {
        const r = await API.req('POST', '/api/volunteers/me/training', { answers: ans.map(Number) }, p.token);
        r.correct.forEach((ok, i) => { const a = $('#ls' + i); a.classList.toggle('ok', ok); a.classList.toggle('bad', !ok) });
        const res = $('#lsRes'); res.hidden = false; res.className = 'stnote ' + (r.passed ? 'st-verified' : 'st-rejected');
        res.textContent = r.passed ? m.pass(r.score, ls.length) : m.fail(r.score, ls.length);
        if (r.passed) setTimeout(me, 1800); else $('#lsGo').disabled = false;
      } catch (x) { A.toast(x.status ? x.message : A.T('netErr')); $('#lsGo').disabled = false }
    };
  }

  /* ================= семьи и партнёры ================= */
  function partners(arg) {
    const el = $('#partners'), t = L('pt');
    keepInputs(el, () => {
      el.innerHTML = `<div class="narrow wide2">
        <h2>${t.h}</h2><p class="lead">${t.lead}</p>
        <section class="card" id="ptFam"><h3>${t.famT}</h3><p>${t.famL}</p>
          <div class="pk">${t.pk.map(([a, b]) => `<div class="tile"><b>${a}</b><span>${b}</span></div>`).join('')}</div>
          <p class="sub">${t.price}</p></section>
        <div class="two">
          <section class="card"><h3>${t.coT}</h3><ul class="dots">${t.co.map(x => `<li>${x}</li>`).join('')}</ul></section>
          <section class="card"><h3>${t.govT}</h3><ul class="dots">${t.gov.map(x => `<li>${x}</li>`).join('')}</ul></section>
        </div>
        <form class="rf" id="lf" novalidate><h3>${t.formT}</h3>
          <label for="lKind"><span>${t.kind}</span><select id="lKind">${Object.entries(t.kinds).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select></label>
          <div class="two">
            <label for="lName"><span>${t.name}</span><input id="lName" autocomplete="name" maxlength="80"></label>
            <label for="lContact"><span>${t.contact}</span><input id="lContact" autocomplete="tel" maxlength="120" placeholder="${t.contactPh}"></label>
          </div>
          <label for="lOrg"><span>${t.org}</span><input id="lOrg" maxlength="120"></label>
          <label for="lMsg"><span>${t.msg}</span><textarea id="lMsg" maxlength="1000" placeholder="${t.msgPh}"></textarea></label>
          <label class="chk" for="lOk"><input type="checkbox" id="lOk"><span>${t.ok}</span></label>
          <p class="err" id="lErr" hidden></p>
          <div class="fa"><button class="p" type="submit" id="lGo">${t.go}</button></div>
        </form></div>`;
    });
    if (arg == 'family' && !$('#lName').value) $('#lKind').value = 'family';
    if (arg == 'partners' && !$('#lName').value) $('#lKind').value = 'company';
    if (arg == 'family') setTimeout(() => $('#ptFam')?.scrollIntoView({ block: 'start' }), 0);
    $('#lf').onsubmit = async e => {
      e.preventDefault();
      const err = m => { $('#lErr').hidden = !m; $('#lErr').textContent = m || '' };
      const name = $('#lName').value.trim(), contact = $('#lContact').value.trim();
      const m = name.length < 2 ? t.eName : contact.length < 5 ? t.eContact : !$('#lOk').checked ? t.eOk : '';
      err(m); if (m) return;
      if (!API.online) { err(A.T('netErr')); return }
      $('#lGo').disabled = true;
      try {
        await API.req('POST', '/api/leads', { kind: $('#lKind').value, name, contact, org: $('#lOrg').value.trim() || null, message: $('#lMsg').value.trim(), consent: true });
        $('#lf').innerHTML = `<h3>${t.formT}</h3><p class="stnote st-verified">${t.done}</p>`;
      } catch (x) { err(x.status == 422 ? x.message : A.T('netErr')); $('#lGo').disabled = false }
    };
  }

  /* ================= координатор ================= */
  async function coord() {
    const el = $('#coord'), c = L('co');
    if (!API.online) { el.innerHTML = `<div class="narrow"><h2>${c.h}</h2><p class="lead">${L('nd').off}</p></div>`; return }
    if (!coordKey) return coordLogin(el, c);
    let q;
    try { q = await API.req('GET', '/api/coord/queue', null, CH()) }
    catch (e) { if (e.status == 401) { coordKey = null; ss.set('vol-coord', null); return coordLogin(el, c) } el.innerHTML = `<div class="narrow"><p class="err">${A.T('netErr')}</p></div>`; return }
    const tile = (n, t) => `<div class="tile"><b>${n}</b><span>${t}</span></div>`;
    const img = src => src && src.startsWith('data:image/') ? `<a href="${src}" target="_blank" rel="noopener"><img class="qph" src="${src}" alt=""></a>` : '';
    const rec = r => `<article class="qcard">
        <div class="qh"><b>${esc(r.name)}</b><small>${when(r.created_at)}</small></div>
        <p>${c.age(r.gender, r.age)}${r.pensioner ? ' · ' + c.pens : ''}${r.disability ? ' · ' + c.dis(r.disability) : ''}</p>
        <p>${A.telA(r.phone)} · ${c.pinL}${esc(r.pin_last4)}</p>
        <p>${A.T('dist')(r.district)}${r.place ? ', ' + esc(r.place) : ''}${r.address ? ', ' + esc(r.address) : ''}</p>
        <p class="sub">${c.by[r.registered_by] || ''}${r.trusted_name ? ` · ${c.trust}: ${esc(r.trusted_name)} ${r.trusted_phone ? A.telA(r.trusted_phone) : ''}` : ''}</p>
        ${img(r.doc_photo) || `<p class="sub">${c.noPhoto}</p>`}
        <div class="fa"><button type="button" class="p" data-co="r:${r.id}:call">${c.okCall}</button>${r.doc_photo ? `<button type="button" class="p" data-co="r:${r.id}:doc">${c.okDoc}</button>` : ''}<button type="button" class="danger" data-co="r:${r.id}:no">${c.no}</button></div>
      </article>`;
    const vol = v => `<article class="qcard">
        <div class="qh"><b>${esc(v.name)}</b><small>${when(v.created_at)}</small></div>
        <p>${A.telA(v.phone)}${v.team ? ' · ' + esc(v.team) : ''}</p>
        <p>${c.test(v.training_score ?? 0)}${v.status == 'trained' ? ' · ' + c.waitPhoto : ''}</p>
        <p class="sub">${v.districts.map(k => A.T('distS')(k)).join(', ')}</p>
        ${img(v.id_photo)}
        <div class="fa">${(v.training_score || 0) >= 4 ? `<button type="button" class="p" data-co="v:${v.id}:ok">${c.okVol}</button>` : ''}<button type="button" class="danger" data-co="v:${v.id}:no">${c.no}</button></div>
      </article>`;
    const kinds = L('pt').kinds;
    const contact = s => s.includes('@') ? `<a href="mailto:${esc(s)}">${esc(s)}</a>` : `<a class="tel" href="tel:${esc(s)}">${esc(s)}</a>`;
    el.innerHTML = `<div class="pgwide">
      <div class="cohead"><h2>${c.h}</h2><div class="fa"><a class="btnlike p" href="#need">${c.reg}</a><button type="button" id="coRef">${c.refresh}</button><button type="button" id="coOut">${c.logout}</button></div></div>
      ${coordDemo ? `<p class="note warn">${c.demo}</p>` : ''}
      <div class="tiles">${tile(q.stats.calls_open, c.sOpen)}${tile(q.stats.calls_done, c.sDone)}${tile(q.stats.recipients, c.sRec)}${tile(q.stats.volunteers, c.sVol)}${tile(q.stats.volunteers_learning, c.sLearn)}</div>
      <h3 class="sec">${c.recT} <small>${q.recipients.length}</small></h3>
      <div class="qgrid">${q.recipients.length ? q.recipients.map(rec).join('') : `<p class="empty">${c.empty}</p>`}</div>
      <h3 class="sec">${c.volT} <small>${q.volunteers.length}</small></h3>
      <div class="qgrid">${q.volunteers.length ? q.volunteers.map(vol).join('') : `<p class="empty">${c.empty}</p>`}</div>
      <h3 class="sec">${c.leadT} <small>${q.leads.length}</small></h3>
      <ul class="calls">${q.leads.length ? q.leads.map(l => `<li class="call"><span class="nm">${esc(l.name)} · ${kinds[l.kind] || l.kind}</span><span class="tm">${when(l.created_at)}</span>
        <span class="ds">${contact(l.contact)}${l.org ? ' · ' + esc(l.org) : ''}${l.message ? '<br>' + esc(l.message) : ''}</span></li>`).join('') : `<li class="empty">${c.empty}</li>`}</ul>
    </div>`;
    $('#coRef').onclick = coord;
    $('#coOut').onclick = () => { coordKey = null; opRec = null; ss.set('vol-coord', null); ss.set('vol-coord-demo', null); mark(); coord() };
    el.querySelectorAll('[data-co]').forEach(b => b.onclick = async () => {
      const [kind, id, act] = b.dataset.co.split(':');
      const body = act == 'no' ? { decision: 'reject' } : { decision: 'approve', level: act == 'doc' ? 'doc' : 'call' };
      b.disabled = true;
      try { await API.req('POST', `/api/coord/${kind == 'r' ? 'recipients' : 'volunteers'}/${id}`, body, CH()); A.toast(c.doneR); A.loadCalls(); coord() }
      catch (x) { A.toast(x.status ? x.message : A.T('netErr')); b.disabled = false }
    });
  }

  function coordLogin(el, c) {
    el.innerHTML = `<div class="narrow"><form class="rf" id="coF" novalidate><h3>${c.h}</h3>
      <label for="coPw"><span>${c.pass}</span><input id="coPw" type="password" autocomplete="current-password"></label>
      <p class="err" id="coErr" hidden></p><div class="fa"><button class="p" type="submit">${c.login}</button></div></form></div>`;
    $('#coF').onsubmit = async e => {
      e.preventDefault(); const pw = $('#coPw').value;
      if (!pw) { $('#coErr').hidden = false; $('#coErr').textContent = c.empty0 || c.bad; $('#coPw').focus(); return }
      try {
        const r = await API.req('POST', '/api/coord/login', { password: pw });
        coordKey = pw; coordDemo = !!r.demo; ss.set('vol-coord', pw); ss.set('vol-coord-demo', r.demo ? '1' : null); mark(); coord();
      } catch (x) { $('#coErr').hidden = false; $('#coErr').textContent = x.status == 401 || x.status == 422 ? c.bad : x.status == 404 ? c.old : A.T('netErr') }
    };
  }

  const PAGES_MAP = { home, login, need, me, partners, coord };
  return {
    init(a) { A = a },
    mark,
    show(pg, arg) { cur = pg; mark(); curArg = arg || ''; delArm = false; PAGES_MAP[pg]?.(curArg) },
    relang() { nav(); if (cur && $('#' + cur) && !$('#' + cur).hidden) PAGES_MAP[cur]?.(curArg) },
  };
})();
