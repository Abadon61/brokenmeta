// Hunter kit (Marksmanship / Beast Mastery / Survival share one ranged rotation; the specs differ by talents).
// WoW: Forever's own numbers where the client tables have them (Aimed Shot, Arcane Shot, Serpent Sting, Rapid Fire,
// Sniper Shot, Viper Sting) and the talent tooltips. ASSUMED = Classic 1.12 value kept until Forever's table is
// sourced: Multi-Shot (the Forever cooldown is shared with Aimed Shot), Aspect of the Hawk, ammo damage, the pet's
// attacks and Claw, Bestial Wrath's cooldown, Summon Hawk (a new Forever spell: rate and cooldown guessed), quiver haste.
// Not simulated: melee weaving (Raptor Strike, Mongoose Bite), traps, Volley (area spell), Viper Sting, Aspect of the Viper.
import { yellowAttack, setPieces } from './shared.js';
import { setupMana, gainMana, spendMana, spiritRegenPerSec } from './spells.js';

export const HUNTER = {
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

export const HUNTER_DEFAULT_BUILD = {
  lethalAttacks: 0, efficiency: 0, carefulAim: 0, rapidKilling: 0, improvedArcane: 0, loneWolf: 0, mortalShots: 0, barrage: 0, rangedSpec: 0, improvedStings: 0, sniperShot: 0, improvedTracking: 0,
  surefooted: 0, lightningReflexes: 0, unleashedFury: 0, ferocity: 0, frenzy: 0, bestialWrath: 0, focusedFire: 0, deadlyAspects: 0, summonHawk: 0, bestialDiscipline: 0,
  pet: 'cat', useCooldowns: true, usePotion: true, useGem: true, aspect: true, quiver: true, shots: 'auto',
};

const hunterParseCast = (c) => (typeof c === 'string' ? (c === 'instant' ? 0 : parseFloat(c)) : c);

export function hunterKit(build = {}, data = null) {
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
export const HUNTER_MELEE = {
  raptor: { cost: 100, cd: 6, flat: 70 }, mongoose: { cost: 65, cd: 5, flat: 57, window: 10 },   // window: Expose Prey lasts 10 s since build 1.60.1.70425 (was 5 s)
   strider: { costPct: 0.0581, cd: 8, pct: 1.0, baseMana: 1720 },
  savageStrikes: { crit: 0.02 }, surefooted: { hit: 0.01 }, predatorsEdge: { critDmg: 0.06, oh: 0.10 }, lightningReflexes: { agi: 0.02 }, exposePrey: { chance: 0.05 },
  lacerating: { frac: 0.40, ticks: 7, interval: 3 }, resourcefulness: { cost: 0.30 }, efficiency: { cost: 0.03 }, carefulAim: { intToAp: 0.2 }, lethalAttacks: { crit: 0.01 },
  norm: { dw: 2.4, twoHand: 3.3 }, manaPotion: { cd: 120, min: 1350, max: 2250 }, manaGem: { cd: 120, min: 1073, max: 1127 },
};
export const HUNTER_MELEE_DEFAULT_BUILD = {
  savageStrikes: 0, surefooted: 0, predatorsEdge: 0, lightningReflexes: 0, exposePrey: 0, lacerating: 0, lacerationStrikes: 0, resourcefulness: 0, efficiency: 0, carefulAim: 0, lethalAttacks: 0, striderKick: 0,
  unleashedFury: 0, ferocity: 0, frenzy: 0, focusedFire: 0, pet: 'cat', useCooldowns: true, usePotion: true, useGem: true,
};

export function hunterMeleeKit(build = {}, data = null) {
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
