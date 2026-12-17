/* Логика сайта: анкета волонтёра, карта Leaflet, список заявок, связь с сервером.
   Зависит от: geodata.js (P, G), i18n.js (DIST, I), phone.js (KGPhone), api.js (API), Leaflet. */
{
const PR={mnx:74.458063,mxy:43.0125007,k:3851.281976231287,s:5254.350398636773};
const ll=(x,y)=>[PR.mxy-y/PR.s,PR.mnx+x/PR.k];
const $=s=>document.querySelector(s);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const store={get(k){try{return JSON.parse(localStorage.getItem(k))}catch(e){return null}},set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}};
const KEY='vol-calls-v2',OLD='vol-calls-v1',PKEY='vol-profile-v1',LKEY='vol-lang';
const M=60000,now=Date.now(),UNIT_M=21.2;
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ---------- языки: русский и кыргызский ---------- */
let lang=store.get(LKEY);if(!I[lang])lang='ru';
const T=k=>I[lang][k]??I.ru[k];
const LOC=()=>({ru:'ru-RU',ky:'ky-KG',en:'en-GB'})[lang];

/* ---------- геоданные ---------- */
const nums=s=>{const a=s.split(' ').map(Number),p=[];for(let i=0;i<a.length;i+=2)p.push([a[i],a[i+1]]);return p};
const RINGS={};for(const k in P)RINGS[k]=P[k].split('M').filter(Boolean).map(r=>r.replace('Z','').split('L').map(q=>q.trim().split(' ').map(Number)));
const segs=G.r.map(([c,n,s])=>{const pts=nums(s);let L=0;for(let i=1;i<pts.length;i++)L+=Math.hypot(pts[i][0]-pts[i-1][0],pts[i][1]-pts[i-1][1]);return{c,n:n<0?'':G.n[n],pts,L}});
const PL=G.pl.map(([n,x,y])=>({n,x,y}));
function inRing(x,y,r){let o=false;for(let i=0,j=r.length-1;i<r.length;j=i++){const[a,b]=r[i],[c,d]=r[j];if((b>y)!=(d>y)&&x<(c-a)*(y-b)/(d-b)+a)o=!o}return o}
function distOf(x,y){for(const k in RINGS)if(RINGS[k].some(r=>inRing(x,y,r)))return k;return null}
function nearPlace(x,y){let b=null,bd=1e9;for(const p of PL){const d=Math.hypot(p.x-x,p.y-y);if(d<bd){bd=d;b=p}}return{p:b,d:bd}}
function nearRoad(x,y){let b=null,bd=1e9;for(const s of segs){if(!s.n)continue;for(let i=1;i<s.pts.length;i++){const[a,c]=[s.pts[i-1],s.pts[i]],dx=c[0]-a[0],dy=c[1]-a[1],l=dx*dx+dy*dy||1;let t=((x-a[0])*dx+(y-a[1])*dy)/l;t=Math.max(0,Math.min(1,t));const d=Math.hypot(a[0]+t*dx-x,a[1]+t*dy-y);if(d<bd){bd=d;b=s.n}}}return{n:b,d:bd}}
const meters=u=>{const m=u*UNIT_M;return m<1000?'≈ '+Math.max(50,Math.round(m/50)*50)+' м':'≈ '+(m/1000).toFixed(1).replace('.',',')+' км'};
const shortP=n=>n.replace(/^микрорайон\s+/i,'мкр ').replace(/\s+микрорайон$/i,' мкр');
function where(c){const np=nearPlace(c.x,c.y),nr=nearRoad(c.x,c.y);return{place:np.p?shortP(np.p.n):'',road:nr.n||'',rd:nr.d}}
function jitter(seed){let r=seed%233280||7;return()=>{r=(r*9301+49297)%233280;return r/233280}}
function bboxOf(k){let a=[1e9,1e9,-1e9,-1e9];const r=RINGS[k].reduce((m,q)=>q.length>m.length?q:m);for(const[x,y]of r){a=[Math.min(a[0],x),Math.min(a[1],y),Math.max(a[2],x),Math.max(a[3],y)]}return a}
function inDistrict(k,id){const b=bboxOf(k),rnd=jitter(id);
  for(let i=0;i<120;i++){const x=b[0]+rnd()*(b[2]-b[0]),y=b[1]+rnd()*(b[3]-b[1]);if(Math.hypot(x-DIST[k].x,y-DIST[k].y)<230&&distOf(x,y)==k)return[x,y]}return[DIST[k].x,DIST[k].y]}
function atPlace(name,id){const p=PL.find(q=>q.n==name);if(!p)return null;const r=jitter(id);for(let i=0;i<20;i++){const x=p.x+(r()-.5)*14,y=p.y+(r()-.5)*14;if(distOf(x,y))return[x,y]}return[p.x,p.y]}

/* ---------- заявки (пример) ---------- */
const seed=[
 {id:101,verify:'doc',t:now-4*M,name:'Галина Петровна',phone:'0555 10-22-31',cat:'pens',pl:'6-й микрорайон',addr:'дом 14, кв. 37',need:'Закончились лекарства от давления, рецепт есть. Нужно купить и принести.',urg:true,st:'new'},
 {id:102,verify:'doc',t:now-18*M,name:'Бакыт',phone:'0555 41-07-88',cat:'inv',pl:'Джал-23 микрорайон',addr:'дом 3, кв. 12',need:'Передвигается на коляске, нужно сопроводить в поликлинику в четверг к 10:00.',urg:false,st:'new'},
 {id:103,verify:'call',t:now-35*M,name:'Нина Ивановна',phone:'0555 77-90-02',cat:'pens',pl:'Учкун',addr:'дом 58',need:'Привезти продукты на неделю, список продиктует по телефону.',urg:false,st:'work',vol:'Айпери'},
 {id:104,verify:'none',t:now-52*M,name:'Сергей Николаевич',phone:'0555 63-15-40',cat:'inv',pl:'Микрорайон Восток-5',addr:'дом 9, кв. 4',need:'Плохо видит, нужна помощь с оплатой коммунальных счетов.',urg:false,st:'new'},
 {id:105,verify:'call',t:now-80*M,name:'Айгуль эже',phone:'0555 28-44-19',cat:'pens',pl:'микрорайон Асанбай',addr:'дом 21, кв. 50',need:'Не работает лифт, 7 этаж — поднять воду и продукты.',urg:true,st:'work',vol:'Тимур'},
 {id:106,verify:'doc',t:now-110*M,name:'Мария Степановна',phone:'0555 52-60-11',cat:'pens',pl:'Пишпек',addr:'дом 40',need:'Помочь записаться к кардиологу и проводить на приём.',urg:false,st:'new'},
 {id:107,verify:'call',t:now-150*M,name:'Владимир',phone:'0555 90-31-67',cat:'pens',pl:'Ак-Орго',addr:'дом 6',need:'Забрать справку из соцзащиты.',urg:false,st:'done',vol:'Айпери',dt:now-40*M}
];
function fix(c){if(c.x==null){const a=(c.pl&&atPlace(c.pl,c.id))||(c.dist&&inDistrict(c.dist,c.id));if(a){c.x=a[0];c.y=a[1];c.ap=c.ap||'pl'}}
  if(!c.dist&&c.x!=null)c.dist=distOf(c.x,c.y)||'sve';return c}
let calls=(store.get(KEY)||store.get(OLD)||seed).map(fix);
/* обмен с сервером: формат API ↔ формат страницы */
const xy=(lat,lon)=>[(lon-PR.mnx)*PR.k,(PR.mxy-lat)*PR.s];
function fromSrv(s){const c={id:s.id,t:s.created_at,name:s.name,phone:ph(s.phone).display,cat:s.category,dist:s.district,pl:s.place,addr:s.address,need:s.need,urg:s.urgent,st:s.status,vol:s.volunteer||undefined,dt:s.done_at||undefined,ap:s.approx,verify:s.verify||'none',thanks:!!s.thanks};
  if(s.lat!=null&&s.lon!=null){[c.x,c.y]=xy(s.lat,s.lon)}return fix(c)}
const toSrv=c=>{const[lat,lon]=ll(c.x,c.y);return{name:c.name,phone:c.phone,category:c.cat,need:c.need,district:c.dist,place:c.pl||null,address:c.addr||'',urgent:!!c.urg,lat:+lat.toFixed(6),lon:+lon.toFixed(6),approx:c.ap||'pl'}};
let loading=null;
async function loadCalls(){if(!API.online||loading)return loading;
  loading=API.req('GET','/api/calls').then(list=>{calls=list.map(fromSrv);if(sel&&!calls.some(c=>c.id==sel))sel=null;
    if(!$('#appv').hidden){drawList();if(!ringing)drawMap();drawInc()}else drawMini()}).catch(()=>{}).finally(()=>{loading=null});return loading}
const srvErr=e=>{toast(e.status==409?T('taken'):e.status==401?T('eSess'):T('netErr'));if(e.status==401&&prof){prof.token=null;store.set(PKEY,prof)}loadCalls()};
let sel=null,fDist='',fSt='open',ringing=null,hist=[];
let prof=store.get(PKEY),me=prof?.name||'';
const save=()=>{if(!API.online)store.set(KEY,calls)};
const inF=c=>!fDist||(fDist=='mine'?(prof?.dists||[]).includes(c.dist):c.dist==fDist);
const fLabel=()=>fDist=='mine'?T('mine'):fDist?T('dist')(fDist):'';
const ago=t=>{const s=Math.round((Date.now()-t)/M);if(s<1)return T('ago0');if(s<60)return T('agoM')(s);const h=Math.floor(s/60);if(h<24)return T('agoH')(h);return new Date(t).toLocaleDateString(LOC())};
const hm=t=>new Date(t).toLocaleTimeString(LOC(),{hour:'2-digit',minute:'2-digit'});
const hhmm=d=>String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0');
const ph=p=>{const r=KGPhone.validate(p);return r.valid?r:{display:p,e164:''}};
const telA=p=>{const r=ph(p);return r.e164?`<a class="tel" href="tel:${r.e164}">${esc(r.display)}</a>`:esc(p)};
const vTag=c=>c.verify?`<span class="tag v-${c.verify}">${T('v_'+c.verify)}</span>`:'';
const tags=c=>`${vTag(c)}<span class="tag ${c.cat=='inv'?'inv':''}">${T('cat')[c.cat]}</span>${c.urg?`<span class="tag urg">${T('urg')}</span>`:''}${c.st=='work'?`<span class="tag">${T('work')}${c.vol?' · '+esc(c.vol):''}</span>`:''}${c.st=='done'?`<span class="tag ok">${T('done')}</span>`:''}`;
let tt;function toast(msg,canUndo=false){$('#tMsg').textContent=msg;$('#undo').hidden=!canUndo;$('#toast').hidden=false;clearTimeout(tt);tt=setTimeout(()=>$('#toast').hidden=true,6000)}

/* ---------- заглавная: анкета волонтёра ---------- */
const blankDays=()=>Array.from({length:7},()=>({on:false,from:'18:00',to:'21:00'}));
let rdays=blankDays(),delArm=false;
const checked=n=>[...document.querySelectorAll(`[name=${n}]:checked`)].map(x=>x.value);
function drawChips(){const d=checked('rd'),h=checked('rh');
  $('#rDist').innerHTML=Object.keys(DIST).map(k=>`<label class="d-${k}"><input type="checkbox" name="rd" value="${k}" ${d.includes(k)?'checked':''}>${T('dist')(k)}</label>`).join('');
  $('#rHelp').innerHTML=Object.entries(T('help')).map(([k,v])=>`<label><input type="checkbox" name="rh" value="${k}" ${h.includes(k)?'checked':''}>${v}</label>`).join('')}
function drawDays(){const DY=T('days');$('#days').innerHTML=rdays.map((d,i)=>`<div class="day ${d.on?'':'off'}"><label class="dn" for="dy${i}"><input type="checkbox" id="dy${i}" data-i="${i}" ${d.on?'checked':''}>${DY[i]}</label><input type="time" id="df${i}" data-i="${i}" data-k="from" value="${d.from}" aria-label="${DY[i]}: ${T('from')}" ${d.on?'':'disabled'}><span>—</span><input type="time" id="dt${i}" data-i="${i}" data-k="to" value="${d.to}" aria-label="${DY[i]}: ${T('to')}" ${d.on?'':'disabled'}></div>`).join('');sumr()}
const sched=days=>{const DS=T('ds'),g=[];days.forEach((d,i)=>{if(!d.on)return;const k=d.from+'–'+d.to,l=g[g.length-1];if(l&&l.k==k&&l.e==i-1){l.e=i}else g.push({k,s:i,e:i})});return g.map(x=>(x.s==x.e?DS[x.s]:DS[x.s]+'–'+DS[x.e])+' '+x.k).join(', ')};
function sumr(){const s=sched(rdays);$('#sumr').textContent=s?T('sched')(s):T('schedNone')}
$('#days').addEventListener('change',e=>{const i=+e.target.dataset.i;if(e.target.type=='checkbox'){rdays[i].on=e.target.checked;drawDays();if(rdays[i].on)$('#df'+i).focus()}else{rdays[i][e.target.dataset.k]=e.target.value;sumr()}});
$('#pre').onclick=e=>{const p=e.target.dataset.p;if(!p)return;rdays=rdays.map((d,i)=>p=='none'?{...d,on:false}:p=='wkev'?(i<5?{on:true,from:'18:00',to:'21:00'}:{...d,on:false}):p=='wkend'?(i>4?{on:true,from:'10:00',to:'18:00'}:{...d,on:false}):{on:true,from:'09:00',to:'18:00'});drawDays()};
function drawMini(){const open=calls.filter(c=>c.st!='done'),s=checked('rd');
  $('#nOpen').textContent=open.length;
  $('#mini').innerHTML=Object.keys(DIST).map(k=>`<path class="d-${k} ${s.includes(k)?'on':''}" data-k="${k}" d="${P[k]}" tabindex="0" role="checkbox" aria-checked="${s.includes(k)}" aria-label="${T('dist')(k)}"></path>`).join('')+
  Object.entries(DIST).map(([k,v])=>{const n=open.filter(c=>c.dist==k).length;return`<text class="d-${k}" x="${v.x}" y="${v.y-30}">${T('distS')(k)}<tspan x="${v.x}" dy="42">${n?T('n')(n):T('none')}</tspan></text>`}).join('')}
const togD=k=>{const b=document.querySelector(`[name=rd][value=${k}]`);b.checked=!b.checked;drawMini()};
$('#mini').addEventListener('click',e=>{const p=e.target.closest('path');if(p)togD(p.dataset.k)});
$('#mini').addEventListener('keydown',e=>{const p=e.target.closest('path');if(p&&(e.key=='Enter'||e.key==' ')){e.preventDefault();togD(p.dataset.k)}});
$('#rDist').addEventListener('change',drawMini);
function formTexts(){$('#rfT').textContent=prof?T('formEdit'):T('formNew');$('#rPwL').textContent=prof?T('rPwNew'):T('rPw');$('#rGo').textContent=prof?T('goEdit'):T('goNew');$('#rDel').textContent=delArm?T('delSure'):T('del')}
function fillForm(){const p=prof;$('#already').hidden=!p;$('#rDel').hidden=!p;delArm=false;
  if(p){$('#alName').textContent=p.name;$('#rName').value=p.name;$('#rPhone').value=ph(p.phone).display;$('#rOk').checked=true;$('#rAdult').checked=true;$('#rTeam').value=p.team||'';rdays=p.days.map(d=>({...d}))}else rdays=blankDays();
  drawChips();if(p){document.querySelectorAll('[name=rd]').forEach(x=>x.checked=p.dists.includes(x.value));document.querySelectorAll('[name=rh]').forEach(x=>x.checked=p.help.includes(x.value))}
  drawDays();drawMini();formTexts();phoneHint(false)}
function phoneHint(final){const el=$('#rPhone'),v=el.value,r=KGPhone.validate(v),h=$('#phHint');
  if(!v.trim()||(!final&&!r.valid&&r.error!='chars'&&r.error!='country')){h.textContent=T('phHint');h.className='hint';el.removeAttribute('aria-invalid');return r}
  h.textContent=r.valid?T('phOk')(r.display,r.kind):T('ePh')[r.error];h.className='hint '+(r.valid?'ok':'bad');el.setAttribute('aria-invalid',!r.valid);return r}
$('#rPhone').addEventListener('input',e=>{const el=e.target;if(el.selectionStart==el.value.length&&e.inputType!='deleteContentBackward')el.value=KGPhone.format(el.value);phoneHint(false)});
$('#rPhone').addEventListener('blur',()=>{if($('#rPhone').value.trim())phoneHint(true)});
$('#rDel').onclick=async()=>{if(!delArm){delArm=true;formTexts();return}
  if(API.online&&prof?.token){try{await API.req('DELETE','/api/volunteers/me',null,prof.token)}catch(e){if(e.status!=401){toast(T('netErr'));return}}}
  try{localStorage.removeItem(PKEY)}catch(e){}prof=null;me='';$('#rf').reset();fillForm();toast(T('deleted'))};
const showErr=(msg,focus)=>{$('#rErr').hidden=!msg;$('#rErr').textContent=msg||'';if(msg&&focus)$(focus)?.focus()};
let sending=false;
$('#rf').onsubmit=async e=>{e.preventDefault();if(sending)return;
  const name=$('#rName').value.trim(),pw=$('#rPw').value,pr=phoneHint(true),dists=checked('rd'),help=checked('rh'),bad=rdays.find(d=>d.on&&d.from>=d.to);
  const [err,f]=!name?[T('eName'),'#rName']:!pr.valid?[T('ePh')[pr.error],'#rPhone']:!dists.length?[T('eDist')]:!rdays.some(d=>d.on)?[T('eDays')]:bad?[T('eTime')]:(pw.length<6&&(pw||(!prof&&API.online)))?[T('ePw'),'#rPw']:!$('#rAdult').checked?[T('eAdult'),'#rAdult']:!$('#rOk').checked?[T('eOk'),'#rOk']:[''];
  showErr(err,f);if(err)return;
  const days=rdays.map(d=>({...d})),first=!prof,team=$('#rTeam').value.trim()||null;let token=prof?.token||null,st=prof?.status||null;
  if(API.online){sending=true;const b=$('#rGo'),old=b.textContent;b.textContent=T('sending');b.disabled=true;
    const body={name,phone:pr.e164,districts:dists,help,days,lang,team,adult:true,password:pw||null,consent:true};
    try{if(token){try{st=(await API.req('PUT','/api/volunteers/me',body,token)).status}catch(x){if(x.status!=401)throw x;token=null}}
      if(!token){const r=await API.req('POST','/api/volunteers',body);token=r.token;st=r.volunteer.status}}
    catch(x){showErr(x.status==422?x.message:T('netErr'),x.field=='phone'?'#rPhone':null);return}
    finally{sending=false;b.disabled=false;b.textContent=old}}
  prof={name,phone:pr.display,dists,help,days,team,at:prof?.at||Date.now(),token,status:st,has_pw:!!(pw||prof?.has_pw)};$('#rPw').value='';store.set(PKEY,prof);me=name;
  if(first&&dists.length<4)fDist='mine';location.hash=(API.online&&st!='verified')?'me':'app'};
$('#toApp').onclick=()=>{location.hash='app';route()};
$('#brand').onclick=()=>{location.hash='home'};

/* ---------- смена волонтёра ---------- */
function shift(){if(!prof)return'';const n=new Date(),di=(n.getDay()+6)%7,t=hhmm(n),d=prof.days[di];
  if(d.on&&d.from<=t&&t<d.to)return T('shNow')(d.to);
  if(d.on&&t<d.from)return T('shToday')(d.from);
  for(let i=1;i<=7;i++){const j=(di+i)%7,x=prof.days[j];if(x.on)return T('shNext')(i==1?T('tomorrow'):T('ds')[j],x.from)}return''}
function drawWho(){$('#who').innerHTML=prof?`<div><span class="nm">${esc(prof.name)}</span><span class="sh">${esc(shift())}</span></div><button type="button" id="toHome">${T('prof')}</button>`:'';const b=$('#toHome');if(b)b.onclick=goHome}
function goHome(){location.hash='me'}

/* ---------- переключение языка ---------- */
function staticTexts(){document.documentElement.lang=lang;document.title=T('title');
  document.querySelectorAll('[data-t]').forEach(el=>el.textContent=T(el.dataset.t));
  document.querySelectorAll('[data-th]').forEach(el=>el.innerHTML=T(el.dataset.th));
  document.querySelectorAll('[data-tp]').forEach(el=>el.placeholder=T(el.dataset.tp));
  document.querySelectorAll('[data-ta]').forEach(el=>el.setAttribute('aria-label',T(el.dataset.ta)));
  for(const b of $('#lang').children)b.setAttribute('aria-pressed',b.dataset.l==lang);
  const fc=$('#fc').value;$('#fc').innerHTML=`<option value="">${T('fcAll')}</option><option value="pens">${T('fcP')}</option><option value="inv">${T('fcI')}</option>`;$('#fc').value=fc;
  fdOpts()}
function fdOpts(){$('#fd').innerHTML=`<option value="">${T('fdAll')}</option>`+(prof&&prof.dists.length<4?`<option value="mine">${T('mine')}</option>`:'')+Object.keys(DIST).map(k=>`<option value="${k}">${T('dist')(k)}</option>`).join('');$('#fd').value=fDist}
let afterLang=()=>{};
function setLang(l){lang=l;store.set(LKEY,l);staticTexts();themeBtn();
  if($('#appv').hidden){drawChips();drawDays();drawMini();formTexts();if(prof)$('#alName').textContent=prof.name}else afterLang();PAGES.relang()}
/* ---------- светлая / тёмная тема ----------
   Без выбора сайт следует настройке телефона или компьютера. Нажатие на кнопку закрепляет тему. */
const darkMQ=matchMedia('(prefers-color-scheme: dark)');
const isDark=()=>{const t=document.documentElement.dataset.theme;return t?t=='dark':darkMQ.matches};
function themeBtn(){const d=isDark(),b=$('#theme');b.setAttribute('aria-label',d?T('toLight'):T('toDark'));b.title=b.getAttribute('aria-label');b.classList.toggle('dk',d)}
$('#theme').onclick=()=>{const t=isDark()?'light':'dark';document.documentElement.dataset.theme=t;try{localStorage.setItem('vol-theme',t)}catch(e){}themeBtn()};
darkMQ.addEventListener?.('change',themeBtn);
themeBtn();
$('#lang').onclick=e=>{const b=e.target.closest('button');if(b){setLang(b.dataset.l);drawMode();if($('#appv').hidden)phoneHint(false)}};
staticTexts();

/* ---------- карта Leaflet ---------- */
/* ---------- общее для страниц из pages.js ---------- */
window.APP={T,esc,store,toast,ph,telA,PL,DIST,distOf,atPlace,ll,shortP,route,loadCalls,
  resetForm(){$('#rf').reset();rdays=blankDays();delArm=false},get prof(){return prof},setProf(p){prof=p;me=p?.name||'';if(p)store.set(PKEY,p);else try{localStorage.removeItem(PKEY)}catch(e){}},
  get lang(){return lang},LOC};
PAGES.init(window.APP);

if(!window.L){$('#map').textContent=T('mapErr');fillForm();throw new Error('Leaflet не загрузился')}
const HOME=L.latLngBounds([ll(0,210),ll(1000,1360)]);
const map=L.map('map',{zoomSnap:.5,minZoom:10,maxZoom:19,maxBounds:HOME.pad(.8)});
$('#map').querySelector('[data-t=mapLoad]')?.remove();
map.setView(HOME.getCenter(),12);
map.attributionControl.setPrefix(false);
const tiles=L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,opacity:.8,attribution:'© OpenStreetMap'}).addTo(map);
const pinSvg=col=>`<svg width="34" height="46" viewBox="-17 -44 34 46"><path d="M0 0C-5-11-15-17-15-28a15 15 0 0 1 30 0c0 11-10 17-15 28Z" fill="${col}" stroke="#fff" stroke-width="2.5"/><circle cy="-28" r="5.5" fill="#fff"/></svg>`;
const pinIcon=c=>L.divIcon({className:'pin',html:pinSvg(c),iconSize:[34,46],iconAnchor:[17,44],popupAnchor:[0,-40]});

/* запасная схема — если плитки OSM не загружаются */
const fb=L.layerGroup(),fbLabels=L.layerGroup(),fbStreets=L.layerGroup();let fbOn=false,tileOk=false,tileErr=0;
function buildFallback(){
  map.createPane('base').style.zIndex=350;const R=L.svg({padding:.5,pane:'base'});
  G.k.forEach(([s])=>L.polygon(nums(s).map(p=>ll(...p)),{renderer:R,className:'fb-pk',interactive:false}).addTo(fb));
  for(const t of[1,0])L.polyline(G.w.filter(w=>w[0]==t).map(w=>nums(w[1]).map(p=>ll(...p))),{renderer:R,className:'fb-wt',weight:t?1.3:2.4,interactive:false}).addTo(fb);
  const W=[3,2.4,1.7,1.1];
  for(const c of[3,2,1,0]){const lines=segs.filter(s=>s.c==c).map(s=>s.pts.map(p=>ll(...p)));
    L.polyline(lines,{renderer:R,className:'fb-rf fb-r'+c,weight:W[c],interactive:false}).addTo(fb)}
  PL.forEach(p=>L.marker(ll(p.x,p.y),{interactive:false,keyboard:false,icon:L.divIcon({className:'plc',html:esc(shortP(p.n)),iconSize:[140,16],iconAnchor:[70,8]})}).addTo(fbLabels));
  fb.addTo(map);fbLabels.addTo(map);fbStreets.addTo(map);
}
function streetLabels(){if(!fbOn)return;fbStreets.clearLayers();if(map.getZoom()<15)return;
  const b=map.getBounds().pad(-.08),best={};
  for(const s of segs){if(!s.n||s.L<6)continue;const m=s.pts[Math.floor(s.pts.length/2)];if(!b.contains(ll(...m)))continue;if(!best[s.n]||best[s.n].L<s.L)best[s.n]=s}
  const used=[];let n=0;
  for(const s of Object.values(best).sort((a,b)=>a.c-b.c||b.L-a.L)){
    const i=Math.max(1,Math.floor(s.pts.length/2)),a=s.pts[i-1],c=s.pts[i]||a,mx=(a[0]+c[0])/2,my=(a[1]+c[1])/2;
    const pt=map.latLngToContainerPoint(ll(mx,my));if(used.some(q=>q.distanceTo(pt)<110))continue;used.push(pt);
    const p1=map.latLngToContainerPoint(ll(...a)),p2=map.latLngToContainerPoint(ll(...c));let ang=Math.atan2(p2.y-p1.y,p2.x-p1.x)*180/Math.PI;if(ang>90)ang-=180;if(ang<-90)ang+=180;
    L.marker(ll(mx,my),{interactive:false,keyboard:false,icon:L.divIcon({className:'stl',html:`<div style="transform:rotate(${ang.toFixed(0)}deg)">${esc(s.n)}</div>`,iconSize:[200,16],iconAnchor:[100,8]})}).addTo(fbStreets);if(++n>28)break}
}
function goFallback(){if(fbOn||tileOk)return;fbOn=true;map.removeLayer(tiles);buildFallback();map.attributionControl.addAttribution('© OpenStreetMap');streetLabels()}
tiles.on('tileload',()=>{tileOk=true});
tiles.on('tileerror',()=>{if(++tileErr>=2&&!tileOk)goFallback()});
setTimeout(()=>{if(!tileOk)goFallback()},5000);

/* районы */
const DP={},DL={};
{const allR=Object.values(RINGS).flat().map(r=>r.map(p=>ll(...p))),o=HOME.pad(3);
 L.polygon([[o.getSouthWest(),o.getNorthWest(),o.getNorthEast(),o.getSouthEast()],...allR],{className:'mask',interactive:false}).addTo(map);
 for(const k in RINGS)L.polygon(RINGS[k].map(r=>r.map(p=>ll(...p))),{className:'dcase',interactive:false}).addTo(map)}
for(const k in DIST){
  DP[k]=L.polygon(RINGS[k].map(r=>r.map(p=>ll(...p))),{className:'d d-'+k,weight:2.5}).addTo(map);
  DP[k].on('click',e=>{L.DomEvent.stopPropagation(e);districtClick(k)});
  DL[k]=L.marker(ll(DIST[k].x,DIST[k].y),{interactive:false,keyboard:false,icon:L.divIcon({className:'dl d-'+k,html:'',iconSize:[160,40],iconAnchor:[80,20]})}).addTo(map);
}
const dotsL=L.layerGroup().addTo(map),markL=L.layerGroup().addTo(map);

/* кнопка «Весь город» */
let homeA=null;
const Home=L.Control.extend({options:{position:'topleft'},onAdd(){const d=L.DomUtil.create('div','leaflet-bar');homeA=L.DomUtil.create('a','leaflet-control-home',d);homeA.href='#';homeA.setAttribute('role','button');homeTxt();
  L.DomEvent.on(homeA,'click',e=>{L.DomEvent.preventDefault(e);L.DomEvent.stopPropagation(e);fDist='';fly(HOME);render()});return d}});
function homeTxt(){if(homeA){homeA.textContent=T('all');homeA.title=T('allTitle')}}
map.addControl(new Home());
const zoomCls=()=>{const z=map.getZoom(),w=$('#wrap');w.classList.toggle('zhi',z>=14.5);w.classList.toggle('zlo',z<13.5);w.classList.toggle('zmid',z<13.5)};
map.on('zoomend',()=>{zoomCls();streetLabels()});map.on('moveend',streetLabels);zoomCls();
let fitted=false;
const mapRO=new ResizeObserver(()=>{const w=$('#wrap');if(!w.clientWidth||!w.clientHeight)return;map.invalidateSize({pan:false});if(!fitted){fitted=true;map.fitBounds(fBounds())}});mapRO.observe($('#wrap'));
function fly(b){reduce?map.fitBounds(b):map.flyToBounds(b,{duration:.6})}
function flyTo(c){const p=ll(c.x,c.y);reduce?map.setView(p,15.5):map.flyTo(p,15.5,{duration:.7})}
function districtBounds(k){const b=bboxOf(k);return L.latLngBounds([ll(b[0],b[1]),ll(b[2],b[3])]).pad(.04)}
function fBounds(){if(!fDist)return HOME;const ks=fDist=='mine'?(prof?.dists||[]):[fDist];if(!ks.length)return HOME;let b=districtBounds(ks[0]);ks.slice(1).forEach(k=>b.extend(districtBounds(k)));return b}

function popupHtml(c){const w=where(c);return`<b>${esc(c.name)}</b><br>${esc(c.need)}<div class="pp">${esc(w.place||T('distS')(c.dist))}${w.road?', '+T('near')+': '+esc(w.road):''} · ${T('dist')(c.dist)}<br>${telA(c.phone)} · ${esc(c.addr)}</div>`}
function drawMap(){
  const open=calls.filter(c=>c.st!='done'),focus=ringing||calls.find(c=>c.id==sel),hot=focus?focus.dist:null;
  for(const k in DIST){const n=open.filter(c=>c.dist==k).length,el=DP[k].getElement();
    if(el){el.classList.toggle('hot',k==hot);el.classList.toggle('f',k==fDist||(fDist=='mine'&&(prof?.dists||[]).includes(k)))}
    DL[k].setIcon(L.divIcon({className:'dl d-'+k+(k==hot?' on':''),html:`<b>${T('distS')(k)}</b><span>${n?T('n')(n):T('none')}</span>`,iconSize:[160,40],iconAnchor:[80,20]}))}
  dotsL.clearLayers();
  open.filter(c=>c!=focus).forEach(c=>L.circleMarker(ll(c.x,c.y),{radius:8,className:'dot'+(c.urg?' u':''),weight:2}).bindPopup(popupHtml(c)).on('click',()=>select(c,true)).addTo(dotsL));
  markL.clearLayers();
  if(focus){const p=ll(focus.x,focus.y),R=(focus.ap=='pick'?150:300);
    L.circle(p,{radius:R,className:'area',interactive:false}).addTo(markL);
    if(!reduce)L.circle(p,{radius:R,className:'pulse',interactive:false}).addTo(markL);
    const m=L.marker(p,{icon:pinIcon('#e5412d'),zIndexOffset:1000}).bindPopup(popupHtml(focus)+`<div class="pp"><b>${T('here')}</b></div>`).addTo(markL);
    setTimeout(()=>m.openPopup(),reduce?0:750)}
  $('#mapT').firstChild.textContent=hot?T('fromDist')(hot):fDist?fLabel():T('mapT');
  if(focus){const w=where(focus);$('#mapS').textContent=`${w.place?T('mark')+': '+w.place:''}${w.road?' · '+T('near')+': '+w.road:''}`}
  else $('#mapS').textContent=fDist?T('shown')(fLabel()):T('mapHint');
}

/* ---------- панель звонка и список ---------- */
function drawInc(){
  const el=$('#inc'),c=ringing||calls.find(x=>x.id==sel);
  el.classList.toggle('ringing',!!ringing);
  if(!c){el.innerHTML=`<h3>${T('idleT')}</h3><p class="meta">${T('idleP')}</p><div class="acts"><button class="p" data-a="sim">${T('incB')}</button></div>`;return}
  const w=where(c);
  el.innerHTML=`<div class="meta"><span>${ringing?T('incAt')(hm(c.t)):T('reqAt')(hm(c.t),ago(c.t))}</span></div>
  <h3>${esc(c.name)} · ${T('dist')(c.dist)}</h3>
  <div class="meta"><span>${telA(c.phone)}</span><span>${esc(c.addr)}</span></div>
  <div class="where">${T('approx')}: <b>${esc(w.place||T('dist')(c.dist))}</b>${w.road?`, ${T('near')}: ${esc(w.road)} (${meters(w.rd)})`:''}.<br>${c.ap=='pick'?T('approxPick'):T('approxPl')}</div>
  <div>${tags(c)}</div>
  <p class="need">${esc(c.need)}</p>
  <div class="acts">${ringing?`<button class="p" data-a="take">${T('take')}</button><button data-a="later">${T('later')}</button>`:
   c.st=='new'?`<button class="p" data-a="work" data-id="${c.id}">${T('startW')}</button>`:
   c.st=='work'?`<button class="p" data-a="done" data-id="${c.id}">${T('finish')}</button><button data-a="back" data-id="${c.id}">${T('back')}</button>`:
   `<button data-a="back" data-id="${c.id}">${T('reopen')}</button>`}<button data-a="zoom">${T('show')}</button><button data-a="close">${T('hide')}</button></div>`;
}
function drawList(){
  const q=$('#q').value.trim().toLowerCase(),fc=$('#fc').value;
  const rows=calls.filter(c=>(fSt=='all'||(fSt=='open'?c.st!='done':c.st=='done'))&&inF(c)&&(!fc||c.cat==fc)&&(!q||[c.name,c.phone,c.addr,c.need,c.pl,T('dist')(c.dist)].join(' ').toLowerCase().includes(q)))
   .sort((a,b)=>(a.st=='done')-(b.st=='done')||(b.urg-a.urg)||(b.t-a.t));
  $('#cnt').textContent=T('n')(rows.length)+(fDist?' · '+fLabel():'');
  $('#list').innerHTML=rows.length?rows.map(c=>{const w=where(c);return`<li class="call ${c.id==sel?'sel':''} ${c.st=='done'?'done':''}" data-id="${c.id}" tabindex="0">
   <span class="nm">${esc(c.name)} · ${esc(w.place||T('distS')(c.dist))}</span><span class="tm">${hm(c.t)}<br>${ago(c.t)}</span>
   <span class="ds">${T('dist')(c.dist)}${w.road?' · '+T('near')+': '+esc(w.road):''}<br>${esc(c.need)}</span><span class="tags">${tags(c)}</span>
   ${c.st!='done'?`<span class="row">${c.st=='new'?`<button class="p" data-a="work" data-id="${c.id}">${T('startS')}</button>`:`<button data-a="done" data-id="${c.id}">${T('finish')}</button>`}</span>`:''}</li>`}).join(''):
   `<li class="empty">${T('empty')}</li>`;
  const td=new Date().toDateString();
  $('#kN').textContent=calls.filter(c=>c.st=='new').length;$('#kW').textContent=calls.filter(c=>c.st=='work').length;
  $('#kD').textContent=calls.filter(c=>c.st=='done'&&new Date(c.dt||c.t).toDateString()==td).length;
  $('#fd').value=fDist;
}
const render=()=>{drawMap();drawInc();drawList()};
afterLang=()=>{homeTxt();drawWho();render();map.closePopup()};

/* ---------- действия ---------- */
const snap=msg=>{hist.push(JSON.stringify(calls));if(hist.length>30)hist.shift();toast(msg,true)};
$('#undo').onclick=()=>{const h=hist.pop();if(h){const before=calls;calls=JSON.parse(h);save();ringing=null;render();
  if(API.online){const was=new Map(calls.map(c=>[c.id,c]));
    Promise.all(before.map(c=>{const o=was.get(c.id);if(!o)return API.req('DELETE','/api/calls/'+c.id,null,prof?.token);
      if(o.st!=c.st)return API.req('PATCH','/api/calls/'+c.id,{status:o.st,volunteer:o.vol||null},prof?.token)})).catch(srvErr).finally(loadCalls)}}
  $('#toast').hidden=true};
const canTake=()=>!API.online||prof?.status=='verified';
function needVerify(){toast(T('needVerify'))}
/* статус мог смениться: координатор допустил волонтёра с другого устройства */
async function ensureVerified(){if(canTake())return true;try{const v=await API.req('GET','/api/volunteers/me',null,prof?.token);prof.status=v.status;store.set(PKEY,prof)}catch(e){}return canTake()}
function setSt(id,st){const c=calls.find(x=>x.id==id);if(!c)return;if(st=='work'&&!canTake()){ensureVerified().then(ok=>ok?setSt(id,st):needVerify());return}
  snap(st=='work'?T('tW')(c.name):st=='done'?T('tD')(c.name):T('tR')(c.name));
  c.st=st;if(st=='work')c.vol=me||T('vol');if(st=='new')delete c.vol;if(st=='done')c.dt=Date.now();save();render();
  if(API.online)API.req('PATCH','/api/calls/'+id,{status:st,volunteer:me||null},prof?.token).catch(srvErr)}
function select(c,fromMap){if(ringing)take(true);sel=c?c.id:null;render();if(c)flyTo(c);if(fromMap&&c)$('#inc').scrollIntoView({block:'nearest',behavior:reduce?'auto':'smooth'})}
function districtClick(k){if(fDist==k){fDist='';fly(HOME)}else{fDist=k;if(ringing)take(true);sel=null;fly(districtBounds(k))}render()}

const NM=['Людмила Сергеевна','Асан ата','Валентина','Мээрим','Олег Петрович','Зинаида Фёдоровна','Канат','Тамара'];
const ND=['Нужно купить лекарства, рецепт на руках.','Помочь донести продукты из магазина.','Сопроводить к врачу на приём.','Сломался обогреватель, нужна помощь найти мастера.','Одиноко, просит позвонить и поговорить.','Помочь записаться к врачу онлайн.'];
let okPL=null;
function sim(){const r=a=>a[Math.floor(Math.random()*a.length)],id=Date.now();okPL??=PL.filter(q=>distOf(q.x,q.y)&&nearRoad(q.x,q.y).d<18);
  const p=r(okPL.length?okPL:PL),a=atPlace(p.n,id),d2=()=>String(10+Math.floor(Math.random()*89));
  if(ringing)take(true);
  ringing=fix({id,t:Date.now(),name:r(NM),phone:`+996 555 ${100+Math.floor(Math.random()*900)} ${100+Math.floor(Math.random()*900)}`,cat:Math.random()<.6?'pens':'inv',pl:p.n,x:a[0],y:a[1],ap:'pl',addr:'дом '+(1+Math.floor(Math.random()*90))+', кв. '+(1+Math.floor(Math.random()*120)),need:r(ND),urg:Math.random()<.3,st:'new'});
  sel=null;render();flyTo(ringing);$('#inc').scrollIntoView({block:'nearest',behavior:reduce?'auto':'smooth'})}
function take(asNew){const c=ringing;if(!c)return;if(!asNew&&!canTake()){ensureVerified().then(ok=>ok?take(asNew):needVerify());return}ringing=null;snap(asNew?T('tQ'):T('tT'));
  if(!asNew){c.st='work';c.vol=me||T('vol')}calls.unshift(c);sel=asNew?null:c.id;save();render();
  if(API.online)(async()=>{try{const s=await API.req('POST','/api/calls',toSrv(c),prof?.token);const tmp=c.id;c.id=s.id;if(sel==tmp)sel=s.id;
    if(!asNew)await API.req('PATCH','/api/calls/'+s.id,{status:'work',volunteer:me||null},prof?.token);render()}catch(e){srvErr(e)}})()}

document.addEventListener('click',e=>{if(e.target.closest('#map'))return;const b=e.target.closest('[data-a]');
  if(b){const a=b.dataset.a,id=+b.dataset.id;
    if(a=='sim')sim();else if(a=='take')take(false);else if(a=='later')take(true);
    else if(a=='close'){if(ringing)take(true);sel=null;map.closePopup();render()}
    else if(a=='zoom'){const c=ringing||calls.find(x=>x.id==sel);c&&flyTo(c)}
    else if(a=='work')setSt(id,'work');else if(a=='done')setSt(id,'done');else if(a=='back')setSt(id,'new');return}
  const li=e.target.closest('.call');if(li)select(calls.find(c=>c.id==+li.dataset.id))});
document.addEventListener('keydown',e=>{if((e.key=='Enter'||e.key==' ')&&e.target.classList?.contains('call')){e.preventDefault();e.target.click()}});
$('#stSeg').onclick=e=>{const b=e.target.closest('button');if(!b)return;fSt=b.dataset.v;for(const x of $('#stSeg').children)x.setAttribute('aria-pressed',x==b);drawList()};
$('#q').oninput=drawList;$('#fc').onchange=drawList;
$('#fd').onchange=e=>{fDist=e.target.value;fly(fBounds());drawMap();drawList()};
$('#sim').onclick=sim;

/* ---------- переходы между страницами ---------- */
const PAGE_IDS=['home','login','reg','appv','need','me','partners','coord'];
function route(){const h=location.hash.slice(1);PAGES.mark();
  const pg=h=='app'?(prof?'appv':'reg'):(h=='volunteer'||h=='register')?'reg':h=='me'?(prof?'me':'reg'):(h=='need'||h=='coord'||h=='login')?h:(h=='partners'||h=='family')?'partners':'home';
  PAGE_IDS.forEach(id=>{$('#'+id).hidden=id!=pg});const app=pg=='appv';
  document.querySelectorAll('.av').forEach(x=>x.hidden=!app);
  if(app){fdOpts();drawWho();homeTxt();render();loadCalls();setTimeout(()=>{map.invalidateSize();map.fitBounds(fBounds())},60)}else if(pg=='reg')fillForm();else PAGES.show(pg,h);
  window.scrollTo(0,0)}
addEventListener('hashchange',route);
route();
setInterval(()=>{if(!$('#appv').hidden){drawList();drawWho()}},60000);
/* сервер: проверить связь, загрузить заявки, обновлять каждые 15 секунд */
function drawMode(){$('#mode').textContent=API.online?T('online'):T('offline')}
API.detect().then(on=>{drawMode();if(!on)return;loadCalls();
  PAGES.relang();
  if(prof?.token)API.req('GET','/api/volunteers/me',null,prof.token).then(v=>{prof.status=v.status;prof.team=v.team;prof.has_pw=v.has_pw;store.set(PKEY,prof);PAGES.mark()}).catch(e=>{if(e.status==401){prof.token=null;store.set(PKEY,prof)}});
  setInterval(()=>{if(!document.hidden&&!$('#appv').hidden)loadCalls()},15000)});
}
