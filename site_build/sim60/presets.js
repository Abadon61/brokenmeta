// Raid buffs, consumables and boss debuffs. Values are Classic 1.12 numbers (ASSUMED: WoW: Forever
// is Classic-derived and its level-60 tooltips are not available yet); the public page flags this.
// Each entry adds to the character through these keys (all optional):
//   str/agi/sta/int/spi  flat primary stats (before multipliers)
//   statMult             multiplies every primary stat (Blessing of Kings: 1.10)
//   ap                   flat attack power         apMult   multiplies final AP
//   crit                 flat crit chance (0.03 = 3%)   hit  flat hit chance
//   haste                haste multiplier (1.0x)        dmgMult  damage multiplier
export const BUFFS = {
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
export const CONSUMABLES = {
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
export const DEBUFFS = {
  sunder_armor_5: { name: 'Sunder Armor x5', armor: -2250 },
  faerie_fire: { name: 'Faerie Fire', armor: -505 },
  curse_of_recklessness: { name: 'Curse of Recklessness', armor: -505 },
  curse_of_elements: { name: 'Curse of the Elements', spellTaken: 1.10 },
  expose_armor: { name: 'Expose Armor (5 pts)', armor: -2250 },   // measured on WoWSims Forever (same effect as five Sunder Armor)
};

// What a 20-player raid gives one player: every ally buff its classes can cast + the consumables of that role (scrolls, flask/elixirs, juju, food).
// Not simulated: Power Infusion, Innervate, Judgements (they proc or are cooldowns, not flat stats) and the Demonic Rune's health cost.
const ALLY = ['arcane_intellect', 'blessing_of_kings', 'blessing_of_wisdom', 'blessing_of_might', 'mark_of_the_wild', 'divine_spirit', 'power_word_fortitude', 'mana_spring_totem'];
export const PRESET_CASTER = {
  buffs: [...ALLY, 'moonkin_aura'],
  consumables: ['scroll_intellect', 'flask_ancient_knowledge', 'juju_guile', 'spirit_of_zanza', 'mageblood_potion', 'brilliant_wizard_oil', 'food_spell_power'],
  debuffs: ['curse_of_elements'],
};

export const PRESET_HUNTER = {
  buffs: [...ALLY, 'battle_shout', 'grace_of_air', 'strength_of_earth', 'trueshot_aura', 'hunters_mark', 'leader_of_the_pack'],
  consumables: ['scroll_agility', 'elixir_mongoose', 'juju_might', 'brilliant_mana_oil', 'food_agility'],
  debuffs: ['sunder_armor_5', 'faerie_fire', 'curse_of_recklessness'],
};

export const PRESET_RAID = {
  buffs: [...ALLY, 'battle_shout', 'grace_of_air', 'strength_of_earth', 'windfury_totem', 'leader_of_the_pack'],
  consumables: ['scroll_strength', 'elixir_mongoose', 'juju_power', 'juju_might', 'food_strength'],
  debuffs: ['sunder_armor_5', 'faerie_fire', 'curse_of_recklessness'],
};

// Racial weapon-skill bonuses (+5 skill with the listed weapon types, Classic).
export const RACIAL_SKILL = {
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
export const CONSUMABLE_SLOTS = {
  scroll: ['scroll_strength', 'scroll_agility', 'scroll_intellect', 'scroll_spirit', 'scroll_stamina'],
  elixir: ['flask_ancient_knowledge', 'flask_madness', 'elixir_mongoose', 'elixir_grizzly', 'elixir_honey_badger', 'elixir_mage_lord', 'elixir_owl', 'greater_arcane_elixir'],
  food: ['food_spell_power', 'food_strength', 'food_agility', 'nightfin_soup'],
  oil: ['brilliant_wizard_oil', 'brilliant_mana_oil', 'dense_stone', 'elemental_sharpening_stone'],
};
for (const [slot, ids] of Object.entries(CONSUMABLE_SLOTS)) for (const id of ids) if (CONSUMABLES[id]) CONSUMABLES[id].slot = slot;
