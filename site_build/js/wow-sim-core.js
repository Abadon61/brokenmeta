/* What "Mon personnage" (js/wow-character.js) and the DPS simulator (js/wow-simulator.js) share (2026-12-18): the Battle.net <-> WoWSims tables, reading
   a character's gear and talents, and the WoWSims engine run in as many workers as the machine allows. Set bmSim.cfg before Engine.start(). */
window.bmSim = (function () {
  'use strict';
  const CLS = { 1: 'warrior', 2: 'paladin', 3: 'hunter', 4: 'rogue', 5: 'priest', 7: 'shaman', 8: 'mage', 9: 'warlock', 11: 'druid' };
  const RACE = { 1: 'Human', 2: 'Orc', 3: 'Dwarf', 4: 'NightElf', 5: 'Undead', 6: 'Tauren', 7: 'Gnome', 8: 'Troll', 95: 'HighOrderSkyborne', 96: 'WindshaperSkyborne' };
  const PROF = { 164: 'Blacksmithing', 165: 'Leatherworking', 171: 'Alchemy', 182: 'Herbalism', 186: 'Mining', 197: 'Tailoring', 202: 'Engineering', 333: 'Enchanting', 393: 'Skinning' };
  const IDX = { HEAD: 0, NECK: 1, SHOULDER: 2, BACK: 3, CHEST: 4, WRIST: 5, HANDS: 6, WAIST: 7, LEGS: 8, FEET: 9, FINGER_1: 10, FINGER_2: 11, TRINKET_1: 12, TRINKET_2: 13, MAIN_HAND: 14, OFF_HAND: 15, RANGED: 16 };
  const QN = { POOR: 0, COMMON: 1, UNCOMMON: 2, RARE: 3, EPIC: 4, LEGENDARY: 5 };
  const TYPE = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 11, 12, 12, 13, 13, 14];             // slot -> WoWSims item type
  const BLANK = ['inv_helmet_01', 'inv_jewelry_necklace_01', 'inv_shoulder_01', 'inv_misc_cape_02', 'inv_chest_cloth_01', 'inv_bracer_02', 'inv_gauntlets_04', 'inv_belt_01', 'inv_pants_01', 'inv_boots_01', 'inv_jewelry_ring_01', 'inv_jewelry_ring_01', 'inv_jewelry_talisman_01', 'inv_jewelry_talisman_01', 'inv_sword_04', 'inv_shield_04', 'inv_weapon_bow_01'];   // items whose icon is not in the database

  const cfg = { base: '', v: '', worker: '' };
  const Engine = {
    pool: null, gen: 0, starting: null,
    start() { return this.starting = this.starting || this.load().catch((e) => { this.starting = null; throw e; }); },
    async load() {
      const r = await fetch(cfg.base + 'lib.wasm.gz?v=' + cfg.v); if (!r.ok) throw new Error('lib.wasm ' + r.status);
      const buf = await r.arrayBuffer(), h = new Uint8Array(buf, 0, 2);                 // a host may already serve it with Content-Encoding: gzip
      const raw = h[0] === 0x1f && h[1] === 0x8b ? await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() : buf;
      const module = await WebAssembly.compile(raw), small = matchMedia('(pointer: coarse)').matches || (navigator.deviceMemory || 8) < 8;
      const n = Math.max(1, Math.min(small ? 3 : 10, (navigator.hardwareConcurrency || 4) - 1));
      this.pool = Array.from({ length: n }, () => { const w = new Worker(cfg.worker); w.postMessage({ init: true, module, execUrl: new URL(cfg.base + 'wasm_exec.js?v=' + cfg.v, location.href).href }); return w; });
    },
    one(w, m) { return new Promise((ok, ko) => { const id = ++this.gen, f = (e) => { if (e.data.id !== id) return; w.removeEventListener('message', f); e.data.error ? ko(new Error(e.data.error)) : ok(JSON.parse(e.data.out)); }; w.addEventListener('message', f); w.postMessage(Object.assign({ id }, m)); }); },
    // runs the jobs over the pool, in order; stops taking new ones as soon as alive() is false
    async all(jobs, alive, each) {
      let i = 0;
      await Promise.all(this.pool.map(async (w) => { while (i < jobs.length && alive()) { const j = jobs[i++]; const r = await this.one(w, { req: j.req }); if (!r.raidMetrics) { if (j.must) throw new Error(JSON.stringify(r.error || r).slice(0, 200)); j.dps = null; } else { j.dps = r.raidMetrics.dps.avg; j.sd = r.raidMetrics.dps.stdev; if (j.keep) j.res = r; } if (alive()) each(j); } }));
    }
  };

  // the items Blizzard gives, on the 17 slots; items: assets/data/wow-char/items.json
  function readGear(list, items) {
    const gear = Array(17).fill(null);
    for (const it of list) { const i = IDX[it.slot]; if (i == null) continue; const m = items.i[it.id] || ['', 0, 0]; gear[i] = Object.assign({}, it, { icon: m[0] || BLANK[i], lv: it.ilvl || m[1], fl: m[2], known: !!items.i[it.id], qn: QN[it.q] == null ? 1 : QN[it.q], sfx: (it.bonus || []).find((b) => items.sfx.includes(b)) || 0 }); }
    return gear;
  }
  // a faction only sees what it can get, and its own vendors; side: 1 Alliance, 2 Horde
  function sideOnly(data, side, n) {
    for (const s of Object.values(data.specs)) for (const k in s.bis) s.bis[k] = s.bis[k].filter((r) => !r[7] || r[7] === side).map((r) => Array.isArray(r[4]) ? Object.assign(r.slice(), { 4: r[4][side - 1] }) : r).slice(0, n);
  }
  const split = (trees, s) => trees.map((t, i) => t.cells.map((_, k) => +((s.split('-')[i] || '')[k] || 0)));
  const join = (r) => r.map((t) => t.join('').replace(/0+$/, '')).join('-').replace(/-+$/, '');
  // a spec group of the character as ranks per tree
  function ranks(trees, group) { const m = new Map(((group && group.talents) || []).map((t) => [String(t[0]).toLowerCase(), t[1]])); return trees.map((t) => t.cells.map((c) => m.get(c[0]) || 0)); }
  const apart = (a, b) => { const y = b.flat(); return a.flat().reduce((n, v, i) => n + Math.abs(v - y[i]), 0); };
  return { CLS, RACE, PROF, IDX, QN, TYPE, BLANK, cfg, Engine, readGear, sideOnly, split, join, ranks, apart };
})();
