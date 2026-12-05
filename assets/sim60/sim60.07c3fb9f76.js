(function (root) {
'use strict';
// ---- rng.js ----
// Small, fast, seedable PRNG (sfc32). Same seed -> same fight, which makes stat-weight and gear
// comparisons use common random numbers (far less noise than independent runs).
function makeRng(seed) {
  let a = 0x9e3779b9 | 0, b = 0x243f6a88 | 0, c = 0xb7e15162 | 0, d = seed | 0;
  function next() {
    a |= 0; b |= 0; c |= 0; d |= 0;
    const t = (((a + b) | 0) + d) | 0;
    d = (d + 1) | 0;
    a = b ^ (b >>> 9);
    b = (c + (c << 3)) | 0;
    c = (c << 21) | (c >>> 11);
    c = (c + t) | 0;
    return (t >>> 0) / 4294967296;
  }
  for (let i = 0; i < 12; i++) next();
  return next;
}

// ---- constants.js ----
// Mechanics constants for a level-60 character against a level-63 raid boss.
// WoW: Forever is Classic-derived (confirmed on every mechanic checked so far: Rage formula, 1.12
// attack table, +hit/+crit as ratings like TBC). Each value below says where it comes from;
// "ASSUMED" = Classic 1.12 value kept until a Forever source exists (flagged on the public page).

const PLAYER_LEVEL = 60;
const BOSS_LEVEL = 63;
const BOSS_DEFENSE = BOSS_LEVEL * 5;          // 315
const BASE_WEAPON_SKILL = PLAYER_LEVEL * 5;   // 300

// Rating conversions at level 60 (Forever items carry critstrkrtng/hitrtng/hastertng/defrtng;
// 14 crit rating = 1% and 10 hit rating = 1% match the beta's own level-20..60 items, e.g. "Quick
// Strike Ring: +14 crit rating", "Blackstone Ring: +10 hit rating"). Haste rating: ASSUMED 10 per 1%.
const RATING_PER_PCT = { crit: 14, hit: 10, haste: 10, defense: 4 };

// Rage conversion value c(level) (community-derived formula, lands on the known 230.6 at level 60).
function rageConversion(level) {
  return 0.0091107836 * level * level + 3.225598133 * level + 4.2652911;
}
const RAGE_CAP = 100;
const HIT_FACTOR = { mh: { normal: 3.5, crit: 7.0 }, oh: { normal: 1.75, crit: 3.5 } };

// Crit damage: Classic melee/ranged 200%, spells 150% (Wowhead "Stats and Attributes", Classic).
const CRIT_MULT_PHYSICAL = 2.0;
const CRIT_MULT_SPELL = 1.5;

// Armor mitigation: DR = armor / (armor + 400 + 85 * attackerLevel), 75% cap (Classic).
function armorDR(armor, attackerLevel = PLAYER_LEVEL) {
  const dr = armor / (armor + 400 + 85 * attackerLevel);
  return Math.max(0, Math.min(0.75, dr));
}

// Melee attack table vs a boss, Classic 1.12 (the formulas the previous level-60 engine of this
// site already used and sourced): with D = defense - weaponSkill (15 at skill 300 vs a lvl-63 boss):
//   miss  = 5% + D*0.1%   if D <= 10,  else 7% + (D-10)*0.4%      -> 9% at D = 15
//   dodge = 5% + D*0.1%                                           -> 6.5%
//   glance chance = 10% + D*2%                                    -> 40% (white swings only)
//   glance damage multiplier ~ U(low, high), low = min(0.91, 1.3-0.05D), high = min(0.99, 1.2-0.03D)
//   crit suppression = 0.2% * D + 1.8%  (ASSUMED Classic: 4.8% at D = 15)
// Dual-wield adds a flat 19% miss to WHITE swings only (specials are unaffected).
function meleeTable(weaponSkill, targetDefense = BOSS_DEFENSE) {
  const D = Math.max(0, targetDefense - weaponSkill);
  const miss = D <= 10 ? 0.05 + D * 0.001 : 0.05 + D * 0.002;   // WoWSims Forever target.go (8 % at D = 15; was 9 %)
  const dodge = 0.05 + D * 0.001;
  const glance = Math.max(0, 0.10 + D * 0.02);
  const low = Math.max(0.01, Math.min(0.91, 1.3 - 0.05 * D));
  const high = Math.max(low, Math.min(0.99, 1.2 - 0.03 * D));
  const critSuppression = D > 0 ? 0.002 * D : 0;   // WoWSims Forever target.go (3.0 % at D = 15; was 4.8 %)
  // Forever (core/spell_result.go physicalCritSuppression): the hand's skill part above, plus the crit beyond base + Agility crit (gear rating, buffs, talents, racials)
  // up to 1.8 %, against a target 3 or more levels higher
  const auraCritSuppression = targetDefense >= 315 ? 0.018 : 0;
  return { miss, dodge, glance, glanceLow: low, glanceHigh: high, critSuppression, auraCritSuppression };
}
const DUAL_WIELD_MISS_PENALTY = 0.19;
const OVERPOWER_WINDOW = 5.0;
const GCD = 1.5;

// Windfury Totem rank 3 (client spells 10610 / 10612, read through WoWSims Forever sim/core/buffs/drivers.go): 20 % per landed main-hand hit, 100 ms internal cooldown,
// one extra main-hand swing, +246 attack power for 2 charges or 1 s
const WINDFURY_TOTEM = { chance: 0.20, icd: 0.1, ap: 246, charges: 2, duration: 1 };

// ---- engine.js ----
// Event-driven combat engine (single target, one player). Spec-agnostic: a spec module supplies
// `setup(sim)` (auras, spells, procs) and `rotate(sim)` (priority list). Everything the engine
// models is Classic-derived and documented in constants.js.

// ---- binary min-heap of events ordered by (time, seq) ----
class Heap {
  constructor() { this.a = []; }
  get size() { return this.a.length; }
  push(e) {
    const a = this.a; let i = a.length; a.push(e);
    while (i > 0) {
      const p = (i - 1) >> 1, pe = a[p];
      if (pe.t < e.t || (pe.t === e.t && pe.s < e.s)) break;
      a[i] = pe; i = p;
    }
    a[i] = e;
  }
  pop() {
    const a = this.a, top = a[0], last = a.pop();
    if (a.length) {
      let i = 0; const n = a.length;
      for (;;) {
        let c = 2 * i + 1; if (c >= n) break;
        if (c + 1 < n && (a[c + 1].t < a[c].t || (a[c + 1].t === a[c].t && a[c + 1].s < a[c].s))) c++;
        const ce = a[c];
        if (last.t < ce.t || (last.t === ce.t && last.s < ce.s)) break;
        a[i] = ce; i = c;
      }
      a[i] = last;
    }
    return top;
  }
}

// ---- auras (buffs / debuffs) with stacks, refresh, uptime ----
class Aura {
  constructor(sim, def) {
    this.sim = sim; this.name = def.name; this.duration = def.duration; this.maxStacks = def.maxStacks || 1;
    // mods: additive keys (critBonus, hitBonus, apBonus, ...) scale per stack; multiplicative keys
    // (apMult, hasteMult, dmgMult, spellDmgMult) are raised to the stack count.
    this.mods = def.mods || null;
    this.onApply = def.onApply || null; this.onExpire = def.onExpire || null; this.onStack = def.onStack || null;
    this.stacks = 0; this.endsAt = -1; this.token = 0; this.active = false; this.since = 0; this.uptime = 0;
    this.applications = 0;
  }
  isActive() { return this.active; }
  apply(addStacks = 1, duration = this.duration) {
    const sim = this.sim, now = sim.now;
    const oldStacks = this.stacks;
    this.stacks = Math.min(this.maxStacks, (this.active ? this.stacks : 0) + addStacks);
    this.applications++;
    if (!this.active) { this.active = true; this.since = now; }
    this.endsAt = duration === Infinity ? Infinity : now + duration;
    const my = ++this.token;
    if (this.endsAt !== Infinity) sim.schedule(duration, () => { if (this.token === my) this.expire(); });
    this._applyMods(oldStacks, this.stacks);
    if (this.onApply && oldStacks === 0) this.onApply(this);
    if (this.onStack && this.stacks !== oldStacks) this.onStack(this, this.stacks);
  }
  consumeStack() {
    if (!this.active) return;
    if (this.stacks <= 1) this.expire(); else { const o = this.stacks; this.stacks--; this._applyMods(o, this.stacks); }
  }
  expire() {
    if (!this.active) return;
    const sim = this.sim, o = this.stacks;
    this.active = false; this.stacks = 0; this.token++; this.uptime += sim.now - this.since;
    this._applyMods(o, 0);
    if (this.onExpire) this.onExpire(this);
  }
  _applyMods(from, to) {
    const m = this.mods; if (!m) return;
    const sim = this.sim, hasteBefore = sim.hasteMult();
    for (const k in m) {
      if (k === 'hasteMult' || k === 'dmgMult' || k === 'spellDmgMult' || k === 'apMult') {
        const before = from > 0 ? Math.pow(m[k], from) : 1, after = to > 0 ? Math.pow(m[k], to) : 1;
        sim.mods[k] = sim.mods[k] / before * after;
      } else sim.mods[k] = (sim.mods[k] || 0) + m[k] * (to - from);
    }
    if (m.hasteMult !== undefined) sim.onHasteChange(hasteBefore);
  }
  finish() { if (this.active) { this.uptime += this.sim.now - this.since; this.since = this.sim.now; } }
}

class Sim {
  constructor(cfg) {
    this.cfg = cfg;
    this.fightLen = cfg.fightLen;
    this.log = cfg.log ? [] : null;                 // optional [time, source, kind] list of every damage event (ranking pages: the opening)
    this.rng = makeRng(cfg.seed | 0);
    this.now = 0; this.seq = 0; this.heap = new Heap();
    this.player = cfg.player;                       // {stats:{...}, weapons:[...], level, resource, dualWield}
    this.stats = Object.assign({}, cfg.player.stats);     // per-run copy: temporary buffs (item effects) adjust it
    this.level = cfg.player.level || PLAYER_LEVEL;
    this.target = cfg.target;                       // {armor, defense, executeFrac}
    this.table = meleeTable(this.stats.weaponSkill || 300, cfg.target.defense);
    this.dr = armorDR(cfg.target.armor);
    if (this.stats.expertise) this.table.dodge = Math.max(0, this.table.dodge - this.stats.expertise / 1000);      // Forever: 0.1 % dodge/parry per point of expertise (measured: 20 = 2 %)
    this.rageC = rageConversion(this.level);
    // dynamic modifiers (auras & talents write into this)
    this.mods = { critBonus: 0, meleeCritBonus: 0, hitBonus: 0, apBonus: 0, apMult: 1, hasteMult: 1, dmgMult: 1, spellDmgMult: 1, critDmgBonus: 0 };
    this.rage = 0; this.rageCap = RAGE_CAP; this.rageWasted = 0; this.rageGained = 0;
    this.gcdReadyAt = 0;
    this.dmg = Object.create(null); this.total = 0;
    this.swings = [];
    this.mhQueued = null;                           // on-next-swing ability (Heroic Strike / Cleave)
    this.overpowerUntil = -1;
    this.auras = []; this.spells = []; this.procs = [];
    this.rotateAt = Infinity; this.rotateToken = 0;
    this.spellProcs = [];
    // tanking: a per-run copy of the defensive stats, the counters the batch runner averages, a threat hook
    this.counters = Object.create(null); this.tank = cfg.player.tank ? Object.assign({}, cfg.player.tank) : null;
    this.threatMult = null; this.takenMult = 1; this.bossHooks = []; this.blockBonus = null;
    // several enemies (tank pages, 1 vs 5 targets): nT mobs, the threat kept per mob; tgt = the mob the hit being recorded lands on, swinger = the mob whose swing the boss hooks hear
    this.nT = Math.max(1, cfg.targets | 0 || 1); this.tgt = 0; this.swinger = 0; this.tThreat = new Array(this.nT).fill(0);
    this.spec = cfg.spec; this.spec.setup(this);
    if (cfg.player.windfuryTotem && cfg.player.weapons.length && !cfg.player.ranged && !this.noWindfuryTotem) this._setupWindfuryTotem();
    attachEffects(this);
  }

  // -------- scheduling --------
  schedule(delay, fn) { const e = { t: this.now + delay, s: ++this.seq, fn }; if (e.t <= this.fightLen + 1e-9) this.heap.push(e); return e; }
  poke(delay = 0) {     // ask the rotation to run (deduped; keeps the earliest request)
    const t = this.now + delay;
    if (t >= this.rotateAt - 1e-12) return;
    this.rotateAt = t; const my = ++this.rotateToken;
    this.schedule(delay, () => { if (this.rotateToken === my) { this.rotateAt = Infinity; this._rotate(); } });
  }
  _rotate() {
    const wait = this.spec.rotate(this);
    if (wait !== undefined && wait !== null && wait < Infinity) this.poke(Math.max(1e-6, wait));
  }

  addAura(def) { const a = new Aura(this, def); this.auras.push(a); return a; }
  addSpell(def) { const s = Object.assign({ readyAt: 0, casts: 0 }, def); this.spells.push(s); return s; }

  // -------- derived stats --------
  hasteMult() { return (this.stats.haste || 1) * this.mods.hasteMult; }
  ap() { return (this.stats.ap + this.mods.apBonus) * this.mods.apMult; }
  critChance(extra = 0) {
    const aura = (this.stats.critAura || 0) + this.mods.critBonus + this.mods.meleeCritBonus + extra;     // crit beyond base + Agility crit: suppressed up to table.auraCritSuppression
    const c = this.stats.crit + this.mods.critBonus + this.mods.meleeCritBonus + extra - this.table.critSuppression - (this.table.auraCritSuppression ? Math.min(Math.max(aura, 0), this.table.auraCritSuppression) : 0);     // meleeCritBonus: melee only (Elemental Devastation)
    return c < 0 ? 0 : c > 1 ? 1 : c;
  }
  hitFrac() { return this.stats.hit + this.mods.hitBonus; }
  targetHealthPct() { return Math.max(0, 1 - this.now / this.fightLen); }
  inExecute() { return this.targetHealthPct() <= (this.target.executeFrac ?? 0.2); }

  // -------- resources --------
  gainRage(n) {
    this.rageGained += n;
    const room = this.rageCap - this.rage;
    if (n > room) { this.rageWasted += n - room; n = room; }
    this.rage += n;
    this.poke(0);
  }
  spendRage(n) { this.rage -= n; if (this.rage < 0) this.rage = 0; this.lastRageSpend = n; this.lastRageSpendAt = this.now; }
  // a special attack that misses or is dodged gives back 80 % of its rage cost (Forever: client flag Discount Power On Miss)
  refundRage() { if (this.lastRageSpendAt === this.now && this.lastRageSpend > 0) { this.gainRage(0.8 * this.lastRageSpend); this.lastRageSpend = 0; } }

  // -------- damage bookkeeping --------
  entry(source) {
    let e = this.dmg[source];
    if (!e) e = this.dmg[source] = { dmg: 0, hits: 0, crits: 0, misses: 0, dodges: 0, glances: 0, casts: 0 };
    return e;
  }
  record(source, amount, kind, tick) {
    const e = this.entry(source);
    e.dmg += amount; this.total += amount;
    if (this.recordHook) this.recordHook(source, amount);
    if (this.log) this.log.push([Math.round(this.now * 10) / 10, source, kind, !!tick]);
    if (this.threatMult) { const x = amount * this.threatMult(source); this.counters.threat = (this.counters.threat || 0) + x; this.tThreat[this.tgt] += x; }
    if (kind === 'crit') { e.crits++; e.hits++; } else if (kind === 'glance') { e.glances++; e.hits++; } else e.hits++;
  }
  addC(name, v = 1) { this.counters[name] = (this.counters[name] || 0) + v; }
  threat(n) { this.counters.threat = (this.counters.threat || 0) + n; this.tThreat[this.tgt] += n; }
  // threat that is not aimed at a mob (rage gained without a hit): shared between every mob in combat (Classic rule, as healing threat)
  threatSplit(n) { this.counters.threat = (this.counters.threat || 0) + n; for (let i = 0; i < this.nT; i++) this.tThreat[i] += n / this.nT; }
  // the same hit on the first k mobs (area abilities): fn(i) runs with tgt = i
  onTargets(k, fn) { const n = Math.min(k, this.nT); for (let i = 0; i < n; i++) { this.tgt = i; fn(i); } this.tgt = 0; return n; }
  // The raid boss swings at the tank (Classic attack table of a level-63 mob against a level-60 player; ASSUMED where noted).
  _bossSwing(boss) {
    const t = this.tank, adj = (t.defense - 5 * boss.level) * 0.0004;       // each defense point above the boss skill: 0.04% on every roll
    const miss = Math.max(0, 0.05 + adj), dodge = Math.max(0, t.dodge + adj), parry = Math.max(0, t.parry + adj), block = t.shield ? Math.max(0, t.block + adj + (this.blockBonus ? this.blockBonus() : 0)) : 0;
    const crush = Math.max(0, 0.15 * (415 - t.defense) / 115), crit = Math.max(0, 0.05 - adj);         // crushing blows ASSUMED: 15% at 300 defense, none from 415
    const r = this.rng(); let out = 'hit', c = miss;
    if (r < c) out = 'miss'; else if (r < (c += dodge)) out = 'dodge'; else if (r < (c += parry)) out = 'parry'; else if (r < (c += block)) out = 'block'; else if (r < (c += crush)) out = 'crush'; else if (r < (c += crit)) out = 'crit';
    let dmg = 0;
    if (out !== 'miss' && out !== 'dodge' && out !== 'parry') {
      dmg = boss.dmg * (1 + boss.var * (2 * this.rng() - 1));
      if (out === 'crit') dmg *= 2; else if (out === 'crush') dmg *= 1.5;
      dmg *= (1 - Math.min(0.75, t.armor / (t.armor + 400 + 85 * boss.level))) * this.takenMult;
      if (out === 'block') dmg = Math.max(0, dmg - t.blockValue);
    }
    this.addC('swings'); this.addC('dmgTaken', dmg); this.addC('boss_' + out);
    for (let i = 0; i < this.bossHooks.length; i++) this.bossHooks[i](this, out, dmg);
  }
  _startBoss() {
    const boss = this.target.boss, first = boss.first === undefined ? 1.0 : boss.first;
    if (this.nT === 1) { const swing = () => { this._bossSwing(boss); this.schedule(boss.speed, swing); }; this.schedule(first, swing); return; }
    // several mobs: the same incoming damage as the boss, shared between nT mobs that swing at the same speed, their swings spread over the swing timer (ASSUMED)
    const mob = Object.assign({}, boss, { dmg: boss.dmg / this.nT });
    for (let i = 0; i < this.nT; i++) {
      const swing = () => { this.swinger = i; this._bossSwing(mob); this.swinger = 0; this.schedule(mob.speed, swing); };
      this.schedule(first + i * mob.speed / this.nT, swing);
    }
  }
  mitigate(raw, physical) { return physical ? raw * (1 - this.dr) : raw; }

  // -------- melee resolution --------
  // White swing: ONE roll against the table (miss, dodge, glance, crit, hit).
  resolveWhite(isOffHand, bonusCrit = 0) {
    const t = this.table, r = this.rng();
    // Dual-wield adds 19% to the white miss chance BEFORE +hit is subtracted (so the cap is 28%).
    let miss = t.miss - this.hitFrac();
    if (this.player.dualWield) miss += DUAL_WIELD_MISS_PENALTY - (isOffHand ? (this.mods.ohHitBonus || 0) : 0);
    if (miss < 0) miss = 0;
    if (r < miss) return 'miss';
    if (r < miss + t.dodge) return 'dodge';
    if (r < miss + t.dodge + t.glance) return 'glance';
    const crit = this.critChance(bonusCrit + (isOffHand ? (this.mods.ohCritBonus || 0) : (this.mods.mhCritBonus || 0)));      // hand-scoped crit (weapon specializations)
    if (r < miss + t.dodge + t.glance + crit) return 'crit';
    return 'hit';
  }
  // Special ("yellow") attack: roll 1 miss/dodge, roll 2 crit. Cannot glance.
  resolveYellow(bonusCrit = 0, canDodge = true) {
    const t = this.table;
    let miss = t.miss - this.hitFrac(); if (miss < 0) miss = 0;
    const r = this.rng();
    if (r < miss) return 'miss';
    if (canDodge && r < miss + t.dodge) return 'dodge';
    return this.rng() < this.critChance(bonusCrit + (this.mods.mhCritBonus || 0)) ? 'crit' : 'hit';      // specials are main-hand attacks
  }

  weaponRoll(w) { return w.min + (w.max - w.min) * this.rng(); }
  critMult(extra = 0) { return CRIT_MULT_PHYSICAL + this.mods.critDmgBonus + extra + (this.player.racialCritDmg || 0) * (CRIT_MULT_PHYSICAL - 1); }   // racialCritDmg: Tauren / Dwarf

  // A melee/ranged outcome hook: spec & procs react (Flurry, Unbridled Wrath, weapon enchants...).
  onMeleeHit(outcome, source, isOffHand, isWhite) {
    for (let i = 0; i < this.procs.length; i++) this.procs[i](this, outcome, source, isOffHand, isWhite);
  }

  // Windfury Totem (WoWSims Forever sim/core/buffs/drivers.go, client spells 10612 / 10610): every landed main-hand hit, white or yellow, rolls 20 % (100 ms internal cooldown)
  // for ONE extra main-hand swing (a copy of the auto attack, it can glance) and for +246 attack power on the next 2 landed auto attacks (1 s). The hit that procs is dealt
  // before the buff, then spends the first charge if it is an auto attack; the extra swing spends the next: a special leaves one charge for the following auto.
  _setupWindfuryTotem() {
    const W = WINDFURY_TOTEM, aura = this.addAura({ name: 'Windfury Totem attack power', duration: W.duration, mods: { apBonus: W.ap } });
    aura.charges = 0; this.wfTotemAt = -1;
    const spend = (s, isWhite) => { if (isWhite && aura.active && --aura.charges <= 0) aura.expire(); };
    this.procs.push((s, outcome, source, isOH, isWhite) => {
      if (outcome === 'miss' || outcome === 'dodge') return;
      if (!isOH && !s.inWfTotem && !/off-hand/.test(source) && s.now >= s.wfTotemAt && s.rng() < W.chance) {
        s.wfTotemAt = s.now + W.icd; aura.charges = W.charges; aura.apply(1);
        spend(s, isWhite);
        const mh = s.swings.find((x) => !x.w.offHand);
        if (mh) {
          const label = s.whiteLabel; s.whiteLabel = 'Windfury Totem'; s.inWfTotem = true; s.entry('Windfury Totem').casts++;
          s.whiteAttack(mh);
          s.inWfTotem = false; s.whiteLabel = label;
        }
        return;
      }
      spend(s, isWhite);
    });
  }

  // -------- auto attacks --------
  startAutoAttacks() {
    const ws = this.player.weapons;
    for (let i = 0; i < ws.length; i++) {
      const sw = { i, w: ws[i], next: 0, token: 0 };
      this.swings.push(sw);
      this._scheduleSwing(sw, ws[i].speed / this.hasteMult());
    }
  }
  _scheduleSwing(sw, delay) {
    sw.next = this.now + delay; const my = ++sw.token;
    this.schedule(delay, () => { if (sw.token === my) this._swing(sw); });
  }
  onHasteChange(oldMult) {
    const nm = this.hasteMult();
    if (nm === oldMult) return;
    for (const sw of this.swings) {
      if (sw.next > this.now) this._scheduleSwing(sw, (sw.next - this.now) * oldMult / nm);
    }
  }
  _swing(sw) {
    const isOH = !!sw.w.offHand;
    if (!isOH && this.mhQueued) {
      const spell = this.mhQueued; this.mhQueued = null;
      if (this.rage >= spell.cost()) spell.onSwing(this, sw); else this.whiteAttack(sw);
    } else this.whiteAttack(sw);
    this._scheduleSwing(sw, sw.w.speed / this.hasteMult());
    this.poke(0);
  }
  whiteAttack(sw) {
    const isOH = !!sw.w.offHand, w = sw.w, name = this.whiteLabel || (isOH ? 'White (off-hand)' : 'White (main hand)');
    const outcome = this.resolveWhite(isOH);
    const e = this.entry(name);
    if (outcome === 'miss') { e.misses++; this.onMeleeHit('miss', 'white', isOH, true); return; }
    if (outcome === 'dodge') { e.dodges++; this.overpowerUntil = this.now + OVERPOWER_WINDOW; this.onMeleeHit('dodge', 'white', isOH, true); return; }
    let raw = this.weaponRoll(w) + this.ap() / 14 * w.speed;
    if (isOH) raw *= 0.5 * (1 + (this.mods.ohDmgBonus || 0));   // WoWSims Forever: off-hand halved, then Dual Wield Specialization +5 % per rank multiplies (was additive: 0.75 at rank 5, now 0.625)
    let kind = 'hit';
    if (outcome === 'glance') { raw *= this.table.glanceLow + (this.table.glanceHigh - this.table.glanceLow) * this.rng(); kind = 'glance'; }
    else if (outcome === 'crit') { raw *= this.critMult(); kind = 'crit'; }
    const dmg = this.mitigate(raw * this.mods.dmgMult, true);
    this.record(name, dmg, kind);
    if (this.player.resource === 'rage') this.rageFromHit(dmg, w.speed, isOH, kind === 'crit', !!w.twoHand);
    this.onMeleeHit(kind, 'white', isOH, true);
  }
  // Classic rage formula: R = 15*d/(4c) + f*s/2, capped at 15*d/c.
  rageFromHit(dmg, speed, isOH, crit, twoHand) {
    const f = (isOH ? HIT_FACTOR.oh : HIT_FACTOR.mh)[crit ? 'crit' : 'normal'];
    const c = this.rageC;
    // WoWSims Forever (sim/core/rage.go): rage from an auto attack = 3.46 x swing speed (off-hand halved), x4.5/3.46 for a two-hander, plus 100 % of the swing's rage on a crit
    // (before 2026-10-24: damage * 7.5 / conversion)
    const sw = 3.46 * speed * (isOH ? 0.5 : 1);
    let r = sw * (twoHand ? 4.5 / 3.46 : 1) + (crit ? sw : 0);
    if (isOH && this.mods.ohRageMult) r *= this.mods.ohRageMult;
    this.gainRage(r);
  }

  // -------- spells --------
  canCast(s) {
    return this.now >= s.readyAt - 1e-9 && this.now >= this.gcdReadyAt - 1e-9 && this.rage >= s.cost();
  }
  startGcd() { this.gcdReadyAt = this.now + GCD; }

  // -------- run --------
  run() {
    this.startAutoAttacks();
    if (this.tank && this.target.boss) this._startBoss();
    if (this.spec.start) this.spec.start(this);
    this.poke(0);
    const heap = this.heap;
    while (heap.size) {
      const e = heap.pop();
      if (e.t > this.fightLen) break;
      this.now = e.t; e.fn();
    }
    this.now = this.fightLen;
    for (const a of this.auras) a.finish();
    if (this.nT > 1) for (let i = 0; i < this.nT; i++) this.counters['threat_t' + i] = this.tThreat[i];
    return this;
  }
}

// ---- run.js ----
// Batch runner: many fights with seeds base+i (common random numbers across configs).
// Split in two so Web Workers can each run a slice and the main thread merges the raw sums.

function runBatchRaw(cfg, iterations, seedBase = 1) {
  const acc = { n: 0, sum: 0, sumSq: 0, by: Object.create(null), up: Object.create(null), cnt: Object.create(null), app: Object.create(null), rageWasted: 0, rageGained: 0 };
  for (let i = 0; i < iterations; i++) {
    const sim = new Sim(Object.assign({}, cfg, { seed: seedBase + i, spec: cfg.kitFactory() }));
    sim.run();
    const dps = sim.total / cfg.fightLen;
    acc.n++; acc.sum += dps; acc.sumSq += dps * dps;
    for (const k in sim.dmg) {
      const e = sim.dmg[k], t = acc.by[k] || (acc.by[k] = { dmg: 0, hits: 0, crits: 0, misses: 0, dodges: 0, glances: 0, casts: 0 });
      t.dmg += e.dmg; t.hits += e.hits; t.crits += e.crits; t.misses += e.misses; t.dodges += e.dodges; t.glances += e.glances; t.casts += e.casts;
    }
    for (const a of sim.auras) acc.up[a.name] = (acc.up[a.name] || 0) + a.uptime / cfg.fightLen;
    for (const a of sim.auras) acc.app[a.name] = (acc.app[a.name] || 0) + a.applications;
    for (const k in sim.counters) acc.cnt[k] = (acc.cnt[k] || 0) + sim.counters[k];
    acc.rageWasted += sim.rageWasted; acc.rageGained += sim.rageGained;
  }
  return acc;
}

function mergeRaw(parts) {
  const out = { n: 0, sum: 0, sumSq: 0, by: Object.create(null), up: Object.create(null), cnt: Object.create(null), app: Object.create(null), rageWasted: 0, rageGained: 0 };
  for (const p of parts) {
    out.n += p.n; out.sum += p.sum; out.sumSq += p.sumSq; out.rageWasted += p.rageWasted; out.rageGained += p.rageGained;
    for (const k in p.by) { const t = out.by[k] || (out.by[k] = { dmg: 0, hits: 0, crits: 0, misses: 0, dodges: 0, glances: 0, casts: 0 }); for (const f in p.by[k]) t[f] += p.by[k][f]; }
    for (const k in p.up) out.up[k] = (out.up[k] || 0) + p.up[k];
    for (const k in p.app || {}) out.app[k] = (out.app[k] || 0) + p.app[k];
    for (const k in p.cnt || {}) out.cnt[k] = (out.cnt[k] || 0) + p.cnt[k];
  }
  return out;
}

function finalize(raw, fightLen) {
  const n = raw.n, mean = raw.sum / n, variance = Math.max(0, raw.sumSq / n - mean * mean);
  const stdev = Math.sqrt(variance), sem = stdev / Math.sqrt(n);
  const breakdown = {};
  for (const k in raw.by) { const t = raw.by[k]; breakdown[k] = { dps: t.dmg / n / fightLen, hits: t.hits / n, crits: t.crits / n, misses: t.misses / n, dodges: t.dodges / n, glances: t.glances / n, casts: t.casts / n }; }
  const uptimes = {}; for (const k in raw.up) uptimes[k] = raw.up[k] / n;
  const applications = {}; for (const k in raw.app || {}) applications[k] = raw.app[k] / n;
  const counters = {}; for (const k in raw.cnt || {}) counters[k] = raw.cnt[k] / n;
  return { mean, stdev, sem, iterations: n, breakdown, uptimes, applications, counters, rageWastedPerFight: raw.rageWasted / n, rageGainedPerFight: raw.rageGained / n };
}

function runBatch(cfg, iterations, seedBase = 1) {
  return finalize(runBatchRaw(cfg, iterations, seedBase), cfg.fightLen);
}

// ---- presets.js ----
// Raid buffs, consumables and boss debuffs. Values are Classic 1.12 numbers (ASSUMED: WoW: Forever
// is Classic-derived and its level-60 tooltips are not available yet); the public page flags this.
// Each entry adds to the character through these keys (all optional):
//   str/agi/sta/int/spi  flat primary stats (before multipliers)
//   statMult             multiplies every primary stat (Blessing of Kings: 1.10)
//   ap                   flat attack power         apMult   multiplies final AP
//   crit                 flat crit chance (0.03 = 3%)   hit  flat hit chance
//   haste                haste multiplier (1.0x)        dmgMult  damage multiplier
const BUFFS = {
  // ---- ally buffs of the 20-player raid: every class brings the ones it can cast (values from the Forever client tables, level 60 ranks) ----
  // Warrior
  battle_shout: { name: 'Battle Shout (Warrior)', ap: 139 },
  // Paladin
  blessing_of_might: { name: 'Greater Blessing of Might (Paladin)', ap: 133 },
  blessing_of_kings: { name: 'Greater Blessing of Kings (Paladin)', statMult: 1.10 },
  blessing_of_wisdom: { name: 'Greater Blessing of Wisdom (Paladin)', mp5: 40 },
  // Druid
  mark_of_the_wild: { name: 'Gift of the Wild (Druid)', str: 16, agi: 16, sta: 16, int: 16, spi: 16 },
  leader_of_the_pack: { name: 'Leader of the Pack (Feral Druid)', crit: 0.03, meleeOnly: true },
  moonkin_aura: { name: 'Moonkin Aura (Balance Druid)', spCrit: 0.03 },
  // Shaman totems
  strength_of_earth: { name: 'Strength of Earth Totem (Shaman)', str: 53 },
  grace_of_air: { name: 'Grace of Air Totem (Shaman)', agi: 89 },
  mana_spring_totem: { name: 'Mana Spring Totem (Shaman)', mp5: 25 },       // 10 mana per 2 s
  windfury_totem: { name: 'Windfury Totem (Shaman)', windfuryTotem: true },   // proc: 20 % per main-hand hit, one extra swing (engine.js)
  // Priest
  divine_spirit: { name: 'Prayer of Spirit (Priest)', spi: 40 },
  power_word_fortitude: { name: 'Prayer of Fortitude (Priest)', sta: 70 },
  // Mage
  arcane_intellect: { name: 'Arcane Brilliance (Mage)', int: 31 },
  // Hunter
  hunters_mark: { name: "Hunter's Mark (Hunter)", ap: 90 },      // hotfix 4 Dec 2026: 90 at max rank (Wowhead 384100)                // ranged attack power on the target (ranged Hunters only)
  trueshot_aura: { name: 'Trueshot Aura (Hunter)', ap: 90 },      // hotfix 4 Dec 2026: 90 (Wowhead 384100; we had the Classic 50)
};

// Consumables: the stat scrolls, flasks, elixirs, juju and foods that exist in the Forever client (level-60 ranks). Weapon oils are Classic numbers (ASSUMED).
const CONSUMABLES = {
  scroll_strength: { name: 'Scroll of Strength', str: 17 },
  scroll_agility: { name: 'Scroll of Agility', agi: 17 },
  scroll_intellect: { name: 'Scroll of Intellect', int: 16 },
  scroll_spirit: { name: 'Scroll of Spirit', spi: 15 },
  scroll_stamina: { name: 'Scroll of Stamina', sta: 16 },
  flask_ancient_knowledge: { name: 'Flask of Ancient Knowledge', sp: 180 },
  flask_madness: { name: 'Flask of Madness', ap: 50 },
  elixir_mongoose: { name: 'Elixir of the Mongoose', agi: 25, crit: 0.02 },
  elixir_grizzly: { name: 'Elixir of the Grizzly', str: 25, crit: 0.02 },
  elixir_honey_badger: { name: 'Elixir of the Honey Badger', agi: 30, crit: 0.02 },
  elixir_mage_lord: { name: 'Elixir of the Mage-Lord', sp: 40 },
  elixir_owl: { name: 'Elixir of the Owl', int: 25, crit: 0.02 },
  greater_arcane_elixir: { name: 'Greater Arcane Elixir', sp: 35 },
  mageblood_potion: { name: 'Mageblood Potion', mp5: 12 },
  juju_power: { name: 'Juju Power', str: 30 },
  juju_might: { name: 'Juju Might', ap: 40 },
  juju_guile: { name: 'Juju Guile', int: 30 },
  spirit_of_zanza: { name: 'Spirit of Zanza', spi: 50, sta: 50 },
  food_spell_power: { name: 'Well Fed (spell power food)', sp: 25, sta: 10 },
  food_strength: { name: 'Well Fed (strength food)', str: 25, sta: 10 },
  food_agility: { name: 'Well Fed (agility food)', agi: 25, sta: 10 },
  nightfin_soup: { name: 'Nightfin Soup', mp5: 8 },
  brilliant_wizard_oil: { name: 'Brilliant Wizard Oil', sp: 36, spCrit: 0.01, assumed: true },
  brilliant_mana_oil: { name: 'Brilliant Mana Oil', sp: 25, mp5: 12, assumed: true },
  dense_stone: { name: 'Dense Sharpening / Weight Stone', weaponDmg: 8 },                          // +8 weapon damage per weapon (client: Sharpen Blade V / Enhance Blunt Weapon V)
  elemental_sharpening_stone: { name: 'Elemental Sharpening Stone', crit: 0.02, meleeOnly: true },      // client: Critical +2%
};

// Boss debuffs: armor reductions (additive on the boss's armor, floor 0) and the ones that matter for damage.
const DEBUFFS = {
  sunder_armor_5: { name: 'Sunder Armor x5', armor: -2250 },
  faerie_fire: { name: 'Faerie Fire', armor: -505 },
  curse_of_recklessness: { name: 'Curse of Recklessness', armor: -505 },
  curse_of_elements: { name: 'Curse of the Elements', spellTaken: 1.10 },
  expose_armor: { name: 'Expose Armor (5 pts)', armor: -2250 },   // measured on WoWSims Forever (same effect as five Sunder Armor)
};

// What a 20-player raid gives one player: every ally buff its classes can cast + the consumables of that role (scrolls, flask/elixirs, juju, food).
// Not simulated: Power Infusion, Innervate, Judgements (they proc or are cooldowns, not flat stats) and the Demonic Rune's health cost.
const ALLY = ['arcane_intellect', 'blessing_of_kings', 'blessing_of_wisdom', 'blessing_of_might', 'mark_of_the_wild', 'divine_spirit', 'power_word_fortitude', 'mana_spring_totem'];
const PRESET_CASTER = {
  buffs: [...ALLY, 'moonkin_aura'],
  consumables: ['scroll_intellect', 'flask_ancient_knowledge', 'juju_guile', 'spirit_of_zanza', 'mageblood_potion', 'brilliant_wizard_oil', 'food_spell_power'],
  debuffs: ['curse_of_elements'],
};

const PRESET_HUNTER = {
  buffs: [...ALLY, 'battle_shout', 'grace_of_air', 'strength_of_earth', 'trueshot_aura', 'hunters_mark', 'leader_of_the_pack'],
  consumables: ['scroll_agility', 'elixir_mongoose', 'juju_might', 'brilliant_mana_oil', 'food_agility'],
  debuffs: ['sunder_armor_5', 'faerie_fire', 'curse_of_recklessness'],
};

const PRESET_RAID = {
  buffs: [...ALLY, 'battle_shout', 'grace_of_air', 'strength_of_earth', 'windfury_totem', 'leader_of_the_pack'],
  consumables: ['scroll_strength', 'elixir_mongoose', 'juju_power', 'juju_might', 'food_strength'],
  debuffs: ['sunder_armor_5', 'faerie_fire', 'curse_of_recklessness'],
};

// Racial weapon-skill bonuses (+5 skill with the listed weapon types, Classic).
const RACIAL_SKILL = {
  human: ['sword', 'mace', 'two-handed sword', 'two-handed mace'],
  dwarf: ['mace', 'two-handed mace', 'gun'],
  orc: ['axe', 'two-handed axe', 'fist'],
  troll: ['bow', 'thrown'],
  gnome: ['dagger', 'sword'],
  nightelf: [],
  tauren: [],
  undead: [],
};

// ---- Wowhead spell ids (tooltips and icons on the site) and the slots of the consumables ----
const SID = {
  battle_shout: 25289, blessing_of_might: 25916, blessing_of_kings: 25898, blessing_of_wisdom: 25918, mark_of_the_wild: 21850, leader_of_the_pack: 24932, moonkin_aura: 24907,
  strength_of_earth: 25361, grace_of_air: 25359, windfury_totem: 10614, mana_spring_totem: 10497, divine_spirit: 27681, power_word_fortitude: 21564, arcane_intellect: 23028, hunters_mark: 14325, trueshot_aura: 20906,
  scroll_strength: 12179, scroll_agility: 12174, scroll_intellect: 12176, scroll_spirit: 12177, scroll_stamina: 12178, flask_ancient_knowledge: 1213892, flask_madness: 1213897,
  elixir_mongoose: 17538, elixir_grizzly: 1250986, elixir_honey_badger: 1213904, elixir_mage_lord: 1213914, elixir_owl: 1250940, greater_arcane_elixir: 17539, mageblood_potion: 24363,
  juju_power: 16323, juju_might: 16329, juju_guile: 16327, spirit_of_zanza: 24382, food_spell_power: 1225780, food_strength: 1225778, food_agility: 1225779, nightfin_soup: 18194,
  brilliant_wizard_oil: 25129, brilliant_mana_oil: 25130, dense_stone: 16138, elemental_sharpening_stone: 22756,
  sunder_armor_5: 11597, faerie_fire: 9907, curse_of_recklessness: 11717, curse_of_elements: 1311680, expose_armor: 11198,
};
for (const [k, v] of Object.entries(SID)) { const e = BUFFS[k] || CONSUMABLES[k] || DEBUFFS[k]; if (e) e.sid = v; }
// A character carries at most one scroll, one elixir or flask, one food and one weapon oil (the rule given for Forever; the client tables do not encode it).
const CONSUMABLE_SLOTS = {
  scroll: ['scroll_strength', 'scroll_agility', 'scroll_intellect', 'scroll_spirit', 'scroll_stamina'],
  elixir: ['flask_ancient_knowledge', 'flask_madness', 'elixir_mongoose', 'elixir_grizzly', 'elixir_honey_badger', 'elixir_mage_lord', 'elixir_owl', 'greater_arcane_elixir'],
  food: ['food_spell_power', 'food_strength', 'food_agility', 'nightfin_soup'],
  oil: ['brilliant_wizard_oil', 'brilliant_mana_oil', 'dense_stone', 'elemental_sharpening_stone'],
};
for (const [slot, ids] of Object.entries(CONSUMABLE_SLOTS)) for (const id of ids) if (CONSUMABLES[id]) CONSUMABLES[id].slot = slot;

// ---- racials.js ----
// Racial abilities of WoW: Forever as the simulator applies them (spec.racialModel === 'forever').
// Every number is read from the beta client tables (data/wow_racials.json, build 1.60.1.70425 = the beta patch of 2026-10-16, which reworked the racials; spell ids in
// the comments): Forever replaced the Classic weapon-skill bonuses (weapon specializations) by flat critical strike chance or critical damage, and added racials such as Elune's Light.
// Racial effects that do not change damage on a single target (resistances, movement, escapes, stealth detection, gathering) are not listed.
// NOT simulated: the Gnome's +5% maximum energy / rage and the -10% resource cost of Eureka! (only its +10% damage on direct hits is), the Undead Touch of the Grave (it drains
// health: 30% / 20% chance, 25 s internal cooldown, up to 5% of the player's maximum health, so a few DPS at most), Tauren +5% health, bonuses against Beasts (Troll Beast Slaying,
// Dwarf Big Game Hunter) and Elementals (Skyborne Elemental Insight): the fight is against a single humanoid-like boss.
// critDmg = "critical strike bonus to damage increased by X%": scales the bonus part of a critical strike (physical 2.0 -> 2.0 + X, spell 1.5 -> 1.5 + X / 2), like Impale / Ice Shards.
// 2026-10-27: the values below follow Blizzard's racial tuning pass for the launch (posts of 2026-10-26 and 2026-10-27, relayed by Wowhead; data/wow_racials_announced.json), which the
// client tables above (build 1.60.1.70425) do not carry yet: Human Ruthless 1% crit (was 2%) and Spirit +10% (was 5%); Dwarf Earth Fury removed, Artisan's Precision +1% hit added; Tauren
// Endurance only +5% health (no critical damage); Orc Savage removed, Command re-added (+5% damage of Warlock and Hunter pets), Blood Fury cooldown 2 min (was 3); Troll Berserking 15 s
// (was 10); Undead Touch of the Grave internal cooldown 15 s (was 25, still not simulated); Skyborne Wind Blessed 2% haste (was 3%). Read Leyline and Skysight (regeneration, movement) are not simulated.
const FOREVER_RACIALS = {
  human: { crit: 0.01, spiritMult: 1.10 },                                                                                           // 20597 Ruthless (+1% critical strike chance, any weapon), 20598 The Human Spirit (+10% Spirit)
  orc: { petDmg: 0.05, use: { name: 'Blood Fury', cd: 120, duration: 15, apMult: 1.10, spMult: 1.10 } },                              // Command (+5% Warlock / Hunter pet damage), 20572 Blood Fury (cooldown 2 min since 2026-10-27); 20574 Savage removed
  dwarf: { hit: 0.01 },                                                                                                               // Artisan's Precision (+1% hit chance with spells and attacks); 1259719 Earth Fury removed
  nightelf: { use: { name: "Elune's Light", cd: 180, duration: 15, crit: 0.10 } },                                                    // 1259799
  tauren: {},                                                                                                                         // 20550 Endurance: +5% health only since 2026-10-27 (no more critical damage; the health is not simulated)
  gnome: { manaMult: 1.05, use: { name: 'Eureka!', cd: 120, duration: 8, dmgMult: 1.10 } },                                           // 20591 Expansive Mind (maximum mana), 1259812 Eureka! (8 s, +10% damage, -10% cost)
  troll: { use: { name: 'Berserking', cd: 180, duration: 15, haste: 1.10 } },                                                         // 20554 (spellcasting and attack speed +10% for 15 s since 2026-10-27, was 10 s)
  skyborne: { haste: 1.02 },                                                                                                          // 1259710 Wind Blessed (2% haste since 2026-10-27, was 3%)
  undead: {},
};

/** The part of a race's model that applies to this character: flat crit, critical damage, hit, haste, spirit, mana, pet damage and the on-use racial. `weaponTypes` is kept for callers that still pass it. */
function racialsFor(race, weaponTypes) {
  const r = FOREVER_RACIALS[race] || {};
  return { crit: r.crit || 0, critDmg: r.critDmg || 0, hit: r.hit || 0, haste: r.haste || 1, spiritMult: r.spiritMult || 1, manaMult: r.manaMult || 1, petDmg: r.petDmg || 0, use: r.use || null };
}

// ---- character.js ----
// Turns "base stats + gear + enchants + buffs + consumables + talents" into the player object the
// engine consumes. Also accepts a pre-computed stat block (addon export) via `totals`.

// Level-63 boss vs level-60 caster (WoWSims, sim/core/target.go and spell_resistances.go): 17% base spell miss, 2.1% spell crit suppression, average partial-resist loss
// 0.02 per level of difference x 4/3 x 3 levels / ... = 6% for a spell with a direct hit (a pure damage-over-time spell loses a tenth of it: 0.6%).
const TARGET_SPELL_MISS = 0.17, TARGET_SPELL_MITIGATION = 0.06, SPELL_CRIT_SUPPRESSION = 0;      // Forever core/spell_result.go SpellCritChance has no level suppression (was 2.1 %)

// Level-60 Human base stats per class (str/agi/sta/int/spi) and race offsets: the Classic values of WoWSims (sim/core/base_stats.go, ClassBaseStats and RaceOffsets,
// MIT licence, github.com/wowsims/classic), adopted 2026-10-16 in place of the earlier estimates (level-30 planner data pushed to level 60). Forever has not published its own
// level-60 base stats: the page lets the user override them, and the addon import replaces them with the real in-game totals. The Skyborne have no offsets (human stats).
const BASE_L60_HUMAN = {
  warrior: { str: 120, agi: 80, sta: 110, int: 30, spi: 45 },
  rogue: { str: 80, agi: 130, sta: 75, int: 35, spi: 50 },
  hunter: { str: 55, agi: 125, sta: 90, int: 65, spi: 70 },
  mage: { str: 30, agi: 35, sta: 45, int: 125, spi: 120 },
  priest: { str: 35, agi: 40, sta: 50, int: 120, spi: 125 },
  warlock: { str: 45, agi: 50, sta: 65, int: 110, spi: 115 },
  paladin: { str: 105, agi: 65, sta: 100, int: 70, spi: 75 },
  druid: { str: 65, agi: 60, sta: 70, int: 100, spi: 110 },
  shaman: { str: 85, agi: 55, sta: 95, int: 90, spi: 100 },
};
const RACE_MODS = {
  human: { str: 0, agi: 0, sta: 0, int: 0, spi: 0 },
  dwarf: { str: 2, agi: -4, sta: 3, int: -1, spi: -1 },
  nightelf: { str: -3, agi: 5, sta: -1, int: 0, spi: 0 },
  orc: { str: 3, agi: -3, sta: 2, int: -3, spi: 3 },
  tauren: { str: 5, agi: -5, sta: 2, int: -5, spi: 2 },
  undead: { str: -1, agi: -2, sta: 1, int: -2, spi: 5 },
  gnome: { str: -5, agi: 3, sta: -1, int: 3, spi: 0 },
  troll: { str: 1, agi: 2, sta: 1, int: -4, spi: 1 },
};

const PRIMARY = ['str', 'agi', 'sta', 'int', 'spi'];

// Class formulas (Classic): AP from Strength/Agility, crit from Agility.
const CLASS_RULES = {
  warrior: { apPerStr: 2, apPerAgi: 0, apBase: PLAYER_LEVEL * 3 - 20, agiPerCrit: 20, baseCrit: 0, resource: 'rage' },
  rogue: { apPerStr: 1, apPerAgi: 1, apBase: PLAYER_LEVEL * 2 - 20, agiPerCrit: 29, baseCrit: 0, resource: 'energy' },
  // Casters (Classic): spell crit from Intellect, mana from Intellect. baseMana/intPerCrit are ASSUMED Classic values.
  // Hunter: ranged attack power = 2*level - 10 + Agility, crit from Agility (1 per 53), mana from Intellect (ASSUMED Classic values)
  hunter: { ranged: true, apPerStr: 0, apPerAgi: 2, apBase: PLAYER_LEVEL * 2 - 20, agiPerCrit: 52.9, baseCrit: 0, resource: 'mana', baseMana: 1720, manaPerInt: 15 },   // WoWSims: 2 ranged attack power per Agility, base 100
  // Tanks: attack power like the DPS version, plus the defensive block (ASSUMED Classic-style values: base health 1500 + 10 per Stamina, 5% parry/block with a
  // shield, dodge from Agility, block value 40 + Strength / 20 when a shield is worn).
  warrior_protection: { tank: { parry: 0.05, block: 0.05, dodgeBase: 0.0075, agiPerDodge: 20, baseHealth: 1500, bvBase: 40 }, apPerStr: 2, apPerAgi: 0, apBase: PLAYER_LEVEL * 3 - 20, agiPerCrit: 20, baseCrit: 0, resource: 'rage' },
  paladin_protection: { tank: { parry: 0.05, block: 0.05, dodgeBase: 0.0075, agiPerDodge: 20, baseHealth: 1500, bvBase: 40 }, manaUser: true, apPerStr: 2, apPerAgi: 0, apBase: PLAYER_LEVEL * 3 - 20, agiPerCrit: 19.8, baseCrit: 0.007, resource: 'mana', baseMana: 1512, manaPerInt: 15 },
  druid_bear: { tank: { parry: 0, block: 0, dodgeBase: 0, agiPerDodge: 14.7, baseHealth: 1500, bvBase: 0 }, stick: true, apPerStr: 2, apPerAgi: 0, apBase: PLAYER_LEVEL * 3 - 20, agiPerCrit: 20, baseCrit: 0, resource: 'rage' },
  // Melee classes with mana (Paladin, Enhancement) and the cat: attack power 2 per Strength (+3 per level for the Paladin), crit from Agility 1/20
  paladin: { manaUser: true, apPerStr: 2, apPerAgi: 0, apBase: PLAYER_LEVEL * 3 - 20, agiPerCrit: 19.8, baseCrit: 0.007, resource: 'mana', baseMana: 1512, manaPerInt: 15 },
  shaman_enhancement: { manaUser: true, apPerStr: 2, apPerAgi: 0, apBase: PLAYER_LEVEL * 2 - 20, agiPerCrit: 19.7, baseCrit: 0.017, resource: 'mana', baseMana: 1520, manaPerInt: 15 },
  druid_feral: { stick: true, manaUser: true, baseMana: 1244, manaPerInt: 15, apPerStr: 2, apPerAgi: 1, apBase: PLAYER_LEVEL * 2 - 20, agiPerCrit: 20, baseCrit: 0.009, resource: 'energy' },
  // Caster values (WoWSims: ClassBaseStats mana, ClassBaseCrit spell crit, CritPerIntAtLevel)
  priest: { caster: true, intPerCrit: 59.5, baseCrit: 0.008, baseMana: 1376, manaPerInt: 15, resource: 'mana' },
  shaman: { caster: true, intPerCrit: 59.2, baseCrit: 0.023, baseMana: 1520, manaPerInt: 15, resource: 'mana' },
  druid: { caster: true, intPerCrit: 59.9, baseCrit: 0.018, baseMana: 1244, manaPerInt: 15, resource: 'mana' },
  hunter_melee: { manaUser: true, apPerStr: 1, apPerAgi: 1, apBase: PLAYER_LEVEL * 2 - 20, agiPerCrit: 52.9, baseCrit: 0, resource: 'mana', baseMana: 1720, manaPerInt: 15 },
  warlock: { caster: true, intPerCrit: 60.6, baseCrit: 0.017, baseMana: 1373, manaPerInt: 15, resource: 'mana' },
  mage: { caster: true, intPerCrit: 59.5, baseCrit: 0.002, baseMana: 1213, manaPerInt: 15, resource: 'mana' },
};

function sumGear(gear) {
  const t = { defRating: 0, dodgePct: 0, shield: false, sp: 0, mp5: 0, str: 0, agi: 0, sta: 0, int: 0, spi: 0, ap: 0, critRating: 0, hitRating: 0, hasteRating: 0, armor: 0, weaponDmg: 0, skill: 0 };
  for (const it of gear) {
    const s = it.st || {};
    for (const k of PRIMARY) t[k] += s[k] || 0;
    t.ap += s.atkpwr || 0;
    t.critRating += s.critstrkrtng || 0;
    t.hitRating += s.hitrtng || 0;
    t.hasteRating += s.hastertng || 0;
    t.armor += (s.armor || 0) + (s.armorbonus || 0);
    t.bv = (t.bv || 0) + (s.blockvalue || 0); t.exp = (t.exp || 0) + (s.exprtng || 0); t.catMin = (t.catMin || 0) + (s.catMin || 0); t.catMax = (t.catMax || 0) + (s.catMax || 0); t.defRating += s.defrtng || 0; t.dodgePct += s.dodgepct || 0;
    if (it.slot === 'shield') t.shield = true;
    t.skill += s.skill || 0;
    t.sp += (s.splpwr || 0) + (s.spldmg || 0);
    t.mp5 += s.manargn || 0;
  }
  return t;
}

/**
 * spec: { class:'warrior', race:'human', base?:{...}, gear:[item...], weapons:[{min,max,speed,offHand?,twoHand?,type?}],
 *         buffs:[ids], consumables:[ids], debuffs:[ids], flatCrit?, flatHit?, talentCrit?, talentHit?, totals? }
 */
// Sanctified (and any future) class sets: the engine's kits read player.sets = { setId: piecesWorn } to turn the 2 / 4 / 6-piece bonuses on.
function buildCharacter(spec) {
  const r = buildCharacter0(spec), sets = {};
  for (const g of spec.gear || []) if (g && g.set) sets[g.set] = (sets[g.set] || 0) + 1;
  r.player.sets = sets;
  return r;
}
function buildCharacter0(spec) {
  const cls = spec.class || 'warrior', race = spec.race || 'human';
  // The racials are the ones read from the beta client (racials.js), which replace the Classic weapon-skill bonus (Forever's weapon specializations give
  // critical strike chance instead); spec.racialModel === 'classic' brings the old Classic model back (tests, comparisons). spec.weaponTypes lists the equipped weapon types.
  const rm = spec.racialModel !== 'classic' ? racialsFor(race, spec.weaponTypes || (spec.weapons || []).map((w) => w.type)) : null;
  if (rm) spec = Object.assign({}, spec, { flatCrit: (spec.flatCrit || 0) + rm.crit, flatHit: (spec.flatHit || 0) + rm.hit, racialManaMult: rm.manaMult, racialUse: rm.use, racialCritDmg: rm.critDmg, racialPetDmg: rm.petDmg });
  const rules = CLASS_RULES[spec.variant ? cls + '_' + spec.variant : cls] || CLASS_RULES[cls];
  const base = spec.base || (() => {
    const h = BASE_L60_HUMAN[cls], m = RACE_MODS[race] || RACE_MODS.human, o = {};
    for (const k of PRIMARY) o[k] = h[k] + m[k];
    return o;
  })();
  // the stats of the weapons (Strength, Agility, crit, hit...) count like any other item; they were left out when the weapons were passed apart from the gear
  const gear = sumGear([...(spec.gear || []), ...(spec.weapons || []).filter((w) => w.st).map((w) => ({ slot: 'weapon', st: w.st }))]);
  // item effects (spec.effects = data/effects.json): passive stats now, on-use buffs and procs handed to the engine
  const fxIds = [...(spec.gear || []).map((g) => g.id), ...(spec.weapons || []).map((w) => w.itemId)].filter(Boolean);
  const weaponOf = {};
  (spec.weapons || []).forEach((w, i) => { if (w.itemId) weaponOf[w.itemId] = rules.ranged ? 'ranged' : (w.offHand || i > 0 ? 'oh' : 'mh'); });
  const fxr = spec.effects ? resolveEffects(spec.effects, fxIds, rules.caster ? {} : weaponOf, !!rules.caster) : null;
  if (fxr) {
    const p = fxr.passive;
    gear.ap += p.ap; gear.sp += p.sp; gear.mp5 += p.mp5;
    for (const k of ['str', 'agi', 'sta', 'int', 'spi']) gear[k] += p[k];
  }
  const allBuffs = [...(spec.buffs || []).map((id) => BUFFS[id]), ...(spec.consumables || []).map((id) => CONSUMABLES[id])].filter(Boolean);

  let statMult = 1, flatAp = gear.ap, buffCrit = fxr ? fxr.passive.crit : 0, buffHit = fxr ? fxr.passive.hit : 0, buffHaste = 1, apMult = 1, buffSp = 0, buffSpCrit = 0, buffMp5 = 0, buffSpHit = 0;
  const prim = {};
  for (const k of PRIMARY) prim[k] = base[k] + gear[k];
  for (const b of allBuffs) {
    for (const k of PRIMARY) if (b[k]) prim[k] += b[k];
    if (b.statMult) statMult *= b.statMult;
    if (b.ap) flatAp += b.ap;
    if (b.crit && !(rules.caster && b.meleeOnly)) buffCrit += b.crit;
    if (b.sp) buffSp += b.sp;
    if (b.spCrit) buffSpCrit += b.spCrit;
    if (b.spHit) buffSpHit += b.spHit;
    if (b.mp5) buffMp5 += b.mp5;
    if (b.hit) buffHit += b.hit;
    if (b.haste) buffHaste *= b.haste;
    if (b.apMult) apMult *= b.apMult;
  }
  for (const k of PRIMARY) prim[k] = Math.floor(prim[k] * statMult);
  if (rm) { prim.spi = Math.floor(prim.spi * rm.spiritMult); buffHaste *= rm.haste; }

  let ap, crit, hit, haste;
  if (spec.totals) {                      // pre-computed in game (addon export): trust it
    ({ ap, crit, hit } = spec.totals); haste = spec.totals.haste || 1;
  } else {
    ap = (rules.apBase + prim.str * rules.apPerStr + prim.agi * rules.apPerAgi + flatAp) * apMult;
    crit = prim.agi / rules.agiPerCrit / 100 + rules.baseCrit + gear.critRating / RATING_PER_PCT.crit / 100 + buffCrit + (spec.flatCrit || 0);
    hit = gear.hitRating / RATING_PER_PCT.hit / 100 + buffHit + (spec.flatHit || 0);
    haste = buffHaste * (1 + gear.hasteRating / RATING_PER_PCT.haste / 100);
  }

  if (rules.caster) return buildCaster(spec, rules, prim, gear, fxr, { buffCrit, buffHit, buffHaste, buffSp, buffSpCrit, buffSpHit, buffMp5 });

  const weapons = (spec.weapons || []).map((w) => Object.assign({}, w));
  for (const w of weapons) if (spec.weaponDmgBonus) { w.min += spec.weaponDmgBonus; w.max += spec.weaponDmgBonus; }
  const consDmg = allBuffs.reduce((a, b) => a + (b.weaponDmg || 0), 0);
  for (const w of weapons) { w.min += consDmg; w.max += consDmg; }

  // Weapon skill for the attack table: 300 + racial bonus for the main-hand weapon type + gear skill.
  const mh = weapons[0];
  const racial = !rm && (RACIAL_SKILL[race] || []).includes((mh && mh.type) || '') ? 5 : 0;
  const weaponSkill = BASE_WEAPON_SKILL + racial + gear.skill;

  let armor = spec.targetArmor !== undefined ? spec.targetArmor : 3731;
  // armor debuffs of one family do not stack (measured on WoWSims Forever: Sunder + Faerie Fire + Curse of Recklessness = -2250 - 505, not -3260):
  // the strongest of Sunder Armor / Expose Armor, plus the strongest of Faerie Fire / Curse of Recklessness
  { const fam = { sunder_armor_5: 'major', expose_armor: 'major', faerie_fire: 'minor', curse_of_recklessness: 'minor' }, best = {};
    for (const id of spec.debuffs || []) { const d = DEBUFFS[id]; if (!d || !d.armor) continue; const f = fam[id] || id; if (!best[f] || d.armor < best[f]) best[f] = d.armor; }
    for (const v of Object.values(best)) armor += v;
    var majorArmorDebuff = !!best.major; }
  armor = Math.max(0, armor);

  const tank = rules.tank ? {
    armor: gear.armor, health: rules.tank.baseHealth + Math.min(20, prim.sta) + 15 * Math.max(0, prim.sta - 20),      // hotfix 1 Dec 2026 (Wowhead 384039): 15 health per Stamina above 20 (10)
    defense: 300 + Math.floor(gear.defRating / RATING_PER_PCT.defense),
    dodge: rules.tank.dodgeBase + prim.agi / rules.tank.agiPerDodge / 100 + gear.dodgePct / 100, parry: rules.tank.parry, block: rules.tank.block,
    blockValue: gear.shield ? rules.tank.bvBase + prim.str / 20 + (gear.bv || 0) : 0, shield: gear.shield, stamina: prim.sta,
  } : undefined;
  const extra = rules.ranged || rules.manaUser ? { int: prim.int, spi: prim.spi, mana: (rules.baseMana + rules.manaPerInt * (prim.int - 20)) * (spec.racialManaMult || 1), mp5: gear.mp5 + buffMp5, sp: gear.sp + buffSp } : {};
  return {
    player: {
      level: PLAYER_LEVEL, resource: rules.resource, dualWield: rules.ranged || rules.stick ? false : weapons.length > 1,
      stats: { catMin: gear.catMin || 0, catMax: gear.catMax || 0, racialCrit: spec.flatCrit || 0, expertise: gear.exp || 0, ap, crit, critAura: Math.max(0, crit - prim.agi / rules.agiPerCrit / 100 - rules.baseCrit), hit, haste, weaponSkill, str: prim.str, agi: prim.agi, ...extra },
      weapons: rules.ranged || rules.stick ? [] : weapons, ranged: rules.ranged ? weapons[0] : undefined, windfuryTotem: allBuffs.some((b) => b.windfuryTotem),
      effects: effectsOf(fxr, spec), tank, racialCritDmg: spec.racialCritDmg || 0, racialPetDmg: spec.racialPetDmg || 0,
    },
    target: { majorArmorDebuff: typeof majorArmorDebuff === 'undefined' ? false : majorArmorDebuff, boss: tank ? Object.assign({ speed: 2.0, dmg: 9000, var: 0.15, level: 63 }, spec.boss || {}) : undefined, armor, defense: spec.targetDefense || BOSS_DEFENSE, executeFrac: spec.executeFrac ?? 0.2, spellMiss: TARGET_SPELL_MISS, spellMitigation: TARGET_SPELL_MITIGATION, spellCritSuppression: SPELL_CRIT_SUPPRESSION, spellTaken: 1 },
    summary: { prim, ap, crit, hit, haste, weaponSkill, armor, gearArmor: gear.armor, mana: extra.mana, mp5: extra.mp5, int: prim.int, effects: fxr ? fxr.applied : [], tank },
  };
}

// item effects plus the on-use racial of the Forever racial model (Blood Fury, Elune's Light, Berserking), as the engine's list of on-use effects
function effectsOf(fxr, spec) {
  const u = spec.racialUse ? [{ source: 'race', name: spec.racialUse.name, payload: Object.assign({ kind: 'racial' }, spec.racialUse), cd: spec.racialUse.cd, start: spec.racialUse.start }] : [];
  return fxr || u.length ? { uses: (fxr ? fxr.uses : []).concat(u), procs: fxr ? fxr.procs : [] } : undefined;
}

// Caster stat block. Spell hit is a separate table from melee hit (Classic: 83% base against a level-63 boss,
// +1% per 1% hit up to 99%), applied by the kit; here `hit` is only the bonus from gear/buffs.
function buildCaster(spec, rules, prim, gear, fxr, b) {
  const totals = spec.totals;
  const sp = totals ? totals.sp : gear.sp + b.buffSp;
  const crit = totals ? totals.crit : prim.int / rules.intPerCrit / 100 + rules.baseCrit + gear.critRating / RATING_PER_PCT.crit / 100 + b.buffCrit + b.buffSpCrit + (spec.flatCrit || 0);
  const hit = totals ? totals.hit : gear.hitRating / RATING_PER_PCT.hit / 100 + b.buffHit + b.buffSpHit + (spec.flatHit || 0);
  const haste = totals ? (totals.haste || 1) : b.buffHaste * (1 + gear.hasteRating / RATING_PER_PCT.haste / 100);
  const mp5 = totals && totals.mp5 !== undefined ? totals.mp5 : gear.mp5 + b.buffMp5;
  const mana = totals && totals.mana ? totals.mana : (rules.baseMana + rules.manaPerInt * (prim.int - 20)) * (spec.racialManaMult || 1);
  let resist = spec.targetSpellMitigation !== undefined ? spec.targetSpellMitigation : TARGET_SPELL_MITIGATION;
  let taken = 1;
  for (const id of spec.debuffs || []) { const d = DEBUFFS[id]; if (d && d.spellTaken) taken *= d.spellTaken; }
  return {
    player: { level: PLAYER_LEVEL, resource: 'mana', dualWield: false, stats: { sp, crit, hit, haste, int: prim.int, spi: prim.spi, mana, mp5, weaponSkill: BASE_WEAPON_SKILL, ap: 0 }, weapons: [], effects: effectsOf(fxr, spec), racialCritDmg: spec.racialCritDmg || 0, racialPetDmg: spec.racialPetDmg || 0 },
    target: { armor: 0, defense: BOSS_DEFENSE, executeFrac: spec.executeFrac ?? 0.2, spellMitigation: Math.max(0, resist), spellMiss: TARGET_SPELL_MISS, spellCritSuppression: SPELL_CRIT_SUPPRESSION, spellTaken: taken },
    summary: { prim, sp, crit, hit, haste, mana, mp5, spirit: prim.spi, int: prim.int, spellMitigation: Math.max(0, resist), effects: fxr ? fxr.applied : [] },
  };
}

// ---- items.js ----
// Item pool helpers: slot mapping, class proficiency, weapon conversion.
// Data comes from data/items.json + data/proficiency.json (exported by wow_sim60_export.py from the
// beta client tables; weapons only carry DPS + speed there, so min/max use a +-25% spread, which
// changes variance but not the mean).

const ARMOR_SLOTS = { head: [1], neck: [2], shoulder: [3], back: [16], chest: [5, 20], wrist: [9], hands: [10], waist: [6], legs: [7], feet: [8] };
const EQUIP_SLOTS = ['head', 'neck', 'shoulder', 'back', 'chest', 'wrist', 'hands', 'waist', 'legs', 'feet', 'ring1', 'ring2', 'trinket1', 'trinket2'];
const SLOT_IDS = { ring1: [11], ring2: [11], trinket1: [12], trinket2: [12], shield: [14], held: [14, 23] };
// extra gear slots by weapon mode: tanks carry a shield, casters a shield or an item held in the off-hand (slot ids 14 / 23)
function slotsFor(mode) { return mode === 'tank' ? EQUIP_SLOTS.concat(['shield']) : mode === 'caster' ? EQUIP_SLOTS.concat(['held']) : EQUIP_SLOTS; }

const CLASS_KEY = { warrior: 'WARRIOR', paladin: 'PALADIN', hunter: 'HUNTER', rogue: 'ROGUE', priest: 'PRIEST', shaman: 'SHAMAN', mage: 'MAGE', warlock: 'WARLOCK', druid: 'DRUID' };
const CLASS_BIT = { warrior: 1, paladin: 2, hunter: 4, rogue: 8, priest: 16, shaman: 64, mage: 128, warlock: 256, druid: 1024 };
const ARMOR_TYPES = new Set(['Cloth', 'Leather', 'Mail', 'Plate Mail']);

class ItemPool {
  constructor(itemsJson, proficiencyJson) {
    this.items = itemsJson.items;
    this.byId = new Map(this.items.map((i) => [i.id, i]));
    this.prof = proficiencyJson.classes;
  }
  // mode (optional): 'tank' | 'ranged' | other weapon modes. Class-restricted items (the Sanctified sets) carry a class bitmask; their role keeps tank/healer pieces out of DPS
  // setups, and the Hunter melee / ranged sets only count for the matching mode.
  canEquip(item, cls, level = 60, mode) {
    if ((item.req || 0) > level) return false;
    if (item.classes && !(item.classes & CLASS_BIT[cls])) return false;
    if (mode) {
      if (item.role === 'heal' || (item.role === 'tank' && mode !== 'tank')) return false;
      if (item.only && (item.only === 'ranged') !== (mode === 'ranged')) return false;
    }
    const p = this.prof[CLASS_KEY[cls]];
    if (!p) return false;
    if (ARMOR_TYPES.has(item.type) || (item.type && p[item.type] !== undefined)) {
      const min = p[item.type];
      return min !== undefined && min <= level;
    }
    return true;                       // rings, trinkets, necks, cloaks: no restriction
  }
  forSlot(slotKey, cls, level = 60, mode) {
    const ids = ARMOR_SLOTS[slotKey] || SLOT_IDS[slotKey];
    return this.items.filter((i) => ids.includes(i.slot) && this.canEquip(i, cls, level, mode));
  }
  weapons(cls, level = 60) {
    const w = { oneHand: [], mainHand: [], offHand: [], twoHand: [], ranged: [] };
    for (const i of this.items) {
      if (!this.canEquip(i, cls, level)) continue;
      if (i.slot === 13) { w.oneHand.push(i); }
      else if (i.slot === 21) w.mainHand.push(i);
      else if (i.slot === 22) w.offHand.push(i);
      else if (i.slot === 17) w.twoHand.push(i);
      else if ((i.slot === 15 || i.slot === 26) && /^(Bows|Guns|Crossbows)$/.test(i.type)) w.ranged.push(i);
    }
    return w;
  }
}

const TYPE_TO_ENGINE = { Swords: 'sword', Maces: 'mace', Axes: 'axe', Daggers: 'dagger', 'Fist Weapons': 'fist', 'Two-Handed Swords': 'two-handed sword', 'Two-Handed Maces': 'two-handed mace', 'Two-Handed Axes': 'two-handed axe', Polearms: 'polearm', Staves: 'staff', Bows: 'bow', Guns: 'gun', Crossbows: 'crossbow' };

// Item -> engine weapon: avg damage per hit = dps * speed, +-25% spread.
function toWeapon(item, offHand = false) {
  const st = item.st || {};
  const speed = st.speed || 2.6, avg = (st.dps || 0) * speed;
  return { min: avg * 0.75, max: avg * 1.25, speed, type: TYPE_TO_ENGINE[item.type] || '', offHand, twoHand: item.slot === 17, itemId: item.id, st };
}

// ---- talents.js ----
// Talent trees (data/talents.json, same data and ordering as the site's calculator) <-> simulator build.
// Only talents with a simulated effect appear in NAME_TO_KEY; everything else is ignored by the engine.

const NAME_TO_KEY = {
  warrior: {
    // Fury
    'Cruelty': 'cruelty', 'Unbridled Wrath': 'unbridledWrath', 'Furious Precision': 'furiousPrecision', 'Dual Wield Specialization': 'dualWieldSpec',
    'Reckless Swings': 'recklessSwings', 'Improved Whirlwind': 'improvedWhirlwind', 'Enrage': 'enrage', 'Improved Execute': 'improvedExecute', 'Death Wish': 'deathWish',
    'Improved Berserker Rage': 'improvedBerserkerRage', 'Flurry': 'flurry', 'Bloodthirst': 'bloodthirst',
    // Arms
    'Improved Heroic Strike': 'improvedHeroicStrike', 'Spearing Strike': 'spearingStrike', 'Improved Rend': 'improvedRend', 'Bloodthrill': 'bloodthrill', 'Improved Overpower': 'improvedOverpower',
    'Anger Management': 'angerManagement', 'Deep Wounds': 'deepWounds',
    'Two-Handed Weapon Specialization': 'twoHandSpec', 'Impale': 'impale', 'Weaponmaster': 'weaponmaster', 'Improved Slam': 'improvedSlam',
    'Mortal Strike': 'mortalStrike',
    'Shield Specialization': 'shieldSpec', 'Anticipation': 'anticipation', 'Toughness': 'toughness', 'Improved Revenge': 'improvedRevenge', 'Defiance': 'defiance', 'Bastion': 'bastion',
    'Focused Rage': 'focusedRage', 'Master of Defense': 'masterOfDefense', 'Improved Sunder Armor': 'improvedSunder', 'Shield Slam': 'shieldSlam', 'Improved Bloodrage': 'improvedBloodrage', 'Deflection': 'deflection',
  },
  rogue: {
    'Malice': 'malice', 'Lethality': 'lethality', 'Precision': 'precision', 'Dual Wield Specialization': 'dualWieldSpec',
    'Efficient Strikes': 'improvedSinisterStrike', 'Coup de Grace': 'improvedEviscerate', 'Flash of Steel': 'flashOfSteel', 'Boot Knife': 'bootKnife', 'Composure': 'composure', 'Death Mark': 'deathMark', 'Blood Splatter': 'bloodSplatter', 'Flawless Execution': 'flawlessExecution',
    'Blade Flurry': 'bladeFlurry', 'Hack and Slash': 'hackAndSlash', 'Weapon Expertise': 'weaponExpertise', 'Aggression': 'aggression',
    'Adrenaline Rush': 'adrenalineRush', 'Ruthlessness': 'ruthlessness', 'Relentless Strikes': 'relentlessStrikes',
    'Improved Slice and Dice': 'improvedSliceAndDice', 'Seal Fate': 'sealFate', 'Vigor': 'vigor', 'Cold Blood': 'coldBlood', 'Mutilate': 'mutilate',
    'Hemorrhage': 'hemorrhage', 'Opportunity': 'opportunity', 'Venom': 'venom', 'Quietus': 'quietus', 'Serrated Blades': 'serratedBlades', 'Puncturing Wounds': 'puncturingWounds',
    'Improved Poisons': 'improvedPoisons', 'Vile Poisons': 'vilePoisons',
  },
  paladin: {
    'Conviction': 'conviction', 'Improved Judgement': 'improvedJudgement', 'Sanctified Judgement': 'sanctifiedJudgement', 'Two-Handed Weapon Specialization': 'twoHandSpec', 'Vindication': 'vindication',
    'Anticipation': 'anticipation', 'Toughness': 'toughness', 'Precision': 'precision', 'One-Handed Weapon Specialization': 'oneHandWeaponSpecialization', 'Improved Righteous Fury': 'improvedRighteousFury',
    'Reckoning': 'reckoning', 'Redoubt': 'redoubt', 'Iron Creed': 'ironCreed', 'Sacred Duty': 'sacredDuty', 'Holy Shield': 'holyShield', 'Swift Judgement': 'swiftJudgement',
    'Vengeance': 'vengeance', 'Seal of Command': 'sealOfCommand', 'Sacred Arbiter': 'sacredArbiter', 'Champion of the Light': 'championOfLight', 'Divine Strength': 'divineStrength',
    'Divine Intellect': 'divineIntellect', 'Deflection': 'deflection', 'Benediction': 'benediction', 'Holy Power': 'holyPower', 'Improved Seals': 'improvedSeals', 'Instrument of Law': 'instrumentOfLaw', 'Twist of Light': 'twistOfLight',
  },
  priest: {
    'Shadow Focus': 'shadowFocus', 'Improved Shadow Word: Pain': 'improvedSwp', 'Improved Mind Blast': 'improvedMindBlast', 'Mind Flay': 'mindFlay', 'Improved Mind Flay': 'improvedMindFlay',
    'Shadow Weaving': 'shadowWeaving', 'Darkness': 'darkness', 'Shadowform': 'shadowform', 'Devouring Contagion': 'devouringContagion', 'Twin Disciplines': 'twinDisciplines',
    'Mental Agility': 'mentalAgility', 'Mental Strength': 'mentalStrength', 'Meditation': 'meditation', 'Power Infusion': 'powerInfusion', 'Inner Focus': 'innerFocus',
  },
  shaman: {
    'Mindfulness': 'mindfulness', 'Totemic Focus': 'totemicFocus', 'Tidal Focus': 'tidalFocus',
    'Convection': 'convection', 'Concussion': 'concussion', 'Reverberation': 'reverberation', 'Call of Flame': 'callOfFlame', 'Elemental Focus': 'elementalFocus',
    'Elemental Alacrity': 'elementalAlacrity', 'Lightning Mastery': 'elementalMastery', 'Lightning Overload': 'lightningOverload', 'Elemental Fury': 'elementalFury', 'Lava Burst': 'lavaBurst', 'Call of Thunder': 'callOfThunder',
    'Thundering Strikes': 'thunderingStrikes', 'Ancestral Knowledge': 'ancestralKnowledge', 'Flurry': 'flurry', 'Stormstrike': 'stormstrike', 'Maelstrom Weapon': 'maelstromWeapon',
    'Rage of the Farseer': 'rageOfTheFarseer', 'Trial by Fire': 'improvedFireNova', 'Elemental Devastation': 'elementalDevastation', 'Shamanistic Focus': 'shamanisticFocus', 'Improved Stormstrike': 'improvedStormstrike', 'Mental Dexterity': 'mentalDexterity', 'Mental Quickness': 'mentalQuickness', 'Elemental Weapons': 'elementalWeapons',
  },
  druid: {
    'Improved Wrath': 'improvedWrath', 'Genesis': 'genesis', 'Moonglow': 'moonglow', 'Improved Moonfire': 'improvedMoonfire', "Nature's Majesty": 'naturesMajesty', "Nature's Reach": 'naturesReach',
    "Nature's Splendor": 'naturesSplendor', 'Insect Swarm': 'insectSwarm', 'Vengeance': 'vengeance', 'Improved Starfire': 'improvedStarfire', "Nature's Grace": 'naturesGrace', 'Eclipse': 'eclipse',
    'Moonfury': 'moonfury', 'Moonkin Form': 'moonkinForm', 'Naturalist': 'naturalist', 'Ferocity': 'ferocity', 'Shredding Attacks': 'shreddingAttacks', 'Savage Fury': 'savageFury',
    'Sharpened Claws': 'sharpenedClaws', 'Predatory Strikes': 'predatoryStrikes', 'Rend and Tear': 'rendAndTear', 'Natural Instinct': 'predatoryInstincts', 'Rend and Tear': 'rendAndTear', 'Heart of the Wild': 'heartOfTheWild',
    'Leader of the Pack': 'leaderOfThePack', 'Shifting Power': 'shiftingPower', 'Improved Shifting Power': 'improvedShiftingPower', 'Berserk': 'berserk', 'Natural Reaction': 'naturalReaction', 'Feral Swiftness': 'feralSwiftness', 'Thick Hide': 'thickHide', 'Feral Instinct': 'feralInstinct', 'Blood Frenzy': 'bloodFrenzy',
  },
  hunter: {
    'Lethal Attacks': 'lethalAttacks', 'Efficiency': 'efficiency', 'Careful Aim': 'carefulAim', 'Rapid Killing': 'rapidKilling', 'Improved Arcane Shot': 'improvedArcane', 'Lone Wolf': 'loneWolf',
    'Mortal Shots': 'mortalShots', 'Barrage': 'barrage', 'Ranged Weapon Specialization': 'rangedSpec', 'Improved Stings': 'improvedStings', 'Sniper Shot': 'sniperShot',
    'Surefooted': 'surefooted', 'Lightning Reflexes': 'lightningReflexes', 'Unleashed Fury': 'unleashedFury', 'Ferocity': 'ferocity', 'Frenzy': 'frenzy', 'Bestial Wrath': 'bestialWrath',
    'Strider Kick': 'striderKick', 'Savage Strikes': 'savageStrikes', "Predator's Edge": 'predatorsEdge', 'Expose Prey': 'exposePrey', 'Lacerating Strikes': 'lacerationStrikes', 'Resourcefulness': 'resourcefulness',
    'Improved Tracking': 'improvedTracking', 'Focused Fire': 'focusedFire', 'Deadly Aspects': 'deadlyAspects', 'Summon Hawk': 'summonHawk', 'Bestial Discipline': 'bestialDiscipline',
  },
  warlock: {
    'Suppression': 'suppression', 'Improved Corruption': 'improvedCorruption', 'Improved Life Tap': 'improvedLifeTap', 'Pandemic': 'pandemic',
    'Malevolence': 'malevolence', 'Nightfall': 'nightfall', 'Shadow Mastery': 'shadowMastery', 'Improved Bane of Agony': 'improvedBaneOfAgony', 'Siphon Life': 'siphonLife', 'Wrack': 'wrack',
    'Soul Siphon': 'soulSiphon', 'Improved Shadow Bolt': 'improvedShadowBolt', 'Bane': 'bane', 'Cataclysm': 'cataclysm', 'Aftermath': 'aftermath', 'Ruin': 'ruin', 'Shadowburn': 'shadowburn',
    'Agonizing Flames': 'agonizingFlames', 'Conflagrate': 'conflagrate', 'Fire and Brimstone': 'fireAndBrimstone', 'Shadow and Flame': 'shadowAndFlame', 'Incinerate': 'incinerate',
    'Decimation': 'decimation', 'Demonic Knowledge': 'demonicKnowledge', 'Master Demonologist': 'masterDemonologist', 'Unholy Power': 'unholyPower', 'Improved Imp': 'improvedImp',
    'Fel Vitality': 'felVitality', 'Demonic Sacrifice': 'demonicSacrifice',
  },
  mage: {
    'Arcane Concentration': 'arcaneConcentration', 'Arcane Impact': 'arcaneImpact', 'Arcane Meditation': 'arcaneMeditation',
    'Arcane Mind': 'arcaneMind', 'Arcane Instability': 'arcaneInstability', 'Arcane Power': 'arcanePower', 'Presence of Mind': 'presenceOfMind', 'Missile Barrage': 'missileBarrage', 'Arcane Wrath': 'arcaneWrath', 'Arcane Blast': 'arcaneBlast',
    'Incineration': 'incineration', 'Accelerant': 'improvedFireball', 'Ignite': 'ignite', 'Improved Scorch': 'improvedScorch', 'Heating Up': 'heatingUp',
    'Master of Elements': 'masterOfElements', 'Critical Mass': 'criticalMass', 'Fire Power': 'firePower', 'Combustion': 'combustion', 'Pyroblast': 'pyroblast', 'Improved Fire Blast': 'wakeOfFire',
    'Improved Frostbolt': 'improvedFrostbolt', 'Precision': 'elementalPrecision', 'Ice Shards': 'iceShards', 'Ice Barrier': 'iceBarrier', 'Frost Channeling': 'frostChanneling',
    'Improved Cone of Cold': 'improvedConeOfCold', 'Arcane Subtlety': 'arcaneSubtlety', 'Ice Lance': 'iceLance', 'Shatter': 'shatter', 'Fingers of Frost': 'fingersOfFrost', "Winter's Chill": 'wintersChill',
  },
};
// Keys that default to "on" in a hand-made build only through the presets below; a talent absent from the ranks means rank 0.
const ALL_KEYS = (cls) => Object.values(NAME_TO_KEY[cls] || {});

const order = (spec) => spec.talents.slice().sort((a, b) => a.row - b.row || a.col - b.col);

// Same rules as the calculator (js/wow-talents.js): shared points, row gates, prerequisites.
function validateRanks(data, ranks) {
  const byId = {}, bySpec = [];
  data.specs.forEach((s, si) => s.talents.forEach((t) => { byId[t.id] = t; t._spec = si; }));
  const rank = (t) => ranks[t.id] || 0;
  const spentIn = (si, belowRow) => data.specs[si].talents.reduce((n, t) => n + (t.row < belowRow ? rank(t) : 0), 0);
  const gatesOf = (t) => (t.gates && t.gates.length ? t.gates : (t.row > 1 ? [{ through_row: t.row - 1, points: (t.row - 1) * data.rules.points_per_row }] : []));
  const asList = (v) => (!v ? [] : Array.isArray(v) ? v : [v]);
  let total = 0, ok = true; const errors = [];
  for (const id in ranks) {
    const t = byId[id];
    if (!t) { ok = false; errors.push('unknown talent ' + id); continue; }
    if (ranks[id] > t.max_rank) { ok = false; errors.push(t.name.en + ': above max rank'); }
    total += ranks[id];
  }
  data.specs.forEach((s, si) => { bySpec[si] = spentIn(si, 99); });
  for (const id in ranks) {
    const t = byId[id]; if (!t || !ranks[id]) continue;
    if (!gatesOf(t).every((g) => spentIn(t._spec, g.through_row + 1) >= g.points)) { ok = false; errors.push(t.name.en + ': row locked'); }
    const all = asList(t.requires), any = asList(t.requires_any);
    const met = (q) => (ranks[q.id] || 0) >= q.rank;
    if (!all.every(met) || (any.length && !any.some(met))) { ok = false; errors.push(t.name.en + ': prerequisite missing'); }
  }
  if (total > data.rules.total_points) { ok = false; errors.push('more than ' + data.rules.total_points + ' points'); }
  return { ok, total, bySpec, errors };
}

// Calculator share link "#b=<rev>.<tree1 ranks>.<tree2 ranks>.<tree3 ranks>" (one digit per talent, row-major order).
function parseShareHash(data, hash) {
  const m = /^#?b=([0-9a-f]{6})((?:\.[0-9]*)+)$/.exec((hash || '').trim().replace(/^.*#/, '#'));
  if (!m) return { error: 'format' };
  const parts = m[2].slice(1).split('.');
  if (parts.length !== data.specs.length) return { error: 'format' };
  const ranks = {};
  for (let i = 0; i < data.specs.length; i++) {
    const ord = order(data.specs[i]);
    if (parts[i].length !== ord.length) return { error: 'format' };
    for (let j = 0; j < ord.length; j++) { const r = +parts[i][j]; if (r > ord[j].max_rank) return { error: 'format' }; if (r) ranks[ord[j].id] = r; }
  }
  return { ranks, revMatches: m[1] === data.rev };
}

function ranksToBuild(cls, data, ranks) {
  const map = NAME_TO_KEY[cls] || {}, build = {};
  for (const k of Object.values(map)) build[k] = 0;
  data.specs.forEach((s) => s.talents.forEach((t) => { const k = map[t.name.en]; if (k) build[k] = ranks[t.id] || 0; }));
  return build;
}

function ranksFromNames(data, byName) {
  const ranks = {};
  data.specs.forEach((s) => s.talents.forEach((t) => { if (byName[t.name.en]) ranks[t.id] = byName[t.name.en]; }));
  return ranks;
}

// Typical raiding builds (51 points), by talent name. Checked against the tree rules in the tests.
const PRESETS = {
  rogue_combat: {   // the WoWSims Forever preset of the launch trees (open-source simulator, MIT), checked against our tree rules
    'Malice': 5, 'Ruthlessness': 3, 'Improved Slice and Dice': 3, 'Vigor': 2, 'Lethality': 2, 'Cold Blood': 1, 'Coup de Grace': 3, 'Efficient Strikes': 2, 'Deflection': 1, 'Precision': 3, 'Improved Sprint': 2, 'Endurance': 2, 'Composure': 2, 'Flawless Execution': 1, 'Weapon Expertise': 2, 'Aggression': 3, 'Dual Wield Specialization': 2, 'Blade Flurry': 1, 'Hack and Slash': 5, 'Flash of Steel': 5, 'Adrenaline Rush': 1,
  },
  rogue_assassination: {   // the WoWSims Forever preset of the launch trees (open-source simulator, MIT), checked against our tree rules
    'Malice': 5, 'Ruthlessness': 3, 'Improved Slice and Dice': 3, 'Vigor': 1, 'Blood Splatter': 1, 'Lethality': 2, 'Vile Poisons': 3, 'Cold Blood': 1, 'Improved Poisons': 2, 'Relentless Strikes': 5, 'Venom': 1, 'Seal Fate': 3, 'Mutilate': 1, 'Coup de Grace': 3, 'Efficient Strikes': 2, 'Puncturing Wounds': 3, 'Precision': 3, 'Endurance': 2, 'Composure': 2, 'Flawless Execution': 1, 'Aggression': 3, 'Opportunity': 1,
  },
  rogue_subtlety: {   // the WoWSims Forever preset of the launch trees (open-source simulator, MIT), checked against our tree rules
    'Malice': 5, 'Ruthlessness': 3, 'Improved Slice and Dice': 3, 'Blood Splatter': 1, 'Coup de Grace': 3, 'Efficient Strikes': 2, 'Precision': 3, 'Setup': 3, 'Opportunity': 5, 'Dirty Deeds': 2, 'Camouflage': 3, 'Initiative': 3, 'Premeditation': 1, 'Serrated Blades': 3, 'Elusiveness': 2, 'Ghostly Strike': 1, 'Preparation': 1, 'Hemorrhage': 1, 'Boot Knife': 5, 'Death Mark': 1,
  },
  mage_fire: {   // rebuilt for build 1.60.1.70753 (Blizzard class tuning of 3 Nov 2026)
    'Incineration': 5, 'Accelerant': 5, 'Ignite': 5, 'Pyroblast': 1, 'Improved Fire Blast': 2, 'Improved Scorch': 3, 'Heating Up': 1, 'Master of Elements': 3,
    'Critical Mass': 3, 'Fire Power': 3, 'Combustion': 1,
    'Precision': 3, 'Ice Shards': 5, 'Frost Channeling': 3, 'Improved Frostbolt': 5, 'Frostbite': 3,
  },
  mage_frost: {   // rebuilt for build 1.60.1.70753 (Blizzard class tuning of 3 Nov 2026)
    'Improved Frostbolt': 5, 'Precision': 3, 'Ice Shards': 5, 'Frost Channeling': 3, 'Ice Lance': 1, 'Shatter': 3, 'Fingers of Frost': 2, "Winter's Chill": 5, 'Cold Snap': 1, 'Ice Barrier': 1, 'Improved Cone of Cold': 3,
    'Wand Specialization': 2, 'Improved Channeling': 5, 'Arcane Subtlety': 2, 'Arcane Concentration': 5, 'Arcane Meditation': 3, 'Arcane Resilience': 2,
  },
  mage_arcane: {   // rebuilt for build 1.60.1.70753 (Blizzard class tuning of 3 Nov 2026)
    'Improved Channeling': 2, 'Arcane Resilience': 3, 'Arcane Subtlety': 1, 'Arcane Concentration': 5, 'Arcane Impact': 3, 'Arcane Blast': 1, 'Arcane Meditation': 3, 'Missile Barrage': 2,
    'Arcane Wrath': 1, 'Presence of Mind': 1, 'Arcane Mind': 5, 'Arcane Instability': 3, 'Arcane Power': 1,
    'Improved Fire Blast': 2, 'Incineration': 3, 'Accelerant': 5, 'Ignite': 5, 'Master of Elements': 2, 'Precision': 3,
  },
  warlock_affliction: {
    'Suppression': 5, 'Improved Corruption': 5, 'Grim Reach': 2, 'Improved Bane of Agony': 2, 'Pandemic': 3, 'Malevolence': 5, 'Nightfall': 2, 'Siphon Life': 1, 'Shadow Mastery': 5, 'Wrack': 1,
    'Improved Life Tap': 1, 'Improved Shadow Bolt': 5, 'Bane': 5, 'Cataclysm': 3, 'Ruin': 5, 'Shadowburn': 1,
  },
  warlock_destruction: {
    'Improved Shadow Bolt': 5, 'Bane': 5, 'Cataclysm': 3, 'Aftermath': 5, 'Ruin': 5, 'Shadowburn': 1, 'Agonizing Flames': 3, 'Conflagrate': 1, 'Fire and Brimstone': 3,
    'Shadow and Flame': 5, 'Bane of Havoc': 1, 'Incinerate': 1, 'Suppression': 5, 'Improved Corruption': 5, 'Improved Life Tap': 2, 'Soul Harvest': 1,
  },
  warlock_demonology: {
    'Demonic Embrace': 5, 'Improved Imp': 3, 'Improved Health Funnel': 2, 'Unholy Power': 5, 'Fel Vitality': 3, 'Demonic Aegis': 2, 'Master Summoner': 2, 'Demonic Knowledge': 3, 'Master Demonologist': 3,
    'Improved Shadow Bolt': 5, 'Bane': 5, 'Cataclysm': 3, 'Aftermath': 5, 'Shadowburn': 1, 'Ruin': 1, 'Agonizing Flames': 3,
  },
  hunter_marksmanship: {
    'Lethal Attacks': 5, 'Improved Stings': 3, 'Efficiency': 5, 'Careful Aim': 5, 'Rapid Killing': 2, 'Improved Arcane Shot': 5, 'Lone Wolf': 1, 'Trueshot Aura': 1, 'Mortal Shots': 5,
    'Barrage': 3, 'Ranged Weapon Specialization': 5, 'Focused Fire': 1, 'Deadly Aspects': 5, 'Endurance Training': 5,
  },
  hunter_beastmastery: {
    'Deadly Aspects': 5, 'Endurance Training': 5, 'Focused Fire': 2, 'Bestial Swiftness': 1, 'Unleashed Fury': 5, 'Ferocity': 5, 'Summon Hawk': 1, 'Intimidation': 1,
    'Bestial Discipline': 2, 'Frenzy': 5, 'Bestial Wrath': 1, 'Lethal Attacks': 5, 'Efficiency': 5, 'Careful Aim': 5, 'Improved Stings': 3,
  },
  hunter_melee: {
    'Improved Tracking': 5, 'Savage Strikes': 2, 'Survivalist': 5, 'Surefooted': 3, "Predator's Edge": 5, 'Resourcefulness': 2, 'Expose Prey': 2, 'Strider Kick': 1, 'Lightning Reflexes': 5, 'Lacerating Strikes': 1,
    'Lethal Attacks': 5, 'Efficiency': 5, 'Careful Aim': 5, 'Hawk Eye': 3, 'Improved Concussive Shot': 2,
  },
  priest_shadow: {
    'Shadow Focus': 5, 'Spirit Tap': 5, 'Improved Shadow Word: Pain': 2, 'Improved Mind Blast': 5, 'Mind Flay': 1, 'Improved Mind Flay': 2, 'Vampiric Embrace': 1, 'Shadow Weaving': 3,
    'Devouring Contagion': 2, 'Darkness': 5, 'Shadowform': 1,
    'Twin Disciplines': 5, 'Power in Light': 5, 'Mental Agility': 3, 'Inner Focus': 1, 'Meditation': 3, 'Mental Strength': 2,
  },
  shaman_elemental: {
    'Convection': 5, 'Concussion': 5, 'Reverberation': 4, 'Call of Flame': 3, 'Elemental Focus': 1, 'Elemental Alacrity': 3, 'Lightning Mastery': 1, 'Lightning Overload': 3,
    'Elemental Fury': 5, 'Call of Thunder': 1, 'Thundering Strikes': 5, 'Ancestral Knowledge': 5,
    'Tidal Focus': 5, 'Mindfulness': 3, 'Totemic Focus': 2,       // Restoration: +5 % hit (Tidal Focus, row 1 since build 70425), 50 % of the regeneration while casting (the Elemental is mana-bound), cheaper totems
  },
  druid_balance: {
    'Improved Wrath': 5, 'Genesis': 5, 'Moonglow': 3, 'Improved Moonfire': 2, "Nature's Majesty": 2, "Nature's Reach": 2, "Nature's Splendor": 1, 'Insect Swarm': 1, 'Vengeance': 5,
    'Improved Starfire': 5, "Nature's Grace": 1, 'Eclipse': 3, 'Moonfury': 5, 'Moonkin Form': 1, "Nature's Focus": 5, 'Naturalist': 5,
  },
  paladin_retribution: {   // rebuilt for build 1.60.1.70753 (Blizzard class tuning of 3 Nov 2026)
    'Benediction': 5, 'Improved Judgement': 2, 'Conviction': 3, 'Sanctified Judgement': 3, 'Seal of Command': 1, 'Pursuit of Justice': 2, 'Eye for an Eye': 1, 'Sacred Arbiter': 1,
    'Two-Handed Weapon Specialization': 3, 'Vengeance': 3, 'Repentance': 1, 'Champion of the Light': 5, 'Unsealed Wrath': 1,
    'Divine Strength': 5, 'Improved Seals': 5, 'Reverence': 2, 'Healing Light': 3, 'Divine Intellect': 5,
  },
  shaman_enhancement: {
    'Thundering Strikes': 5, 'Ancestral Knowledge': 5, 'Mental Dexterity': 3, 'Elemental Weapons': 3, 'Flurry': 5, 'Stormstrike': 1, 'Mental Quickness': 2, 'Improved Stormstrike': 2,
    'Maelstrom Weapon': 5, 'Rage of the Farseer': 1,
    'Convection': 5, 'Concussion': 5, 'Elemental Devastation': 3, 'Shamanistic Focus': 1, 'Reverberation': 1, 'Elemental Focus': 1, 'Elemental Alacrity': 3,
  },
  druid_feral: {   // rebuilt for build 1.60.1.70753 (Blizzard class tuning of 3 Nov 2026)
    'Ferocity': 5, 'Thick Hide': 3, 'Shredding Attacks': 3, 'Savage Fury': 2, 'Sharpened Claws': 2, 'Predatory Strikes': 3, 'Blood Frenzy': 2, 'Predatory Discipline': 1, 'Shifting Power': 1,
    'Leader of the Pack': 1, 'Natural Instinct': 2, 'Rend and Tear': 5, 'Furor': 2,
    'Heart of the Wild': 5,
    'Improved Wrath': 5, 'Genesis': 5, "Nature's Majesty": 2, "Nature's Reach": 2,
  },
  warrior_protection: {
    'Shield Specialization': 5, 'Anticipation': 5, 'Iron Will': 5, 'Improved Bloodrage': 2, 'Master of Defense': 2, 'Improved Revenge': 3, 'Defiance': 3, 'Last Stand': 1, 'Improved Sunder Armor': 3,
    'Vanguard': 1, 'Bastion': 5, 'Focused Rage': 3, 'Shield Slam': 1,
    'Deflection': 5, 'Improved Heroic Strike': 3, 'Improved Charge': 2, 'Improved Tactical Mastery': 1, 'Concussion Blow': 1,
  },
  paladin_protection: {   // rebuilt for build 1.60.1.70753 (Blizzard class tuning of 3 Nov 2026)
    'Divine Intellect': 5, 'Redoubt': 5, 'Precision': 3, 'Sacred Duty': 2, "Templar's Bulwark": 1, 'Shield Specialization': 2, 'Toughness': 5, 'Swift Judgement': 1,
    'Improved Righteous Fury': 3, 'Anticipation': 5, 'Holy Shield': 1, 'Reckoning': 5, 'Iron Creed': 3, 'Shieldsworn': 1,
    'Deflection': 5, 'Stoicism': 2, "Guardian's Favor": 2,
  },
  druid_bear: {
    'Ferocity': 5, 'Heart of the Wild': 5, 'Feral Swiftness': 2, 'Thick Hide': 3, 'Feral Instinct': 3, 'Shredding Attacks': 3, 'Savage Fury': 2, 'Sharpened Claws': 2,
    'Predatory Strikes': 3, 'Blood Frenzy': 2, 'Leader of the Pack': 1, 'Natural Instinct': 2, 'Natural Reaction': 5, 'Berserk': 1,
    'Furor': 5, 'Naturalist': 5, 'Subtlety': 2,
  },
  warrior_fury: {   // rebuilt for the class tuning notes of 3 Nov 2026 (Flurry 3 ranks, Improved Tactical Mastery 3 ranks, Bloodthrill 2 ranks); the user's bleed hybrid is kept, the freed points go to Improved Berserker Rage (+2 % DPS measured) and Blood Craze
    'Cruelty': 5, 'Unbridled Wrath': 5, 'Furious Precision': 3, 'Dual Wield Specialization': 5, 'Reckless Swings': 1, 'Improved Whirlwind': 2, 'Enrage': 3,
    'Improved Execute': 2, 'Death Wish': 1, 'Flurry': 3, 'Bloodthirst': 1, 'Improved Berserker Rage': 2, 'Blood Craze': 1,
    'Improved Heroic Strike': 3, 'Improved Rend': 3, 'Improved Tactical Mastery': 3, 'Improved Overpower': 2, 'Anger Management': 1, 'Deep Wounds': 3, 'Impale': 2,
  },
  warrior_arms: {   // rebuilt for the class tuning notes of 3 Nov 2026 (Flurry 3 ranks, Improved Tactical Mastery 3 ranks, Bloodthrill 2 ranks); the user's bleed hybrid is kept, the freed points go to Improved Berserker Rage (+2 % DPS measured) and Blood Craze
    'Improved Heroic Strike': 3, 'Improved Rend': 3, 'Improved Overpower': 2, 'Improved Tactical Mastery': 3, 'Anger Management': 1, 'Deep Wounds': 3,
    'Two-Handed Weapon Specialization': 3, 'Impale': 2, 'Sweeping Strikes': 1, 'Weaponmaster': 5, 'Improved Slam': 2, 'Mortal Strike': 1, 'Bloodthrill': 2,
    'Cruelty': 5, 'Unbridled Wrath': 5, 'Furious Precision': 3, 'Blood Craze': 2, 'Lingering Rage': 5,
  },
};

// ---- shared.js ----
// Helpers shared by the class kits.

// Special ("yellow") melee attack: two rolls (miss/dodge, then crit), armor-mitigated, recorded under `name`.
function yellowAttack(sim, name, rawFn, opts = {}) {
  const out = sim.resolveYellow(opts.bonusCrit || 0, opts.canDodge !== false);
  const e = sim.entry(name);
  if (out === 'miss') { e.misses++; if (opts.refund !== false) sim.refundRage(); sim.onMeleeHit('miss', name, false, false); return out; }
  if (out === 'dodge') { e.dodges++; if (opts.refund !== false) sim.refundRage(); sim.overpowerUntil = sim.now + OVERPOWER_WINDOW; sim.onMeleeHit('dodge', name, false, false); return out; }
  let raw = rawFn();
  if (out === 'crit') raw *= sim.critMult((opts.critDmgBonus || 0) + (sim.abilityCritDmg || 0));
  const dmg = sim.mitigate(raw * sim.mods.dmgMult * (opts.dmgMult || 1), !opts.magic);
  sim.record(name, dmg, out); sim.onMeleeHit(out, name, false, false);
  return out;
}

// Spend the global cooldown (1.5 s for rage/mana users, 1.0 s for energy users) and run the cast.
function castGcd(sim, spell, fn, gcd = 1.5) {
  sim.gcdReadyAt = sim.now + gcd; spell.readyAt = sim.now + spell.cd; spell.casts++; sim.entry(spell.name).casts++; fn();
  return sim.gcdReadyAt - sim.now;
}

// Deep Wounds (Forever, talents_arms.go): a crit adds (share x the main hand's average weapon damage, no attack power) to what is still unticked and spreads the sum
// over a full set of four 3-second ticks; the tick timer of a running bleed is kept. Returns the function to call on every crit.
function makeDeepWounds(sim, avgMh, share, onTick) {
  const st = { remaining: 0, per: 0 };
  const tick = () => {
    if (st.remaining <= 0) return;
    st.remaining--; sim.record('Deep Wounds', st.per * sim.mods.dmgMult, 'hit'); if (onTick) onTick();
    if (st.remaining > 0) sim.schedule(3, tick);
  };
  const apply = () => {
    const outstanding = st.remaining * st.per, wasActive = st.remaining > 0;
    st.remaining = 4; st.per = (outstanding + avgMh * share) / 4;
    if (!wasActive) sim.schedule(3, tick);
  };
  apply.active = () => st.remaining > 0;
  return apply;
}

// Pieces worn of one or more class sets (player.sets, filled by buildCharacter from the gear's `set` ids).
function setPieces(sim, ...ids) { const m = sim.player.sets || {}; let n = 0; for (const id of ids) n += m[id] || 0; return n; }

// ---- warrior.js ----
// Warrior spec kits: Fury (dual wield) and Arms (two-hander). Numbers come from WoW: Forever's own
// tables/tooltips (data/spells60.json, exported by wow_sim60_export.py) when `data` is passed, and from
// the constants below otherwise. Values marked ASSUMED are Classic 1.12 numbers kept until Forever's
// level-60 table for that spell is sourced.

const WARRIOR = {
  bloodthirst: { cost: 30, cd: 6, apCoeff: 0.45, flat: 48 },           // client table (build 1.60.1.70425, spell 23894 at L60): 45% AP (was 35%) + 48
  whirlwind: { cost: 25, cd: 10, flat: 0, normSpeed1H: 2.4, normSpeed2H: 3.3 }, // 100% normalized weapon damage (normalization speeds ASSUMED Classic)
  heroicStrike: { cost: 15, flat: 157 },
  slam: { cost: 15, cd: 15, flat: 87, cast: 1.5 },                     // client: 18 s cooldown (the kit ignored it before 2026-10-16); Improved Slam shortens it
  overpower: { cost: 5, cd: 5, flat: 35 },
  rend: { cost: 10, total: 147, duration: 21, tick: 3 },
  mortalStrike: { cost: 30, cd: 6, flat: 160, normSpeed2H: 3.3 },      // client table (spell 21553 at L60): weapon damage + 160
  execute: { cost: 15, base: 600, perRage: 15 },                       // ASSUMED Classic rank 5 (600 + 15 per excess Rage)
  deathWish: { cost: 10, cd: 180, duration: 30, dmgMult: 1.2 },
  recklessness: { cd: 1800, duration: 15, crit: 1.0 },                 // ASSUMED Classic effect; cooldown from the client table
  bloodrage: { cd: 60, immediate: 10, overTime: 10, overTimeSec: 10 },
  flurry: { perRank: 0.10, charges: 3, expire: 15 },       // Blizzard notes 3 Nov 2026: 3 ranks of +10% attack speed (5 ranks of +5% before); Slam 15 s cooldown (18 s), Improved Slam -2.5 / -5 s (-3 / -3 s)
  unbridledWrath: { chancePerRank: 0.12 },
  dualWieldSpec: { ohDmgPerRank: 0.05, ohRagePerRank: 0.10 },          // build 70425: off-hand damage +5% and Rage from off-hand attacks +10% per rank (the +2% off-hand hit moved to Furious Precision)
  furiousPrecision: { ohHit: [0, 0.04, 0.07, 0.10] },                  // build 70425: replaces Boundless Rage; +4 / 7 / 10% off-hand hit chance
  recklessSwings: { cd: 15, gcd: 1.0, dur: 8, charges: 4, rage: 5 },    // WoW: Forever launch trees (WoWSims Forever warrior/talents_fury.go, spell 1329555/1329554): active, 15 s cooldown, 25 % of base health, then 4 auto attacks give 5 Rage each within 8 s
  improvedWhirlwind: { cdPerRank: 1 },                                  // Improved Whirlwind (spell 1310315): -1 / -2 s on the Whirlwind cooldown (its damage to a second target is not simulated)
  ragingBlows: { whirlwindCost: 3 },                                   // build 70425: -3 Rage on Whirlwind and Cleave (no more off-hand Whirlwind strike)
  cruelty: { critPerRank: 0.01 },
  improvedHeroicStrike: { costPerRank: 1 },
  improvedExecute: { cost: [0, 3, 5] },                                // Forever: -3 Rage at rank 1, -5 at rank 2
  improvedOverpower: { critPerRank: 0.25 },                            // Forever: +25% Overpower crit chance per rank
  improvedSlam: { castReductionPerRank: 0.25, cdReduction: [0, 2.5, 5] },  // Forever: -0.25 s cast time per rank; no swing delay at rank 2; build 70425 text: Slam cooldown -3.0 s at both ranks
  angerManagement: { interval: 3, amount: 1 },
  deepWounds: { pctPerRank: 0.20, duration: 12, tick: 3 },             // 3 ranks, 60% of average weapon damage over 12 s
  twoHandSpec: { dmgPerRank: 0.02 },
  impale: { critDmgPerRank: 0.10 },
  enrage: { dmgPerRank: 0.02 },                                        // Forever: 30% chance on being hit, +2% Physical damage per rank for 12 s
  weaponmaster: { axeCritPerRank: 0.01, maceArmorPerRank: 0.03, swordExtraAttackPerRank: 0.01 },
  improvedBerserkerRage: { ragePerRank: 5 },                           // Forever: Berserker Rage instantly generates 5 Rage per rank
  berserkerRage: { cd: 30 },
  improvedRend: { bleedPerRank: 0.12 },
};

// Overrides from the exported client data (spells60.json -> warrior.abilities), when available.
function warriorFromData(spells60) {
  const W = JSON.parse(JSON.stringify(WARRIOR));
  const a = spells60 && spells60.warrior && spells60.warrior.abilities;
  if (!a) return W;
  const eff = (id, kind) => (a[id] && a[id].effects || []).find((e) => e.kind === kind);
  const cost = (id) => a[id] && a[id].resource_cost && a[id].resource_cost.rage;
  const bt = eff('warrior_bloodthirst', 'direct_damage');
  if (bt) { W.bloodthirst.apCoeff = bt.ap_coeff; W.bloodthirst.flat = bt.flat || 0; }   // (the glossary entry is the Wowhead one: stale since build 70425)
  const btTop = spells60 && spells60.warrior && spells60.warrior.top && spells60.warrior.top.warrior_bloodthirst;     // the client's own rank record: effect 0 = damage, effect 1 = the AP percentage
  if (btTop && btTop.effects && btTop.effects[1] && btTop.effects[1].effect === 3) { W.bloodthirst.apCoeff = btTop.effects[1].base / 100; W.bloodthirst.flat = btTop.effects[0].base; }
  if (cost('warrior_bloodthirst')) W.bloodthirst.cost = cost('warrior_bloodthirst');
  const hs = eff('warrior_heroic_strike', 'flat_bonus_on_next_swing'); if (hs) W.heroicStrike.flat = hs.flat;
  const sl = eff('warrior_slam', 'normalized_weapon_damage'); if (sl) W.slam.flat = sl.flat;
  const op = eff('warrior_overpower', 'normalized_weapon_damage'); if (op) W.overpower.flat = op.flat;
  const rd = eff('warrior_rend', 'periodic_damage'); if (rd) { W.rend.total = rd.total_damage; W.rend.duration = rd.duration_sec; W.rend.tick = rd.tick_interval_sec; }
  const dw = eff('warrior_death_wish', 'self_buff'); if (dw) { W.deathWish.dmgMult = 1 + dw.physical_damage_done_pct; W.deathWish.duration = dw.duration_sec; }
  const fut = (spells60.warrior.future || []).find((f) => f.name === 'Mortal Strike');
  if (fut) {
    const e = fut.rank.effects.find((x) => x.effect === 121);
    if (e) W.mortalStrike.flat = e.base;
    W.mortalStrike.cost = fut.rank.cost.amount / 10; W.mortalStrike.cd = fut.rank.cooldown_ms / 1000;
  }
  const rk = (spells60.warrior.future || []).find((f) => f.name === 'Recklessness');
  if (rk) W.recklessness.cd = rk.rank.cooldown_ms / 1000;
  return W;
}

const FURY_DEFAULT_BUILD = {
  cruelty: 5, unbridledWrath: 5, dualWieldSpec: 5, flurry: 5, furiousPrecision: 3, improvedHeroicStrike: 0,
  improvedExecute: 2, ragingBlows: 0, recklessSwings: 0, improvedWhirlwind: 0, deathWish: 1, bloodthirst: 1, enrage: 5, improvedBerserkerRage: 2,
  enrageUptime: 0.0,            // Enrage needs incoming damage; 0 = off unless the user enters an expected uptime
  hsRageReserve: 0, useRecklessness: true, useDeathWish: true, executePhase: true,
  // Arms-tree talents of the hybrid Fury builds (2026-11-02): all off in the default build, so the Fury numbers published so far do not move
  deepWounds: 0, impale: 0, angerManagement: 0, improvedRend: 0,   // useRend: unset = on when Improved Rend has points
  rendStanceLock: 1.0,          // Rend needs Battle or Defensive Stance (client flag): each cast is counted as one GCD plus this many seconds of stance change (an estimate, the stance rules of Forever are not modelled)
};
const ARMS_DEFAULT_BUILD = {
  cruelty: 5, unbridledWrath: 5, improvedHeroicStrike: 3, improvedOverpower: 2, angerManagement: 1, deepWounds: 3,
  twoHandSpec: 3, impale: 2, weaponmaster: 5, improvedSlam: 2, improvedExecute: 0,
  mortalStrike: 1, useSlam: true, useRend: true, hsRageReserve: 20, useRecklessness: true, executePhase: true, flurry: 0,
};

// ---- shared helpers ----
function commonSetup(sim, b, W) {
  const mods = sim.mods;
  sim.kitBuild = b;
  sim.player.resource = 'rage';
  mods.critBonus += W.cruelty.critPerRank * (b.cruelty || 0);
  sim.reckAura = sim.addAura({ name: 'Recklessness', duration: W.recklessness.duration, mods: { critBonus: W.recklessness.crit } });
  sim.sRK = sim.addSpell({ name: 'Recklessness', cost: () => 0, cd: W.recklessness.cd });
  sim.sBR = sim.addSpell({ name: 'Bloodrage', cost: () => 0, cd: W.bloodrage.cd });
  sim.sEX = sim.addSpell({ name: 'Execute', cost: () => Math.max(0, W.execute.cost - W.improvedExecute.cost[b.improvedExecute || 0]), cd: 0 });
  sim.hsCost = () => Math.max(0, W.heroicStrike.cost - W.improvedHeroicStrike.costPerRank * (b.improvedHeroicStrike || 0));
  // Lightbreaker's Warplate (Sanctified set 1932, Wowhead Forever text): 2 pieces = Heroic Strike +20 % (Battle / Berserker Stance, the two stances the kits fight in; Cleave and Quick Strike are not simulated);
  // 4 = every Heroic Strike that lands adds a stack (max 5) of +20 % to the next Slam (Whirlwind and Cleave would too: Arms casts neither); 6 = see the Fury kit (needs Deep Wounds)
  const lb = setPieces(sim, 1932); sim.lbSet = { two: lb >= 2, four: lb >= 4, six: lb >= 6 }; sim.slamStacks = 0;
  sim.sHS = sim.addSpell({
    name: 'Heroic Strike', cost: sim.hsCost,
    onSwing(s, sw) {            // replaces the main-hand white swing
      s.spendRage(s.hsCost()); s.entry('Heroic Strike').casts++;
      const o = yellowAttack(s, 'Heroic Strike', () => s.weaponRoll(sw.w) + s.ap() / 14 * sw.w.speed + W.heroicStrike.flat, { dmgMult: s.lbSet.two ? 1.2 : 1 });
      if (s.lbSet.four && o !== 'miss' && o !== 'dodge') s.slamStacks = Math.min(5, s.slamStacks + 1);
    },
  });
}

// Bloodrage + Execute + Recklessness handled the same way in both kits.
function offGcd(sim, W) {
  const now = sim.now;
  const b = sim.kitBuild;
  if (b && b.improvedBerserkerRage > 0) {
    sim.sBZ = sim.sBZ || sim.addSpell({ name: 'Berserker Rage', cost: () => 0, cd: W.berserkerRage.cd });
    if (now >= sim.sBZ.readyAt) { sim.sBZ.readyAt = now + W.berserkerRage.cd; sim.entry('Berserker Rage').casts++; sim.gainRage(W.improvedBerserkerRage.ragePerRank * b.improvedBerserkerRage); }
  }
  if (now >= sim.sBR.readyAt) {
    sim.sBR.readyAt = now + W.bloodrage.cd; sim.entry('Bloodrage').casts++;
    sim.gainRage(W.bloodrage.immediate);
    const ticks = W.bloodrage.overTimeSec;
    for (let i = 1; i <= ticks; i++) sim.schedule(i, () => sim.gainRage(W.bloodrage.overTime / ticks));
  }
}

function executePhase(sim, W) {
  if (!sim.canCast(sim.sEX)) return null;
  return castGcd(sim, sim.sEX, () => {
    sim.spendRage(sim.sEX.cost());
    const extra = sim.rage; sim.rage = 0;
    yellowAttack(sim, 'Execute', () => W.execute.base + W.execute.perRage * extra);
  });
}

// =============================== FURY ===============================
function furyKit(build = {}, data = null) {
  const b = Object.assign({}, FURY_DEFAULT_BUILD, build), W = warriorFromData(data);
  if (b.useRend === undefined) b.useRend = (b.improvedRend || 0) > 0;
  return {
    name: 'warrior_fury', build: b, W,
    setup(sim) {
      commonSetup(sim, b, W);
      const mods = sim.mods;
      mods.critBonus += 0.03;   // Berserker Stance passive (client spell 7381, aura 290 = +3 % crit chance), the stance the Fury preset of WoWSims Forever fights in
      if (sim.player.dualWield) {
        mods.ohDmgBonus = W.dualWieldSpec.ohDmgPerRank * b.dualWieldSpec;
        mods.ohRageMult = 1 + W.dualWieldSpec.ohRagePerRank * b.dualWieldSpec;
        mods.ohHitBonus = W.furiousPrecision.ohHit[b.furiousPrecision || 0];
      }
      if (b.enrage > 0 && b.enrageUptime > 0) mods.dmgMult *= 1 + W.enrage.dmgPerRank * b.enrage * b.enrageUptime;
      const twoHanded = !sim.player.dualWield && sim.player.weapons[0] && sim.player.weapons[0].twoHand;
      sim._norm = twoHanded ? W.whirlwind.normSpeed2H : W.whirlwind.normSpeed1H;
      sim.twoHanded = twoHanded;

      sim.deathWishAura = sim.addAura({ name: 'Death Wish', duration: W.deathWish.duration, mods: { dmgMult: W.deathWish.dmgMult } });
      sim.flurryAura = sim.addAura({ name: 'Flurry', duration: W.flurry.expire, mods: { hasteMult: 1 + W.flurry.perRank * b.flurry } });
      sim.flurryAura.charges = 0;
      sim.sBT = sim.addSpell({ name: 'Bloodthirst', cost: () => W.bloodthirst.cost, cd: W.bloodthirst.cd });
      const wwCost = () => W.whirlwind.cost - (b.ragingBlows ? W.ragingBlows.whirlwindCost : 0);
      sim.sWW = sim.addSpell({ name: 'Whirlwind', cost: wwCost, cd: W.whirlwind.cd - W.improvedWhirlwind.cdPerRank * (b.improvedWhirlwind || 0) });
      if (b.recklessSwings) {
        sim.sRS = sim.addSpell({ name: 'Reckless Swings', cost: () => 0, cd: W.recklessSwings.cd });
        sim.rsAura = sim.addAura({ name: 'Reckless Swings', duration: W.recklessSwings.dur }); sim.rsAura.charges = 0;
      }
      sim.sDW = sim.addSpell({ name: 'Death Wish', cost: () => W.deathWish.cost, cd: W.deathWish.cd });
      // Arms-tree talents of hybrid Fury builds. Impale only raises the crit damage of abilities (talent text), not of white swings.
      if (b.impale) sim.abilityCritDmg = (sim.abilityCritDmg || 0) + W.impale.critDmgPerRank * b.impale;
      if (b.deepWounds && sim.player.weapons[0]) {
        const mh0 = sim.player.weapons[0], applyDeepWounds = makeDeepWounds(sim, (mh0.min + mh0.max) / 2, W.deepWounds.pctPerRank * b.deepWounds, sim.lbSet.six ? () => { sim.sWW.readyAt = Math.max(sim.now, sim.sWW.readyAt - 3); } : undefined);      // set bonus (6): each Deep Wounds tick shortens the Whirlwind cooldown by 3 s
        sim.dwActive = applyDeepWounds.active;
        sim.procs.push((s, outcome, source, isOH) => { if (outcome === 'crit' && !isOH) applyDeepWounds(); });      // main-hand crits only, as in the Arms kit
      }
      if (b.angerManagement) {
        const tick = () => { sim.gainRage(W.angerManagement.amount); sim.schedule(W.angerManagement.interval, tick); };
        sim.schedule(W.angerManagement.interval, tick);
      }
      if (b.useRend) { sim.sRD = sim.addSpell({ name: 'Rend', cost: () => W.rend.cost, cd: 0 }); sim.rendEndsAt = -1; }

      const consume = (s) => { const a = s.flurryAura; if (a.active && --a.charges <= 0) a.expire(); };
      sim.procs.push((s, outcome, source, isOH, isWhite) => {
        if (isWhite) consume(s);
        if (outcome === 'miss' || outcome === 'dodge') return;
        if (isWhite && s.rsAura && s.rsAura.active) { s.gainRage(W.recklessSwings.rage); if (--s.rsAura.charges <= 0) s.rsAura.expire(); }      // each landed auto attack of the window
        if (outcome === 'crit' && b.flurry > 0) { s.flurryAura.charges = W.flurry.charges; s.flurryAura.apply(1); }
        if (isWhite && b.unbridledWrath > 0 && s.rng() < W.unbridledWrath.chancePerRank * b.unbridledWrath) s.gainRage(1);   // build 70425: no more 2 Rage with a two-hander
      });
    },
    rotate(sim) {
      const now = sim.now;
      offGcd(sim, W);
      const gcdLeft = Math.max(0, sim.gcdReadyAt - now);
      if (gcdLeft > 0) return gcdLeft;
      if (b.useDeathWish && b.deathWish && sim.canCast(sim.sDW)) return castGcd(sim, sim.sDW, () => { sim.spendRage(W.deathWish.cost); sim.deathWishAura.apply(); });
      if (b.useRecklessness && now >= sim.sRK.readyAt) return castGcd(sim, sim.sRK, () => sim.reckAura.apply());
      if (b.bloodthirst && sim.canCast(sim.sBT)) return castGcd(sim, sim.sBT, () => {
        sim.spendRage(W.bloodthirst.cost);
        yellowAttack(sim, 'Bloodthirst', () => sim.ap() * W.bloodthirst.apCoeff + W.bloodthirst.flat);
      });
      // Rend (hybrid builds only): after Bloodthirst, kept up outside the execute phase, same damage as the Arms kit (client row + 2 % AP per tick, Improved Rend on top)
      if (b.useRend && !(b.executePhase && sim.inExecute()) && now >= sim.rendEndsAt - 1.5 && sim.canCast(sim.sRD)) return castGcd(sim, sim.sRD, () => {
        sim.spendRage(W.rend.cost); sim.rendEndsAt = now + W.rend.duration;
        const ticks = Math.round(W.rend.duration / W.rend.tick), my = sim.rendEndsAt;
        const per = (W.rend.total / ticks + 0.02 * sim.ap()) * (1 + W.improvedRend.bleedPerRank * (b.improvedRend || 0));
        for (let i = 1; i <= ticks; i++) sim.schedule(i * W.rend.tick, () => { if (sim.rendEndsAt === my) sim.record('Rend', per * sim.mods.dmgMult, 'hit'); });
      }, 1.5 + (b.rendStanceLock || 0));
      if (b.useWhirlwind !== false && (!b.bloodthirst || sim.sBT.readyAt - now >= 1.5) && sim.canCast(sim.sWW)) return castGcd(sim, sim.sWW, () => {   // their APL: Whirlwind when Bloodthirst is 1.5 s or more from ready
        sim.spendRage(sim.sWW.cost());
        const mh = sim.player.weapons[0];
        const wwMult = sim.lbSet.six && sim.dwActive && sim.dwActive() ? 2 : 1;      // set bonus (6): +100 % against a target with Deep Wounds
        yellowAttack(sim, 'Whirlwind', () => sim.weaponRoll(mh) + sim.ap() / 14 * sim._norm + W.whirlwind.flat, { dmgMult: wwMult });
        // client tooltip of Whirlwind (spell 1680): "weapon damage from both melee weapons"; WoWSims Forever strikes with the off-hand too (off-hand halved, Dual Wield Specialization on top)
        const oh = sim.player.dualWield && sim.player.weapons[1];
        if (oh) yellowAttack(sim, 'Whirlwind (off-hand)', () => (sim.weaponRoll(oh) + sim.ap() / 14 * sim._norm + W.whirlwind.flat) * 0.5 * (1 + (sim.mods.ohDmgBonus || 0)), { dmgMult: wwMult });
      });
      // their Fury APL order: Death Wish, Recklessness, Bloodthirst, Whirlwind, then Execute in the execute phase, then Heroic Strike
      if (b.executePhase && sim.inExecute()) { const w = executePhase(sim, W); if (w !== null) return w; }
      // their Fury APL (rules 21 and 22): queue Heroic Strike at 40 rage outside the execute phase, and at more than 60 rage in any phase
      const exec = b.executePhase && sim.inExecute();
      const hsAt = b.hsRageReserve >= 900 ? Infinity : (exec ? 60.001 : 40);
      if (!sim.mhQueued && sim.rage >= Math.max(sim.sHS.cost(), hsAt) && sim.player.weapons.length) sim.mhQueued = sim.sHS;
      // their Fury APL: Reckless Swings sits below every damage ability (it costs 25 % of base health, which the simulator does not track)
      if (sim.sRS && now >= sim.sRS.readyAt) return castGcd(sim, sim.sRS, () => { sim.rsAura.charges = W.recklessSwings.charges; sim.rsAura.apply(); }, W.recklessSwings.gcd);
      return Math.max(0.05, Math.min(sim.sBT.readyAt, sim.sWW.readyAt, sim.sDW.readyAt, sim.sBR.readyAt, sim.sRS ? sim.sRS.readyAt : Infinity) - now);
    },
  };
}

// =============================== ARMS ===============================
function armsKit(build = {}, data = null) {
  const b = Object.assign({}, ARMS_DEFAULT_BUILD, build), W = warriorFromData(data);
  return {
    name: 'warrior_arms', build: b, W,
    setup(sim) {
      commonSetup(sim, b, W);
      const mods = sim.mods, mh = sim.player.weapons[0] || {};
      sim.twoHanded = !!mh.twoHand;
      if (sim.twoHanded) mods.dmgMult *= 1 + W.twoHandSpec.dmgPerRank * b.twoHandSpec;
      mods.critDmgBonus += W.impale.critDmgPerRank * b.impale;
      // Weaponmaster (Forever): axe/polearm +5% crit; mace/staff ignore 15% armor; sword 5% extra attack.
      if (b.weaponmaster) {
        const t = mh.type || '', r = b.weaponmaster, wm = W.weaponmaster;
        if (/axe|polearm/.test(t)) mods.critBonus += wm.axeCritPerRank * r;
        if (/mace|staff/.test(t)) sim.dr = sim.dr * (1 - wm.maceArmorPerRank * r);   // approximation: x% less armor mitigation
        sim.swordExtraAttack = /sword/.test(t) ? wm.swordExtraAttackPerRank * r : 0;
      }
      if (b.enrage > 0 && b.enrageUptime > 0) mods.dmgMult *= 1 + W.enrage.dmgPerRank * b.enrage * b.enrageUptime;
      sim.sMS = sim.addSpell({ name: 'Mortal Strike', cost: () => W.mortalStrike.cost, cd: W.mortalStrike.cd });
      sim.sOP = sim.addSpell({ name: 'Overpower', cost: () => W.overpower.cost, cd: W.overpower.cd });
      sim.sSL = sim.addSpell({ name: 'Slam', cost: () => W.slam.cost, cd: Math.max(0, W.slam.cd - W.improvedSlam.cdReduction[Math.min(2, b.improvedSlam || 0)]) });
      sim.sRD = sim.addSpell({ name: 'Rend', cost: () => W.rend.cost, cd: 0 });
      sim.rendEndsAt = -1;
      sim.slamUntil = -1;
      // Deep Wounds: see makeDeepWounds (Forever rolling bleed)
      const applyDeepWounds = makeDeepWounds(sim, (mh.min + mh.max) / 2, W.deepWounds.pctPerRank * b.deepWounds);
      sim.procs.push((s, outcome, source, isOH, isWhite) => {
        if (outcome === 'miss' || outcome === 'dodge') return;
        if (outcome === 'crit' && b.deepWounds > 0) applyDeepWounds();
        if (b.bloodthrill && !isOH && (isWhite || source === 'Heroic Strike') && s.now < s.rendEndsAt && s.rng() < 0.10 * b.bloodthrill) s.overpowerUntil = s.now + 6;   // Bloodthrill (notes 3 Nov 2026): 10% / 20% at two ranks (4% per rank at five ranks before), Overpower usable for 6 s
        if (isWhite && b.unbridledWrath > 0 && s.rng() < W.unbridledWrath.chancePerRank * b.unbridledWrath) s.gainRage(1);   // build 70425: no more 2 Rage with a two-hander
        if (isWhite && s.swordExtraAttack && outcome !== 'glance' && s.rng() < s.swordExtraAttack) s.whiteAttack(s.swings[0]);
      });
      if (b.angerManagement) {
        const tick = () => { sim.gainRage(W.angerManagement.amount); sim.schedule(W.angerManagement.interval, tick); };
        sim.schedule(W.angerManagement.interval, tick);
      }
    },
    rotate(sim) {
      const now = sim.now, mh = sim.player.weapons[0], norm = sim.twoHanded ? W.whirlwind.normSpeed2H : 2.4;
      offGcd(sim, W);
      const gcdLeft = Math.max(0, sim.gcdReadyAt - now);
      if (gcdLeft > 0) return gcdLeft;
      const exec = b.executePhase && sim.inExecute();
      // priority of the Arms APL of WoWSims Forever (single target, Battle Stance): Recklessness, Rend (not in the execute phase), Overpower, Mortal Strike, Spearing Strike, Slam, Execute, Heroic Strike at 90 rage
      if (b.useRecklessness && now >= sim.sRK.readyAt) return castGcd(sim, sim.sRK, () => sim.reckAura.apply());
      if (b.useRend && (b.bloodthrill > 0 || b.rendAlways) && !exec && now >= sim.rendEndsAt - 1.5 && sim.canCast(sim.sRD)) return castGcd(sim, sim.sRD, () => {
        sim.spendRage(W.rend.cost); sim.rendEndsAt = now + W.rend.duration;
        const ticks = Math.round(W.rend.duration / W.rend.tick), my = sim.rendEndsAt;
        // client row of Rend rank 7: 21 per tick + 2 % of attack power per tick (APCoef 0.02), Improved Rend on top
        const per = (W.rend.total / ticks + 0.02 * sim.ap()) * (1 + W.improvedRend.bleedPerRank * (b.improvedRend || 0));
        for (let i = 1; i <= ticks; i++) sim.schedule(i * W.rend.tick, () => { if (sim.rendEndsAt === my) sim.record('Rend', per * sim.mods.dmgMult, 'hit'); });
      });
      if (b.useOverpower !== false && now <= sim.overpowerUntil && sim.canCast(sim.sOP)) return castGcd(sim, sim.sOP, () => {
        sim.spendRage(W.overpower.cost); sim.overpowerUntil = -1;
        yellowAttack(sim, 'Overpower', () => sim.weaponRoll(mh) + sim.ap() / 14 * norm + W.overpower.flat,
          { canDodge: false, bonusCrit: W.improvedOverpower.critPerRank * (b.improvedOverpower || 0) });
      });
      if (b.mortalStrike && sim.canCast(sim.sMS)) return castGcd(sim, sim.sMS, () => {
        sim.spendRage(W.mortalStrike.cost);
        yellowAttack(sim, 'Mortal Strike', () => sim.weaponRoll(mh) + sim.ap() / 14 * W.mortalStrike.normSpeed2H + W.mortalStrike.flat);
      });
      // Spearing Strike (talent, client spell 1310222): 15 rage, 20 s cooldown, 40 % of the normalized weapon damage
      if (b.spearingStrike && !exec) {
        sim.sSP = sim.sSP || sim.addSpell({ name: 'Spearing Strike', cost: () => 15, cd: 20 });
        if (sim.canCast(sim.sSP)) return castGcd(sim, sim.sSP, () => {
          sim.spendRage(15);
          yellowAttack(sim, 'Spearing Strike', () => 0.4 * (sim.weaponRoll(mh) + sim.ap() / 14 * norm));
        });
      }
      // Slam: a cast that resets the swing timer; only worth it right after the main-hand swing (weaving).
      if (b.useSlam && !exec && sim.canCast(sim.sSL) && sim.swings[0] && sim.swings[0].next - now > mh.speed * 0.55) {
        const cast = Math.max(0.1, W.slam.cast - W.improvedSlam.castReductionPerRank * (b.improvedSlam || 0));
        return castGcd(sim, sim.sSL, () => {
          sim.spendRage(W.slam.cost);
          const stacks = sim.slamStacks; sim.slamStacks = 0;
          yellowAttack(sim, 'Slam', () => sim.weaponRoll(mh) + sim.ap() / 14 * norm + W.slam.flat, { dmgMult: 1 + 0.2 * stacks });
          // the swing timer restarts after the cast (Improved Slam removes this penalty)
          if (!(b.improvedSlam >= 2)) sim._scheduleSwing(sim.swings[0], cast + mh.speed / sim.hasteMult());
        });
      }
      if (exec) { const w = executePhase(sim, W); if (w !== null) return w; }
      const hsAt = b.hsRageReserve >= 900 ? Infinity : 90;
      if (!sim.mhQueued && !exec && sim.rage >= Math.max(sim.sHS.cost(), hsAt) && mh) sim.mhQueued = sim.sHS;
      return Math.max(0.05, Math.min(sim.sMS.readyAt, sim.sBR.readyAt, sim.overpowerUntil > now ? sim.sOP.readyAt : Infinity) - now);
    },
  };
}

// ---- rogue.js ----
// Rogue kit (Combat / Assassination / Subtlety share one single-target rotation; the specs differ by
// talents and by the builder they use). Numbers are WoW: Forever's own where we have them (glossary at
// level 60 in data/spells60.json, talent tooltips in data/talents.json); ASSUMED = Classic value kept
// until Forever's table is sourced. Poisons: Forever has no poison table yet, so the damage, proc chances
// and the spell-hit roll are Classic 1.12 values (ASSUMED); only the talent effects come from Forever
// (Improved Poisons, Vile Poisons, Malice on poisons, Mutilate vs poisoned). Not modeled: poison charges,
// Venom, Improved Kidney Shot.

const ROGUE = {
  sinisterStrike: { cost: 45, flat: 68, pct: 1.0 },
  backstab: { cost: 60, flat: 140, pct: 1.5 },
  eviscerate: { cost: 35, table: { 1: [224, 332], 2: [394, 502], 3: [564, 672], 4: [734, 842], 5: [904, 1012] } },
  sliceAndDice: { cost: 25, base: 6, perPoint: 3, haste: 1.2 },
  hemorrhage: { cost: 35, pct: 1.0, pctDagger: 1.45 },          // cost ASSUMED (Classic); damage from the Forever talent tooltip
  mutilate: { cost: 60, pct: 0.90, flat: 67, cp: 2 },      // notes 3 Nov 2026: 90% weapon damage (75% before); the flat part was raised too, by an amount the notes do not give (kept)
  shank: { cost: 5, cd: 10, pct: 0.5, energy: 25 },            // notes 3 Nov 2026: Shank (level 24, rank 2 at level 44): 5 energy, 10 s cooldown, off hand, 50% weapon damage, +25 energy at rank 2, cannot miss; ASSUMED: it uses the 1 s global cooldown
  // launch trees (WoWSims Forever sim/rogue: spells 1329284, 1329286, 1329265, 1328826, 1316709/1325758, 11275, 1329256, 16511)
  flashOfSteel: { energyPerRank: 3, cdPerRank: 0.4 }, bootKnife: { chancePerRank: 0.2, points: 2 }, composure: { perRank: 5 }, poised: { cost: 10 },
  deathMark: { cost: 25, cd: 10, dur: 6, rate: 0.12, capBase: 156, capPerPoint: 245, capAp: 0.04, coup: [1, 1.07, 1.13, 1.20] },      // stores 12 % per combo point of what the rogue deals (x2 for Rupture and Garrote), pays out after 6 s up to a cap
  rupture: { cost: 25, base: 35, perPoint: 4.73, apByPoint: [0, 0.01, 0.02, 0.03, 0.03, 0.03], period: 2, baseDur: 6, splatter: 6 },      // rank 6: 3 ticks + 1 per combo point, bleed (no armor), +6 s with Blood Splatter
  hemorrhageDebuff: { taken: 1.15, dur: 15 },      // Hemorrhage: +15 % damage taken from the rogue's Rupture and Hemorrhage for 15 s
  venom: { dmg: 1.3, chance: 0.2, dur: 6 },                    // Venom (notes 3 Nov 2026): after Shank, +30% poison damage and +20% chance to apply poisons for 6 s         // client table + talent tooltip
  bladeFlurry: { cost: 25, cd: 120, duration: 15, haste: 1.2 },  // cost/cooldown ASSUMED (Classic)
  adrenalineRush: { cd: 300, duration: 15, regenMult: 2 },      // cooldown ASSUMED (Classic)
  coldBlood: { cd: 180 },                                       // cooldown ASSUMED (Classic)
  energy: { cap: 100, tick: 0.1, perTick: 1 },      // Forever core/energy.go: one energy every 0.1 s (same average as 20 per 2 s, no waiting for a big tick)
  normSpeed: { other: 2.4, dagger: 1.7 },                       // Classic weapon-speed normalization (ASSUMED)
  // talents (per rank, from the Forever tooltips)
  improvedSinisterStrike: { costByRank: [0, 3, 5] }, improvedEviscerate: { byRank: [0, 0.07, 0.13, 0.20] }, flawlessExecution: { cost: 15 },      // launch trees: Efficient Strikes -3 / -5 energy on Sinister Strike, Coup de Grace +7 / 13 / 20 % Eviscerate (spells 13732, 14162)
  aggression: { perRank: 0.05 }, malice: { critPerRank: 0.01 }, lethality: { critDmgPerRank: 0.10 },      // notes 3 Nov 2026: Aggression 5/10/15% (Sinister Strike and Eviscerate only), Lethality 10/20% (2 ranks), Flawless Execution -15 energy
  precision: { hitPerRank: 0.01 }, dualWieldSpec: { ohPerRank: 0.25 }, relentlessStrikes: { chancePerCp: 0.04, energy: 25 },      // Dual Wield Specialization +25% / +50% off-hand damage (2 ranks); Relentless Strikes 4% per rank per combo point (5 ranks)
  ruthlessness: { perRank: 0.2 }, sealFate: { perRank: 0.33 }, vigor: { perRank: 5 }, improvedSliceAndDice: { perRank: 0.15 },
  hackAndSlash: { perRank: 0.01, armorPerRank: 0.03 }, weaponExpertise: { dodgePerRank: 0.01 },
  opportunity: { perRank: 0.04 }, quietus: { perRank: 0.02, below: 0.35 }, serratedBlades: { armorPerRank: 0.03 },
  puncturingWounds: { bsCritPerRank: 0.10, mutCritPerRank: 0.05 },
  // poisons: Classic 1.12 rank VII / V (ASSUMED). Nature damage: no armor, no AP scaling, 1.5x on crit, resisted like a spell.
  poison: { resist: 0.17, critMult: 1.5, mutilateBonus: 1.2 },
  instantPoison: { min: 75.8, max: 100.2, chance: 0.20, apCoeff: 0.01 },      // notes 3 Nov 2026: attack power coefficient 0.01 (0.005 before);      // Forever Instant Poison VI: 88 +-13.8 % + 0.5 % of attack power (was Classic 146-194)
  deadlyPoison: { total: 92, duration: 12, tick: 3, maxStacks: 5, chance: 0.30, apTotal: 0.009 },      // notes 3 Nov 2026: coefficient doubled (0.0045 before)
   //      // Forever Deadly Poison V: 23 a tick x 4 + 0.45 % of attack power in all, per stack (was Classic 136)
  improvedPoisons: { chancePerRank: 0.02 }, vilePoisons: { dmgPerRank: 0.04 },
};

const ROGUE_DEFAULT_BUILD = {
  improvedSinisterStrike: 2, improvedEviscerate: 3, precision: 3, dualWieldSpec: 2, flawlessExecution: 1, bladeFlurry: 1, hackAndSlash: 5,
  flashOfSteel: 0, bootKnife: 0, composure: 0, deathMark: 0, bloodSplatter: 0,
  weaponExpertise: 2, aggression: 3, adrenalineRush: 1, malice: 5, lethality: 2, ruthlessness: 3, relentlessStrikes: 5, venom: 0, useShank: true, improvedSliceAndDice: 3,
  sealFate: 0, vigor: 0, coldBlood: 0, mutilate: 0, hemorrhage: 0, opportunity: 0, quietus: 0, serratedBlades: 0, puncturingWounds: 0,
  improvedPoisons: 0, vilePoisons: 0, mhPoison: 'instant', ohPoison: 'deadly',   // 'instant' | 'deadly' | 'none'
  builder: 'auto', useCooldowns: true,
};

function rogueKit(build = {}, data = null) {
  const b = Object.assign({}, ROGUE_DEFAULT_BUILD, build), R = JSON.parse(JSON.stringify(ROGUE));
  const a = data && data.rogue && data.rogue.abilities;
  if (a) {
    const ss = a.rogue_sinister_strike, bs = a.rogue_backstab, ev = a.rogue_eviscerate, sd = a.rogue_slice_and_dice;
    const nw = (x) => (x && x.effects || []).find((e) => e.kind === 'normalized_weapon_damage');
    if (nw(ss)) { R.sinisterStrike.flat = nw(ss).flat; R.sinisterStrike.pct = nw(ss).pct; R.sinisterStrike.cost = ss.resource_cost.energy; }
    if (nw(bs)) { R.backstab.flat = nw(bs).flat; R.backstab.pct = nw(bs).pct; R.backstab.cost = bs.resource_cost.energy; }
    const et = ev && ev.effects.find((e) => e.table); if (et) { R.eviscerate.table = et.table; R.eviscerate.cost = ev.resource_cost.energy; }
    const st = sd && sd.effects.find((e) => e.base !== undefined); if (st) { R.sliceAndDice.base = st.base; R.sliceAndDice.perPoint = st.per_point; R.sliceAndDice.cost = sd.resource_cost.energy; }
    const mu = (data.rogue.future || []).find((f) => f.name === 'Mutilate'); if (mu) R.mutilate.cost = mu.rank.cost.amount;
  }
  // Class tuning live Mon 7 Dec 2026 (Wowhead news 384100, "Rogue Buffs and Tank Threat Changes"): all specs Eviscerate +11 %, Deadly Poison +35 %, Instant Poison +20 %, Rupture +18 % (Garrote too, not in this kit);
  // Mutilate 100 % weapon damage (90 %) and +50 % vs poisoned targets (20 %); Aggression 10/20/30 % (5/10/15); Hemorrhage 145 % weapon damage (100), 210 % with a dagger (145), and +40 % to Rupture (15 %);
  // Death Mark stored-damage cap +50 %. Not simulated: Boot Knife's -10 energy on the next finisher.
  {
    R.eviscerate.table = Object.fromEntries(Object.entries(R.eviscerate.table).map(([k, v]) => [k, v.map((x) => x * 1.11)]));      // a new object: the table may be the shared client data
    R.deadlyPoison.total *= 1.35; R.deadlyPoison.apTotal *= 1.35; R.instantPoison.min *= 1.2; R.instantPoison.max *= 1.2; R.instantPoison.apCoeff *= 1.2;
    R.rupture.base *= 1.18; R.rupture.perPoint *= 1.18; R.rupture.apByPoint = R.rupture.apByPoint.map((v) => v * 1.18);
    R.mutilate.pct = 1.0; R.poison.mutilateBonus = 1.5; R.aggression.perRank = 0.10;
    R.hemorrhage.pct = 1.45; R.hemorrhage.pctDagger = 2.10; R.hemorrhageDebuff.taken = 1.40;
    R.deathMark.capBase *= 1.5; R.deathMark.capPerPoint *= 1.5; R.deathMark.capAp *= 1.5;
  }
  return {
    name: 'rogue', build: b, R,
    setup(sim) {
      sim.player.resource = 'energy'; sim.kitBuild = b;
      // Duskwraith Armor (Sanctified set 1934, bonuses read from Wowhead Forever): 2 pieces = +20 % per poison / bleed on the target (max 60 %) on the builders (Deadly Poison and Rupture count; Instant Poison is a hit, not an effect;
      // "Just a Flesh Wound" is taken as inactive); 4 = poison and auto-attack crits give a combo point 10 % of the time; 6 = Eviscerate +50 % (Ambush, Crimson Tempest and Envenom are not simulated)
      const dw = setPieces(sim, 1934); sim.dwSet = { two: dw >= 2, four: dw >= 4, six: dw >= 6 };
      const mods = sim.mods, mh = sim.player.weapons[0] || {}, oh = sim.player.weapons[1];
      sim.rageCap = R.energy.cap + R.vigor.perRank * (b.vigor || 0);
      mods.critBonus += R.malice.critPerRank * b.malice;
      mods.hitBonus += R.precision.hitPerRank * b.precision;
      mods.ohDmgBonus = R.dualWieldSpec.ohPerRank * b.dualWieldSpec;
      sim.table.dodge = Math.max(0, sim.table.dodge - R.weaponExpertise.dodgePerRank * b.weaponExpertise);
      const type = mh.type || '';
      sim.dagger = /dagger/.test(type);
      const ohType = (oh && oh.type) || '';
      if (b.hackAndSlash) {      // per hand (Forever talents_combat.go): dagger/fist crit on that hand's attacks, mace armor ignore from either hand, sword/axe extra attacks from either hand
        if (/dagger|fist/.test(type)) mods.mhCritBonus = (mods.mhCritBonus || 0) + R.hackAndSlash.perRank * b.hackAndSlash;
        if (/dagger|fist/.test(ohType)) mods.ohCritBonus = (mods.ohCritBonus || 0) + R.hackAndSlash.perRank * b.hackAndSlash;
        if (/mace/.test(type) || /mace/.test(ohType)) sim.dr *= 1 - R.hackAndSlash.armorPerRank * b.hackAndSlash;
      }
      if (b.serratedBlades) sim.dr *= 1 - R.serratedBlades.armorPerRank * b.serratedBlades;
      sim.extraAttackMH = /sword|axe/.test(type), sim.extraAttackOH = /sword|axe/.test(ohType);
      sim.extraAttack = (sim.extraAttackMH || sim.extraAttackOH ? R.hackAndSlash.perRank * b.hackAndSlash : 0); sim.extraIcd = 0.2; sim.extraReady = 0;
      sim.cp = 0; sim.cbReady = false; sim.arUntil = -1;
      sim.sndAura = sim.addAura({ name: 'Slice and Dice', duration: 30, mods: { hasteMult: R.sliceAndDice.haste } });
      sim.bfAura = sim.addAura({ name: 'Blade Flurry', duration: R.bladeFlurry.duration, mods: { hasteMult: R.bladeFlurry.haste } });
      sim.arAura = sim.addAura({ name: 'Adrenaline Rush', duration: R.adrenalineRush.duration });
      sim.sBF = sim.addSpell({ name: 'Blade Flurry', cost: () => R.bladeFlurry.cost, cd: R.bladeFlurry.cd });
      sim.sAR = sim.addSpell({ name: 'Adrenaline Rush', cost: () => 0, cd: R.adrenalineRush.cd });
      sim.sCB = sim.addSpell({ name: 'Cold Blood', cost: () => 0, cd: R.coldBlood.cd });
      sim.cost = {
        ss: () => Math.max(0, R.sinisterStrike.cost - R.improvedSinisterStrike.costByRank[b.improvedSinisterStrike || 0]),
        bs: () => R.backstab.cost, hemo: () => Math.max(0, R.hemorrhage.cost - R.improvedSinisterStrike.costByRank[b.improvedSinisterStrike || 0]), mut: () => R.mutilate.cost,
        ev: () => Math.max(0, R.eviscerate.cost - (b.flawlessExecution ? R.flawlessExecution.cost : 0)), snd: () => R.sliceAndDice.cost,
      };
      sim.procs.push((s, outcome, source, isOH, isWhite) => {
        if (outcome === 'miss' || outcome === 'dodge') return;
        if (sim.extraAttack && outcome !== 'glance' && (isOH ? sim.extraAttackOH : sim.extraAttackMH) && s.now >= sim.extraReady && s.rng() < sim.extraAttack) { sim.extraReady = s.now + sim.extraIcd; s.whiteAttack(s.swings[0]); }      // any landed hit of a sword/axe hand, 0.2 s ICD
      });
      // Poised (passive 1328825): at full energy and out of combat the first ability costs 10 less, 5 / 10 more with Composure: the energy comes back on the first spend
      sim.poisedCharge = R.poised.cost + R.composure.perRank * (b.composure || 0);
      const spend0 = sim.spendRage.bind(sim);
      sim.spendRage = (x) => { spend0(x); if (sim.poisedCharge && x > 0) { sim.gainRage(Math.min(x, sim.poisedCharge)); sim.poisedCharge = 0; } };
      // Death Mark storage: every damage point the rogue deals to the target while the mark runs (twice the share for Rupture and Garrote)
      sim.recordHook = (src, amt) => {
        const d = sim.dm; if (!d || sim.now > d.ends + 1e-9 || src === 'Death Mark') return;
        d.stored += amt * R.deathMark.rate * d.cp * R.deathMark.coup[b.improvedEviscerate || 0] * (src === 'Rupture' || src === 'Garrote' ? 2 : 1);
      };
      // poisons: each landed weapon hit may apply the poison on that weapon
      const dk = sim.deadly = { stacks: 0, endsAt: 0, ticking: false };
      const pmult = () => (1 + R.vilePoisons.dmgPerRank * b.vilePoisons) * sim.mods.spellDmgMult * (b.venom && sim.now < (sim.venomUntil || 0) ? R.venom.dmg : 1);
      const pcrit = () => Math.min(1, Math.max(0, sim.stats.racialCrit || 0));      // poisons are spells: the rogue's spell crit is the racial only
      const pdmg = (name, base) => {
        const crit = sim.rng() < pcrit();
        const d = base * pmult() * (crit ? 1 + (R.poison.critMult - 1) * (1 + (sim.player.racialCritDmg || 0)) : 1);
        sim.record(name, d, crit ? 'crit' : 'hit');
        if (crit && sim.dwSet.four && sim.rng() < 0.10) sim.cp = Math.min(5, sim.cp + 1);      // set bonus (4)
      };
      const dkTick = () => {
        if (sim.now > dk.endsAt + 1e-9) { dk.stacks = 0; dk.ticking = false; return; }
        pdmg('Deadly Poison', dk.stacks * (R.deadlyPoison.total / (R.deadlyPoison.duration / R.deadlyPoison.tick) + R.deadlyPoison.apTotal * sim.ap() / (R.deadlyPoison.duration / R.deadlyPoison.tick)));
        sim.schedule(R.deadlyPoison.tick, dkTick);
      };
      const applyPoison = (kind) => {
        const p = kind === 'deadly' ? R.deadlyPoison : R.instantPoison;
        if (sim.rng() >= p.chance + R.improvedPoisons.chancePerRank * b.improvedPoisons + (b.venom && sim.now < (sim.venomUntil || 0) ? R.venom.chance : 0)) return;
        const name = kind === 'deadly' ? 'Deadly Poison' : 'Instant Poison';
        sim.entry(name).casts++;
        if (sim.rng() < Math.max(0, R.poison.resist - sim.hitFrac())) { sim.entry(name).misses++; return; }      // the rogue's hit chance counts as spell hit (Forever: miss 17 % - hit)
        if (kind === 'instant') { pdmg(name, p.min + (p.max - p.min) * sim.rng() + p.apCoeff * sim.ap()); return; }
        dk.stacks = Math.min(p.maxStacks, dk.stacks + 1); dk.endsAt = sim.now + p.duration;
        if (!dk.ticking) { dk.ticking = true; sim.schedule(p.tick, dkTick); }
      };
      sim.procs.push((s, outcome, source, isOH, isWhite) => {
        if (outcome === 'miss' || outcome === 'dodge') return;
        if (isWhite && outcome === 'crit' && sim.dwSet.four && s.rng() < 0.10) s.cp = Math.min(5, s.cp + 1);      // set bonus (4): auto-attack crit
        if (source === 'Eviscerate') return;
        const kind = isOH ? b.ohPoison : b.mhPoison;
        if (kind === 'instant' || kind === 'deadly') applyPoison(kind);
        if (source === 'Mutilate' && b.ohPoison !== 'none' && b.ohPoison !== undefined) applyPoison(b.ohPoison);   // Mutilate hits both weapons
      });
      // energy: +20 every 2 s, doubled by Adrenaline Rush
      const tick = () => { sim.gainRage(R.energy.perTick * (sim.arAura.active ? R.adrenalineRush.regenMult : 1)); sim.nextTick = sim.now + R.energy.tick; sim.schedule(R.energy.tick, tick); };
      sim.nextTick = R.energy.tick; sim.schedule(R.energy.tick, tick);
    },
    start(sim) { sim.rage = sim.rageCap; },
    rotate(sim) {
      const now = sim.now, mh = sim.player.weapons[0], oh = sim.player.weapons[1];
      const gcdLeft = Math.max(0, sim.gcdReadyAt - now);
      const GCD = 1.0, energy = sim.rage;
      const nextTickWait = Math.max(0.05, sim.nextTick - now);
      // choose the builder
      const builder = (() => {
        if (b.builder && b.builder !== 'auto') return b.builder;
        if (b.mutilate && sim.dagger && oh && /dagger/.test(oh.type || '')) return 'mutilate';
        if (b.hemorrhage && b.deathMark) return 'hemorrhage';      // their Subtlety APL builds with Hemorrhage (its debuff feeds Rupture and Death Mark)
        if (sim.dagger) return 'backstab';
        if (b.hemorrhage) return 'hemorrhage';
        return 'ss';
      })();
      const norm = sim.dagger ? R.normSpeed.dagger : R.normSpeed.other;
      const ohMult = () => 0.5 + (sim.mods.ohDmgBonus || 0);
      const nearEnd = (sim.fightLen - now) < 3;
      const qm = () => (sim.targetHealthPct() <= R.quietus.below ? 1 + R.quietus.perRank * (b.quietus || 0) : 1);
      const cbBonus = () => (sim.cbReady ? 1.0 : 0);
      const spendCb = () => { sim.cbReady = false; };
      const addCp = (n, crit, isBuilder) => {
        sim.cp = Math.min(5, sim.cp + n);
        if (crit && isBuilder && b.sealFate && sim.rng() < R.sealFate.perRank * b.sealFate) sim.cp = Math.min(5, sim.cp + 1);
      };
      const flesh = () => (sim.dwSet.two ? 1 + 0.2 * Math.min(3, (sim.deadly.stacks > 0 ? 1 : 0) + (now < (sim.ruptEnds || 0) ? 1 : 0)) : 1);      // set bonus (2)
      const lethal = () => 1.0 * R.lethality.critDmgPerRank * b.lethality;

      // cooldowns that cost no GCD
      if (b.useCooldowns) {
        if (b.adrenalineRush && now >= sim.sAR.readyAt) { sim.sAR.readyAt = now + R.adrenalineRush.cd; sim.entry('Adrenaline Rush').casts++; sim.arAura.apply(); }
        if (b.coldBlood && now >= sim.sCB.readyAt && sim.cp >= 4) { sim.sCB.readyAt = now + R.coldBlood.cd; sim.entry('Cold Blood').casts++; sim.cbReady = true; }
      }
      if (gcdLeft > 0) return gcdLeft;
      if (b.autosOnly) return nextTickWait;
      if (b.useCooldowns && b.bladeFlurry && now >= sim.sBF.readyAt && energy >= R.bladeFlurry.cost) {
        return castGcd(sim, sim.sBF, () => { sim.spendRage(R.bladeFlurry.cost); sim.bfAura.apply(); }, GCD);
      }
      const sndLeft = sim.sndAura.active ? sim.sndAura.endsAt - now : 0;
      // Slice and Dice: keep it up (1+ combo points when down, 2+ to refresh early)
      if (b.useSnd !== false && !nearEnd && energy >= sim.cost.snd() && ((sndLeft <= 0 && sim.cp >= 1) || (sndLeft < 2 && sim.cp >= 2))) {
        return castGcd(sim, { name: 'Slice and Dice', cd: 0, readyAt: 0, casts: 0 }, () => {
          sim.spendRage(sim.cost.snd());
          const dur = (R.sliceAndDice.base + R.sliceAndDice.perPoint * sim.cp) * (1 + R.improvedSliceAndDice.perRank * b.improvedSliceAndDice);
          sim.sndAura.apply(1, dur);
          const spent = sim.cp; sim.cp = 0;      // a finisher: Relentless Strikes and Ruthlessness apply to Slice and Dice too (Forever ApplyFinisher)
          if (b.relentlessStrikes && sim.rng() < R.relentlessStrikes.chancePerCp * b.relentlessStrikes * spent) sim.gainRage(R.relentlessStrikes.energy);
          if (b.ruthlessness && sim.rng() < R.ruthlessness.perRank * b.ruthlessness) sim.cp = Math.min(5, sim.cp + 1);
        }, GCD);
      }
      // finisher side effects shared by Death Mark and Rupture (Forever ApplyFinisher): Relentless Strikes, Ruthlessness
      const finisherEffects = (cp) => {
        if (b.ruthlessness && sim.rng() < R.ruthlessness.perRank * b.ruthlessness) sim.cp = Math.min(5, sim.cp + 1);
        if (b.relentlessStrikes && sim.rng() < R.relentlessStrikes.chancePerCp * b.relentlessStrikes * cp) sim.gainRage(R.relentlessStrikes.energy);
      };
      const rem = sim.fightLen - now;
      // Death Mark (their APL rule 19: at 4 or more combo points, before Rupture and Eviscerate): stores a share of the damage for 6 s, then pays it out up to a cap
      if (b.deathMark && sim.cp >= 4 && now >= (sim.dmReadyAt || 0) && rem > R.deathMark.dur + 0.5 && energy >= R.deathMark.cost) {
        return castGcd(sim, { name: 'Death Mark', cd: 0, readyAt: 0, casts: 0 }, () => {
          const cp = sim.cp; sim.spendRage(R.deathMark.cost);
          const out = sim.resolveYellow(0, true), e = sim.entry('Death Mark');
          if (out === 'miss' || out === 'dodge') { if (out === 'miss') e.misses++; else e.dodges++; sim.refundRage(); return; }
          sim.cp = 0; sim.dmReadyAt = now + R.deathMark.cd;
          const dm = sim.dm = { cp, stored: 0, ends: now + R.deathMark.dur };
          sim.schedule(R.deathMark.dur, () => {
            const coup = R.deathMark.coup[b.improvedEviscerate || 0];
            const cap = (R.deathMark.capBase + R.deathMark.capPerPoint * cp + R.deathMark.capAp * cp * sim.ap()) * (1 + sim.critChance(0)) * coup;
            sim.record('Death Mark', Math.min(dm.stored, cap), 'hit', true); sim.dm = null;
          });
          finisherEffects(cp);
        }, GCD);
      }
      // Rupture (their APL rule 20): Subtlety (Hemorrhage: +15 % bleed damage, and Death Mark stores bleeds twice), from 3 combo points, when it is not running; Assassination and Combat keep Eviscerate, which pays more per combo point
      if (b.hemorrhage && b.useRupture !== false && sim.cp >= 3 && now >= (sim.ruptEnds || 0) && rem > 8 && energy >= R.rupture.cost) {
        return castGcd(sim, { name: 'Rupture', cd: 0, readyAt: 0, casts: 0 }, () => {
          const cp = sim.cp; sim.spendRage(R.rupture.cost);
          const out = sim.resolveYellow(0, true), e = sim.entry('Rupture');
          if (out === 'miss' || out === 'dodge') { if (out === 'miss') e.misses++; else e.dodges++; sim.refundRage(); return; }
          sim.cp = 0;
          const ticks = R.rupture.baseDur / R.rupture.period + cp + (b.bloodSplatter ? R.rupture.splatter / R.rupture.period : 0);
          sim.ruptEnds = now + ticks * R.rupture.period;
          for (let i = 1; i <= ticks; i++) sim.schedule(i * R.rupture.period, () => {
            const hemo = sim.now < (sim.hemoUntil || 0) ? R.hemorrhageDebuff.taken : 1;
            sim.record('Rupture', (R.rupture.base + R.rupture.perPoint * cp + R.rupture.apByPoint[cp] * sim.ap()) * sim.mods.dmgMult * hemo, 'hit', true);
          });
          finisherEffects(cp);
        }, GCD);
      }
      // Eviscerate at 5 combo points (or earlier at the very end of the fight)
      if (b.useEv !== false && (sim.cp >= 5 || (nearEnd && sim.cp >= 2)) && energy >= sim.cost.ev()) {
        return castGcd(sim, { name: 'Eviscerate', cd: 0, readyAt: 0, casts: 0 }, () => {
          const cp = sim.cp; sim.spendRage(sim.cost.ev()); sim.cp = 0;
          const tb = R.eviscerate.table[cp];
          const bonus = cbBonus(); spendCb();
          yellowAttack(sim, 'Eviscerate', () => (tb[0] + (tb[1] - tb[0]) * sim.rng() + 0.04 * cp * sim.ap()) * (1 + R.improvedEviscerate.byRank[b.improvedEviscerate || 0]) * (1 + R.aggression.perRank * b.aggression) * (sim.dwSet.six ? 1.5 : 1), { bonusCrit: bonus });
          if (b.ruthlessness && sim.rng() < R.ruthlessness.perRank * b.ruthlessness) sim.cp = Math.min(5, sim.cp + 1);
          if (b.relentlessStrikes && sim.rng() < R.relentlessStrikes.chancePerCp * b.relentlessStrikes * cp) sim.gainRage(R.relentlessStrikes.energy);
        }, GCD);
      }
      // Shank (notes of 3 Nov 2026): a cheap off-hand strike on a 10 s cooldown that returns energy; used whenever it does not push the energy past the cap
      const shankEnergy = R.shank.energy + R.flashOfSteel.energyPerRank * (b.flashOfSteel || 0), shankCd = R.shank.cd - R.flashOfSteel.cdPerRank * (b.flashOfSteel || 0);
      if (b.useShank !== false && oh && now >= (sim.shankReadyAt || 0) && energy >= R.shank.cost && energy - R.shank.cost + shankEnergy <= sim.rageCap && !nearEnd && (!b.bootKnife || sim.cp <= 3)) {
        return castGcd(sim, { name: 'Shank', cd: R.shank.cd, readyAt: 0, casts: 0 }, () => {
          sim.spendRage(R.shank.cost); sim.shankReadyAt = now + shankCd; if (b.venom) sim.venomUntil = now + R.venom.dur;
          const c = sim.rng() < sim.critChance(0);
          let raw = (sim.weaponRoll(oh) + sim.ap() / 14 * norm) * R.shank.pct; if (c) raw *= sim.critMult(lethal());
          sim.record('Shank', sim.mitigate(raw * sim.mods.dmgMult, true), c ? 'crit' : 'hit'); sim.onMeleeHit(c ? 'crit' : 'hit', 'Shank', false, false);
          sim.gainRage(shankEnergy);
          if (b.bootKnife && sim.rng() < R.bootKnife.chancePerRank * b.bootKnife) sim.cp = Math.min(5, sim.cp + R.bootKnife.points);      // Shank cannot miss: the points come with it
        }, GCD);
      }
      // never build past 5 combo points, and never starve Slice and Dice: wait for the energy instead
      if (sim.cp >= 5 || (!nearEnd && ((sndLeft <= 0 && sim.cp >= 1) || (sndLeft < 2 && sim.cp >= 2)))) return nextTickWait;
      // builders
      const doBuilder = (name, cost, fn) => {
        if (energy < cost) return null;
        return castGcd(sim, { name, cd: 0, readyAt: 0, casts: 0 }, () => { sim.spendRage(cost); fn(); }, GCD);
      };
      let w = null;
      if (builder === 'ss') w = doBuilder('Sinister Strike', sim.cost.ss(), () => {
        const bonus = cbBonus(); spendCb();
        const o = yellowAttack(sim, 'Sinister Strike', () => (sim.weaponRoll(mh) + sim.ap() / 14 * norm + R.sinisterStrike.flat) * R.sinisterStrike.pct * (1 + R.aggression.perRank * b.aggression) * qm() * flesh(),
          { bonusCrit: bonus, critDmgBonus: lethal() });
        if (o !== 'miss' && o !== 'dodge') addCp(1, o === 'crit', true);
      });
      else if (builder === 'backstab') w = doBuilder('Backstab', sim.cost.bs(), () => {
        const bonus = cbBonus() + R.puncturingWounds.bsCritPerRank * b.puncturingWounds; spendCb();
        const o = yellowAttack(sim, 'Backstab', () => (sim.weaponRoll(mh) + sim.ap() / 14 * norm + R.backstab.flat) * R.backstab.pct * (1 + R.opportunity.perRank * b.opportunity) * flesh(),
          { bonusCrit: bonus, critDmgBonus: lethal(), canDodge: false });      // Forever backstab.go: Rank 8, (140 + normalized weapon) x 150 %, cannot be dodged or parried
        if (o !== 'miss' && o !== 'dodge') { addCp(1, o === 'crit', true); if (b.puncturingWounds && sim.rng() < 0.05 * b.puncturingWounds) sim.cp = Math.min(5, sim.cp + 1); }
      });
      else if (builder === 'hemorrhage') w = doBuilder('Hemorrhage', sim.cost.hemo(), () => {
        const bonus = cbBonus(); spendCb();
        const o = yellowAttack(sim, 'Hemorrhage', () => (sim.weaponRoll(mh) + sim.ap() / 14 * norm) * (sim.dagger ? R.hemorrhage.pctDagger : R.hemorrhage.pct) * qm(), { bonusCrit: bonus, critDmgBonus: lethal() });
        if (o !== 'miss' && o !== 'dodge') { addCp(1, o === 'crit', true); sim.hemoUntil = now + R.hemorrhageDebuff.dur; }
      });
      else if (builder === 'mutilate') w = doBuilder('Mutilate', sim.cost.mut(), () => {
        const bonus = cbBonus() + R.puncturingWounds.mutCritPerRank * b.puncturingWounds; spendCb();
        const o = yellowAttack(sim, 'Mutilate', () => {
          const mhPart = (sim.weaponRoll(mh) + sim.ap() / 14 * norm + R.mutilate.flat) * R.mutilate.pct;      // Forever: the 67 flat is inside the 75 % multiplier
          const ohPart = (sim.weaponRoll(oh) + sim.ap() / 14 * norm + R.mutilate.flat) * R.mutilate.pct * ohMult();
          return (mhPart + ohPart) * (1 + R.opportunity.perRank * b.opportunity) * (sim.deadly.stacks > 0 ? R.poison.mutilateBonus : 1) * flesh();
        }, { bonusCrit: bonus, critDmgBonus: lethal() });
        if (o !== 'miss' && o !== 'dodge') addCp(R.mutilate.cp, o === 'crit', true);
      });
      if (w !== null) return w;
      // wait for energy: the next tick (or the global cooldown, whichever comes later)
      return nextTickWait;
    },
  };
}

// ---- spells.js ----
// Caster toolkit on top of the shared engine: mana pool and regeneration (five-second rule), timed casts
// with haste, a spell-hit/crit/damage resolver and snapshotting damage-over-time effects. Classic 1.12
// formulas where Forever has no table (ASSUMED, flagged in the kits that use them):
//   spirit regen per second (outside the five-second rule) = 0.009327 * sqrt(Int) * Spirit
//   spell crit multiplier 1.5, global cooldown 1.5 s (not reduced by haste), spell miss 17% vs a level-63 boss.
const SPELL_GCD = 1.5, SPELL_CRIT_MULT = 1.5, FSR = 5, REGEN_TICK = 0.1;      // Forever core/mana.go manaTickDuration = 0.1 s (was 2 s)
/** Damage multiplier of a spell critical strike: the bonus part (+50%) is scaled by the talents' critBonus and the racial critical damage (Tauren / Dwarf). */
const spellCritMult = (sim, critBonus = 0) => 1 + (SPELL_CRIT_MULT - 1) * (1 + critBonus + ((sim.player && sim.player.racialCritDmg) || 0));

// Spirit mana regeneration outside the five-second rule, per second (WoWSims, sim/core/mana.go and the Mage / Priest sims): Mage and Priest 6.25 + Spirit / 8, every other class 7.5 + Spirit / 10
// (that is 12.5 + Spirit / 4 and 15 + Spirit / 5 per two-second tick). Replaces the TBC formula 0.009327 * sqrt(Int) * Spirit used before 2026-10-16.
function spiritRegenPerSec(stats, mageLike = false) { const spi = stats.spi || 0; return 6.25 + spi / 8; }      // Forever core/mana.go gives every class 6.25 + Spirit / 8 (SetSpiritManaRegen has no caller); was 7.5 + Spirit / 10 outside Mage / Priest

// opts: { manaMax, mp5, spiritRegen, castingFraction }  (castingFraction = share of spirit regen kept inside the five-second rule)
function setupMana(sim, opts) {
  sim.manaMax = opts.manaMax; sim.mana = opts.manaMax; sim.lastCastAt = -100; sim.casting = null;
  sim.manaSpent = 0; sim.manaGained = 0; sim.manaOom = 0;
  const per = REGEN_TICK;
  const tick = () => {
    const inFsr = sim.casting !== null || sim.now - sim.lastCastAt < FSR;
    const keep = typeof opts.castingFraction === 'function' ? opts.castingFraction(sim) : (opts.castingFraction || 0);     // a function: Improved Stormstrike keeps 50% for a while
    const spirit = opts.spiritRegen * (sim.regenMult || 1) * (inFsr && !(sim.regenMult > 1) ? keep : 1);
    gainMana(sim, (opts.mp5 / 5 + spirit) * per);
    sim.schedule(per, tick);
  };
  sim.schedule(per, tick);
}
// Demonic / Dark Rune (a raid consumable, ASSUMED Classic values): 900-1500 mana every 2 minutes, its own cooldown apart from the potion and the gem.
// The health it costs is not modelled. Used as soon as it restores its full average.
const MANA_RUNE = { cd: 120, min: 900, max: 1500 };
function useRune(sim, b) {
  if (b.useRune === false) return;
  const rem = sim.fightLen - sim.now;
  if (sim.now >= (sim.runeAt || 0) && sim.mana <= sim.manaMax - (MANA_RUNE.min + MANA_RUNE.max) / 2 && rem > 15) {
    sim.runeAt = sim.now + MANA_RUNE.cd; sim.entry('Demonic Rune').casts++;
    gainMana(sim, MANA_RUNE.min + (MANA_RUNE.max - MANA_RUNE.min) * sim.rng());
  }
}
function gainMana(sim, n) {
  const room = sim.manaMax - sim.mana; if (n > room) n = room;
  if (n > 0) { sim.mana += n; sim.manaGained += n; }
}
function spendMana(sim, n) { sim.mana -= n; if (sim.mana < 0) sim.mana = 0; sim.manaSpent += n; if (n > 0) sim.lastCastAt = sim.now; }      // any mana spend refreshes the five-second rule (Forever mana.go SpendCost)

function castHaste(sim) { return sim.hasteMult(); }

// Run a cast: global cooldown starts now, mana is spent now, the effect lands when the cast finishes.
// spell: { name, gcd?:false } ; castTime in seconds before haste.
function beginCast(sim, spell, castTime, cost, onFinish) {
  const t = castTime / castHaste(sim);
  if (spell.gcd !== false) sim.gcdReadyAt = sim.now + SPELL_GCD;
  spendMana(sim, cost);
  sim.entry(spell.name).casts++;
  if (t <= 1e-9) { sim.lastCastAt = sim.now; onFinish(); return Math.max(0, sim.gcdReadyAt - sim.now); }
  sim.casting = { name: spell.name, endsAt: sim.now + t };
  sim.schedule(t, () => { sim.casting = null; sim.lastCastAt = sim.now; onFinish(); sim.poke(0); });
  return t;
}

// Direct spell: hit roll, crit roll, mitigation, record. `raw` is the pre-modifier damage.
// m = { hit, crit, dmg, critBonus } supplied by the kit (school talents, auras).
function resolveSpell(sim, name, raw, m) {
  const t = sim.target, e = sim.entry(name);
  const hit = Math.min(0.99, 1 - t.spellMiss + sim.stats.hit + (m.hit || 0));
  if (sim.rng() >= hit) { e.misses++; return { outcome: 'miss', dmg: 0 }; }
  const c = Math.max(0, Math.min(1, sim.stats.crit + (m.crit || 0) - (t.spellCritSuppression || 0)));      // 2.1% spell crit suppression against the level-63 boss (WoWSims)
  const crit = sim.rng() < c;
  let d = raw * (m.dmg || 1) * (1 - t.spellMitigation) * t.spellTaken;
  d *= sim.mods.dmgMult;                                   // temporary +x% damage auras (Eureka!)
  if (crit) d *= spellCritMult(sim, m.critBonus || 0);
  sim.record(name, d, crit ? 'crit' : 'hit');
  if (sim.spellProcs.length) for (let i = 0; i < sim.spellProcs.length; i++) sim.spellProcs[i](sim, name, crit ? 'crit' : 'hit');
  return { outcome: crit ? 'crit' : 'hit', dmg: d };
}

// Damage over time: `ticks` equal ticks, snapshotted. A new application of the same effect replaces the old one.
function applyDot(sim, name, total, ticks, interval) {
  const dots = sim.dots || (sim.dots = Object.create(null));
  const my = (dots[name] = (dots[name] || 0) + 1);
  const per = total / ticks;
  let n = 0;
  const step = () => {
    if (dots[name] !== my) return;
    sim.record(name, per, 'hit'); n++;
    if (n < ticks) sim.schedule(interval, step);
  };
  sim.schedule(interval, step);
}

// Damage over time whose ticks can crit (Forever periodic effects carry can_crit). `perTick` is the snapshot damage of a tick;
// `roll(i)` -> { crit: bool, mult: number } is evaluated at each tick; `onTick(res)` lets a kit react (Nightfall...).
function applyDotCrit(sim, name, perTick, ticks, interval, roll, onTick) {
  const dots = sim.dots || (sim.dots = Object.create(null));
  const ends = sim.dotEnds || (sim.dotEnds = Object.create(null));
  const my = (dots[name] = (dots[name] || 0) + 1);
  ends[name] = sim.now + ticks * interval;
  let n = 0;
  const step = () => {
    if (dots[name] !== my) return;
    const r = roll(n), d = perTick * r.mult;
    sim.record(name, d, r.crit ? 'crit' : 'hit', true); n++;
    if (onTick) onTick(r);
    if (n < ticks) sim.schedule(interval, step); else ends[name] = 0;
  };
  sim.schedule(interval, step);
}
function dotActive(sim, name) { return !!(sim.dotEnds && sim.dotEnds[name] > sim.now + 1e-9); }
function dotLeft(sim, name) { return sim.dotEnds && sim.dotEnds[name] > sim.now ? sim.dotEnds[name] - sim.now : 0; }
function cancelDot(sim, name) { if (sim.dots && sim.dots[name] !== undefined) sim.dots[name]++; if (sim.dotEnds) sim.dotEnds[name] = 0; }

// ---- effects.js ----
// Item effects (data/effects.json, exported from the beta client tables by wow_sim60_effects.py): "Equip:" lines, set bonuses,
// on-use trinkets and "Chance on hit" procs. Two steps:
//   resolveEffects(...)  at character build time: equipped item ids -> flat passive stats (attack power, spell power, stats, mana
//                        per 5 s, hit, crit) plus a serialisable list of on-use buffs and procs for the engine;
//   attachEffects(sim)   at fight time: schedules the on-use effects and wires the procs.
// What is simulated: attack power / spell power / stat / mp5 / hit / crit passives, damage and damage-over-time procs, attack power,
// spell power and haste buffs, mana and energy restores, on-use buffs and damage. Everything else (resistances, defensive procs,
// movement, stuns, utility) is listed as ignored. ASSUMED: the client gives a proc chance for set bonuses only, so a weapon's
// "Chance on hit" uses PPM_ASSUMED procs per minute of weapon speed (Classic style), and a proc with no chance at all uses 5%.

const PPM_ASSUMED = 1.0, FALLBACK_CHANCE = 0.05;
const SCHOOL_RE = /Physical|Fire|Frost|Nature|Shadow|Arcane|Holy/;
const STAT_BY_MISC = { 0: 'str', 1: 'agi', 2: 'sta', 3: 'int', 4: 'spi' };
const HASTE_AURAS = new Set([138, 140, 319]);

const fire = (e) => e.effect === 6;

// what a spell does when it lands (first matching effect wins), or null
function payloadOf(spell) {
  const ef = spell.effects || [];
  const school = (SCHOOL_RE.exec(spell.desc || '') || ['Physical'])[0];
  const d = ef.find((e) => e.effect === 2 && e.base > 0);
  if (d) return { kind: 'damage', dmg: d.base, school, magic: school !== 'Physical' };
  const dot = ef.find((e) => fire(e) && e.aura === 3 && e.period_ms > 0 && e.base > 0);
  if (dot && spell.duration_ms > 0) { const ticks = Math.max(1, Math.round(spell.duration_ms / dot.period_ms)); return { kind: 'dot', perTick: dot.base, ticks, interval: dot.period_ms / 1000, school, magic: school !== 'Physical' }; }
  const buff = {};
  for (const e of ef) {
    if (!fire(e)) continue;
    if ((e.aura === 99 || e.aura === 124) && e.base > 0) buff.ap = Math.max(buff.ap || 0, e.base);
    else if (e.aura === 13 && e.misc[0] === 126 && e.base > 0) buff.sp = e.base;
    else if (HASTE_AURAS.has(e.aura) && e.base > 0) buff.haste = 1 + e.base / 100;
  }
  if (buff.ap || buff.sp || buff.haste) return { kind: 'buff', buff, duration: Math.max(1, spell.duration_ms / 1000) };
  const en = ef.find((e) => e.effect === 30 && e.base > 0);
  if (en) return { kind: 'energize', power: en.misc[0], amount: en.base };
  return null;
}

function passiveOf(spell, out, caster) {
  let any = false;
  const ef = spell.effects || [];
  const hasAp = ef.some((e) => e.aura === 99);
  for (const e of ef) {
    if (!fire(e)) continue;
    if (e.aura === 99 || (e.aura === 124 && !hasAp)) { out.ap += e.base; any = true; }
    else if (e.aura === 13 && e.misc[0] === 126) { out.sp += e.base; any = true; }
    else if (e.aura === 29 && STAT_BY_MISC[e.misc[0]]) { out[STAT_BY_MISC[e.misc[0]]] += e.base; any = true; }
    else if (e.aura === 29 && e.misc[0] === -1) { for (const k of ['str', 'agi', 'sta', 'int', 'spi']) out[k] += e.base; any = true; }
    else if (e.aura === 85) { out.mp5 += e.base; any = true; }
    else if ((e.aura === 54 && !caster) || (e.aura === 55 && caster)) { out.hit += e.base / 100; any = true; }
    else if (e.aura === 290) { out.crit += (e.base + 0.1) / 100; any = true; }
  }
  return any;
}

// event a proc listens to, from the spell's own text: 'hit' (melee/ranged attacks), 'cast' (spell casts) or null (defensive / not simulated)
function eventOf(text) {
  if (/struck|taking damage|when hit|below|at or below|health/i.test(text)) return null;
  if (/spellcast|spell cast|harmful spell|your spells/i.test(text)) return 'cast';
  if (/melee|ranged|autoattack|auto attack|chance on hit|on hit|attacks? /i.test(text)) return 'hit';
  return null;
}

/**
 * fx: effects.json; ids: equipped item ids; weaponOf: { itemId: 'mh' | 'oh' | 'ranged' } for the weapons the engine swings;
 * caster: spell-hit based class. Returns { passive, uses, procs, applied: [{ source, name, status }] }.
 */
function resolveEffects(fx, ids, weaponOf, caster) {
  const passive = { ap: 0, sp: 0, str: 0, agi: 0, sta: 0, int: 0, spi: 0, mp5: 0, hit: 0, crit: 0 };
  const uses = [], procs = [], applied = [];
  if (!fx) return { passive, uses, procs, applied };
  const note = (source, name, status) => applied.push({ source, name, status });
  const held = new Set(ids);

  const handle = (source, spell, trigger, itemId, isWeapon, cdMs) => {
    if (trigger === 'use' || trigger === 'use_no_delay') {
      const p = payloadOf(spell);
      if (p && (p.kind === 'buff' || p.kind === 'damage')) { uses.push({ source, name: spell.name, payload: p, cd: Math.max(5, (Math.max(cdMs || 0, spell.cooldown_ms || 0) || 120000) / 1000) }); note(source, spell.name, 'simulated'); }
      else note(source, spell.name, 'ignored');
      return;
    }
    if (trigger === 'chance_on_hit') {
      const p = payloadOf(spell);
      const wp = weaponOf[itemId];
      if (!p || !wp) { note(source, spell.name, p ? 'inactive (the weapon does not swing for this class)' : 'ignored'); return; }
      procs.push({ source, name: spell.name, event: 'hit', weapon: wp, ppm: PPM_ASSUMED, payload: p }); note(source, spell.name, 'simulated');
      return;
    }
    // equip / set bonus
    if (passiveOf(spell, passive, caster)) { note(source, spell.name, 'simulated'); return; }
    for (const e of spell.effects || []) {
      if (!(fire(e) && e.aura === 42)) continue;
      const t = e.triggered; if (!t) continue;
      const p = payloadOf(t), ev = eventOf(spell.desc || t.desc || '');
      const wp = isWeapon ? weaponOf[itemId] : null;
      if (!p || !ev || (isWeapon && ev === 'hit' && !wp)) { note(source, t.name || spell.name, 'ignored'); continue; }
      const chance = spell.proc_chance > 1 && spell.proc_chance < 100 ? spell.proc_chance / 100 : null;
      procs.push({ source, name: t.name || spell.name, event: ev, weapon: ev === 'hit' && isWeapon ? wp : null, ppm: chance === null && ev === 'hit' && isWeapon ? PPM_ASSUMED : 0, chance: chance === null ? FALLBACK_CHANCE : chance, payload: p });
      note(source, t.name || spell.name, 'simulated');
    }
  };

  for (const [id, o] of Object.entries(fx.items || {})) {
    if (!held.has(+id)) continue;
    const isWeapon = [13, 15, 17, 21, 22, 26].includes(o.slot);
    for (const x of o.effects) handle('item ' + id, x.spell, x.trigger, +id, isWeapon, x.cooldown_ms);
  }
  for (const s of fx.sets || []) {
    const n = s.items.filter((i) => held.has(i)).length;
    for (const b of s.bonuses) if (b.pieces <= n) handle(s.name + ' (' + b.pieces + ')', b.spell, 'equip', 0, false);
  }
  return { passive, uses, procs, applied };
}

// ---- fight time ----
function attachEffects(sim) {
  const eff = sim.player.effects;
  if (!eff || (!eff.uses.length && !eff.procs.length)) return;
  const stats = sim.stats;
  const buffAura = (name, p) => {
    const mods = {};
    if (p.buff.ap) mods.apBonus = p.buff.ap;
    if (p.buff.haste) mods.hasteMult = p.buff.haste;
    const sp = p.buff.sp || 0;
    return sim.addAura({ name, duration: p.duration, mods, onApply: sp ? () => { stats.sp += sp; } : null, onExpire: sp ? () => { stats.sp -= sp; } : null });
  };
  const mit = (p, d) => (p.magic ? d * (1 - (sim.target.spellMitigation || 0)) * (sim.target.spellTaken || 1) : sim.mitigate(d, true));
  const landed = (p) => {
    if (p.magic) return sim.rng() < 1 - (sim.target.spellMiss !== undefined ? sim.target.spellMiss : 0.17) + (sim.player.resource === 'mana' ? stats.hit || 0 : 0);
    return sim.rng() >= Math.max(0, sim.table.miss - sim.hitFrac());
  };
  // returns a function that applies one payload
  const makeApply = (name, p) => {
    if (p.kind === 'buff') { const a = buffAura(name, p); return () => { sim.entry(name).casts++; a.apply(); }; }
    if (p.kind === 'racial') {          // racials.js: percentage buffs (attack power / spell power, haste, critical strike chance)
      const mods = {};
      if (p.apMult) mods.apMult = p.apMult;
      if (p.haste) mods.hasteMult = p.haste;
      if (p.crit) mods.critBonus = p.crit;
      if (p.dmgMult) mods.dmgMult = p.dmgMult;             // Eureka!: +10% damage
      let spGain = 0;
      const a = sim.addAura({ name, duration: p.duration, mods, onApply: p.spMult ? () => { spGain = stats.sp * (p.spMult - 1); stats.sp += spGain; } : null, onExpire: p.spMult ? () => { stats.sp -= spGain; } : null });
      return () => { sim.entry(name).casts++; a.apply(); };
    }
    if (p.kind === 'damage') return () => { const e = sim.entry(name); e.casts++; if (!landed(p)) { e.misses++; return; } sim.record(name, mit(p, p.dmg), 'hit'); };
    if (p.kind === 'dot') return () => { const e = sim.entry(name); e.casts++; if (!landed(p)) { e.misses++; return; } applyDot(sim, name, mit(p, p.perTick * p.ticks), p.ticks, p.interval); };
    if (p.kind === 'energize') return () => {
      sim.entry(name).casts++;
      if (p.power === 0 && sim.manaMax) gainMana(sim, p.amount);
      else if ((p.power === 3 && sim.player.resource === 'energy') || (p.power === 1 && sim.player.resource === 'rage')) sim.gainRage(p.amount);
    };
    return () => {};
  };
  eff.uses.forEach((u, i) => {
    const run = makeApply(u.name, u.payload);
    const loop = () => { run(); sim.schedule(u.cd, loop); };
    sim.schedule((u.start !== undefined ? u.start : 0.2) + 0.01 * i, loop);
  });
  const hitProcs = eff.procs.filter((p) => p.event === 'hit'), castProcs = eff.procs.filter((p) => p.event === 'cast');
  const compiled = (list) => list.map((p) => ({ p, run: makeApply(p.name, p.payload) }));
  const hp = compiled(hitProcs), cp = compiled(castProcs);
  const speedOf = (w) => (w === 'ranged' ? (sim.rw && sim.rw.speed) : w === 'oh' ? (sim.player.weapons[1] && sim.player.weapons[1].speed) : (sim.player.weapons[0] && sim.player.weapons[0].speed)) || 2.5;
  if (hp.length) sim.procs.push((s, outcome, source, isOH) => {
    if (outcome === 'miss' || outcome === 'dodge') return;
    for (const { p, run } of hp) {
      if (p.weapon === 'oh' && !isOH) continue;
      if (p.weapon === 'mh' && isOH) continue;
      const chance = p.ppm ? p.ppm * speedOf(p.weapon) / 60 : p.chance;
      if (s.rng() < chance) run();
    }
  });
  if (cp.length) sim.spellProcs.push((s, name, outcome) => {
    if (outcome === 'miss') return;
    for (const { p, run } of cp) if (s.rng() < p.chance) run();
  });
}

// ---- caster.js ----
// Generic caster kit used by the Priest, Shaman and Druid casters: a spell table built from the client's rank records, a
// priority function and a few modifier hooks. Mana, the five-second rule, spell hit/crit/mitigation, crit-capable damage over
// time and channels come from spells.js. ASSUMED values are flagged where the kits define them.

// ---- rank record (data/spells60.json: top / extra) -> spell definition ----
function levelPoints(e, rec) {
  const lvl = rec.max_level ? Math.min(60, rec.max_level) : 60;
  return e.base + e.per_level * Math.max(0, lvl - rec.spell_level);
}
function fromRank(rec, over = {}) {
  const s = { cost: rec.cost ? rec.cost.amount : 0, cast: rec.cast_ms / 1000, cd: rec.cooldown_ms / 1000, duration: rec.duration_ms / 1000 };
  const d = rec.effects.find((e) => e.effect === 2 && e.base > 0);
  if (d) { const mid = levelPoints(d, rec); s.direct = { min: mid * (1 - d.variance / 2), max: mid * (1 + d.variance / 2), coeff: d.sp_coeff }; }
  const p = rec.effects.find((e) => e.effect === 6 && (e.aura === 3 || e.aura === 53) && e.period_ms > 0);
  if (p && rec.duration_ms > 0) { s.dot = { perTick: levelPoints(p, rec), ticks: Math.max(1, Math.round(rec.duration_ms / p.period_ms)), interval: p.period_ms / 1000, coeff: p.sp_coeff }; }
  return Object.assign(s, over);
}
function pickRank(data, cls, key, name) {
  const g = data && data[cls];
  return (g && ((key && g.top && g.top[key]) || (name && g.extra && g.extra[name]))) || null;
}

// ---- helpers shared by the kits ----
function spellHit(sim, m) {
  const t = sim.target;
  return sim.rng() < Math.min(0.99, 1 - t.spellMiss + sim.stats.hit + (m.hit || 0));
}
function tickDamage(sim, name, raw, m) {
  const t = sim.target, c = Math.max(0, Math.min(1, sim.stats.crit + (m.crit || 0) - (t.spellCritSuppression || 0))), crit = sim.rng() < c;
  const d = raw * (m.dmg || 1) * sim.mods.dmgMult * (1 - t.spellMitigation) * t.spellTaken * (crit ? spellCritMult(sim, m.critBonus || 0) : 1);
  sim.record(name, d, crit ? 'crit' : 'hit');
  if (sim.spellProcs.length) for (let i = 0; i < sim.spellProcs.length; i++) sim.spellProcs[i](sim, name, crit ? 'crit' : 'hit');
  return { crit, dmg: d };
}

/**
 * def: {
 *   name, build, S: spell table, baseMana(sim) -> max mana, keep: share of spirit regen kept while casting,
 *   setup(sim), mods(sim, s, kind) -> {hit,crit,dmg,critBonus} (kind: 'direct' | 'dot' | 'channel'),
 *   castTime(sim, s) -> seconds, cost(sim, s) -> mana, beforeCast(sim, s), afterHit(sim, s, outcome, dmg), onTick(sim, s, tick),
 *   choose(sim) -> spell | null, offGcd(sim) (cooldowns that cost no global cooldown), items: { potion, gem }
 * }
 */
function makeCaster(def) {
  const b = def.build, S = def.S;
  return {
    name: def.name, build: b, S,
    setup(sim) {
      sim.player.resource = 'mana'; sim.kitBuild = b;
      const st = sim.stats;
      setupMana(sim, { manaMax: def.baseMana(sim), mp5: st.mp5 || 0, spiritRegen: spiritRegenPerSec({ int: st.int, spi: st.spi }, /^(priest|mage)/.test(def.name)), castingFraction: def.keep ? def.keep(sim) : 0 });
      sim.critBase = 0; sim.regenMult = 1; sim.cdAt = Object.create(null);
      def.setup(sim);
    },
    start() {},
    rotate(sim) {
      const now = sim.now, rem = sim.fightLen - now;
      if (sim.casting) return sim.casting.endsAt - now;
      const it = def.items || {};
      if (b.usePotion && it.potion && now >= (sim.cdAt.potion || 0) && sim.mana <= sim.manaMax - (it.potion.min + it.potion.max) / 2 && rem > 20) {
        sim.cdAt.potion = now + it.potion.cd; sim.entry('Mana Potion').casts++; gainMana(sim, it.potion.min + (it.potion.max - it.potion.min) * sim.rng());
      }
      if (b.useGem && it.gem && now >= (sim.cdAt.gem || 0) && sim.mana <= sim.manaMax - (it.gem.min + it.gem.max) / 2 && rem > 15) {
        sim.cdAt.gem = now + it.gem.cd; sim.entry('Mana Gem').casts++; gainMana(sim, it.gem.min + (it.gem.max - it.gem.min) * sim.rng());
      }
      useRune(sim, b);
      if (def.offGcd) def.offGcd(sim);
      const gcdLeft = sim.gcdReadyAt - now;
      if (gcdLeft > 1e-9) return gcdLeft;
      const s = def.choose(sim);
      if (!s) return 0.25;
      const cost = def.cost(sim, s);
      if (cost > sim.mana) return 0.1;               // out of mana: wait for the regeneration
      if (s.cd) sim.cdAt[s.name] = now + (s.channel ? 0 : (def.castTime(sim, s) || 0) / sim.hasteMult()) + s.cd;      // the cooldown starts when the cast completes (Forever: Mind Blast is cast every 1.5 s + 5.5 s)
      if (def.beforeCast) def.beforeCast(sim, s);
      return cast(sim, def, s, cost);
    },
  };
}

function cast(sim, def, s, cost) {
  const ct = def.castTime(sim, s);
  if (s.channel) return channel(sim, def, s, cost);
  return beginCast(sim, s, ct, cost, () => {
    let landed = true, outcome = 'hit', dmg = 0;
    if (s.direct) {
      const m = def.mods(sim, s, 'direct');
      const raw = s.direct.min + (s.direct.max - s.direct.min) * sim.rng() + (sim.stats.sp + (sim.spBonus || 0)) * s.direct.coeff;
      const r = resolveSpell(sim, s.name, raw, m);
      landed = r.outcome !== 'miss'; outcome = r.outcome; dmg = r.dmg;
    } else if (s.dot) {
      const m = def.mods(sim, s, 'dot');
      const e = sim.entry(s.name);
      if (!spellHit(sim, m)) { e.misses++; landed = false; outcome = 'miss'; }
    }
    if (landed && s.dot) casterDot(sim, def, s);
    if (def.afterHit) def.afterHit(sim, s, outcome, dmg);
  });
}

function casterDot(sim, def, s) {
  const d = s.dot, m = def.mods(sim, s, 'dot');
  // a pure damage-over-time spell loses a tenth of the average partial resist (WoWSims, spell_resistances.go)
  const per = (d.perTick * (s.dotScale || 1) + (sim.stats.sp + (sim.spBonus || 0)) * d.coeff) * m.dmg * (1 - sim.target.spellMitigation / 10) * sim.target.spellTaken;
  const critChance = Math.max(0, Math.min(1, sim.stats.crit + (m.crit || 0) - (sim.target.spellCritSuppression || 0)));
  const critMult = spellCritMult(sim, m.critBonus || 0);
  const ticks = s.dotTicks ? s.dotTicks(sim) : d.ticks;
  applyDotCrit(sim, s.name, per, ticks, d.interval, () => { const c = sim.rng() < critChance; return { crit: c, mult: c ? critMult : 1 }; }, def.onTick ? (r) => def.onTick(sim, s, r) : null);
}

function channel(sim, def, s, cost) {
  const ch = s.channel, m = def.mods(sim, s, 'channel');
  const total = def.channelTicks ? def.channelTicks(sim, s) : ch.ticks;
  const interval = ch.interval / sim.hasteMult();
  const dur = interval * total;
  sim.gcdReadyAt = sim.now + SPELL_GCD; spendMana(sim, cost); sim.entry(s.name).casts++;
  sim.casting = { name: s.name, endsAt: sim.now + dur };
  const hit = spellHit(sim, m);
  if (!hit) sim.entry(s.name).misses++;
  for (let i = 1; i <= total; i++) sim.schedule(interval * i, () => {
    if (!hit) return;
    const raw = (ch.perTick + (sim.stats.sp + (sim.spBonus || 0)) * ch.coeff) * (def.tickMult ? def.tickMult(sim, s, i) : 1);   // tickMult: Improved Mind Flay (each tick deals x% more than the previous one)
    const r = tickDamage(sim, s.name, raw, def.mods(sim, s, 'channel'));
    if (def.afterHit) def.afterHit(sim, s, r.crit ? 'crit' : 'hit', r.dmg);
  });
  sim.schedule(dur, () => { sim.casting = null; sim.lastCastAt = sim.now; sim.poke(0); });
  return dur;
}

// ---- mage.js ----
// Mage kit (Fire / Frost / Arcane). Numbers are WoW: Forever's own where the level-60 glossary has them
// (Fireball, Fire Blast, Pyroblast, Frostbolt, Scorch, Frostfire Bolt, Combustion cooldown) and the talent
// tooltips; ASSUMED = Classic 1.12 value kept until Forever's table is sourced (Arcane Missiles and Arcane Blast now come from the client tables):
//   Arcane Missiles / Ice Lance / Arcane Blast damage and costs, Arcane Power and Presence of Mind cooldowns,
//   Evocation, mana potion, spell hit/crit/mana formulas (see spells.js and character.js).
// Simplifications: Arcane Blast is not rotated (the Forever tooltip is ambiguous about which spells its stacks
// boost); Frostfire Bolt takes both the fire and the frost damage modifiers; Ignite stacks are summed;
// no trinkets, set bonuses, Mana Gems, Innervate or movement.

const MAGE = {
  fireball: { name: 'Fireball', schools: ['fire'], cast: 3.5, cost: 410, min: 424.6, max: 541.4, coeff: 1, dot: { total: 60, ticks: 4, interval: 2, coeff: 0 }, heat: true },
  scorch: { name: 'Scorch', schools: ['fire'], cast: 1.5, cost: 150, min: 152, max: 207, coeff: 0.429, heat: true, incin: true },
  fireBlast: { name: 'Fire Blast', schools: ['fire'], cast: 0, cost: 340, min: 416.7, max: 489.3, coeff: 0.429, cd: 8, heat: true, incin: true },
  pyroblast: { name: 'Pyroblast', schools: ['fire'], cast: 6, cost: 440, min: 519.8, max: 646.2, coeff: 1, dot: { total: 212, ticks: 4, interval: 3, coeff: 0.15 } },
  frostbolt: { name: 'Frostbolt', schools: ['frost'], cast: 3, cost: 290, min: 457.2, max: 492.8, coeff: 0.814 },
  frostfireBolt: { name: 'Frostfire Bolt', schools: ['fire', 'frost'], cast: 3, cost: 370, min: 247, max: 337, coeff: 0.814, dot: { total: 57, ticks: 3, interval: 3, coeff: 0 }, heat: true },
  iceLance: { name: 'Ice Lance', schools: ['frost'], cast: 0, cost: 150, min: 173, max: 200, coeff: 0.143, incin: true },       // ASSUMED (Classic TBC-era value)
  coneOfCold: { name: 'Cone of Cold', schools: ['frost'], cast: 0, cost: 555, min: 328.3, max: 359.7, coeff: 0.129, cd: 10 },      // client spell 10161 (rank at level 58), overwritten from the rank ladder below
  arcaneWrath: { name: 'Arcane Wrath', schools: ['arcane'], cast: 3.5, cost: 395, min: 405.7, max: 496.3, coeff: 1, cd: 6, manaSp: 0.05, incin: false },   // build 70425 (spell 1326082): damage like Fireball plus spell power worth 5% of the maximum mana
  arcaneMissiles: { name: 'Arcane Missiles', schools: ['arcane'], cast: 5, cost: 655, total: 1085, coeff: 0.714, ticks: 5 },     // ASSUMED (Classic rank 8)
  // build 1.60.1.70753 (Blizzard notes of 3 Nov 2026): +12% of the Intellect per stack (15% before), +100% mana per stack (175% before), 18 s (15 s before). Build 70425: Arcane Blast is a 1.5 s cast (damage and coefficient -40%); each cast gives 15% of the mage's Intellect as spell damage, stacking 4 times for 15 s from the FIRST cast, and raises its own cost
  arcaneBlast: { name: 'Arcane Blast', schools: ['arcane'], cast: 1.5, cost: 195, min: 218.2, max: 253.8, coeff: 0.429, incin: true, spPerInt: 0.12, stackCost: 1.0, maxStacks: 4, dur: 18 },
  combustion: { cd: 180 },
  manaGem: { cd: 120, min: 1073, max: 1127 },                                                                                    // ASSUMED (Mana Ruby)
  innervate: { cd: 360, dur: 20, mult: 5 },                                                                                      // ASSUMED (Classic, cast by a druid)
  movement: { period: 30 },
  arcanePower: { cd: 180, duration: 15, dmg: 1.3, cost: 1.3 },                                                                  // cooldown ASSUMED
  presenceOfMind: { cd: 180 },                                                                                                  // cooldown ASSUMED
  evocation: { cd: 480, restore: 0.6, duration: 8 },                                                                            // ASSUMED (Classic)
  manaPotion: { cd: 120, min: 1350, max: 2250 },                                                                                // ASSUMED (Major Mana Potion)
  // talents, per rank (Forever tooltips)
  arcaneFocus: { hit: 0.01 }, arcaneConcentration: { chance: 0.02 }, arcaneImpact: { crit: 0.02 }, arcaneMeditation: { keep: 1 / 6 },
  arcaneMind: { int: 0.02, critBonus: 0.2 }, arcaneInstability: { dmg: 0.01, crit: 0.01 }, missileBarrage: { ab: 0.2, am: 0, other: 0.10 },   // per rank (2 ranks since build 70425): Arcane Blast, each Arcane Missiles hit, Arcane Wrath / Fireball / Frostbolt / Frostfire Bolt
  incineration: { crit: 0.02 }, improvedFireball: { cast: 0.1 }, ignite: { frac: 0.08 }, improvedScorch: { chance: 0.33, perStack: 0.03, max: 5, dur: 30 },
  masterOfElements: { refund: 0.10 }, criticalMass: { crit: 0.02 }, firePower: { perEffect: 0.01, maxEffects: 4 }, wakeOfFire: { cd: 1 },   // Fire Power (3 ranks): +1% per rank for each Fire effect on the target (Ignite, Fire Vulnerability, Fireball and Pyroblast DoTs), up to 4 effects
  improvedFrostbolt: { cast: 0.1 }, elementalPrecision: { hit: 0.02 }, iceShards: { critBonus: 0.2 }, piercingIce: { dmg: 0.02 },
  frostChanneling: { cost: 0.05 }, shatter: { crit: 0.5 / 3 }, fingersOfFrost: { chance: 0.15 }, wintersChill: { chance: 0.2, crit: 0, max: 5, dmg: 0.2, sp: 0.07 },   // build 70425: Winter's Chill only boosts Cone of Cold now (no crit on Frostbolt / Ice Lance): each stack, +20% damage taken from the next Cone of Cold and +7% of the spell damage added to it, up to 5 stacks (the Cone consumes them)
  iceLanceFrozen: 4,                                                                    // build 70753: +300% against Frozen targets (200% in build 70425), read from the client table below
  improvedConeOfCold: { byRank: [0, 0.12, 0.23, 0.35] },                              // Improved Cone of Cold (3 ranks): +12 / 23 / 35% Cone of Cold damage
  arcaneSubtlety: { pierce: [0, 8, 15], resistK: 540 },                                   // Arcane Subtlety: the target's spell resistance -8 / -15; the partial resist share is R / (R + 9 x level 60) (WoWSims core/spell_resistances.go)
  iceLanceCd: 8,                                                                         // build 70753: 8 s cooldown shared with Fire Blast (Blizzard notes, 3 Nov 2026)
  iceBarrier: { dmg: 0.15 },                                                             // build 70753: Ice Barrier gives +15% Frost damage for 1 minute (+5% more while the shield holds, not modelled)
};

const MAGE_DEFAULT_BUILD = {
  arcaneFocus: 0, arcaneConcentration: 0, arcaneImpact: 0, arcaneMeditation: 0, arcaneMind: 0, arcaneInstability: 0, arcanePower: 0, presenceOfMind: 0, missileBarrage: 0,
  incineration: 0, improvedFireball: 0, ignite: 0, improvedScorch: 0, heatingUp: 0, masterOfElements: 0, criticalMass: 0, firePower: 0, combustion: 0, pyroblast: 0, wakeOfFire: 0, arcaneWrath: 0,
  improvedFrostbolt: 0, elementalPrecision: 0, iceShards: 0, piercingIce: 0, iceBarrier: 0, frostChanneling: 0, improvedConeOfCold: 0, arcaneSubtlety: 0, iceLance: 0, shatter: 0, fingersOfFrost: 0, wintersChill: 0,
  rotation: 'fire', filler: 'auto', useCooldowns: true, usePotion: true, useEvocation: true, useGem: true, innervate: false, movement: 0, arcaneBlast: 0,
};

const mageParseCast = (c) => (typeof c === 'string' ? (c === 'instant' ? 0 : parseFloat(c)) : c);

function mageKit(build = {}, data = null) {
  const b = Object.assign({}, MAGE_DEFAULT_BUILD, build), M = JSON.parse(JSON.stringify(MAGE));
  const a = data && data.mage && data.mage.abilities;
  if (a) {
    const pull = (key, id, dotKey) => {
      const x = a[id]; if (!x) return;
      const d = (x.effects || []).find((e) => e.kind === 'direct_damage'), p = (x.effects || []).find((e) => e.kind === 'periodic_damage');
      const s = M[key];
      if (d) { s.min = d.dmg_range[0]; s.max = d.dmg_range[1]; s.coeff = d.sp_coeff; }
      if (p && s.dot) { s.dot.total = p.total_damage; s.dot.interval = p.tick_interval_sec; s.dot.ticks = Math.round(p.duration_sec / p.tick_interval_sec); if (p.sp_coeff !== undefined) s.dot.coeff = p.sp_coeff; }
      if (x.resource_cost && x.resource_cost.mana) s.cost = x.resource_cost.mana;
      s.cast = mageParseCast(x.cast_time); if (x.cooldown_sec) s.cd = x.cooldown_sec;
    };
    pull('fireball', 'mage_fireball'); pull('fireBlast', 'mage_fire_blast'); pull('pyroblast', 'mage_pyroblast'); pull('frostbolt', 'mage_frostbolt');
    // Forever casts Frostbolt Rank 10 ("last trainer taught spell", mage/frostbolt.go) and Fireball Rank 11 (mage/fireball.go), not the highest rank the client lists
    Object.assign(M.frostbolt, { min: 382.4, max: 412.8, cost: 260 });      // 386 + 2.9 per level above the spell's level 56
    Object.assign(M.fireball, { min: 396.6, max: 505.4, cost: 395 }); M.fireball.dot.total = 56;
    Object.assign(M.arcaneMissiles, { cost: 595, ticks: 5, cast: 5, total: 5 * 174.6, coeff: 5 * 0.286 });      // Arcane Missiles Rank 7 (mage/arcane_missiles.go): 171 + 0.9 per level above 56 a missile
    const fut = (n) => (data.mage.future || []).find((f) => f.name === n);
    const range = (r) => { const e = r.effects.find((x) => x.effect === 2); const mid = e.base + e.per_level * Math.max(0, 60 - r.spell_level) + 1; return [mid * (1 - e.variance / 2), mid * (1 + e.variance / 2), e.sp_coeff]; };
    const sc = fut('Scorch'); if (sc) { const [lo, hi, co] = range(sc.rank); Object.assign(M.scorch, { min: lo, max: hi, coeff: co, cost: sc.rank.cost.amount, cast: sc.rank.cast_ms / 1000 }); }
    const ff = fut('Frostfire Bolt'); if (ff) { const [lo, hi, co] = range(ff.rank); Object.assign(M.frostfireBolt, { min: lo, max: hi, coeff: co, cost: ff.rank.cost.amount, cast: ff.rank.cast_ms / 1000 }); const dt = ff.rank.effects.find((x) => x.aura === 3); if (dt) M.frostfireBolt.dot.total = dt.base * 3; }
    const cc = fut('Cone of Cold'); if (cc) { const [lo, hi, co] = range(cc.rank); Object.assign(M.coneOfCold, { min: lo, max: hi, coeff: co, cost: cc.rank.cost.amount, cd: cc.rank.cooldown_ms / 1000 }); }
    const cb = fut('Combustion'); if (cb) M.combustion.cd = cb.rank.cooldown_ms / 1000;
    // Arcane Missiles and Arcane Blast straight from the client's rank ladders (spells60.json: extra): per-missile damage and coefficient, 15% of base mana for Arcane Blast
    const ex = data.mage.extra || {};
    if (ex['Arcane Missiles Tick'] && ex['Arcane Missiles']) {
      const t = ex['Arcane Missiles Tick'], c = ex['Arcane Missiles'], e = t.effects.find((x) => x.effect === 2), ticks = Math.round(c.duration_ms / 1000);
      Object.assign(M.arcaneMissiles, { cost: c.cost.amount, ticks, cast: ticks, total: ticks * (e.base + e.per_level * Math.max(0, 60 - t.spell_level)), coeff: ticks * e.sp_coeff });
    }
    if (ex['Arcane Blast']) {
      const r = ex['Arcane Blast'], e = r.effects.find((x) => x.effect === 2), mid = e.base + e.per_level * Math.max(0, Math.min(60, r.max_level || 60) - r.spell_level);
      Object.assign(M.arcaneBlast, { min: mid * (1 - e.variance / 2), max: mid * (1 + e.variance / 2), coeff: e.sp_coeff, cast: r.cast_ms / 1000, cost: Math.round(r.cost_pct / 100 * 1213) });
      const st = ex['Arcane Blast Stacks']; if (st) { const sp = st.effects.find((x) => x.aura === 174); if (sp) M.arcaneBlast.spPerInt = sp.base / 100; M.arcaneBlast.dur = st.duration_ms / 1000; }
    }
    if (ex['Arcane Wrath']) {
      const r = ex['Arcane Wrath'], e = r.effects.find((x) => x.effect === 2), m = r.effects.find((x) => x.effect === 3), mid = e.base + e.per_level * Math.max(0, Math.min(60, r.max_level || 60) - r.spell_level);
      Object.assign(M.arcaneWrath, { min: mid * (1 - e.variance / 2), max: mid * (1 + e.variance / 2), coeff: e.sp_coeff, cast: r.cast_ms / 1000, cd: r.cooldown_ms / 1000, cost: r.cost.amount || Math.round(r.cost_pct / 100 * 1213), manaSp: m ? m.base / 100 : 0.05 });
    }
    if (ex['Ice Lance']) { const f = ex['Ice Lance'].effects.find((x) => x.effect === 3 && x.base >= 100); if (f) M.iceLanceFrozen = 1 + f.base / 100; }
  }

  return {
    name: 'mage', build: b, M,
    setup(sim) {
      sim.player.resource = 'mana'; sim.kitBuild = b;
      if (b.arcaneSubtlety) {                                                    // the average resist of the boss (6%) is R / (R + 540): take 8 / 15 off R
        const t = sim.target, K = M.arcaneSubtlety.resistK, R = t.spellMitigation * K / (1 - t.spellMitigation), R2 = Math.max(0, R - M.arcaneSubtlety.pierce[b.arcaneSubtlety]);
        t.spellMitigation = R2 / (R2 + K);
      }
      const st = sim.stats, intBonus = M.arcaneMind.int * b.arcaneMind;
      const extraInt = Math.floor((st.int || 0) * intBonus);
      sim.critBase = extraInt / 59.5 / 100;                                         // Arcane Mind's extra Intellect -> crit (ASSUMED Classic ratio)
      sim.manaMaxExtra = 15 * extraInt;
      setupMana(sim, { manaMax: st.mana + sim.manaMaxExtra, mp5: st.mp5 || 0, spiritRegen: spiritRegenPerSec({ int: (st.int || 0) + extraInt, spi: st.spi }, true), castingFraction: M.arcaneMeditation.keep * b.arcaneMeditation });
      sim.cd = { gem: 0, innervate: 0, fireBlast: 0, combustion: 0, arcanePower: 0, presenceOfMind: 0, evocation: 0, potion: 0, arcaneWrath: 0, cone: 0 };
      sim.abInt = (st.int || 0) + extraInt;
      sim.pom = false; sim.cc = false; sim.mb = false; sim.fof = 0; sim.combCrits = 0; sim.heatStacks = 0;
      sim.aScorch = sim.addAura({ name: 'Fire Vulnerability', duration: M.improvedScorch.dur, maxStacks: M.improvedScorch.max });
      sim.aHeat = sim.addAura({ name: 'Heating Up', duration: 20, maxStacks: 3 });
      sim.aComb = sim.addAura({ name: 'Combustion', duration: Infinity, maxStacks: 99 });
      // Fireleaf Regalia / Vestments (Sanctified sets 1943 and 1944, Wowhead Forever text). Only one bonus maps onto a spell this kit has: 6 pieces of the Vestments = Arcane Power lasts 10 s longer. The rest (Living Bomb, Glaciate, Frozen Orb, Deep Freeze, Arcane Tunneling, Rewind Time, and the Fire Blast cooldown -5 s, which the Fire rotation turns into mana starvation) is not simulated
      sim.fireleaf = { blast: setPieces(sim, 1943) >= 6, power: setPieces(sim, 1944) >= 6 };
      sim.aAP = sim.addAura({ name: 'Arcane Power', duration: M.arcanePower.duration + (sim.fireleaf.power ? 10 : 0) });
      sim.aWC = sim.addAura({ name: "Winter's Chill", duration: 15, maxStacks: M.wintersChill.max });
      sim.aFoF = sim.addAura({ name: 'Fingers of Frost', duration: 15 });
      sim.aCC = sim.addAura({ name: 'Clearcasting', duration: Infinity });
      sim.aAB = sim.addAura({ name: 'Arcane Blast', duration: M.arcaneBlast.dur, maxStacks: M.arcaneBlast.maxStacks });
      sim.aInn = sim.addAura({ name: 'Innervate', duration: M.innervate.dur, onApply: () => { sim.regenMult = M.innervate.mult; }, onExpire: () => { sim.regenMult = 1; } });
      sim.regenMult = 1; sim.moving = false;
      if (b.movement > 0) {
        const per = M.movement.period, len = Math.min(per * 0.9, per * b.movement);
        const go = () => { if (sim.casting) { sim.schedule(0.1, go); return; } sim.moving = true; sim.schedule(len, () => { sim.moving = false; sim.poke(0); }); sim.schedule(per, go); };
        sim.schedule(per / 2, go);
      }
      sim.aMB = sim.addAura({ name: 'Missile Barrage', duration: Infinity });
      const ab = M.arcaneBlast, am = M.arcaneMissiles;
      sim.est = (s) => {
        const mid = s.total !== undefined ? s.total : (s.min + s.max) / 2, sp = (st.sp || 0) * s.coeff;
        const dot = s.dot ? s.dot.total + (st.sp || 0) * (s.dot.coeff || 0) : 0;
        const m = specMods(sim, s, true);
        const hit = Math.min(0.99, 1 - sim.target.spellMiss + st.hit + m.hit), crit = Math.min(1, st.crit + sim.critBase + m.crit);
        return ((mid + sp) * (1 + crit * (0.5 * (1 + m.critBonus))) * hit + dot) * m.dmg / Math.max(mageCastTime(sim, s, true), SPELL_GCD);
      };
    },
    start(sim) { sim.arcaneBurst = arcaneBurstBetter(sim, M, b); sim.awBetter = arcaneWrathBetter(sim, M, b); },
    rotate(sim) { return mageRotate(sim, b, M); },
  };
}

// ---- modifiers ----
function schoolHas(s, x) { return s.schools.indexOf(x) >= 0; }
function specMods(sim, s, noAuras, extra = 1) {
  const b = sim.kitBuild, M = sim.spec.M;
  let hit = 0, crit = 0, dmg = extra, critBonus = 0;
  const fire = schoolHas(s, 'fire'), frost = schoolHas(s, 'frost'), arcane = schoolHas(s, 'arcane');
  hit += M.elementalPrecision.hit * b.elementalPrecision;          // Precision (was Elemental Precision): +2% hit per rank with ALL spells since build 70753 (it absorbed Arcane Focus)
  if (arcane) { hit += M.arcaneFocus.hit * b.arcaneFocus; crit += M.arcaneImpact.crit * b.arcaneImpact; critBonus += M.arcaneMind.critBonus * b.arcaneMind; }
  if (fire) { crit += M.criticalMass.crit * b.criticalMass; if (!noAuras && b.firePower) dmg *= 1 + M.firePower.perEffect * b.firePower * Math.min(M.firePower.maxEffects, fireEffects(sim)); }
  if (frost) { dmg *= (1 + M.piercingIce.dmg * b.piercingIce) * (1 + M.iceBarrier.dmg * b.iceBarrier); critBonus += M.iceShards.critBonus * b.iceShards; }
  if (s.incin) crit += M.incineration.crit * b.incineration;
  crit += M.arcaneInstability.crit * b.arcaneInstability; dmg *= 1 + M.arcaneInstability.dmg * b.arcaneInstability;
  if (!noAuras) {
    if (sim.aAP.active) dmg *= M.arcanePower.dmg;
    if (fire) { crit += sim.aComb.stacks * 0.10; if (sim.aScorch.active) dmg *= 1 + M.improvedScorch.perStack * sim.aScorch.stacks; }
    if (s === M.frostbolt || s === M.iceLance) crit += sim.aWC.stacks * M.wintersChill.crit;
    if (sim.aFoF.active) { crit += M.shatter.crit * b.shatter; if (s === M.iceLance) dmg *= M.iceLanceFrozen; }
  }
  return { hit, crit: crit + sim.critBase, dmg, critBonus };
}
// Fire effects on the target for Fire Power (build 70425): Ignite, Fire Vulnerability (Improved Scorch), the Fireball and Pyroblast damage over time
function fireEffects(sim) {
  const e = sim.fxEnds || {};
  return (e.Ignite > sim.now ? 1 : 0) + (sim.aScorch.active ? 1 : 0) + (e.Fireball > sim.now ? 1 : 0) + (e.Pyroblast > sim.now ? 1 : 0);
}
const markFx = (sim, name, dur) => { (sim.fxEnds || (sim.fxEnds = {}))[name] = sim.now + dur; };
// Arcane Blast stacks: 15% of the Intellect as spell damage per stack (build 70425)
function abSpell(sim, s) {
  const M = sim.spec.M;
  return M.arcaneBlast.spPerInt * (sim.abInt || 0) * (sim.aAB.active ? sim.aAB.stacks : 0) + (s === M.arcaneWrath ? M.arcaneWrath.manaSp * sim.manaMax : 0);
}
function mageCastTime(sim, s, noAuras) {
  const b = sim.kitBuild, M = sim.spec.M;
  let t = s.cast;
  if (s === M.fireball || s === M.frostfireBolt || s === M.arcaneWrath) t -= M.improvedFireball.cast * b.improvedFireball;   // Accelerant (was Improved Fireball): Arcane Wrath too since build 70753
  if (s === M.frostbolt) t -= M.improvedFrostbolt.cast * b.improvedFrostbolt;
  if (s === M.pyroblast && !noAuras && sim.aHeat.active) t *= 1 - 0.25 * sim.aHeat.stacks;
  return t;
}
function mageManaCost(sim, s) {
  const b = sim.kitBuild, M = sim.spec.M;
  if (sim.aCC.active) return 0;
  if (s === M.arcaneBlast) { let c = s.cost * (1 + s.stackCost * sim.aAB.stacks); if (sim.aAP.active) c *= M.arcanePower.cost; return Math.round(c); }
  if (s === M.arcaneMissiles && sim.aMB.active) return 0;
  let c = s.cost;
  if (schoolHas(s, 'frost')) c *= 1 - M.frostChanneling.cost * b.frostChanneling;
  if (sim.aAP.active) c *= M.arcanePower.cost;
  return Math.round(c);
}

// ---- casting a damage spell ----
function mageCast(sim, s, instant) {
  const b = sim.kitBuild, M = sim.spec.M, cost = mageManaCost(sim, s);
  const usedCC = sim.aCC.active; if (usedCC) sim.aCC.expire();
  const pomUsed = sim.pom && s.cast >= 1.5 && s !== M.arcaneMissiles; if (pomUsed) sim.pom = false;
  let ct = instant ? 0 : mageCastTime(sim, s);
  if (pomUsed) ct = 0;
  if (s === M.pyroblast && !pomUsed) sim.aHeat.expire();         // build 70425: Heating Up is not consumed by a Presence of Mind Pyroblast
  const extra = 1;
  if (s === M.arcaneWrath) sim.cd.arcaneWrath = sim.now + M.arcaneWrath.cd;
  if (s === M.arcaneMissiles) return channelMissiles(sim, s, cost, extra);
  const baseCost = s.cost;
  return beginCast(sim, s, ct, cost, () => {
    const m = specMods(sim, s, false, extra);
    const wc = s === M.coneOfCold ? sim.aWC.stacks : 0;                 // Winter's Chill stacks are spent by the Cone of Cold
    if (s === M.coneOfCold) m.dmg *= 1 + M.improvedConeOfCold.byRank[b.improvedConeOfCold || 0];
    if (wc) { m.dmg *= 1 + M.wintersChill.dmg * wc; sim.aWC.expire(); }
    const raw = s.min + (s.max - s.min) * sim.rng() + (sim.stats.sp + abSpell(sim, s)) * (s.coeff + M.wintersChill.sp * wc);
    const r = resolveSpell(sim, s.name, raw, m);
    afterHit(sim, s, r, m, baseCost);
    if (s === M.arcaneBlast && r.outcome !== 'miss') sim.aAB.apply(1, sim.aAB.active ? sim.aAB.endsAt - sim.now : undefined);   // the 15 s run from the first cast
    if (r.outcome !== 'miss' && s.dot) {
      const total = s.dot.total + sim.stats.sp * (s.dot.coeff || 0);
      applyDot(sim, s.name + ' (DoT)', total * m.dmg * (1 - sim.target.spellMitigation) * sim.target.spellTaken, s.dot.ticks, s.dot.interval);
      if (s === M.fireball) markFx(sim, 'Fireball', s.dot.ticks * s.dot.interval); else if (s === M.pyroblast) markFx(sim, 'Pyroblast', s.dot.ticks * s.dot.interval);
    }
  });
}
function afterHit(sim, s, r, m, baseCost) {
  const b = sim.kitBuild, M = sim.spec.M;
  if (sim.aFoF.active && s !== M.arcaneMissiles && --sim.fof <= 0) sim.aFoF.expire();   // Fingers of Frost: each spell uses a charge
  if (r.outcome === 'miss') return;
  const crit = r.outcome === 'crit', fire = schoolHas(s, 'fire'), frost = schoolHas(s, 'frost');
  if (b.arcaneConcentration && s !== sim.spec.M.arcaneMissiles && sim.rng() < M.arcaneConcentration.chance * b.arcaneConcentration) sim.aCC.apply();
  if (crit && (fire || frost) && b.masterOfElements) gainMana(sim, baseCost * M.masterOfElements.refund * b.masterOfElements);
  if (fire) {
    if (sim.aComb.active) { sim.aComb.apply(1); if (crit && ++sim.combCrits >= 3) { sim.aComb.expire(); sim.combCrits = 0; } }
    if (crit && b.ignite) { const total = r.dmg * M.ignite.frac * b.ignite; applyDot(sim, 'Ignite', total, 2, 2); markFx(sim, 'Ignite', 4); }
  }
  if (crit && s.heat && b.heatingUp) sim.aHeat.apply(1);
  if (s === M.fireBlast && b.heatingUp) sim.aHeat.apply(1);      // build 70425: Fire Blast always adds a charge (two on a critical strike)
  if (s === M.scorch && b.improvedScorch && sim.rng() < Math.min(1, M.improvedScorch.chance * b.improvedScorch)) sim.aScorch.apply(1);
  if ((s === M.frostbolt || s === M.iceLance) && b.wintersChill && sim.rng() < M.wintersChill.chance * b.wintersChill) sim.aWC.apply(1);   // Frostbolt and the Fingers of Frost Ice Lance only
  if (s === M.frostbolt && b.fingersOfFrost && sim.rng() < M.fingersOfFrost.chance) { sim.fof = b.fingersOfFrost; sim.aFoF.apply(); }
  if (b.missileBarrage) {                                       // build 70425: 2 ranks; Arcane Blast 20% / 40%, each Arcane Missiles hit 5% / 10%, Arcane Wrath / Fireball / Frostbolt / Frostfire Bolt 10% / 20%
    const p = s === M.arcaneBlast ? M.missileBarrage.ab : s === M.arcaneMissiles ? M.missileBarrage.am : (s === M.fireball || s === M.frostbolt || s === M.frostfireBolt || s === M.arcaneWrath) ? M.missileBarrage.other : 0;
    if (p && sim.rng() < p * b.missileBarrage) sim.aMB.apply();
  }
}
function channelMissiles(sim, s, cost, extra = 1) {
  const M = sim.spec.M, barrage = sim.aMB.active; if (barrage) sim.aMB.expire();
  const total = s.total + (sim.stats.sp + abSpell(sim, s)) * s.coeff, per = total / s.ticks, step = barrage ? 0.5 : 1;
  const dur = step * s.ticks / sim.hasteMult();
  const m0 = specMods(sim, s, false, extra);
  sim.gcdReadyAt = sim.now + SPELL_GCD; spendMana(sim, cost); sim.entry(s.name).casts++;
  sim.casting = { name: s.name, endsAt: sim.now + dur };
  for (let i = 1; i <= s.ticks; i++) sim.schedule(dur * i / s.ticks, () => {
    const r = resolveSpell(sim, s.name, per, specMods(sim, s, false, extra));
    afterHit(sim, s, r, m0, s.cost / s.ticks);
  });
  sim.schedule(dur, () => { sim.casting = null; sim.lastCastAt = sim.now; sim.poke(0); });
  return dur;
}

// ---- rotation ----
function mageRotate(sim, b, M) {
  const now = sim.now;
  if (sim.casting) return sim.casting.endsAt - now;
  const rem = sim.fightLen - now;
  // mana potion (off the global cooldown)
  if (b.usePotion && now >= sim.cd.potion && sim.mana <= sim.manaMax - (M.manaPotion.min + M.manaPotion.max) / 2 && rem > 20) {
    sim.cd.potion = now + M.manaPotion.cd; sim.entry('Mana Potion').casts++;
    gainMana(sim, M.manaPotion.min + (M.manaPotion.max - M.manaPotion.min) * sim.rng());
  }
  if (b.useGem && now >= sim.cd.gem && sim.mana <= sim.manaMax - (M.manaGem.min + M.manaGem.max) / 2 && rem > 15) {
    sim.cd.gem = now + M.manaGem.cd; sim.entry('Mana Gem').casts++;
    gainMana(sim, M.manaGem.min + (M.manaGem.max - M.manaGem.min) * sim.rng());
  }
  useRune(sim, b);
  if (b.innervate && now >= sim.cd.innervate && sim.mana < 0.5 * sim.manaMax) { sim.cd.innervate = now + M.innervate.cd; sim.entry('Innervate').casts++; sim.aInn.apply(); }
  if (b.useCooldowns) {
    if (b.combustion && now >= sim.cd.combustion && !sim.aComb.active) { sim.cd.combustion = now + M.combustion.cd; sim.entry('Combustion').casts++; sim.aComb.apply(1); sim.combCrits = 0; }
    if (b.arcanePower && now >= sim.cd.arcanePower) { sim.cd.arcanePower = now + M.arcanePower.cd; sim.entry('Arcane Power').casts++; sim.aAP.apply(); }
    if (b.presenceOfMind && now >= sim.cd.presenceOfMind && !sim.pom && b.rotation !== 'arcane') { sim.cd.presenceOfMind = now + M.presenceOfMind.cd; sim.entry('Presence of Mind').casts++; sim.pom = true; }
  }
  const gcdLeft = sim.gcdReadyAt - now;
  if (gcdLeft > 1e-9) return gcdLeft;
  const rotation = b.rotation;
  const instantOnly = sim.moving;
  const pick = () => {
    if (rotation === 'frost' && b.wintersChill && now >= sim.cd.cone && sim.aWC.stacks > 0 && (sim.aWC.stacks >= M.wintersChill.max || sim.aWC.endsAt - now < 1.6)) return M.coneOfCold;   // spend the Winter's Chill stacks on Cone of Cold
    if (rotation === 'frost') return (b.iceLance && sim.aFoF.active && now >= sim.cd.fireBlast) ? M.iceLance : M.frostbolt;
    if (rotation === 'arcane') {
      // build 70425: stack Arcane Blast to the cap (15% of the Intellect as spell damage each, 15 s from the first cast), spend the stacks on Arcane Wrath (every 6 s) and Arcane Missiles
      if (b.arcaneBlast && sim.arcaneBurst && sim.aAB.stacks < M.arcaneBlast.maxStacks) return M.arcaneBlast;
      if (b.arcaneWrath && sim.awBetter && now >= sim.cd.arcaneWrath) return M.arcaneWrath;
      return M.arcaneMissiles;
    }
    // fire
    if (b.onlyFiller) return b.filler === 'frostfire' ? M.frostfireBolt : M.fireball;      // harness layer: filler only
    if (b.improvedScorch && !sim.aScorch.active || (b.improvedScorch && sim.aScorch.stacks < M.improvedScorch.max) || (b.improvedScorch && sim.aScorch.endsAt - now < 6)) return M.scorch;
    if (now >= sim.cd.fireBlast) return M.fireBlast;
    if (b.pyroblast && (sim.pom || sim.aHeat.stacks >= 2)) return M.pyroblast;
    if (b.filler === 'fireball') return M.fireball;
    if (b.filler === 'frostfire') return M.frostfireBolt;
    return sim.est(M.frostfireBolt) > sim.est(M.fireball) ? M.frostfireBolt : M.fireball;
  };
  let s = pick();
  if (instantOnly && s.cast > 0 && !sim.pom) {      // moving: only instant spells
    const alt = (b.iceLance && sim.aFoF.active && rotation === 'frost' && now >= sim.cd.fireBlast) ? M.iceLance : (rotation === 'frost' && b.wintersChill && now >= sim.cd.cone && sim.aWC.stacks > 0) ? M.coneOfCold : (b.rotation === 'fire' && now >= sim.cd.fireBlast) ? M.fireBlast : null;
    if (!alt) return 0.25;
    s = alt;
  }
  // out of mana: Evocation, else wait for the regeneration
  if (mageManaCost(sim, s) > sim.mana) {
    if (b.useEvocation && now >= sim.cd.evocation && rem > 10) {
      sim.cd.evocation = now + M.evocation.cd; sim.entry('Evocation').casts++;
      sim.gcdReadyAt = now + SPELL_GCD; sim.casting = { name: 'Evocation', endsAt: now + M.evocation.duration };
      const per = M.evocation.restore * sim.manaMax / 4;
      for (let i = 1; i <= 4; i++) sim.schedule(2 * i, () => gainMana(sim, per));
      sim.schedule(M.evocation.duration, () => { sim.casting = null; sim.lastCastAt = sim.now; sim.poke(0); });
      return M.evocation.duration;
    }
    sim.manaOom += 0.1;
    return 0.1;
  }
  if (s === M.fireBlast) sim.cd.fireBlast = now + M.fireBlast.cd - M.wakeOfFire.cd * b.wakeOfFire;
  if (s === M.coneOfCold) sim.cd.cone = now + M.coneOfCold.cd;
  if (s === M.iceLance) sim.cd.fireBlast = now + M.iceLanceCd;       // shared cooldown with Fire Blast (build 70753)
  return mageCast(sim, s, s.cast === 0);
}

// Arcane Wrath (3.5 s cast, 6 s cooldown) is only cast when it deals more per second than Arcane Missiles (mana folded in the same way as for the burst).
function arcaneWrathBetter(sim, M, b) {
  if (!b.arcaneWrath || b.rotation !== 'arcane') return false;
  const st = sim.stats, aw = M.arcaneWrath, am = M.arcaneMissiles, h = sim.hasteMult();
  const dmgOf = (s, spExtra, mid) => { const m = specMods(sim, s, true); const crit = 1 + Math.min(1, st.crit + m.crit) * 0.5 * (1 + m.critBonus), hit = Math.min(0.99, 1 - sim.target.spellMiss + st.hit + m.hit); return (mid + (st.sp + spExtra) * s.coeff) * crit * hit * m.dmg; };
  const awD = dmgOf(aw, aw.manaSp * sim.manaMax, (aw.min + aw.max) / 2), amD = dmgOf(am, 0, am.total);
  const budget = sim.manaMax / 180 + (st.mp5 || 0) / 5 + 8;
  return awD / Math.max(aw.cast / h, aw.cost / budget) > amD / Math.max(am.cast / h, am.cost / budget);
}

// Arcane (build 1.60.1.70425): is "four Arcane Blasts, then Arcane Wrath and Arcane Missiles with the stacks" better than Arcane Wrath + Arcane Missiles alone?
// Each Arcane Blast stack gives 15% of the Intellect as spell damage for 15 s. Compared on damage per second with the mana cost folded in
// (damage per second of mana-limited play: dmg / max(time, mana / manaRate)).
function arcaneBurstBetter(sim, M, b) {
  if (!b.arcaneBlast || b.rotation !== 'arcane') return false;
  const st = sim.stats, ab = M.arcaneBlast, am = M.arcaneMissiles, aw = b.arcaneWrath ? M.arcaneWrath : null;
  const boost = ab.spPerInt * (sim.abInt || st.int || 0), h = sim.hasteMult();
  const dmgOf = (s, spExtra, mid) => {
    const m = specMods(sim, s, true);
    const crit = 1 + Math.min(1, st.crit + m.crit) * 0.5 * (1 + m.critBonus), hit = Math.min(0.99, 1 - sim.target.spellMiss + st.hit + m.hit);
    return (mid + (st.sp + spExtra) * s.coeff) * crit * hit * m.dmg;
  };
  const abMid = (ab.min + ab.max) / 2, awMid = aw ? (aw.min + aw.max) / 2 : 0, awExtra = aw ? aw.manaSp * sim.manaMax : 0;
  let dmg = 0, mana = 0, time = 0;
  for (let i = 0; i < ab.maxStacks; i++) { dmg += dmgOf(ab, boost * i, abMid); mana += ab.cost * (1 + ab.stackCost * i); time += ab.cast / h; }
  if (aw) { dmg += dmgOf(aw, boost * ab.maxStacks + awExtra, awMid); mana += aw.cost; time += aw.cast / h; }
  dmg += dmgOf(am, boost * ab.maxStacks, am.total); mana += am.cost; time += am.cast / h;
  let pd = dmgOf(am, 0, am.total), pm = am.cost, pt = am.cast / h;
  if (aw) { pd += dmgOf(aw, awExtra, awMid); pm += aw.cost; pt += aw.cast / h; }
  const rate = (st.mp5 || 0) / 5 + 0.0;                       // mana regained per second while casting (gear only)
  const budget = sim.manaMax / 180 + rate + 8;                // rough sustainable mana per second over a 3-minute fight (pool + potions + regen)
  return dmg / Math.max(time, mana / budget) > (pd / Math.max(pt, pm / budget)) * 1.05;
}

// ---- warlock.js ----
// Warlock kit (Affliction / Destruction / Demonology-with-sacrifice share one priority list; the specs differ by
// talents). Numbers are WoW: Forever's own where the client tables have them (Corruption, Immolate, Shadow Bolt,
// Conflagrate, Incinerate, Soul Fire, Wrack, Siphon Life, Bane of Doom) and the talent tooltips; ASSUMED = Classic
// 1.12 value kept until Forever's table is sourced: Bane of Agony, Shadowburn, Life Tap, the Imp's Firebolt, Demonic Rune
// style mana items, spell hit/crit/mana formulas (character.js), Soul Shards (not limited: shards are assumed available).
// Periodic effects use the client's per-tick spell coefficient (sp_coeff x number of ticks) and can crit (can_crit).

const WARLOCK = {
  shadowBolt: { name: 'Shadow Bolt', schools: ['shadow'], destruction: true, cast: 3, cost: 380, min: 253.3, max: 282.7, coeff: 0.857 },
  incinerate: { name: 'Incinerate', schools: ['fire'], destruction: true, cast: 2.5, cost: 325, min: 190, max: 245, coeff: 0.714, immolateBonus: 1.25 },
  immolate: { name: 'Immolate', schools: ['fire'], destruction: true, cast: 2, cost: 380, flat: 158, coeff: 0.2, dot: { total: 275, ticks: 5, interval: 3, coeff: 0.13 } },
  conflagrate: { name: 'Conflagrate', schools: ['fire'], destruction: true, cast: 0, cost: 255, min: 220, max: 344, coeff: 0.429, cd: 10 },
  soulFire: { name: 'Soul Fire', schools: ['fire'], destruction: true, cast: 6, cost: 335, min: 334, max: 528, coeff: 1, cd: 60 },
  shadowburn: { name: 'Shadowburn', schools: ['shadow'], destruction: true, cast: 0, cost: 365, min: 450, max: 502, coeff: 0.429, cd: 15 },   // ASSUMED (Classic)
  corruption: { name: 'Corruption', schools: ['shadow'], cast: 2, cost: 340, dot: { total: 438, ticks: 6, interval: 3, coeff: 0.2 } },
  agony: { name: 'Bane of Agony', schools: ['shadow'], cast: 0, cost: 265, dot: { total: 1044, ticks: 12, interval: 2, coeff: 0.1 } },        // ASSUMED (Classic rank 6, coeff 1.2 over 12 ticks)
  doom: { name: 'Bane of Doom', schools: ['shadow'], cast: 0, cost: 300, cd: 60, dot: { total: 1742, ticks: 1, interval: 60, coeff: 4 } },
  siphonLife: { name: 'Siphon Life', schools: ['shadow'], cast: 0, cost: 365, dot: { total: 410, ticks: 10, interval: 3, coeff: 0.05 } },
  wrack: { name: 'Wrack', schools: ['shadow'], cast: 0, cost: 200, dot: { total: 216, ticks: 6, interval: 1, coeff: 0.143 }, vuln: 0.10, dur: 6 },
  lifeTap: { restore: 424 },                                                                                  // ASSUMED (Classic rank 6), health is assumed to be healed back
  manaPotion: { cd: 120, min: 1350, max: 2250 },                                                              // ASSUMED (Major Mana Potion)
  manaGem: { cd: 120, min: 1073, max: 1127 },
  imp: { cast: 2, min: 105, max: 115, spCoeff: 0.15, crit: 0.05, miss: 0.06 },                                  // ASSUMED (Classic Firebolt rank 7, pet scaling)
  sacrifice: 0.15,
  // talents, per rank (Forever tooltips; per-rank = last rank / max rank)
  suppression: { hit: 0.01 }, improvedCorruption: { cast: 0.4, dmg: 0.02 }, improvedLifeTap: { restore: 0.10 },
  pandemic: { critBonus: 1 / 3 }, malevolence: { crit: 0.01 }, nightfall: { chance: 0.02 }, shadowMastery: { dmg: 0.02 }, improvedBaneOfAgony: { dmg: 0.05 },
  improvedShadowBolt: { dmg: 0.04, dur: 12 }, bane: { cast: 0.1, soulFire: 0.4 }, cataclysm: { cost: 0.10 / 3 }, aftermath: { dmg: 0.10 }, ruin: { critBonus: 0.2 },
  agonizingFlames: { dmg: 0.10 / 3 }, fireAndBrimstone: { crit: 0.25 / 3 }, shadowAndFlame: { dmg: 0.04, dur: 20 }, decimation: { cd: 0.45 },
  demonicKnowledge: { sp: 20 }, masterDemonologist: { dmg: 0.02 }, unholyPower: { pet: 0.02 }, improvedImp: { pet: 0.10 }, felVitality: { mana: 0.05 },
  soulSiphon: { dmg: 0.12 },
};

const WARLOCK_DEFAULT_BUILD = {
  suppression: 0, improvedCorruption: 0, improvedLifeTap: 0, pandemic: 0, malevolence: 0, nightfall: 0, shadowMastery: 0, improvedBaneOfAgony: 0,
  siphonLife: 0, wrack: 0, soulSiphon: 0,
  improvedShadowBolt: 0, bane: 0, cataclysm: 0, aftermath: 0, ruin: 0, shadowburn: 0, agonizingFlames: 0, conflagrate: 0, fireAndBrimstone: 0, shadowAndFlame: 0, incinerate: 0,
  decimation: 0, demonicKnowledge: 0, masterDemonologist: 0, unholyPower: 0, improvedImp: 0, felVitality: 0, demonicSacrifice: 0,
  rotation: 'affliction', curse: 'auto', filler: 'auto', pet: 'imp', sacrifice: 'none', useCooldowns: true, usePotion: true, useGem: true, immolate: 'auto',
};

const warlockParseCast = (c) => (typeof c === 'string' ? (c === 'instant' ? 0 : parseFloat(c)) : c);

function warlockKit(build = {}, data = null) {
  const b = Object.assign({}, WARLOCK_DEFAULT_BUILD, build), W = JSON.parse(JSON.stringify(WARLOCK));
  const a = data && data.warlock && data.warlock.abilities;
  if (a) {
    const pull = (key, id) => {
      const x = a[id]; if (!x) return;
      const d = (x.effects || []).find((e) => e.kind === 'direct_damage'), p = (x.effects || []).find((e) => e.kind === 'periodic_damage'), s = W[key];
      if (d && d.dmg_range) { s.min = d.dmg_range[0]; s.max = d.dmg_range[1]; s.coeff = d.sp_coeff; }
      if (d && d.flat !== undefined) { s.flat = d.flat; s.coeff = d.sp_coeff; }
      if (p && s.dot) { s.dot.total = p.total_damage; s.dot.interval = p.tick_interval_sec; s.dot.ticks = Math.round(p.duration_sec / p.tick_interval_sec); s.dot.coeff = p.sp_coeff || 0; }
      if (x.resource_cost && x.resource_cost.mana) s.cost = x.resource_cost.mana;
      s.cast = warlockParseCast(x.cast_time);
    };
    pull('shadowBolt', 'warlock_shadow_bolt'); pull('immolate', 'warlock_immolate'); pull('corruption', 'warlock_corruption');
    const fut = (n) => (data.warlock.future || []).find((f) => f.name === n);
    const range = (r) => { const e = r.effects.find((x) => x.effect === 2); const mid = e.base + e.per_level * Math.max(0, 60 - r.spell_level) + 1; return [mid * (1 - e.variance / 2), mid * (1 + e.variance / 2), e.sp_coeff]; };
    const direct = (key, name) => { const f = fut(name); if (!f) return; const [lo, hi, co] = range(f.rank); Object.assign(W[key], { min: lo, max: hi, coeff: co, cost: f.rank.cost.amount, cast: f.rank.cast_ms / 1000 }); if (f.rank.cooldown_ms) W[key].cd = f.rank.cooldown_ms / 1000; };
    direct('conflagrate', 'Conflagrate'); direct('incinerate', 'Incinerate'); direct('soulFire', 'Soul Fire');
    const dotOf = (key, name, aura) => { const f = fut(name); if (!f) return; const e = f.rank.effects.find((x) => x.aura === aura); if (!e) return; const ticks = Math.max(1, Math.round(f.rank.duration_ms / e.period_ms)); Object.assign(W[key].dot, { total: e.base * ticks, ticks, interval: e.period_ms / 1000, coeff: e.sp_coeff }); W[key].cost = f.rank.cost.amount; if (f.rank.cooldown_ms) W[key].cd = f.rank.cooldown_ms / 1000; };
    dotOf('siphonLife', 'Siphon Life', 53); dotOf('wrack', 'Wrack', 3); dotOf('doom', 'Bane of Doom', 3);
  }
  // Blizzard's notes of 3 Nov 2026, not in the client tables yet (read 2026-11-03): Wrack's spell damage coefficient doubled (0.286 for 6 s) and its base damage per second at level 60 is 86 (36 before);
  // Shadow and Flame is 4% per rank (2% before). Applied only while the client still holds the old Wrack base (36 a second).
  if (W.wrack.dot.total / W.wrack.dot.ticks < 60) { W.wrack.dot.total = 86 * W.wrack.dot.ticks; W.wrack.dot.coeff = 0.286; }
  // Hotfix 10 Nov 2026: Wrack damage -30 %, no longer raises the periodic damage of the target, and it is now a 6 s channel that makes Siphon Life, Corruption and Bane of Agony
  // tick twice as fast while it lasts. The channel (6 s of casting) and its own damage are simulated; the faster ticks are NOT (only a few ticks a fight would be gained back
  // from the dots that get refreshed early), so Affliction is a slight underestimate. Soul Siphon: 4/8/12 % per Corruption, Siphon Life and Bane of Agony on the target, max 36 %.
  W.wrack.dot.total *= 0.7; W.wrack.dot.coeff *= 0.7; W.wrack.cast = 6; W.wrack.vuln = 0; W.soulSiphon.dmg = 0.04;

  return {
    name: 'warlock', build: b, W,
    setup(sim) {
      sim.player.resource = 'mana'; sim.kitBuild = b;
      const st = sim.stats;
      sim.manaMaxExtra = Math.floor(st.mana * W.felVitality.mana * b.felVitality);
      setupMana(sim, { manaMax: st.mana + sim.manaMaxExtra, mp5: st.mp5 || 0, spiritRegen: spiritRegenPerSec({ int: st.int, spi: st.spi }), castingFraction: 0 });
      sim.critBase = 0; sim.regenMult = 1;
      sim.cd = { gem: 0, potion: 0, conflagrate: 0, soulFire: 0, shadowburn: 0, doom: 0 };
      sim.trance = false;
      const petOn = b.pet === 'imp' && !(b.sacrifice !== 'none' && b.demonicSacrifice);
      sim.petOn = petOn;
      sim.spBonus = petOn ? W.demonicKnowledge.sp * b.demonicKnowledge : 0;           // Demonic Knowledge: +33% of level per rank while a demon is out
      sim.sacrificed = b.sacrifice !== 'none' && b.demonicSacrifice ? b.sacrifice : null;
      sim.aISB = sim.addAura({ name: 'Shadow Vulnerability', duration: W.improvedShadowBolt.dur });
      sim.aSF = sim.addAura({ name: 'Shadow and Flame', duration: W.shadowAndFlame.dur });
      sim.aWrack = sim.addAura({ name: 'Wrack', duration: W.wrack.dur });
      sim.aTrance = sim.addAura({ name: 'Shadow Trance', duration: Infinity });
      sim.aDecim = sim.addAura({ name: 'Decimation', duration: 10 });
      // Heretic Raiment (Sanctified set 1954, Wowhead Forever text): 2 pieces = a non-periodic Shadow / Fire crit burns for 25 % of its damage over 4 s; 4 = Shadow Bolt and Soul Fire +30 % against a target with Corruption
      // (Haunt, Chaos Bolt and Shadow Cleave are not in the kit); 6 = a periodic crit gives +20 % spell haste for 15 s (Backdraft's extra 12 % is not simulated)
      { const hr = setPieces(sim, 1954); sim.hrSet = { two: hr >= 2, four: hr >= 4, six: hr >= 6 }; }
      sim.aHeretic = sim.addAura({ name: 'Heretic Raiment (6)', duration: 15, mods: { hasteMult: 1.2 } });
      // the Imp's Firebolt: independent cast loop, uses the warlock's spell power
      if (petOn) {
        const bolt = () => {
          const I = W.imp, e = sim.entry('Imp Firebolt'); e.casts++;
          if (sim.rng() < I.miss) { e.misses++; } else {
            const sp = ((st.sp || 0) + sim.spBonus) * I.spCoeff;
            let d = I.min + (I.max - I.min) * sim.rng() + sp;
            d *= (1 + W.improvedImp.pet * b.improvedImp) * (1 + W.unholyPower.pet * b.unholyPower) * (1 + W.masterDemonologist.dmg * b.masterDemonologist) * (1 + (sim.player.racialPetDmg || 0));      // Orc Command: +5% pet damage (announced 2026-10-26/27)
            const crit = sim.rng() < I.crit; if (crit) d *= SPELL_CRIT_MULT;
            sim.record('Imp Firebolt', d * (1 - sim.target.spellMitigation) * sim.target.spellTaken, crit ? 'crit' : 'hit');
          }
          sim.schedule(I.cast, bolt);
        };
        sim.schedule(0.5, bolt);
      }
      sim.est = (s) => {
        const sp = (st.sp || 0), m = mods(sim, s, true);
        const mid = s.min !== undefined ? (s.min + s.max) / 2 : s.flat;
        const bonus = s === W.incinerate && dotActive(sim, 'Immolate') ? W.incinerate.immolateBonus : 1;
        const hit = Math.min(0.99, 1 - sim.target.spellMiss + st.hit + m.hit), crit = Math.min(1, st.crit + m.crit);
        return ((mid + (sp + sim.spBonus) * s.coeff) * bonus * (1 + crit * 0.5 * (1 + m.critBonus)) * hit) * m.dmg / Math.max(warlockCastTime(sim, s), SPELL_GCD);
      };
    },
    start() {},
    rotate(sim) { return warlockRotate(sim, b, W); },
  };
}

// ---- modifiers ----
function has(s, x) { return s.schools.indexOf(x) >= 0; }
function mods(sim, s, noAuras, periodic) {
  const b = sim.kitBuild, W = sim.spec.W;
  let hit = W.suppression.hit * b.suppression, crit = 0, dmg = 1, critBonus = 0;
  const shadow = has(s, 'shadow'), fire = has(s, 'fire');
  if (shadow) { crit += W.malevolence.crit * b.malevolence; dmg *= 1 + W.shadowMastery.dmg * b.shadowMastery; if (sim.sacrificed === 'imp') dmg *= 1 + W.sacrifice; }
  if (fire && sim.sacrificed === 'succubus') dmg *= 1 + W.sacrifice;
  if (s.destruction) { critBonus += W.ruin.critBonus * b.ruin; dmg *= 1 + W.agonizingFlames.dmg * b.agonizingFlames; }
  if (periodic) { if (shadow) critBonus += W.pandemic.critBonus * b.pandemic; }
  if (s === W.conflagrate) crit += W.fireAndBrimstone.crit * b.fireAndBrimstone;
  if (!noAuras) {
    if (shadow) {
      if (sim.aISB.active) dmg *= 1 + W.improvedShadowBolt.dmg * b.improvedShadowBolt;
      if (sim.aSF.active) dmg *= 1 + W.shadowAndFlame.dmg * b.shadowAndFlame;
      if (periodic && sim.aWrack.active && s !== W.wrack) dmg *= 1 + W.wrack.vuln;
      if (sim.hrSet.four && (s === W.shadowBolt || s === W.soulFire) && dotActive(sim, 'Corruption')) dmg *= 1.3;      // set bonus (4)
    }
  }
  return { hit, crit, dmg, critBonus };
}
function warlockCastTime(sim, s) {
  const b = sim.kitBuild, W = sim.spec.W;
  let t = s.cast;
  if (s === W.shadowBolt || s === W.immolate || s === W.incinerate) t -= W.bane.cast * b.bane;
  if (s === W.soulFire) { t -= W.bane.soulFire * b.bane; if (sim.aDecim.active) t *= 1 - 0.2 * b.decimation; }
  if (s === W.corruption) t -= W.improvedCorruption.cast * b.improvedCorruption;
  if (s === W.shadowBolt && sim.aTrance.active) t = 0;
  return Math.max(0, t);
}
function warlockManaCost(sim, s) {
  const b = sim.kitBuild, W = sim.spec.W;
  let c = s.cost;
  if (s.destruction) c *= 1 - W.cataclysm.cost * b.cataclysm;
  if (s === W.soulFire && sim.aDecim.active) return 0;
  return Math.round(c);
}

// ---- cast a spell (direct part, then the periodic part when it landed) ----
function warlockCast(sim, s) {
  const b = sim.kitBuild, W = sim.spec.W, st = sim.stats;
  const cost = warlockManaCost(sim, s);
  const tranced = s === W.shadowBolt && sim.aTrance.active; if (tranced) sim.aTrance.expire();
  const ct = tranced ? 0 : warlockCastTime(sim, s);
  return beginCast(sim, s, ct, cost, () => {
    let landed = true;
    if (s.min !== undefined || s.flat !== undefined) {
      const m = mods(sim, s, false);
      let raw = (s.min !== undefined ? s.min + (s.max - s.min) * sim.rng() : s.flat * (s === W.immolate ? 1 + W.aftermath.dmg * b.aftermath : 1)) + (st.sp + sim.spBonus) * s.coeff;
      if (s === W.incinerate && dotActive(sim, 'Immolate')) raw *= W.incinerate.immolateBonus;
      const r = resolveSpell(sim, s.name, raw, m);
      landed = r.outcome !== 'miss';
      if (landed) afterDirect(sim, s, r);
    } else {
      // pure damage-over-time spells need a hit roll
      const m = mods(sim, s, false, true);
      const hit = Math.min(0.99, 1 - sim.target.spellMiss + st.hit + m.hit);
      const e = sim.entry(s.name);
      if (sim.rng() >= hit) { e.misses++; landed = false; }
    }
    if (landed && s.dot) startDot(sim, s);
  });
}
function afterDirect(sim, s, r) {
  const b = sim.kitBuild, W = sim.spec.W;
  if (s === W.shadowBolt && r.outcome === 'crit' && b.improvedShadowBolt) sim.aISB.apply();
  if (r.outcome === 'crit' && sim.hrSet.two && (has(s, 'shadow') || has(s, 'fire'))) {      // set bonus (2): Burn, 25 % of the crit over 4 s
    const per = r.dmg * 0.25 / 4; for (let i = 1; i <= 4; i++) sim.schedule(i, () => sim.record('Heretic Raiment (2)', per, 'hit', true));
  }
  if (s === W.conflagrate) { if (b.shadowAndFlame) sim.aSF.apply(); if (!(b.shadowAndFlame && sim.rng() < 0.2 * b.shadowAndFlame)) cancelDot(sim, 'Immolate'); }
  if (s === W.shadowburn && b.shadowAndFlame) { /* fire bonus not tracked separately: Shadowburn's fire window is folded into Conflagrate's shadow window */ }
  if ((s === W.shadowBolt || s === W.incinerate) && b.decimation && sim.targetHealthPct() < 0.35) sim.aDecim.apply();
}
function startDot(sim, s) {
  const b = sim.kitBuild, W = sim.spec.W, st = sim.stats, d = s.dot;
  const m = mods(sim, s, false, true);
  const mit = s === W.immolate ? sim.target.spellMitigation : sim.target.spellMitigation / 10;       // Immolate has a direct hit; the other curses and afflictions are pure damage over time (WoWSims)
  let per = (d.total / d.ticks + (st.sp + sim.spBonus) * d.coeff) * m.dmg * (1 - mit) * sim.target.spellTaken;
  if (s === W.corruption) per *= 1 + W.improvedCorruption.dmg * b.improvedCorruption;
  if (s === W.agony) per *= 1 + W.improvedBaneOfAgony.dmg * b.improvedBaneOfAgony;
  if (s === W.wrack) { sim.aWrack.apply(); if (b.soulSiphon) per *= 1 + Math.min(3, activeAfflictions(sim)) * W.soulSiphon.dmg * b.soulSiphon; }
  const critChance = Math.max(0, Math.min(1, st.crit + m.crit - (sim.target.spellCritSuppression || 0)));
  const critMult = spellCritMult(sim, m.critBonus);
  const nf = (s === W.corruption || s === W.wrack) && b.nightfall ? () => { if (sim.rng() < W.nightfall.chance * b.nightfall) sim.aTrance.apply(); } : null;
  const onTick = nf || sim.hrSet.six ? (r) => { if (nf) nf(); if (sim.hrSet.six && r && r.crit) sim.aHeretic.apply(); } : null;      // set bonus (6): periodic crit
  applyDotCrit(sim, s.name, per, d.ticks, d.interval, () => { const c = sim.rng() < critChance; return { crit: c, mult: c ? critMult : 1 }; }, onTick);
}
function wrackDps(sim, W, b) {
  const d = W.wrack.dot, m = mods(sim, W.wrack, false, true), ss = b.soulSiphon ? 1 + Math.min(3, activeAfflictions(sim)) * W.soulSiphon.dmg * b.soulSiphon : 1;
  return (d.total / d.ticks + (sim.stats.sp + sim.spBonus) * d.coeff) * d.ticks * m.dmg * ss / Math.max(warlockCastTime(sim, W.wrack), 1.5);
}
function activeAfflictions(sim) { return ['Corruption', 'Bane of Agony', 'Siphon Life'].filter((n) => dotActive(sim, n)).length; }

// ---- rotation ----
function warlockRotate(sim, b, W) {
  const now = sim.now, rem = sim.fightLen - now;
  if (sim.casting) return sim.casting.endsAt - now;
  if (b.usePotion && now >= sim.cd.potion && sim.mana <= sim.manaMax - (W.manaPotion.min + W.manaPotion.max) / 2 && rem > 20) {
    sim.cd.potion = now + W.manaPotion.cd; sim.entry('Mana Potion').casts++;
    gainMana(sim, W.manaPotion.min + (W.manaPotion.max - W.manaPotion.min) * sim.rng());
  }
  if (b.useGem && now >= sim.cd.gem && sim.mana <= sim.manaMax - (W.manaGem.min + W.manaGem.max) / 2 && rem > 15) {
    sim.cd.gem = now + W.manaGem.cd; sim.entry('Mana Gem').casts++;
    gainMana(sim, W.manaGem.min + (W.manaGem.max - W.manaGem.min) * sim.rng());
  }
  const gcdLeft = sim.gcdReadyAt - now;
  if (gcdLeft > 1e-9) return gcdLeft;
  const destro = b.rotation === 'destruction';
  if (b.fillerOnly) { const s0 = W.shadowBolt; const need0 = warlockManaCost(sim, s0); if (need0 > sim.mana) { sim.gcdReadyAt = now + SPELL_GCD; sim.entry('Life Tap').casts++; gainMana(sim, (W.lifeTap.restore + (sim.stats.spi || 0)) * (1 + W.improvedLifeTap.restore * b.improvedLifeTap)); return SPELL_GCD; } return warlockCast(sim, s0); }      // harness layer
  const useDoom = b.curse === 'doom';             // 'auto' = Bane of Agony: it beats Bane of Doom over a 180 s fight (and it is Icy Veins' choice)
  const filler = (() => {
    const cands = [W.shadowBolt];
    if (b.incinerate) cands.push(W.incinerate);
    if (b.filler === 'shadowBolt') return W.shadowBolt;
    if (b.filler === 'incinerate' && b.incinerate) return W.incinerate;
    return cands.sort((x, y) => sim.est(y) - sim.est(x))[0];
  })();
  const refresh = (s, margin) => dotLeft(sim, s.name) <= margin + warlockCastTime(sim, s) && (rem > 6);
  const wantImmolate = b.immolate === true || (b.immolate === 'auto' && (destro || b.conflagrate || b.rotation === 'affliction'));
  let s = null;
  // the damage-over-time effects first
  {
    if (wantImmolate && refresh(W.immolate, 1.5) && rem > 8) s = W.immolate;
    else if (refresh(W.corruption, 1.0) && rem > 8) s = W.corruption;
    else if (!b.noAgony && (useDoom ? (now >= sim.cd.doom && refresh(W.doom, 0) && rem > 62) : (refresh(W.agony, 1.5) && rem > 8))) s = useDoom ? W.doom : W.agony;
    else if (b.siphonLife && refresh(W.siphonLife, 1.5) && rem > 8) s = W.siphonLife;
    else if (b.wrack && refresh(W.wrack, 0.5) && wrackDps(sim, W, b) > sim.est(filler)) s = W.wrack;      // a 6 s channel: only when its own damage per second beats the filler (the faster ticks it gives the other dots are not simulated)
  }
  if (!s && b.conflagrate && now >= sim.cd.conflagrate && dotActive(sim, 'Immolate')) s = W.conflagrate;
  if (!s && b.shadowburn && now >= sim.cd.shadowburn && destro) s = W.shadowburn;
  if (!s && now >= sim.cd.soulFire && destro && sim.est(W.soulFire) > sim.est(filler) * 0.95) s = W.soulFire;
  if (!s) s = filler;
  // Life Tap when the next cast is not affordable (or the pool is nearly dry)
  const need = warlockManaCost(sim, s);
  if (need > sim.mana || sim.mana < 0.12 * sim.manaMax) {
    sim.gcdReadyAt = now + SPELL_GCD; sim.entry('Life Tap').casts++;
    gainMana(sim, (W.lifeTap.restore + (sim.stats.spi || 0)) * (1 + W.improvedLifeTap.restore * b.improvedLifeTap));
    return SPELL_GCD;
  }
  if (s === W.conflagrate) sim.cd.conflagrate = now + W.conflagrate.cd;
  if (s === W.shadowburn) sim.cd.shadowburn = now + W.shadowburn.cd;
  if (s === W.soulFire) sim.cd.soulFire = now + W.soulFire.cd * (1 - W.decimation.cd * b.decimation);
  if (s === W.doom) sim.cd.doom = now + W.doom.cd;
  return warlockCast(sim, s);
}

// ---- hunter.js ----
// Hunter kit (Marksmanship / Beast Mastery / Survival share one ranged rotation; the specs differ by talents).
// WoW: Forever's own numbers where the client tables have them (Aimed Shot, Arcane Shot, Serpent Sting, Rapid Fire,
// Sniper Shot, Viper Sting) and the talent tooltips. ASSUMED = Classic 1.12 value kept until Forever's table is
// sourced: Multi-Shot (the Forever cooldown is shared with Aimed Shot), Aspect of the Hawk, ammo damage, the pet's
// attacks and Claw, Bestial Wrath's cooldown, Summon Hawk (a new Forever spell: rate and cooldown guessed), quiver haste.
// Not simulated: melee weaving (Raptor Strike, Mongoose Bite), traps, Volley (area spell), Viper Sting, Aspect of the Viper.

const HUNTER = {
  autoShot: { name: 'Auto Shot' },
  aimed: { name: 'Aimed Shot', cost: 310, cast: 2, flat: 166, cd: 6 },
  arcane: { name: 'Arcane Shot', cost: 190, flat: 217, cd: 6 },
  multi: { name: 'Multi-Shot', cost: 275, flat: 150, cd: 6 },                         // ASSUMED (Classic rank 5; cooldown shared with Aimed Shot in Forever)
  serpent: { name: 'Serpent Sting', cost: 250, total: 555, ticks: 5, interval: 3 },
  sniper: { name: 'Sniper Shot', cost: 365, cast: 4, flat: 295, cd: 15 },
  rapidFire: { name: 'Rapid Fire', cost: 100, cd: 300, duration: 15, haste: 1.4 },
  aspectHawk: { rap: 110 },                                                         // notes 3 Nov 2026: Aspect of the Hawk has 6 ranks (20, 35, 50, 70, 90, 110 ranged attack power); was ASSUMED Classic rank 7 (155)
  quiver: { haste: 1.15 },                                                          // ASSUMED (Classic quiver)
  ammoDps: 17.5,                                                                    // Forever ammo_auto_gen.go: Thorium Headed Arrow 17.5 DPS (was 20.5 ASSUMED)
  manaPotion: { cd: 120, min: 1350, max: 2250 }, manaGem: { cd: 120, min: 1073, max: 1127 },
  pet: { speed: 1.0, min: 44, max: 56, apFrac: 0.22, miss: 0.09, dodge: 0.05, crit: 0.05, special: { name: 'Claw', flat: 54, every: 2.0 } },   // ASSUMED (Classic cat)
  bestialWrath: { cd: 120, duration: 18, dmg: 1.5 },                                // cooldown ASSUMED
  hawk: { name: 'Summon Hawk', cost: 190, cd: 120, duration: 18, every: 1.5, flat: 58, rapFrac: 0.09 },   // hotfix 10 Nov 2026: Hawk melee damage +80 % (32 -> 58, 5 % -> 9 %), mana cost 11 % of base mana like Arcane Shot (about 190)
  // Summon Hawk rate and cooldown are ASSUMED
  // talents, per rank (Forever tooltips; per-rank = last rank / max rank)
  lethalAttacks: { crit: 0.01 }, efficiency: { cost: 0.03 }, carefulAim: { intToAp: 0.2 }, rapidKilling: { cd: 60 }, improvedArcane: { cd: 0.3 },
  loneWolf: { dmg: 0.20 }, mortalShots: { critBonus: 0.06 }, barrage: { dmg: 0.05 }, rangedSpec: { dmg: 0.01 }, improvedStings: { dmg: 0.20 / 3 },
  surefooted: { hit: 0.01 }, lightningReflexes: { agi: 0.03 }, unleashedFury: { pet: 0.03 }, ferocity: { petCrit: 0.02 }, frenzy: { haste: 1.3, dur: 8 },
  focusedFire: { dmg: 0.01 }, deadlyAspects: { chance: 0.02, haste: 1.3, dur: 12 }, bestialDiscipline: { keep: 0.25 },
};

const HUNTER_DEFAULT_BUILD = {
  lethalAttacks: 0, efficiency: 0, carefulAim: 0, rapidKilling: 0, improvedArcane: 0, loneWolf: 0, mortalShots: 0, barrage: 0, rangedSpec: 0, improvedStings: 0, sniperShot: 0, improvedTracking: 0,
  surefooted: 0, lightningReflexes: 0, unleashedFury: 0, ferocity: 0, frenzy: 0, bestialWrath: 0, focusedFire: 0, deadlyAspects: 0, summonHawk: 0, bestialDiscipline: 0,
  pet: 'cat', useCooldowns: true, usePotion: true, useGem: true, aspect: true, quiver: true, shots: 'auto',
};

const hunterParseCast = (c) => (typeof c === 'string' ? (c === 'instant' ? 0 : parseFloat(c)) : c);

function hunterKit(build = {}, data = null) {
  const b = Object.assign({}, HUNTER_DEFAULT_BUILD, build), H = JSON.parse(JSON.stringify(HUNTER));
  const a = data && data.hunter && data.hunter.abilities;
  if (a) {
    const eff = (x, k) => (x && x.effects || []).find((e) => e.kind === k);
    const aim = a.hunter_aimed_shot, arc = a.hunter_arcane_shot, ser = a.hunter_serpent_sting;
    if (aim) { const e = eff(aim, 'normalized_weapon_damage'); if (e) H.aimed.flat = e.flat; H.aimed.cost = aim.resource_cost.mana; H.aimed.cast = hunterParseCast(aim.cast_time); if (aim.cooldown_sec) H.aimed.cd = aim.cooldown_sec; }
    if (arc) { const e = eff(arc, 'direct_damage'); if (e) H.arcane.flat = e.flat; H.arcane.cost = arc.resource_cost.mana; if (arc.cooldown_sec) H.arcane.cd = arc.cooldown_sec; }
    if (ser) { const e = eff(ser, 'periodic_damage'); if (e) { H.serpent.total = e.total_damage; H.serpent.interval = e.tick_interval_sec; H.serpent.ticks = Math.round(e.duration_sec / e.tick_interval_sec); } H.serpent.cost = ser.resource_cost.mana; }
    // Blizzard's notes of 3 Nov 2026, not in the client tables yet (read 2026-11-03): Aimed Shot bonus damage +110%, Arcane Shot base damage +30% (and 0.15 attack power coefficient, see the cast below),
    // Serpent Sting base damage +20% (5% attack power a tick, see below), Sniper Shot bonus damage +100%. Applied only while the Aimed Shot value is still the old one (about 166 at level 60).
    if (H.aimed.flat < 250) { H.aimed.flat *= 2.1; H.arcane.flat *= 1.3; H.serpent.total *= 1.2; H.sniperDone = false; H.announced = true; }
    const fut = (n) => (data.hunter.future || []).find((f) => f.name === n);
    const rf = fut('Rapid Fire'); if (rf) { H.rapidFire.cost = rf.rank.cost.amount; H.rapidFire.cd = rf.rank.cooldown_ms / 1000; H.rapidFire.duration = rf.rank.duration_ms / 1000; const e = rf.rank.effects.find((x) => x.aura === 140); if (e) H.rapidFire.haste = 1 + e.base / 100; }
    const ss = fut('Sniper Shot'); if (ss) { H.sniper.cost = ss.rank.cost.amount; H.sniper.cast = ss.rank.cast_ms / 1000; H.sniper.cd = ss.rank.cooldown_ms / 1000; const e = ss.rank.effects.find((x) => x.effect === 121); if (e) H.sniper.flat = e.base; }
    if (H.announced) H.sniper.flat *= 2.0;
  }
  // Hotfix 4 Dec 2026 (Wowhead news 384100 / 384110): Arcane Shot damage about -30 % on all ranks, Lone Wolf 15 % (20 %), Summon Hawk damage about -25 %,
  // Hunter's Mark 90 ranged attack power (143) and Trueshot Aura 90 (100) in presets.js. Not simulated: Volley 30 s cooldown, Strider Kick sharing the Aimed / Multi-Shot cooldown (the melee kit casts neither).
  H.arcane.flat *= 0.7; H.loneWolf.dmg = 0.15; H.hawk.flat *= 0.75; H.hawk.rapFrac *= 0.75;

  return {
    name: 'hunter', build: b, H,
    setup(sim) {
      sim.player.resource = 'mana'; sim.kitBuild = b;
      const st = sim.stats, rw = sim.player.ranged || { min: 50, max: 90, speed: 2.5 };
      sim.rw = rw;
      // Agility / Intellect talents
      const extraAgi = Math.floor((st.agi || 0) * H.lightningReflexes.agi * b.lightningReflexes);
      sim.mods.apBonus += extraAgi + (b.carefulAim ? Math.floor((st.int || 0) * H.carefulAim.intToAp * b.carefulAim) : 0) + (b.aspect ? H.aspectHawk.rap : 0);
      sim.mods.critBonus += extraAgi / 53 / 100 + H.lethalAttacks.crit * b.lethalAttacks;
      sim.mods.hitBonus += H.surefooted.hit * b.surefooted;
      sim.mods.critDmgBonus += H.mortalShots.critBonus * b.mortalShots;
      if (b.quiver) sim.mods.hasteMult *= H.quiver.haste;
      const petOn = b.pet !== 'none';
      sim.petOn = petOn;
      sim.dmgGlobal = (petOn ? 1 + H.focusedFire.dmg * b.focusedFire : 1) * (petOn ? 1 : 1 + H.loneWolf.dmg * b.loneWolf) * (1 + H.rangedSpec.dmg * b.rangedSpec) * (1 + 0.01 * b.improvedTracking);      // Improved Tracking: +1 %/rank on all damage (Forever talents_survival.go: the hunter is taken to track the target)
      setupMana(sim, { manaMax: st.mana, mp5: st.mp5 || 0, spiritRegen: spiritRegenPerSec({ int: st.int, spi: st.spi }), castingFraction: H.bestialDiscipline.keep * b.bestialDiscipline });
      sim.cd = { shared: 0, arcane: 0, sniper: 0, rapid: 0, potion: 0, gem: 0, wrath: 0, hawk: 0 };
      // Dawnstalker Armor (Sanctified set 1937, Wowhead Forever text): 2 pieces = the shots (not Auto Shot) deal +20 % to a target with Serpent Sting; 4 = a ranged crit gives +20 % attack power for 10 s;
      // 6 = Multi-Shot hits 2 more targets (one target here) and Kill Shot / Chimera Shot feed it (neither is simulated): no effect
      const dsn = setPieces(sim, 1937); sim.dsSet = { two: dsn >= 2, four: dsn >= 4 };
      sim.aDawn = sim.addAura({ name: 'Dawnstalker Armor (4)', duration: 10, mods: { apMult: 1.2 } });
      sim.aRapid = sim.addAura({ name: 'Rapid Fire', duration: H.rapidFire.duration, mods: { hasteMult: H.rapidFire.haste } });
      sim.aDeadly = sim.addAura({ name: 'Deadly Aspects', duration: H.deadlyAspects.dur, mods: { hasteMult: H.deadlyAspects.haste } });
      sim.aWrath = sim.addAura({ name: 'Bestial Wrath', duration: H.bestialWrath.duration });
      sim.aFrenzy = sim.addAura({ name: 'Frenzy', duration: H.frenzy.dur });
      sim.serpentEnds = 0;
      // Auto Shot: its own timer, delayed while a cast is in progress (Classic), rescaled when haste changes
      sim.autoToken = 0; sim.autoNext = 0;
      const speed = () => rw.speed / sim.hasteMult();
      const fire = () => {
        if (sim.casting) { sim.autoToken++; const my = sim.autoToken; sim.autoNext = sim.casting.endsAt; sim.schedule(Math.max(1e-6, sim.casting.endsAt - sim.now), () => { if (sim.autoToken === my) fire(); }); return; }
        shot(sim, H.autoShot.name, 0, 1, 0, true);
        sim.autoToken++; const my = sim.autoToken; sim.autoNext = sim.now + speed();
        sim.schedule(speed(), () => { if (sim.autoToken === my) fire(); });
      };
      sim.fireAuto = fire;
      sim.onHasteChange = function (old) {
        const nm = this.hasteMult(); if (nm === old || this.autoNext <= this.now) return;
        this.autoToken++; const my = this.autoToken, rest = (this.autoNext - this.now) * old / nm;
        this.autoNext = this.now + rest; this.schedule(rest, () => { if (this.autoToken === my) fire(); });
      };
      sim.schedule(0.5, fire);
      if (petOn) (b.petModel === 'classic' ? startPet : startPetForever)(sim, b, H);
    },
    start() {},
    rotate(sim) { return hunterRotate(sim, b, H); },
  };
}

// one ranged hit (Auto Shot or a shot): two rolls, no dodge, armor-mitigated; recorded under `name`
function shot(sim, name, flat, dmgMult, critBonus, isAuto, apShare) {
  const b = sim.kitBuild, H = sim.spec.H, rw = sim.rw;
  // Arcane Shot is not a weapon strike: its damage is the spell's own plus a share of ranged attack power (Forever arcane_shot.go: 10 %)
  const ds = !isAuto && sim.dsSet && sim.dsSet.two && sim.serpentEnds > sim.now ? 1.2 : 1;      // set bonus (2)
  const rawFn = apShare ? () => (flat + apShare * sim.ap()) * dmgMult * sim.dmgGlobal * ds : () => (sim.weaponRoll(rw) + H.ammoDps * rw.speed + sim.ap() / 14 * rw.speed + flat) * dmgMult * sim.dmgGlobal * (sim.aWrath.active ? 1 : 1) * ds;
  const o = yellowAttack(sim, name, rawFn, { canDodge: false, bonusCrit: critBonus || 0, magic: !!apShare });      // Arcane Shot is an arcane school hit: no armor
  if (o === 'crit' && sim.dsSet && sim.dsSet.four) sim.aDawn.apply();      // set bonus (4)
  if (isAuto && b.deadlyAspects && b.aspect && o !== 'miss' && sim.rng() < H.deadlyAspects.chance * b.deadlyAspects) sim.aDeadly.apply();
  return o;
}

// ---- pet: melee swings and a periodic special, Bestial Wrath / Frenzy / talents ----
function startPet(sim, b, H) {
  const P = H.pet;
  const dmgMult = () => (1 + H.unleashedFury.pet * b.unleashedFury) * (1 + H.focusedFire.dmg * b.focusedFire) * (sim.aWrath.active ? H.bestialWrath.dmg : 1);
  const hasteNow = () => (sim.aFrenzy.active ? H.frenzy.haste : 1);
  const hit = (name, base) => {
    const e = sim.entry(name), r = sim.rng();
    if (r < P.miss) { e.misses++; return; }
    if (r < P.miss + P.dodge) { e.dodges++; return; }
    const apPet = sim.ap() * P.apFrac;
    let d = (base + apPet / 14 * P.speed) * dmgMult();
    const crit = sim.rng() < P.crit + H.ferocity.petCrit * b.ferocity;
    if (crit) { d *= 2; if (b.frenzy) sim.aFrenzy.apply(); }
    sim.record(name, sim.mitigate(d, true), crit ? 'crit' : 'hit');
  };
  const swing = () => { hit('Pet (melee)', P.min + (P.max - P.min) * sim.rng()); sim.schedule(P.speed / hasteNow(), swing); };
  const special = () => { hit('Pet (Claw)', P.special.flat); sim.schedule(P.special.every / hasteNow(), special); };
  sim.schedule(0.8, swing); sim.schedule(1.2, special);
}

// ---- pet, Forever model (sim/hunter/pets.go, pet_families_auto_gen.go, ammo_auto_gen.go) ----
// Swing: the creature dps for the level (60.45) over 2.0 s, +-20 %, plus pet attack power / 14 x 2.0; the Faster Attack passive speeds it up with the damage a swing
// divided by the same factor (damage a second unchanged), Cobra Reflexes adds +30 % speed and x0.85 damage. Pet attack power: 0.3 x 14 x 60.45 + 10 % of the owner's.
// Multipliers: tamed-pet passive of the family (Raptor +10 %), happiness x1.25, Pet Aggression rank 5 +8 %, Unleashed Fury, Focused Fire, Bestial Wrath. Crit and hit are the owner's
// (+ Ferocity), the table is the usual melee table of a level 60 against the level 63 boss. Raptor abilities, longest cooldown first and waiting for focus when one is ready but
// short of it: Savage Rend (50 focus, 60 s, 26 bleed x 6 ticks of 3 s), Bite (35 focus, 10 s, 90 +-20 %), Claw (25 focus, 51 +-31 %). Focus: 100 max, 25 per 5 s, x(1 + 0.1 per Bestial Discipline rank).
// Frenzy: +30 % attack speed for 8 s on a crit. ASSUMED: every family uses the Raptor numbers.
const PET_F = { dps: 60.45291519165039, apBase: 0.3 * 14 * 60.45291519165039, apOwner: 0.1, speed: 2.0, fasterAttack: 0.25, cobra: { speed: 0.30, dmg: 0.85 }, happiness: 1.25, family: 1.10, aggression: 1.08,
  bite: { cost: 35, cd: 10, base: 90, var: 0.2 }, claw: { cost: 25, cd: 0, base: 51, var: 0.3137 }, rend: { cost: 50, cd: 60, tick: 26, ticks: 6, every: 3 }, focus: { max: 100, regen: 25, every: 5 } };
function startPetForever(sim, b, H) {
  const F = PET_F, t = sim.table;
  const sw = F.dps * 2, mhStats = sim.stats;
  const mult = () => F.family * F.happiness * F.aggression * (1 + H.unleashedFury.pet * b.unleashedFury) * (1 + H.focusedFire.dmg * b.focusedFire) * (sim.aWrath.active ? H.bestialWrath.dmg : 1) * sim.mods.petMult0 * (1 + (sim.player.racialPetDmg || 0));      // Orc Command: +5% pet damage (announced 2026-10-26/27)
  const swingSpeed = () => F.speed / ((1 + F.fasterAttack) * (1 + F.cobra.speed) * (sim.aFrenzy.active ? H.frenzy.haste : 1));
  const petAp = () => F.apBase + F.apOwner * Math.max(sim.ap(), 0);
  const crit = () => Math.max(0, Math.min(1, mhStats.crit + sim.mods.critBonus + sim.mods.meleeCritBonus + H.ferocity.petCrit * b.ferocity - t.critSuppression));
  const missChance = () => Math.max(0, t.miss - (mhStats.hit + sim.mods.hitBonus));
  const onCrit = () => { if (b.frenzy && sim.rng() < 0.2 * b.frenzy) sim.aFrenzy.apply(); };
  const fin = (name, raw, kind, c) => { const d = sim.mitigate(raw * mult(), true); sim.record(name, d, c ? 'crit' : kind); if (c) onCrit(); };
  // white swing: one roll (miss, dodge, glance, crit, hit)
  const swing = () => {
    const e = sim.entry('Pet (melee)'), r = sim.rng(), miss = missChance();
    if (r < miss) e.misses++;
    else if (r < miss + t.dodge) e.dodges++;
    else {
      const base = sw * (0.8 + 0.4 * sim.rng()) + petAp() / 14 * F.speed;
      const norm = base / (1 + F.fasterAttack) * F.cobra.dmg;
      if (r < miss + t.dodge + t.glance) fin('Pet (melee)', norm * (t.glanceLow + (t.glanceHigh - t.glanceLow) * sim.rng()), 'glance', false);
      else { const c = r < miss + t.dodge + t.glance + crit(); fin('Pet (melee)', norm * (c ? 2 : 1), 'hit', c); }
    }
    sim.schedule(swingSpeed(), swing);
  };
  // abilities
  sim.petFocus = F.focus.max;
  const regen = F.focus.regen * (1 + 0.1 * (b.bestialDiscipline || 0));
  const focusTick = () => { sim.petFocus = Math.min(F.focus.max, sim.petFocus + regen); sim.schedule(F.focus.every, focusTick); };
  sim.schedule(F.focus.every, focusTick);
  const ready = { rend: 0, bite: 0 };
  const special = (name, A) => {
    const e = sim.entry(name), r = sim.rng(), miss = missChance();
    e.casts++;
    if (r < miss) { e.misses++; return; }
    if (r < miss + t.dodge) { e.dodges++; return; }
    const raw = A.base * (1 + A.var * (sim.rng() - 0.5));
    const c = sim.rng() < crit();
    fin(name, raw * (c ? 2 : 1), 'hit', c);
  };
  const act = () => {
    const now = sim.now;
    if (now >= ready.rend) {
      if (sim.petFocus >= F.rend.cost) {
        sim.petFocus -= F.rend.cost; ready.rend = now + F.rend.cd; sim.entry('Pet (Savage Rend)').casts++;
        const r = sim.rng(), miss = missChance();
        if (r >= miss + t.dodge) for (let i = 1; i <= F.rend.ticks; i++) sim.schedule(i * F.rend.every, () => sim.record('Pet (Savage Rend)', F.rend.tick * mult(), 'hit'));
        sim.schedule(1.0, act); return;
      }
      sim.schedule(0.5, act); return;      // up but short of focus: wait
    }
    if (now >= ready.bite) {
      if (sim.petFocus >= F.bite.cost) { sim.petFocus -= F.bite.cost; ready.bite = now + F.bite.cd; special('Pet (Bite)', F.bite); sim.schedule(1.0, act); return; }
      sim.schedule(0.5, act); return;
    }
    if (sim.petFocus >= F.claw.cost) { sim.petFocus -= F.claw.cost; special('Pet (Claw)', F.claw); sim.schedule(1.0, act); return; }
    sim.schedule(0.5, act);
  };
  sim.mods.petMult0 = sim.mods.petMult0 || 1;
  sim.schedule(0.8, swing); sim.schedule(1.0, act);
}

// ---- rotation ----
function hunterRotate(sim, b, H) {
  const now = sim.now, rem = sim.fightLen - now;
  if (b.autosOnly) return 5;
  if (sim.casting) return sim.casting.endsAt - now;
  if (b.usePotion && now >= sim.cd.potion && sim.mana <= sim.manaMax - (H.manaPotion.min + H.manaPotion.max) / 2 && rem > 20) {
    sim.cd.potion = now + H.manaPotion.cd; sim.entry('Mana Potion').casts++;
    gainMana(sim, H.manaPotion.min + (H.manaPotion.max - H.manaPotion.min) * sim.rng());
  }
  if (b.useGem && now >= sim.cd.gem && sim.mana <= sim.manaMax - (H.manaGem.min + H.manaGem.max) / 2 && rem > 15) {
    sim.cd.gem = now + H.manaGem.cd; sim.entry('Mana Gem').casts++;
    gainMana(sim, H.manaGem.min + (H.manaGem.max - H.manaGem.min) * sim.rng());
  }
  const cost = (s) => Math.round(s.cost * (1 - H.efficiency.cost * b.efficiency));
  if (b.useCooldowns) {
    const rfCd = Math.max(60, H.rapidFire.cd - H.rapidKilling.cd * b.rapidKilling);
    if (now >= sim.cd.rapid && sim.mana >= H.rapidFire.cost) { sim.cd.rapid = now + rfCd; sim.entry('Rapid Fire').casts++; spendMana(sim, H.rapidFire.cost); sim.aRapid.apply(); }
    if (b.bestialWrath && sim.petOn && now >= sim.cd.wrath) { sim.cd.wrath = now + H.bestialWrath.cd; sim.entry('Bestial Wrath').casts++; sim.aWrath.apply(); }
    if (b.summonHawk && now >= sim.cd.hawk && sim.mana >= H.hawk.cost) {
      sim.cd.hawk = now + H.hawk.cd; sim.entry(H.hawk.name).casts++; spendMana(sim, H.hawk.cost);
      for (let i = 1; i <= Math.floor(H.hawk.duration / H.hawk.every); i++) sim.schedule(i * H.hawk.every, () => {
        const e = sim.entry('Hawk');
        const r = sim.resolveYellow(0, false);
        if (r === 'miss') { e.misses++; return; }
        let d = (H.hawk.flat + sim.ap() * H.hawk.rapFrac) * (1 + H.unleashedFury.pet * b.unleashedFury) * sim.dmgGlobal;
        if (r === 'crit') d *= sim.critMult();
        sim.record('Hawk', sim.mitigate(d, true), r);
      });
    }
  }
  const gcdLeft = sim.gcdReadyAt - now;
  if (gcdLeft > 1e-9) return gcdLeft;
  const mana = sim.mana, reserve = 0.05 * sim.manaMax;
  const afford = (s) => mana - cost(s) >= reserve;
  const cast = (s, flat, extraMult = 1, onLand) => {
    sim.gcdReadyAt = now + 1.5; spendMana(sim, cost(s)); sim.entry(s.name).casts++;
    const run = () => {
      const o = shot(sim, s.name, flat, extraMult, 0, false, s === H.arcane ? 0.15 : 0);      // notes 3 Nov 2026: Arcane Shot attack power coefficient 0.15 (0.1)
      if (onLand) onLand(o);
    };
    if (s.cast) {
      const t = s.cast / sim.hasteMult();
      sim.casting = { name: s.name, endsAt: now + t };
      sim.schedule(t, () => { sim.casting = null; run(); sim.poke(0); });
      return t;
    }
    run();
    return 1.5;
  };
  // the sting first
  if (sim.serpentEnds - now <= H.serpent.interval && rem > 8 && afford(H.serpent)) {
    sim.gcdReadyAt = now + 1.5; spendMana(sim, cost(H.serpent)); sim.entry(H.serpent.name).casts++;
    const o = sim.resolveYellow(0, false);
    if (o === 'miss') sim.entry(H.serpent.name).misses++;
    else {
      sim.serpentEnds = now + H.serpent.ticks * H.serpent.interval;
      const per = (H.serpent.total / H.serpent.ticks + 0.05 * sim.ap()) * (1 + H.improvedStings.dmg * b.improvedStings) * sim.dmgGlobal;      // + 2 % of ranged attack power a tick (Forever serpent_sting.go)
      const critP = sim.critChance(0), cm = sim.critMult();
      const my = (sim.stingToken = (sim.stingToken || 0) + 1);
      let n = 0;
      const tick = () => { if (sim.stingToken !== my) return; const c = sim.rng() < critP; sim.record(H.serpent.name, per * (c ? cm : 1), c ? 'crit' : 'hit'); if (++n < H.serpent.ticks) sim.schedule(H.serpent.interval, tick); };
      sim.schedule(H.serpent.interval, tick);
    }
    return 1.5;
  }
  const arcCd = Math.max(1.5, H.arcane.cd - H.improvedArcane.cd * b.improvedArcane);
  // Arcane Shot on its own cooldown, then the shared Multi-Shot / Aimed Shot slot (Multi-Shot unless Aimed Shot pays for its cast time)
  if (now >= sim.cd.arcane && afford(H.arcane)) { sim.cd.arcane = now + arcCd; return cast(H.arcane, H.arcane.flat, 1); }
  // Sniper Shot's 4 s cast stops Auto Shot: only worth it when its damage beats the shots it displaces
  const avgShot = (sim.rw.min + sim.rw.max) / 2 + H.ammoDps * sim.rw.speed + sim.ap() / 14 * sim.rw.speed;
  const sniperPays = H.sniper.flat + avgShot > (H.sniper.cast / sim.hasteMult()) / (sim.rw.speed / sim.hasteMult()) * avgShot * 1.05;
  if (b.sniperShot && sniperPays && now >= sim.cd.sniper && afford(H.sniper) && rem > 5) { sim.cd.sniper = now + H.sniper.cd; return cast(H.sniper, H.sniper.flat, 1); }
  if (now >= sim.cd.shared) {
    const useAimed = b.shots === 'aimed';
    const s = useAimed ? H.aimed : H.multi;
    if (afford(s)) { sim.cd.shared = now + s.cd; return cast(s, s.flat, 1 + (H.barrage.dmg * b.barrage)); }
  }
  // nothing to cast: wake up when the next ability comes off cooldown (Auto Shot keeps firing on its own)
  const next = Math.min(sim.cd.arcane, sim.cd.shared, b.sniperShot ? sim.cd.sniper : Infinity, Math.max(now + 0.5, sim.serpentEnds - H.serpent.interval));
  return Math.max(0.1, next - now);
}

// ---------------------------------------------------------------------------------------------------------------------------
// Survival in melee: the hunter fights with a melee weapon (dual wield when two are worn), Raptor Strike, Mongoose Bite after a dodge (or an
// Expose Prey proc), Strider Kick, plus the pet. Numbers from the client's rank ladders (spells60.json: extra) and the Forever talent tooltips.
// ASSUMED (Classic style): Raptor Strike off the global cooldown, Mongoose Bite / Strider Kick on a 1.5 s global cooldown, base mana 1300, the pet as above.
// Serpent Sting, Arcane Shot and Aimed Shot are not used (they need the ranged weapon and range).
const HUNTER_MELEE = {
  raptor: { cost: 100, cd: 6, flat: 70 }, mongoose: { cost: 65, cd: 5, flat: 57, window: 10 },   // window: Expose Prey lasts 10 s since build 1.60.1.70425 (was 5 s)
   strider: { costPct: 0.0581, cd: 8, pct: 1.0, baseMana: 1720 },
  savageStrikes: { crit: 0.02 }, surefooted: { hit: 0.01 }, predatorsEdge: { critDmg: 0.06, oh: 0.10 }, lightningReflexes: { agi: 0.02 }, exposePrey: { chance: 0.05 },
  lacerating: { frac: 0.40, ticks: 7, interval: 3 }, resourcefulness: { cost: 0.30 }, efficiency: { cost: 0.03 }, carefulAim: { intToAp: 0.2 }, lethalAttacks: { crit: 0.01 },
  norm: { dw: 2.4, twoHand: 3.3 }, manaPotion: { cd: 120, min: 1350, max: 2250 }, manaGem: { cd: 120, min: 1073, max: 1127 },
};
const HUNTER_MELEE_DEFAULT_BUILD = {
  savageStrikes: 0, surefooted: 0, predatorsEdge: 0, lightningReflexes: 0, exposePrey: 0, lacerating: 0, lacerationStrikes: 0, resourcefulness: 0, efficiency: 0, carefulAim: 0, lethalAttacks: 0, striderKick: 0,
  unleashedFury: 0, ferocity: 0, frenzy: 0, focusedFire: 0, pet: 'cat', useCooldowns: true, usePotion: true, useGem: true,
};

function hunterMeleeKit(build = {}, data = null) {
  const b = Object.assign({}, HUNTER_MELEE_DEFAULT_BUILD, build), M = JSON.parse(JSON.stringify(HUNTER_MELEE)), H = HUNTER;
  const ex = (data && data.hunter && data.hunter.extra) || {};
  if (ex['Raptor Strike']) { const r = ex['Raptor Strike']; M.raptor.cost = r.cost.amount; M.raptor.cd = r.cooldown_ms / 1000; M.raptor.flat = r.effects.find((e) => e.effect === 58).base; }
  if (ex['Mongoose Bite']) { const r = ex['Mongoose Bite']; M.mongoose.cost = r.cost.amount; M.mongoose.cd = r.cooldown_ms / 1000; M.mongoose.flat = r.effects.find((e) => e.effect === 121).base; }
  if (ex['Strider Kick']) { const r = ex['Strider Kick']; M.strider.costPct = r.cost_pct / 100; M.strider.cd = r.cooldown_ms / 1000; M.strider.pct = r.effects.find((e) => e.effect === 31 && e.aura === 0).base / 100; }
  return {
    name: 'hunter_melee', build: b, M,
    setup(sim) {
      sim.player.resource = 'mana'; sim.kitBuild = b;
      const st = sim.stats, mods = sim.mods;
      const extraAgi = Math.floor((st.agi || 0) * M.lightningReflexes.agi * b.lightningReflexes);
      mods.apBonus += extraAgi + (b.carefulAim ? Math.floor((st.int || 0) * M.carefulAim.intToAp * b.carefulAim) : 0);
      mods.critBonus += extraAgi / 53 / 100 + M.lethalAttacks.crit * b.lethalAttacks;
      mods.hitBonus += M.surefooted.hit * b.surefooted;
      sim.abilityCritDmg = M.predatorsEdge.critDmg * b.predatorsEdge;            // build 70425: Predator's Edge only raises the critical damage of melee ABILITIES (not white swings)
      if (sim.player.dualWield) mods.ohDmgBonus = (mods.ohDmgBonus || 0) + M.predatorsEdge.oh * b.predatorsEdge;
      sim.petOn = b.pet !== 'none';
      sim.dmgGlobal = sim.petOn ? 1 + H.focusedFire.dmg * b.focusedFire : 1;
      mods.dmgMult *= sim.dmgGlobal;
      setupMana(sim, { manaMax: st.mana, mp5: st.mp5 || 0, spiritRegen: spiritRegenPerSec({ int: st.int, spi: st.spi }), castingFraction: 0 });
      sim.cd = { raptor: 0, mongoose: 0, strider: 0, potion: 0, gem: 0 };
      sim.mbUntil = -1; sim.aFrenzy = sim.addAura({ name: 'Frenzy', duration: H.frenzy.dur }); sim.aWrath = sim.addAura({ name: 'Bestial Wrath', duration: 18 });
      // Dawnstalker Prowess (Sanctified set 1936): 4 pieces = a melee crit gives +20 % attack speed for 10 s. 2 (Strikes +20 % against Serpent Sting / Wyvern Strike) and 6 (Raptor Fury) need abilities this kit does not have
      sim.dpSet4 = setPieces(sim, 1936) >= 4; sim.aProwess = sim.addAura({ name: 'Dawnstalker Prowess (4)', duration: 10, mods: { hasteMult: 1.2 } });
      sim.procs.push((s, outcome, source, isOH, isWhite) => {
        if (outcome === 'miss' || outcome === 'dodge') return;
        if (outcome === 'crit' && s.dpSet4) s.aProwess.apply();
        if (b.exposePrey && s.rng() < M.exposePrey.chance * b.exposePrey) s.mbUntil = s.now + M.mongoose.window;
      });
      if (sim.petOn) (b.petModel === 'classic' ? startPet : startPetForever)(sim, b, H);
    },
    start() {},
    rotate(sim) {
      const now = sim.now, rem = sim.fightLen - now, st = sim.stats;
      if (b.autosOnly) return 5;      // harness layer
      if (b.usePotion && now >= sim.cd.potion && sim.mana <= sim.manaMax - 1800 && rem > 20) { sim.cd.potion = now + M.manaPotion.cd; sim.entry('Mana Potion').casts++; gainMana(sim, M.manaPotion.min + (M.manaPotion.max - M.manaPotion.min) * sim.rng()); }
      if (b.useGem && now >= sim.cd.gem && sim.mana <= sim.manaMax - 1100 && rem > 15) { sim.cd.gem = now + M.manaGem.cd; sim.entry('Mana Gem').casts++; gainMana(sim, M.manaGem.min + (M.manaGem.max - M.manaGem.min) * sim.rng()); }
      const cost = (c) => Math.round(c * (1 - M.resourcefulness.cost * b.resourcefulness) * (1 - M.efficiency.cost * b.efficiency));
      const norm = sim.player.dualWield ? M.norm.dw : (sim.player.weapons[0] && sim.player.weapons[0].twoHand ? M.norm.twoHand : M.norm.dw);
      const mh = sim.player.weapons[0];
      const sa = M.savageStrikes.crit * b.savageStrikes;
      // Raptor Strike: no global cooldown
      if (mh && now >= sim.cd.raptor && sim.mana >= cost(M.raptor.cost)) {
        sim.cd.raptor = now + M.raptor.cd; spendMana(sim, cost(M.raptor.cost)); sim.lastCastAt = now; sim.entry('Raptor Strike').casts++;
        yellowAttack(sim, 'Raptor Strike', () => sim.weaponRoll(mh) + sim.ap() / 14 * mh.speed + M.raptor.flat, { critDmgBonus: sim.mods.critDmgBonus, bonusCrit: sa });
      }
      const gcdLeft = Math.max(0, sim.gcdReadyAt - now);
      if (gcdLeft > 0) return gcdLeft;
      const striderCost = Math.round(M.strider.costPct * M.strider.baseMana);
      const mbNow = (now < sim.mbUntil) && now >= sim.cd.mongoose && sim.mana >= cost(M.mongoose.cost);      // Forever APL: Mongoose Bite before Strider Kick
      if (mh && b.striderKick && !mbNow && now >= sim.cd.strider && sim.mana >= cost(striderCost)) {
        sim.cd.strider = now + M.strider.cd; spendMana(sim, cost(striderCost)); sim.lastCastAt = now; sim.gcdReadyAt = now + 1.5; sim.entry('Strider Kick').casts++;
        yellowAttack(sim, 'Strider Kick', () => (sim.weaponRoll(mh) + sim.ap() / 14 * norm) * M.strider.pct, { critDmgBonus: sim.mods.critDmgBonus, bonusCrit: sa });
        return 1.5;
      }
      const window = now < sim.mbUntil;      // Forever: the dodge window is the HUNTER's own dodge (boss attacks on the hunter), none against a tank-tanked boss; only Expose Prey opens it
      if (mh && window && now >= sim.cd.mongoose && sim.mana >= cost(M.mongoose.cost)) {
        sim.cd.mongoose = now + M.mongoose.cd; spendMana(sim, cost(M.mongoose.cost)); sim.lastCastAt = now; sim.gcdReadyAt = now + 1.5; sim.entry('Mongoose Bite').casts++;
        sim.overpowerUntil = -1; sim.mbUntil = -1;
        let dealt = 0;
        const r0 = sim.total;
        yellowAttack(sim, 'Mongoose Bite', () => sim.weaponRoll(mh) + sim.ap() / 14 * norm + M.mongoose.flat, { critDmgBonus: sim.mods.critDmgBonus, bonusCrit: sa });
        dealt = sim.total - r0;
        if (b.lacerationStrikes && dealt > 0) {            // Lacerating Strikes: the bite also bleeds for 40% of its damage over 21 s
          const per = dealt * M.lacerating.frac / M.lacerating.ticks, my = (sim.lacToken = (sim.lacToken || 0) + 1); let n = 0;
          const step = () => { if (sim.lacToken !== my) return; sim.record('Lacerating Strikes', per, 'hit'); if (++n < M.lacerating.ticks) sim.schedule(M.lacerating.interval, step); };
          sim.schedule(M.lacerating.interval, step);
        }
        return 1.5;
      }
      const next = Math.min(sim.cd.raptor, b.striderKick ? sim.cd.strider : Infinity, window ? sim.cd.mongoose : Infinity);
      return Math.max(0.1, Math.min(0.5, next - now));
    },
  };
}

// ---- priest.js ----
// Shadow Priest kit. Spell numbers come from the client tables (rank ladders in data/spells60.json: top / extra): Shadow Word: Pain,
// Mind Blast, Mind Flay, Shadow Word: Death, Devouring Plague. Talent numbers come from the Forever tooltips. ASSUMED (Classic
// style): Power Infusion and Inner Focus cooldowns, Smite as the filler of a build without Mind Flay, mana items, base mana.
// Periodic effects use the client's per-tick coefficient and can crit. Not simulated: Vampiric Embrace healing, Spirit Tap,
// Silence, the Holy and Discipline spells other than the ones listed.

const PRIEST = {
  shadowFocus: { hit: 0.01 }, improvedSwp: { ticks: 1 }, improvedMindBlast: { cd: 0.5 }, improvedMindFlay: { ramp: 0.10, byRank: [0, 0.18, 0.25] },      // 7 Dec 2026 (Wowhead 384100): 18 / 25 % per subsequent tick (10 / 20)
    // build 1.60.1.70425: each Mind Flay tick deals 10% / 20% more than the previous tick (was +10% / +20% on the whole channel)
   shadowWeaving: { dmg: 0.03, max: 5, dur: 15 },      // 7 Dec 2026 (Wowhead 384100): 3 % a stack (2 %)
  darkness: { dmg: 0.02 }, shadowform: { dmg: 0.10, cost: 0.5, critBonus: 1 }, devouringContagion: { cost: 0.25 }, twinDisciplines: { dmg: 0.01 }, mentalAgility: { cost: 1 / 30 },
  mentalStrength: { int: 0.02 },     // build 70425: +2% Intellect per rank (was 3%)
  meditation: { keep: 1 / 6 }, powerInfusion: { dmg: 1.2, dur: 15, cd: 180 }, innerFocus: { crit: 0.25, cd: 180 },   // cooldowns ASSUMED
  manaPotion: { cd: 120, min: 1350, max: 2250 }, manaGem: { cd: 120, min: 1073, max: 1127 },
};

const PRIEST_DEFAULT_BUILD = {
  shadowFocus: 0, improvedSwp: 0, improvedMindBlast: 0, mindFlay: 0, improvedMindFlay: 0, shadowWeaving: 0, darkness: 0, shadowform: 0, devouringContagion: 0,
  twinDisciplines: 0, mentalAgility: 0, mentalStrength: 0, meditation: 0, powerInfusion: 0, innerFocus: 0,
  useCooldowns: true, usePotion: true, useGem: true, devouringPlague: true, shadowWordDeath: true,
};

function priestKit(build = {}, data = null) {
  const b = Object.assign({}, PRIEST_DEFAULT_BUILD, build), P = PRIEST;
  const sh = ['shadow'];
  const swp = pickRank(data, 'priest', 'priest_shadow_word_pain', 'Shadow Word: Pain'), mb = pickRank(data, 'priest', 'priest_mind_blast', 'Mind Blast');
  const mf = pickRank(data, 'priest', null, 'Mind Flay'), swd = pickRank(data, 'priest', null, 'Shadow Word: Death'), dp = pickRank(data, 'priest', null, 'Devouring Plague');
  const sm = pickRank(data, 'priest', 'priest_smite', 'Smite');
  const S = {};
  if (swp) S.swp = fromRank(swp, { name: 'Shadow Word: Pain', schools: sh, instant: true });
  if (mb) S.mb = fromRank(mb, { name: 'Mind Blast', schools: sh });
  if (mf) { const t = fromRank(mf); S.mf = { name: 'Mind Flay', schools: sh, cost: t.cost, cast: 0, channel: { perTick: t.dot.perTick, ticks: t.dot.ticks, interval: t.dot.interval, coeff: t.dot.coeff } }; }
  if (swd) S.swd = fromRank(swd, { name: 'Shadow Word: Death', schools: sh, instant: true });
  if (dp) S.dp = fromRank(dp, { name: 'Devouring Plague', schools: sh, instant: true });
  if (sm) S.smite = fromRank(sm, { name: 'Smite', schools: ['holy'] });
  const def = {
    name: 'priest', build: b, S,
    items: { potion: P.manaPotion, gem: P.manaGem },
    baseMana: (sim) => sim.stats.mana + Math.floor((sim.stats.int || 0) * P.mentalStrength.int * b.mentalStrength) * 15,
    keep: () => P.meditation.keep * b.meditation,
    setup(sim) {
      const extraInt = Math.floor((sim.stats.int || 0) * P.mentalStrength.int * b.mentalStrength);
      sim.critBase = extraInt / 59.2 / 100;
      sim.aWeave = sim.addAura({ name: 'Shadow Weaving', duration: P.shadowWeaving.dur, maxStacks: P.shadowWeaving.max });
      sim.aPI = sim.addAura({ name: 'Power Infusion', duration: P.powerInfusion.dur });
      sim.innerFocus = false;
      sim.est = (s) => 0;
    },
    mods(sim, s, kind) {
      let hit = 0, crit = sim.critBase, dmg = 1, critBonus = 0;
      if (s.schools[0] === 'shadow') {
        hit += P.shadowFocus.hit * b.shadowFocus;
        dmg *= (1 + P.darkness.dmg * b.darkness) * (b.shadowform ? 1 + P.shadowform.dmg : 1) * (1 + P.shadowWeaving.dmg * sim.aWeave.stacks);
        if (b.shadowform) critBonus += P.shadowform.critBonus;
      }
      if (s.instant) dmg *= 1 + P.twinDisciplines.dmg * b.twinDisciplines;
      // Raiments of Revelation (Sanctified set 1938, Wowhead Forever text): 2 pieces = Mind Flay +10 % per other periodic Shadow effect on the target (max 30 %: Shadow Word: Pain and Devouring Plague here).
      // 4 (Mind Blast and Mind Spike stacks) and 6 (the number in the text is a placeholder) are not simulated: Mind Spike is not in the kit
      if (s === def.S.mf && setPieces(sim, 1938) >= 2) dmg *= 1 + 0.1 * Math.min(3, (S.swp && dotActive(sim, S.swp.name) ? 1 : 0) + (S.dp && dotActive(sim, S.dp.name) ? 1 : 0));
      if (sim.aPI.active) dmg *= P.powerInfusion.dmg;
      if (sim.innerFocus && s.direct) crit += P.innerFocus.crit;
      return { hit, crit, dmg, critBonus };
    },
    tickMult: (sim, s, i) => (s === def.S.mf && b.improvedMindFlay ? Math.pow(1 + P.improvedMindFlay.byRank[Math.min(2, b.improvedMindFlay)], i - 1) : 1),
    castTime: (sim, s) => s.cast,
    cost(sim, s) {
      if (sim.innerFocus) return 0;
      let c = s.cost;
      if (b.shadowform && s.schools[0] === 'shadow') c *= 1 - P.shadowform.cost;
      if (s.instant) c *= 1 - P.mentalAgility.cost * b.mentalAgility;
      if (s === def.S.dp) c *= 1 - P.devouringContagion.cost * b.devouringContagion;
      return Math.round(c);
    },
    beforeCast(sim, s) { if (sim.innerFocus) sim.innerFocus = false; },
    afterHit(sim, s, outcome) { if (outcome !== 'miss' && s.schools[0] === 'shadow' && !s.dot && b.shadowWeaving && sim.rng() < Math.min(1, b.shadowWeaving / 3)) sim.aWeave.apply(1); },
    offGcd(sim) {
      if (!b.useCooldowns) return;
      if (b.powerInfusion && sim.now >= (sim.cdAt.pi || 0)) { sim.cdAt.pi = sim.now + P.powerInfusion.cd; sim.entry('Power Infusion').casts++; sim.aPI.apply(); }
      if (b.innerFocus && sim.now >= (sim.cdAt.focus || 0) && !sim.innerFocus) { sim.cdAt.focus = sim.now + P.innerFocus.cd; sim.entry('Inner Focus').casts++; sim.innerFocus = true; }
    },
    choose(sim) {
      const now = sim.now, ready = (s) => now >= (sim.cdAt[s.name] || 0) - 1e-9, rem = sim.fightLen - now;
      if (b.layer) { const l = b.layer; if (l.includes('swp') && S.swp && rem > 6 && dotLeft(sim, S.swp.name) < 0.6) return S.swp; if (l.includes('mb') && S.mb && ready(S.mb)) return S.mb; if (l.includes('mf') && S.mf) return S.mf; return null; }      // harness layer
      if (S.swp && rem > 6 && dotLeft(sim, S.swp.name) < 0.6) return S.swp;
      if (S.dp && b.devouringPlague && ready(S.dp) && rem > 12 && !dotActive(sim, S.dp.name)) return S.dp;
      if (S.mb && ready(S.mb)) return S.mb;
      if (S.swd && b.shadowWordDeath && ready(S.swd)) return S.swd;
      if (S.mf && b.mindFlay) return S.mf;
      return b.shadowform ? null : S.smite || S.mb;                // Shadowform forbids holy spells: without Mind Flay the priest just waits for the next cooldown
    },
  };
  if (S.mb) S.mb.cdBase = S.mb.cd;
  const kit = makeCaster(def);
  const baseSetup = kit.setup;
  kit.setup = (sim) => { if (S.mb) S.mb.cd = S.mb.cdBase - P.improvedMindBlast.cd * b.improvedMindBlast; if (S.swp) S.swp.dotTicks = () => S.swp.dot.ticks + P.improvedSwp.ticks * b.improvedSwp; baseSetup(sim); };
  return kit;
}

// ---- shaman.js ----
// Shaman kits. Elemental: Lightning Bolt, Chain Lightning, Lava Burst, Flame Shock and Earth Shock from the client's rank ladders
// (data/spells60.json: top / extra) and the Forever talent tooltips. ASSUMED (Classic style): base mana, mana items; the Searing Totem
// (a few damage per second) and the elemental melee crit from Elemental Devastation are not simulated.

// ---- fire totems (shared by the Elemental and Enhancement kits) ----
// Searing Totem: its "Attack" spell (47 fire damage + 0.017 spell power every 2.2 s, 55 s) and Magma Totem's pulse (73 + 0.033 spell
// power every 2 s, 20 s, area: one target here) come from the client rank tables. Totem attacks crit like spells; Call of Flame and
// Elemental Fury (Elemental) raise them.
function fireTotems(data) {
  const out = {}, mk = (key, castName, boltName, interval, dmgName) => {
    const c = pickRank(data, 'shaman', null, castName), bolt = pickRank(data, 'shaman', null, boltName);
    if (!c || !bolt) return;
    const d = bolt.effects.find((e) => e.effect === 2 && e.base > 0), mid = d.base;
    out[key] = { name: castName, dmgName, cost: c.cost ? c.cost.amount : 0, dur: c.duration_ms / 1000, interval, min: mid * (1 - d.variance / 2), max: mid * (1 + d.variance / 2), coeff: d.sp_coeff };
  };
  mk('searing', 'Searing Totem', 'Searing Bolt', 2.2, 'Searing Bolt');
  mk('magma', 'Magma Totem', 'Magma Totem Pulse', 2.0, 'Magma Totem');
  return out;
}
// puts the totem down now: one attack every interval until it expires (a new totem replaces the old one)
function dropTotem(sim, T, mods) {
  const id = (sim.totemId = (sim.totemId || 0) + 1), end = sim.now + T.dur;
  sim.totemUntil = end;
  const tick = () => {
    if (sim.totemId !== id || sim.now > end + 1e-9) return;
    const m = mods(sim);
    if (spellHit(sim, m)) tickDamage(sim, T.dmgName, T.min + (T.max - T.min) * sim.rng() + ((sim.stats.sp || 0) + (sim.spBonus || 0)) * T.coeff, m);
    else sim.entry(T.dmgName).misses++;
    sim.schedule(T.interval, tick);
  };
  sim.schedule(T.interval, tick);
}

// see the call in shamanElementalKit; also used by the Enhancement kit for its Lightning Bolt
function announceShaman(S) {
  const lb = S.lb; if (!lb || !lb.direct || (lb.direct.min + lb.direct.max) / 2 > 300) return;
  lb.direct.min *= 1.8; lb.direct.max *= 1.8;
  if (S.cl && S.cl.direct) {
    const mid = (lb.direct.min + lb.direct.max) / 2, sp = (S.cl.direct.max - S.cl.direct.min) / (S.cl.direct.max + S.cl.direct.min) || 0.05;
    S.cl.direct.min = mid * 1.45 * (1 - sp); S.cl.direct.max = mid * 1.45 * (1 + sp); S.cl.direct.coeff = 2.5 / 3.5;      // coefficient from the 2.5 s cast like the kit's other bolts (ASSUMED)
    S.cl.cast = 2.5; S.cl.cost = Math.round(lb.cost * 2.25);
  }
}
const SHAMAN = {
  convection: { cost: 0.02 }, concussion: { dmg: 0.01 }, reverberation: { cd: 0.2 }, callOfFlame: { dmg: 0.05 }, elementalFocus: { chance: 0.10 }, elementalAlacrity: { cast: 1 / 6 },
  thunderingStrikes: { crit: 0.01 }, ancestralKnowledge: { int: 0.02 }, lightningOverload: { chance: 0.10, dmg: 0.5 }, callOfThunder: { crit: 0.05 }, elementalFury: { critBonus: 0.2 }, lavaBurstFs: 1.2,
  improvedFireNova: { dmg: 0.1, cd: 2 }, mentalQuickness: { sp: 0.15 }, manaPotion: { cd: 120, min: 1350, max: 2250 }, manaGem: { cd: 120, min: 1073, max: 1127 },
  // build 1.60.1.70425: Elemental Mastery (31 points, 3 min cooldown): Lightning Bolt and Lava Burst cast 0.5 s faster and Chain Lightning has no cooldown for 15 s;
  // Call of Flame also lengthens Flame Shock by 3 s per rank
  elementalMastery: { cd: 120, dur: 15, cast: 0.5 },      // Lightning Mastery: 2 min cooldown from Mon 7 Dec 2026 (3 min before, Wowhead 384100)
  callOfFlameShock: { sec: 3 },
};

const SHAMAN_ELE_DEFAULT_BUILD = {
  convection: 0, concussion: 0, reverberation: 0, callOfFlame: 0, elementalFocus: 0, elementalAlacrity: 0, elementalMastery: 0, lightningOverload: 0, callOfThunder: 0, elementalFury: 0, lavaBurst: 0, thunderingStrikes: 0, ancestralKnowledge: 0,
  improvedFireNova: 0, mentalQuickness: 0, burnMana: 0, mindfulness: 0, totemicFocus: 0, tidalFocus: 0, useCooldowns: true, usePotion: true, useGem: true, earthShock: false, chainLightning: false, fireTotem: 'searing', fireNova: false,   // Chain Lightning costs 485 mana for one target's worth of damage: off by default
};

function shamanElementalKit(build = {}, data = null) {
  const b = Object.assign({}, SHAMAN_ELE_DEFAULT_BUILD, build), H = SHAMAN;
  const na = ['nature'], fi = ['fire'];
  const lb = pickRank(data, 'shaman', 'shaman_lightning_bolt', 'Lightning Bolt'), cl = pickRank(data, 'shaman', null, 'Chain Lightning'), lv = pickRank(data, 'shaman', null, 'Lava Burst');
  const fs = pickRank(data, 'shaman', 'shaman_flame_shock', 'Flame Shock'), es = pickRank(data, 'shaman', 'shaman_earth_shock', 'Earth Shock');
  const S = {}, TT = fireTotems(data), T = b.fireTotem && TT[b.fireTotem] ? TT[b.fireTotem] : null;
  const fnCast = pickRank(data, 'shaman', null, 'Fire Nova'), fnDmg = pickRank(data, 'shaman', null, 'Fire Nova Damage');
  if (T) S.totem = { name: T.name, cost: T.cost, cast: 0, cd: 0, totem: true, schools: fi };
  if (fnCast && fnDmg) S.fn = fromRank(fnDmg, { name: 'Fire Nova', schools: fi, cost: fnCast.cost.amount, cast: 0, cd: Math.max(2, fnCast.cooldown_ms / 1000 - H.improvedFireNova.cd * b.improvedFireNova), instant: true, nova: true });
  if (lb) S.lb = fromRank(lb, { name: 'Lightning Bolt', schools: na, bolt: true });
  if (cl) S.cl = fromRank(cl, { name: 'Chain Lightning', schools: na, bolt: true });
  if (lv) S.lvb = fromRank(lv, { name: 'Lava Burst', schools: fi, bolt: true });
  if (fs) S.fs = fromRank(fs, { name: 'Flame Shock', schools: fi, shock: true, instant: true });
  if (es) S.es = fromRank(es, { name: 'Earth Shock', schools: na, shock: true, instant: true });
  // Blizzard's notes of 3 Nov 2026, not in the client tables yet (read 2026-11-03): Lightning Bolt's base damage of the top rank +80%; Chain Lightning 2.5 s cast, primary target base damage about 145% of
  // a Lightning Bolt of the same rank and mana cost about 225%. Applied only while the client still holds the old Lightning Bolt value (about 200), so nothing is counted twice once the tables carry them.
  // Not applied: the shocks "revert to Classic Era values" (no number in the notes).
  announceShaman(S);
  const def = {
    name: 'shaman_elemental', build: b, S,
    items: { potion: H.manaPotion, gem: H.manaGem },
    baseMana: (sim) => sim.stats.mana + 15 * Math.floor((sim.stats.int || 0) * H.ancestralKnowledge.int * b.ancestralKnowledge),
    keep: () => b.mindfulness / 6,                          // Mindfulness: 17 / 33 / 50 % of the regeneration continues while casting
    setup(sim) {
      sim.aClear = sim.addAura({ name: 'Clearcasting', duration: Infinity });
      sim.aEM = sim.addAura({ name: 'Elemental Mastery', duration: H.elementalMastery.dur });
      // The Soulcrusher's Storm (Sanctified set 1952, Wowhead Forever text): 2 pieces = Lava Burst / Chain Lightning / Lightning Bolt on a target with Flame Shock also deal one Flame Shock pulse;
      // 4 = Overload chance +10 %, Lava Burst +(spell crit chance) %, and each Lightning Bolt / Chain Lightning adds +10 % (max 5 stacks) to the next Lava Burst. 6 (Chain Lightning on fewer than 3 targets) is not simulated: the ranking does not cast it
      { const ss = setPieces(sim, 1952); sim.ssSet = { two: ss >= 2, four: ss >= 4 }; sim.lbStack = 0; }
      if (S.fs && S.fs.dot && b.callOfFlame) S.fs.dotTicks = () => S.fs.dot.ticks + Math.round(H.callOfFlameShock.sec * b.callOfFlame / S.fs.dot.interval);
      sim.spBonus = Math.floor(((sim.stats.int || 0) * (1 + H.ancestralKnowledge.int * b.ancestralKnowledge)) * H.mentalQuickness.sp * b.mentalQuickness);   // Mental Quickness: spell power from Intellect
      sim.critBase = H.thunderingStrikes.crit * b.thunderingStrikes + Math.floor((sim.stats.int || 0) * H.ancestralKnowledge.int * b.ancestralKnowledge) / 59.5 / 100;
    },
    mods(sim, s, kind) {
      let hit = 0.01 * b.tidalFocus, crit = sim.critBase, dmg = 1, critBonus = H.elementalFury.critBonus * b.elementalFury;
      if (s === S.lb || s === S.cl) { dmg *= 1 + H.concussion.dmg * b.concussion; crit += H.callOfThunder.crit * b.callOfThunder; }
      if (s === S.es) dmg *= 1 + H.concussion.dmg * b.concussion;
      if (s.schools[0] === 'fire' && (s === S.fs || s === S.lvb || s === S.fn)) dmg *= 1 + H.callOfFlame.dmg * b.callOfFlame;
      if (s === S.fn) dmg *= 1 + H.improvedFireNova.dmg * b.improvedFireNova;
      if (s === S.lvb && dotActive(sim, S.fs ? S.fs.name : '')) dmg *= H.lavaBurstFs;
      if (s === S.lvb && sim.ssSet.four) dmg *= (1 + Math.max(0, Math.min(1, sim.stats.crit + sim.critBase))) * (1 + 0.1 * sim.lbStack);      // set bonus (4)
      return { hit, crit, dmg, critBonus };
    },
    castTime: (sim, s) => (s.bolt ? Math.max(0.5, s.cast - H.elementalAlacrity.cast * b.elementalAlacrity - ((s === S.lb || s === S.lvb) && sim.aEM.active ? H.elementalMastery.cast : 0)) : s.cast),
    offGcd(sim) {          // Elemental Mastery on cooldown (3 minutes): used when it comes up
      if (b.elementalMastery && b.useCooldowns && sim.now >= (sim.cdAt.em || 0)) { sim.cdAt.em = sim.now + H.elementalMastery.cd; sim.entry('Elemental Mastery').casts++; sim.aEM.apply(); }
    },
    cost(sim, s) {
      if (s.totem) return Math.round(s.cost * (1 - 0.05 * b.totemicFocus));
      if (sim.aClear.active) return 0;
      // Call of Thunder (7 Dec 2026, Wowhead 384100) also halves the mana cost of Lightning Bolt and Chain Lightning (ASSUMED: at any rank of the talent)
      return Math.round(s.cost * (s.bolt || s.shock ? 1 - H.convection.cost * b.convection : 1) * ((s === S.lb || s === S.cl) && b.callOfThunder ? 0.5 : 1));
    },
    beforeCast(sim, s) { if (s.totem) return; if (sim.aClear.active) sim.aClear.expire(); if (s.shock) sim.cdAt.shock = sim.now + Math.max(1.5, 6 - H.reverberation.cd * b.reverberation * 5); },
    afterHit(sim, s, outcome) {
      if (s.totem) { dropTotem(sim, T, () => ({ hit: 0, crit: sim.critBase, dmg: 1 + H.callOfFlame.dmg * b.callOfFlame, critBonus: H.elementalFury.critBonus * b.elementalFury })); return; }
      if (outcome === 'miss') return;
      if (b.elementalFocus && !s.dot && sim.rng() < H.elementalFocus.chance) sim.aClear.apply();
      if (sim.ssSet.two && (s === S.lb || s === S.cl || s === S.lvb) && S.fs && S.fs.dot && dotActive(sim, S.fs.name)) {      // set bonus (2): one Flame Shock pulse
        const fm = def.mods(sim, S.fs, 'dot');
        sim.record('Flame Shock (set bonus)', (S.fs.dot.perTick + (sim.stats.sp + (sim.spBonus || 0)) * S.fs.dot.coeff) * fm.dmg * (1 - sim.target.spellMitigation / 10) * sim.target.spellTaken, 'hit');
      }
      if (sim.ssSet.four) { if (s === S.lvb) sim.lbStack = 0; else if (s === S.lb || s === S.cl) sim.lbStack = Math.min(5, sim.lbStack + 1); }
      if (b.lightningOverload && (s === S.lb || s === S.cl) && sim.rng() < H.lightningOverload.chance * b.lightningOverload + (sim.ssSet.four ? 0.10 : 0)) {
        const e = sim.entry(s.name + ' (Overload)'), m = def.mods(sim, s, 'direct');
        const raw = (s.direct.min + (s.direct.max - s.direct.min) * sim.rng() + sim.stats.sp * s.direct.coeff) * H.lightningOverload.dmg;
        const c = sim.rng() < Math.max(0, Math.min(1, sim.stats.crit + m.crit - (sim.target.spellCritSuppression || 0)));
        const d = raw * m.dmg * (1 - sim.target.spellMitigation) * sim.target.spellTaken * (c ? 1 + 0.5 * (1 + m.critBonus) : 1);
        e.casts++; sim.record(s.name + ' (Overload)', d, c ? 'crit' : 'hit');
      }
    },
    choose(sim) {
      const now = sim.now, ready = (s) => now >= (sim.cdAt[s.name] || 0) - 1e-9, rem = sim.fightLen - now;
      const shockReady = now >= (sim.cdAt.shock || 0) - 1e-9;
      if (b.lbOnly && S.lb) return S.lb;      // harness layer
      if (S.totem && rem > 8 && now >= (sim.totemUntil || 0) - 1.0) return S.totem;
      if (S.fs && shockReady && rem > 6 && dotLeft(sim, S.fs.name) < 1.0) return S.fs;
      if (S.lvb && b.lavaBurst && ready(S.lvb)) return S.lvb;
      const rich = sim.mana >= b.burnMana * sim.manaMax;            // Earth Shock and Fire Nova only while the mana is high: they cost more mana than they return
      if (S.es && b.earthShock && rich && shockReady) return S.es;
      if (S.fn && b.fireNova && rich && ready(S.fn)) return S.fn;
      if (S.cl && b.chainLightning && ready(S.cl)) return S.cl;
      if (S.cl && S.lb && sim.aEM.active) {            // Elemental Mastery: Chain Lightning has no cooldown, cast it when it deals more per second than Lightning Bolt
        const sp = (sim.stats.sp || 0) + (sim.spBonus || 0), dmgOf = (x) => (x.direct.min + x.direct.max) / 2 + sp * x.direct.coeff;
        const t = (x) => Math.max(0.5, x.cast - H.elementalAlacrity.cast * b.elementalAlacrity - (x === S.lb ? H.elementalMastery.cast : 0));
        if (dmgOf(S.cl) / t(S.cl) > dmgOf(S.lb) / t(S.lb)) return S.cl;
      }
      return S.lb;
    },
  };
  return makeCaster(def);
}

// ---------------------------------------------------------------------------------------------------------------------------
// Enhancement: melee (dual wield or two-hand) with Stormstrike, Flurry, Maelstrom Weapon (instant Lightning Bolts) and Windfury Weapon.
// Numbers: Stormstrike and Lightning Bolt from the client's rank ladders, talents from the Forever tooltips. ASSUMED (Classic style):
// Windfury Weapon (20% per main-hand hit, one extra attack with +315 attack power), Rockbiter's +118 attack power kept on, Maelstrom
// Weapon's proc chance (3% per rank per melee hit), Rage of the Farseer's cooldown, melee crit used for the Lightning Bolt crit.

const SHAMAN_ENH = {
  // notes 3 Nov 2026: Stormstrike 150% normalized weapon damage (100%), 6 s cooldown (8 s)
  // hotfix 10 Nov 2026: Stormstrike 100% weapon damage (was 150%), cooldown 8 s (was 6 s)
  stormstrike: { cost: 125, cd: 8, wpn: 1.0, nature: 1.2, dur: 12 }, rockbiter: { ap: 118 }, windfury: { chance: 0.20, ap: 333, extra: 2 },
  // Maelstrom hit / dmg: 7 Dec 2026 (Wowhead 384100), with 1..5 stacks also +1/3/5/7/9 % spell hit and +3/6/9/12/15 % Lightning Bolt damage
  flurry: { perRank: 0.06, charges: 3, expire: 15 }, maelstrom: { perStack: 0.20, perMin: [6, 7, 8, 9, 10], max: 5, dur: 30, hit: [0.01, 0.03, 0.05, 0.07, 0.09], dmg: [0.03, 0.06, 0.09, 0.12, 0.15] }, improvedStormstrike: { keep: 0.5, dur: 15 }, convection: { cost: 0.02 }, elementalFocus: { chance: 0.10 }, elementalAlacrity: { cast: 1 / 6 }, farseer: { haste: 1.3, dur: 25, cd: 180 },
  thunderingStrikes: { crit: 0.01 }, ancestralKnowledge: { int: 0.02 }, mentalDexterity: { ap: 1 / 3 }, mentalQuickness: { sp: 0.15 }, elementalWeapons: { rock: 0.2 / 3, wf: 0.4 / 3 },
  shamanisticFocus: { cost: 0.45 }, concussion: { dmg: 0.01 }, callOfFlame: { dmg: 0.05 }, improvedFireNova: { dmg: 0.1, cd: 2 }, manaPotion: { cd: 120, min: 1350, max: 2250 }, manaGem: { cd: 120, min: 1073, max: 1127 },
};

const SHAMAN_ENH_DEFAULT_BUILD = {
  thunderingStrikes: 0, ancestralKnowledge: 0, mentalDexterity: 0, mentalQuickness: 0, elementalWeapons: 0, flurry: 0, stormstrike: 0, maelstromWeapon: 0, rageOfTheFarseer: 0,
  windfuryWeapon: true, rockbiter: true, fireTotem: 'searing', shamanisticFocus: 0, earthShock: true, flameShock: true, fireNova: false, shockSpell: 'earth', ssBuffOn: 'bolt', fsFirst: true, fsRefresh: 3, maelstromMin: 3, improvedStormstrike: 0, convection: 0, elementalFocus: 0, elementalAlacrity: 0, improvedFireNova: 0, elementalDevastation: 0, shockReserve: 300, useCooldowns: true, usePotion: true, useGem: true,
};

function shamanEnhancementKit(build = {}, data = null) {
  const b = Object.assign({}, SHAMAN_ENH_DEFAULT_BUILD, build), E = JSON.parse(JSON.stringify(SHAMAN_ENH));
  const lb = pickRank(data, 'shaman', 'shaman_lightning_bolt', 'Lightning Bolt'), ss = pickRank(data, 'shaman', null, 'Stormstrike'), rb = pickRank(data, 'shaman', 'shaman_rockbiter_weapon', 'Rockbiter Weapon');
  const L = lb ? fromRank(lb) : null;
  if (L) announceShaman({ lb: L });
  const esr = pickRank(data, 'shaman', 'shaman_earth_shock', 'Earth Shock'), ES = esr ? fromRank(esr, { name: 'Earth Shock', cd: 6 }) : null;
  const frr = pickRank(data, 'shaman', null, 'Frost Shock'), FRS = frr ? fromRank(frr, { name: 'Frost Shock', cd: 6 }) : null;
  const fsr = pickRank(data, 'shaman', 'shaman_flame_shock', 'Flame Shock'), FS = fsr ? fromRank(fsr, { name: 'Flame Shock', cd: 6 }) : null;
  const fnc = pickRank(data, 'shaman', null, 'Fire Nova'), fnd = pickRank(data, 'shaman', null, 'Fire Nova Damage');
  const FN = fnc && fnd ? fromRank(fnd, { name: 'Fire Nova', cost: fnc.cost.amount, cd: fnc.cooldown_ms / 1000 }) : null;
  const TT = fireTotems(data), T = b.fireTotem && TT[b.fireTotem] ? TT[b.fireTotem] : null;
  const wf = pickRank(data, 'shaman', null, 'Windfury Weapon Proc');
  if (wf) { const p = wf.effects.find((e) => e.aura === 99), x = wf.effects.find((e) => e.effect === 19); if (p) E.windfury.ap = p.base; if (x) E.windfury.extra = Math.round(x.base); }
  if (ss) { E.stormstrike.cost = ss.cost_pct ? Math.round(ss.cost_pct / 100 * 1250) : ss.cost.amount; if (ss.cooldown_ms / 1000 < E.stormstrike.cd) E.stormstrike.cd = ss.cooldown_ms / 1000; }      // the notes' 6 s stand while the client still says 8 s   // 8% of the base mana (1250, ASSUMED Classic value like character.js)
  return {
    name: 'shaman_enhancement', build: b, E,
    setup(sim) {
      sim.player.resource = 'mana'; sim.kitBuild = b;
      const st = sim.stats, mods = sim.mods, mh = sim.player.weapons[0] || {};
      const extraInt = Math.floor((st.int || 0) * E.ancestralKnowledge.int * b.ancestralKnowledge), int = (st.int || 0) + extraInt;
      mods.apBonus += Math.floor(int * E.mentalDexterity.ap * b.mentalDexterity) + (b.rockbiter ? E.rockbiter.ap * (1 + E.elementalWeapons.rock * b.elementalWeapons) : 0);
      mods.critBonus += E.thunderingStrikes.crit * b.thunderingStrikes;
      sim.spBonus = Math.floor(int * E.mentalQuickness.sp * b.mentalQuickness);
      sim.istUntil = -1;
      setupMana(sim, { manaMax: st.mana + 15 * extraInt, mp5: st.mp5 || 0, spiritRegen: spiritRegenPerSec({ int, spi: st.spi }), castingFraction: (s) => (s.now < s.istUntil ? E.improvedStormstrike.keep : 0) });
      sim.cd = { ss: 0, farseer: 0, potion: 0, gem: 0 }; sim.totemUntil = 0; sim.fsUntil = -1;
      sim.aClear = sim.addAura({ name: 'Clearcasting', duration: Infinity });
      // Elemental Devastation: an offensive spell crit (not the totem's bolts nor a damage-over-time tick) gives +3% melee crit per rank for 10 s
      if (b.elementalDevastation) {
        sim.aED = sim.addAura({ name: 'Elemental Devastation', duration: 10, mods: { meleeCritBonus: 0.03 * b.elementalDevastation } });
        sim.spellProcs.push((s, name, kind) => { if (kind === 'crit' && !/Searing|DoT/.test(name)) s.aED.apply(); });
      }
      sim.flurryAura = sim.addAura({ name: 'Flurry', duration: E.flurry.expire, mods: { hasteMult: 1 + E.flurry.perRank * b.flurry } });
      sim.flurryAura.charges = 0;
      sim.aMW = sim.addAura({ name: 'Maelstrom Weapon', duration: E.maelstrom.dur, maxStacks: E.maelstrom.max });
      sim.aSS = sim.addAura({ name: 'Stormstrike', duration: E.stormstrike.dur });
      sim.aFar = sim.addAura({ name: 'Rage of the Farseer', duration: E.farseer.dur, mods: { hasteMult: E.farseer.haste } });
      const consume = (s) => { const a = s.flurryAura; if (a.active && --a.charges <= 0) a.expire(); };
      // hotfix 10 Nov 2026: weapon imbues and weapon totems can now be used together, so the raid's Windfury Totem adds its own proc to Windfury Weapon
      sim.procs.push((s, outcome, source, isOH, isWhite) => {
        if (isWhite) consume(s);
        if (outcome === 'miss' || outcome === 'dodge') return;
        if (outcome === 'crit' && b.flurry > 0) { s.flurryAura.charges = E.flurry.charges; s.flurryAura.apply(1); }
        // hotfix 10 Nov 2026: Maelstrom Weapon activates 6/7/8/9/10 times a minute by rank, rolled per main-hand swing (chance = rate x weapon speed / 60)
        if (b.maelstromWeapon && isWhite && !isOH && s.rng() < E.maelstrom.perMin[Math.min(4, b.maelstromWeapon - 1)] * (s.player.weapons[0].speed || 2) / 60) s.aMW.apply(1);
        // WoWSims (sim/shaman/windfury_weapon.go): 20% per landed main-hand hit, 1.5 s internal cooldown, two extra YELLOW attacks (they cannot glance) with the weapon's attack power bonus
        if (b.windfuryWeapon && !s.inWindfury && !isOH && (isWhite || source === 'Stormstrike') && s.now >= (s.wfIcd || 0) && s.rng() < E.windfury.chance) {
          const bonus = E.windfury.ap * (1 + E.elementalWeapons.wf * b.elementalWeapons), wmh = s.player.weapons[0];
          s.wfIcd = s.now + 1.5;
          s.entry('Windfury').casts++;
          s.inWindfury = true; s.mods.apBonus += bonus;
          for (let i = 0; i < E.windfury.extra; i++) yellowAttack(s, 'Windfury', () => s.weaponRoll(wmh) + s.ap() / 14 * wmh.speed);
          s.mods.apBonus -= bonus; s.inWindfury = false;
        }
      });
    },
    rotate(sim) {
      const now = sim.now, rem = sim.fightLen - now;
      if (b.autosOnly) return 5;      // harness layer
      if (b.usePotion && now >= sim.cd.potion && sim.mana <= sim.manaMax - 1800 && rem > 20) { sim.cd.potion = now + E.manaPotion.cd; sim.entry('Mana Potion').casts++; gainMana(sim, E.manaPotion.min + (E.manaPotion.max - E.manaPotion.min) * sim.rng()); }
      if (b.useGem && now >= sim.cd.gem && sim.mana <= sim.manaMax - 1100 && rem > 15) { sim.cd.gem = now + E.manaGem.cd; sim.entry('Mana Gem').casts++; gainMana(sim, E.manaGem.min + (E.manaGem.max - E.manaGem.min) * sim.rng()); }
      useRune(sim, b);
      if (b.useCooldowns && b.rageOfTheFarseer && now >= sim.cd.farseer) { sim.cd.farseer = now + E.farseer.cd; sim.entry('Rage of the Farseer').casts++; sim.aFar.apply(); }
      const gcdLeft = Math.max(0, sim.gcdReadyAt - now);
      if (gcdLeft > 0) return gcdLeft;
      // fire totem (Searing): one global cooldown every 55 s
      if (T && rem > 8 && now >= sim.totemUntil - 1.0 && sim.mana >= T.cost) {
        spendMana(sim, T.cost); sim.lastCastAt = now; sim.gcdReadyAt = now + 1.5; sim.entry(T.name).casts++;
        dropTotem(sim, T, (x) => ({ hit: 0, crit: x.mods.critBonus, dmg: 1 + E.callOfFlame.dmg * (b.callOfFlame || 0), critBonus: 0 }));
        return 1.5;
      }
      const spPow = (sim.stats.sp || 0) + sim.spBonus, focus = 1 - E.shamanisticFocus.cost * b.shamanisticFocus, conv = 1 - E.convection.cost * b.convection;
      const cof = 1 + E.callOfFlame.dmg * (b.callOfFlame || 0), conc = 1 + E.concussion.dmg * (b.concussion || 0);
      // mana cost of a damage spell: Clearcasting makes it free, Convection and Shamanistic Focus lower it
      const price = (base, k) => (sim.aClear.active ? 0 : Math.round(base * k));
      // after a Fire/Frost/Nature damage spell: the Clearcasting that paid for it is gone, Elemental Focus may give a new one
      const afterSpell = (paid) => { if (paid === 0 && sim.aClear.active) sim.aClear.expire(); if (b.elementalFocus && sim.rng() < E.elementalFocus.chance) sim.aClear.apply(); };
      // The shock slot (Earth Shock, Frost Shock or Flame Shock share one cooldown). Flame Shock goes up whenever its damage over time is about to end
      // (while Earth Shock still wanted the Stormstrike bonus, it was skipped during that window)
      const fsNeeded = () => b.flameShock && FS && sim.fsUntil - now < b.fsRefresh && rem > 8 && (b.ssBuffOn === 'bolt' || !sim.aSS.active);
      const castShock = () => {
        if (!(b.earthShock && ES && now >= (sim.cd.shock || 0) && rem > 4)) return null;
        const wantFS = fsNeeded();
        const sp0 = wantFS ? FS : (b.shockSpell === 'frost' && FRS ? FRS : ES), cost = price(sp0.cost, focus * conv);
        if (sim.mana < cost + (cost ? b.shockReserve : 0)) return null;
        sim.cd.shock = now + Math.max(1.5, sp0.cd - 0.2 * (b.reverberation || 0)); spendMana(sim, cost); sim.lastCastAt = now; sim.gcdReadyAt = now + 1.5; sim.entry(sp0.name).casts++;
        if (wantFS) {
          const raw = FS.direct.min + (FS.direct.max - FS.direct.min) * sim.rng() + spPow * FS.direct.coeff;
          const r = resolveSpell(sim, 'Flame Shock', raw, { hit: 0, crit: sim.mods.critBonus, dmg: cof, critBonus: 0 });
          if (r.outcome !== 'miss' && FS.dot) { sim.fsUntil = now + FS.dot.ticks * FS.dot.interval; applyDot(sim, 'Flame Shock (DoT)', FS.dot.ticks * (FS.dot.perTick + spPow * FS.dot.coeff) * cof * (1 - sim.target.spellMitigation) * sim.target.spellTaken, FS.dot.ticks, FS.dot.interval); }
        } else if (sp0 === FRS) {                                   // frost: neither Stormstrike nor Concussion apply
          const raw = FRS.direct.min + (FRS.direct.max - FRS.direct.min) * sim.rng() + spPow * FRS.direct.coeff;
          resolveSpell(sim, 'Frost Shock', raw, { hit: 0, crit: sim.mods.critBonus, dmg: 1, critBonus: 0 });
        } else {
          const ssBonus = sim.aSS.active ? E.stormstrike.nature : 1; if (sim.aSS.active) sim.aSS.expire();
          const raw = ES.direct.min + (ES.direct.max - ES.direct.min) * sim.rng() + spPow * ES.direct.coeff;
          resolveSpell(sim, 'Earth Shock', raw, { hit: 0, crit: sim.mods.critBonus, dmg: ssBonus * conc, critBonus: 0 });
        }
        afterSpell(cost);
        return 1.5;
      };
      // opening: Flame Shock right after the totem, so the shock cooldown is already running when Stormstrike and its Lightning Bolt come
      if (b.fsFirst && fsNeeded()) { const w = castShock(); if (w) return w; }
      // Stormstrike: its +20% nature damage goes to the next Lightning Bolt (or Earth Shock), and Improved Stormstrike keeps half of the mana regeneration while casting
      if (b.stormstrike && now >= sim.cd.ss && sim.mana >= E.stormstrike.cost && sim.player.weapons.length) {
        sim.cd.ss = now + E.stormstrike.cd; spendMana(sim, E.stormstrike.cost); sim.lastCastAt = now; sim.gcdReadyAt = now + 1.5; sim.entry('Stormstrike').casts++;
        const norm = sim.player.dualWield ? 2.4 : 3.3, mh = sim.player.weapons[0], oh = sim.player.weapons[1];
        yellowAttack(sim, 'Stormstrike', () => (sim.weaponRoll(mh) + sim.ap() / 14 * norm) * E.stormstrike.wpn);
        if (oh) yellowAttack(sim, 'Stormstrike (off-hand)', () => (sim.weaponRoll(oh) + sim.ap() / 14 * norm) * 0.5 * E.stormstrike.wpn);
        sim.aSS.apply();
        if (b.improvedStormstrike && sim.rng() < 0.5 * b.improvedStormstrike) sim.istUntil = now + E.improvedStormstrike.dur;
        return 1.5;
      }
      const boltFirst = b.ssBuffOn === 'bolt' && L && sim.aSS.active && price(L.cost, conv) <= sim.mana;     // the Stormstrike bonus goes to a Lightning Bolt
      if (!boltFirst) { const w = castShock(); if (w) return w; }
      // Fire Nova on its own cooldown (Improved Fire Nova shortens it)
      if (b.fireNova && FN && now >= (sim.cd.fn || 0) && rem > 4) {
        const cost = price(FN.cost, 1), cd = Math.max(2, FN.cd - E.improvedFireNova.cd * (b.improvedFireNova || 0));
        if (sim.mana >= cost + (cost ? b.shockReserve : 0)) {
          sim.cd.fn = now + cd; spendMana(sim, cost); sim.lastCastAt = now; sim.gcdReadyAt = now + 1.5; sim.entry('Fire Nova').casts++;
          const raw = FN.direct.min + (FN.direct.max - FN.direct.min) * sim.rng() + spPow * FN.direct.coeff;
          resolveSpell(sim, 'Fire Nova', raw, { hit: 0, crit: sim.mods.critBonus, dmg: cof * (1 + E.improvedFireNova.dmg * (b.improvedFireNova || 0)), critBonus: 0 });
          afterSpell(cost);
          return 1.5;
        }
      }
      // Lightning Bolt from Maelstrom Weapon stacks, squeezed in between the cooldowns. Each stack takes 4% per talent rank off its cast time and mana cost
      // (five ranks and five stacks: instant and free). `maelstromMin` is the fewest stacks worth spending. The swings go on while it is cast.
      const mwStacks = b.maelstromWeapon && sim.aMW.active ? sim.aMW.stacks : 0;
      if (L && (mwStacks >= b.maelstromMin || (b.ssBuffOn === 'bolt' && sim.aSS.active))) {
        const red = Math.min(1, E.maelstrom.perStack * mwStacks);
        const lbCost = price(L.cost, (1 - red) * conv), castT = Math.max(1.5, (L.cast - E.elementalAlacrity.cast * (b.elementalAlacrity || 0)) * (1 - red));
        if (lbCost <= sim.mana) {
          if (mwStacks) sim.aMW.expire(); spendMana(sim, lbCost); sim.lastCastAt = now; sim.gcdReadyAt = now + castT; sim.entry('Lightning Bolt').casts++;
          const ssBonus = sim.aSS.active ? E.stormstrike.nature : 1; if (sim.aSS.active) sim.aSS.expire();
          const raw = L.direct.min + (L.direct.max - L.direct.min) * sim.rng() + spPow * L.direct.coeff;
          const mwI = Math.min(E.maelstrom.max, mwStacks) - 1;
          resolveSpell(sim, 'Lightning Bolt', raw, { hit: mwI >= 0 ? E.maelstrom.hit[mwI] : 0, crit: sim.mods.critBonus, dmg: ssBonus * conc * (mwI >= 0 ? 1 + E.maelstrom.dmg[mwI] : 1), critBonus: 0 });
          afterSpell(lbCost);
          return castT;
        }
      }
      const next = Math.min(b.stormstrike ? sim.cd.ss : Infinity, b.rageOfTheFarseer ? sim.cd.farseer : Infinity);
      return Math.max(0.1, Math.min(0.5, next - now));
    },
  };
}

// ---- druid.js ----
// Druid kits. Balance: Wrath, Starfire, Moonfire and Insect Swarm from the client's rank ladders (data/spells60.json: top / extra) and the
// Forever talent tooltips (Eclipse, Nature's Grace, Moonfury...). ASSUMED (Classic style): base mana, mana items, the Moonkin Aura crit
// applied to the druid itself. Not simulated: Omen of Clarity, Hurricane, Starfall-style effects.

// Build 1.60.1.70753 (client tables read on 2026-11-03) + Blizzard's class tuning notes of 3 Nov 2026: Genesis and Naturalist 2% per rank (1% before), Rend and Tear 3% per rank (2% before),
// Berserk and Improved Shifting Power are gone, Heart of the Wild moved to Restoration and Furor to Feral.
const DRUID = {
  improvedWrath: { cast: 0.1, cost: 0.10 }, genesis: { dmg: 0.02 }, moonglow: { cost: 0.25 / 3 }, improvedMoonfire: { dmg: 0.05, crit: 0.05 }, naturesMajesty: { crit: 0.02 },
  naturesReach: { hit: 0.02 }, naturesSplendor: { moonfire: 1, swarm: 1 }, vengeance: { critBonus: 0.2 }, improvedStarfire: { cast: 0.1 }, naturesGrace: { haste: 1.1, dur: 3 },
  naturalist: { dmg: 0.02 }, eclipse: { cast: 0.5, charges: 2, max: 4, dur: 15 }, moonfury: { dmg: 0.02 }, moonkinAura: { crit: 0.03 },
  manaPotion: { cd: 120, min: 1350, max: 2250 }, manaGem: { cd: 120, min: 1073, max: 1127 },
};

const DRUID_BAL_DEFAULT_BUILD = {
  improvedWrath: 0, genesis: 0, moonglow: 0, improvedMoonfire: 0, naturesMajesty: 0, naturesReach: 0, naturesSplendor: 0, insectSwarm: 0, vengeance: 0, improvedStarfire: 0,
  naturesGrace: 0, eclipse: 0, moonfury: 0, moonkinForm: 0, naturalist: 0,
  useCooldowns: true, usePotion: true, useGem: true,
};

function druidBalanceKit(build = {}, data = null) {
  const b = Object.assign({}, DRUID_BAL_DEFAULT_BUILD, build), D = DRUID;
  const wr = pickRank(data, 'druid', 'druid_wrath', 'Wrath'), sf = pickRank(data, 'druid', null, 'Starfire'), mf = pickRank(data, 'druid', 'druid_moonfire', 'Moonfire'), isw = pickRank(data, 'druid', null, 'Insect Swarm');
  const S = {};
  if (wr) S.wrath = fromRank(wr, { name: 'Wrath', schools: ['nature'], wrath: true });
  if (sf) S.starfire = fromRank(sf, { name: 'Starfire', schools: ['arcane'], starfire: true });
  if (mf) S.moonfire = fromRank(mf, { name: 'Moonfire', schools: ['arcane'], instant: true, moonfire: true });
  if (isw) S.swarm = fromRank(isw, { name: 'Insect Swarm', schools: ['nature'], instant: true, swarm: true });
  const def = {
    name: 'druid_balance', build: b, S,
    items: { potion: D.manaPotion, gem: D.manaGem },
    baseMana: (sim) => sim.stats.mana,
    keep: () => 0,
    setup(sim) {
      sim.aGrace = sim.addAura({ name: "Nature's Grace", duration: D.naturesGrace.dur, mods: { hasteMult: D.naturesGrace.haste } });
      sim.aEclipse = sim.addAura({ name: 'Eclipse', duration: D.eclipse.dur, maxStacks: D.eclipse.max });
      sim.critBase = D.naturesMajesty.crit * b.naturesMajesty + (b.moonkinForm ? D.moonkinAura.crit : 0);
      sim.spBonus = 0;
      // Waywatcher Eclipse (Sanctified set 1946, Wowhead Forever text): 2 pieces = Starfire +20 % on a target with Moonfire (the Wrath / Sunfire half: Sunfire is not in the kit); 6 = each Moonfire tick gives the next Starfire +10 % (max 5 stacks).
      // 4 (Starsurge) is not simulated
      { const we = setPieces(sim, 1946); sim.weSet = { two: we >= 2, six: we >= 6 }; sim.mfStack = 0; }
    },
    onTick(sim, s, r) { if (sim.weSet.six && s.moonfire) sim.mfStack = Math.min(5, sim.mfStack + 1); },
    mods(sim, s, kind) {
      let hit = D.naturesReach.hit * b.naturesReach, crit = sim.critBase, dmg = 1, critBonus = D.vengeance.critBonus * b.vengeance;
      dmg *= (1 + D.moonfury.dmg * b.moonfury) * (1 + D.naturalist.dmg * b.naturalist);
      if (kind === 'dot') dmg *= 1 + D.genesis.dmg * b.genesis;
      if (s.moonfire) { dmg *= 1 + D.improvedMoonfire.dmg * b.improvedMoonfire; crit += D.improvedMoonfire.crit * b.improvedMoonfire; }
      if (s.starfire && kind === 'direct') { if (sim.weSet.two && S.moonfire && dotActive(sim, S.moonfire.name)) dmg *= 1.2; dmg *= 1 + 0.1 * sim.mfStack; }      // set bonus (2, 6)
      return { hit, crit, dmg, critBonus };
    },
    castTime(sim, s) {
      let t = s.cast;
      if (s.wrath) t -= D.improvedWrath.cast * b.improvedWrath;
      if (s.starfire) { t -= D.improvedStarfire.cast * b.improvedStarfire; if (sim.aEclipse.active) t -= D.eclipse.cast; }
      return Math.max(0.5, t);
    },
    cost(sim, s) {
      let c = s.cost;
      if (s.wrath) c *= 1 - D.improvedWrath.cost * b.improvedWrath;
      c *= 1 - D.moonglow.cost * b.moonglow;
      return Math.round(c);
    },
    beforeCast(sim, s) { if (s.starfire && sim.aEclipse.active) sim.aEclipse.consumeStack(); },
    afterHit(sim, s, outcome) {
      if (outcome === 'miss') return;
      if (s.starfire) sim.mfStack = 0;
      if (s.wrath && b.eclipse) sim.aEclipse.apply(D.eclipse.charges);
      if (outcome === 'crit' && !s.dot && b.naturesGrace) sim.aGrace.apply();
    },
    choose(sim) {
      const now = sim.now, rem = sim.fightLen - now;
      if (b.layer) { const l = b.layer; if (l.includes('swarm') && S.swarm && rem > 6 && dotLeft(sim, S.swarm.name) < 0.8) return S.swarm; if (l.includes('moon') && S.moonfire && rem > 6 && dotLeft(sim, S.moonfire.name) < 0.8) return S.moonfire; return S.wrath; }      // harness layer
      if (S.swarm && b.insectSwarm && rem > 6 && dotLeft(sim, S.swarm.name) < 0.8) return S.swarm;
      if (S.moonfire && rem > 6 && dotLeft(sim, S.moonfire.name) < 0.8) return S.moonfire;
      if (sim.aEclipse.active && S.starfire) return S.starfire;
      return S.wrath;
    },
  };
  if (S.moonfire) S.moonfire.dotTicks = () => S.moonfire.dot.ticks + D.naturesSplendor.moonfire * b.naturesSplendor * 1;
  if (S.swarm) S.swarm.dotTicks = () => S.swarm.dot.ticks + b.naturesSplendor;
  return makeCaster(def);
}

// ---------------------------------------------------------------------------------------------------------------------------
// Feral (cat): energy and combo points like the Rogue, Claw / Shred / Rake as builders, Rip and Ferocious Bite as finishers. Numbers from
// the client's rank ladders (Claw, Shred, Rake, Rip, Ferocious Bite) and the Forever talent tooltips. ASSUMED (Classic style): the cat's
// natural weapon (speed 1.0, 17-25 damage), attack power from Strength and Agility (2 per Strength, 1 per Agility), 20 energy per 2 s,
// being behind the target for Shred, the Tiger's Fury energy grant (the client text makes it depend on a spell we cannot see) and the base mana (1300).
// From the client: Savage Roar (25 energy finisher, +30% physical damage, 9 + 6 s per combo point), Tiger's Fury (+15% for 6 s, 30 s cooldown, +60 energy),
// Shifting Power (40 energy for 55% of base mana, 16 s cooldown, -4 s per rank of Improved Shifting Power), Berserk (builders always crit for 15 s).
// Not simulated: Primal Bite, Swipe, Ravage, feral weapon attack power.

const DRUID_FERAL = {
  energy: { cap: 100, tick: 2, perTick: 20 }, natural: { min: 17, max: 25, speed: 1.0 },
  claw: { cost: 45, flat: 115, pct: 1.10 }, shred: { cost: 60, flat: 80, pct: 1.55 }, rake: { cost: 40, direct: 61, tick: 34, ticks: 3, interval: 3 },
  rip: { cost: 30, base: 15, perCp: 25.5, ticks: 6, interval: 2 }, bite: { cost: 35, base: 82, var: 0.73, perCp: 147 },
  ferocity: { cost: 1 }, shreddingAttacks: { cost: 6 }, savageFury: { dmg: 0.05 }, sharpenedClaws: { crit: 0.03 }, predatoryStrikes: { ap: 30 }, predatoryInstincts: { critDmg: 0.1 },
  rendAndTear: { dmg: 0.03 }, heartOfTheWild: { str: 0.02 }, leaderOfThePack: { crit: 0.03 }, naturesMajesty: { crit: 0.02 },
  savageRoar: { cost: 25, dmg: 1.30, base: 9, perCp: 6 }, tigersFury: { dmg: 1.15, dur: 6, cd: 30, energy: 60 }, shiftingPower: { energy: 40, cd: 16, costPct: 0.55, baseMana: 1300, cdPerRank: 4 },
  berserk: { dur: 15, cd: 180 }, bloodFrenzy: { cp: 0.5 }, manaPotion: { cd: 120, min: 1350, max: 2250 },
};

const DRUID_FERAL_DEFAULT_BUILD = {
  ferocity: 0, shreddingAttacks: 0, savageFury: 0, sharpenedClaws: 0, predatoryStrikes: 0, predatoryInstincts: 0, rendAndTear: 0, heartOfTheWild: 0, leaderOfThePack: 0, naturesMajesty: 0,
  shiftingPower: 0, improvedShiftingPower: 0, berserk: 0, bloodFrenzy: 0, behind: true, useCooldowns: true, usePotion: true,
};

function druidFeralKit(build = {}, data = null) {
  const b = Object.assign({}, DRUID_FERAL_DEFAULT_BUILD, build), F = JSON.parse(JSON.stringify(DRUID_FERAL));
  const cl = pickRank(data, 'druid', 'druid_claw', 'Claw'), sh = pickRank(data, 'druid', null, 'Shred'), rk = pickRank(data, 'druid', null, 'Rake'), rp = pickRank(data, 'druid', 'druid_rip', 'Rip'), fb = pickRank(data, 'druid', null, 'Ferocious Bite');
  const eff = (r, e, a) => r && r.effects.find((x) => x.effect === e && (a === undefined || x.aura === a));
  if (cl) { F.claw.cost = cl.cost.amount; F.claw.flat = eff(cl, 58).base; F.claw.pct = eff(cl, 31).base / 100; }
  if (sh) { F.shred.cost = sh.cost.amount; F.shred.flat = eff(sh, 58).base; F.shred.pct = eff(sh, 31).base / 100; }
  if (rk) { F.rake.cost = rk.cost.amount; F.rake.direct = eff(rk, 2).base; const d = eff(rk, 6, 3); F.rake.tick = d.base; F.rake.interval = d.period_ms / 1000; F.rake.ticks = Math.round(rk.duration_ms / d.period_ms); }
  if (rp) { F.rip.cost = rp.cost.amount; const d = eff(rp, 6, 3); F.rip.base = d.base; F.rip.perCp = d.per_resource; F.rip.interval = d.period_ms / 1000; F.rip.ticks = Math.round(rp.duration_ms / d.period_ms); }
  const sr = pickRank(data, 'druid', null, 'Savage Roar'), tf = pickRank(data, 'druid', null, "Tiger's Fury"), tfe = pickRank(data, 'druid', null, "Tiger's Fury Energy"), spw = pickRank(data, 'druid', null, 'Shifting Power'), bk = pickRank(data, 'druid', null, 'Berserk');
  if (sr) { F.savageRoar.cost = sr.cost.amount; F.savageRoar.dmg = 1 + sr.effects.find((e) => e.aura === 4).base / 100; }
  if (tf) { F.tigersFury.cd = tf.cooldown_ms / 1000; F.tigersFury.dur = tf.duration_ms / 1000; F.tigersFury.dmg = 1 + tf.effects[0].base / 100; }
  if (tfe) F.tigersFury.energy = tfe.effects.find((e) => e.effect === 30).base;
  if (spw) { F.shiftingPower.cd = spw.cooldown_ms / 1000; F.shiftingPower.energy = spw.effects.find((e) => e.effect === 30).base; F.shiftingPower.costPct = spw.cost_pct / 100; }
  if (bk) { F.berserk.cd = bk.cooldown_ms / 1000; F.berserk.dur = bk.duration_ms / 1000; }
  if (fb) { F.bite.cost = fb.cost.amount; const d = eff(fb, 2); F.bite.base = d.base; F.bite.var = d.variance; F.bite.perCp = d.per_resource; }
  // Blizzard's notes of 3 Nov 2026 (not in the client tables yet, read 2026-11-03): Shred 200% weapon damage (155%), Claw 140% (110%); Rip, Rake and Ferocious Bite
  // "base points and attack power scaling increased by about 25%". The values are applied only while the client still carries the old Shred value, so the
  // day the tables hold them the real numbers are used and nothing is counted twice.
  if (F.shred.pct < 1.99) {
    F.shred.pct = 2.0; F.claw.pct = 1.40;
    F.rip.base *= 1.25; F.rip.perCp *= 1.25; F.rip.apScale = 1.25; F.rake.direct *= 1.25; F.rake.tick *= 1.25; F.bite.base *= 1.25; F.bite.perCp *= 1.25;
  }
  return {
    name: 'druid_feral', build: b, F,
    setup(sim) {
      sim.player.resource = 'energy'; sim.kitBuild = b;
      const mods = sim.mods;
      sim.player = Object.assign({}, sim.player, { weapons: [{ min: sim.stats.catMax ? sim.stats.catMin : F.natural.min, max: sim.stats.catMax || F.natural.max, speed: F.natural.speed, type: '' }], dualWield: false });
      mods.apBonus += F.predatoryStrikes.ap * b.predatoryStrikes + Math.floor((sim.stats.str || 0) * F.heartOfTheWild.str * b.heartOfTheWild) * 2;
      mods.critBonus += F.sharpenedClaws.crit * b.sharpenedClaws + F.leaderOfThePack.crit * b.leaderOfThePack + F.naturesMajesty.crit * b.naturesMajesty;
      mods.critDmgBonus = F.predatoryInstincts.critDmg * b.predatoryInstincts;
      const st = sim.stats;
      setupMana(sim, { manaMax: st.mana || 0, mp5: st.mp5 || 0, spiritRegen: spiritRegenPerSec({ int: st.int, spi: st.spi }), castingFraction: 0 });
      sim.cd = { tf: 0, sp: 0, bk: 0, potion: 0 };
      sim.aSR = sim.addAura({ name: 'Savage Roar', duration: 39, mods: { dmgMult: F.savageRoar.dmg } });
      // Waywatcher Ferocity (Sanctified set 1945): 2 pieces = +2 energy per Rake or Rip tick; 4 = the Tiger's Fury damage bonus is doubled; 6 (Clearcasting and a longer Tiger's Fury on finishers) is not simulated
      { const wf = setPieces(sim, 1945); sim.wfSet = { two: wf >= 2, four: wf >= 4 }; }
      sim.aTF = sim.addAura({ name: "Tiger's Fury", duration: F.tigersFury.dur, mods: { dmgMult: 1 + (F.tigersFury.dmg - 1) * (sim.wfSet.four ? 2 : 1) } });
      sim.aBK = sim.addAura({ name: 'Berserk', duration: F.berserk.dur });
      sim.rageCap = F.energy.cap; sim.cp = 0; sim.ripUntil = 0; sim.rakeUntil = 0;
      const tick = () => { sim.gainRage(F.energy.perTick); sim.nextTick = sim.now + F.energy.tick; sim.schedule(F.energy.tick, tick); };
      sim.nextTick = F.energy.tick; sim.schedule(F.energy.tick, tick);
      sim.bleeding = () => sim.now < sim.ripUntil || sim.now < sim.rakeUntil;
    },
    start(sim) { sim.rage = sim.rageCap; },
    rotate(sim) {
      const now = sim.now, rem = sim.fightLen - now, energy = sim.rage, gcd = 1.0;
      if (b.autosOnly) return 5;      // harness layer
      if (b.usePotion && sim.manaMax && now >= sim.cd.potion && sim.mana <= sim.manaMax - 1800 && rem > 20) { sim.cd.potion = now + F.manaPotion.cd; sim.entry('Mana Potion').casts++; gainMana(sim, F.manaPotion.min + (F.manaPotion.max - F.manaPotion.min) * sim.rng()); }
      if (b.useCooldowns) {
        if (now >= sim.cd.tf && energy <= 100 - F.tigersFury.energy + 20) { sim.cd.tf = now + F.tigersFury.cd; sim.entry("Tiger's Fury").casts++; sim.aTF.apply(); sim.gainRage(F.tigersFury.energy); }
        if (b.berserk && now >= sim.cd.bk) { sim.cd.bk = now + F.berserk.cd; sim.entry('Berserk').casts++; sim.aBK.apply(); }
      }
      const spCost = Math.round(F.shiftingPower.costPct * F.shiftingPower.baseMana), spCd = Math.max(4, F.shiftingPower.cd - F.shiftingPower.cdPerRank * b.improvedShiftingPower);
      if (b.shiftingPower && now >= sim.cd.sp && sim.rage <= 100 - F.shiftingPower.energy && sim.mana >= spCost) {
        sim.cd.sp = now + spCd; spendMana(sim, spCost); sim.lastCastAt = now; sim.entry('Shifting Power').casts++; sim.gainRage(F.shiftingPower.energy);
      }
      const gcdLeft = Math.max(0, sim.gcdReadyAt - now);
      if (gcdLeft > 0) return gcdLeft;
      const wait = Math.max(0.05, sim.nextTick - now);
      const dmg = (isBuilder) => (1 + (isBuilder ? F.savageFury.dmg * b.savageFury : 0)) * (1 + (sim.bleeding() ? F.rendAndTear.dmg * b.rendAndTear : 0));
      const spell = (name) => ({ name, cd: 0, readyAt: 0, casts: 0 });
      const bonusCrit = () => (sim.aBK.active ? 1.0 : 0);
      const addCp = (o) => { if (o !== 'miss' && o !== 'dodge') sim.cp = Math.min(5, sim.cp + (o === 'crit' && b.bloodFrenzy && sim.rng() < F.bloodFrenzy.cp * b.bloodFrenzy ? 2 : 1)); };
      const mh = sim.player.weapons[0];
      const nearEnd = rem < 4;
      // finishers at five combo points (or a few at the very end)
      if ((sim.cp >= 5 || (nearEnd && sim.cp >= 3)) && energy >= Math.min(F.rip.cost, F.bite.cost)) {
        const srLeft = sim.aSR.active ? sim.aSR.endsAt - now : 0;
        if (rem > 6 && srLeft < 2.5 && energy >= F.savageRoar.cost) {
          return castGcd(sim, spell('Savage Roar'), () => { const cp = sim.cp; sim.spendRage(F.savageRoar.cost); sim.cp = 0; sim.aSR.apply(1, F.savageRoar.base + F.savageRoar.perCp * cp); }, gcd);
        }
        const ripDown = now >= sim.ripUntil - 1.0;
        if (ripDown && rem > 8 && energy >= F.rip.cost) {
          return castGcd(sim, spell('Rip'), () => {
            const cp = sim.cp; sim.spendRage(F.rip.cost); sim.cp = 0;
            const e = sim.entry('Rip'), out = sim.resolveYellow(0, true);
            if (out === 'miss' || out === 'dodge') { e.misses++; return; }
            const per = F.rip.base + F.rip.perCp * cp;
            sim.ripUntil = now + F.rip.ticks * F.rip.interval;
            const my = (sim.ripToken = (sim.ripToken || 0) + 1); let n = 0;
            const critP = sim.critChance(0), cm = sim.critMult(sim.mods.critDmgBonus);
            const step = () => { if (sim.ripToken !== my) return; const c = sim.rng() < critP; sim.record('Rip', (per + 0.01 * (F.rip.apScale || 1) * Math.min(cp, 4) * sim.ap()) * sim.mods.dmgMult * (c ? cm : 1), c ? 'crit' : 'hit'); if (sim.wfSet.two) sim.gainRage(2); if (++n < F.rip.ticks) sim.schedule(F.rip.interval, step); };
            sim.schedule(F.rip.interval, step);
          }, gcd);
        }
        if (energy >= F.bite.cost) {
          return castGcd(sim, spell('Ferocious Bite'), () => {
            const cp = sim.cp; sim.spendRage(F.bite.cost); sim.cp = 0;
            yellowAttack(sim, 'Ferocious Bite', () => (F.bite.base * (1 + F.bite.var * (sim.rng() - 0.5)) + F.bite.perCp * cp) * dmg(false), { critDmgBonus: sim.mods.critDmgBonus });
          }, gcd);
        }
      }
      // Savage Roar is worth casting at two or more points when it is down
      if (!sim.aSR.active && sim.cp >= 2 && rem > 12 && energy >= F.savageRoar.cost) {
        return castGcd(sim, spell('Savage Roar'), () => { const cp = sim.cp; sim.spendRage(F.savageRoar.cost); sim.cp = 0; sim.aSR.apply(1, F.savageRoar.base + F.savageRoar.perCp * cp); }, gcd);
      }
      if (sim.cp >= 5) return wait;
      // builders: Rake when it is down, then Shred (behind the target) or Claw
      const rakeCost = Math.max(10, F.rake.cost - F.ferocity.cost * b.ferocity), clawCost = Math.max(10, F.claw.cost - F.ferocity.cost * b.ferocity), shredCost = Math.max(10, F.shred.cost - F.shreddingAttacks.cost * b.shreddingAttacks);
      if (now >= sim.rakeUntil - 0.5 && rem > 6 && energy >= rakeCost) {
        return castGcd(sim, spell('Rake'), () => {
          sim.spendRage(rakeCost);
          const o = yellowAttack(sim, 'Rake', () => F.rake.direct * dmg(true), { critDmgBonus: sim.mods.critDmgBonus, bonusCrit: bonusCrit() });
          addCp(o);
          if (o !== 'miss' && o !== 'dodge') {
            sim.rakeUntil = now + F.rake.ticks * F.rake.interval;
            const my = (sim.rakeToken = (sim.rakeToken || 0) + 1); let n = 0;
            const step = () => { if (sim.rakeToken !== my) return; sim.record('Rake (bleed)', F.rake.tick * sim.mods.dmgMult * (1 + F.savageFury.dmg * b.savageFury), 'hit'); if (sim.wfSet.two) sim.gainRage(2); if (++n < F.rake.ticks) sim.schedule(F.rake.interval, step); };
            sim.schedule(F.rake.interval, step);
          }
        }, gcd);
      }
      if (b.behind && energy >= shredCost) return castGcd(sim, spell('Shred'), () => { sim.spendRage(shredCost); addCp(yellowAttack(sim, 'Shred', () => (sim.weaponRoll(mh) + sim.ap() / 14 * F.natural.speed + F.shred.flat) * F.shred.pct * dmg(true), { critDmgBonus: sim.mods.critDmgBonus, bonusCrit: bonusCrit() })); }, gcd);
      if (!b.behind && energy >= clawCost) return castGcd(sim, spell('Claw'), () => { sim.spendRage(clawCost); addCp(yellowAttack(sim, 'Claw', () => (sim.weaponRoll(mh) + sim.ap() / 14 * F.natural.speed + F.claw.flat) * F.claw.pct * dmg(true), { critDmgBonus: sim.mods.critDmgBonus, bonusCrit: bonusCrit() })); }, gcd);
      return wait;
    },
  };
}

// ---- paladin.js ----
// Retribution Paladin kit (two-handed melee with Seal of Command, Judgement, Holy Strike and Hammer of Wrath). Numbers: Holy Strike,
// Hammer of Wrath and the Seal costs come from the client's rank ladders (data/spells60.json: top / extra); talent numbers from the
// Forever tooltips. ASSUMED (Classic style): Seal of Command's 7 procs per minute, Judgement of Command's damage (the client only
// points at another spell), Vindication's proc chance, mana items, base mana, two-handed weapon speed normalisation (3.3).
// Not simulated: Exorcism and Consecration (low value on one target), blessings, Divine Favor, Holy Shock.

// Build 1.60.1.70753 + Blizzard's notes of 3 Nov 2026: Conviction 2% per rank on all spells and attacks (3 ranks), Two-Handed Weapon Specialization 2% per rank on Holy and Physical damage,
// Vindication no longer raises attack power, Improved Seals 3% per rank (5 ranks), Champion of the Light 12% of the Intellect per rank (5 ranks) and -0.2 s on Hammer of Wrath per rank,
// Vengeance stacks 5 times (notes; the client table still says 3), Instrument of Law and Twist of Light are gone. Not modelled: Unsealed Wrath, Pursuit of Justice, Eye for an Eye.
const PALADIN = {
  sealOfCommand: { cost: 210, ppm: 7, wpn: 0.7, duration: 30 },                                    // PPM ASSUMED (Classic)
  judgement: { cd: 10, costPct: 0.06, dmg: 72, spCoeff: 0.43, baseMana: 1250 },                    // damage and coefficient ASSUMED (Judgement of Command)
  holyStrike: { cost: 20, cd: 10, wpnPct: 0.5, flat: 93, spCoeff: 0.429, norm: 3.3 },
  hammerOfWrath: { cost: 425, cd: 6, cast: 1, dmg: 498, spCoeff: 0.429 },
  conviction: { crit: 0.02 }, improvedJudgement: { cd: 1 }, sanctifiedJudgement: { mana: 0.2 }, twoHandSpec: { dmg: 0.02 }, vengeance: { dmg: 0.01, stacks: 5, dur: 30 },
  vindication: { ap: 0, chance: 0.10, dur: 30 }, sacredArbiter: { dmg: 0.2 }, championOfLight: { sp: 0.12, cast: 0.2 }, divineStrength: { str: 0.02 }, divineIntellect: { int: 0.02 },
  benediction: { cost: 0.02 }, holyPower: { hs: 0.03 }, improvedSeals: { dmg: 0.03 }, instrumentOfLaw: { cast: 0.5 }, twistOfLight: { cost: 0.2 },
  manaPotion: { cd: 120, min: 1350, max: 2250 }, manaGem: { cd: 120, min: 1073, max: 1127 },
};

const PALADIN_RET_DEFAULT_BUILD = {
  conviction: 0, improvedJudgement: 0, sanctifiedJudgement: 0, twoHandSpec: 0, vengeance: 0, vindication: 0, sealOfCommand: 0, sacredArbiter: 0, championOfLight: 0,
  divineStrength: 0, divineIntellect: 0, benediction: 0, holyPower: 0, improvedSeals: 0, instrumentOfLaw: 0, twistOfLight: 0,
  useCooldowns: true, usePotion: true, useGem: true, executePhase: true,
};

function paladinRetKit(build = {}, data = null) {
  const b = Object.assign({}, PALADIN_RET_DEFAULT_BUILD, build), P = JSON.parse(JSON.stringify(PALADIN));
  const hs = pickRank(data, 'paladin', 'paladin_holy_strike', 'Holy Strike'), how = pickRank(data, 'paladin', null, 'Hammer of Wrath'), soc = pickRank(data, 'paladin', null, 'Seal of Command'), sor = pickRank(data, 'paladin', 'paladin_seal_of_righteousness', 'Seal of Righteousness');
  if (hs) { P.holyStrike.cost = hs.cost.amount; P.holyStrike.cd = hs.cooldown_ms / 1000; const e = hs.effects.find((x) => x.effect === 121); if (e) { P.holyStrike.flat = e.base; P.holyStrike.var = e.variance; P.holyStrike.spCoeff = e.sp_coeff; } }
  if (how) { P.hammerOfWrath.cost = how.cost.amount; P.hammerOfWrath.cd = how.cooldown_ms / 1000; P.hammerOfWrath.cast = how.cast_ms / 1000; const e = how.effects.find((x) => x.effect === 2); if (e) { P.hammerOfWrath.dmg = e.base; P.hammerOfWrath.spCoeff = e.sp_coeff; } }
  if (soc) P.sealOfCommand.cost = soc.cost.amount;
  return {
    name: 'paladin_retribution', build: b, P,
    setup(sim) {
      sim.player.resource = 'mana'; sim.kitBuild = b;
      const st = sim.stats, mods = sim.mods;
      const extraStr = Math.floor((st.str || 0) * P.divineStrength.str * b.divineStrength), extraInt = Math.floor((st.int || 0) * P.divineIntellect.int * b.divineIntellect);
      mods.apBonus += 2 * extraStr;
      mods.critBonus += P.conviction.crit * b.conviction + extraInt / 54 / 100 * 0;
      mods.dmgMult *= 1 + P.twoHandSpec.dmg * b.twoHandSpec;
      sim.spBonus = Math.floor((st.int || 0) * P.championOfLight.sp * b.championOfLight);
      setupMana(sim, { manaMax: st.mana + 15 * extraInt, mp5: st.mp5 || 0, spiritRegen: spiritRegenPerSec({ int: st.int, spi: st.spi }), castingFraction: 0.1 * 0 });
      sim.cd = { judgement: 0, holyStrike: 0, how: 0, potion: 0, gem: 0 };
      sim.sealUntil = -1; sim.sealCommand = false; sim.sealRight = false;
      sim.aVeng = sim.addAura({ name: 'Vengeance', duration: P.vengeance.dur, maxStacks: P.vengeance.stacks, mods: { dmgMult: 1 + P.vengeance.dmg * b.vengeance } });
      sim.aVind = sim.addAura({ name: 'Vindication', duration: P.vindication.dur, mods: { apMult: 1 + P.vindication.ap * b.vindication } });
      const holyMult = () => (1 + P.improvedSeals.dmg * b.improvedSeals) * sim.mods.dmgMult * (1 - sim.target.spellMitigation) * sim.target.spellTaken;      // Two-Handed Weapon Specialization boosts Holy damage too since build 70753
      sim.holyHit = (name, raw, bonusCrit = 0, critBonus = 0) => {
        const c = Math.max(0, Math.min(1, sim.stats.crit + sim.mods.critBonus + bonusCrit - (sim.target.spellCritSuppression || 0))), crit = sim.rng() < c;
        const melee = /Seal|Judgement|Holy Strike/.test(name);      // Forever: the seal hits, judgements and Holy Strike are melee specials, they crit for double
        const d = raw * holyMult() * (crit ? (melee ? sim.critMult(critBonus) : spellCritMult(sim, critBonus)) : 1);
        sim.record(name, d, crit ? 'crit' : 'hit');
        return crit;
      };
      const twoH = sim.player.weapons[0] && sim.player.weapons[0].twoHand;
      sim.norm = twoH ? P.holyStrike.norm : 2.4;
      sim.procs.push((s, outcome, source, isOH, isWhite) => {
        if (outcome === 'miss' || outcome === 'dodge') return;
        if (outcome === 'crit' && b.vengeance) s.aVeng.apply(1);
        if (b.vindication && s.rng() < P.vindication.chance) s.aVind.apply();
        if (isWhite && s.sealRight && s.now < s.sealUntil) {      // Seal of Righteousness rank 8 (Forever seal_of_righteousness.go): 18.8 x speed x hand + coefficient x spell power on every landed white hit, crit only
          const w = s.player.weapons[0], two = w.twoHand, hand = two ? 1.2 : 0.85 - 0.2 * Math.max(0, 2.0 - w.speed), coef = two ? 0.12 : 0.1;
          s.entry('Seal of Righteousness').casts++; s.holyHit('Seal of Righteousness', 18.8 * w.speed * hand + coef * (s.stats.sp + s.spBonus));
        }
        if (isWhite && s.sealCommand && s.now < s.sealUntil) {
          const w = s.player.weapons[0], chance = P.sealOfCommand.ppm * w.speed / 60;
          if (s.rng() < chance) { s.entry('Seal of Command').casts++; s.holyHit('Seal of Command', (s.weaponRoll(w) + s.ap() / 14 * w.speed) * P.sealOfCommand.wpn); }
        }
      });
    },
    rotate(sim) {
      const now = sim.now, rem = sim.fightLen - now;
      if (b.autosOnly) return 5;      // harness layer
      const st = sim.stats;
      if (b.usePotion && now >= sim.cd.potion && sim.mana <= sim.manaMax - 1800 && rem > 20) { sim.cd.potion = now + P.manaPotion.cd; sim.entry('Mana Potion').casts++; gainMana(sim, P.manaPotion.min + (P.manaPotion.max - P.manaPotion.min) * sim.rng()); }
      if (b.useGem && now >= sim.cd.gem && sim.mana <= sim.manaMax - 1100 && rem > 15) { sim.cd.gem = now + P.manaGem.cd; sim.entry('Mana Gem').casts++; gainMana(sim, P.manaGem.min + (P.manaGem.max - P.manaGem.min) * sim.rng()); }
      const cost = (c) => Math.round(c * (1 - P.benediction.cost * b.benediction));
      const judgeCost = Math.round(P.judgement.costPct * P.judgement.baseMana);
      // Judgement (no global cooldown): unleash the Seal of Command
      if (now >= sim.cd.judgement && (sim.sealCommand || sim.sealRight) && now < sim.sealUntil && sim.mana >= judgeCost) {
        sim.cd.judgement = now + P.judgement.cd - P.improvedJudgement.cd * b.improvedJudgement; spendMana(sim, judgeCost); sim.lastCastAt = now;
        if (sim.sealRight) {      // Judgement of Righteousness rank 8: 178.2 +-4.7 % + 0.429 spell power, rolled on the melee table without dodge or parry
          sim.entry('Judgement of Righteousness').casts++;
          const miss = Math.max(0, sim.table.miss - sim.hitFrac());
          if (sim.rng() < miss) sim.entry('Judgement of Righteousness').misses++;
          else sim.holyHit('Judgement of Righteousness', 178.2 * (1 + 0.094 * (sim.rng() - 0.5)) + (st.sp + sim.spBonus) * 0.429);
        } else {
        sim.entry('Judgement of Command').casts++;
        const e = sim.entry('Judgement of Command');
        sim.holyHit('Judgement of Command', P.judgement.dmg + (st.sp + sim.spBonus) * P.judgement.spCoeff);
        }
        if (b.sanctifiedJudgement) gainMana(sim, P.sealOfCommand.cost * P.sanctifiedJudgement.mana * b.sanctifiedJudgement);
      }
      const gcdLeft = Math.max(0, sim.gcdReadyAt - now);
      if (gcdLeft > 0) return gcdLeft;
      // keep the Seal up
      if (b.seal === 'righteousness' && (!sim.sealRight || sim.sealUntil - now < 1.5) && sim.mana >= cost(200) && rem > 3) {
        spendMana(sim, cost(200)); sim.lastCastAt = now; sim.gcdReadyAt = now + 1.5;
        sim.sealRight = true; sim.sealUntil = now + 30;
        return 1.5;
      }
      if (b.sealOfCommand && (!sim.sealCommand || sim.sealUntil - now < 1.5) && sim.mana >= cost(P.sealOfCommand.cost) && rem > 3) {
        spendMana(sim, cost(P.sealOfCommand.cost)); sim.lastCastAt = now; sim.gcdReadyAt = now + 1.5; sim.entry('Seal of Command').casts += 0;
        sim.sealCommand = true; sim.sealUntil = now + P.sealOfCommand.duration;
        return 1.5;
      }
      // Hammer of Wrath in the execute phase
      if (b.executePhase && sim.inExecute() && now >= sim.cd.how && sim.mana >= cost(P.hammerOfWrath.cost)) {
        sim.cd.how = now + P.hammerOfWrath.cd; spendMana(sim, cost(P.hammerOfWrath.cost)); sim.lastCastAt = now; sim.entry('Hammer of Wrath').casts++;
        sim.gcdReadyAt = now + 1.5;
        const t = Math.max(0.1, P.hammerOfWrath.cast - P.championOfLight.cast * b.championOfLight);      // Champion of the Light: -0.2 s per rank since build 70753 (Instrument of Law is gone)
        sim.schedule(t, () => { sim.holyHit('Hammer of Wrath', P.hammerOfWrath.dmg + (sim.stats.sp + sim.spBonus) * P.hammerOfWrath.spCoeff); });
        return 1.5;
      }
      // Holy Strike on cooldown
      if (now >= sim.cd.holyStrike && sim.mana >= cost(P.holyStrike.cost) && sim.player.weapons.length) {
        sim.cd.holyStrike = now + P.holyStrike.cd; spendMana(sim, cost(P.holyStrike.cost)); sim.lastCastAt = now; sim.gcdReadyAt = now + 1.5; sim.entry('Holy Strike').casts++;
        const w = sim.player.weapons[0], v = P.holyStrike.var || 0;
        const out = sim.resolveYellow(P.holyStrike.holy ? 0 : 0, true);
        const e = sim.entry('Holy Strike');
        if (out === 'miss') { e.misses++; sim.onMeleeHit('miss', 'Holy Strike', false, false); }
        else if (out === 'dodge') { e.dodges++; sim.onMeleeHit('dodge', 'Holy Strike', false, false); }
        else {
          const flat = P.holyStrike.flat * (1 + v * (sim.rng() - 0.5));
          const raw = (sim.weaponRoll(w) + sim.ap() / 14 * sim.norm + flat + (sim.stats.sp + sim.spBonus) * P.holyStrike.spCoeff) * P.holyStrike.wpnPct * (1 + P.sacredArbiter.dmg * b.sacredArbiter);      // Forever holy_strike.go: the 50 % weapon percent scales the flat part and the spell power too
          const crit = sim.holyHit('Holy Strike', raw, P.holyPower.hs * 0, 0);
          sim.onMeleeHit(crit ? 'crit' : 'hit', 'Holy Strike', false, false);
        }
        return 1.5;
      }
      const next = Math.min(sim.cd.holyStrike, sim.cd.how, sim.sealUntil - 1.4, sim.cd.judgement);
      return Math.max(0.1, Math.min(1.0, next - now));
    },
  };
}

// ---- tanks.js ----
// Tank kits: Protection Warrior, Protection Paladin and Bear Druid. The fight adds a raid boss that swings at the tank (engine.js _bossSwing:
// Classic attack table of a level-63 mob against the tank's defense, dodge, parry and block, armor mitigation, rage from the damage taken).
// The headline numbers are threat per second (TPS), damage taken per second, avoidance and block. Spell numbers come from the client's rank
// ladders (data/spells60.json: extra) and the Forever talent tooltips. ASSUMED (Classic style): Defensive Stance (+30% threat, -10% damage taken
// and dealt), Righteous Fury (+60% holy threat: from the client), Dire Bear Form threat +30%, the flat threat of Shield Slam, the boss swing
// (2.0 s, 9000 damage, +-15%), Seal of Righteousness' per-swing damage, Holy Shield's 8 charges, the bear's natural weapon, block value 40 + Strength / 20.
// Not simulated: Taunt, Concussion Blow, Shield Wall / Last Stand / Templar's Bulwark (emergency cooldowns), the attack-speed slow of Thunder Clap and the attack power cut of
// Demoralizing Shout / Roar on the mobs.
// Several enemies (sim.nT > 1, the 1 vs 5 targets section of the tank pages): the area abilities hit the first mobs, the single-target ones the main mob; the numbers of the
// area abilities are the game files' read by WoWSims Forever (sim/core/spelldata/spells_auto_gen.go, MIT): Thunder Clap rank 6 (4 mobs, 103 + 7 % AP, spell hit table, threat x1),
// Cleave rank 5 (2 mobs, weapon + 50, 96 flat threat shared by the mobs hit), Consecration rank 5 (8 ticks, 12 Holy on every mob + 27 + 4.2 % SP on the first 4), Swipe rank 5
// (3 mobs, 83 + 3 % AP, threat x1.75 as WoWSims), Demoralizing Shout rank 5 / Roar rank 5 (47.8 / 48.4 threat on every mob at level 60).

const spell = (name) => ({ name, cd: 0, readyAt: 0, casts: 0 });

// ---------------------------------------------------------------------------------------------------------------------------
// Protection Warrior
const WARRIOR_PROT = {
  stance: { threat: 1.8, taken: 0.9, dealt: 0.9 },       // Defensive Stance threat 80% since the notes of 3 Nov 2026 (30% before)
  shieldSlam: { cost: 20, cd: 6, dmg: 655, var: 0.05, threat: 0 },          // no flat threat (Forever: 0 until measured in game)
  revenge: { cost: 5, cd: 5, dmg: 153, var: 0.2, window: 5, threatMult: 2.25, apCoeff: 0.28 },   // threat = 2.25 x damage (Forever, measured in game on rank 2)
  sunder: { cost: 15, threat: 206, apCoeff: 0.05, armor: 450, maxStacks: 5, dur: 30 }, shieldBlock: { cost: 10, cd: 5, dur: 7, charges: 2, block: 0.75 }, heroicStrike: { cost: 15, flat: 157, threat: 152.4 }, bloodrage: { immediate: 10, overTime: 10, cd: 60 },
  shieldSpec: { block: 0.01, rage: 5, chance: 0.2 }, anticipation: { def: 4 }, toughness: { armor: 0.02 }, improvedRevenge: { dmg: 0.2 }, defiance: { threat: 0.2 / 3 },
  bastion: { dmg: 0.02 }, focusedRage: { cost: 1 }, masterOfDefense: { rage: 5, chance: 0.5 }, improvedSunder: { cost: 1 },
  thunderClap: { cost: 20, cd: 6, dmg: 103, apCoeff: 0.07, targets: 4 }, cleave: { cost: 20, flat: 50, targets: 2, threat: 96 }, demoShout: { cost: 10, dur: 45, threat: 47.8 },      // area (several mobs only)
};
const WARRIOR_PROT_DEFAULT_BUILD = {
  deflection: 0, improvedHeroicStrike: 0, shieldSpec: 0, anticipation: 0, toughness: 0, improvedRevenge: 0, defiance: 0, bastion: 0, focusedRage: 0, masterOfDefense: 0, improvedSunder: 0, shieldSlam: 0, improvedBloodrage: 0,
  useHeroicStrike: true, hsRageReserve: 25, useSunder: true, useRevenge: true, useShieldBlock: true,
};

function warriorProtKit(build = {}, data = null) {
  const b = Object.assign({}, WARRIOR_PROT_DEFAULT_BUILD, build), W = JSON.parse(JSON.stringify(WARRIOR_PROT));
  const ss = pickRank(data, 'warrior', null, 'Shield Slam'), rv = pickRank(data, 'warrior', null, 'Revenge'), su = pickRank(data, 'warrior', null, 'Sunder Armor'), hs = pickRank(data, 'warrior', null, 'Heroic Strike');
  const rg = (r) => (r.cost ? r.cost.amount / 10 : 0);
  if (ss) { W.shieldSlam.cost = rg(ss); W.shieldSlam.cd = ss.cooldown_ms / 1000; const e = ss.effects.find((x) => x.effect === 2); W.shieldSlam.dmg = e.base; W.shieldSlam.var = e.variance; }
  if (rv) { W.revenge.cost = rg(rv); W.revenge.cd = rv.cooldown_ms / 1000; const e = rv.effects.find((x) => x.effect === 2); W.revenge.dmg = e.base; W.revenge.var = e.variance; }
  if (su) { W.sunder.cost = rg(su); const e = su.effects.find((x) => x.effect === 63); if (e) W.sunder.threat = e.base; }
  if (hs) { W.heroicStrike.cost = rg(hs); W.heroicStrike.flat = hs.effects.find((x) => x.effect === 17).base; }
  const tc = pickRank(data, 'warrior', null, 'Thunder Clap');
  if (tc) { W.thunderClap.cost = rg(tc); W.thunderClap.cd = tc.cooldown_ms / 1000; W.thunderClap.dmg = tc.effects.find((x) => x.effect === 2).base; }
  return {
    name: 'warrior_protection', build: b, W,
    setup(sim) {
      sim.kitBuild = b; sim.player.resource = 'rage';
      const t = sim.tank, mods = sim.mods;
      t.defense += W.anticipation.def * b.anticipation; t.armor *= 1 + W.toughness.armor * b.toughness; t.block += W.shieldSpec.block * b.shieldSpec; t.parry += 0.01 * b.deflection;
      sim.takenMult *= W.stance.taken;
      mods.dmgMult *= W.stance.dealt * (t.shield ? 1 + W.bastion.dmg * b.bastion : 1);
      const tm = W.stance.threat * (1 + (t.shield ? W.defiance.threat * b.defiance : 0));   // Defiance multiplies the stance threat (Forever: 1.3 x 1.15 = 1.494 measured on white hits)
      sim.threatMult = (name) => (name === 'Revenge' ? tm * W.revenge.threatMult : tm);
      sim.rageCap = 100;
      mods.critBonus += 0.01 * (b.cruelty || 0);
      // Deep Wounds (Forever rolling bleed, see shared.js)
      if (b.deepWounds > 0 && sim.player.weapons[0]) {
        const mh0 = sim.player.weapons[0], dw = makeDeepWounds(sim, (mh0.min + mh0.max) / 2, 0.2 * b.deepWounds);
        sim.procs.push((s, outcome) => { if (outcome === 'crit') dw(); });
      }
      sim.sSS = sim.addSpell({ name: 'Shield Slam', cd: W.shieldSlam.cd, cost: () => Math.max(0, W.shieldSlam.cost - W.focusedRage.cost * b.focusedRage) });
      sim.sRV = sim.addSpell({ name: 'Revenge', cd: W.revenge.cd, cost: () => Math.max(0, W.revenge.cost - W.focusedRage.cost * b.focusedRage) });
      sim.sBR = sim.addSpell({ name: 'Bloodrage', cd: W.bloodrage.cd, cost: () => 0 });
      const hsCost = () => Math.max(0, W.heroicStrike.cost - W.focusedRage.cost * b.focusedRage - b.improvedHeroicStrike);
      sim.sHS = sim.addSpell({ name: 'Heroic Strike', cost: hsCost, onSwing(s, sw) {
        s.spendRage(hsCost()); s.entry('Heroic Strike').casts++;
        const o = yellowAttack(s, 'Heroic Strike', () => s.weaponRoll(sw.w) + s.ap() / 14 * sw.w.speed + W.heroicStrike.flat);
        if (o !== 'miss' && o !== 'dodge') s.threat(W.heroicStrike.threat * s.threatMult());      // flat threat of the client row (Forever)
      } });
      // Cleave (several mobs): the next swing hits 2 mobs for weapon + 50; the 96 flat threat is shared by the mobs it lands on (WoWSims heroic_strike_cleave.go)
      const clCost = () => Math.max(0, W.cleave.cost - W.focusedRage.cost * b.focusedRage);
      sim.sCL = sim.addSpell({ name: 'Cleave', cost: clCost, onSwing(s, sw) {
        s.spendRage(clCost()); s.entry('Cleave').casts++;
        const landed = [];
        s.onTargets(W.cleave.targets, (i) => { const o = yellowAttack(s, 'Cleave', () => s.weaponRoll(sw.w) + s.ap() / 14 * sw.w.speed + W.cleave.flat, { refund: i === 0 }); if (o !== 'miss' && o !== 'dodge') landed.push(i); });
        for (const i of landed) { s.tgt = i; s.threat(W.cleave.threat / landed.length * s.threatMult()); }
        s.tgt = 0;
      } });
      sim.rageThreat = (x) => { sim.gainRage(x); sim.threatSplit(5 * x * sim.threatMult()); };      // rage not made by hitting or being hit makes 5 threat each (Forever ThreatPerRageGained), shared by the mobs
      sim.demoUntil = -1;
      sim.revengeUntil = -1;
      // Shield Block (client row 2565): off the global cooldown, +75 % block chance for 7 s or 2 blocks
      sim.sSB = sim.addSpell({ name: 'Shield Block', cd: W.shieldBlock.cd, cost: () => W.shieldBlock.cost });
      sim.sbUntil = -1; sim.sbCharges = 0;
      sim.blockBonus = () => (sim.sbCharges > 0 && sim.now < sim.sbUntil ? W.shieldBlock.block : 0);
      // Sunder Armor stacks (-450 armor each, 30 s, refreshed by every cast); the armor is recomputed on the target when no major armor debuff is already assumed
      sim.sunderStacks = 0; sim.sunderUntil = -1; sim.sunderBaseArmor = sim.target.armor;
      sim.setSunder = (stacks) => { sim.sunderStacks = stacks; if (!sim.target.majorArmorDebuff) sim.dr = armorDR(Math.max(0, sim.sunderBaseArmor - W.sunder.armor * stacks)); };
      sim.bossHooks.push((s, out, dmg) => {
        if (out === 'block' && s.sbCharges > 0 && s.now < s.sbUntil) s.sbCharges--;
        if (dmg > 0) s.gainRage(2.5 * dmg / s.rageC);
        if (out === 'dodge' || out === 'parry' || out === 'block') s.revengeUntil = s.now + W.revenge.window;
        if (out === 'block' && b.shieldSpec && s.rng() < W.shieldSpec.chance * b.shieldSpec) s.rageThreat(W.shieldSpec.rage);
        if ((out === 'dodge' || out === 'parry') && b.masterOfDefense && t.shield && s.rng() < W.masterOfDefense.chance * b.masterOfDefense) s.rageThreat(W.masterOfDefense.rage);
      });
    },
    rotate(sim) {
      const now = sim.now, W2 = W;
      if (now >= sim.sBR.readyAt && sim.rage < 90) {      // Forever: Bloodrage whenever the rage is under 90
        sim.sBR.readyAt = now + W.bloodrage.cd; sim.entry('Bloodrage').casts++;
        const extra = 1 + 0.5 * b.improvedBloodrage / 2;
        sim.rageThreat(W.bloodrage.immediate * extra);
        for (let i = 1; i <= 10; i++) sim.schedule(i, () => sim.rageThreat(W.bloodrage.overTime * extra / 10));
      }
      if (sim.sunderStacks && now >= sim.sunderUntil) sim.setSunder(0);
      if (b.useShieldBlock && sim.tank.shield && now >= sim.sSB.readyAt && sim.rage >= W.shieldBlock.cost
        && (sim.rage >= 40 || (!(now < sim.revengeUntil) && sim.sRV.readyAt - now <= 1.5))) {      // Forever APL: at 40 rage, or to open the Revenge window
        sim.spendRage(W.shieldBlock.cost); sim.sSB.readyAt = now + W.shieldBlock.cd; sim.entry('Shield Block').casts++;
        sim.sbUntil = now + W.shieldBlock.dur; sim.sbCharges = W.shieldBlock.charges;
      }
      const aoe = sim.nT > 1, swingSpell = aoe ? sim.sCL : sim.sHS;
      if (b.useHeroicStrike && !sim.mhQueued && sim.rage >= swingSpell.cost() + b.hsRageReserve && sim.player.weapons.length) sim.mhQueued = swingSpell;
      const gcdLeft = Math.max(0, sim.gcdReadyAt - now);
      if (gcdLeft > 0) return gcdLeft;
      const rage = sim.rage, ssCost = sim.sSS.cost(), rvCost = sim.sRV.cost(), suCost = Math.max(0, W.sunder.cost - W.improvedSunder.cost * b.improvedSunder);
      if (aoe) {
        // Thunder Clap on every cooldown: 4 mobs, spell hit table (no melee hit, no crit for a warrior), physical damage through armor, threat 1 x damage
        if (!sim.sTC) sim.sTC = sim.addSpell({ name: 'Thunder Clap', cd: W.thunderClap.cd, cost: () => W.thunderClap.cost });
        if (now >= sim.sTC.readyAt && rage >= W.thunderClap.cost) {
          return castGcd(sim, sim.sTC, () => {
            sim.spendRage(W.thunderClap.cost);
            sim.onTargets(W.thunderClap.targets, () => {
              const e = sim.entry('Thunder Clap');
              if (sim.rng() < sim.target.spellMiss) { e.misses++; return; }
              sim.record('Thunder Clap', sim.mitigate((W.thunderClap.dmg + W.thunderClap.apCoeff * sim.ap()) * sim.mods.dmgMult, true), 'hit');
            });
          });
        }
        if (now >= sim.demoUntil && rage >= W.demoShout.cost) {
          return castGcd(sim, spell('Demoralizing Shout'), () => { sim.spendRage(W.demoShout.cost); sim.demoUntil = now + W.demoShout.dur; sim.onTargets(sim.nT, () => sim.threat(W.demoShout.threat * sim.threatMult())); });
        }
      }
      if (b.shieldSlam && sim.tank.shield && now >= sim.sSS.readyAt && rage >= ssCost) {
        return castGcd(sim, sim.sSS, () => {
          sim.spendRage(ssCost);
          const o = yellowAttack(sim, 'Shield Slam', () => W.shieldSlam.dmg * (1 + W.shieldSlam.var * (sim.rng() - 0.5)) + sim.tank.blockValue, { bonusCrit: -0.01 * (b.cruelty || 0) });   // Cruelty is a weapon crit mod: the shield attack does not get it (Forever)
          if (o !== 'miss' && o !== 'dodge') sim.threat(W.shieldSlam.threat * sim.threatMult());
        });
      }
      if (b.useRevenge && now < sim.revengeUntil && now >= sim.sRV.readyAt && rage >= rvCost) {
        return castGcd(sim, sim.sRV, () => {
          sim.spendRage(rvCost); sim.revengeUntil = -1;
          yellowAttack(sim, 'Revenge', () => (W.revenge.dmg * (1 + W.revenge.var * (sim.rng() - 0.5)) + W.revenge.apCoeff * sim.ap()) * (1 + W.improvedRevenge.dmg * b.improvedRevenge));
        });
      }
      // Sunder Armor: until five stacks, then refreshed in the last 10 s when Shield Slam is not within 1.5 s (Forever APL "Delay Check")
      const sunderDue = sim.sunderStacks < W.sunder.maxStacks || (sim.sSS.readyAt - now >= 1.5 && sim.sunderUntil - now <= 10);
      if (b.useSunder && sunderDue && rage >= suCost) {
        return castGcd(sim, spell('Sunder Armor'), () => {
          sim.spendRage(suCost);
          const o = sim.resolveYellow(0, true);
          if (o === 'miss' || o === 'dodge') { sim.gainRage(suCost); return; }      // a missed Sunder is refunded
          sim.sunderUntil = now + W.sunder.dur; sim.setSunder(Math.min(W.sunder.maxStacks, sim.sunderStacks + 1));
          sim.threat((W.sunder.threat + W.sunder.apCoeff * sim.ap()) * sim.threatMult());
        });
      }
      const next = Math.min(b.shieldSlam ? sim.sSS.readyAt : Infinity, sim.sRV.readyAt, sim.sBR.readyAt);
      return Math.max(0.1, Math.min(0.5, next - now));
    },
  };
}

// ---------------------------------------------------------------------------------------------------------------------------
// Protection Paladin
const PALADIN_PROT = {
  holyShield: { cost: 240, cd: 10, dur: 10, block: 0.30, dmg: 221, charges: 8 },                 // charges ASSUMED (Classic), the rest from the client
  holyStrike: { cost: 20, cd: 10, wpnPct: 0.5, flat: 93, spCoeff: 0.429 },
  judgement: { cd: 10, costPct: 0.06, baseMana: 1250, dmg: 178, spCoeff: 0.5 },
  sealCost: 200, sealPerSecond: 25, sealDur: 30,                                                // per-swing damage ASSUMED
  rf: { threat: 1.33, holy: 2.23 }, anticipation: { def: 4 }, toughness: { armor: 0.02 }, precision: { hit: 0.01 }, oneHand: { dmg: 0 }, improvedRf: { taken: 0.03 },
  reckoning: { chance: 0.08 }, redoubt: { chance: 0.02, block: 0.20, blocks: 5, dur: 10 }, ironCreed: { threat: 0.10 }, sacredDuty: { sta: 0.02 },
  manaPotion: { cd: 120, min: 1350, max: 2250 },
  consecration: { cost: 565, cd: 8, ticks: 8, tick: 12, bonus: 27, bonusCoeff: 0.042, bonusTargets: 4 },      // rank 5 (several mobs only)
};
const PALADIN_PROT_DEFAULT_BUILD = {
  anticipation: 0, toughness: 0, deflection: 0, precision: 0, oneHandWeaponSpecialization: 0, improvedRighteousFury: 0, reckoning: 0, redoubt: 0, ironCreed: 0, sacredDuty: 0, holyShield: 0, swiftJudgement: 0,
  usePotion: true,
};

function paladinProtKit(build = {}, data = null) {
  const b = Object.assign({}, PALADIN_PROT_DEFAULT_BUILD, build), P = JSON.parse(JSON.stringify(PALADIN_PROT));
  const hsh = pickRank(data, 'paladin', null, 'Holy Shield'), hst = pickRank(data, 'paladin', 'paladin_holy_strike', 'Holy Strike'), jor = pickRank(data, 'paladin', null, 'Judgement of Righteousness'), rf = pickRank(data, 'paladin', null, 'Righteous Fury');
  if (hsh) { P.holyShield.cost = hsh.cost.amount; P.holyShield.cd = hsh.cooldown_ms / 1000; P.holyShield.dur = hsh.duration_ms / 1000; P.holyShield.block = hsh.effects.find((e) => e.aura === 51).base / 100; P.holyShield.dmg = hsh.effects.find((e) => e.aura === 43).base; }
  if (hst) { P.holyStrike.cost = hst.cost.amount; P.holyStrike.cd = hst.cooldown_ms / 1000; const e = hst.effects.find((x) => x.effect === 121); if (e) { P.holyStrike.flat = e.base; P.holyStrike.spCoeff = e.sp_coeff; } }
  if (jor) { const e = jor.effects.find((x) => x.effect === 2); P.judgement.dmg = e.base + e.per_level * Math.max(0, 60 - jor.spell_level); P.judgement.spCoeff = e.sp_coeff; }
  if (rf) P.rf.threat = 1 + rf.effects.find((e) => e.aura === 10).base / 100;
  // Class tuning live Mon 7 Dec 2026 (Wowhead news 384100): Righteous Fury +80 % threat on everything (33 %; the +90 % on Holy stays additive), Holy Shield damage about -18 %,
  // Improved Righteous Fury -4/8/12 % damage taken (3/6/9). Seal / Judgement of Fury (-18 %, 100 % absorb) are not in this kit: it uses Seal of Righteousness.
  P.rf.threat = 1.80; P.rf.holy = P.rf.threat + 0.90; P.holyShield.dmg *= 0.82; P.improvedRf.taken = 0.04;
  return {
    name: 'paladin_protection', build: b, P,
    setup(sim) {
      sim.kitBuild = b; sim.player.resource = 'mana';
      const t = sim.tank, mods = sim.mods, st = sim.stats;
      t.defense += P.anticipation.def * b.anticipation; t.armor *= 1 + P.toughness.armor * b.toughness; t.parry += 0.01 * b.deflection;
      mods.hitBonus += P.precision.hit * b.precision;
      mods.dmgMult *= 1 + P.oneHand.dmg * b.oneHandWeaponSpecialization;
      sim.takenMult *= 1 - P.improvedRf.taken * b.improvedRighteousFury;
      const HOLY = /Holy|Seal|Judgement|Consecration/;
      sim.threatMult = (name) => (HOLY.test(name) ? P.rf.holy * (name === 'Holy Strike' ? 1 + P.ironCreed.threat * b.ironCreed : 1) : P.rf.threat);      // Righteous Fury (notes, 3 Nov 2026): +33% threat on everything and +90% more on Holy damage (additive)
      setupMana(sim, { manaMax: st.mana, mp5: st.mp5 || 0, spiritRegen: spiritRegenPerSec({ int: st.int, spi: st.spi }), castingFraction: 0 });
      sim.baseBlock = t.block; sim.hsUntil = -1; sim.hsCharges = 0; sim.redoubtBlocks = 0; sim.redoubtUntil = -1; sim.sealUntil = -1;
      sim.cd = { hs: 0, holyStrike: 0, judgement: 0, potion: 0 };
      const holy = (name, raw) => {
        const c = Math.max(0, Math.min(1, sim.stats.crit + sim.mods.critBonus - (sim.target.spellCritSuppression || 0))), crit = sim.rng() < c;
        sim.record(name, raw * (sim.mods.dmgMult) * (1 - sim.target.spellMitigation) * sim.target.spellTaken * (crit ? spellCritMult(sim) : 1), crit ? 'crit' : 'hit');
      };
      sim.holy = holy;
      sim.bossHooks.push((s, out, dmg) => {
        // active block bonuses
        if (dmg > 0 && b.redoubt && s.now >= s.redoubtUntil && s.rng() < P.redoubt.chance * b.redoubt) { s.redoubtUntil = s.now + P.redoubt.dur; s.redoubtBlocks = P.redoubt.blocks; }
        if (out === 'block') {
          if (s.now < s.hsUntil && s.hsCharges > 0) { s.hsCharges--; s.entry('Holy Shield').hits++; s.tgt = s.swinger; holy('Holy Shield', P.holyShield.dmg + (st.sp || 0) * 0.0); s.tgt = 0; }      // the blocked mob takes the hit
          if (s.redoubtBlocks > 0) s.redoubtBlocks--;
          if (b.reckoning && s.rng() < P.reckoning.chance * b.reckoning) s.whiteAttack(s.swings[0]);
        }
        // the block chance for the NEXT swing follows the active effects
        s.tank.block = s.baseBlock + (s.now < s.hsUntil && s.hsCharges > 0 ? P.holyShield.block : 0) + (s.now < s.redoubtUntil && s.redoubtBlocks > 0 ? P.redoubt.block : 0);
      });
      sim.procs.push((s, outcome, source, isOH, isWhite) => {
        if (outcome === 'miss' || outcome === 'dodge' || !isWhite || s.now >= s.sealUntil) return;
        const w = s.player.weapons[0]; s.entry('Seal of Righteousness').casts++; s.holy('Seal of Righteousness', P.sealPerSecond * (w ? w.speed : 2.5));
      });
    },
    rotate(sim) {
      const now = sim.now, st = sim.stats;
      if (b.usePotion && now >= sim.cd.potion && sim.mana <= sim.manaMax - 1800 && sim.fightLen - now > 20) { sim.cd.potion = now + P.manaPotion.cd; sim.entry('Mana Potion').casts++; gainMana(sim, P.manaPotion.min + (P.manaPotion.max - P.manaPotion.min) * sim.rng()); }
      const judgeCost = Math.round(P.judgement.costPct * P.judgement.baseMana);
      if (now >= sim.cd.judgement && now < sim.sealUntil && sim.mana >= judgeCost) {
        sim.cd.judgement = now + P.judgement.cd; spendMana(sim, judgeCost); sim.lastCastAt = now; sim.entry('Judgement of Righteousness').casts++;
        sim.holy('Judgement of Righteousness', P.judgement.dmg + (st.sp || 0) * P.judgement.spCoeff);
        if (b.swiftJudgement && false) sim.cd.judgement = now;
      }
      const gcdLeft = Math.max(0, sim.gcdReadyAt - now);
      if (gcdLeft > 0) return gcdLeft;
      if ((now >= sim.sealUntil - 1.5) && sim.mana >= P.sealCost && sim.fightLen - now > 3) {
        spendMana(sim, P.sealCost); sim.lastCastAt = now; sim.gcdReadyAt = now + 1.5; sim.sealUntil = now + P.sealDur; return 1.5;
      }
      if (b.holyShield && sim.tank.shield && now >= sim.cd.hs && sim.mana >= P.holyShield.cost) {
        sim.cd.hs = now + P.holyShield.cd; spendMana(sim, P.holyShield.cost); sim.lastCastAt = now; sim.gcdReadyAt = now + 1.5; sim.entry('Holy Shield').casts++;
        sim.hsUntil = now + P.holyShield.dur; sim.hsCharges = P.holyShield.charges; sim.tank.block = sim.baseBlock + P.holyShield.block;
        sim.schedule(P.holyShield.dur, () => { sim.tank.block = sim.baseBlock + (sim.now < sim.redoubtUntil && sim.redoubtBlocks > 0 ? P.redoubt.block : 0); });
        return 1.5;
      }
      // Consecration (several mobs): 8 ticks of 1 s, every mob takes 12 Holy, the first 4 also 27 + 4.2 % of the spell power (WoWSims consecration.go)
      if (sim.nT > 1 && now >= (sim.cd.cons || 0) && sim.mana >= P.consecration.cost) {
        const C = P.consecration; sim.cd.cons = now + C.cd; spendMana(sim, C.cost); sim.lastCastAt = now; sim.gcdReadyAt = now + 1.5; sim.entry('Consecration').casts++;
        for (let k = 1; k <= C.ticks; k++) sim.schedule(k, () => sim.onTargets(sim.nT, (i) => sim.holy('Consecration', C.tick + (i < C.bonusTargets ? C.bonus + (st.sp || 0) * C.bonusCoeff : 0))));
        return 1.5;
      }
      if (now >= sim.cd.holyStrike && sim.mana >= P.holyStrike.cost && sim.player.weapons.length) {
        sim.cd.holyStrike = now + P.holyStrike.cd; spendMana(sim, P.holyStrike.cost); sim.lastCastAt = now; sim.gcdReadyAt = now + 1.5; sim.entry('Holy Strike').casts++;
        const w = sim.player.weapons[0], out = sim.resolveYellow(0, true);
        if (out === 'miss' || out === 'dodge') { sim.entry('Holy Strike')[out === 'miss' ? 'misses' : 'dodges']++; return 1.5; }
        sim.holy('Holy Strike', (sim.weaponRoll(w) + sim.ap() / 14 * 2.4) * P.holyStrike.wpnPct + P.holyStrike.flat + (st.sp || 0) * P.holyStrike.spCoeff);
        return 1.5;
      }
      const next = Math.min(sim.cd.holyStrike, sim.cd.judgement, sim.cd.hs, sim.sealUntil - 1.5);
      return Math.max(0.1, Math.min(0.5, next - now));
    },
  };
}

// ---------------------------------------------------------------------------------------------------------------------------
// Bear Druid (Dire Bear Form)
const DRUID_BEAR = {
  armorMult: 4.6, threat: 2.15, natural: { min: 45, max: 70, speed: 2.5 },      // threat 1.5: Forever druid.go bearFormThreatMultiplier (was 1.3 ASSUMED)                         // armor +360% from the client; the rest ASSUMED
  maul: { cost: 15, flat: 128 }, swipe: { cost: 20, dmg: 83, apCoeff: 0.03, targets: 3, threat: 1.75 }, demoRoar: { cost: 10, dur: 30, threat: 48.4 }, lacerate: { cost: 15, tick: 15, ticks: 5, interval: 3, hit: 10 }, enrage: { rage: 10, cd: 60 },
  naturalReaction: { dodge: 0.01, rage: 5 }, feralSwiftness: { dodge: 0.02 }, thickHide: { armor: 60 }, heartOfTheWild: { sta: 0.04 }, sharpenedClaws: { crit: 0.03 },
  predatoryStrikes: { ap: 30 }, savageFury: { dmg: 0.05 }, feralInstinct: { dmg: 0.10 }, ferocity: { cost: 1 }, shreddingAttacks: { cost: 1 }, bloodFrenzy: { rage: 5, chance: 0.5 },
  leaderOfThePack: { crit: 0.03 },
};
const DRUID_BEAR_DEFAULT_BUILD = {
  rendAndTear: 0, naturalReaction: 0, feralSwiftness: 0, thickHide: 0, heartOfTheWild: 0, sharpenedClaws: 0, predatoryStrikes: 0, savageFury: 0, feralInstinct: 0, ferocity: 0, shreddingAttacks: 0, bloodFrenzy: 0, leaderOfThePack: 0, useSwipe: true, usePrimalBite: true, primalBiteThreat: 1,
};

function druidBearKit(build = {}, data = null) {
  const b = Object.assign({}, DRUID_BEAR_DEFAULT_BUILD, build), B = JSON.parse(JSON.stringify(DRUID_BEAR));
  const pbr = pickRank(data, 'druid', null, 'Primal Bite');
  if (pbr) { B.primalBite = { cost: pbr.cost.amount / 10, cd: pbr.cooldown_ms / 1000, flat: pbr.effects.find((e) => e.effect === 58).base }; }
  const mu = pickRank(data, 'druid', null, 'Maul'), sw = pickRank(data, 'druid', null, 'Swipe'), la = pickRank(data, 'druid', null, 'Lacerate'), en = pickRank(data, 'druid', null, 'Enrage');
  if (mu) { B.maul.cost = mu.cost.amount / 10; B.maul.flat = mu.effects.find((e) => e.effect === 58).base; }
  if (sw) { B.swipe.cost = sw.cost.amount / 10; B.swipe.dmg = sw.effects.find((e) => e.effect === 2).base; }
  if (la) { B.lacerate.cost = la.cost.amount / 10; const d = la.effects.find((e) => e.aura === 3); B.lacerate.tick = d.base; B.lacerate.interval = d.period_ms / 1000; B.lacerate.ticks = Math.round(la.duration_ms / d.period_ms); B.lacerate.hit = la.effects.find((e) => e.effect === 3).base; }
  if (en) { B.enrage.cd = en.cooldown_ms / 1000; B.enrage.rage = en.effects.find((e) => e.effect === 30).base / 10; }
  // Class tuning live Mon 7 Dec 2026 (Wowhead news 384100): Natural Reaction 2 % dodge a rank (1 %), Lacerate 20 % weapon damage a stack (10 %), threat multipliers
  // Maul 1.2 (1.75), Lacerate hit 1.5 (3.33), Lacerate bleed 2.3 (3.33), Primal Bite 2.1 (3), Swipe 1.75 unchanged. Thick Hide 1/2/3 armor per level = 60 a rank at 60, as we already had.
  B.naturalReaction.dodge = 0.02; B.lacerate.hit = 20; B.abilityThreat = { Swipe: B.swipe.threat, Maul: 1.2, Lacerate: 1.5, 'Lacerate (bleed)': 2.3, 'Primal Bite': 2.1 };
  return {
    name: 'druid_bear', build: b, B,
    setup(sim) {
      sim.kitBuild = b; sim.player.resource = 'rage';
      const t = sim.tank, mods = sim.mods;
      sim.player = Object.assign({}, sim.player, { weapons: [{ min: sim.stats.catMax ? sim.stats.catMin * B.natural.speed : B.natural.min, max: sim.stats.catMax ? sim.stats.catMax * B.natural.speed : B.natural.max, speed: B.natural.speed, type: '' }], dualWield: false });      // the paw swings the equipped weapon's damage per second at the form's speed
      t.armor = t.armor * B.armorMult + B.thickHide.armor * b.thickHide; t.dodge += B.naturalReaction.dodge * b.naturalReaction + B.feralSwiftness.dodge * b.feralSwiftness;
      t.health += 15 * Math.floor((t.stamina || 0) * B.heartOfTheWild.sta * b.heartOfTheWild);      // hotfix 1 Dec 2026: 15 health per Stamina point above 20
      mods.apBonus += B.predatoryStrikes.ap * b.predatoryStrikes; mods.critBonus += B.sharpenedClaws.crit * b.sharpenedClaws + B.leaderOfThePack.crit * b.leaderOfThePack;
      sim.threatMult = (name) => B.threat * (B.abilityThreat[name] || 1);      // per-ability multipliers (Swipe x1.75 as WoWSims swipe.go; the rest from the 7 Dec 2026 tuning)
      sim.rageThreat = (x) => { sim.gainRage(x); sim.threatSplit(5 * x * B.threat); };      // rage not made by hitting or being hit: 5 threat each (Forever), shared by the mobs
      sim.demoUntil = -1;
      sim.rageCap = 100;
      sim.sEN = sim.addSpell({ name: 'Enrage', cd: B.enrage.cd, cost: () => 0 });
      const maulCost = () => Math.max(0, B.maul.cost - B.ferocity.cost * b.ferocity);
      sim.sMaul = sim.addSpell({ name: 'Maul', cost: maulCost, onSwing(s, sw2) {
        s.spendRage(maulCost()); s.entry('Maul').casts++;
        yellowAttack(s, 'Maul', () => (s.weaponRoll(sw2.w) + s.ap() / 14 * sw2.w.speed + B.maul.flat) * (1 + B.savageFury.dmg * b.savageFury) * s.rt());
      } });
      sim.lacerateUntil = -1; sim.lacerateStacks = 0;
      sim.rt = () => (b.rendAndTear && sim.lacerateStacks > 0 && sim.now < sim.lacerateUntil ? 1 + 0.04 * b.rendAndTear : 1);      // Rend and Tear: +4 %/rank on specials and bleed ticks against a bleeding target (Forever feral.go)
      sim.bossHooks.push((s, out, dmg) => {
        if (dmg > 0) s.gainRage(2.5 * dmg / s.rageC);
        if (out === 'dodge' && b.naturalReaction && s.rng() < b.naturalReaction / 5) s.rageThreat(B.naturalReaction.rage);
      });
      sim.procs.push((s, outcome) => { if (outcome === 'crit' && b.bloodFrenzy && s.rng() < B.bloodFrenzy.chance * b.bloodFrenzy) s.gainRage(B.bloodFrenzy.rage); });
    },
    rotate(sim) {
      const now = sim.now, rem = sim.fightLen - now;
      if (now >= sim.sEN.readyAt) { sim.sEN.readyAt = now + B.enrage.cd; sim.entry('Enrage').casts++; sim.rageThreat(B.enrage.rage); }
      if (b.alwaysLacerate && !sim.mhQueued && sim.rage >= sim.sMaul.cost() + 5) sim.mhQueued = sim.sMaul;      // Forever APL: Maul queues (off the global cooldown) at 20 rage
      const gcdLeft = Math.max(0, sim.gcdReadyAt - now);
      if (gcdLeft > 0) return gcdLeft;
      const rage = sim.rage, lacCost = Math.max(0, B.lacerate.cost - B.shreddingAttacks.cost * b.shreddingAttacks), swCost = Math.max(0, B.swipe.cost - B.ferocity.cost * b.ferocity);
      const swipeHit = () => sim.onTargets(B.swipe.targets, (i) => yellowAttack(sim, 'Swipe', () => (B.swipe.dmg + B.swipe.apCoeff * sim.ap()) * (1 + B.savageFury.dmg * b.savageFury + B.feralInstinct.dmg * b.feralInstinct), { refund: i === 0 }));
      if (sim.nT > 1) {
        // several mobs: Demoralizing Roar kept up, Swipe (3 mobs) before Lacerate; Primal Bite and Maul stay on the main mob
        if (now >= sim.demoUntil && rage >= B.demoRoar.cost) return castGcd(sim, spell('Demoralizing Roar'), () => { sim.spendRage(B.demoRoar.cost); sim.demoUntil = now + B.demoRoar.dur; sim.onTargets(sim.nT, () => sim.threat(B.demoRoar.threat * B.threat)); }, 1.5);
        if (!(b.usePrimalBite && B.primalBite && now >= (sim.pbAt || 0) && rage >= B.primalBite.cost + 2) && rage >= swCost) {
          if (!sim.mhQueued && rage >= sim.sMaul.cost() + swCost + 5) sim.mhQueued = sim.sMaul;
          return castGcd(sim, spell('Swipe'), () => { sim.spendRage(swCost); swipeHit(); }, 1.5);
        }
      }
      if (b.alwaysLacerate && rage >= lacCost && !(b.usePrimalBite && B.primalBite && now >= (sim.pbAt || 0) && rage >= B.primalBite.cost + 2)) {      // Forever APL: Lacerate whenever the rage allows (the stacks refresh the bleed)
        const w0 = sim.player.weapons[0];
        return castGcd(sim, spell('Lacerate'), () => {
          sim.spendRage(lacCost);
          const ex = sim.lacerateStacks;
          const o = yellowAttack(sim, 'Lacerate', () => (sim.weaponRoll(w0) + sim.ap() / 14 * w0.speed) * (B.lacerate.hit / 100) * ex * sim.rt());
          if (o === 'miss' || o === 'dodge') return;
          sim.lacerateStacks = Math.min(5, sim.lacerateStacks + 1); sim.lacerateUntil = now + B.lacerate.ticks * B.lacerate.interval;
          const my = (sim.lacToken = (sim.lacToken || 0) + 1); let n = 0;
          const step = () => { if (sim.lacToken !== my) return; sim.record('Lacerate (bleed)', B.lacerate.tick * sim.lacerateStacks * sim.mods.dmgMult * sim.rt(), 'hit'); if (++n < B.lacerate.ticks) sim.schedule(B.lacerate.interval, step); else sim.lacerateStacks = 0; };
          sim.schedule(B.lacerate.interval, step);
        }, 1.5);
      }
      if (!b.alwaysLacerate && rage >= lacCost && (now >= sim.lacerateUntil - 2 || sim.lacerateStacks < 5) && rem > 4) {
        return castGcd(sim, spell('Lacerate'), () => {
          sim.spendRage(lacCost);
          const w1 = sim.player.weapons[0], nx = Math.min(5, sim.lacerateStacks + 1);      // WoWSims lacerate.go: the hit deals hit % of weapon damage x the stacks after the cast (1:2:3:4:5)
          const o = yellowAttack(sim, 'Lacerate', () => (w1 ? sim.weaponRoll(w1) + sim.ap() / 14 * w1.speed : 0) * (B.lacerate.hit / 100) * nx * sim.rt());
          if (o === 'miss' || o === 'dodge') return;
          sim.lacerateStacks = Math.min(5, sim.lacerateStacks + 1); sim.lacerateUntil = now + B.lacerate.ticks * B.lacerate.interval;
          const my = (sim.lacToken = (sim.lacToken || 0) + 1); let n = 0;
          const step = () => { if (sim.lacToken !== my) return; sim.record('Lacerate (bleed)', B.lacerate.tick * sim.lacerateStacks * sim.mods.dmgMult, 'hit'); if (++n < B.lacerate.ticks) sim.schedule(B.lacerate.interval, step); else sim.lacerateStacks = 0; };
          sim.schedule(B.lacerate.interval, step);
        }, 1.5);
      }
      // Primal Bite (Feral talent): the rage spender on a 6 s cooldown, instant, high threat (the client does not quantify it: primalBiteThreat)
      if (b.usePrimalBite && B.primalBite && now >= (sim.pbAt || 0) && rage >= B.primalBite.cost + 2) {
        return castGcd(sim, spell('Primal Bite'), () => {
          sim.spendRage(B.primalBite.cost); sim.pbAt = now + B.primalBite.cd;
          const w = sim.player.weapons[0];
          const o = yellowAttack(sim, 'Primal Bite', () => ((w ? sim.weaponRoll(w) + sim.ap() / 14 * w.speed : 0) + B.primalBite.flat) * sim.rt());
          if (o !== 'miss' && o !== 'dodge' && b.primalBiteThreat > 1) sim.threat(B.primalBite.flat * (b.primalBiteThreat - 1) * sim.threatMult());
        }, 1.5);
      }
      if (!sim.mhQueued && rage >= sim.sMaul.cost() + 5) sim.mhQueued = sim.sMaul;
      if (b.useSwipe && rage >= swCost + 10) {
        return castGcd(sim, spell('Swipe'), () => {
          sim.spendRage(swCost);
          swipeHit();
        }, 1.5);
      }
      return Math.max(0.1, Math.min(0.5, sim.sEN.readyAt - now));
    },
  };
}

// ---- kits.js ----
// Kit registry: a serializable {name, build} -> engine spec object (needed to cross the Worker boundary).

function makeKit(name, build, data) {
  switch (name) {
    case 'warrior_fury': return furyKit(build, data);
    case 'warrior_arms': return armsKit(build, data);
    case 'rogue_combat': case 'rogue_assassination': case 'rogue_subtlety': return rogueKit(build, data);
    case 'mage_fire': return mageKit(Object.assign({}, build, { rotation: 'fire' }), data);
    case 'mage_frost': return mageKit(Object.assign({}, build, { rotation: 'frost' }), data);
    case 'mage_arcane': return mageKit(Object.assign({}, build, { rotation: 'arcane' }), data);
    case 'warlock_affliction': return warlockKit(Object.assign({}, build, { rotation: 'affliction' }), data);
    case 'warlock_destruction': return warlockKit(Object.assign({}, build, { rotation: 'destruction' }), data);
    case 'warlock_demonology': return warlockKit(Object.assign({ sacrifice: 'imp' }, build, { rotation: 'destruction' }), data);
    case 'hunter_marksmanship': case 'hunter_beastmastery': return hunterKit(build, data);
    case 'priest_shadow': return priestKit(build, data);
    case 'shaman_elemental': return shamanElementalKit(build, data);
    case 'druid_balance': return druidBalanceKit(build, data);
    case 'paladin_retribution': return paladinRetKit(build, data);
    case 'shaman_enhancement': return shamanEnhancementKit(build, data);
    case 'druid_feral': return druidFeralKit(build, data);
    case 'warrior_protection': return warriorProtKit(build, data);
    case 'paladin_protection': return paladinProtKit(build, data);
    case 'druid_bear': return druidBearKit(build, data);
    case 'hunter_melee': return hunterMeleeKit(build, data);
    default: throw new Error('unknown kit ' + name);
  }
}
const KITS = { warrior_fury: 'Fury Warrior', warrior_arms: 'Arms Warrior', rogue_combat: 'Combat Rogue', rogue_assassination: 'Assassination Rogue', rogue_subtlety: 'Subtlety Rogue', mage_fire: 'Fire Mage', mage_frost: 'Frost Mage', mage_arcane: 'Arcane Mage', warlock_affliction: 'Affliction Warlock', warlock_destruction: 'Destruction Warlock', warlock_demonology: 'Demonology Warlock', hunter_marksmanship: 'Marksmanship Hunter', hunter_beastmastery: 'Beast Mastery Hunter', hunter_melee: 'Survival Hunter', priest_shadow: 'Shadow Priest', shaman_elemental: 'Elemental Shaman', druid_balance: 'Balance Druid', paladin_retribution: 'Retribution Paladin', shaman_enhancement: 'Enhancement Shaman', druid_feral: 'Feral Druid (cat)', warrior_protection: 'Protection Warrior', paladin_protection: 'Protection Paladin', druid_bear: 'Bear Druid' };

// ---- weights.js ----
// Stat weights by central finite difference with common random numbers (same seeds on both sides),
// expressed in DPS per point of each stat, then normalised to Attack Power.

function withStats(cfg, delta) {
  const stats = Object.assign({}, cfg.player.stats);
  for (const k in delta) stats[k] = (stats[k] || 0) + delta[k];
  return Object.assign({}, cfg, { player: Object.assign({}, cfg.player, { stats }) });
}

function statWeights(cfg, iterations = 4000, seedBase = 1) {
  const caster = cfg.player.resource === 'mana';
  const probes = {
    ap: caster ? { sp: 40 } : { ap: 40 },       // main power stat: attack power or spell power
    crit: { crit: 0.01 },      // per 1%
    hit: { hit: 0.01 },        // per 1%
    haste: { haste: 0.01 },    // per 1% (multiplier 1 -> 1.01)
  };
  const out = {};
  for (const k in probes) {
    const d = probes[k];
    const up = {}, down = {};
    for (const s in d) { up[s] = d[s]; down[s] = -d[s]; }
    const hi = runBatch(withStats(cfg, up), iterations, seedBase).mean;
    const lo = runBatch(withStats(cfg, down), iterations, seedBase).mean;
    out[k] = (hi - lo) / 2;
  }
  if (caster && Math.abs(out.ap) < 1e-9) {        // a mana user that does not scale with spell power (Hunter, Retribution, Enhancement): probe attack power instead
    const up = runBatch(withStats(cfg, { ap: 40 }), iterations, seedBase).mean, lo = runBatch(withStats(cfg, { ap: -40 }), iterations, seedBase).mean;
    out.ap = (up - lo) / 2;
  }
  const apPer = out.ap / 40;                      // DPS per AP (spell power for casters)
  return {
    perPoint: { ap: apPer, crit: out.crit, hit: out.hit, haste: out.haste },
    normalizedToAp: { ap: 1, crit: out.crit / apPer, hit: out.hit / apPer, haste: out.haste / apPer },  // "1% crit = X AP"
  };
}

// ---- optimizer.js ----
// Gear optimizer: weight-based prefilter, then coordinate ascent with the real simulator using
// common random numbers (paired seeds => tiny noise on the DPS difference between two sets).
// Armor/jewelry slots and weapons are optimized together; weapons follow the spec's weapon mode
// ('dw' = main hand + off hand, '2h' = one two-hander).

// Linear score of an item with stat weights expressed as AP-equivalents.
// Casters: spell power plus Intellect (crit + mana), spirit and mp5 at fixed Classic-style values (only a prefilter: the real simulator picks).
function casterScore(item, w) {
  const s = item.st || {};
  return (s.splpwr || 0) + (s.spldmg || 0) + (s.int || 0) * (w.crit / 59.5 + 0.2) + (s.critstrkrtng || 0) / 14 * w.crit + (s.hitrtng || 0) / 10 * w.hit + (s.hastertng || 0) / 10 * w.haste + (s.manargn || 0) * 0.8 + (s.spi || 0) * 0.1;
}
// Hunters: ranged attack power (Agility counts twice: attack power and crit), Intellect through Careful Aim, ranged weapon dps.
function hunterScore(item, w) {
  const s = item.st || {};
  return (s.agi || 0) * (1 + w.crit / 53) + (s.atkpwr || 0) + (s.int || 0) * 0.2 + (s.critstrkrtng || 0) / 14 * w.crit + (s.hitrtng || 0) / 10 * w.hit + (s.hastertng || 0) / 10 * w.haste + (s.dps || 0) * (w.dpsPerWeaponDps || 8) + (s.manargn || 0) * 0.5;
}
// Tanks: armor, Stamina, defense, Strength and Agility (dodge) first, then threat (attack power, hit, crit, weapon dps).
function tankScore(item, w) {
  const s = item.st || {};
  return ((s.armor || 0) + (s.armorbonus || 0)) * 0.02 + (s.sta || 0) * 0.8 + (s.defrtng || 0) * 2 + (s.str || 0) * 0.6 + (s.agi || 0) * 0.6 + (s.atkpwr || 0) * 0.3 + (s.hitrtng || 0) * 0.8 + (s.critstrkrtng || 0) * 0.4 + (s.dps || 0) * 6;
}
function score(item, w) {
  if (w.tank) return tankScore(item, w);
  if (w.caster) return casterScore(item, w);
  if (w.hunter) return hunterScore(item, w);
  const s = item.st || {};
  return (s.str || 0) * 2 + (s.agi || 0) * w.agi + (s.atkpwr || 0)
    + (s.critstrkrtng || 0) / 14 * w.crit + (s.hitrtng || 0) / 10 * w.hit + (s.hastertng || 0) / 10 * w.haste
    + (s.dps || 0) * (w.dpsPerWeaponDps || 8);
}

const WEAPON_SLOTS = { dw: ['mh', 'oh'], '2h': ['th'], caster: ['th'], ranged: ['rng', 'th'], stick: ['th'], tank: ['mh'] };

function weaponCandidates(pool, cls, slot, mode) {
  const w = pool.weapons(cls, 60);
  if (slot === 'rng') return w.ranged;
  if ((mode === 'ranged' || mode === 'stick') && slot === 'th') return w.twoHand.concat(w.oneHand, w.mainHand);   // melee weapon only lends its stats to a hunter
  if (slot === 'mh') return w.oneHand.concat(w.mainHand);
  if (slot === 'oh') return w.oneHand.concat(w.offHand);
  return w.twoHand;
}

// Generic async core. `evaluate(spec)` -> Promise<number> (mean DPS), `getWeights(spec)` -> Promise<{agi,crit,hit,haste}>.
async function optimizeGearAsync({ pool, character, evaluate, getWeights, prefilter = 4, weaponPrefilter = 6, maxPasses = 3, onProgress, weaponMode, caster, ranged, tank }) {
  const cls = character.class, base = Object.assign({}, character, { gear: [], weapons: [] });
  const mode = caster ? 'caster' : ranged ? 'ranged' : weaponMode || ((character.weapons || []).length > 1 ? 'dw' : ((character.weapons || [])[0] && character.weapons[0].twoHand ? '2h' : 'dw'));
  const wslots = WEAPON_SLOTS[mode];
  const SLOTS = slotsFor(mode);
  const bySlot = {};
  for (const s of SLOTS) bySlot[s] = (character.gear || []).find((g) => g.slot === s) || null;
  // current weapons by role
  const wsel = {};
  const cw = character.weapons || [];
  if (mode === 'ranged') { wsel.rng = cw[0] ? pool.byId.get(cw[0].itemId) || null : null; wsel.th = null; }
  else if (mode === 'tank') wsel.mh = cw[0] ? pool.byId.get(cw[0].itemId) || null : null;
  else if (mode === '2h' || mode === 'caster' || mode === 'stick') wsel.th = cw[0] ? pool.byId.get(cw[0].itemId) || null : null;
  else { wsel.mh = cw[0] ? pool.byId.get(cw[0].itemId) || null : null; wsel.oh = cw[1] ? pool.byId.get(cw[1].itemId) || null : null; }

  const specOf = () => {
    // casters have no swung weapon: the staff only contributes its stats, so it rides along with the gear
    const weapons = mode === 'caster' || mode === 'stick' ? [] : mode === 'tank' ? (wsel.mh ? [toWeapon(wsel.mh, false)] : []) : mode === 'ranged' ? (wsel.rng ? [toWeapon(wsel.rng, false)] : []) : mode === '2h'
      ? (wsel.th ? [toWeapon(wsel.th, false)] : [])
      : [wsel.mh && toWeapon(wsel.mh, false), wsel.oh && toWeapon(wsel.oh, true)].filter(Boolean);
    const gear = SLOTS.map((s) => bySlot[s]).filter(Boolean);
    if ((mode === 'caster' || mode === 'ranged' || mode === 'stick') && wsel.th) gear.push({ slot: 'th', id: wsel.th.id, name: wsel.th.name, st: wsel.th.st });
    return Object.assign({}, base, { gear, weapons });
  };
  // start from the best static pick when a weapon slot is empty (the engine needs a weapon to swing)
  const staticW = { agi: 0.3, crit: caster ? 6 : 28, hit: caster ? 8 : 22, haste: 20, dpsPerWeaponDps: 8, caster: !!caster, hunter: !!ranged, tank: !!tank };
  for (const slot of wslots) {
    if (wsel[slot]) continue;
    const taken = new Set(wslots.filter((x) => wsel[x]).map((x) => wsel[x].id));
    const c = weaponCandidates(pool, cls, slot, mode).filter((i) => !taken.has(i.id)).sort((x, y) => score(y, staticW) - score(x, staticW));
    wsel[slot] = c[0] || null;
  }
  // Items with a proc or an on-use effect have no stats to rank them by: always try a few of them next to the best-scoring ones.
  const fxItems = (character.effects && character.effects.items) || {};
  const withEffectItems = (top, all) => {
    const have = new Set(top.map((i) => i.id));
    const extra = all.filter((i) => fxItems[i.id] && !have.has(i.id)).slice(0, 6);
    return top.concat(extra);
  };
  const w = Object.assign({ caster: !!caster, hunter: !!ranged, tank: !!tank }, await getWeights(specOf()));
  let best = await evaluate(specOf());
  const log = [{ pass: 0, dps: best }];
  for (let pass = 1; pass <= maxPasses; pass++) {
    let improved = false;
    // weapons first: they dominate the result
    for (const slot of wslots) {
      const others = new Set(wslots.filter((s) => s !== slot && wsel[s]).map((s) => wsel[s].id));
      let cands = weaponCandidates(pool, cls, slot, mode).filter((i) => !others.has(i.id));
      cands.sort((a, b) => score(b, w) - score(a, w));
      cands = withEffectItems(cands.slice(0, weaponPrefilter), weaponCandidates(pool, cls, slot, mode).filter((i) => !others.has(i.id)));
      const current = wsel[slot];
      let bestItem = current, bestDps = best;
      for (const it of cands) {
        if (current && it.id === current.id) continue;
        wsel[slot] = it;
        const d = await evaluate(specOf());
        if (d > bestDps + 0.05) { bestDps = d; bestItem = it; }
      }
      wsel[slot] = bestItem;
      if (bestDps > best + 0.05) { best = bestDps; improved = true; log.push({ pass, slot, name: bestItem && bestItem.name, dps: best }); }
      if (onProgress) onProgress({ pass, slot, dps: best });
    }
    for (const slot of SLOTS) {
      const used = new Set(SLOTS.filter((s) => s !== slot && bySlot[s]).map((s) => bySlot[s].id));
      let cands = pool.forSlot(slot, cls, 60, mode).filter((i) => !used.has(i.id));
      cands.sort((a, b) => score(b, w) - score(a, w));
      cands = withEffectItems(cands.slice(0, prefilter), pool.forSlot(slot, cls, 60, mode).filter((i) => !used.has(i.id)));
      const current = bySlot[slot];
      let bestItem = current, bestDps = best;
      for (const it of cands) {
        if (current && it.id === current.id) continue;
        bySlot[slot] = { slot, id: it.id, name: it.name, st: it.st, set: it.set };
        const d = await evaluate(specOf());
        if (d > bestDps + 0.05) { bestDps = d; bestItem = bySlot[slot]; }
      }
      bySlot[slot] = bestItem;
      if (bestDps > best + 0.05) { best = bestDps; improved = true; log.push({ pass, slot, name: bestItem && bestItem.name, dps: best }); }
      if (onProgress) onProgress({ pass, slot, dps: best });
    }
    if (!improved) break;
  }
  const weapons = wslots.map((s) => wsel[s] && { slot: s, id: wsel[s].id, name: wsel[s].name, st: wsel[s].st }).filter(Boolean);
  return { dps: best, gear: SLOTS.map((s) => bySlot[s]).filter(Boolean), weapons, weaponMode: mode, log, weights: w };
}

// Synchronous-looking helper for node scripts and tests: evaluates on the current thread.
function optimizeGear({ pool, character, kit, fightLen = 180, iterations = 600, seed = 11, weights, objective, ...rest }) {
  const evaluate = async (spec) => {
    const ch = buildCharacter(spec);
    const r = runBatch({ fightLen, player: ch.player, target: ch.target, kitFactory: kit }, iterations, seed);
    return objective ? objective(r, ch) : r.mean;
  };
  const getWeights = async (spec) => {
    if (weights) return weights;
    const ch = buildCharacter(spec);
    const sw = statWeights({ fightLen, player: ch.player, target: ch.target, kitFactory: kit }, 1500, seed);
    return { agi: 0.05 * sw.normalizedToAp.crit, crit: sw.normalizedToAp.crit, hit: sw.normalizedToAp.hit, haste: sw.normalizedToAp.haste };
  };
  return optimizeGearAsync({ pool, character, evaluate, getWeights, ...rest });
}

root.Sim60 = { Sim, Aura, runBatchRaw, mergeRaw, finalize, runBatch, buildCharacter, ItemPool, toWeapon, EQUIP_SLOTS, BUFFS, CONSUMABLES, DEBUFFS, PRESET_RAID, RACIAL_SKILL, RACE_MODS, BASE_L60_HUMAN, PRESET_CASTER, PRESET_HUNTER, resolveEffects, furyKit, armsKit, rogueKit, mageKit, warlockKit, hunterKit, hunterMeleeKit, priestKit, shamanElementalKit, shamanEnhancementKit, druidBalanceKit, druidFeralKit, paladinRetKit, warriorProtKit, paladinProtKit, druidBearKit, slotsFor, makeKit, KITS, statWeights, optimizeGear, optimizeGearAsync, validateRanks, parseShareHash, ranksToBuild, ranksFromNames, PRESETS, NAME_TO_KEY, FURY_DEFAULT_BUILD, ARMS_DEFAULT_BUILD, WARRIOR, warriorFromData, meleeTable, armorDR };
})(typeof self !== 'undefined' ? self : this);
