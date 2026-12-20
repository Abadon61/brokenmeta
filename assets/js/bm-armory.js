/* Generated from the guide mock-up (BMArmory): 3D armory on the transmog viewer. */
(function () {
'use strict';
const SITE = (window.BM_ROOT || '').replace(/\/$/, '') || '.';   // same-origin: works on the site and on a local build
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const ICON = n => `https://wow.zamimg.com/images/wow/icons/large/${n}.jpg`;
const QUALITY = { 0:'#9d9d9d', 1:'#e8e4f5', 2:'#3fe36b', 3:'#4a9bff', 4:'#b48cff', 5:'#ff9d3d' };
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;' }[c]));
function injectCSS(id, css){ if(document.getElementById(id)) return; const s = document.createElement('style'); s.id = id; s.textContent = css; document.head.appendChild(s); }
const loadScript = src => new Promise((ok, ko) => { const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = ko; document.head.appendChild(s); });

/* =====================================================================================
   ARMURERIE 3D
   ===================================================================================== */
// Races du visualiseur du site : [identifiant homme, identifiant femme]
const RACES = { human:[1,2], dwarf:[5,6], nightelf:[7,8], gnome:[13,14], orc:[3,4], undead:[9,10], tauren:[11,12], troll:[15,16], skyborne:[218,219] };
// Emplacement → type d'inventaire pour setEquips (armures visibles)
const ARMOR_INV = { 'Tête':1, 'Épaules':3, 'Torse':5, 'Taille':6, 'Jambes':7, 'Pieds':8, 'Poignets':9, 'Mains':10, 'Dos':16, 'Chemise':4, 'Tabard':19 };
const WEAPON_KEY = { 'Main droite':'mh', 'Main gauche':'oh', 'Distance':'rng' };
const LEFT = ['Tête','Cou','Épaules','Dos','Torse','Poignets','Mains','Taille'];
const RIGHT = ['Jambes','Pieds','Anneau 1','Anneau 2','Bijou 1','Bijou 2','Main droite','Main gauche','Distance'];
// Points de rappel sur le modèle du jeu, en fraction de sa hauteur [x, y, z]
const REAL_ANCHORS = {
  'Tête':[0,.93,.06], 'Cou':[0,.76,.14], 'Épaules':[.2,.8,0], 'Dos':[.12,.62,-.16], 'Torse':[.05,.64,.14],
  'Poignets':[.27,.5,.04], 'Mains':[.29,.41,.06], 'Taille':[0,.5,.14], 'Jambes':[.1,.3,.1], 'Pieds':[-.1,.05,.12],
  'Anneau 1':[.29,.41,.06], 'Anneau 2':[-.29,.41,.06], 'Bijou 1':[-.05,.6,.15], 'Bijou 2':[.05,.56,.15],
  'Main droite':[-.52,.44,.12], 'Main gauche':[.45,.44,.12], 'Distance':[.2,.5,.1],
};

const ARMORY_CSS = `
.bma{position:relative;display:grid;grid-template-columns:240px 1fr 240px;gap:14px;align-items:center}
.bma-list{list-style:none;display:flex;flex-direction:column;gap:6px;position:relative;z-index:2;margin:0;padding:0}
.bma-slot{position:relative;display:grid;grid-template-columns:34px 1fr;gap:10px;align-items:center;padding:8px 10px;background:var(--surface);border:1px solid var(--line);border-radius:var(--r-sm);cursor:pointer;transition:border-color .2s,background .2s,transform .3s var(--ease-out)}
.bma-list.r .bma-slot{grid-template-columns:1fr 34px;text-align:right}.bma-list.r .bma-slot .bma-ico{order:2}
.bma-ico{width:34px;height:34px;border-radius:6px;overflow:hidden;background:var(--bg-deep);box-shadow:0 0 0 1px var(--q,var(--line-strong));position:relative}
.bma-ico img{width:100%;height:100%;object-fit:cover;display:block}
.bma-ico:empty::after{content:"";position:absolute;inset:9px;border:1px dashed var(--line-strong);border-radius:3px}
.bma-slot .sl{display:flex;justify-content:space-between;gap:6px}.bma-list.r .bma-slot .sl{flex-direction:row-reverse}
.bma-slot h4{font-family:var(--font-body);font-weight:500;font-size:14px;line-height:1.2;color:var(--q,var(--text));margin:2px 0 0}
.bma-slot .en{font-size:11px;color:#2de6c4;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.bma-slot .en::before{content:"✦ "}
.bma-slot .set{color:var(--gold)}
.bma-slot:hover,.bma-slot.on{border-color:rgba(var(--cc-rgb),.7);background:var(--surface-2)}
.bma-list.l .bma-slot.on{transform:translateX(6px);box-shadow:inset 3px 0 0 var(--cc-hi)}
.bma-list.r .bma-slot.on{transform:translateX(-6px);box-shadow:inset -3px 0 0 var(--cc-hi)}
.bma.show-set .bma-slot.is-set{border-color:rgba(var(--gold-rgb),.7);box-shadow:0 0 18px -6px rgba(var(--gold-rgb),.8)}
.bma-stage{position:relative;height:660px;border-radius:var(--r-md);overflow:hidden;background:radial-gradient(60% 55% at 50% 58%,rgba(var(--cc-rgb),.16),transparent 70%)}
.bma-stage>canvas,.bma-real canvas{position:absolute;inset:0;width:100%!important;height:100%!important;display:block;cursor:grab;touch-action:pan-y}
.bma-real{position:absolute;inset:0;z-index:1}
.bma-stage.scan-in .bma-real{animation:bmaReveal 2.4s var(--ease-out) both}
.bma-stage.scan-in::after{content:"";position:absolute;left:0;right:0;height:2px;z-index:2;background:var(--cc-hi);box-shadow:0 0 18px 4px rgba(var(--cc-rgb),.7);animation:bmaScan 2.4s var(--ease-out) both;pointer-events:none}
@keyframes bmaReveal{from{clip-path:inset(100% 0 0 0)}to{clip-path:inset(0)}}
@keyframes bmaScan{from{bottom:0;opacity:1}90%{opacity:1}to{bottom:100%;opacity:0}}
.bma-hud{position:absolute;top:14px;left:16px;z-index:3;pointer-events:none;line-height:1.9}
.bma-badge{position:absolute;right:14px;top:14px;z-index:3;padding:5px 8px;border:1px solid var(--line-strong);border-radius:var(--r-sm);background:rgba(10,7,25,.6)}
.bma-stage.is-real .bma-badge{color:var(--gold);border-color:rgba(var(--gold-rgb),.5)}
.bma-ctrl{position:absolute;left:50%;bottom:16px;transform:translateX(-50%);z-index:3;display:flex;gap:6px}
.bma-ctrl button{all:unset;cursor:pointer;font-family:var(--font-mono);font-size:10.5px;letter-spacing:.1em;text-transform:uppercase;padding:8px 11px;border:1px solid var(--line-strong);border-radius:var(--r-sm);background:rgba(10,7,25,.6);backdrop-filter:blur(6px);color:var(--text-2);white-space:nowrap}
.bma-ctrl button[aria-pressed=true]{color:var(--gold);border-color:rgba(var(--gold-rgb),.6)}
.bma-ctrl button:focus-visible{outline:1px solid var(--cc-hi)}
.bma-tip{position:absolute;z-index:4;pointer-events:none;left:50%;top:64px;transform:translateX(-50%);width:min(300px,calc(100% - 24px));text-align:center;padding:10px 12px;background:rgba(10,7,25,.9);backdrop-filter:blur(6px);border:1px solid rgba(var(--cc-rgb),.55);border-radius:var(--r-sm);opacity:0;transition:opacity .2s}
.bma-tip.show{opacity:1}
.bma-tip h5{font-family:var(--font-display);font-weight:400;font-size:17px;line-height:1.15;color:var(--q,var(--text));margin:4px 0 6px}
.bma-tip p{font-size:12.5px;color:var(--text-2);margin:0}.bma-tip .en{font-size:12px;color:#2de6c4;margin-top:6px}.bma-tip .en::before{content:"✦ "}
.bma-nogl{position:absolute;inset:0;display:none;place-items:center;color:var(--text-3);text-align:center;padding:20px}
.bma-leader{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;overflow:visible;z-index:3}
.bma-leader path{fill:none;stroke:var(--cc-hi);stroke-width:1.2;stroke-dasharray:5 4;animation:bmaDash .9s linear infinite;filter:drop-shadow(0 0 4px var(--cc-hi))}
.bma-leader .dot{fill:var(--cc-hi)}.bma-leader .pulse{fill:none;stroke:var(--cc-hi);animation:bmaPulse 1.4s var(--ease-out) infinite;transform-box:fill-box;transform-origin:center}
@keyframes bmaDash{to{stroke-dashoffset:-18}}@keyframes bmaPulse{from{transform:scale(.4);opacity:1}to{transform:scale(2.4);opacity:0}}
@media (max-width:1180px){.bma{grid-template-columns:1fr 1fr}.bma-stage{grid-column:1/-1;order:-1;height:520px}.bma-leader{display:none}.bma-list.r .bma-slot{grid-template-columns:34px 1fr;text-align:left}.bma-list.r .bma-slot .bma-ico{order:0}.bma-list.r .bma-slot .sl{flex-direction:row}.bma-slot.on{transform:none!important}}
@media (max-width:560px){.bma{grid-template-columns:1fr}.bma-stage{height:440px}.bma-tip{display:none}}
@media (prefers-reduced-motion:reduce){.bma-stage.scan-in .bma-real,.bma-stage.scan-in::after,.bma-leader path,.bma-leader .pulse{animation:none}}
`;

function armory(root, cfg){
  const L = cfg.t || {};
  injectCSS('bma-css', ARMORY_CSS);
  const items = cfg.items.map(it => ({ ...it }));
  const bySlot = Object.fromEntries(items.map(it => [it.slot, it]));
  const setName = cfg.setName || L.set || 'Ensemble';
  const nSet = items.filter(i => i.set).length;
  root.classList.add('bma');
  root.innerHTML = `
    <ul class="bma-list l"></ul>
    <div class="bma-stage">
      <canvas aria-label="${esc(L.aria)}"></canvas>
      <div class="bma-hud mono"><span style="color:var(--cc-hi)">${esc(L.drag)}</span><br><span class="bma-status">…</span></div>
      <div class="bma-badge mono"></div>
      <div class="bma-ctrl">${nSet ? `<button type="button" class="b-set" aria-pressed="false">${esc(setName)}</button>` : ''}<button type="button" class="b-auto" aria-pressed="true">${esc(L.tour)}</button></div>
      <div class="bma-tip" aria-live="polite"></div>
      <div class="bma-nogl">${esc(L.nogl)}</div>
    </div>
    <ul class="bma-list r"></ul>
    <svg class="bma-leader" aria-hidden="true"><path/><circle class="pulse" r="0"/><circle class="dot" r="0"/></svg>`;
  const $ = s => root.querySelector(s);
  const stage = $('.bma-stage'), canvas = $('.bma-stage>canvas'), tip = $('.bma-tip');
  const card = it => `<li class="bma-slot${it.set?' is-set':''}" data-slot="${esc(it.slot)}" tabindex="0" style="${it.quality!=null?`--q:${QUALITY[it.quality]}`:''}">
      <span class="bma-ico">${it.icon?`<img src="${ICON(it.icon)}" alt="" loading="lazy" onerror="this.remove()">`:''}</span>
      <div><div class="sl"><span class="mono">${esc(it.label||it.slot)}</span>${it.set?`<span class="mono set">${esc(L.set)}</span>`:''}</div><h4>${esc(it.name)}</h4>${it.enchant?`<div class="en">${esc(it.enchant)}</div>`:''}</div></li>`;
  const order = s => items.filter(i => s.includes(i.slot)).sort((a, b) => s.indexOf(a.slot) - s.indexOf(b.slot));
  $('.bma-list.l').innerHTML = order(LEFT).map(card).join('');
  $('.bma-list.r').innerHTML = order(RIGHT).map(card).join('');
  const cards = [...root.querySelectorAll('.bma-slot')];
  const status = t => $('.bma-status').textContent = t;
  status(`${items.length} ${L.pieces}`);

  // état partagé par les deux moteurs
  const S = { active:null, pinned:false, lastUser:-1e9, tour:0, next:0, setMode:false,
    auto(){ return $('.b-auto').getAttribute('aria-pressed') === 'true'; } };
  function setActive(slot, user){
    S.active = slot; if(user) S.lastUser = performance.now();
    cards.forEach(c => c.classList.toggle('on', c.dataset.slot === slot));
    if(!slot){ tip.classList.remove('show'); return; }
    const it = bySlot[slot];
    tip.style.setProperty('--q', it.quality != null ? QUALITY[it.quality] : 'var(--text)');
    tip.innerHTML = `<span class="mono">${esc(it.label||it.slot)}${it.set?` · <span style="color:var(--gold)">${esc(setName)}</span>`:''}</span><h5>${esc(it.name)}</h5><p>${esc(it.source||'')}</p>${it.enchant?`<div class="en">${esc(it.enchant)}</div>`:''}`;
    tip.classList.add('show');
  }
  cards.forEach(c => {
    c.addEventListener('pointerenter', () => { if(!S.pinned) setActive(c.dataset.slot, true); });
    c.addEventListener('focus', () => setActive(c.dataset.slot, true));
    c.addEventListener('click', () => { S.pinned = !(S.pinned && S.active === c.dataset.slot); setActive(c.dataset.slot, true); });
  });
  const bSet = $('.b-set'), bAuto = $('.b-auto');
  if(bSet) bSet.addEventListener('click', () => { S.setMode = !S.setMode; bSet.setAttribute('aria-pressed', S.setMode); root.classList.toggle('show-set', S.setMode); });
  bAuto.addEventListener('click', () => { const on = !S.auto(); bAuto.setAttribute('aria-pressed', on); if(on){ S.pinned = false; S.lastUser = -1e9; } });
  function tourStep(now){
    if(S.auto() && !S.pinned && S.next && now > S.next && now - S.lastUser > 5000){ setActive(items[S.tour++ % items.length].slot, false); S.next = now + 2400; }
  }
  // ligne de rappel : fiche → point projeté (px, py dans le repère du bloc)
  const [lpath, lpulse, ldot] = [$('.bma-leader path'), $('.bma-leader .pulse'), $('.bma-leader .dot')];
  function leader(px, py){
    const c = cards.find(k => k.dataset.slot === S.active); if(!c){ lpath.setAttribute('d', ''); return; }
    const ar = root.getBoundingClientRect(), kr = c.getBoundingClientRect(), left = !!c.closest('.l');
    const cx = (left ? kr.right : kr.left) - ar.left, cy = kr.top - ar.top + kr.height/2, mx = cx + (left ? 26 : -26);
    if(getComputedStyle($('.bma-leader')).display !== 'none') lpath.setAttribute('d', `M${cx} ${cy} H${mx} L${px} ${py}`);
    for(const el of [ldot, lpulse]){ el.setAttribute('cx', px); el.setAttribute('cy', py); }
    ldot.setAttribute('r', 3.2); lpulse.setAttribute('r', 7);
  }
  let started = false;
  new IntersectionObserver(([e], o) => { if(e.isIntersecting && !started){ started = true; o.disconnect(); start(); } }, { threshold:.2 }).observe(stage);

  async function start(){
    try { await realMode(); }
    catch(e){ console.warn('[BMArmory]', e); $('.bma-nogl').style.display = 'grid'; canvas.remove(); status(''); }
  }

  /* ---------- modèle du jeu (visualiseur du site + catalogue) ---------- */
  async function realMode(){
    if(!window.TM){
      if(!window.THREE || !window.THREE.REVISION) await loadScript(SITE + '/assets/js/three.min.js');
      const V = cfg.v || {}, js = n => SITE + '/assets/js/' + n + '.js' + (V[n] ? '?v=' + V[n] : '');     // scripts are cached for a year by exact URL
      await loadScript(js('wow-transmog-m2'));
      await loadScript(js('wow-transmog-viewer'));
    }
    // apparence, icône et qualité depuis le catalogue (par identifiant d'objet)
    const cat = await fetch(SITE + '/assets/transmog/catalog.json', { cache:'no-cache' }).then(r => r.json());
    const col = n => cat.cols.indexOf(n), byId = new Map(cat.items.map(r => [r[col('id')], r]));
    const equips = [], weapons = [];
    for(const it of items){
      const row = it.itemId && byId.get(it.itemId); if(!row){ if(it.itemId && (ARMOR_INV[it.slot] || WEAPON_KEY[it.slot])) console.info('[BMArmory] no 3D appearance:', it.itemId, it.name); continue; }
      if(it.quality == null) it.quality = row[col('quality')];
      if(!it.icon && row[col('icon')]) it.icon = row[col('icon')];
      const disp = it.displayId || row[col('display_id')], inv = row[col('inventory_type')];
      if(ARMOR_INV[it.slot]) equips.push([it.slot === 'Torse' && inv === 20 ? 20 : ARMOR_INV[it.slot], disp]);   // 20 = robe: its appearance is in another pack than the chest pieces (5)
      else if(WEAPON_KEY[it.slot] && disp) weapons.push([WEAPON_KEY[it.slot], inv, disp]);
    }
    cards.forEach(c => { const it = bySlot[c.dataset.slot]; if(it.quality != null) c.style.setProperty('--q', QUALITY[it.quality]);
      const ico = c.querySelector('.bma-ico'); if(it.icon && !ico.querySelector('img')) ico.innerHTML = `<img src="${ICON(it.icon)}" alt="" loading="lazy">`; });
    const T = window.THREE;
    const box = document.createElement('div'); box.className = 'bma-real'; stage.insertBefore(box, stage.firstChild);
    const v = new TM.Viewer(box, SITE + '/assets/transmog/'); v.noWheel = true;      // the wheel scrolls the page: it used to zoom into the model on the way down
    const race = RACES[cfg.race] || RACES.human;
    const ch = await v.setCharacter(race[cfg.sex ? 1 : 0]);
    await ch.setEquips(equips); if(weapons.length) await ch.setWeapons(weapons);
    const H = v.target.y * 2 || 1.5;
    v.dist *= 1.75; v.target.y *= 1.15;       // cadrage pour un format vertical
    canvas.style.display = 'none'; stage.classList.add('is-real', 'scan-in');
    $('.bma-badge').textContent = L.model;
    box.addEventListener('pointerdown', () => S.lastUser = performance.now());
    S.next = performance.now() + 2600;
    const anchors = { ...REAL_ANCHORS, ...(cfg.anchors || {}) }, p = new T.Vector3();
    (function loop(){
      requestAnimationFrame(loop);
      const now = performance.now();
      if(S.auto() && !reduce && now - S.lastUser > 5000) v.yaw += .004;
      tourStep(now);
      if(!S.active) return;
      const a = anchors[S.active] || [0, .6, 0];
      p.set(a[0]*H, a[1]*H, a[2]*H); (ch.group || v.scene).localToWorld(p); p.project(v.cam);
      const br = box.getBoundingClientRect(), ar = root.getBoundingClientRect();
      leader(br.left - ar.left + (p.x+1)/2*br.width, br.top - ar.top + (1-p.y)/2*br.height);
    })();
  }
}

window.BMArmory = { mount: (el, cfg) => armory(typeof el === 'string' ? document.querySelector(el) : el, cfg) };
})();
