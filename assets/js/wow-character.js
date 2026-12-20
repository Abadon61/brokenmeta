/* "Mon personnage" (2026-12-12, wow_char.py, templates/wow_character.html). Reads a character from wow-worker (/v1/bnet/char), rebuilds it as a
   WoWSims request and measures it in the visitor's browser: its DPS, every tested item per slot, the reference build's enchants and talents, 40 points
   of each stat. Every run uses the same random seed, so two runs differ by what was changed, not by luck. Nothing measured leaves the browser except
   the goals and the DPS history, saved with the account when the visitor is signed in. */
(function () {
  'use strict';
  const mc = document.getElementById('mc');
  if (!mc) return;
  const B = window.bmBnet, root = mc.dataset.root, lang = mc.dataset.lang, fr = lang === 'fr';
  const $ = (s, e) => (e || mc).querySelector(s), $$ = (s, e) => [...(e || mc).querySelectorAll(s)];
  const door = $('#mcDoor'), view = $('#mcView'), about = $('#mcAbout'), msg = $('#mcMsg');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => '&#' + c.charCodeAt(0) + ';');
  const nf = (v, d = 0) => (Math.abs(v) < 0.5 * 10 ** -d ? 0 : v).toLocaleString(fr ? 'fr-FR' : 'en-US', { maximumFractionDigits: d });
  const pc = (v) => nf(v, 1) + (fr ? ' %' : '%'), sg = (v, d = 0) => (v > 0 ? '+' : v < 0 ? '−' : '') + nf(Math.abs(v), d);
  const ico = (i, size = 'large') => i ? 'https://wow.zamimg.com/images/wow/icons/' + size + '/' + i + '.jpg' : '';
  const wh = (k, id) => 'https://www.wowhead.com/forever/' + k + '=' + id;
  const T = fr ? {
    load: 'Lecture du personnage sur Battle.net…', slots: ['Tête', 'Cou', 'Épaules', 'Dos', 'Torse', 'Poignets', 'Mains', 'Taille', 'Jambes', 'Pieds', 'Anneau 1', 'Anneau 2', 'Bijou 1', 'Bijou 2', 'Main droite', 'Main gauche', 'À distance'],
    e: { not_found: 'Personnage introuvable. Vérifie la région et l’orthographe ; s’il existe, il doit être niveau 10 ou plus, s’être déconnecté une fois, et le partage avec les sites tiers doit être actif dans ton compte Battle.net.', bad_name: 'Écris le prénom et le nom du personnage, par exemple « Judgement Judy ».',
      no_gear: 'Blizzard ne donne pas encore l’équipement de ce personnage. Réessaie après une déconnexion du jeu.', rate_limited: 'Trop de recherches en une heure depuis ta connexion. Réessaie un peu plus tard.', network: 'Le service ne répond pas. Réessaie dans quelques minutes.',
      refused: 'Connexion annulée sur Battle.net.', expired: 'La connexion a expiré. Recommence.', other: 'Blizzard n’a pas répondu correctement. Réessaie dans quelques minutes.' },
    mine: 'Tes personnages', out: 'Se déconnecter', erase: 'Effacer mes données', erase_q: 'Effacer de BrokenMeta ta liste de personnages, tes objectifs, ton historique et tes builds enregistrés ?', none: 'Aucun personnage WoW Forever sur ce compte.', stale: 'Mettre la liste à jour', lvl: 'niveau',
    change: 'Autre personnage', again: 'Actualiser', seen: 'Vu par Blizzard', ilvl: 'niveau d’objet moyen', dps: 'DPS simulé', of: '{p} du build de référence', ref: 'référence', pot: 'potentiel avec le plan d’action', run: 'Lancer l’analyse', run_p: 'Le moteur (6 Mo) se charge une fois, puis les calculs prennent deux à quatre minutes (davantage sur un téléphone).',
    st: ['Chargement du moteur', 'Ton DPS', 'Enchantements, talents et stats', 'Objets, emplacement par emplacement', 'Mesures fines', 'Terminé'], calc: 'Calcul en cours : les gains s’affichent ici au fur et à mesure.', road: 'Ta route vers le BiS', road_p: 'Chaque gain est simulé sur ton personnage, avec toutes les étapes d’avant.', r_next: 'Prochaine étape vers le BiS', r_see: 'Voir la route complète', r_left: '{n} emplacements à changer pour atteindre le BiS', rl: ['Équipé aujourd’hui', 'En attendant', 'BiS'], rl_no: 'Ordre des pièces', rl_g: 'DPS gagné', direct: 'Directement le BiS', r_kept: 'Déjà au BiS', r_flat: 'Sans gain pour toi', r_with: 'avec l’étape {n}', r_grp: 'à équiper ensemble', r_how: 'Voir l’ordre, étape par étape, avec les explications', r_calc: 'Calcul en cours : l’ordre et les gains arrivent à la fin, et les pièces d’attente qui ne te rapportent rien disparaîtront.', road_st: 'Ta route vers le BiS, étape par étape', r_up: 'Active « {s} » ({n} pièces).', r_dn: 'Coupe « {s} » ({n} pièces).', road_wait: 'La route se calcule à la fin de l’analyse.', road_done: 'Tu portes déjà le BiS complet de cette spécialisation.', ph: [['Maintenant', 'Enchantements et talents : rien à farmer.'], ['Avant les raids', 'Donjons, quêtes, artisanat, réputation et marchands. Les pièces marquées BiS ne seront plus changées.'], ['En raid', 'Les dernières pièces, dans l’ordre où elles rapportent le plus.']], tag_b: 'BiS', tag_t: 'Intermédiaire', until: 'À garder jusqu’à {x}.', r_hu: 'Ton toucher passe de {a} à {b}.', r_hd: 'Ton toucher passe de {a} à {b} : c’est prévu, les autres pièces rapportent plus.', r_cap: 'Tes techniques ne ratent plus (8 %).', r_under: 'Tu repasses sous les 8 % : ne l’équipe qu’une fois l’étape suivante prête.', r_early: 'Pas avant les étapes précédentes : équipée aujourd’hui, elle te ferait {v} DPS.', r_tog: 'Garde-les et équipe les {n} le même jour : une par une, tu descendrais jusqu’à {v} DPS.', r_skip: 'Dans le BiS du guide, mais sans gain sur ton personnage : {x}. Garde ce que tu portes.', r_fix: '{n} réglages à faire', r_now: 'Aujourd’hui', r_end: 'Fin de la route', r_hit0: 'Il te manque {v} de toucher avant le plafond de {c}. ', r_hit1: 'La route te fait atteindre ce plafond à l’étape {n}.', r_hit2: 'La route ne remplit pas tout à fait ce plafond : sur ces pièces, les autres stats rapportent plus.', r_hit3: 'Ton toucher est au plafond de {c}. Une pièce qui t’en retire doit apporter plus ailleurs : c’est ce que la route vérifie.', r_weap: 'Ton type d’arme n’est pas celui du set final : les armes ne sont pas dans la route.', build: 'Build de référence', set1: 'Spécialisation active', setn: 'Spécialisation',
    plan: 'Plan d’action', plan_p: 'Rangé par emplacement : la meilleure pièce d’abord, les autres se déplient. Chaque gain est mesuré sur ton personnage ; les gains ne s’additionnent pas exactement.', pair: ['Anneaux', 'Bijoux'], p_more: 'Voir {n} autres pièces', p_more1: 'Voir 1 autre pièce', p_less: 'Réduire', p_none: 'Rien de mieux trouvé pour : {x}.', p_tal: 'Talents', kinds: { dungeon: 'Donjons', raid: 'Raids', craft: 'Artisanat', rep: 'Réputation', pvp: 'JcJ', quest: 'Quêtes', vendor: 'Marchands', fix: 'Enchantements et talents' },
    empty: 'Aucun gain mesurable avec ces filtres : ton équipement fait aussi bien que tout ce que nous avons testé.', aim: 'Viser', aimed: 'Visé', instead: 'à la place de {x}', ench: 'Enchantement', ench_none: 'sans enchantement', ench_now: 'au lieu de {x}', tal: 'Talents du build {x}', tal_p: '{n} points à déplacer, détail dans « Stats et talents »', buildpc: 'pièce du build de référence',
    goals: 'Objectifs', done: 'fait', noise: 'Écarts de moins de {n} DPS ignorés (marge du calcul).', slot: 'Emplacement', worn: 'Équipé', empty_slot: 'Emplacement vide', miss: 'Enchantement manquant', tested: 'Testés sur ton personnage', wait: 'Les objets de cet emplacement s’affichent dès que le calcul les atteint.', notest: 'Aucun objet à tester ici.', equal: 'Rien de mieux parmi les objets testés.',
    stats: 'Tes stats', stats_p: 'Ce que rapportent 40 points de plus de chaque stat, sur ton personnage avec les améliorations de raid habituelles.', hit: 'Toucher', cap: 'plafond {v}', left: 'Il te manque {v}, soit {p} points de toucher.', full: 'Plafond atteint : un point de toucher de plus ne rapporte presque rien.', c8: 'Passé 8 %, tes techniques ne ratent plus et le toucher n’aide plus qu’un peu, jusqu’à {v}.', ok8: 'Tes techniques ne ratent plus. Le toucher aide encore un peu, jusqu’à {v}.', d8: 'Passé 8 %, tes techniques ne ratent plus ; tes coups automatiques à deux armes profitent du toucher jusqu’à {v}.', okd: 'Tes techniques ne ratent plus. Tes coups automatiques à deux armes profitent du toucher jusqu’à {v}.', sameW: 'Seules les armes du même type (une main ou deux mains) sont comparées.', sheet: 'Fiche en jeu', sheet_p: 'Sans les améliorations de raid, telle que Blizzard la donne.',
    tals: 'Tes talents face au build {x}', same: 'Tes talents sont ceux du build.', less: 'à prendre', more: 'en trop', both: 'commun', hist: 'Progression', ahist: 'DPS simulé à chaque analyse',
    low: 'Les calculs de DPS concernent le niveau 60. D’ici là, voici ton équipement et tes talents ; le guide te donne la suite.', heal: 'Les soins et la menace ne sont pas simulés ici. Voici ton équipement, ses enchantements manquants et tes talents ; tu peux aussi choisir un build DPS de ta classe.', guide: 'Ouvrir le guide', weak: 'Emplacements à revoir en premier', weak_p: 'Classés par niveau d’objet, puisqu’il n’y a pas de simulation ici.',
    labels: { strength: 'Force', agility: 'Agilité', stamina: 'Endurance', intellect: 'Intelligence', spirit: 'Esprit', attack_power: 'Puissance d’attaque', ranged_attack_power: 'Puissance à distance', spell_power: 'Puissance des sorts', spell_healing: 'Soins', health: 'Points de vie', armor: 'Armure', defense: 'Défense' }, pts: 'points', for40: 'pour 40 points', err: 'Le calcul s’est arrêté : ', ranked: 'n° {n} sur {o} au classement DPS', nav: ['Stats et talents', 'Route vers le BiS', 'Plan d’action'], nav_l: 'Sections du profil', nav_w: 'À revoir', n_plan: '{n} améliorations trouvées', n_tal: '{n} points à déplacer'
  } : {
    load: 'Reading the character from Battle.net…', slots: ['Head', 'Neck', 'Shoulders', 'Back', 'Chest', 'Wrists', 'Hands', 'Waist', 'Legs', 'Feet', 'Ring 1', 'Ring 2', 'Trinket 1', 'Trinket 2', 'Main hand', 'Off hand', 'Ranged'],
    e: { not_found: 'Character not found. Check the region and the spelling; if it exists, it must be level 10 or more, have logged out once, and sharing with third-party sites must be on in your Battle.net account.', bad_name: 'Type the character’s first and last name, for example “Judgement Judy”.',
      no_gear: 'Blizzard does not give this character’s gear yet. Try again after logging out of the game.', rate_limited: 'Too many lookups in an hour from your connection. Try again a little later.', network: 'The service is not answering. Try again in a few minutes.',
      refused: 'Login cancelled on Battle.net.', expired: 'The login expired. Start again.', other: 'Blizzard did not answer correctly. Try again in a few minutes.' },
    mine: 'Your characters', out: 'Log out', erase: 'Erase my data', erase_q: 'Erase your character list, goals, history and saved builds from BrokenMeta?', none: 'No WoW Forever character on this account.', stale: 'Update the list', lvl: 'level',
    change: 'Another character', again: 'Refresh', seen: 'Seen by Blizzard', ilvl: 'average item level', dps: 'Simulated DPS', of: '{p} of the reference build', ref: 'reference', pot: 'potential with the action plan', run: 'Run the analysis', run_p: 'The engine (6 MB) loads once, then the maths take two to four minutes (longer on a phone).',
    st: ['Loading the engine', 'Your DPS', 'Enchants, talents and stats', 'Items, slot by slot', 'Fine measures', 'Done'], calc: 'Calculating: the gains show up here as they come.', road: 'Your road to BiS', road_p: 'Each gain is simulated on your character, with every step before it.', r_next: 'Next step to the BiS', r_see: 'See the full road', r_left: '{n} slots to change to reach the BiS', rl: ['Worn today', 'Until then', 'BiS'], rl_no: 'Order of the pieces', rl_g: 'DPS gained', direct: 'Straight to the BiS', r_kept: 'Already BiS', r_flat: 'No gain for you', r_with: 'with step {n}', r_grp: 'equip together', r_how: 'See the order, step by step, with the reasons', r_calc: 'Working it out: the order and the gains come at the end, and stepping stones that bring you nothing will go away.', road_st: 'Your road to BiS, step by step', r_up: 'Turns on “{s}” ({n} pieces).', r_dn: 'Turns off “{s}” ({n} pieces).', road_wait: 'The road is worked out at the end of the analysis.', road_done: 'You already wear the full BiS of this spec.', ph: [['Now', 'Enchants and talents: nothing to farm.'], ['Before raids', 'Dungeons, quests, crafting, reputation and vendors. Pieces marked BiS will not be changed again.'], ['In raids', 'The last pieces, in the order they bring the most.']], tag_b: 'BiS', tag_t: 'Stepping stone', until: 'Keep it until {x}.', r_hu: 'Your hit goes from {a} to {b}.', r_hd: 'Your hit goes from {a} to {b}: that is expected, the other pieces bring more.', r_cap: 'Your abilities stop missing (8%).', r_under: 'You fall back under 8%: only equip it once the next step is ready.', r_early: 'Not before the steps above: equipped today, it would do {v} DPS.', r_tog: 'Keep them and equip all {n} the same day: one by one, you would go as low as {v} DPS.', r_skip: 'In the guide’s BiS, but no gain on your character: {x}. Keep what you wear.', r_fix: '{n} things to fix', r_now: 'Today', r_end: 'End of the road', r_hit0: 'You are {v} hit short of the {c} cap. ', r_hit1: 'The road reaches that cap at step {n}.', r_hit2: 'The road does not quite fill that cap: on these pieces, other stats bring more.', r_hit3: 'Your hit is at the {c} cap. A piece that takes some away has to bring more elsewhere: that is what the road checks.', r_weap: 'Your weapon type is not the one of the final set: weapons are left out of the road.', build: 'Reference build', set1: 'Active spec', setn: 'Spec',
    plan: 'Action plan', plan_p: 'Sorted by slot: the best piece first, the others unfold. Each gain is measured on your character; the gains do not add up exactly.', pair: ['Rings', 'Trinkets'], p_more: 'See {n} other pieces', p_more1: 'See 1 other piece', p_less: 'Show less', p_none: 'Nothing better found for: {x}.', p_tal: 'Talents', kinds: { dungeon: 'Dungeons', raid: 'Raids', craft: 'Crafted', rep: 'Reputation', pvp: 'PvP', quest: 'Quests', vendor: 'Vendors', fix: 'Enchants and talents' },
    empty: 'No measurable gain with these filters: your gear does as well as everything we tested.', aim: 'Aim for it', aimed: 'Aimed', instead: 'instead of {x}', ench: 'Enchant', ench_none: 'no enchant', ench_now: 'instead of {x}', tal: 'Talents of the {x} build', tal_p: '{n} points to move, details in “Stats and talents”', buildpc: 'piece of the reference build',
    goals: 'Goals', done: 'done', noise: 'Gaps under {n} DPS are ignored (margin of the maths).', slot: 'Slot', worn: 'Worn', empty_slot: 'Empty slot', miss: 'Missing enchant', tested: 'Tested on your character', wait: 'The items of this slot show up as soon as the maths reach them.', notest: 'No item to test here.', equal: 'Nothing better among the tested items.',
    stats: 'Your stats', stats_p: 'What 40 more points of each stat bring, on your character with the usual raid buffs.', hit: 'Hit', cap: 'cap {v}', left: 'You are {v} short, {p} hit rating.', full: 'Cap reached: one more point of hit brings almost nothing.', c8: 'Past 8%, your abilities stop missing and hit only helps a little, up to {v}.', ok8: 'Your abilities no longer miss. Hit still helps a little, up to {v}.', d8: 'Past 8%, your abilities stop missing; your dual-wield auto attacks use hit up to {v}.', okd: 'Your abilities no longer miss. Your dual-wield auto attacks use hit up to {v}.', sameW: 'Only weapons of the same kind (one-handed or two-handed) are compared.', sheet: 'In-game sheet', sheet_p: 'Without raid buffs, as Blizzard gives it.',
    tals: 'Your talents against the {x} build', same: 'Your talents are those of the build.', less: 'to take', more: 'extra', both: 'shared', hist: 'Progress', ahist: 'Simulated DPS at each analysis',
    low: 'The DPS maths cover level 60. Until then, here are your gear and talents; the guide gives you what comes next.', heal: 'Healing and threat are not simulated here. Here are your gear, its missing enchants and your talents; you can also pick a DPS build of your class.', guide: 'Open the guide', weak: 'Slots to look at first', weak_p: 'By item level, as there is no simulation here.',
    labels: { strength: 'Strength', agility: 'Agility', stamina: 'Stamina', intellect: 'Intellect', spirit: 'Spirit', attack_power: 'Attack power', ranged_attack_power: 'Ranged attack power', spell_power: 'Spell power', spell_healing: 'Healing', health: 'Health', armor: 'Armor', defense: 'Defense' }, pts: 'points', for40: 'for 40 points', err: 'The maths stopped: ', ranked: 'no. {n} of {o} in the DPS ranking', nav: ['Stats and talents', 'Road to BiS', 'Action plan'], nav_l: 'Profile sections', nav_w: 'To review', n_plan: '{n} upgrades found', n_tal: '{n} points to move'
  };
  const { CLS, RACE, PROF, TYPE, BLANK, Engine, join } = window.bmSim;
  Object.assign(window.bmSim.cfg, { base: root + 'assets/wowsims/', v: mc.dataset.engine, worker: mc.dataset.worker });
  const ENCHANTABLE = [3, 4, 5, 6, 9, 14], LEFT = [0, 1, 2, 3, 4, 5], RIGHT = [6, 7, 8, 9, 10, 11], LOW = [14, 15, 16, 12, 13];
  const SEED = '101', N1 = 200, N2 = 1200;

  /* ---------- goals and history: this browser, and the account when signed in ---------- */
  const Store = {
    d: (() => { try { const d = JSON.parse(localStorage.getItem('bm-char')) || {}; delete d.builds; return d; } catch (e) { return {}; } })(), t: 0,
    of(k) { const a = this.d[k] = this.d[k] || {}; a.goals = a.goals || {}; a.hist = a.hist || []; return a; },
    save() { try { localStorage.setItem('bm-char', JSON.stringify(this.d)); } catch (e) {} if (B && B.token()) { clearTimeout(this.t); this.t = setTimeout(() => this.push().catch(() => {}), 1200); } },
    // the same state holds the builds saved in Builder Craft (wow-sim-bench.js): read them again just before writing, so that they are never lost
    async push() { const r = await B.call('/me'); if (!r.ok) return; const s = (await r.json()).state; await B.call('/me', { method: 'PUT', body: JSON.stringify({ state: Object.assign({}, this.d, s && s.builds ? { builds: s.builds } : {}) }) }); },
    merge(s) { for (const k in s || {}) { if (k === 'builds') continue; const a = this.of(k), b = s[k]; a.goals = Object.assign({}, b.goals, a.goals); const h = new Map([...(b.hist || []), ...a.hist].map((x) => [x[0], x])); a.hist = [...h.values()].sort((x, y) => x[0] - y[0]).slice(-60); } }
  };

  let ITEMS = null, S = null, run = 0;          // S: the character on screen
  const jget = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(u); return r.json(); });
  const say = (t, bad) => { msg.textContent = t || ''; msg.classList.toggle('is-bad', !!bad); };

  /* ---------- reading a character ---------- */
  async function open(region, slug, push) {
    const my = ++run;
    say(T.load);
    let c;
    try {
      const r = await fetch(B.api + '/char?' + new URLSearchParams({ region, slug, lang }));
      c = await r.json();
      if (!r.ok) throw c.error;
    } catch (e) { if (my === run) { show(false); say(T.e[e] || (typeof e === 'string' ? T.e.other : T.e.network), true); } return; }
    const cls = CLS[c.cls];
    const [data, items] = await Promise.all([jget(root + 'assets/data/wow-char/' + cls + '.' + lang + '.json?v=' + mc.dataset.v), ITEMS || jget(root + 'assets/data/wow-char/items.json?v=' + mc.dataset.v)]);
    if (my !== run) return;
    ITEMS = items; say('');
    S = { c, data, key: region + ':' + c.slug, gi: Math.max(0, c.groups.findIndex((g) => g.active)), build: null, sel: 14, filter: new Set(), more: new Set(), tab: 'me', res: null };
    // a faction only sees what it can get, and its own vendors
    window.bmSim.sideOnly(data, c.faction === 'HORDE' ? 2 : 1, 12);
    S.gear = window.bmSim.readGear(c.items, ITEMS);
    if (push) history.pushState(null, '', '?' + new URLSearchParams({ region, c: c.slug }));
    pick();
    show(true); paint();
    if (S.build && !matchMedia('(pointer: coarse)').matches) analyse();
  }
  const show = (on) => { door.hidden = on; about.hidden = on; view.hidden = !on; if (on) scrollTo({ top: 0, behavior: 'instant' }); };

  // the character's talents as ranks per tree, its main tree, and the closest reference build
  function pick(id) {
    S.tal = window.bmSim.ranks(S.data.trees, S.c.groups[S.gi]);
    S.pts = S.tal.map((t) => t.reduce((a, b) => a + b, 0));
    S.tree = S.pts.indexOf(Math.max(...S.pts));
    const role = S.data.trees[S.tree].role, two = isTwo();
    for (const b of S.data.builds) { b.ranks = b.ranks || window.bmSim.split(S.data.trees, b.talents); b.gap = window.bmSim.apart(b.ranks, S.tal); }
    S.build = S.c.level < 60 ? null : id ? S.data.builds.find((b) => b.id === id) : role !== 'dps' ? null : [...S.data.builds].sort((a, b) => (a.gap + (a.two !== two ? 12 : 0)) - (b.gap + (b.two !== two ? 12 : 0)))[0];
    S.res = null; S.filter = new Set();
  }
  const enchOf = (id, i) => S.data.ench[id + ':' + TYPE[i]];
  const isTwo = () => { const w = S.gear[14]; return !!w && !!(w.fl & 1); };

  /* ---------- the request: the reference build's fight, buffs, consumables and rotation, with the visitor's gear, talents, race and professions ---------- */
  function request(ch, n) {
    ch = ch || {};
    const q = JSON.parse(JSON.stringify(S.build.req)), p = q.raid.parties[0].players[0], profs = S.c.profs.map((x) => PROF[x.id]).filter(Boolean);
    if (!ch.ref) {
      p.race = 'Race' + (RACE[S.c.race.id] || 'Human');
      p.equipment = { items: S.gear.map((g, i) => {
        const o = {}, it = ch.items && ch.items[i];
        if (it === null) return o;
        if (it) o.id = it; else if (g && g.known) { o.id = g.id; if (g.sfx) o.randomSuffix = g.sfx; } else return o;
        const e = ch.ench && ch.ench[i] != null ? ch.ench[i] : g && g.ench && enchOf(g.ench.id, i) ? g.ench.id : 0;
        if (e) o.enchant = e;
        return o;
      }) };
      p.talentsString = ch.tal || join(S.tal);
      p.profession1 = profs[0] || 'ProfessionUnknown'; p.profession2 = profs[1] || 'ProfessionUnknown';
      p.enableItemSwap = false; delete p.itemSwap;
      if (!profs.includes('Engineering') && p.consumables) delete p.consumables.explosiveId;
    }
    if (ch.stat) { p.bonusStats = p.bonusStats || { apiVersion: 4 }; p.bonusStats.stats = (p.bonusStats.stats || Array(40).fill(0)).slice(); for (const i of ch.stat) p.bonusStats.stats[i] += 40; }
    q.simOptions = { iterations: n, randomSeed: SEED };
    return q;
  }

  async function analyse() {
    const my = ++run, alive = () => my === run, s = S, b = S.build, spec = S.data.specs[b.spec], two = isTwo();
    S.res = { step: 0, p: 0, item: {}, ench: {}, stat: {}, talent: null, base: null, ref: null, pot: null, thr: 2 };
    const R = S.res;
    paintRun();
    try {
      await Engine.start();
      if (!alive()) return;
      const refEq = b.req.raid.parties[0].players[0].equipment.items, jobs = [], J = (k, ch, n, o) => Object.assign({ k, n, req: request(ch, n) }, o);
      R.step = 1; paintRun();
      const st = await Engine.one(Engine.pool[0], { stats: true, req: (({ raid, encounter }) => ({ raid, encounter }))(request(null, 1)) });
      const pl = st.raidStats && st.raidStats.parties[0].players[0];
      R.sheet = pl ? pl.finalStats : null; R.sets = pl && pl.sets || [];
      // coarse pass on every item, fine pass on everything that decides the plan
      jobs.push(J('base', null, N2, { must: 1 }), J('base1', null, N1, { must: 1 }), J('ref', { ref: 1 }, N2));
      for (const x of spec.stats) jobs.push(J('stat', { stat: x[2] }, N2, { id: x[0] }));
      if (b.gap) jobs.push(J('talent', { tal: b.talents }, N2));
      refEq.forEach((r, i) => { const g = S.gear[i]; if (!r.enchant || !g || !enchOf(r.enchant, i) || (g.ench && g.ench.id === r.enchant)) return; if (i >= 14 && (two !== b.two || i === 15 && (g.fl & 12))) return; jobs.push(J('ench', { ench: { [i]: r.enchant } }, N2, { i, id: r.enchant })); });
      const items = [], worn = S.gear.map((g) => g && g.id);
      for (const [k, rows] of Object.entries(spec.bis)) for (const row of rows) {
        const f = (ITEMS.i[row[0]] || [0, 0, 0])[2];
        for (const i of +k === 10 ? [10, 11] : +k === 12 ? [12, 13] : [+k]) {
          if (worn[i] === row[0] || (i >= 10 && i <= 13 && worn.includes(row[0])) || (i >= 14 && f & 2 && worn.includes(row[0]))) continue;
          if (i === 14 && !!(f & 1) !== two || i === 15 && two) continue;
          items.push(J('item', { items: { [i]: row[0] } }, N1, { i, row }));
        }
      }
      let done = 0, total = [...jobs, ...items].reduce((a, j) => a + j.n, 0) * 1.5;
      const each = (j) => {
        done += j.n; R.p = Math.min(0.99, done / total);
        if (j.k === 'base') { R.base = j.dps; R.thr = Math.max(1.5, 1.6 * j.sd / Math.sqrt(N2)); R.late.forEach((f) => f()); R.late = null; }
        else if (j.k === 'base1') R.base1 = j.dps; else if (j.k === 'ref') R.ref = j.dps;
        else if (j.dps != null) { const set = () => { const g = j.dps - (j.n === N1 ? R.base1 : R.base); if (j.k === 'item') (R.item[j.i] = R.item[j.i] || {})[j.row[0]] = { row: j.row, g, fine: j.n === N2 }; else if (j.k === 'ench') R.ench[j.i] = { id: j.id, g }; else if (j.k === 'stat') R.stat[j.id] = g; else if (j.k === 'talent') R.talent = { g }; }; R.late ? R.late.push(set) : set(); }
        paintRun();
      };
      R.late = []; R.step = 2;
      await Engine.all(jobs, alive, each);
      if (!alive()) return;
      R.step = 3; paintPlan();
      await Engine.all(items, alive, each);
      if (!alive()) return;
      // fine pass: the two best of each slot, and the best of each source (the plan can be filtered)
      R.step = 4;
      const fine = [];
      for (const [i, m] of Object.entries(R.item)) {
        const l = Object.values(m).filter((x) => x.g > 0).sort((a, c) => c.g - a.g), seen = new Set();
        l.forEach((x, n) => { if (n < 2 || (!seen.has(x.row[6]) && x.g > R.thr)) fine.push(J('item', { items: { [i]: x.row[0] } }, N2, { i: +i, row: x.row })); seen.add(x.row[6]); });
      }
      total = done + fine.length * N2 + N2; await Engine.all(fine, alive, each);
      if (!alive()) return;
      // everything together
      const best = plan(new Set()), ch = { items: {}, ench: {} };
      for (const x of best) { if (x.k === 'item') ch.items[x.i] = x.id; else if (x.k === 'ench') ch.ench[x.i] = x.id; else ch.tal = b.talents; }
      if (best.length) { const j = J('pot', ch, N2); await Engine.all([j], alive, () => {}); if (!alive()) return; if (j.dps > R.base) R.pot = j.dps; }
      R.road = await makeRoad(alive, (n) => { R.sub = T.road_st; done = total; total += n * N2; R.p = Math.min(0.99, done / total); paintRun(); }, each);
      if (!alive()) return;
      R.step = 5; R.p = 1;
      const a = Store.of(s.key), t = s.c.seen || Date.now(), last = a.hist[a.hist.length - 1];
      if (last && last[0] === t && last[2] === b.id) last[1] = Math.round(R.base); else a.hist.push([t, Math.round(R.base), b.id]);
      a.hist = a.hist.slice(-60); Store.save();
      paint();
    } catch (e) { if (alive()) { console.error(e); R.err = e.message; paintRun(); } }
  }

  /* ---------- the road: today's gear -> fixes -> pieces without raiding -> raid pieces of the final set. Every step is a fight with all the steps before it. ---------- */
  const hitNow = (st) => { const p = st.pseudoStats, sc = S.data.specs[S.build.spec].school; return p[sc === 'spell' ? 13 : sc === 'ranged' ? 24 : 12]; };
  // the final set of the spec seen from this character: its faction's twins, rings and trinkets already worn left where they are
  function goal() {
    const sp = S.build && S.data.specs[S.build.spec], rd = sp && sp.road; if (!rd) return null;
    const rows = {};
    for (const l of Object.values(sp.bis)) for (const r of l) rows[r[0]] = r;
    const mine = (id) => id && !rows[id] && rd.twin[id] && rows[rd.twin[id]] ? rd.twin[id] : id;
    const F = rd.f.map(mine), weap = isTwo() === !F[15], worn = S.gear.map((g) => g && g.id);
    for (const [a, b] of [[10, 11], [12, 13]]) if ((worn[a] && worn[a] === F[b]) || (worn[b] && worn[b] === F[a])) [F[a], F[b]] = [F[b], F[a]];
    return { rd, rows, mine, F, weap, worn };
  }
  // one lane per slot: { i, t: stepping stone, f: final piece, on: the final piece is worn }
  function lanes(r) {
    const go = goal(), out = [];
    for (let i = 0; i < 17; i++) {
      const id = go.F[i], row = id && go.rows[id]; if (!id || (i >= 14 && i < 16 && !go.weap)) continue;
      if (go.worn[i] === id) { out.push({ i, on: 1 }); continue; }
      if (!row) continue;
      let t = null, fs = null, ts = null;
      if (r) r.steps.forEach((g, n) => g.l.forEach((s) => { if (s.i !== i) return; if (s.id === id) fs = { g, n }; else { t = s.row; ts = { g, n }; } }));
      else if (row[6] === 'raid') { const x = go.rows[go.mine(go.rd.t[i])]; if (x && x[0] !== id && x[6] !== 'raid' && !go.worn.includes(x[0]) && !go.F.includes(x[0])) t = x; }
      out.push({ i, f: row, fs, t, ts });
    }
    return out;
  }
  async function makeRoad(alive, more, each) {
    const R = S.res, go = goal(); if (!go) return null;
    const { rd, rows, mine, F, weap, worn } = go;
    const g0 = (i, id) => { const x = (R.item[i] || {})[id]; return x ? x.g : null; };
    const out = { weap, steps: [], early: 0 }, fix = plan(new Set(['fix']));
    let ch = { items: {}, ench: {} };
    for (const x of fix) { if (x.k === 'ench') ch.ench[x.i] = x.id; else ch.tal = S.build.talents; }
    const copy = () => ({ items: Object.assign({}, ch.items), ench: Object.assign({}, ch.ench), tal: ch.tal });
    const raid = [], pre = [];
    for (let i = 0; i < 17; i++) {
      if (!F[i] || worn[i] === F[i] || (i >= 14 && i < 16 && !weap) || !rows[F[i]]) continue;
      if (rows[F[i]][6] !== 'raid') { pre.push({ i, id: F[i], bis: 1, g: g0(i, F[i]) }); continue; }
      raid.push({ i, id: F[i], bis: 1, g: g0(i, F[i]) });
      const t = rows[mine(rd.t[i])];          // the best no-raid set of the guide holds the slot until then
      if (t && t[0] !== F[i] && t[6] !== 'raid' && !worn.includes(t[0]) && !F.includes(t[0]) && !pre.some((x) => x.id === t[0])) pre.push({ i, id: t[0], bis: 0, g: g0(i, t[0]), until: F[i] });
    }
    const at0 = (i) => { const n = (rd.order0 || []).indexOf(i); return n < 0 ? 99 : n; };
    pre.sort((a, b) => ((b.g || 0) > 0) - ((a.g || 0) > 0) || ((a.g || 0) > 0 ? b.g - a.g : at0(a.i) - at0(b.i)));
    const pos = (i) => { const n = rd.order.indexOf(i); return n < 0 ? 99 : n; };
    raid.sort((a, b) => pos(a.i) - pos(b.i));
    const seen = new Map();
    const measure = async (list) => {
      const js = [];                               // a prefix already fought is not fought again
      list.forEach((s) => { ch.items[s.i] = s.id; const key = JSON.stringify(ch); if (!seen.has(key)) { const j = { k: 'road', n: N2, req: request(copy(), N2) }; seen.set(key, j); js.push(j); } s.j = seen.get(key); });
      more(js.length);
      await Engine.all(js, alive, each); if (!alive()) return;
      await Promise.all(js.map(async (j, n) => { try { const st = await Engine.one(Engine.pool[n % Engine.pool.length], { stats: true, req: { raid: j.req.raid, encounter: j.req.encounter } }); const pl = st.raidStats.parties[0].players[0]; j.hit = hitNow(pl.finalStats); j.sets = pl.sets || []; } catch (e) { j.hit = null; } }));
      for (const s of list) { s.dps = s.j.dps; s.hit = s.j.hit; s.sets = s.j.sets; }
    };
    const start = { fix, dps: R.base, hit: R.sheet ? hitNow(R.sheet) : null, sets: R.sets };
    out.hit0 = start.hit;
    if (fix.length) { more(1); const j = { k: 'road', n: N2, req: request(copy(), N2) }; await Engine.all([j], alive, each); start.dps = j.dps; }
    if (!alive()) return null;
    // pieces that lose DPS on their own go with the ones that pay them back: one step, worn the same day
    const bundle = (list, from) => {
      const out = []; let l = [], acc = 0, low = 0, h0 = from.hit, d0 = from.dps, s0 = from.sets;
      for (const s of list) { l.push(s); acc = s.dps - d0; if (acc >= -R.thr) { out.push({ l, d: acc, low, h0, s0, dps: s.dps, hit: s.hit, sets: s.sets }); l = []; low = 0; h0 = s.hit; d0 = s.dps; s0 = s.sets; } else low = Math.min(low, acc); }
      return { out, left: l };
    };
    let base = {};
    const undo = (list) => { for (const s of list) if (s.i in base) ch.items[s.i] = base[s.i]; else delete ch.items[s.i]; };
    const settle = async (list) => {              // measured in order, then without what does not pay
      let l = list, last = [];
      for (let k = 0; k < 4; k++) {
        await measure(l); if (!alive()) return null;
        const x = bundle(l, from), drop = [...x.left, ...x.out.filter((g) => g.l.length === 1 && !g.l[0].bis && g.d < R.thr).map((g) => g.l[0])];
        if (!drop.length) return { steps: x.out, last };
        last.push(...x.left); undo(l); l = l.filter((s) => !drop.includes(s));
      }
      await measure(l); return { steps: bundle(l, from).out, last };
    };
    let from = start;
    const A = await settle(pre); if (!A) return null;
    from = A.steps.length ? A.steps[A.steps.length - 1] : start;
    base = Object.assign({}, ch.items);           // the raid half starts from what the first one put on
    const C = await settle([...raid, ...A.last.filter((s) => s.bis)]); if (!C) return null;
    for (const [ph, l] of [[1, A.steps], [2, C.steps]]) for (const g of l) { g.ph = ph; for (const s of g.l) s.row = rows[s.id]; out.steps.push(g); }
    out.skip = C.last.map((s) => rows[s.id][1]);
    const prev = out.steps[out.steps.length - 1] || start;
    out.fix = fix; out.fixDps = start.dps; out.end = prev.dps; out.hit1 = prev.hit; out.rows = rows; out.F = F;
    return out;
  }

  // the rows of the plan: one item per slot (two rings or trinkets never the same), enchants, talents
  function plan(filter) {
    const R = S.res; if (!R || R.base == null) return [];
    const ok = (k) => !filter.size || filter.has(k), out = [], top = {};
    for (const [i, m] of Object.entries(R.item)) top[i] = Object.values(m).filter((x) => x.g >= R.thr && ok(x.row[6] || 'dungeon')).map((x) => ({ k: 'item', i: +i, id: x.row[0], g: x.g, row: x.row })).sort((a, b) => b.g - a.g);
    for (const [a, b] of [[10, 11], [12, 13]]) {
      const x = top[a] || [], y = top[b] || []; let win = null;
      for (const p of [null, ...x]) for (const q of [null, ...y]) if (!(p && q && p.id === q.id)) { const v = (p ? p.g : 0) + (q ? q.g : 0); if (!win || v > win[0]) win = [v, p, q]; }
      delete top[a]; delete top[b]; if (win) out.push(...win.slice(1).filter(Boolean));
    }
    for (const l of Object.values(top)) if (l[0]) out.push(l[0]);
    if (ok('fix')) { for (const [i, e] of Object.entries(R.ench)) if (e.g >= R.thr) out.push({ k: 'ench', i: +i, id: e.id, g: e.g }); if (R.talent && R.talent.g >= R.thr) out.push({ k: 'tal', g: R.talent.g }); }
    return out.sort((a, b) => b.g - a.g);
  }

  /* ---------- drawing ---------- */
  const buildName = () => S.build.name + (S.build.preset && S.build.preset !== 'Default' ? ' · ' + S.build.preset : '');
  const noEnch = (i) => { const g = S.gear[i]; if (!g || g.ench || S.c.level < 60) return false; return S.build ? !!(S.build.req.raid.parties[0].players[0].equipment.items[i] || {}).enchant && !(i === 15 && g.fl & 8) : ENCHANTABLE.includes(i); };

  function socket(i) {
    const g = S.gear[i], name = T.slots[i];
    return '<button type="button" class="mc-s q' + (g ? g.qn : 0) + (g ? '' : ' is-empty') + '" data-i="' + i + '" aria-label="' + esc(name + ' : ' + (g ? g.name : T.empty_slot)) + '"><span class="mc-si">' + (g && g.icon ? '<img src="' + ico(g.icon) + '" alt="" width="46" height="46">' : '') + '</span>'
      + '<span class="mc-sn"><small>' + name + '</small><b>' + esc(g ? g.name : '—') + '</b><em></em></span></button>';
  }

  function paint() {
    const c = S.c, d = S.data, lv = S.gear.filter((g) => g && g.lv), avg = lv.length ? lv.reduce((a, g) => a + g.lv, 0) / lv.length : 0, tree = d.trees[S.tree], spec = S.build && d.specs[S.build.spec];
    const builds = c.level >= 60 ? '<label class="mc-sel"><span>' + T.build + '</span><select id="mcBuild">' + (S.build ? '' : '<option value="">—</option>') + d.builds.map((b) => '<option value="' + b.id + '"' + (S.build === b ? ' selected' : '') + '>' + esc(b.name + (b.preset && b.preset !== 'Default' ? ' · ' + b.preset : '')) + '</option>').join('') + '</select></label>' : '';
    const groups = c.groups.length > 1 ? '<div class="mc-grp" role="group">' + c.groups.map((g, i) => '<button type="button" data-g="' + i + '" aria-pressed="' + (i === S.gi) + '">' + (g.active ? T.set1 : T.setn + ' ' + (i + 1)) + '</button>').join('') + '</div>' : '';
    view.style.setProperty('--cc', d.color);
    const panel = (k, h) => '<div class="mc-p" role="tabpanel" id="mcP_' + k + '" data-p="' + k + '" aria-labelledby="mcT_' + k + '" hidden>' + h + '</div>';
    view.innerHTML = '<header class="mc-head"><div><p class="mc-id">' + esc([c.race.name, d.name, tree.name].join(' · ')) + '</p><h1>' + esc(c.name + ' ' + c.surname) + '</h1>'
      + '<p class="mc-meta"><span>' + T.lvl + ' ' + c.level + '</span>' + (c.guild ? '<span>&lt;' + esc(c.guild) + '&gt;</span>' : '') + '<span>' + T.ilvl + ' ' + nf(avg, 1) + '</span>' + (c.seen ? '<span>' + T.seen + ' ' + new Date(c.seen).toLocaleString(fr ? 'fr-FR' : 'en-GB', { dateStyle: 'medium', timeStyle: 'short' }) + '</span>' : '') + '</p></div>'
      + '<div class="mc-acts">' + groups + builds + '<button type="button" class="mc-btn is-sm" id="mcAgain">' + T.again + '</button><button type="button" class="mc-btn is-sm" id="mcChange">' + T.change + '</button></div></header>'
      + '<section class="mc-bay" id="mcBay"><div class="mc-run" id="mcRun"></div><div class="mc-col is-l">' + LEFT.map(socket).join('') + '</div>'
      + '<div class="mc-body"><svg class="mc-ring" viewBox="0 0 400 400" aria-hidden="true"><g class="r1"><circle cx="200" cy="200" r="190" pathLength="72" stroke-dasharray=".7 .3"/></g><circle class="rv" id="mcArc" cx="200" cy="200" r="172" pathLength="100" stroke-dasharray="0 100"/><circle class="r3" cx="200" cy="200" r="172"/></svg>'
      + (c.media.full ? '<img class="mc-full" src="' + esc(c.media.full) + '" alt="' + esc(c.name + ' ' + c.surname) + '">' : c.media.avatar ? '<img class="mc-av" src="' + esc(c.media.avatar) + '" alt="">' : '') + '</div>'
      + '<div class="mc-col is-r">' + RIGHT.map(socket).join('') + '</div><div class="mc-low">' + LOW.map(socket).join('') + '</div><svg class="mc-wires" aria-hidden="true"></svg></section>'
      + '<div class="mc-nav"><div class="mc-nl" role="tablist" aria-label="' + T.nav_l + '">' + TABS.map((k, i) => '<button type="button" role="tab" id="mcT_' + k + '" data-tab="' + k + '" aria-controls="mcP_' + k + '">' + (k === 'plan' && !S.build ? T.nav_w : T.nav[i]) + '<b class="nums"></b></button>').join('') + '</div><p class="mc-nid" aria-hidden="true"><img src="' + ico('classicon_' + d.cls, 'medium') + '" alt="" width="26" height="26"><span>' + esc(c.name + ' ' + c.surname) + '</span><b class="nums"></b></p><i class="mc-np"></i></div>'
      + panel('me', '<section class="mc-stats" id="mcStats"></section><section class="mc-tal" id="mcTal"></section><section class="mc-hist" id="mcHist"></section>')
      + panel('road', '<section class="mc-road" id="mcRoad"></section>') + panel('plan', '<div class="mc-two"><section class="mc-plan" id="mcPlan"></section><aside class="mc-slot" id="mcSlot"></aside></div>');
    $('.mc-full') && $('.mc-full').addEventListener('error', (e) => e.target.remove());
    if (S.sel == null || !S.gear[S.sel]) S.sel = 0;
    paintTalents(); paintStats(); paintHist(); paintRun(); wires(); paintNav(); stick();
  }

  let tick = 0;
  function paintRun() { if (tick) return; tick = requestAnimationFrame(() => { tick = 0; if (!S || view.hidden) return; paintTop(); paintSockets(); paintPlan(); paintRoad(); paintSlot(); if (!S.res || S.res.step === 5 || S.res.step === 2) paintStats(); paintNav(); }); }

  // the next piece to get, at the very top: the road itself is one click away
  function next(R) {
    if (!goal() || (R.step === 5 && !R.road)) return '';
    const g = R.road && R.road.steps[0], n = g ? 0 : lanes(R.road).filter((x) => !x.on).length; if (!g && !n) return '';
    return '<p class="mw-n">' + (g ? '<span>' + T.r_next + '</span>' + g.l.map((s) => '<img src="' + ico((ITEMS.i[s.id] || [''])[0] || BLANK[s.i]) + '" alt="" width="34" height="34"><b class="q' + s.row[2] + '">' + esc(s.row[1]) + '</b>').join('') + '<em class="nums">' + sg(g.d) + ' DPS</em>' : '<span>' + T.r_left.replace('{n}', n) + '</span>') + '<a href="#mcRoad">' + T.r_see + '</a></p>';
  }

  function paintTop() {
    const el = $('#mcRun'), R = S.res;
    if (!S.build) { const t = S.data.trees[S.tree]; el.innerHTML = '<p class="mc-note">' + (S.c.level < 60 ? T.low : T.heal) + ' <a href="' + root + t.guide + '">' + T.guide + '</a></p>'; return; }
    if (!R) { el.innerHTML = '<button type="button" class="mc-btn is-main" id="mcGo">' + T.run + '</button><p class="mc-fine">' + T.run_p + '</p>'; return; }
    const spec = S.data.specs[S.build.spec], share = R.base && R.ref ? R.base / R.ref : 0, max = Math.max(R.ref || 0, R.pot || 0, R.base || 0) || 1, N = 48, on = Math.round(N * (R.base || 0) / max), po = Math.round(N * (R.pot || 0) / max), rf = Math.round(N * (R.ref || 0) / max);
    el.innerHTML = '<div class="mc-dps"><b class="nums">' + (R.base ? nf(R.base) : '…') + '</b><span>' + T.dps + (share ? '<br>' + T.of.replace('{p}', pc(100 * share)) : '') + '</span></div>'
      + '<div class="mc-bar"><div class="mc-cells" aria-hidden="true">' + Array.from({ length: N }, (_, i) => '<i class="' + (i < on ? 'a' : i < po ? 'b' : '') + (R.ref && i === Math.min(N - 1, rf - 1) ? ' r' : '') + '"></i>').join('') + '</div><p>' + (R.ref ? '<span><i class="k r"></i>' + T.ref + ' ' + nf(R.ref) + '</span>' : '') + (R.pot ? '<span><i class="k b"></i>' + T.pot + ' ' + nf(R.pot) + '</span>' : '') + (spec.rank ? '<span>' + esc(buildName()) + ', ' + T.ranked.replace('{n}', spec.rank).replace('{o}', spec.of) + '</span>' : '') + '</p></div>'
      + next(R)
      + (R.err ? '<p class="mc-msg is-bad">' + T.err + esc(R.err) + '</p>' : R.step < 5 ? '<p class="mc-prog" role="status"><i style="transform:scaleX(' + R.p.toFixed(3) + ')"></i><span>' + (R.sub || T.st[R.step]) + '</span><b class="nums">' + Math.round(R.p * 100) + (fr ? ' %' : '%') + '</b></p>' : '');
    if (el.offsetHeight !== S.runH) { S.runH = el.offsetHeight; wires(); }       // the sockets moved: draw their wires again
    const arc = $('#mcArc'); if (arc) arc.style.strokeDasharray = (100 * Math.min(1, share)).toFixed(1) + ' 100';
  }

  function paintSockets() {
    const best = new Map(plan(new Set()).filter((x) => x.k === 'item').map((x) => [x.i, x]));      // same figures as the plan (one ring is never counted in both slots)
    $$('.mc-s').forEach((b) => {
      const i = +b.dataset.i, e = $('em', b), x = best.get(i), up = !!x;
      b.classList.toggle('is-up', !!up); b.classList.toggle('is-sel', i === S.sel); b.classList.toggle('is-bare', noEnch(i));
      const w = $('.mc-wires [data-w="' + i + '"]'); if (w) w.setAttribute('class', (up ? 'is-up' : '') + (i === S.sel ? ' is-sel' : ''));
      e.textContent = up ? sg(x.g) + ' DPS' : noEnch(i) ? T.miss : S.gear[i] && S.gear[i].lv ? 'ilvl ' + S.gear[i].lv : '';
    });
  }

  const goalKey = (x) => x.k === 'item' ? 'i' + x.id : x.k === 'ench' ? 'e' + x.i + ':' + x.id : 't' + S.build.id;
  const isDone = (k) => k[0] === 'i' ? S.gear.some((g) => g && 'i' + g.id === k) : k[0] === 'e' ? (() => { const [i, id] = k.slice(1).split(':'); const g = S.gear[+i]; return !!(g && g.ench && String(g.ench.id) === id); })() : !!S.build && k === 't' + S.build.id && S.build.gap === 0;

  function paintPlan() {
    const el = $('#mcPlan'); if (!el) return;
    const R = S.res;
    if (!S.build) {
      const l = S.gear.map((g, i) => ({ g, i })).filter((x) => x.g && x.g.lv).sort((a, b) => a.g.lv - b.g.lv).slice(0, 6);
      el.innerHTML = '<h2>' + T.weak + '</h2><p class="mc-sub">' + T.weak_p + '</p><ol class="mc-rows">' + l.map(({ g, i }) => '<li><img src="' + ico(g.icon) + '" alt="" width="40" height="40"><div><b class="q' + g.qn + '">' + esc(g.name) + '</b><small>' + T.slots[i] + (noEnch(i) ? ' · ' + T.miss : '') + '</small></div><strong class="nums">' + g.lv + '</strong></li>').join('') + '</ol>';
      return;
    }
    const a = Store.of(S.key), all = plan(new Set()), top = Math.max(1, ...all.map((x) => x.g)), ok = (k) => !S.filter.size || S.filter.has(k);
    const kinds = new Set(Object.values(R ? R.item : {}).flatMap((m) => Object.values(m).filter((x) => x.g >= R.thr).map((x) => x.row[6] || 'dungeon'))); if (all.some((x) => x.k !== 'item')) kinds.add('fix');
    const gl = Object.entries(a.goals), rows = [], none = [], busy = R && R.step < 5 && !R.err;
    const line = (x, two) => {
      const k = goalKey(x), g = x.i != null ? S.gear[x.i] : null; let img, name, sub; rows.push(x);
      if (x.k === 'item') { const r = x.row; img = (ITEMS.i[x.id] || [''])[0] || BLANK[x.i]; name = '<a class="q' + r[2] + '" href="' + wh('item', x.id) + '" target="_blank" rel="noopener nofollow">' + esc(r[1]) + '</a>'; const src = [r[3], r[4]].filter(Boolean).map(esc).join(', ') || T.buildpc; sub = (r[5] ? '<a href="' + root + r[5] + '">' + src + '</a>' : src) + (g && two ? '<br>' + T.instead.replace('{x}', esc(g.name)) : ''); }
      else if (x.k === 'ench') { const e = enchOf(x.id, x.i); img = e[3]; name = '<a href="' + (e[1] ? wh('spell', e[1]) : wh('item', e[2])) + '" target="_blank" rel="noopener nofollow">' + esc(e[0]) + '</a>'; const old = g.ench && enchOf(g.ench.id, x.i); sub = T.ench + ', ' + (g.ench ? T.ench_now.replace('{x}', esc(old ? old[0] : g.ench.text)) : T.ench_none); }
      else { img = 'inv_misc_book_11'; name = '<a href="#mcTal">' + T.tal.replace('{x}', esc(S.build.preset && S.build.preset !== 'Default' ? S.build.preset : S.build.name)) + '</a>'; sub = T.tal_p.replace('{n}', moves()); }
      return '<li style="--w:' + Math.min(1, x.g / top).toFixed(3) + '"><img src="' + ico(img) + '" alt="" width="40" height="40"><div><b>' + name + '</b><small>' + sub + '</small></div><strong class="nums">' + sg(x.g) + '<small>DPS</small></strong><button type="button" class="mc-aim" data-goal="' + k + '" aria-pressed="' + !!a.goals[k] + '">' + (a.goals[k] ? T.aimed : T.aim) + '</button></li>';
    };
    const group = (key, title, slots, items, fixes) => {
      if (!items.length && !fixes.length) return '';
      const open = S.more.has(key), hid = items.length - 1, worn = slots.map((i) => S.gear[i]).filter(Boolean);
      return '<section class="mc-g"><header><h3>' + title + '</h3>' + (slots.length ? '<p>' + (worn.length ? T.worn + ' : ' + worn.map((g) => '<b class="q' + g.qn + '">' + esc(g.name) + '</b>').join(', ') : T.empty_slot) + '</p>' : '') + '</header><div><ol class="mc-rows" id="mcG' + key + '">'
        + items.slice(0, open ? 99 : 1).map((x) => line(x, slots.length > 1)).join('') + fixes.map((x) => line(x)).join('') + '</ol>'
        + (hid > 0 ? '<button type="button" class="mc-more" data-more="' + key + '" aria-expanded="' + open + '" aria-controls="mcG' + key + '">' + (open ? T.p_less : hid > 1 ? T.p_more.replace('{n}', hid) : T.p_more1) + '</button>' : '') + '</div></section>';
    };
    let body = '';
    if (R && R.base != null) {
      const tal = all.filter((x) => x.k === 'tal' && ok('fix')); body += group('t', T.p_tal, [], [], tal);
      for (const sl of [[0], [1], [2], [3], [4], [5], [6], [7], [8], [9], [10, 11], [12, 13], [14], [15], [16]]) {
        const by = {};                                  // a ring tested in both fingers is listed once, where it brings the most
        for (const i of sl) for (const x of Object.values(R.item[i] || {})) if (x.g >= R.thr && ok(x.row[6] || 'dungeon') && !(by[x.row[0]] && by[x.row[0]].g >= x.g)) by[x.row[0]] = { k: 'item', i, id: x.row[0], g: x.g, row: x.row };
        const title = sl.length > 1 ? T.pair[sl[0] === 10 ? 0 : 1] : T.slots[sl[0]], h = group(sl[0], title, sl, Object.values(by).sort((x, y) => y.g - x.g), all.filter((x) => x.k === 'ench' && sl.includes(x.i) && ok('fix')));
        if (h) body += h; else if (sl.some((i) => R.item[i])) none.push(title);
      }
    }
    el.innerHTML = '<h2>' + T.plan + '</h2><p class="mc-sub">' + T.plan_p + (R && R.base ? ' ' + T.noise.replace('{n}', nf(R.thr, 1)) : '') + '</p>'
      + (kinds.size > 1 ? '<div class="mc-filt" role="group">' + [...kinds].map((k) => '<button type="button" data-k="' + k + '" aria-pressed="' + S.filter.has(k) + '">' + (T.kinds[k] || k) + '</button>').join('') + '</div>' : '')
      + (busy ? '<p class="mc-busy">' + T.calc + '</p>' : '') + body + (!rows.length && R && R.step === 5 ? '<p class="mc-note">' + T.empty + '</p>' : none.length && R.step === 5 && !S.filter.size ? '<p class="mc-note mc-none">' + T.p_none.replace('{x}', none.join(', ')) + '</p>' : '')
      + (gl.length ? '<div class="mc-goals" id="mcGoals"><h3>' + T.goals + ' <b class="nums">' + gl.filter(([k]) => isDone(k)).length + '/' + gl.length + '</b></h3><ul>' + gl.map(([k, g]) => '<li class="' + (isDone(k) ? 'is-done' : '') + '"><i></i>' + esc(g.n) + (isDone(k) ? ' <em>' + T.done + '</em>' : g.g ? ' <span class="nums">' + sg(g.g) + ' DPS</span>' : '') + '<button type="button" data-goal="' + esc(k) + '" aria-label="×">×</button></li>').join('') + '</ul></div>' : '');
    S.rows = rows;
    paintNav();
  }

  function paintRoad() {
    const el = $('#mcRoad'); if (!el) return;
    const R = S.res, sp = S.build && S.data.specs[S.build.spec];
    el.hidden = !sp || !sp.road; if (el.hidden) return;
    const r = R && R.road;
    if (!r && R && R.step === 5) { el.hidden = true; return; }
    const mark = run + (r ? 'r' : R ? 'w' : '-'); if (el.dataset.run === mark) return;
    el.dataset.run = mark;
    const a = Store.of(S.key), way = lanes(r), todo = way.filter((x) => !x.on), kept = way.filter((x) => x.on);
    const card = (x, row, st, bis) => {
      const k = 'i' + row[0], src = [row[3], row[4]].filter(Boolean).map(esc).join(', '), n = st && st.n, g = st && st.g, pack = g && g.l.length > 1;
      const gain = st ? (Math.abs(g.d) <= R.thr ? '≈ 0' : sg(g.d)) : '', aim = a.goals[k] ? T.aimed : T.aim, from = src && row[5] ? '<a href="' + root + row[5] + '">' + src + '</a>' : src;
      return '<div class="mw-c ' + (bis ? 'is-b' : 'is-t') + (r && !st ? ' is-off' : '') + '"><span class="mw-i"><img src="' + ico((ITEMS.i[row[0]] || [''])[0] || BLANK[x.i]) + '" alt="" width="38" height="38">' + (st ? '<b class="nums">' + (n + 1) + '</b>' : '') + '</span><div><a class="q' + row[2] + '" href="' + wh('item', row[0]) + '" target="_blank" rel="noopener nofollow">' + esc(row[1]) + '</a><small>'
        + [r && !st ? T.r_flat : '', pack ? T.r_grp + ' (' + g.l.length + ')' : '', from].filter(Boolean).join(' · ') + '</small></div><strong class="nums' + (st && g.d > R.thr ? '' : ' is-flat') + '"' + (gain ? ' title="' + gain + ' DPS"' : '') + '>' + gain + '</strong><button type="button" class="mw-a" data-goal="' + k + '" aria-pressed="' + !!a.goals[k] + '" aria-label="' + esc(aim + ' : ' + row[1]) + '" title="' + aim + '"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="7"/><circle class="d" cx="12" cy="12" r="2.2"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4"/></svg></button></div>';
    };
    const lane = (x) => {
      const w = S.gear[x.i];
      return '<div class="mw-r' + (x.t ? '' : ' is-direct') + '" role="listitem"><h3>' + T.slots[x.i] + '</h3><div class="mw-c is-w"><span class="mw-i q' + (w ? w.qn : 0) + '">' + (w && w.icon ? '<img src="' + ico(w.icon) + '" alt="" width="38" height="38">' : '') + '</span><div>' + (w ? '<a class="q' + w.qn + '" href="' + wh('item', w.id) + '" target="_blank" rel="noopener nofollow">' + esc(w.name) + '</a>' + (w.lv ? '<small>ilvl ' + w.lv + '</small>' : '') : '<span>' + T.empty_slot + '</span>') + '</div></div>'
        + (x.t ? card(x, x.t, x.ts, 0) : '<p class="mw-go"><span>' + T.direct + '</span></p>') + card(x, x.f, x.fs, 1) + '</div>';
    };
    const fixes = r && r.fix.length ? '<span class="mw-f"><a href="#mcPlan">' + (r.fix.length > 1 ? T.r_fix.replace('{n}', r.fix.length) : T.r_fix.replace('{n}', 1).replace(fr ? 'réglages' : 'things', fr ? 'réglage' : 'thing')) + '</a> <b class="nums">' + sg(r.fixDps - R.base) + ' DPS</b></span>' : '';
    const map = (todo.length ? '<div class="mw">' + '<p class="mw-key">' + fixes + '<span class="k-n"><b class="nums">1</b>' + T.rl_no + '</span><span class="k-g"><b class="nums">+12</b>' + T.rl_g + '</span></p><div class="mw-h" aria-hidden="true"><span></span><span class="is-w">' + T.rl[0] + '</span><span class="is-t">' + T.rl[1] + '</span><span class="is-b">' + T.rl[2] + '</span></div><div role="list">' + todo.map(lane).join('') + '</div></div>' : '')
      + (kept.length ? '<div class="mw-k"><h3>' + T.r_kept + '</h3><p>' + kept.map((x) => { const w = S.gear[x.i]; return '<span><img src="' + ico(w.icon) + '" alt="" width="32" height="32"><small>' + T.slots[x.i] + '</small><a class="q' + w.qn + '" href="' + wh('item', w.id) + '" target="_blank" rel="noopener nofollow">' + esc(w.name) + '</a></span>'; }).join('') + '</p></div>' : '');
    if (!r) { el.innerHTML = '<h2>' + T.road + '</h2><p class="mc-sub">' + T.road_p + '</p>' + (R ? '<p class="mc-busy">' + T.r_calc + '</p>' : '') + map; paintNav(); return; }
    const cap = sp.school === 'spell' ? sp.cap : 8, steps = r.steps, reach = steps.findIndex((s) => s.hit != null && s.hit >= cap - 0.05);
    let txt = '';
    if (r.hit0 != null && cap) txt = r.hit0 < cap - 0.05 ? T.r_hit0.replace('{v}', pc(cap - r.hit0)).replace('{c}', pc(cap)) + (reach >= 0 ? T.r_hit1.replace('{n}', reach + 1) : T.r_hit2) : T.r_hit3.replace('{c}', pc(cap));
    const line = (g, n) => {
      const why = [], phys = sp.school !== 'spell', one = g.l.length === 1 && g.l[0];
      if (!one) why.push(T.r_tog.replace('{n}', g.l.length).replace('{v}', sg(g.low)));
      else if (n && one.g != null && one.g < -R.thr && g.d > 0) why.push(T.r_early.replace('{v}', sg(one.g)));
      if (g.h0 != null && g.hit != null && Math.abs(g.hit - g.h0) > 0.05) {
        const under = phys && g.h0 >= 7.95 && g.hit < 7.95;
        why.push((g.hit > g.h0 || under ? T.r_hu : T.r_hd).replace('{a}', pc(g.h0)).replace('{b}', pc(g.hit)));
        if (phys && g.h0 < 7.95 && g.hit >= 7.95) why.push(T.r_cap); else if (under) why.push(T.r_under);
      }
      const cnt = (l) => { const m = {}; for (const x of l || []) { const q = /^(.+) \((\d+)pc\)$/.exec(x); if (q) m[q[1]] = Math.max(m[q[1]] || 0, +q[2]); } return m; }, A = cnt(g.s0), Z = cnt(g.sets);
      for (const k of new Set([...Object.keys(A), ...Object.keys(Z)])) { const x = A[k] || 0, y = Z[k] || 0; if (x !== y) why.push((y > x ? T.r_up : T.r_dn).replace('{s}', esc(k)).replace('{n}', Math.max(x, y))); }
      const its = g.l.map((s) => {
        const x = s.row, w = S.gear[s.i], src = [x[3], x[4]].filter(Boolean).map(esc).join(', '), k = 'i' + s.id;
        return '<div class="mc-ri"><img src="' + ico((ITEMS.i[s.id] || [''])[0] || BLANK[s.i]) + '" alt="" width="40" height="40"><div><b><a class="q' + x[2] + '" href="' + wh('item', s.id) + '" target="_blank" rel="noopener nofollow">' + esc(x[1]) + '</a> <em class="' + (s.bis ? 'is-b' : 'is-t') + '">' + (s.bis ? T.tag_b : T.tag_t) + '</em></b><small>' + T.slots[s.i] + (src ? ' · ' + (x[5] ? '<a href="' + root + x[5] + '">' + src + '</a>' : src) : '') + (w ? '. ' + T.worn + ' : ' + esc(w.name) : '') + '</small>' + (s.bis ? '' : '<small>' + T.until.replace('{x}', esc(r.rows[s.until][1])) + '</small>') + '</div><button type="button" class="mc-aim" data-goal="' + k + '" aria-pressed="' + !!a.goals[k] + '">' + (a.goals[k] ? T.aimed : T.aim) + '</button></div>';
      }).join('');
      return '<li class="' + (g.l.some((s) => s.bis) ? 'is-b' : 'is-t') + '"><span class="mc-no">' + (n + 1) + '</span><div class="mc-rb">' + its + (why.length ? '<p>' + why.join(' ') + '</p>' : '') + '</div><strong class="nums ' + (g.d > R.thr ? '' : 'is-flat') + '">' + (Math.abs(g.d) <= R.thr ? '≈ 0' : sg(g.d)) + '<small>' + nf(g.dps) + ' DPS</small></strong></li>';
    };
    const phase = (ph, body) => body ? '<div class="mc-ph"><h3>' + T.ph[ph][0] + '</h3><p>' + T.ph[ph][1] + '</p>' + body + '</div>' : '';
    const list = (ph) => { const l = steps.map((s, n) => s.ph === ph ? line(s, n) : '').join(''); return l && '<ol>' + l + '</ol>'; };
    el.innerHTML = '<header class="mw-top"><div><h2>' + T.road + '</h2><p class="mc-sub">' + T.road_p + '</p></div>'
      + (steps.length || fixes ? '<div class="mc-rs"><p><span>' + T.r_now + '</span><b class="nums">' + nf(R.base) + '</b><small>DPS' + (r.hit0 != null ? ', ' + T.hit.toLowerCase() + ' ' + pc(r.hit0) : '') + '</small></p><i aria-hidden="true"></i><p class="is-end"><span>' + T.r_end + '</span><b class="nums">' + nf(r.end || r.fixDps) + '</b><small>DPS' + (r.hit1 != null ? ', ' + T.hit.toLowerCase() + ' ' + pc(r.hit1) : '') + '</small></p></div>' : '<p class="mc-note">' + T.road_done + '</p>') + '</header>'
      + (r.weap ? '' : '<p class="mc-note">' + T.r_weap + '</p>') + (todo.length ? '' : fixes) + map + (steps.length ? '<details class="mw-d"' + (S.how ? ' open' : '') + '><summary>' + T.r_how + '</summary>' + (txt ? '<p class="mc-rt">' + txt + '</p>' : '') + phase(1, list(1)) + phase(2, list(2)) + '</details>' : '') + (r.skip.length ? '<p class="mc-note">' + T.r_skip.replace('{x}', esc(r.skip.join(', '))) + '</p>' : '');
    const dt = $('.mw-d', el); if (dt) dt.addEventListener('toggle', () => { S.how = dt.open; });
    paintNav();
  }

  /* ---------- the menu under the character: one panel at a time, with the counts and the analysis progress ---------- */
  const TABS = ['me', 'road', 'plan'];
  let headSeen = null;
  function paintNav() {
    const nav = $('.mc-nav'); if (!nav) return;
    const R = S.res, set = (k, txt, title) => { const a = $('[data-tab="' + k + '"]', nav); $('b', a).textContent = txt || ''; a.title = txt && title ? title : ''; };
    const road = $('#mcRoad').hidden; $('[data-tab="road"]', nav).hidden = road; if (road && S.tab === 'road') S.tab = 'me';
    for (const b of $$('[data-tab]', nav)) { const on = b.dataset.tab === S.tab; b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1; }
    for (const p of $$('.mc-p')) p.hidden = p.dataset.p !== S.tab;
    const n = plan(new Set()).length, m = S.build ? moves() : 0, w = road || !goal() ? 0 : lanes(R && R.road).filter((x) => !x.on).length;
    set('plan', n || '', T.n_plan.replace('{n}', n)); set('me', m || '', T.n_tal.replace('{n}', m)); set('road', w || '', T.r_left.replace('{n}', w));
    $('.mc-nid b').textContent = R && R.base ? nf(R.base) + ' DPS' : '';
    const bar = $('.mc-np'), on = R && R.step < 5 && !R.err; bar.classList.toggle('is-on', !!on); bar.style.transform = 'scaleX(' + (on ? R.p : 0).toFixed(3) + ')';
  }
  // opens a panel and brings it right under the menu, or goes to one of its sections
  function tab(k, to) {
    S.tab = k; paintNav();
    const nav = $('.mc-nav'), el = to && to !== 'mcRoad' && to !== 'mcPlan' && document.getElementById(to), how = reduce ? 'auto' : 'smooth';
    if (el) return el.scrollIntoView({ behavior: how, block: 'start' });
    const bay = $('.mc-bay').getBoundingClientRect(), top = parseFloat(getComputedStyle(nav).top) || 0;
    scrollTo({ top: bay.bottom + scrollY + 18 - top, behavior: how });
  }
  // the character's name and DPS join the menu once the page header is out of sight
  function stick() {
    if (headSeen) headSeen.disconnect();
    headSeen = new IntersectionObserver((e) => { const n = $('.mc-nav'); if (n) n.classList.toggle('is-stuck', !e[e.length - 1].isIntersecting); }, { rootMargin: '-76px 0px 0px 0px' });
    headSeen.observe($('.mc-head h1'));
  }
  const moves = () => S.build.ranks.flat().reduce((a, v, i) => a + Math.max(0, v - S.tal.flat()[i]), 0);

  function paintSlot() {
    const el = $('#mcSlot'); if (!el) return;
    const i = S.sel, g = S.gear[i], R = S.res, e = g && g.ench && enchOf(g.ench.id, i), spec = S.build && S.data.specs[S.build.spec], has = spec && spec.bis[i === 11 ? 10 : i === 13 ? 12 : i], l = R && R.item[i] && R.base != null ? Object.values(R.item[i]).sort((a, b) => b.g - a.g) : [];
    el.innerHTML = '<h2>' + T.slots[i] + '</h2>' + (g ? '<div class="mc-worn q' + g.qn + '"><img src="' + ico(g.icon) + '" alt="" width="56" height="56"><div><a class="q' + g.qn + '" href="' + wh('item', g.id) + '" target="_blank" rel="noopener nofollow">' + esc(g.name) + '</a><small>' + T.worn + (g.lv ? ' · ilvl ' + g.lv : '') + (g.set && g.set.name ? ' · ' + esc(g.set.name) + ' ' + g.set.worn + '/' + g.set.of : '') + '</small><small class="' + (noEnch(i) ? 'is-miss' : 'is-ench') + '">' + (g.ench ? esc(e ? e[0] : g.ench.text) : noEnch(i) ? T.miss : '') + '</small></div></div>' : '<p class="mc-note">' + T.empty_slot + '</p>')
      + (S.build ? '<h3>' + T.tested + '</h3>' + (i === 14 && l.length ? '<p class="mc-fine">' + T.sameW + '</p>' : '') + (l.length ? '<ul class="mc-test">' + l.map((x) => { const c = x.g >= R.thr ? 'up' : x.g <= -R.thr ? 'down' : 'eq', src = [x.row[3], x.row[4]].filter(Boolean).map(esc).join(', ') || T.buildpc; return '<li><img src="' + ico((ITEMS.i[x.row[0]] || [''])[0] || BLANK[i], 'medium') + '" alt="" width="28" height="28" loading="lazy"><span><a class="q' + x.row[2] + '" href="' + wh('item', x.row[0]) + '" target="_blank" rel="noopener nofollow">' + esc(x.row[1]) + '</a><small>' + src + '</small></span><b class="nums ' + c + '">' + (c === 'eq' ? '≈ 0' : sg(x.g)) + '</b></li>'; }).join('') + '</ul>' : '<p class="mc-note">' + (!has || (R && R.step >= 4) ? T.notest : T.wait) + '</p>') : '');
  }

  function paintStats() {
    const el = $('#mcStats'), R = S.res, c = S.c.sheet; if (!el) return;
    let left = '';
    if (S.build) {
      const spec = S.data.specs[S.build.spec], rows = spec.stats.filter((x) => R && R.stat[x[0]] != null).map((x) => [x[1], R.stat[x[0]], x[3], x[0]]).sort((a, b) => b[1] - a[1]), mx = Math.max(1, ...rows.map((r) => r[1])), ps = R && R.sheet && R.sheet.pseudoStats;
      const school = /^(mage|warlock|priest)|elemental|balance/.test(S.build.spec) ? 13 : /^hunter_(b|ma)/.test(S.build.spec) ? 24 : 12;
      let cap = spec.cap;
      if (S.build.spec === 'priest_shadow') { const t = S.data.trees[2].cells.findIndex((x) => x[0] === 'shadow focus'); if (t >= 0) cap = 17 - 5 * S.tal[2][t] / S.data.trees[2].cells[t][4]; }   // the talent's hit is not on the sheet
      if (cap === 27 && isTwo()) cap = 8;
      let hit = '';
      if (ps && cap) {
        const now = ps[school] || 0, far = school !== 13 && cap > 8.05 ? cap : 0, aim = far ? 8 : cap, need = aim - now, max = Math.max(cap * 1.18, now * 1.05);
        hit = '<div class="mc-hit' + (need <= 0.05 ? ' is-full' : '') + '"><p><b>' + T.hit + '</b><strong class="nums">' + pc(now) + '</strong><span>' + T.cap.replace('{v}', pc(aim)) + '</span></p><div class="mc-gauge"><i style="transform:scaleX(' + (now / max).toFixed(3) + ')"></i><em style="left:' + (100 * aim / max).toFixed(1) + '%"></em>' + (far ? '<em class="is-soft" style="left:' + (100 * far / max).toFixed(1) + '%"></em>' : '') + '</div><p class="mc-sub">' + (need > 0.05 ? T.left.replace('{v}', pc(need)).replace('{p}', nf(Math.ceil(need * 10 - 0.01))) + (far ? ' ' + (far > 20 ? T.d8 : T.c8).replace('{v}', pc(far)) : '') : far && now < far ? (far > 20 ? T.okd : T.ok8).replace('{v}', pc(far)) : T.full) + '</p></div>';
      }
      left = '<div><h2>' + T.stats + '</h2><p class="mc-sub">' + T.stats_p + '</p>' + hit + (rows.length ? '<ul class="mc-w">' + rows.map((r) => '<li style="--c:' + r[2] + ';--w:' + Math.max(0, r[1] / mx).toFixed(3) + '"><span>' + esc(r[0]) + '</span><i></i><b class="nums">' + (r[1] < R.thr / 2 ? '≈ 0' : sg(r[1])) + '</b></li>').join('') + '</ul>' : R && R.step < 5 && !R.err ? '<p class="mc-busy">' + T.calc + '</p>' : '') + '</div>';
    }
    const school2 = c.spell_power > c.attack_power ? 'spell' : S.data.cls === 'hunter' ? 'ranged' : 'melee';
    const sh = Object.entries(T.labels).filter(([k]) => c[k] && !(k === 'ranged_attack_power' && S.data.cls !== 'hunter') && !(k === 'spell_healing' && c[k] <= (c.spell_power || 0))).map(([k, l]) => [l, nf(c[k])]);
    sh.push([T.hit, pc(c[school2 + '_hit'] || 0)], [fr ? 'Critique' : 'Crit', pc(c[school2 + '_crit'] || 0)], [fr ? 'Hâte' : 'Haste', pc(c[school2 + '_haste'] || 0)]);
    el.innerHTML = left + '<div><h2>' + T.sheet + '</h2><p class="mc-sub">' + T.sheet_p + '</p><dl class="mc-sheet">' + sh.map((x) => '<div><dt>' + x[0] + '</dt><dd class="nums">' + x[1] + '</dd></div>').join('') + '</dl></div>';
  }

  // the talent matrix of the guides (css/wow-talent-matrix.css), with the gap to the reference build
  function paintTalents() {
    const el = $('#mcTal'), CW = 58, RH = 62, RAIL = 38, TOP = 34, ref = S.build && S.build.ranks, w = RAIL + 4 * CW;
    const order = S.data.trees.map((t, i) => i).sort((a, b) => S.pts[b] - S.pts[a]);
    const ring = (n, m) => m <= 1 ? (n ? '1 0' : '0 1') : n ? Array(n).fill('.84 .16').join(' ') + ' 0 ' + m : '0 ' + m;
    const trees = order.map((ti) => {
      const t = S.data.trees[ti], rows = Math.max(...t.cells.map((c) => c[2])) + 1, h = 2 * TOP + (rows - 1) * RH, X = (c) => RAIL + CW / 2 + c[3] * CW, Y = (c) => TOP + c[2] * RH, r = S.tal[ti], deep = Math.max(-1, ...t.cells.filter((c, i) => r[i]).map((c) => c[2]));
      let svg = '<path class="tm-rail" d="M28 ' + TOP + 'V' + (TOP + (rows - 1) * RH) + '"/>' + (deep >= 0 ? '<path class="tm-rail is-hot" pathLength="1" d="M28 ' + TOP + 'V' + (TOP + deep * RH) + '"/>' : '');
      for (let k = 0; k < rows; k++) svg += '<text class="tm-gate' + (k <= deep ? ' is-hot' : '') + '" x="20" y="' + (TOP + k * RH + 4) + '" text-anchor="end">' + 5 * k + '</text><circle class="tm-dot' + (k <= deep ? ' is-hot' : '') + '" cx="28" cy="' + (TOP + k * RH) + '" r="2.5"/>';
      t.cells.forEach((c, i) => { if (c[7] < 0) return; const p = t.cells[c[7]]; svg += '<path class="tm-link' + (r[i] && r[c[7]] ? ' is-hot' : '') + '" d="M' + X(p) + ' ' + Y(p) + (Y(p) === Y(c) ? 'H' + X(c) : X(p) === X(c) ? 'V' + Y(c) : 'V' + (Y(c) - RH / 2) + 'H' + X(c) + 'V' + Y(c)) + '"/>'; });
      const nodes = t.cells.map((c, i) => {
        const n = r[i], d = ref ? ref[ti][i] - n : 0, cls = 'tm-n' + (n || d > 0 ? ' is-on' : '') + (d > 0 ? ' is-less' : d < 0 ? ' is-more' : ''), tip = c[1] + ' ' + n + '/' + c[4] + (d ? ' (' + sg(d) + ', ' + (d > 0 ? T.less : T.more) + ')' : '');
        return '<a class="' + cls + '" style="left:' + (100 * X(c) / w).toFixed(2) + '%;top:' + (100 * Y(c) / h).toFixed(2) + '%" href="' + wh('spell', c[6]) + '" target="_blank" rel="noopener nofollow" aria-label="' + esc(tip) + '" title="' + esc(tip) + '"' + (n || d ? '' : ' tabindex="-1"') + '><svg viewBox="0 0 44 44" aria-hidden="true"><circle class="b" cx="22" cy="22" r="20" pathLength="' + c[4] + '" stroke-dasharray="' + ring(c[4], c[4]) + '"/>' + (n ? '<circle class="l" cx="22" cy="22" r="20" pathLength="' + c[4] + '" stroke-dasharray="' + ring(n, c[4]) + '"/>' : '') + '</svg><img src="' + ico(c[5], 'medium') + '" alt="" width="36" height="36" loading="lazy">' + (d ? '<span class="tm-k nums">' + sg(d) + '</span>' : n ? '<span class="tm-k nums">' + n + '</span>' : '') + '</a>';
      }).join('');
      return '<section class="tm-tree' + (S.pts[ti] || (ref && ref[ti].some(Boolean)) ? '' : ' is-off') + '"><h3 class="tm-h"><span>' + esc(t.name) + '</span><b class="nums">' + S.pts[ti] + '</b></h3><div class="tm-grid" style="aspect-ratio:' + w + '/' + h + '"><svg class="tm-svg" viewBox="0 0 ' + w + ' ' + h + '" aria-hidden="true">' + svg + '</svg>' + nodes + '</div></section>';
    }).join('');
    el.innerHTML = '<h2>' + (S.build ? T.tals.replace('{x}', esc(buildName())) : esc(S.data.trees[S.tree].name) + ' · ' + S.pts.join('/')) + '</h2><p class="mc-sub">' + (S.build ? S.build.gap ? '<span class="mc-kl">' + T.less + '</span><span class="mc-km">' + T.more + '</span><span class="mc-kb">' + T.both + '</span>' : T.same : '') + '</p><div class="tm">' + '<div class="tm-trees">' + trees + '</div></div>';
  }

  function paintHist() {
    const el = $('#mcHist'), h = S.build ? Store.of(S.key).hist.filter((x) => x[2] === S.build.id) : []; if (h.length < 2) { el.hidden = true; return; }
    el.hidden = false;
    const lo = Math.min(...h.map((x) => x[1])), hi = Math.max(...h.map((x) => x[1])), W = 600, H = 120, X = (i) => 20 + i * (W - 40) / (h.length - 1), Y = (v) => H - 24 - (v - lo) / (hi - lo || 1) * (H - 60);
    el.innerHTML = '<h2>' + T.hist + ' <b class="nums">' + sg(h[h.length - 1][1] - h[0][1]) + ' DPS</b></h2><p class="mc-sub">' + T.ahist + '</p><svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + h.map((x) => x[1]).join(', ') + '"><polyline points="' + h.map((x, i) => X(i) + ',' + Y(x[1])).join(' ') + '"/>' + h.map((x, i) => '<circle cx="' + X(i) + '" cy="' + Y(x[1]) + '" r="4"/>' + (i === 0 || i === h.length - 1 ? '<text x="' + X(i) + '" y="' + (Y(x[1]) - 12) + '" text-anchor="' + (i ? 'end' : 'start') + '">' + nf(x[1]) + '</text><text class="d" x="' + X(i) + '" y="' + (H - 4) + '" text-anchor="' + (i ? 'end' : 'start') + '">' + new Date(x[0]).toLocaleDateString(fr ? 'fr-FR' : 'en-GB', { day: 'numeric', month: 'short' }) + '</text>' : '')).join('') + '</svg>';
  }

  // conduits from the sockets to the ring (desktop)
  function wires() {
    const bay = $('.mc-bay'), svg = $('.mc-wires'), body = $('.mc-body'); if (!bay || !svg) return;
    const o = bay.getBoundingClientRect(), b = body.getBoundingClientRect(), cx = b.left + b.width / 2 - o.left, cy = b.top + b.height / 2 - o.top, r = Math.min(b.width, b.height) / 2 * 0.95;
    if (o.width < 760) { svg.innerHTML = ''; return; }
    svg.setAttribute('viewBox', '0 0 ' + o.width + ' ' + o.height);
    svg.innerHTML = $$('.mc-col .mc-s').map((s) => { const q = s.getBoundingClientRect(), L = s.parentNode.classList.contains('is-l'), x = (L ? q.right : q.left) - o.left, y = q.top + q.height / 2 - o.top, a = Math.max(-0.92, Math.min(0.92, (y - cy) / (o.height * 0.42))), ex = cx + (L ? -1 : 1) * r * Math.sqrt(1 - a * a), ey = cy + r * a, mx = x + (L ? 14 : -14); return '<path data-w="' + s.dataset.i + '" d="M' + x.toFixed(1) + ' ' + y.toFixed(1) + 'H' + mx.toFixed(1) + 'L' + ex.toFixed(1) + ' ' + ey.toFixed(1) + '"/>'; }).join('');
  }
  let rz = 0; addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(() => S && !view.hidden && wires(), 150); });

  /* ---------- actions ---------- */
  view.addEventListener('click', (e) => {
    const a = e.target.closest('a[href^="#mc"]'), to = a && document.getElementById(a.hash.slice(1));
    if (to) { e.preventDefault(); const p = to.closest('.mc-p'); if (p) tab(p.dataset.p, to.id); to.tabIndex = -1; to.focus({ preventScroll: true }); return; }
    const b = e.target.closest('button'); if (!b) return;
    if (b.classList.contains('mc-s')) { S.sel = +b.dataset.i; paintSockets(); paintSlot(); tab('plan', innerWidth <= 1080 ? 'mcSlot' : ''); }
    else if (b.dataset.tab) tab(b.dataset.tab);
    else if (b.dataset.more) { const k = b.dataset.more, key = k === 't' ? k : +k; S.more.has(key) ? S.more.delete(key) : S.more.add(key); paintPlan(); const n = $('[data-more="' + k + '"]'); n && n.focus({ preventScroll: true }); }
    else if (b.dataset.k) { S.filter.has(b.dataset.k) ? S.filter.delete(b.dataset.k) : S.filter.add(b.dataset.k); paintPlan(); }
    else if (b.dataset.goal) { const a = Store.of(S.key), k = b.dataset.goal, x = (S.rows || []).find((r) => goalKey(r) === k); const q = !x && S.res && S.res.road && S.res.road.steps.flatMap((g) => g.l.map((s) => ({ row: s.row, id: s.id, d: g.l.length > 1 ? 0 : g.d }))).find((s) => 'i' + s.id === k); if (a.goals[k]) delete a.goals[k]; else if (q) a.goals[k] = { n: q.row[1], g: Math.max(0, Math.round(q.d)) }; else if (x) a.goals[k] = { n: x.k === 'item' ? x.row[1] : x.k === 'ench' ? enchOf(x.id, x.i)[0] + ' (' + T.slots[x.i] + ')' : T.tal.replace('{x}', S.build.preset || S.build.name), g: Math.round(x.g) }; Store.save(); paintPlan(); if ($('#mcRoad')) { delete $('#mcRoad').dataset.run; paintRoad(); } }
    else if (b.dataset.g) { run++; S.gi = +b.dataset.g; pick(); paint(); if (S.build) analyse(); }
    else if (b.id === 'mcGo') analyse();
    else if (b.id === 'mcAgain') open(S.c.region, S.c.slug);
    else if (b.id === 'mcChange') { run++; history.pushState(null, '', location.pathname); show(false); mine(); }
  });
  view.addEventListener('keydown', (e) => {          // arrows move in the menu, as in any tab list
    const b = e.target.closest('[data-tab]'), d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (!b || !d) return;
    const l = $$('[data-tab]').filter((x) => !x.hidden), n = l[(l.indexOf(b) + d + l.length) % l.length]; e.preventDefault(); S.tab = n.dataset.tab; paintNav(); n.focus({ preventScroll: true });
  });
  view.addEventListener('change', (e) => { if (e.target.id === 'mcBuild' && e.target.value) { run++; pick(e.target.value); paint(); analyse(); } });
  $('#mcFind').addEventListener('submit', (e) => { e.preventDefault(); const f = new FormData(e.target), n = String(f.get('name')).trim().replace(/\s+/g, '-').toLowerCase(); if (!/.-./.test(n)) return say(T.e.bad_name, true); open(f.get('region'), n, true); });
  $('#mcLogin').addEventListener('click', () => B.login(mc.dataset.page));
  addEventListener('popstate', route);

  /* ---------- the account's characters ---------- */
  let ME = null;
  const NAME = { warrior: ['Guerrier', 'Warrior'], paladin: ['Paladin', 'Paladin'], hunter: ['Chasseur', 'Hunter'], rogue: ['Voleur', 'Rogue'], priest: ['Prêtre', 'Priest'], shaman: ['Chaman', 'Shaman'], mage: ['Mage', 'Mage'], warlock: ['Démoniste', 'Warlock'], druid: ['Druide', 'Druid'] };
  async function mine() {
    if (!B.token()) return;
    if (!ME) { try { const r = await B.call('/me'); if (!r.ok) return; ME = await r.json(); Store.merge(ME.state); } catch (e) { return say(T.e.network, true); } }
    $('#mcMine').innerHTML = '<h2>' + T.mine + '</h2>' + (ME.chars.length ? '<ul class="mc-mine">' + ME.chars.map((c, i) => '<li><button type="button" data-c="' + i + '"><img src="' + ico('classicon_' + CLS[c.cls], 'medium') + '" alt="" width="34" height="34"><span><b>' + esc(c.name + ' ' + c.surname) + '</b><small>' + esc((NAME[CLS[c.cls]] || ['', ''])[fr ? 0 : 1]) + ', ' + T.lvl + ' ' + c.level + ' · ' + c.region.toUpperCase() + '</small></span></button></li>').join('') + '</ul>' : '<p>' + T.none + '</p>')
      + '<p class="mc-links"><button type="button" data-a="stale">' + T.stale + '</button><button type="button" data-a="out">' + T.out + '</button><button type="button" data-a="erase">' + T.erase + '</button></p>';
  }
  $('#mcMine').addEventListener('click', (e) => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.c) { const c = ME.chars[+b.dataset.c]; open(c.region, c.slug, true); }
    else if (b.dataset.a === 'stale') B.login(mc.dataset.page);
    else if (b.dataset.a === 'out') B.logout().then(() => location.reload());
    else if (b.dataset.a === 'erase' && confirm(T.erase_q)) B.erase().then(() => { localStorage.removeItem('bm-char'); localStorage.removeItem('bm-craft'); location.reload(); }).catch(() => say(T.e.network, true));
  });

  function route() { const q = new URLSearchParams(location.search); if (q.get('c')) open(q.get('region') || 'eu', q.get('c')); else { run++; show(false); } }
  (B ? B.ready : Promise.resolve()).then(() => { if (B.error) say(T.e[B.error] || T.e.other, true); mine(); route(); });
})();
