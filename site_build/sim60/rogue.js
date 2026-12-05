// Rogue kit (Combat / Assassination / Subtlety share one single-target rotation; the specs differ by
// talents and by the builder they use). Numbers are WoW: Forever's own where we have them (glossary at
// level 60 in data/spells60.json, talent tooltips in data/talents.json); ASSUMED = Classic value kept
// until Forever's table is sourced. Poisons: Forever has no poison table yet, so the damage, proc chances
// and the spell-hit roll are Classic 1.12 values (ASSUMED); only the talent effects come from Forever
// (Improved Poisons, Vile Poisons, Malice on poisons, Mutilate vs poisoned). Not modeled: poison charges,
// Venom, Improved Kidney Shot.
import { yellowAttack, castGcd, setPieces } from './shared.js';

export const ROGUE = {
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

export const ROGUE_DEFAULT_BUILD = {
  improvedSinisterStrike: 2, improvedEviscerate: 3, precision: 3, dualWieldSpec: 2, flawlessExecution: 1, bladeFlurry: 1, hackAndSlash: 5,
  flashOfSteel: 0, bootKnife: 0, composure: 0, deathMark: 0, bloodSplatter: 0,
  weaponExpertise: 2, aggression: 3, adrenalineRush: 1, malice: 5, lethality: 2, ruthlessness: 3, relentlessStrikes: 5, venom: 0, useShank: true, improvedSliceAndDice: 3,
  sealFate: 0, vigor: 0, coldBlood: 0, mutilate: 0, hemorrhage: 0, opportunity: 0, quietus: 0, serratedBlades: 0, puncturingWounds: 0,
  improvedPoisons: 0, vilePoisons: 0, mhPoison: 'instant', ohPoison: 'deadly',   // 'instant' | 'deadly' | 'none'
  builder: 'auto', useCooldowns: true,
};

export function rogueKit(build = {}, data = null) {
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
