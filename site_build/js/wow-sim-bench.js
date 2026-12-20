/* DPS simulator (2026-12-18, wow_simulator.py, templates/wow_simulator.html). A bench around the WoWSims engine: it starts from a character read on
   Battle.net or from a WoWSims build, the visitor changes gear, enchants, talents, race or fight, and every run is fought in the browser.
   The same script runs Builder Craft (wow_craft.py, templates/wow_craft.html, data-mode="craft"): another start screen and layout, an item catalogue with
   filters, the character sheet, saved builds and a share link; everything under CRAFT.
   A run is cut into blocks of 125 fights with fixed seeds, the same for every run and every machine: two runs differ by what was changed. */
(function () {
  'use strict';
  const box = document.getElementById('sim');
  if (!box) return;
  const B = window.bmBnet, M = window.bmSim, Engine = M.Engine, D = box.dataset, root = D.root, lang = D.lang, fr = lang === 'fr', RACES = JSON.parse(D.races), CRAFT = D.mode === 'craft', SPECS = CRAFT ? JSON.parse(D.specs) : null;
  const $ = (s, e) => (e || box).querySelector(s), $$ = (s, e) => [...(e || box).querySelectorAll(s)];
  const door = $('#smDoor'), bench = $('#smBench'), about = $('#smAbout'), msg = $('#smMsg'), bar = $('#smBar');
  const touch = matchMedia('(pointer: coarse)').matches, reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  Object.assign(M.cfg, { base: root + 'assets/wowsims/', v: D.engine, worker: D.worker });
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => '&#' + c.charCodeAt(0) + ';');
  const nf = (v, d = 0) => (Math.abs(v) < 0.5 * 10 ** -d ? 0 : v).toLocaleString(fr ? 'fr-FR' : 'en-US', { maximumFractionDigits: d });
  const pc = (v, d = 0) => nf(v, d) + (fr ? ' %' : '%'), sg = (v, d = 0) => (v > 0 ? '+' : v < 0 ? '−' : '') + nf(Math.abs(v), d);
  const ico = (i, size = 'large') => 'https://wow.zamimg.com/images/wow/icons/' + size + '/' + (i || 'inv_misc_questionmark') + '.jpg';
  const wh = (k, id) => 'https://www.wowhead.com/forever/' + k + '=' + id;
  const bare = (s) => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[’']/g, ' ');
  const T = fr ? {
    load: 'Lecture du personnage sur Battle.net…', loadb: 'Chargement du build…', slots: ['Tête', 'Cou', 'Épaules', 'Dos', 'Torse', 'Poignets', 'Mains', 'Taille', 'Jambes', 'Pieds', 'Anneau 1', 'Anneau 2', 'Bijou 1', 'Bijou 2', 'Main droite', 'Main gauche', 'À distance'],
    e: { not_found: 'Personnage introuvable. Vérifie la région et l’orthographe. S’il existe, il doit être niveau 10 ou plus, s’être déconnecté une fois, et le partage avec les sites tiers doit être actif dans ton compte Battle.net.', bad_name: 'Écris le prénom et le nom du personnage, par exemple « Judgement Judy ».',
      no_gear: 'Blizzard ne donne pas encore l’équipement de ce personnage. Réessaie après une déconnexion du jeu.', rate_limited: 'Trop de recherches en une heure depuis ta connexion. Réessaie un peu plus tard.', network: 'Le service ne répond pas. Réessaie dans quelques minutes.', refused: 'Connexion annulée sur Battle.net.', expired: 'La connexion a expiré. Recommence.', other: 'Blizzard n’a pas répondu correctement. Réessaie dans quelques minutes.' },
    low: '{n} est niveau {l}, et le moteur calcule au niveau 60.', low_a: 'Vois son équipement et ses talents', low_b: 'ou pars d’un build de sa classe, mis en avant ci-contre.', mine: 'Tes personnages', none: 'Aucun personnage WoW Forever sur ce compte.', stale: 'Mettre la liste à jour', out: 'Se déconnecter', lvl: 'niveau',
    change: 'Autre personnage', changeb: 'Autre départ', full: 'Analyse complète', build: 'Build de référence', build_p: 'rotation et consommables', race: 'Race', frombuild: 'Build WoWSims', dur: 'Durée', tgt: 'Cibles', buffs: 'Buffs de raid', cons: 'Consommables', its: 'Combats', on: 'Avec', off: 'Sans', run: 'Simuler', stop: 'Arrêter', engine: 'Chargement du moteur (6 Mo, une seule fois)',
    heal: 'Tes talents ne sont pas ceux d’une spécialisation DPS : ceux du build {x} sont utilisés avec ton équipement.', dps: 'DPS', ready: 'Lance une simulation pour voir ton DPS.', stale_r: 'Résultat d’avant ton dernier changement.', sem: 'marge ± {v}', vs: 'par rapport à « {x} »', same: 'écart dans la marge d’erreur', worst: 'pire', best: 'meilleur', hist: 'Répartition des combats selon leur DPS', histp: 'Chaque barre compte les combats qui finissent à ce DPS.', ghost: 'Contour : {x}.',
    runs: 'Essais', start: 'Départ', pin: 'Comparer à cet essai', pinned: 'repère', back: 'Revenir à cet essai', oom: 'À court de mana {v} s par combat.', gear: 'Équipement', gear_p: 'Choisis un emplacement pour changer l’objet ou l’enchantement.', reset: 'Remettre l’équipement de départ', empty: 'Vide', ench: 'Enchantement', noench: 'Aucun', strip: 'Retirer l’objet', find: 'Chercher un objet', findp: 'Nom français ou anglais', tested: 'Meilleurs objets testés', cmp: 'Comparer sur mon personnage', cmpb: 'Comparer dans ce build', cmping: 'Comparaison…', worn: 'équipé', put: 'Équiper', nores: 'Aucun objet de ta classe ne porte ce nom.', twoh: 'Ton arme à deux mains occupe les deux mains. Équipe d’abord une arme à une main.', unk: 'Absent du moteur, non compté', more: 'Précise le nom pour voir les autres.', uniq: 'déjà porté', cmpn: 'DPS gagné ou perdu si tu l’équipes. Sous {v}, l’écart est dans la marge.',
    dmg: 'D’où vient ton DPS', src: 'Source', share: 'Part', casts: 'Par combat', crit: 'Critique', wait: 'Le détail s’affiche après une simulation.', main: 'Attaque auto (main droite)', offh: 'Attaque auto (main gauche)', shot: 'Tir automatique', wand: 'Tir (arme à distance)', extra: 'Attaques supplémentaires', pet: 'Familier : {x}', other: 'Autres', w: 'Poids des stats', wp: 'DPS gagné avec 40 points de plus de chaque stat, dans les conditions choisies.', wgo: 'Calculer les poids', wing: 'Calcul…',
    tal: 'Talents', talp: 'Clique pour ajouter un point. Au maximum, un clic remet le talent à zéro.', talm: 'Les miens', talb: 'Build {x}', pts: '{n} / 51 points', talno: 'Impossible : 51 points au plus, 5 points par ligne pour descendre, et le talent relié doit être au maximum.',
    l: { gear: 'objets', ench: 'enchantement', tal: 'talents', tg: ['cible', 'cibles'], nobuff: 'sans buffs de raid', buff: 'avec buffs de raid', nocons: 'sans consommables', cons: 'avec consommables', fights: 'combats' }, err: 'Le calcul s’est arrêté : ', noengine: 'Ton navigateur n’a pas pu charger le moteur. Recharge la page ou essaie un navigateur à jour.'
  } : {
    load: 'Reading the character from Battle.net…', loadb: 'Loading the build…', slots: ['Head', 'Neck', 'Shoulders', 'Back', 'Chest', 'Wrists', 'Hands', 'Waist', 'Legs', 'Feet', 'Ring 1', 'Ring 2', 'Trinket 1', 'Trinket 2', 'Main hand', 'Off hand', 'Ranged'],
    e: { not_found: 'Character not found. Check the region and the spelling. If it exists, it must be level 10 or more, have logged out once, and sharing with third-party sites must be on in your Battle.net account.', bad_name: 'Type the character’s first and last name, for example “Judgement Judy”.',
      no_gear: 'Blizzard does not give this character’s gear yet. Try again after logging out of the game.', rate_limited: 'Too many lookups in an hour from your connection. Try again a little later.', network: 'The service is not answering. Try again in a few minutes.', refused: 'Login cancelled on Battle.net.', expired: 'The login expired. Start again.', other: 'Blizzard did not answer correctly. Try again in a few minutes.' },
    low: '{n} is level {l}, and the engine works at level 60.', low_a: 'See its gear and talents', low_b: 'or start from a build of its class, highlighted alongside.', mine: 'Your characters', none: 'No WoW Forever character on this account.', stale: 'Update the list', out: 'Log out', lvl: 'level',
    change: 'Another character', changeb: 'Another start', full: 'Full analysis', build: 'Reference build', build_p: 'rotation and consumables', race: 'Race', frombuild: 'WoWSims build', dur: 'Length', tgt: 'Targets', buffs: 'Raid buffs', cons: 'Consumables', its: 'Fights', on: 'On', off: 'Off', run: 'Simulate', stop: 'Stop', engine: 'Loading the engine (6 MB, once)',
    heal: 'Your talents are not those of a DPS spec: the ones of the {x} build are used with your gear.', dps: 'DPS', ready: 'Run a simulation to see your DPS.', stale_r: 'Result from before your last change.', sem: 'margin ± {v}', vs: 'against “{x}”', same: 'gap within the margin of error', worst: 'worst', best: 'best', hist: 'Fights by DPS', histp: 'Each bar counts the fights that end at that DPS.', ghost: 'Outline: {x}.',
    runs: 'Runs', start: 'Start', pin: 'Compare with this run', pinned: 'baseline', back: 'Go back to this run', oom: 'Out of mana {v} s per fight.', gear: 'Gear', gear_p: 'Pick a slot to change its item or enchant.', reset: 'Put the starting gear back', empty: 'Empty', ench: 'Enchant', noench: 'None', strip: 'Remove the item', find: 'Search an item', findp: 'Item name', tested: 'Best tested items', cmp: 'Compare on my character', cmpb: 'Compare in this build', cmping: 'Comparing…', worn: 'worn', put: 'Equip', nores: 'No item of your class has that name.', twoh: 'Your two-handed weapon takes both hands. Equip a one-handed weapon first.', unk: 'Not in the engine, not counted', more: 'Type more of the name to see the others.', uniq: 'already worn', cmpn: 'DPS gained or lost if you equip it. Under {v}, the gap is within the margin.',
    dmg: 'Where your DPS comes from', src: 'Source', share: 'Share', casts: 'Per fight', crit: 'Crit', wait: 'The details show up after a simulation.', main: 'Auto attack (main hand)', offh: 'Auto attack (off hand)', shot: 'Auto Shot', wand: 'Shoot (ranged weapon)', extra: 'Extra attacks', pet: 'Pet: {x}', other: 'Others', w: 'Stat weights', wp: 'DPS gained with 40 more points of each stat, in the chosen conditions.', wgo: 'Work out the weights', wing: 'Working…',
    tal: 'Talents', talp: 'Click to add a point. At the maximum, a click sets the talent back to zero.', talm: 'Mine', talb: '{x} build', pts: '{n} / 51 points', talno: 'Not possible: 51 points at most, 5 points per row to go down, and the linked talent must be at its maximum.',
    l: { gear: 'items', ench: 'enchant', tal: 'talents', tg: ['target', 'targets'], nobuff: 'no raid buffs', buff: 'raid buffs on', nocons: 'no consumables', cons: 'consumables on', fights: 'fights' }, err: 'The maths stopped: ', noengine: 'Your browser could not load the engine. Reload the page or try an up-to-date browser.'
  };
  const K = !CRAFT ? null : fr ? {
    other: 'Changer de spé', tabs: ['Équipement', 'Talents', 'Simulation'], bare: 'Tout retirer', ref: 'Mettre l’équipement de référence', gear_p: 'Choisis un emplacement, puis un objet dans la liste.', best: 'Testés', all: 'Tous', show: 'Objets', from: 'Provenance', stat: 'Stat', any: 'Toutes', fut: 'Montrer le contenu pas encore ouvert', more: 'Voir plus d’objets', none: 'Aucun objet ne correspond. Élargis les filtres.', soon: 'pas encore ouvert', fx: 'effet spécial', nofx: 'effet spécial pas simulé', dps: 'DPS', cmp: 'Simuler ces objets', zero: 'Remettre à zéro', tank: 'Tank, {x}',
    talp: 'Clique pour ajouter un point, clic droit pour en retirer un.', sheet: 'Fiche', sheeton: 'avec buffs de raid', sheetoff: 'sans buffs de raid', vs: 'Écart avec « {x} »', sum: 'Total de l’équipement', nosum: 'Aucun objet équipé.', wait: 'La fiche complète s’affiche après la première simulation.', ilvl: 'Niveau d’objet moyen', sets: 'Sets', pcs: ['pièce', 'pièces'], mute: 'Le moteur ne simule ni les soins ni la menace. Ta fiche, tes sets et le partage fonctionnent.', mutes: 'La simulation existe pour les spécialisations DPS. Choisis ici les buffs pris en compte dans la fiche.', empty: 'Ajoute des objets, ou simule tel quel.', detail: 'Voir le détail',
    save: 'Enregistrer', name: 'Nom du build', mine: 'Mes builds', share: 'Copier le lien', copied: 'Lien copié.', nocopy: 'Copie l’adresse de la page : elle contient ton build.', del: 'Supprimer {x}', open: 'Ouvrir {x}', cmpb: 'Comparer mes builds', cmpp: 'DPS par rapport au build affiché, dans les mêmes conditions.', nostore: 'Ton navigateur refuse l’enregistrement. Utilise le lien.', full: 'Tu as déjà {n} builds, toutes classes comprises. Supprime-en un pour enregistrer celui-ci.', where: 'Enregistrés sur cet appareil.', login: 'Connecte-toi avec Battle.net', login2: 'pour les retrouver partout.', acc: 'Enregistrés sur ton compte Battle.net.', some: 'Compte Battle.net : {n} builds au plus. Les autres restent sur cet appareil.', fail: 'Ton compte ne répond pas. Le build est gardé sur cet appareil.', faild: 'Ton compte ne répond pas. Réessaie de supprimer plus tard.', bad: 'Ce lien de build est illisible.',
    r: { hp: 'Vie', mana: 'Mana', str: 'Force', agi: 'Agilité', sta: 'Endurance', int: 'Intelligence', spi: 'Esprit', ap: 'Puissance d’attaque', rap: 'Puissance à distance', sp: 'Puissance des sorts', heal: 'Puissance de soins', mp5: 'Mana / 5 s', hit: 'Toucher', crit: 'Critique', haste: 'Hâte', exp: 'Expertise', arm: 'Armure', def: 'Défense', dodge: 'Esquive', parry: 'Parade', block: 'Blocage', bv: 'Valeur de blocage' }
  } : {
    other: 'Change spec', tabs: ['Gear', 'Talents', 'Simulation'], bare: 'Remove everything', ref: 'Put the reference gear on', gear_p: 'Pick a slot, then an item from the list.', best: 'Tested', all: 'All', show: 'Items', from: 'Source', stat: 'Stat', any: 'All', fut: 'Show content that is not open yet', more: 'Show more items', none: 'No item matches. Widen the filters.', soon: 'not open yet', fx: 'special effect', nofx: 'special effect not simulated', dps: 'DPS', cmp: 'Simulate these items', zero: 'Reset', tank: 'Tank, {x}',
    talp: 'Click to add a point, right-click to take one back.', sheet: 'Character sheet', sheeton: 'with raid buffs', sheetoff: 'without raid buffs', vs: 'Gap with “{x}”', sum: 'Gear total', nosum: 'No item equipped.', wait: 'The full sheet shows up after the first simulation.', ilvl: 'Average item level', sets: 'Sets', pcs: ['piece', 'pieces'], mute: 'The engine simulates neither healing nor threat. Your sheet, sets and sharing work.', mutes: 'Simulation exists for DPS specs. Choose here the buffs counted in the sheet.', empty: 'Add items, or simulate as is.', detail: 'See the details',
    save: 'Save', name: 'Build name', mine: 'My builds', share: 'Copy the link', copied: 'Link copied.', nocopy: 'Copy the page address: it holds your build.', del: 'Delete {x}', open: 'Open {x}', cmpb: 'Compare my builds', cmpp: 'DPS against the build on screen, under the same conditions.', nostore: 'Your browser refuses to save. Use the link.', full: 'You already have {n} builds across all classes. Delete one to save this one.', where: 'Saved on this device.', login: 'Log in with Battle.net', login2: 'to find them everywhere.', acc: 'Saved on your Battle.net account.', some: 'Battle.net account: {n} builds at most. The others stay on this device.', fail: 'Your account does not answer. The build is kept on this device.', faild: 'Your account does not answer. Try deleting again later.', bad: 'This build link cannot be read.',
    r: { hp: 'Health', mana: 'Mana', str: 'Strength', agi: 'Agility', sta: 'Stamina', int: 'Intellect', spi: 'Spirit', ap: 'Attack power', rap: 'Ranged attack power', sp: 'Spell power', heal: 'Healing power', mp5: 'Mana / 5 s', hit: 'Hit', crit: 'Crit', haste: 'Haste', exp: 'Expertise', arm: 'Armor', def: 'Defense', dodge: 'Dodge', parry: 'Parry', block: 'Block', bv: 'Block value' }
  };
  if (CRAFT) { T.changeb = T.change = K.other; T.gear_p = K.gear_p; T.talp = matchMedia('(hover: none)').matches ? (fr ? 'Touche un talent pour ajouter un point. Au maximum, il revient à zéro.' : 'Tap a talent to add a point. At its maximum, it goes back to zero.') : K.talp; T.cmp = T.cmpb = K.cmp; }
  const LEFT = [0, 1, 2, 3, 4, 5, 6, 7], RIGHT = [8, 9, 10, 11, 12, 13, 14, 15, 16], BLOCK = 125, NCMP = 1000, NW = 2000;
  const FIGHT = { dur: 180, tgt: 1, buffs: 1, cons: 1, n: 3000 };
  let ITEMS = null, NAMES = null, CI = null, S = null, run = 0;
  const cache = {};
  const jget = (u) => cache[u] = cache[u] || fetch(u).then((r) => { if (!r.ok) throw new Error(u); return r.json(); }).catch((e) => { delete cache[u]; throw e; });
  const say = (t, bad) => { msg.innerHTML = t || ''; msg.classList.toggle('is-bad', !!bad); };
  const clsOf = (id) => id.replace(/^max_/, '').split('_')[0];      // mage_fire_x and max_mage_fire are both mages
  const copy = (o) => JSON.parse(JSON.stringify(o));
  const buildName = (b) => b.name + (b.preset && b.preset !== 'Default' ? ' · ' + b.preset : '');
  const flag = (id) => (ITEMS.i[id] || [0, 0, 0])[2];           // 1 two-hander, 2 unique, 4 shield, 8 held in the off hand

  /* ---------- starting points ---------- */
  async function classData(cls) {
    const [data, own, items, names, craft] = await Promise.all([jget(root + 'assets/data/wow-char/' + cls + '.' + lang + '.json?v=' + D.vc), jget(root + 'assets/data/wow-sim/' + cls + '.' + lang + '.json?v=' + D.vs), jget(root + 'assets/data/wow-char/items.json?v=' + D.vc), jget(root + 'assets/data/wow-sim/names.' + lang + '.json?v=' + D.vs)].concat(CRAFT ? jget(root + 'assets/data/wow-sim/craft.' + lang + '.json?v=' + D.vk) : []));
    ITEMS = items; NAMES = names; CI = craft;
    own.by = own.by || new Map(own.items.map((r) => [r[0], r]));
    own.low = own.low || own.items.map((r) => bare(r[1] + ' ' + (r[6] || '')));
    for (const b of data.builds) b.ranks = b.ranks || M.split(data.trees, b.talents);
    return { data, own };
  }
  const gone = (my, t) => { if (my === run) { show(false); say(t, true); } };

  async function openChar(region, slug, push) {
    const my = ++run; say(T.load);
    let c, k;
    try { const r = await fetch(B.api + '/char?' + new URLSearchParams({ region, slug, lang })); c = await r.json(); if (!r.ok) throw c.error; }
    catch (e) { return gone(my, esc(T.e[e] || (typeof e === 'string' ? T.e.other : T.e.network))); }
    if (my !== run) return;
    const cls = M.CLS[c.cls], q = '?' + new URLSearchParams({ region, c: c.slug });
    if (c.level < 60) {
      show(false); say(esc(T.low.replace('{n}', c.name + ' ' + c.surname).replace('{l}', c.level)) + ' <a href="' + root + 'wow-forever/mon-personnage/' + esc(q) + '">' + T.low_a + '</a> ' + T.low_b);
      $$('.sm-cls').forEach((x) => x.classList.toggle('is-mine', x.dataset.cls === cls)); return;
    }
    try { k = await classData(cls); } catch (e) { return gone(my, T.e.network); }
    if (my !== run) return;
    const { data, own } = k, tal = M.ranks(data.trees, c.groups.find((g) => g.active) || c.groups[0]), pts = tal.map((t) => t.reduce((a, b) => a + b, 0)), tree = pts.indexOf(Math.max(...pts)), dps = CRAFT || data.trees[tree].role === 'dps';
    const gear = M.readGear(c.items, ITEMS).map((g) => g && { id: g.id, name: g.name, qn: g.qn, icon: g.icon, lv: g.lv, fl: g.fl, known: g.known, sfx: g.sfx, ench: g.ench ? { id: g.ench.id, text: g.ench.text } : null });
    const two = !!(gear[14] && gear[14].fl & 1), score = (b) => M.apart(b.ranks, tal) + (b.two !== two ? 12 : 0), build = [...data.builds].sort((a, b) => score(a) - score(b))[0];
    start({ c, data, own, build, tree, mine: dps ? tal : null, gear, tal: copy(dps ? tal : build.ranks), race: M.RACE[c.race.id] || 'Human', prof: c.profs.map((x) => M.PROF[x.id]).filter(Boolean), note: dps ? '' : T.heal.replace('{x}', buildName(build)) }, push && q);
  }

  async function openBuild(id, push) {
    const my = ++run; let k; say(T.loadb);
    try { k = await classData(clsOf(id)); } catch (e) { return gone(my, T.e.network); }
    if (my !== run) return;
    const { data, own } = k, of = data.builds.filter((b) => b.spec === id), build = data.builds.find((b) => b.id === id) || of.find((b) => b.best) || of[0] || data.builds.find((b) => b.best) || data.builds[0];
    start({ c: null, data, own, build, mine: null, gear: refGear(build, own, data), tal: copy(build.ranks), race: build.req.raid.parties[0].players[0].race.replace('Race', ''), prof: null, note: '' }, push && '?build=' + build.id);
  }

  /* ---------- Builder Craft: a spec to start from, a build in the address ---------- */
  const mute = () => CRAFT && !SPECS[S.data.cls][S.tree][1];                 // healers and tanks: no simulation, the sheet only
  const refBuild = (data, cls, t) => { const of = data.builds.filter((b) => b.spec === SPECS[cls][t][1]); return of.find((b) => b.best) || of[0] || data.builds.find((b) => b.best) || data.builds[0]; };
  const raceOf = (b) => b.req.raid.parties[0].players[0].race.replace('Race', '');
  async function openCraft(cls, t, zero, push) {
    const my = ++run; let k; say(T.loadb);
    try { k = await classData(cls); } catch (e) { return gone(my, T.e.network); }
    if (my !== run) return;
    const { data, own } = k, sp = SPECS[cls][t], build = refBuild(data, cls, t), none = M.split(data.trees, '');
    start({ c: null, data, own, build, tree: t, mine: null, gear: zero || !sp[1] ? Array(17).fill(null) : refGear(build, own, data), tal: zero ? none : sp[1] ? copy(build.ranks) : sp[4].length ? M.split(data.trees, sp[4][0][1]) : none, race: raceOf(build), prof: null, note: '' }, push);
  }
  // class.tree~build~race~talents~id.enchant.suffix,...~length.targets.buffs.consumables.fights
  const enc = () => [S.data.cls + '.' + S.tree, S.build.id, S.race, M.join(S.tal), S.gear.map((g) => g ? [g.id, g.ench ? g.ench.id : '', g.sfx || ''].join('.').replace(/\.+$/, '') : '').join(',').replace(/,+$/, ''), [S.fight.dur, S.fight.tgt, S.fight.buffs, S.fight.cons, S.fight.n].join('.')].join('~');
  const codeOk = (k) => { const m = /^([a-z]+)\.([0-2])~\w+~\w+~[\d-]*~[\d.,]*~[\d.]+$/.exec(k); return m && SPECS[m[1]] ? m : null; };
  function dec(k, data, own) {
    const [a, b, race, tal, gear, f] = k.split('~'), [cls, t] = a.split('.'), num = f.split('.').map(Number), pick = (l, v) => l.includes(v) ? v : l[0];
    const build = data.builds.find((x) => x.id === b) || refBuild(data, cls, +t), r = M.split(data.trees, tal), l = gear.split(',');
    const at = { tree: +t, build, race: RACES.some((x) => x[0] === race && x[2].includes(cls)) ? race : raceOf(build), tal: legal(r, data.trees) ? r : M.split(data.trees, ''), fight: { dur: pick([180, 60, 120, 300], num[0]), tgt: pick([1, 3, 5], num[1]), buffs: num[2] ? 1 : 0, cons: num[3] ? 1 : 0, n: pick([3000, 1000, 10000], num[4]) } };
    at.gear = Array.from({ length: 17 }, (_, i) => { const [id, e, x] = (l[i] || '').split('.').map(Number), o = own.by.get(id); if (!id || !ITEMS.i[id] || o && o[2] !== TYPE[i]) return null; const g = make(id, i, own, data); if (e && data.ench[e + ':' + TYPE[i]]) g.ench = { id: e }; if (x) g.sfx = x; return g; });
    if (at.gear[14] && at.gear[14].fl & 1) at.gear[15] = null;
    return at;
  }
  async function openCode(k, push) {
    const my = ++run, m = codeOk(k); let d; if (!m) return gone(my, K.bad); say(T.loadb);
    try { d = await classData(m[1]); } catch (e) { return gone(my, T.e.network); }
    if (my !== run) return;
    start(Object.assign({ c: null, data: d.data, own: d.own, mine: null, prof: null, note: '' }, dec(k, d.data, d.own)), push);
  }
  const link = () => location.pathname + '#b=' + enc(), sync = () => { if (CRAFT && S && !S.c) history.replaceState(null, '', link()); };
  // saved builds: { n: name, k: code, d: DPS, s: 1 once on the account }. The account keeps them in its state, next to the goals of "Mon personnage" (wow-character.js, which leaves them alone)
  const MAX = 10, idOf = (x) => x.k.split('.')[0] + '|' + x.n;
  const store = { get() { try { return JSON.parse(localStorage.getItem('bm-craft') || '[]').filter((x) => x && codeOk(x.k || '')); } catch (e) { return []; } }, set(l) { try { localStorage.setItem('bm-craft', JSON.stringify(l)); return true; } catch (e) { return false; } } };
  // The account decides: a build that was on it and no longer is was deleted on another device. A build it has never seen is added, under another name if that one is taken.
  // op: { up: build } just saved here, { del: build } to delete. Calls run one after the other; resolves to false if the account did not answer.
  let queue = Promise.resolve(true);
  const sync1 = (op, first) => queue = queue.then(async () => {
    if (!B.token()) return true;
    try {
      let me = first; if (!me) { const r = await B.call('/me'); if (!r.ok) return false; me = await r.json(); }
      const st = me.state || {}, was = JSON.stringify(st.builds || []), gone = op.del && idOf(op.del), up = op.up && idOf(op.up);
      const acc = (Array.isArray(st.builds) ? st.builds : []).filter((x) => x && typeof x.n === 'string' && typeof x.k === 'string' && codeOk(x.k) && idOf(x) !== gone).map((x) => ({ n: x.n.slice(0, 60), k: x.k, d: +x.d || 0 })), rest = [];
      for (const x of store.get().reverse()) {
        if (x.s && idOf(x) !== up || idOf(x) === gone) continue;
        const i = acc.findIndex((y) => idOf(y) === idOf(x)), y = { n: x.n, k: x.k, d: x.d };
        if (i >= 0 && (idOf(x) === up || acc[i].k === x.k)) { acc[i] = y; continue; }
        if (acc.length >= MAX) { rest.unshift(x); continue; }
        for (let n = 2; acc.some((z) => idOf(z) === idOf(y)); n++) y.n = x.n + ' (' + n + ')';
        acc.unshift(y);
      }
      if (JSON.stringify(acc) !== was) { const r = await B.call('/me', { method: 'PUT', body: JSON.stringify({ state: Object.assign({}, st, { builds: acc }) }) }); if (!r.ok) return false; }
      store.set(rest.concat(acc.map((x) => Object.assign({ s: 1 }, x)))); return true;
    } catch (e) { return false; }
  });
  const redraw = (note) => { if (S) { paintBuilds(false, note); } paintMine(); };

  const refItems = (b) => b.req.raid.parties[0].players[0].equipment.items;
  function refGear(build, own, data) {
    const l = refItems(build);
    return Array.from({ length: 17 }, (_, i) => { const r = l[i]; if (!r || !r.id) return null; const g = make(r.id, i, own, data); if (r.enchant) g.ench = { id: r.enchant }; if (r.randomSuffix) g.sfx = r.randomSuffix; return g; });
  }
  function make(id, i, own, data) {
    const m = ITEMS.i[id] || ['', 0, 0], r = own.by.get(id); let name = r && r[1], q = r && r[3];
    if (!r) for (const s of Object.values(data.specs)) for (const l of Object.values(s.bis)) { const x = l.find((y) => y[0] === id); if (x) { name = x[1]; q = x[2]; } }
    return { id, name: name || (NAMES.i[id] || ['#' + id])[0], qn: q == null ? 3 : q, icon: m[0] || M.BLANK[i], lv: m[1], fl: m[2], known: !!ITEMS.i[id], sfx: 0, ench: null };
  }

  function start(o, url) {
    S = Object.assign({ fight: Object.assign({}, FIGHT, touch ? { n: 1000 } : null), sel: CRAFT && !o.gear.some(Boolean) ? 14 : 0, res: null, runs: [], base: null, cmp: {}, w: null, q: '', prog: null, busy: null }, o);
    S.home = copy(S.gear);
    if (CRAFT) {
      S.pf = { view: 'best', src: '', stat: '', fut: false, n: 24 }; S.tab = 0; S.built = {};
      if (url === true) history.pushState(null, '', link()); else if (url) history.pushState(null, '', url); else sync();
    } else if (url) history.pushState(null, '', url);
    say(''); show(true); paint();
    if (touch) return;
    if (mute() || CRAFT && !S.gear.some(Boolean)) Engine.start().then(() => S && sheet(), failed); else go();
  }
  function show(on) { door.hidden = on; about.hidden = on; bench.hidden = !on; bar.hidden = true; if (on) scrollTo({ top: 0, behavior: 'instant' }); else { S = null; bench.innerHTML = ''; } }

  /* ---------- the request ---------- */
  const TYPE = M.TYPE;
  const enchOf = (id, i) => S.data.ench[id + ':' + TYPE[i]];
  const isTwo = () => !!(S.gear[14] && S.gear[14].fl & 1);
  const side = () => (RACES.find((r) => r[0] === S.race) || [0, 0, 0, 1])[3];
  const snap = () => copy({ gear: S.gear, tal: S.tal, race: S.race, build: S.build.id, fight: S.fight });
  const state = () => JSON.stringify([S.gear.map((g) => g && [g.id, g.sfx, g.ench && g.ench.id]), M.join(S.tal), S.race, S.build.id, S.fight]);
  const conditions = () => JSON.stringify([S.gear.map((g) => g && [g.id, g.sfx, g.ench && g.ench.id]), M.join(S.tal), S.race, S.build.id, Object.assign({}, S.fight, { n: 0 })]);

  // can this enchant go on an item with these flags? 1 two-handers, 2 shields, 4 staves, 5 held in the off hand
  function fits(id, i, fl) {
    const r = S.own.ench[id + ':' + TYPE[i]]; if (!r) return false; const k = r[0];
    return k === 1 || k === 4 ? i === 14 && !!(fl & 1) : k === 2 ? i === 15 && !!(fl & 4) : k === 5 ? i === 15 && !!(fl & 8) : !(i === 15 && fl & 12);
  }
  // a new item takes the enchant of the one it replaces when it can
  const keepEnch = (g, i, fl) => g && g.ench && fits(g.ench.id, i, fl) ? g.ench : null;

  // ch: { items: {slot: id}, stat: [stat indexes], at: another whole build }
  function request(n, seed, ch) {
    ch = ch || {};
    const X = ch.at || S, q = copy(X.build.req), p = q.raid.parties[0].players[0], f = S.fight, ref = refItems(X.build);
    p.race = 'Race' + X.race;
    p.equipment = { items: X.gear.map((g, i) => {
      const it = ch.items && ch.items[i], o = {}; let e;
      if (it) { o.id = it; e = keepEnch(g, i, flag(it)); } else if (g && g.known) { o.id = g.id; if (g.sfx) o.randomSuffix = g.sfx; e = g.ench && enchOf(g.ench.id, i) ? g.ench : null; } else return o;
      if (e) o.enchant = e.id;
      return o;
    }) };
    if (ch.items && ch.items[14] && flag(ch.items[14]) & 1) p.equipment.items[15] = {};
    p.talentsString = M.join(X.tal);
    if (S.prof) {
      p.profession1 = S.prof[0] || 'ProfessionUnknown'; p.profession2 = S.prof[1] || 'ProfessionUnknown';
      if (!S.prof.includes('Engineering') && p.consumables) delete p.consumables.explosiveId;
    }
    if (S.prof || [14, 15].some((i) => (p.equipment.items[i].id || 0) !== ((ref[i] || {}).id || 0))) { p.enableItemSwap = false; delete p.itemSwap; }
    if (!f.buffs) { q.raid.buffs = {}; q.raid.debuffs = {}; q.raid.parties[0].buffs = {}; p.buffs = {}; }
    if (!f.cons && p.consumables) { const c = p.consumables; p.consumables = {}; for (const k of ['mhWeaponImbueId', 'ohWeaponImbueId']) if (c[k]) p.consumables[k] = c[k]; }     // poisons and the like are abilities
    if (ch.stat) { p.bonusStats = p.bonusStats || { apiVersion: 4 }; p.bonusStats.stats = (p.bonusStats.stats || Array(40).fill(0)).slice(); for (const i of ch.stat) p.bonusStats.stats[i] += 40; }
    q.encounter.duration = f.dur;
    q.encounter.targets = Array.from({ length: f.tgt }, () => copy(q.encounter.targets[0]));
    q.simOptions = { iterations: n, randomSeed: String(seed) };
    return q;
  }
  const blocks = (n, ch, o) => Array.from({ length: Math.ceil(n / BLOCK) }, (_, i) => Object.assign({ req: request(BLOCK, 101 + i * 7919, ch) }, o));

  /* ---------- running ---------- */
  function merge(a, r) {                           // blocks of equal size: mean of the means, squares for the spread
    const d = r.raidMetrics.dps, p = r.raidMetrics.parties[0].players[0];
    a.k++; a.s += d.avg; a.s2 += d.stdev ** 2 + d.avg ** 2; a.n = a.k * BLOCK; a.time += BLOCK * (r.avgIterationDuration || S.fight.dur);
    a.mean = a.s / a.k; a.sem = Math.sqrt(Math.max(0, a.s2 / a.k - a.mean ** 2) / a.n);
    a.min = Math.min(a.min, d.min); a.max = Math.max(a.max, d.max); a.oom += p.secondsOomAvg || 0;
    for (const [k, v] of Object.entries(d.hist || {})) a.hist[k] = (a.hist[k] || 0) + v;
    const add = (key, x, t) => { const o = a.src[key] = a.src[key] || Object.assign({ dmg: 0, casts: 0, hit: 0, crit: 0 }, x); for (const y of t) { o.dmg += y.damage || 0; o.casts += y.casts || 0; const c = (y.crits || 0) + (y.critTicks || 0); o.crit += c; o.hit += c + (y.hits || 0) + (y.ticks || 0) + (y.glances || 0) + (y.blocks || 0); } };
    for (const x of p.actions || []) if ((x.targets || []).some((t) => t.damage)) { const o = source(x.id); add(o.name, o, x.targets); }
    for (const pet of p.pets || []) for (const x of pet.actions || []) if ((x.targets || []).some((t) => t.damage)) add('pet:' + pet.name, { name: T.pet.replace('{x}', pet.name), icon: 'ability_hunter_beasttaming', pet: 1 }, x.targets);
    return a;
  }
  function source(id) {
    if (id.spellId === 75) return { name: T.shot, icon: 'ability_marksmanship', auto: 1 };
    if (id.spellId) { const n = NAMES.s[id.spellId]; return { name: n ? n[0] : '#' + id.spellId, icon: n && n[1] || 'inv_misc_gear_01', href: wh('spell', id.spellId) }; }
    if (id.itemId) { const n = NAMES.i[id.itemId]; return { name: n ? n[0] : '#' + id.itemId, icon: n && n[1] || (ITEMS.i[id.itemId] || [])[0], href: wh('item', id.itemId) }; }
    if (id.otherId === 'OtherActionAttack') { const t = id.tag; return { name: t === 14 ? T.main : t === 15 ? T.offh : t === 16 ? T.shot : (NAMES.s[t] || [T.extra])[0], icon: t === 16 ? 'ability_marksmanship' : 'inv_sword_04', auto: 1 }; }
    if (id.otherId === 'OtherActionShoot') return { name: T.wand, icon: 'ability_shootwand', auto: 1 };
    return { name: (id.otherId || '?').replace('OtherAction', ''), icon: '' };
  }

  async function engine() { if (!Engine.pool) { S.prog = { t: T.engine, p: 0 }; paintStage(); } await Engine.start(); }
  function failed(e) { console.error(e); if (!S) return; S.prog = S.live = S.busy = null; S.err = Engine.pool ? T.err + e.message : T.noengine; paintStage(); paintSlot(); paintWeights(); }
  function halt() { run++; if (S) { clearTimeout(S.wait); S.prog = S.live = S.busy = null; } }

  async function go() {
    halt();
    if (mute()) return sheet();
    const key = state(), old = S.runs.find((r) => r.key === key);
    S.err = null;
    if (old) { S.res = old; paintResults(); return; }
    const my = run, s = S, alive = () => my === run && S === s, at = snap();
    S.prog = { t: '', p: 0 }; paintStage(); paintSlot(); paintWeights();
    try {
      await engine(); if (!alive()) return; if (CRAFT && !s.sheet) sheet();
      const a = { k: 0, n: 0, s: 0, s2: 0, time: 0, oom: 0, min: 1e9, max: 0, hist: {}, src: {} }, jobs = blocks(at.fight.n, null, { must: 1, keep: 1 });
      s.live = a; s.prog = { t: '', p: 0 };
      await Engine.all(jobs, alive, (j) => { merge(a, j.res); j.res = null; s.prog.p = a.k / jobs.length; stageSoon(); });
      if (!alive()) return;
      const r = { key, at, a, label: s.runs.length ? label((s.res || s.runs[0]).at, at) : T.start };
      r.sh = s.sheet; s.runs.push(r); if (s.runs.length > 12) s.runs.splice(s.runs[0] === s.base ? 1 : 0, 1);
      s.base = s.base || r; s.res = r; s.live = s.prog = null;
      paintResults();
    } catch (e) { if (alive()) failed(e); }
  }

  // what changed between two states, in a few words
  function label(x, y) {
    const out = [], f = x.fight, g = y.fight, d = [];
    for (let i = 0; i < 17; i++) { const a = x.gear[i], b = y.gear[i]; if ((a && a.id) !== (b && b.id)) d.push(b ? b.name : T.slots[i] + ' : ' + T.empty.toLowerCase()); }
    if (d.length) out.push(d.length < 3 ? d.join(' + ') : d.length + ' ' + T.l.gear);
    const e = x.gear.filter((a, i) => { const b = y.gear[i]; return a && b && a.id === b.id && (a.ench && a.ench.id) !== (b.ench && b.ench.id); }).length;
    if (e) out.push(T.l.ench + (e > 1 ? ' × ' + e : ''));
    if (x.build !== y.build) out.push(buildName(S.data.builds.find((b) => b.id === y.build)));
    if (M.join(x.tal) !== M.join(y.tal)) out.push(T.l.tal);
    if (x.race !== y.race) out.push((RACES.find((r) => r[0] === y.race) || [0, y.race])[1]);
    if (f.dur !== g.dur) out.push(g.dur + ' s');
    if (f.tgt !== g.tgt) out.push(g.tgt + ' ' + T.l.tg[+(g.tgt > 1)]);
    if (f.buffs !== g.buffs) out.push(g.buffs ? T.l.buff : T.l.nobuff);
    if (f.cons !== g.cons) out.push(g.cons ? T.l.cons : T.l.nocons);
    if (f.n !== g.n) out.push(nf(g.n) + ' ' + T.l.fights);
    const s = out.join(', ') || T.start; return s[0].toUpperCase() + s.slice(1);
  }

  // after a change: the figure on screen is marked as old, and on a computer the next run starts by itself
  function changed(ms) {
    halt(); S.err = null;
    paintSet(); paintStage(); paintGear(); paintSlot(); paintWeights(); paintTalents();
    if (CRAFT) { sync(); sheet(); paintBuilds(); if (mute() || !S.gear.some(Boolean)) return; }
    if (!touch || S.runs.some((r) => r.key === state())) S.wait = setTimeout(() => S && go(), ms || 350);
  }
  function restore(r) { const a = copy(r.at); halt(); S.gear = a.gear; S.tal = a.tal; S.race = a.race; S.fight = a.fight; S.build = S.data.builds.find((b) => b.id === a.build); S.res = r; S.err = null; paintHead(); paintSet(); paintResults(); paintTalents(); if (CRAFT) { sync(); sheet(); paintBuilds(); } }

  // gains of a list of changes against the current state, same seeds on both sides; gives the smallest gap that means something
  async function compare(list, n, kind, each) {
    halt();
    const my = run, s = S, alive = () => my === run && S === s;
    s.busy = kind; s.err = null; paintStage(); paintSlot(); paintWeights();
    try {
      await engine(); if (!alive()) return; s.prog = null; paintStage();
      const sum = new Map(), k = Math.ceil(n / BLOCK), jobs = [...blocks(n, null, { o: 'base', must: 1 }), ...list.flatMap((x) => blocks(n, x.ch, { o: x }))];
      let done = 0;
      await Engine.all(jobs, alive, (j) => {
        done++; $$('.sm-fill').forEach((e) => { e.style.transform = 'scaleX(' + done / jobs.length + ')'; });
        if (j.dps == null) return;
        const x = sum.get(j.o) || { s: 0, k: 0, sd: 0 }; x.s += j.dps; x.k++; x.sd += j.sd; sum.set(j.o, x);
      });
      if (!alive()) return;
      const b = sum.get('base'); s.busy = null;
      for (const x of list) { const y = sum.get(x); if (y && y.k === k) each(x, (y.s - b.s) / k); }
      return Math.max(1.5, 1.6 * (b.sd / k) / Math.sqrt(n));
    } catch (e) { if (alive()) failed(e); }
  }
  async function cmpSlot() {
    const i = S.sel, s = S, st = conditions(), l = options(i).slice(0, CRAFT ? 24 : 16).filter((x) => !x.on && !x.dup).map((x) => ({ id: x.id, ch: { items: { [i]: x.id } } })), out = {};
    const thr = await compare(l, NCMP, 'slot', (x, v) => { out[x.id] = v; });
    if (S !== s || thr == null) return;
    if (S.cmp.st !== st) S.cmp = { st, best: {} };
    S.cmp.thr = thr; S.cmp[i] = Object.assign(S.cmp[i] || {}, out);
    const b = Math.max(0, ...Object.values(S.cmp[i])); S.cmp.best[i] = b >= thr ? b : 0;
    paintStage(); paintGear(); paintSlot(); paintWeights();
  }
  async function weights() {
    const s = S, st = conditions(), v = {}, thr = await compare(S.data.specs[S.build.spec].stats.map((x) => ({ id: x[0], ch: { stat: x[2] } })), NW, 'w', (x, g) => { v[x.id] = g; });
    if (S !== s || thr == null) return;
    S.w = { st, v, thr }; paintStage(); paintWeights(); paintSlot();
  }

  /* ---------- drawing ---------- */
  const seg = (k, l, opts) => '<fieldset class="sm-seg"><legend>' + l + '</legend><div>' + opts.map(([v, t]) => '<label><input type="radio" name="sm-' + k + '" data-f="' + k + '" value="' + v + '"' + (S.fight[k] === v ? ' checked' : '') + '><span>' + t + '</span></label>').join('') + '</div></fieldset>';
  const diff = (g, h) => (g && g.id) !== (h && h.id) || (g && g.ench && g.ench.id) !== (h && h.ench && h.ench.id);

  function paint() {
    const c = S.c, d = S.data;
    box.style.setProperty('--cc', d.color);
    if (CRAFT) return paintCraft();
    bench.innerHTML = '<header class="sm-head"><img src="' + ico('classicon_' + d.cls) + '" alt="" width="64" height="64"><div><h1></h1><p></p></div>'
      + '<div class="sm-acts">' + (c ? '<a class="mc-btn is-sm" href="' + root + 'wow-forever/mon-personnage/?' + esc(new URLSearchParams({ region: c.region, c: c.slug })) + '">' + T.full + '</a>' : '') + '<button type="button" class="mc-btn is-sm" data-a="change">' + (c ? T.change : T.changeb) + '</button></div></header>'
      + '<p class="sm-note" id="smNote"></p><form class="sm-set" id="smSet"></form><section class="sm-stage" id="smStage"></section>'
      + '<div class="sm-two"><section id="smGear"></section><aside class="sm-slot" id="smSlot"></aside></div>'
      + '<div class="sm-two is-res"><section id="smDmg"></section><section id="smW"></section></div><section id="smTal"></section>';
    paintHead(); paintSet(); paintResults(); paintTalents(); spy();
  }
  function paintHead() {
    const c = S.c, b = S.build;
    if (CRAFT) {
      const n = SPECS[S.data.cls][S.tree][3];
      $('.sm-head h1').textContent = fr ? S.data.name + ' ' + n : n + ' ' + S.data.name; $('.sm-head p').textContent = (c ? c.name + ' ' + c.surname + ' · ' : '') + T.lvl + ' 60';
      $('#crRace').innerHTML = raceSel(); return;
    }
    $('.sm-head h1').textContent = c ? c.name + ' ' + c.surname : b.name;
    $('.sm-head p').textContent = c ? [c.race.name, S.data.name, T.lvl + ' ' + c.level].join(' · ') : T.frombuild + (b.preset && b.preset !== 'Default' ? ' · ' + b.preset : '');
    $('#smNote').textContent = S.note; $('#smNote').hidden = !S.note;
  }
  const raceSel = () => '<label class="sm-sel"><span>' + T.race + '</span><select data-s="race">' + RACES.filter((r) => r[2].includes(S.data.cls) || r[0] === S.race).map((r) => '<option value="' + r[0] + '"' + (r[0] === S.race ? ' selected' : '') + '>' + esc(r[1]) + '</option>').join('') + '</select></label>';
  function paintSet() {
    const d = S.data;
    if (mute()) { $('#smSet').innerHTML = seg('buffs', T.buffs, [[1, T.on], [0, T.off]]) + seg('cons', T.cons, [[1, T.on], [0, T.off]]); return; }
    $('#smSet').innerHTML = '<label class="sm-sel is-b"><span>' + T.build + ' <small>(' + T.build_p + ')</small></span><select data-s="build">' + d.builds.map((b) => '<option value="' + b.id + '"' + (b === S.build ? ' selected' : '') + '>' + esc(buildName(b)) + '</option>').join('') + '</select></label>'
      + (CRAFT ? '' : raceSel()) + seg('dur', T.dur, [60, 120, 180, 300].map((v) => [v, v + ' s'])) + seg('tgt', T.tgt, [1, 3, 5].map((v) => [v, v])) + seg('buffs', T.buffs, [[1, T.on], [0, T.off]]) + seg('cons', T.cons, [[1, T.on], [0, T.off]]) + seg('n', T.its, [1000, 3000, 10000].map((v) => [v, nf(v)]));
  }

  let tick = 0;
  const stageSoon = () => { if (!tick) tick = requestAnimationFrame(() => { tick = 0; if (S) paintStage(); }); };
  const gap = (a, b) => { const d = a.mean - b.mean; return { d, sure: Math.abs(d) > 2 * Math.sqrt(a.sem ** 2 + b.sem ** 2) }; };
  const tone = (g) => g && g.sure ? g.d > 0 ? ' up' : ' down' : '';

  function paintStage() {
    if (mute()) return paintDps();
    const el = $('#smStage'); if (!el) return;
    const live = S.live && S.live.k ? S.live : null, r = S.res, a = live || (r && r.a), b = S.base && (live || S.base !== r) ? S.base : null, stale = !live && r && r.key !== state(), P = S.prog, on = P || S.busy, g = a && b ? gap(a, b.a) : null;
    // the parts that a running simulation does not change are left alone, so that a button never disappears under the pointer
    if (!$('.sm-main', el)) el.innerHTML = '<div class="sm-main"><p class="sm-dps"></p><p class="sm-gap"></p><div class="sm-go"><button type="button" class="mc-btn is-main"></button><span class="sm-prog" role="status"></span></div><p class="mc-msg is-bad" role="alert"></p><p class="sm-oom"></p></div><div class="sm-graph"></div><div class="sm-runs"></div>';
    const put = (s, h) => { const e = $(s, el); if (e._h !== h) { e._h = h; e.innerHTML = h; } e.hidden = !h; return e; };
    $('.sm-main', el).classList.toggle('is-stale', !!stale);
    put('.sm-dps', '<b class="nums">' + (a ? nf(a.mean) : '—') + '</b><span>' + T.dps + (a ? '<small>' + T.sem.replace('{v}', nf(a.sem, 1)) + '</small>' : '') + '</span>');
    put('.sm-gap', g ? '<b class="nums">' + (g.sure ? sg(g.d) + ' DPS' : '≈ 0') + '</b> <span>' + (g.sure ? (g.d > 0 ? '+' : '−') + pc(100 * Math.abs(g.d) / b.a.mean, 1) + ' ' : T.same + ', ') + T.vs.replace('{x}', esc(b.label)) + '</span>' : '').className = 'sm-gap' + tone(g);
    for (const e of [$('.sm-go button', el), $('button', bar)]) { e.textContent = on ? T.stop : T.run; e.dataset.a = on ? 'stop' : 'go'; }
    put('.sm-prog', P ? P.t || pc(100 * P.p) : stale ? T.stale_r : !a && !S.err && !S.busy ? T.ready : '');
    put('.mc-msg', S.err ? esc(S.err) : ''); put('.sm-oom', a && a.oom / a.k > 1 ? T.oom.replace('{v}', nf(a.oom / a.k)) : '');
    put('.sm-graph', graph(a, b && b.a, b && b.label));
    put('.sm-runs', S.runs.length > 1 ? '<h2>' + T.runs + '</h2><ol>' + S.runs.map((x, i) => { const y = x === S.base ? null : gap(x.a, S.base.a); return '<li class="' + (x === r && !stale && !live ? 'is-on' : '') + (y ? '' : ' is-base') + '"><button type="button" data-r="' + i + '" title="' + esc(T.back) + '"><span>' + esc(x.label) + '</span><b class="nums">' + nf(x.a.mean) + '</b><em class="nums' + tone(y) + '">' + (y ? y.sure ? sg(y.d) : '≈ 0' : T.pinned) + '</em></button>' + (y ? '<button type="button" class="sm-pin" data-p="' + i + '" aria-label="' + esc(T.pin + ' : ' + x.label) + '" title="' + esc(T.pin) + '"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 18V2M5 3h10l-3 4 3 4H5"/></svg></button>' : '') + '</li>'; }).join('') + '</ol>' : '');
    $('b', bar).textContent = a ? nf(a.mean) + ' ' + T.dps : T.dps; const em = $('em', bar); em.textContent = g ? g.sure ? sg(g.d) : '≈ 0' : ''; em.className = 'nums' + tone(g);
    if (CRAFT) paintDps(a, g, stale, on, P, b);
  }

  // the fights themselves: one bar per DPS step, the baseline run as an outline
  function graph(a, b, name) {
    const W = 640, H = 190, N = 44, w = W / N, y0 = 158, rect = (i, h, c) => '<rect class="' + c + '" x="' + (i * w + 1).toFixed(1) + '" y="' + (y0 - h).toFixed(1) + '" width="' + (w - 2).toFixed(1) + '" height="' + h.toFixed(1) + '"/>';
    const axis = '<path class="ax" d="M0 ' + y0 + 'H' + W + '"/>';
    if (!a) return '<svg viewBox="0 0 ' + W + ' ' + H + '" aria-hidden="true">' + axis + Array.from({ length: N }, (_, i) => rect(i, 100 * Math.exp(-(((i - 21.5) / 8) ** 2)), 'no')).join('') + '</svg>';
    let lo = Math.min(a.min, b ? b.min : 1e9); const hi = Math.max(a.max, b ? b.max : 0), st = Math.max(5, Math.ceil((hi - lo) / (N - 2) / 5) * 5); lo = Math.floor(lo / st - (N - (hi - lo) / st) / 2) * st;
    const bins = (x) => { const o = Array(N).fill(0); let t = 0; for (const [k, v] of Object.entries(x.hist)) { o[Math.max(0, Math.min(N - 1, Math.floor((+k - lo) / st)))] += v; t += v; } return o.map((v) => v / (t || 1)); };
    const A = bins(a), Z = b && bins(b), top = Math.max(...A, ...(Z || [0])) || 1, X = (v) => Math.max(0, Math.min(W, (v - lo) / st * w)), Y = (v) => v / top * 128, at = (x) => x < 60 ? 'start' : x > W - 60 ? 'end' : 'middle';
    let line = ''; if (Z) { line = 'M0 ' + y0; Z.forEach((v, i) => { line += 'V' + (y0 - Y(v)).toFixed(1) + 'H' + ((i + 1) * w).toFixed(1); }); line += 'V' + y0; }
    const m = X(a.mean), l = X(a.min), r = X(a.max), txt = (x, y, t, c) => '<text' + (c ? ' class="' + c + '"' : '') + ' x="' + x.toFixed(1) + '" y="' + y + '" text-anchor="' + at(x) + '">' + t + '</text>';
    return '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(T.hist + ' : ' + T.worst + ' ' + nf(a.min) + ', ' + T.dps + ' ' + nf(a.mean) + ', ' + T.best + ' ' + nf(a.max)) + '">' + A.map((v, i) => v ? rect(i, Y(v), 'b') : '').join('') + (line ? '<path class="gh" d="' + line + '"/>' : '') + axis + '<path class="me" d="M' + m.toFixed(1) + ' 18V' + y0 + '"/>' + txt(m, 12, nf(a.mean), 'mt')
      + (m - l > 90 ? txt(l, 180, T.worst + ' ' + nf(a.min)) : '') + (r - m > 90 ? txt(r, 180, T.best + ' ' + nf(a.max)) : '') + '</svg><p>' + nf(a.n) + ' ' + T.l.fights + '. ' + T.histp + (b ? ' <span class="sm-gk">' + T.ghost.replace('{x}', esc(name)) + '</span>' : '') + '</p>';
  }

  function paintGear() {
    const up = S.cmp.st === conditions() ? S.cmp.best : {}, cell = (i) => {
      const g = S.gear[i], e = g && g.ench && (enchOf(g.ench.id, i) || [g.ench.text])[0];
      return '<button type="button" class="sm-c q' + (g ? g.qn : 0) + (i === S.sel ? ' is-sel' : '') + (diff(g, S.home[i]) ? ' is-mod' : '') + '" data-i="' + i + '" aria-pressed="' + (i === S.sel) + '"><img src="' + ico(g ? g.icon : M.BLANK[i]) + '" alt="" width="44" height="44"' + (g ? '' : ' class="is-no"') + '><span><small>' + T.slots[i] + '</small><b>' + esc(g ? g.name : T.empty) + '</b><em>' + esc(g && !g.known ? T.unk : e || '') + '</em></span>' + (up[i] ? '<i class="up nums">' + sg(up[i]) + '</i>' : '') + '</button>';
    };
    if (CRAFT) { $('#smGear').innerHTML = '<p class="mc-sub">' + T.gear_p + '</p><div class="sm-cells"><div>' + LEFT.map(cell).join('') + '</div><div>' + RIGHT.map(cell).join('') + '</div></div><p class="cr-links">' + (S.gear.some(Boolean) ? '<button type="button" class="sm-link" data-a="bare">' + K.bare + '</button>' : '') + (mute() ? '' : '<button type="button" class="sm-link" data-a="ref">' + K.ref + '</button>') + '</p>'; return; }
    $('#smGear').innerHTML = '<h2>' + T.gear + '</h2><p class="mc-sub">' + T.gear_p + (S.gear.some((g, i) => diff(g, S.home[i])) ? ' <button type="button" class="sm-link" data-a="home">' + T.reset + '</button>' : '') + '</p><div class="sm-cells"><div>' + LEFT.map(cell).join('') + '</div><div>' + RIGHT.map(cell).join('') + '</div></div>';
  }

  /* the slot being edited: its enchant, the tested items of the spec, a search over every item the class can wear */
  function options(i) {
    const worn = S.gear.map((g) => g && g.id), sd = side(), bis = mute() ? [] : S.data.specs[S.build.spec].bis[i === 11 ? 10 : i === 13 ? 12 : i] || [], lv = (id) => (ITEMS.i[id] || [])[1] || 0;
    const row = (id, name, q, src, href) => ({ id, name, q, src, href, on: worn[i] === id, dup: worn[i] !== id && !!(flag(id) & 2) && worn.includes(id) });
    if (CRAFT) {
      const pf = S.pf, st = pf.stat === '' ? -1 : +pf.stat, ok = (id) => { const c = CI.i[id]; return c && (pf.fut || !(c[6] & 1) || worn[i] === id) && (!pf.src || c[2].includes(pf.src)) && (st < 0 || statOf(id, st) > 0); }, by = (a, b) => (st < 0 ? 0 : statOf(b.id, st) - statOf(a.id, st)) || lv(b.id) - lv(a.id);
      if (!S.q && pf.view === 'best' && bis.length) { const l = bis.filter((r) => (!r[7] || r[7] === sd) && ok(r[0])).map((r) => row(r[0], r[1], r[2], CI.i[r[0]][3] || r[3], '')); return st < 0 ? l : l.sort(by); }
      const w = bare(S.q).split(/\s+/).filter(Boolean), out = [];
      S.own.items.forEach((r, n) => { if (r[2] === TYPE[i] && !(i === 14 && !(r[4] & 1)) && !(i === 15 && !(r[4] & 2)) && (!r[5] || r[5] === sd) && ITEMS.i[r[0]] && w.every((x) => S.own.low[n].includes(x)) && ok(r[0])) out.push(row(r[0], r[1], r[3], CI.i[r[0]][3])); });
      return out.sort(by);
    }
    if (!S.q) return bis.filter((r) => !r[7] || r[7] === sd).map((r) => row(r[0], r[1], r[2], [r[3], Array.isArray(r[4]) ? r[4][sd - 1] : r[4]].filter(Boolean).join(', '), r[5])).slice(0, 16);
    const w = bare(S.q).split(/\s+/).filter(Boolean), out = [];
    S.own.items.forEach((r, n) => { if (r[2] === TYPE[i] && !(i === 14 && !(r[4] & 1)) && !(i === 15 && !(r[4] & 2)) && (!r[5] || r[5] === sd) && w.every((x) => S.own.low[n].includes(x))) out.push(row(r[0], r[1], r[3], 'ilvl ' + (lv(r[0]) || '?'))); });
    return out.sort((a, b) => lv(b.id) - lv(a.id));
  }
  const cmpBtn = (a, on, t, wait) => '<button type="button" class="mc-btn is-sm sm-cmp" data-a="' + a + '"' + (S.busy ? ' disabled' : '') + '>' + (on ? '<i class="sm-fill"></i>' : '') + '<span>' + (on ? wait : t) + '</span></button>';

  function paintSlot(keep) {
    const el = $('#smSlot'); if (!el || !S) return;
    const i = S.sel, g = S.gear[i], shut = i === 15 && isTwo(), C = S.cmp.st === conditions() && S.cmp[i] || {}, thr = S.cmp.thr || 2, full = shut ? [] : options(i), lim = CRAFT ? S.pf.n : 16, l = full.slice(0, lim), val = (x) => x.on ? 0 : C[x.id] == null ? -1e9 : C[x.id];
    if (Object.keys(C).length) l.sort((a, b) => val(b) - val(a));
    const body = shut ? '<p class="mc-note">' + T.twoh + '</p>' : (!mute() && l.some((x) => !x.on && !x.dup) ? cmpBtn('cmp', S.busy === 'slot', S.c ? T.cmp : T.cmpb, T.cmping) : '')
      + (Object.keys(C).length ? '<p class="mc-fine">' + T.cmpn.replace('{v}', nf(thr, 1) + ' DPS') + '</p>' : '')
      + (l.length ? '<ul class="sm-list">' + l.map((x) => {
        const v = x.on ? null : C[x.id], c = v == null ? '' : v >= thr ? 'up' : v <= -thr ? 'down' : 'eq';
        return '<li class="' + (x.on ? 'is-on' : '') + '"><img src="' + ico((ITEMS.i[x.id] || [''])[0] || M.BLANK[i], 'medium') + '" alt="" width="34" height="34" loading="lazy"><div><a class="q' + x.q + '" href="' + wh('item', x.id) + '" target="_blank" rel="noopener nofollow">' + esc(x.name) + '</a><small>' + (x.href ? '<a href="' + root + x.href + '">' + esc(x.src) + '</a>' : esc((CRAFT && ITEMS.i[x.id] && ITEMS.i[x.id][1] ? 'ilvl ' + ITEMS.i[x.id][1] + (x.src ? ' · ' : '') : '') + x.src)) + '</small>' + (CRAFT ? '<small class="cr-st">' + facts(x.id) + '</small>' : '') + '</div><b class="nums ' + c + '">' + (v == null ? '' : c === 'eq' ? '≈ 0' : sg(v)) + '</b>' + (x.on || x.dup ? '<span class="sm-on">' + (x.on ? T.worn : T.uniq) + '</span>' : '<button type="button" class="mc-aim" data-put="' + x.id + '" aria-label="' + esc(T.put + ' : ' + x.name) + '">' + T.put + '</button>') + '</li>';
      }).join('') + '</ul>' : S.q || CRAFT && !shut ? '<p class="mc-note">' + (CRAFT ? K.none : T.nores) + '</p>' : '') + (CRAFT ? full.length > lim ? '<button type="button" class="mc-btn is-sm" data-a="more">' + K.more + ' (' + nf(full.length - lim) + ')</button>' : '' : full.length > 16 && S.q ? '<p class="mc-fine">' + T.more + '</p>' : '');
    if (keep) { $('.sm-opts', el).innerHTML = body; const h = $('h3', el); if (h) h.hidden = !!S.q; tips(); return; }
    const cur = g && g.ench && g.ench.id, list = g ? Object.keys(S.own.ench).filter((k) => +k.split(':')[1] === TYPE[i] && S.data.ench[k]).map((k) => +k.split(':')[0]).filter((id) => fits(id, i, g.fl)).map((id) => { const b = S.own.ench[id + ':' + TYPE[i]][1]; return [id, enchOf(id, i)[0] + (b ? ' : ' + b : '')]; }).sort((a, b) => a[1].localeCompare(b[1], lang)) : [];
    el.innerHTML = '<h2>' + T.slots[i] + '</h2>' + (g ? '<div class="mc-worn"><img class="q' + g.qn + '" src="' + ico(g.icon) + '" alt="" width="56" height="56"><div><a class="q' + g.qn + '" href="' + wh('item', g.id) + '" target="_blank" rel="noopener nofollow">' + esc(g.name) + '</a><small>' + (g.known ? g.lv ? 'ilvl ' + g.lv : '' : T.unk) + (CRAFT && CI.i[g.id] ? (CI.i[g.id][3] ? ' · ' + esc(CI.i[g.id][3]) : '') + '</small><small class="cr-st">' + facts(g.id) : '') + '</small><button type="button" class="sm-link" data-a="strip">' + T.strip + '</button></div></div>' : '<p class="mc-note">' + T.empty + '</p>')
      + (g && (list.length || cur) ? '<label class="sm-sel"><span>' + T.ench + '</span><select data-s="ench"><option value="">' + T.noench + '</option>' + (cur && !list.some((x) => x[0] === cur) ? '<option value="' + cur + '" selected>' + esc((enchOf(cur, i) || [g.ench.text || '#' + cur])[0]) + '</option>' : '') + list.map((x) => '<option value="' + x[0] + '"' + (x[0] === cur ? ' selected' : '') + '>' + esc(x[1]) + '</option>').join('') + '</select></label>' : '')
      + (shut ? '' : '<label class="sm-sel"><span>' + T.find + '</span><input type="search" id="smQ" value="' + esc(S.q) + '" placeholder="' + T.findp + '" autocomplete="off" spellcheck="false"></label>' + (CRAFT ? filters(i) : '<h3' + (S.q ? ' hidden' : '') + '>' + T.tested + '</h3>')) + '<div class="sm-opts">' + body + '</div>'; tips();
  }
  function equip(id) {
    const i = S.sel, g = make(id, i, S.own, S.data);
    g.ench = keepEnch(S.gear[i], i, g.fl); S.gear[i] = g; if (i === 14 && g.fl & 1) S.gear[15] = null;
    changed();
  }

  function paintResults() { paintStage(); paintGear(); paintSlot(); paintDmg(); paintWeights(); }

  function paintDmg() {
    const el = $('#smDmg'), r = S.res; if (!el) return;
    if (!r) { el.innerHTML = '<h2>' + T.dmg + '</h2><p class="mc-sub">' + T.wait + '</p>'; return; }
    const a = r.a, all = Object.values(a.src).sort((x, y) => y.dmg - x.dmg), tot = all.reduce((n, x) => n + x.dmg, 0) || 1, l = all.slice(0, 12), rest = all.slice(12).reduce((n, x) => n + x.dmg, 0), top = l.length ? l[0].dmg : 1;
    const row = (x) => '<tr style="--w:' + (x.dmg / top).toFixed(3) + '"><th scope="row"><span>' + (x.icon == null ? '' : '<img src="' + ico(x.icon, 'medium') + '" alt="" width="28" height="28" loading="lazy">') + (x.href ? '<a href="' + x.href + '" target="_blank" rel="noopener nofollow">' + esc(x.name) + '</a>' : esc(x.name)) + '</span><i></i></th><td>' + pc(100 * x.dmg / tot, 1) + '</td><td>' + nf(x.dmg / a.time) + '</td><td>' + (x.casts && !x.auto && !x.pet ? nf(x.casts / a.n, 1) : '') + '</td><td>' + (x.crit ? pc(100 * x.crit / x.hit) : '') + '</td></tr>';
    el.innerHTML = '<h2>' + T.dmg + '</h2><table class="sm-tab"><thead><tr><th scope="col">' + T.src + '</th><th scope="col">' + T.share + '</th><th scope="col">' + T.dps + '</th><th scope="col">' + T.casts + '</th><th scope="col">' + T.crit + '</th></tr></thead><tbody>' + l.map(row).join('') + (rest ? row({ dmg: rest, name: T.other }) : '') + '</tbody></table>';
  }
  function paintWeights() {
    const el = $('#smW'); if (!el) return;
    const w = S.w && S.w.st === conditions() ? S.w : null, rows = w ? S.data.specs[S.build.spec].stats.filter((x) => w.v[x[0]] != null).map((x) => [x[1], w.v[x[0]], x[3]]).sort((a, b) => b[1] - a[1]) : [], mx = Math.max(1, ...rows.map((r) => r[1]));
    el.innerHTML = '<h2>' + T.w + '</h2><p class="mc-sub">' + T.wp + '</p>' + (w ? '<ul class="mc-w">' + rows.map((r) => '<li style="--c:' + r[2] + ';--w:' + Math.max(0, r[1] / mx).toFixed(3) + '"><span>' + esc(r[0]) + '</span><i></i><b class="nums">' + (Math.abs(r[1]) < w.thr / 2 ? '≈ 0' : sg(r[1], 1)) + '</b></li>').join('') + '</ul>' : cmpBtn('w', S.busy === 'w', T.wgo, T.wing));
  }

  /* ---------- talents: the matrix of the guides, editable ---------- */
  const total = (r) => r.flat().reduce((a, b) => a + b, 0);
  const legal = (r, trees) => total(r) <= 51 && trees.every((t, k) => t.cells.every((c, i) => !r[k][i] || (r[k][i] <= c[4] && t.cells.reduce((n, x, j) => n + (x[2] < c[2] ? r[k][j] : 0), 0) >= 5 * c[2] && (c[7] < 0 || r[k][c[7]] === t.cells[c[7]][4])))), valid = (r) => legal(r, S.data.trees);
  function paintTalents(no) {
    const el = $('#smTal'), CW = 58, RH = 62, RAIL = 38, TOP = 34, w = RAIL + 4 * CW, cur = M.join(S.tal), opts = S.data.builds.map((b) => [b.id, T.talb.replace('{x}', buildName(b)), M.join(b.ranks)]);
    if (CRAFT) { SPECS[S.data.cls].forEach((x, k) => x[4].forEach((y, n) => opts.push(['tank:' + k + ':' + n, x[2] === 'tank' ? K.tank.replace('{x}', y[0]) : x[3] + ' : ' + y[0], M.join(M.split(S.data.trees, y[1]))]))); opts.push(['zero', K.zero, '']); }
    if (S.mine) opts.unshift(['mine', T.talm, M.join(S.mine)]);
    const ring = (n, m) => m <= 1 ? (n ? '1 0' : '0 1') : n ? Array(n).fill('.84 .16').join(' ') + ' 0 ' + m : '0 ' + m;
    const trees = S.data.trees.map((t, ti) => {
      const r = S.tal[ti], rows = Math.max(...t.cells.map((c) => c[2])) + 1, h = 2 * TOP + (rows - 1) * RH, X = (c) => RAIL + CW / 2 + c[3] * CW, Y = (c) => TOP + c[2] * RH, sum = r.reduce((a, b) => a + b, 0), deep = Math.max(-1, ...t.cells.filter((c, i) => r[i]).map((c) => c[2]));
      let svg = '<path class="tm-rail" d="M28 ' + TOP + 'V' + (TOP + (rows - 1) * RH) + '"/>' + (deep >= 0 ? '<path class="tm-rail is-hot" pathLength="1" d="M28 ' + TOP + 'V' + (TOP + deep * RH) + '"/>' : '');
      for (let k = 0; k < rows; k++) svg += '<text class="tm-gate' + (k <= deep ? ' is-hot' : '') + '" x="20" y="' + (TOP + k * RH + 4) + '" text-anchor="end">' + 5 * k + '</text><circle class="tm-dot' + (k <= deep ? ' is-hot' : '') + '" cx="28" cy="' + (TOP + k * RH) + '" r="2.5"/>';
      t.cells.forEach((c, i) => { if (c[7] < 0) return; const p = t.cells[c[7]]; svg += '<path class="tm-link' + (r[i] && r[c[7]] ? ' is-hot' : '') + '" d="M' + X(p) + ' ' + Y(p) + (Y(p) === Y(c) ? 'H' + X(c) : X(p) === X(c) ? 'V' + Y(c) : 'V' + (Y(c) - RH / 2) + 'H' + X(c) + 'V' + Y(c)) + '"/>'; });
      const nodes = t.cells.map((c, i) => { const n = r[i], tip = c[1] + ' ' + n + '/' + c[4]; return '<button type="button" class="tm-n' + (n ? ' is-on' : '') + '" data-t="' + ti + ':' + i + '" style="left:' + (100 * X(c) / w).toFixed(2) + '%;top:' + (100 * Y(c) / h).toFixed(2) + '%" aria-label="' + esc(tip) + '" data-wowhead="spell=' + c[6] + '&amp;domain=forever' + (fr ? '.fr' : '') + '"><svg viewBox="0 0 44 44" aria-hidden="true"><circle class="b" cx="22" cy="22" r="20" pathLength="' + c[4] + '" stroke-dasharray="' + ring(c[4], c[4]) + '"/>' + (n ? '<circle class="l" cx="22" cy="22" r="20" pathLength="' + c[4] + '" stroke-dasharray="' + ring(n, c[4]) + '"/>' : '') + '</svg><img src="' + ico(c[5], 'medium') + '" alt="" width="36" height="36" loading="lazy">' + (n ? '<span class="tm-k nums">' + n + '</span>' : '') + '</button>'; }).join('');
      return '<section class="tm-tree' + (sum ? '' : ' is-off') + '"><h3 class="tm-h"><span>' + esc(t.name) + '</span><b class="nums">' + sum + '</b></h3><div class="tm-grid" style="aspect-ratio:' + w + '/' + h + '"><svg class="tm-svg" viewBox="0 0 ' + w + ' ' + h + '" aria-hidden="true">' + svg + '</svg>' + nodes + '</div></section>';
    }).join('');
    el.innerHTML = '<h2>' + T.tal + ' <b class="nums">' + T.pts.replace('{n}', total(S.tal)) + '</b></h2><p class="mc-sub" role="status">' + (no ? '<span class="sm-no">' + T.talno + '</span>' : T.talp) + '</p><div class="sm-tb">' + opts.map((o) => '<button type="button" class="mc-aim" data-tb="' + o[0] + '" aria-pressed="' + (o[2] === cur) + '">' + esc(o[1]) + '</button>').join('') + '</div><div class="tm"><div class="tm-trees">' + trees + '</div></div>';
  }

  /* ---------- Builder Craft: layout, character sheet, saved builds ---------- */
  const tips = () => { if (CRAFT && window.WH && WH.Tooltips && WH.Tooltips.refreshLinks) WH.Tooltips.refreshLinks(true); };
  // value of a stat on an item; attack power counts the ranged one for a hunter, spell power the one of a single school, armour the bonus armour
  const statOf = (id, k) => { const l = (CI.i[id] || [[]])[0]; let m = 0; for (let n = 0; n < l.length; n += 2) if (l[n] === k || k === 14 && l[n] === 15 && S.data.cls === 'hunter' || k === 5 && l[n] > 5 && l[n] < 12 || k === 27 && l[n] === 28) m = Math.max(m, l[n + 1]); return m; };
  function facts(id) {
    const c = CI.i[id]; if (!c) return '';
    const l = c[0], at = (k) => { for (let n = 0; n < l.length; n += 2) if (l[n] === k) return l[n + 1]; }, out = [], w = c[1];
    if (w) out.push(nf(w[0]) + '-' + nf(w[1]) + ' (' + nf(w[2], 1) + ' s, ' + nf((w[0] + w[1]) / 2 / w[2], 1) + ' ' + K.dps + ')');
    for (let n = 0; n < l.length; n += 2) { const k = l[n], v = l[n + 1]; if (k === 28 || k === 27 || k === 15 && at(14) === v || k === 4 && at(5) === v) continue; out.push(sg(v) + ' ' + esc((CI.st[k] || '#' + k).toLowerCase())); }
    if (at(27)) out.push(nf(at(27) + (at(28) || 0)) + ' ' + CI.st[27].toLowerCase());
    if (c[6] & 2) out.push('<i>' + (c[6] & 4 ? K.nofx : K.fx) + '</i>');
    if (c[6] & 1) out.push('<i class="is-fut">' + K.soon + '</i>');
    return out.join(', ');
  }
  function filters(i) {
    const pf = S.pf, has = !mute() && (S.data.specs[S.build.spec].bis[i === 11 ? 10 : i === 13 ? 12 : i] || []).length, opt = (l, v) => '<option value="">' + K.any + '</option>' + l.map(([a, b]) => '<option value="' + a + '"' + (a === v ? ' selected' : '') + '>' + esc(b) + '</option>').join('');
    return '<div class="cr-flt">' + (has ? '<fieldset class="sm-seg"><legend>' + K.show + '</legend><div>' + [['best', K.best], ['all', K.all]].map(([v, t]) => '<label><input type="radio" name="cr-view" data-pf="view" value="' + v + '"' + (pf.view === v ? ' checked' : '') + '><span>' + t + '</span></label>').join('') + '</div></fieldset>' : '')
      + '<label class="sm-sel"><span>' + K.from + '</span><select data-pf="src">' + opt(Object.entries(CI.src), pf.src) + '</select></label><label class="sm-sel"><span>' + K.stat + '</span><select data-pf="stat">' + opt([0, 1, 2, 3, 13, 14, 5, 4, 17, 18, 19, 21, 31, 22, 25, 26, 23, 24, 27].map((k) => [String(k), CI.st[k]]), pf.stat) + '</select></label>'
      + '<label class="cr-ck"><input type="checkbox" data-pf="fut"' + (pf.fut ? ' checked' : '') + '><span>' + K.fut + '</span></label></div>';
  }
  function paintCraft() {
    const d = S.data;
    bench.innerHTML = '<header class="sm-head"><img src="' + ico('classicon_' + d.cls) + '" alt="" width="64" height="64"><div><h1></h1><p></p></div><div class="sm-acts"><div id="crRace"></div><button type="button" class="mc-btn is-sm" data-a="change">' + K.other + '</button></div></header>'
      + '<div class="cr-grid"><div class="cr-main"><div class="cr-tabs" role="tablist">' + K.tabs.map((t, i) => '<button type="button" role="tab" id="crT' + i + '" aria-controls="crP' + i + '" data-tab="' + i + '">' + t + '<b class="nums"></b></button>').join('') + '</div>'
      + '<div role="tabpanel" id="crP0" aria-labelledby="crT0"><div class="sm-two"><section id="smGear"></section><aside class="sm-slot" id="smSlot"></aside></div></div>'
      + '<div role="tabpanel" id="crP1" aria-labelledby="crT1"><section id="smTal"></section></div>'
      + '<div role="tabpanel" id="crP2" aria-labelledby="crT2">' + (mute() ? '<p class="mc-sub">' + K.mutes + '</p>' : '') + '<form class="sm-set" id="smSet"></form>' + (mute() ? '' : '<section class="sm-stage" id="smStage"></section><div class="sm-two is-res"><section id="smDmg"></section><section id="smW"></section></div>') + '</div></div>'
      + '<aside class="cr-side"><section id="crDps"></section><section id="crBuilds"></section><section id="crSheet"></section></aside></div>';
    tab(S.tab); paintHead(); paintSet(); paintResults(); paintTalents(); paintSheet(); paintBuilds(true); spy();
  }
  function tab(n) { S.tab = n; $$('[role="tab"]').forEach((b, i) => { b.setAttribute('aria-selected', String(i === n)); b.tabIndex = i === n ? 0 : -1; $('#crP' + i).hidden = i !== n; }); }
  function paintDps(a, g, stale, on, P, b) {
    const el = $('#crDps'); if (!el) return;
    $('#crT0 b').textContent = S.gear.filter(Boolean).length + '/' + (isTwo() ? 16 : 17); $('#crT1 b').textContent = total(S.tal) + '/51';
    if (mute()) { el.innerHTML = '<p class="mc-sub">' + K.mute + '</p>'; return; }
    const h = '<p class="cr-dps' + (stale ? ' is-stale' : '') + '"><b class="nums">' + (a ? nf(a.mean) : '—') + '</b><span>' + T.dps + '</span></p><p class="cr-gap' + tone(g) + '">' + (g ? '<b class="nums">' + (g.sure ? sg(g.d) : '≈ 0') + '</b> ' + T.vs.replace('{x}', esc(b.label)) : '') + '</p>'
      + '<button type="button" class="mc-btn is-main" data-a="' + (on ? 'stop' : 'go') + '">' + (on ? T.stop : T.run) + '</button><p class="cr-info">' + (S.err ? esc(S.err) : P ? P.t || pc(100 * P.p) : stale ? T.stale_r : a ? '<button type="button" class="sm-link" data-tab="2">' + K.detail + '</button>' : S.gear.some(Boolean) ? T.ready : K.empty) + '</p>';
    if (!el.firstChild) { el.innerHTML = h; return; }
    const t = document.createElement('div'); t.innerHTML = h;                 // the button stays the same element: it must not vanish under the pointer while the numbers move
    [...t.children].forEach((x, i) => { const y = el.children[i]; y.className = x.className; if (x.dataset.a) y.dataset.a = x.dataset.a; if (y.innerHTML !== x.innerHTML) y.innerHTML = x.innerHTML; });
  }

  // the sheet: the engine's own character sheet for this build (talents, race, sets, buffs); before the engine is there, the sum of the items only
  let sheetNo = 0;
  async function sheet() {
    if (!CRAFT || !S) return;
    const my = ++sheetNo, s = S;
    if (!Engine.pool) return paintSheet();
    try {
      const q = request(1, 1), r = await Engine.one(Engine.pool[0], { stats: 1, req: { raid: q.raid, encounter: q.encounter } });
      if (my !== sheetNo || S !== s) return;
      const x = r.raidStats.parties[0].players[0].finalStats, k = state(); s.sheet = { s: x.stats, p: x.pseudoStats };
      for (const y of s.runs) if (y.key === k) y.sh = s.sheet;
      paintSheet();
    } catch (e) { console.error(e); }
  }
  // rows of the sheet: name, or name:percentage of the engine
  const ROWS = { melee: 'hp str agi sta ap hit:12 crit:14 haste:20 exp arm', ranged: 'hp mana agi sta int rap hit:24 crit:25 haste:21 arm', spell: 'hp mana int sta spi sp school hit:13 crit:15 haste:22 mp5', heal: 'hp mana int sta spi heal sp crit:15 haste:22 mp5', tank: 'hp arm sta str agi def dodge parry block bv ap hit:12 crit:14 exp' };
  const AT = { hp: 29, mana: 30, str: 0, agi: 1, sta: 2, int: 3, spi: 13, ap: 14, rap: 15, sp: 5, heal: 4, mp5: 31, arm: 27, def: 22, bv: 24 }, PS = { exp: 27, dodge: 4, parry: 5, block: 16 };
  function sheetRows(x) {
    return ROWS[SPECS[S.data.cls][S.tree][2]].split(' ').map((r) => {
      const [k, p] = r.split(':');
      if (k === 'school') { const n = [6, 7, 8, 9, 10, 11].reduce((a, b) => x.s[b] > x.s[a] ? b : a); return x.s[n] ? [CI.st[n], x.s[n], 0, 'school' + n] : null; }
      return k in AT ? [K.r[k], x.s[AT[k]], 0, k] : [K.r[k], x.p[p ? +p : PS[k]], 1, k];
    }).filter(Boolean);
  }
  function paintSheet() {
    const el = $('#crSheet'); if (!el) return;
    const worn = S.gear.filter(Boolean), sum = {}, sets = {}, lv = worn.map((g) => g.lv).filter(Boolean), base = S.base && S.base.sh && S.base.key !== state() ? S.base : null, old = base && new Map(sheetRows(base.sh).map((r) => [r[3], r[1]]));
    for (const g of worn) {
      const c = CI.i[g.id]; if (!c) continue;
      for (let n = 0; n < c[0].length; n += 2) { const k = c[0][n] === 28 ? 27 : c[0][n]; sum[k] = (sum[k] || 0) + c[0][n + 1]; }
      if (c[5]) sets[c[5]] = (sets[c[5]] || 0) + 1;
    }
    const num = (r) => r[2] ? pc(r[1], 1) : nf(r[1]), dl = (r) => { const d = old && old.has(r[3]) ? r[1] - old.get(r[3]) : 0; return Math.abs(d) < (r[2] ? .05 : .5) ? '' : '<em class="nums ' + (d > 0 ? 'up' : 'down') + '">' + sg(d, r[2]) + '</em>'; }, line = (n, v, e) => '<div><dt>' + esc(n) + '</dt><dd>' + (e || '') + '<b class="nums">' + v + '</b></dd></div>';
    el.innerHTML = '<h2>' + K.sheet + (S.sheet ? ' <small>' + (S.fight.buffs ? K.sheeton : K.sheetoff) + '</small>' : '') + '</h2>'
      + (S.sheet ? '<dl class="cr-sh">' + sheetRows(S.sheet).map((r) => line(r[0], num(r), dl(r))).join('') + '</dl>' + (base ? '<p class="mc-fine">' + K.vs.replace('{x}', esc(base.label)) + '</p>' : '') : '<p class="mc-fine">' + K.wait + '</p>')
      + (Object.keys(sets).length ? '<h3>' + K.sets + '</h3><ul class="cr-sets">' + Object.entries(sets).sort((a, b) => b[1] - a[1]).map(([id, n]) => { const x = CI.sets[id] || ['#' + id, []]; return '<li><b>' + esc(x[0]) + '</b> <span class="nums">' + n + ' ' + K.pcs[+(n > 1)] + '</span>' + x[1].map((y) => '<p class="' + (n >= y[0] ? 'is-on' : '') + '"><b class="nums">' + y[0] + '</b> ' + esc(y[1]) + '</p>').join('') + '</li>'; }).join('') + '</ul>' : '')
      + '<details' + (!S.sheet || S.openSum ? ' open' : '') + '><summary>' + K.sum + '</summary>' + (worn.length ? '<dl class="cr-sh">' + line(K.ilvl, lv.length ? nf(lv.reduce((a, b) => a + b, 0) / lv.length) : '—') + Object.entries(sum).filter(([k]) => CI.st[k] && !(k === '15' && sum[14] === sum[15]) && !(k === '4' && sum[4] === sum[5])).map(([k, v]) => line(CI.st[k], nf(v))).join('') + '</dl>' : '<p class="mc-fine">' + K.nosum + '</p>') + '</details>';
  }

  const same = (x) => x.k.split('.')[0] === S.data.cls, fights = (x) => !!SPECS[S.data.cls][+x.k.split('.')[1][0]][1];
  function savedRow(x, i, on, v) {
    const c = v == null ? '' : Math.abs(v) < S.built.thr ? 'eq' : v > 0 ? 'up' : 'down';
    return '<li class="' + (on ? 'is-on' : '') + '"><button type="button" data-open="' + i + '" title="' + esc(K.open.replace('{x}', x.n)) + '"><span>' + esc(x.n) + '</span>' + (v != null ? '<em class="nums ' + c + '">' + (c === 'eq' ? '≈ 0' : sg(v)) + '</em>' : x.d ? '<em class="nums">' + nf(x.d) + '</em>' : '') + '</button><button type="button" class="cr-x" data-del="' + i + '" aria-label="' + esc(K.del.replace('{x}', x.n)) + '">×</button></li>';
  }
  function paintBuilds(all, note) {
    const el = $('#crBuilds'); if (!el) return;
    if (all) el.innerHTML = '<form id="crSave"><label class="mc-nm"><span>' + K.name + '</span><input name="n" type="text" maxlength="40" required autocomplete="off"></label><button type="submit" class="mc-btn is-sm">' + K.save + '</button></form><p class="cr-links"><button type="button" class="sm-link" data-a="share">' + K.share + '</button> <span role="status"></span></p><div class="cr-list"></div>';
    if (note != null) $('[role="status"]', el).textContent = note;
    const every = store.get(), l = every.map((x, i) => [x, i]).filter(([x]) => same(x)), cur = enc(), v = S.built.st === conditions() ? S.built.v : {}, can = !mute() && l.some(([x]) => fights(x) && x.k !== cur);
    $('.cr-list', el).innerHTML = l.length ? '<h3>' + K.mine + '</h3><ul>' + l.map(([x, i]) => savedRow(x, i, x.k === cur, v[x.n])).join('') + '</ul>' + (can ? cmpBtn('builds', S.busy === 'builds', K.cmpb, T.cmping) : '') + (Object.keys(v).length ? '<p class="mc-fine">' + K.cmpp + '</p>' : '') : '';
    $('.cr-list', el).innerHTML += every.length ? whereRow(every) : '';
  }
  const whereRow = (l) => '<p class="mc-fine">' + (!B.token() ? K.where + ' <button type="button" class="sm-link" data-a="login">' + K.login + '</button> ' + K.login2 : l.every((x) => x.s) ? K.acc : l.filter((x) => x.s).length >= MAX ? K.some.replace('{n}', MAX) : K.where) + '</p>';
  function paintMine() { const el = $('#crMine'), l = store.get(); el.hidden = !l.length; $('div', el).innerHTML = '<ul>' + l.map((x, i) => savedRow(x, i)).join('') + '</ul>' + whereRow(l); }
  function saveBuild(n) {
    const l = store.get(), k = enc(), r = S.res && S.res.key === state() ? S.res : null, x = { n, k, d: r ? Math.round(r.a.mean) : 0 }, i = l.findIndex((y) => y.n === n && same(y));
    if (i < 0 && l.length >= MAX) return paintBuilds(false, K.full.replace('{n}', l.length));
    if (i < 0) l.unshift(x); else l[i] = x;
    const ok = store.set(l); S.built = {}; paintBuilds(true, ok ? '' : K.nostore);
    if (ok) sync1({ up: x }).then((y) => redraw(y ? '' : K.fail));
  }
  async function dropBuild(x) {
    if (x.s && B.token()) { const ok = await sync1({ del: x }); if (S) S.built = {}; return redraw(ok ? '' : K.faild); }
    store.set(store.get().filter((y) => idOf(y) !== idOf(x))); if (S) S.built = {}; redraw('');
  }
  async function cmpBuilds() {
    const s = S, st = conditions(), v = {}, cur = enc(), l = store.get().map((x, i) => ({ i, x })).filter(({ x }) => x.k !== cur && same(x) && fights(x)).map(({ x }) => ({ id: x.n, ch: { at: dec(x.k, S.data, S.own) } }));
    const p = compare(l, 2000, 'builds', (x, g) => { v[x.id] = g; }); paintBuilds();
    const thr = await p; if (S !== s) return;
    if (thr != null) { S.built = { st, v, thr }; paintStage(); paintSlot(); paintWeights(); }
    paintBuilds();
  }

  /* ---------- actions ---------- */
  box.addEventListener('click', (e) => {
    const b = e.target.closest('button, a[data-build], a[data-craft]'); if (!b) return;
    const d = b.dataset;
    if (d.build) { if (e.ctrlKey || e.metaKey || e.shiftKey) return; e.preventDefault(); openBuild(d.build, true); return; }
    if (d.craft) { if (e.ctrlKey || e.metaKey || e.shiftKey) return; e.preventDefault(); const [c, t] = d.craft.split('.'); openCraft(c, +t, $('[name="cr-from"]:checked').value === 'zero', true); return; }
    if (d.open) { const x = store.get()[+d.open]; if (x) openCode(x.k, true); return; }
    if (d.del) { const x = store.get()[+d.del]; if (x) dropBuild(x); return; }
    if (d.a === 'login') { try { if (S) sessionStorage.setItem('bm-craft-back', enc()); } catch (x) {} B.login(D.page); return; }
    if (!S) return;
    if (d.tab) { tab(+d.tab); if (b.className === 'sm-link') $('.cr-tabs').scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' }); return; }
    if (d.i) { S.sel = +d.i; S.q = ''; if (CRAFT) S.pf.n = 24; if (S.busy === 'slot') { halt(); paintStage(); paintWeights(); } paintGear(); paintSlot(); $('[data-i="' + d.i + '"]').focus({ preventScroll: true }); if (innerWidth < 980) $('#smSlot').scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' }); }
    else if (d.put) equip(+d.put);
    else if (d.r) restore(S.runs[+d.r]);
    else if (d.p) { S.base = S.runs[+d.p]; paintStage(); }
    else if (d.tb) { const tp = d.tb.startsWith('tank:') && SPECS[S.data.cls][+d.tb.split(':')[1]][4][+d.tb.split(':')[2]]; if (tp && tp[2]) { S.race = tp[2]; paintHead(); } S.tal = d.tb === 'zero' ? M.split(S.data.trees, '') : d.tb.startsWith('tank:') ? M.split(S.data.trees, SPECS[S.data.cls][+d.tb.split(':')[1]][4][+d.tb.split(':')[2]][1]) : copy(d.tb === 'mine' ? S.mine : S.data.builds.find((x) => x.id === d.tb).ranks); changed(); }
    else if (d.t) {
      const [k, i] = d.t.split(':').map(Number), r = copy(S.tal), c = S.data.trees[k].cells[i]; r[k][i] = r[k][i] >= c[4] ? 0 : r[k][i] + 1;
      if (!valid(r) && valid(S.tal)) paintTalents(true); else { S.tal = r; changed(1400); }
      $('[data-t="' + d.t + '"]').focus({ preventScroll: true });
    }
    else if (d.a === 'go') go(); else if (d.a === 'stop') { halt(); paintStage(); paintSlot(); paintWeights(); } else if (d.a === 'cmp') cmpSlot(); else if (d.a === 'w') weights();
    else if (d.a === 'more') { S.pf.n += 24; paintSlot(true); }
    else if (d.a === 'bare') { S.gear = Array(17).fill(null); changed(); }
    else if (d.a === 'ref') { S.gear = refGear(S.build, S.own, S.data); changed(); }
    else if (d.a === 'builds') cmpBuilds();
    else if (d.a === 'share') { const ok = (t) => paintBuilds(false, t); try { navigator.clipboard.writeText(location.origin + link()).then(() => ok(K.copied), () => ok(K.nocopy)); } catch (x) { ok(K.nocopy); } }
    else if (d.a === 'home') { S.gear = copy(S.home); changed(); }
    else if (d.a === 'strip') { S.gear[S.sel] = null; changed(); }
    else if (d.a === 'change') { halt(); history.pushState(null, '', location.pathname); show(false); mine(); if (CRAFT) paintMine(); }
  });
  if (CRAFT) {
    box.addEventListener('contextmenu', (e) => {
      const b = e.target.closest('[data-t]'); if (!b || !S) return; e.preventDefault();
      const [k, i] = b.dataset.t.split(':').map(Number), r = copy(S.tal); if (!r[k][i]) return; r[k][i]--;
      if (!valid(r)) paintTalents(true); else { S.tal = r; changed(1400); }
      $('[data-t="' + b.dataset.t + '"]').focus({ preventScroll: true });
    });
    box.addEventListener('keydown', (e) => { const b = e.target.closest('[role="tab"]'); if (!b || !/^Arrow(Left|Right)$/.test(e.key)) return; tab((+b.dataset.tab + (e.key === 'ArrowRight' ? 1 : 2)) % 3); $('#crT' + S.tab).focus(); });
    box.addEventListener('toggle', (e) => { if (S && S.sheet && e.target.matches('#crSheet details')) S.openSum = e.target.open; }, true);
  }
  box.addEventListener('change', (e) => {
    const t = e.target, d = t.dataset; if (!S) return;
    if (d.pf) { S.pf[d.pf] = d.pf === 'fut' ? t.checked : t.value; S.pf.n = 24; if (S.busy === 'slot') { halt(); paintStage(); paintWeights(); } paintSlot(true); return; }
    if (d.f) { S.fight[d.f] = +t.value; changed(); $('[data-f="' + d.f + '"]:checked').focus({ preventScroll: true }); return; }
    if (d.s === 'build') {
      const old = S.build, b = S.build = S.data.builds.find((x) => x.id === t.value);
      if (CRAFT) { /* only the rotation and the consumables change */ }
      else if (!S.c) { S.gear = refGear(b, S.own, S.data); S.home = copy(S.gear); S.tal = copy(b.ranks); history.replaceState(null, '', '?build=' + b.id); }
      else if (!S.mine && M.join(S.tal) === M.join(old.ranks)) { S.tal = copy(b.ranks); S.note = T.heal.replace('{x}', buildName(b)); }
      paintHead();
    } else if (d.s === 'race') S.race = t.value; else if (d.s === 'ench') S.gear[S.sel].ench = t.value ? { id: +t.value } : null; else return;
    changed(); $('[data-s="' + d.s + '"]').focus({ preventScroll: true });
  });
  box.addEventListener('input', (e) => { if (e.target.id === 'smQ') { S.q = e.target.value.trim(); if (S.busy === 'slot') { halt(); paintStage(); paintWeights(); } paintSlot(true); } });
  box.addEventListener('submit', (e) => { e.preventDefault(); if (e.target.id === 'crSave') { const n = e.target.n.value.trim(); if (n) saveBuild(n); return; } if (e.target.id !== 'smFind') return; const f = new FormData(e.target), n = String(f.get('name')).trim().replace(/\s+/g, '-').toLowerCase(); if (!/.-./.test(n)) return say(T.e.bad_name, true); openChar(f.get('region'), n, true); });
  $('#smLogin').addEventListener('click', () => B.login(D.page));
  addEventListener('popstate', route);

  // the DPS stays in sight once the stage has scrolled away
  let eye = null;
  function spy() { if (eye) eye.disconnect(); eye = new IntersectionObserver((e) => { const x = e[e.length - 1]; bar.hidden = !S || mute() || x.isIntersecting || !CRAFT && x.boundingClientRect.top > 0; }); eye.observe($(CRAFT ? '#crDps' : '#smStage')); }

  /* ---------- the account's characters ---------- */
  let ME = null;
  async function mine() {
    if (!B.token()) return;
    if (!ME) { try { const r = await B.call('/me'); if (!r.ok) return; ME = await r.json(); } catch (e) { return say(T.e.network, true); } if (CRAFT) sync1({}, ME).then(() => redraw()); }
    $('#smMine').innerHTML = '<h2>' + T.mine + '</h2>' + (ME.chars.length ? '<ul class="mc-mine">' + ME.chars.map((c, i) => '<li><button type="button" data-c="' + i + '"><img src="' + ico('classicon_' + M.CLS[c.cls], 'medium') + '" alt="" width="34" height="34"><span><b>' + esc(c.name + ' ' + c.surname) + '</b><small>' + T.lvl + ' ' + c.level + ' · ' + esc(c.region.toUpperCase()) + '</small></span></button></li>').join('') + '</ul>' : '<p>' + T.none + '</p>') + '<p class="mc-links"><button type="button" data-m="stale">' + T.stale + '</button><button type="button" data-m="out">' + T.out + '</button></p>';
  }
  $('#smMine').addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b) return; if (b.dataset.c) { const c = ME.chars[+b.dataset.c]; openChar(c.region, c.slug, true); } else if (b.dataset.m === 'stale') B.login(D.page); else if (b.dataset.m === 'out') B.logout().then(() => location.reload()); });

  // ?region=&c= a character; ?build= a WoWSims build; older links: ?ws=<build> and ?spec=<spec>
  function route() {
    const q = new URLSearchParams(location.search), b = q.get('build') || q.get('ws') || '', s = q.get('spec') || '', row = (x) => $('.sm-cls[data-cls="' + CSS.escape(clsOf(x)) + '"]');
    if (CRAFT) {
      const h = decodeURIComponent(location.hash.slice(1)), o = new URLSearchParams(h), m = /^([a-z]+)-([a-z-]+)$/.exec(q.get('s') || ''), c = o.get('class');
      if (h.startsWith('b=')) return openCode(h.slice(2));
      if (SPECS[c]) {                              // links of the old Item builder: #head=123&...&race=alliance-human&class=warrior
        const ids = ['head', 'neck', 'shoulders', 'back', 'chest', 'wrists', 'hands', 'waist', 'legs', 'feet', 'finger1', 'finger2', 'trinket1', 'trinket2', 'mainhand', 'offhand', 'ranged'].map((k) => +o.get(k) || '');
        return openCode([c + '.' + SPECS[c].findIndex((x) => x[1]), 'x', 'x', '', ids.join(','), '180.1.1.1.3000'].join('~'));
      }
      if (m && SPECS[m[1]]) { const t = SPECS[m[1]].findIndex((x) => x[0] === m[2]); if (t >= 0) return openCraft(m[1], t); }
      let back = null; try { back = sessionStorage.getItem('bm-craft-back'); sessionStorage.removeItem('bm-craft-back'); } catch (e) {}
      if (back && !q.get('c')) return openCode(back);         // the build on screen before the Battle.net login
      if (!q.get('c')) { run++; show(false); paintMine(); return; }
    }
    if (q.get('c')) return openChar(q.get('region') || 'eu', q.get('c'));
    if (row(b)) return openBuild(b);
    if (row(s)) return openBuild(($('[data-spec="' + CSS.escape(s) + '"]', row(s)) || $('[data-build]', row(s))).dataset.build);
    run++; show(false);
  }
  B.ready.then(() => { if (B.error) say(esc(T.e[B.error] || T.e.other), true); mine(); route(); });
})();
