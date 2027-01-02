"""Third lot of 2027-01-01: crafting costs, dungeon sets, raid reset, upgraded raid items. Same slugs as the briefs.

Typed figures to check after a recompute: the "x pieces out of y" of RAIDITEMS (data/wow_max_dps.json crossed with data/wow_items/raid_patch_2026-12-14/15.json).
Raid fight lengths: median of the kills read for our boss guides (28-30 Dec 2026). Set bonuses, levels and drop chances: Wowhead tooltips read on 2027-01-01."""
ICON = "https://wow.zamimg.com/images/wow/icons/large/"


def _it(i, icon, name):
    return "{item:%s|%s|%s}" % (i, icon, name)


# ---------------------------------------------------------------- crafting costs
_REAG = [("Golden Pearl", 110, 18), ("Large Radiant Shard", 99, 30), ("Bolt of Mageweave", 452, 196), ("Globe of Water", 100, 50), ("Cerulean Dye", 388, 217), ("Thorium Bar", 361, 229)]
_reag = lambda fr: [["**%s**" % n, str(a), str(b), ("[up]−%d %%[/up]" if fr else "[up]−%d%%[/up]") % round(100 - 100 * b / a)] for n, a, b in _REAG]
_EX = [("Bottomless Reagent Bag", "Couture", "Tailoring", "Mooncloth", 12, 4), ("Runecloth Bag", "Couture", "Tailoring", "Magenta Dye", 4, 0), ("Enchant Necklace - Agility", "Enchantement", "Enchanting", "Large Radiant Shard", 8, 2),
       ("Enchant 2H Weapon - Mighty Spell Power", "Enchantement", "Enchanting", "Nexus Crystal", 4, 2), ("Enriched Thorium Breastplate", "Forge", "Blacksmithing", "Heavy Thorium Bar", 24, 16), ("Thorium Greatmace", "Forge", "Blacksmithing", "Thorium Bar", 30, 18),
       ("Prefect's Waistguard", "Forge", "Blacksmithing", "Golden Pearl", 10, 1), ("Stormrider's Leather Kilt", "Travail du cuir", "Leatherworking", "Cerulean Dye", 8, 1), ("Ultralight Goblin Glider", "Ingénierie", "Engineering", "Thorium Bar", 8, 6)]
_ex = lambda fr: [["**%s**" % n, f if fr else e, r, str(a), "[up]%d[/up]" % b] for n, f, e, r, a, b in _EX]
_PROF = [("trade_tailoring", "Couture", "Tailoring", 101), ("trade_leatherworking", "Travail du cuir", "Leatherworking", 35), ("trade_blacksmithing", "Forge", "Blacksmithing", 32), ("trade_engraving", "Enchantement", "Enchanting", 18), ("trade_engineering", "Ingénierie", "Engineering", 5)]
_prof = lambda fr: [["{i:%s} %s" % (i, f if fr else e), str(n)] for i, f, e, n in _PROF]

CRAFT = {
    "slug": "artisanat-couts-reduits-191-recettes-wow-forever",
    "date": "2026-12-11", "updated": "2027-01-02", "draft": False, "tag": "news", "kind": None, "class": None,
    "image": ICON + "trade_tailoring.jpg",
    "sources": [
        ("Wowhead : Massive Crafting Cost Nerfs in WoW: Forever (8 déc. 2026)", "https://www.wowhead.com/forever/news/massive-crafting-cost-nerfs-in-wow-forever-384156"),
        ("wow.gg : Crafting Cost Reductions, 191 Recipes (9 déc. 2026)", "https://wow.gg/guides/wow-forever-crafting-cost-reductions"),
        ("Kami-Labs : 191 recipes got cheaper (déc. 2026)", "https://kami-labs.fr/en/wow-forever/artisanat-wow-forever-191-recettes/"),
    ],
    "fr": {
        "title": "Artisanat WoW Forever : 191 recettes moins chères",
        "description": "191 recettes de WoW Forever demandent moins de composants : lesquelles baissent le plus, métier par métier, et lesquelles valent vraiment le coup.",
        "h1": "Artisanat dans WoW Forever : 191 recettes moins chères, lesquelles valent le coup ?",
        "lede": "Depuis le 8 décembre 2026, **191 recettes** de **WoW Forever** demandent moins de composants : [up]un quart de moins[/up] au total. La Couture en profite le plus. Mais nous avons comparé la liste avec nos meilleurs équipements du niveau 60 : **un seul objet fabriqué y a baissé**. C'est une bonne nouvelle pour ta progression, pas pour ton équipement de raid.",
        "summary": [
            "**Au total** : 5 507 composants avant, [up]4 059 après[/up], soit 26 % de moins.",
            "**Les plus fortes baisses** : perles dorées (−84 %), grands éclats radieux (−70 %), rouleaux de tisse-mage (−57 %).",
            "**Où sont ces recettes** : 140 sur 191 s'achètent avec la monnaie des marchands, Merchant's Favor.",
            "**En raid** : Lionheart Helm, Belt of the Archmage ou Arcanite Dragonling coûtent toujours autant.",
        ],
        "body": [
            ("h2", "Pourquoi Blizzard a baissé les coûts"),
            ("p", "Les factions marchandes de WoW Forever vendent des recettes contre leur propre monnaie, et fabriquer ces objets fait monter ta réputation auprès d'elles. Aux niveaux élevés, la facture devenait très lourde."),
            ("p", "Blizzard le reconnaît dans ses notes : le but est de réduire une barrière qui pesait surtout sur les recettes des hauts niveaux de métier. Ces recettes donnent aussi **plus de réputation** qu'avant."),
            ("h2", "Quels métiers y gagnent ?"),
            ("table", {"head": ["Métier", "Recettes moins chères"], "rows": _prof(True)}),
            ("p", "L'Alchimie et la Cuisine ne sont pas dans la liste."),
            ("h2", "Les composants qui baissent le plus"),
            ("p", "Quantités additionnées sur toutes les recettes modifiées :"),
            ("table", {"head": ["Composant", "Avant", "Après", "Baisse"], "rows": _reag(True)}),
            ("h2", "Exemples, recette par recette"),
            ("table", {"head": ["Recette", "Métier", "Composant", "Avant", "Après"], "rows": _ex(True)}),
            ("p", "Le meilleur exemple est le **Bottomless Reagent Bag** : trois fois moins d'étoffe lunaire. Les sacs servent à toutes les classes, c'est souvent par là qu'il faut commencer."),
            ("p", "Attention, tout ne baisse pas. Le Truesilver Conduit demande maintenant deux petits éclats radieux au lieu d'un, et l'Unsanctified Grenade a changé de métal."),
            ("h2", "Est-ce que ça change ton équipement de niveau 60 ?"),
            ("p", "Presque pas. Nous avons pris les objets fabriqués présents dans nos meilleurs équipements, pour les 20 spécialisations de dégâts, et cherché chacun dans la liste."),
            ("list", [
                "{up} **Idol of the Dream** (Druide Farouche) : deux teintures magenta au lieu de quatre, quatre teintures Viridian au lieu de huit.",
                "{eq} **Aucun changement** : Arcanite Dragonling, Lionheart Helm, Belt of the Archmage, Robe of the Void, Titanic Leggings, Sageblade, Black Dragonscale Helm et Dawn Armor.",
            ]),
            ("h2", "Ce que tu peux faire maintenant"),
            ("list", [
                "**Tu montes un métier** : relis le coût dans le jeu avant d'acheter. Les vieux guides donnent encore les anciennes quantités ; nos pages de métiers sont à jour depuis le 2 janvier 2027.",
                "**Tu montes une faction marchande** : c'est le bon moment. Les objets coûtent moins et rapportent plus.",
                "**Tu vends des composants** : ne fais pas de stock de perles dorées. Seize recettes en demandaient 110, elles n'en demandent plus que 18.",
                "**Tu prépares le raid** : garde ton or pour les pièces de la deuxième liste ci-dessus.",
            ]),
            ("h2", "Ce qu'il faut retenir"),
            ("p", "Le correctif rend l'artisanat de progression bien plus abordable, surtout en Couture. Il ne rend pas moins chers les objets que tout le monde cherche au niveau 60."),
            ("note", "Méthode : quantités avant et après relevées par wow.gg dans les données du jeu ; nouvelles quantités contrôlées une par une sur Wowhead le 2 janvier 2027. Les totaux sont les nôtres ; Kami-Labs compte 5 407 composants avant et le même total après. Nos meilleurs équipements viennent de nos simulations du 23 décembre 2026."),
        ],
        "faq": [
            ("Quelles recettes sont moins chères dans WoW Forever ?", "191 recettes : 101 en Couture, 35 en Travail du cuir, 32 en Forge, 18 en Enchantement et 5 en Ingénierie."),
            ("Le Lionheart Helm coûte-t-il moins cher ?", "Non, il n'est pas dans la liste du 8 décembre 2026."),
            ("L'Alchimie est-elle concernée ?", "Pas par ce correctif : aucune recette d'alchimie ne figure parmi les 191."),
        ],
        "links": [
            ("Tous les guides de métiers", "wow-forever/professions/"),
            ("Guide Couture", "wow-forever/professions/tailoring/"),
            ("Guide Forge", "wow-forever/professions/blacksmithing/"),
            ("Guide Enchantement", "wow-forever/professions/enchanting/"),
        ],
    },
    "en": {
        "title": "WoW Forever crafting: 191 recipes got cheaper",
        "description": "191 WoW Forever recipes need fewer materials: which ones dropped the most, profession by profession, and which are really worth crafting.",
        "h1": "Crafting in WoW Forever: 191 cheaper recipes, and which ones are worth it",
        "lede": "Since December 8, 2026, **191 recipes** in **WoW Forever** need fewer materials: [up]a quarter less[/up] overall. Tailoring gains the most. But we checked the list against our best level 60 gear: **only one crafted item in it got cheaper**. Good news for your progress, not for your raid gear.",
        "summary": [
            "**Overall**: 5,507 materials before, [up]4,059 after[/up], or 26% fewer.",
            "**Biggest drops**: Golden Pearls (−84%), Large Radiant Shards (−70%), Bolts of Mageweave (−57%).",
            "**Where these recipes are**: 140 of the 191 are bought with Merchant's Favor.",
            "**For raiding**: Lionheart Helm, Belt of the Archmage and Arcanite Dragonling cost the same as before.",
        ],
        "body": [
            ("h2", "Why Blizzard cut the costs"),
            ("p", "The merchant factions of WoW Forever sell recipes for their own currency, and crafting those items raises your reputation with them. At high levels the bill became very steep."),
            ("p", "Blizzard says so in its notes: the goal is to lower a barrier that hit the higher tiers of crafting hardest. These recipes also give **more reputation** than before."),
            ("h2", "Which professions gain?"),
            ("table", {"head": ["Profession", "Cheaper recipes"], "rows": _prof(False)}),
            ("p", "Alchemy and Cooking are not on the list."),
            ("h2", "The materials that dropped the most"),
            ("p", "Amounts added up over every changed recipe:"),
            ("table", {"head": ["Material", "Before", "After", "Drop"], "rows": _reag(False)}),
            ("h2", "Examples, recipe by recipe"),
            ("table", {"head": ["Recipe", "Profession", "Material", "Before", "After"], "rows": _ex(False)}),
            ("p", "The best example is the **Bottomless Reagent Bag**: three times less Mooncloth. Every class uses bags, so this is often the place to start."),
            ("p", "Not everything went down. The Truesilver Conduit now needs two Small Radiant Shards instead of one, and the Unsanctified Grenade uses a different metal."),
            ("h2", "Does it change your level 60 gear?"),
            ("p", "Hardly. We took the crafted items found in our best gear for the 20 damage specs, and looked each one up in the list."),
            ("list", [
                "{up} **Idol of the Dream** (Feral Druid): two Magenta Dyes instead of four, four Viridian Dyes instead of eight.",
                "{eq} **No change**: Arcanite Dragonling, Lionheart Helm, Belt of the Archmage, Robe of the Void, Titanic Leggings, Sageblade, Black Dragonscale Helm and Dawn Armor.",
            ]),
            ("h2", "What to do now"),
            ("list", [
                "**Leveling a profession**: check the cost in game before you buy. Older guides still show the old amounts; our profession pages are up to date since January 2, 2027.",
                "**Working on a merchant faction**: now is the time. Items cost less and give more.",
                "**Selling materials**: do not stock Golden Pearls. Sixteen recipes used to need 110 of them, now they need 18.",
                "**Getting ready to raid**: keep your gold for the items in the second line above.",
            ]),
            ("h2", "The bottom line"),
            ("p", "The hotfix makes crafting much more affordable while you progress, above all in Tailoring. It does not make the items everyone wants at level 60 any cheaper."),
            ("note", "Method: before and after amounts listed by wow.gg from the game data; new amounts checked one by one on Wowhead on January 2, 2027. The totals are ours; Kami-Labs counts 5,407 materials before and the same total after. Our best gear comes from our simulations of December 23, 2026."),
        ],
        "faq": [
            ("Which recipes are cheaper in WoW Forever?", "191 recipes: 101 in Tailoring, 35 in Leatherworking, 32 in Blacksmithing, 18 in Enchanting and 5 in Engineering."),
            ("Is the Lionheart Helm cheaper?", "No, it is not on the December 8, 2026 list."),
            ("Is Alchemy affected?", "Not by this hotfix: none of the 191 recipes is an alchemy recipe."),
        ],
        "links": [
            ("All profession guides", "wow-forever/professions/"),
            ("Tailoring guide", "wow-forever/professions/tailoring/"),
            ("Blacksmithing guide", "wow-forever/professions/blacksmithing/"),
            ("Enchanting guide", "wow-forever/professions/enchanting/"),
        ],
    },
}

# ---------------------------------------------------------------- dungeon sets
_V = [("273044", "inv_chest_cloth_17", "Violet Sorcerer's Robes", 27, "Arcanic Enigma (33 %)"), ("273051", "inv_shoulder_02", "Violet Sorcerer's Mantle", 30, "Shade of the Archmage (30 %)"),
      ("286987", "inv_boots_05", "Violet Sorcerer's Sandals", 28, 0), ("286988", "inv_pants_cloth_18", "Violet Sorcerer's Leggings", 29, 0), ("286989", "inv_gauntlets_15", "Violet Sorcerer's Wraps", 28, 0)]
_K = [("275005", "inv_chest_plate01", "Krol'dok Warplate Chest", 41, "Nar'gurk (26 %)"), ("275006", "inv_helmet_20", "Krol'dok Warplate Helmet", 41, "Nar'gurk (28 %)"),
      ("287012", "inv_gauntlets_22", "Krol'dok Warplate Gauntlets", 40, 0), ("287013", "inv_pants_04", "Krol'dok Warplate Legplates", 41, 0), ("287014", "inv_shoulder_22", "Krol'dok Warplate Pauldrons", 41, 0)]
_D = [("276741", "inv_shoulder_08", "Defias Enforcer's Shoulderpads", 48, "The Questioner (31 %)"), ("276746", "inv_pants_06", "Defias Enforcer's Legguards", 50, "Blazeroar (31 %)"),
      ("287019", "inv_misc_bandana_03", "Defias Enforcer's Mask", 48, 0), ("287020", "inv_chest_leather_08", "Defias Enforcer's Chest", 49, 0), ("287021", "inv_boots_05", "Defias Enforcer's Prowlers", 48, 0)]


def _set(rows, fr):
    return {"head": ["Pièce", "Niveau", "Où la trouver"] if fr else ["Piece", "Level", "Where to get it"],
            "rows": [[_it(i, ic, n), str(l), (s if fr else s.replace(" %", "%")) if s else ("[up]Échangeable[/up]" if fr else "[up]Can be traded[/up]")] for i, ic, n, l, s in rows]}


SETS = {
    "slug": "nouveaux-sets-donjon-defias-violet-kroldok-wow-forever",
    "date": "2026-10-10", "updated": "2027-01-01", "draft": False, "tag": "news", "kind": None, "class": None,
    "image": ICON + "inv_chest_cloth_17.jpg",
    "sources": [
        ("Wowhead : Violet Sorcerer's Robes", "https://www.wowhead.com/forever/item=273044"),
        ("Wowhead : Defias Enforcer's Shoulderpads", "https://www.wowhead.com/forever/item=276741"),
        ("Wowhead : Krol'dok Warplate Chest", "https://www.wowhead.com/forever/item=275005"),
        ("Wowhead : Three New Gear Sets Revealed in Latest Beta Build (9 Oct. 2026)", "https://www.wowhead.com/news=383336/three-new-gear-sets-revealed-in-latest-wow-forever-beta-build"),
    ],
    "fr": {
        "title": "Sets de donjon WoW Forever : où trouver les 3 ensembles",
        "description": "Violet Sorcerer, Krol'dok et Defias Enforcer : les 15 pièces des sets de donjon de WoW Forever, leur niveau, leur boss, leurs bonus et pour qui.",
        "h1": "Les 3 sets de donjon de WoW Forever : pièces, boss, bonus, et pour qui ils valent le détour",
        "lede": "**WoW Forever** a ajouté trois ensembles à porter en montant de niveau : un en tissu vers le niveau 28, un en plaques vers 41, un en cuir vers 49. Chacun compte cinq pièces. **Deux tombent sur un boss précis, trois s'échangent entre joueurs** : tu peux donc en réunir une bonne partie sans refaire le donjon dix fois.",
        "summary": [
            "**Violet Sorcerer's Vestments** : tissu, niveaux 27 à 30, Cité de Dalaran.",
            "**Krol'dok Battlegear** : plaques pour tank, niveaux 40 et 41, Bastion Krol'dok.",
            "**Defias Enforcer's Garb** : cuir, niveaux 48 à 50, **Prison d'Alcaz**, et non les Mortemines.",
            "**Compte 4 à 6 donjons** en moyenne pour voir tomber les deux pièces de boss.",
        ],
        "body": [
            ("h2", "Comment réunir un set sans y passer la semaine"),
            ("p", "Dans chaque ensemble, trois pièces ne sont liées que **quand tu les équipes**. Elles peuvent donc se vendre à l'hôtel des ventes ou s'échanger. Cherche-les là d'abord, puis va au donjon pour les deux dernières."),
            ("p", "Les deux autres tombent sur un boss, avec environ 26 à 33 % de chances selon Wowhead. D'après ces taux, il faut **entre quatre et cinq donjons** en moyenne pour voir les deux à Dalaran ou à Alcaz, et entre cinq et six au Bastion Krol'dok. C'est un calcul sans compter les autres joueurs qui les veulent."),
            ("h2", "Violet Sorcerer's Vestments : le set des lanceurs de sorts"),
            ("table", _set(_V, True)),
            ("list", [
                "**2 pièces** : +5 résistance aux Arcanes.",
                "**3 pièces** : +10 Esprit.",
                "**4 pièces** : tes sorts de dégâts peuvent laisser 15 % de ta régénération de mana active pendant que tu lances, durant 15 s. L'effet est **doublé dans les bastions et les villes**.",
                "**5 pièces** : tes sorts de dégâts peuvent appeler un élémentaire des Arcanes.",
            ]),
            ("p", "**Pour qui ?** Mage, Démoniste et Prêtre Ombre. Un soigneur peut porter les pièces, mais les deux derniers bonus demandent de faire des dégâts. La Cité de Dalaran exige la clé des égouts."),
            ("h2", "Krol'dok Battlegear : le set du tank"),
            ("table", _set(_K, True)),
            ("list", [
                "**2 pièces** : +100 armure.",
                "**3 pièces** : +5 défense.",
                "**4 pièces** : bloquer peut te rendre 14 à 23 points de vie, **le double dans les bastions et les villes**.",
                "**5 pièces** : subir des dégâts peut te donner 1 Endurance pendant 30 s, jusqu'à 20 fois.",
            ]),
            ("p", "**Pour qui ?** Guerrier Protection et Paladin Protection, avec un bouclier. Le soin paraît faible, mais il peut revenir toutes les secondes. Le dernier bonus monte jusqu'à 20 Endurance sur un long combat : il ne sert presque à rien contre un groupe qui meurt en 20 secondes."),
            ("h2", "Defias Enforcer's Garb : le set du combattant en cuir"),
            ("table", _set(_D, True)),
            ("list", [
                "**2 pièces** : +10 résistance au Feu.",
                "**3 pièces** : +15 Endurance.",
                "**4 pièces** : +1 en Épées.",
                "**5 pièces** : tes coups peuvent ajouter 2 % de chances de critique pendant 20 s, **le double dans les marais**.",
            ]),
            ("p", "**Pour qui ?** Le Voleur à l'épée d'abord. Un Voleur aux dagues ou un Druide Farouche perd le bonus à 4 pièces. Bon à savoir : la Prison d'Alcaz se trouve dans le Marécage d'Âprefange, mais nous n'avons pas pu vérifier que l'effet y double à l'intérieur du donjon."),
            ("h2", "Faut-il viser les cinq pièces ?"),
            ("list", [
                "**Violet** : oui, si tu joues un lanceur de sorts de dégâts. Le mana est ce qui te ralentit le plus à ce niveau, et les pièces restent utiles plusieurs niveaux.",
                "**Krol'dok** : deux ou trois pièces suffisent. L'armure et la défense arrivent tout de suite, le reste est un plus.",
                "**Defias** : seulement si tu trouves les trois pièces échangeables à bon prix. À ce niveau, les donjons de niveau 60 et leur set T0 approchent vite.",
            ]),
            ("h2", "Ce qu'il faut retenir"),
            ("p", "Commence par l'hôtel des ventes, finis au donjon, et ne force pas pour la cinquième pièce. Le set Violet est celui qui change le plus la façon de jouer."),
            ("note", "Méthode : niveaux, bonus, boss et taux lus sur les pages Wowhead de chaque pièce le 1er janvier 2027. Nous n'avons pas simulé ces ensembles : nos calculs de DPS portent sur le niveau 60. Correction : notre première version, écrite pendant la bêta, supposait que le set Defias venait des Mortemines."),
        ],
        "faq": [
            ("Où trouver le set Defias Enforcer dans WoW Forever ?", "À la Prison d'Alcaz : les épaules sur The Questioner et les jambes sur Blazeroar. Le masque, le torse et les bottes s'échangent entre joueurs."),
            ("Peut-on acheter les sets de donjon à l'hôtel des ventes ?", "En partie : trois pièces sur cinq de chaque ensemble ne sont liées que quand on les équipe."),
            ("Quel est le niveau du set Violet Sorcerer ?", "De 27 à 30 selon la pièce. Il se complète à la Cité de Dalaran."),
        ],
        "links": [
            ("Cité de Dalaran : boss et butin", "wow-forever/dungeons/city-of-dalaran/"),
            ("Bastion Krol'dok : boss et butin", "wow-forever/dungeons/kroldok-stronghold/"),
            ("Prison d'Alcaz : boss et butin", "wow-forever/dungeons/alcaz-prison/"),
            ("Les ensembles du niveau 60", "wow-forever/sets/"),
        ],
    },
    "en": {
        "title": "WoW Forever dungeon sets: where to find all 3",
        "description": "Violet Sorcerer, Krol'dok and Defias Enforcer: all 15 pieces of the WoW Forever dungeon sets, with level, boss, bonuses and who should wear them.",
        "h1": "The 3 dungeon sets of WoW Forever: pieces, bosses, bonuses, and who they are for",
        "lede": "**WoW Forever** added three sets to wear while leveling: one in cloth around level 28, one in plate around 41, one in leather around 49. Each has five pieces. **Two drop from a given boss, three can be traded between players**: you can collect a good part of a set without running the dungeon ten times.",
        "summary": [
            "**Violet Sorcerer's Vestments**: cloth, levels 27 to 30, City of Dalaran.",
            "**Krol'dok Battlegear**: tank plate, levels 40 and 41, Krol'dok Stronghold.",
            "**Defias Enforcer's Garb**: leather, levels 48 to 50, **Alcaz Prison**, not the Deadmines.",
            "**Plan 4 to 6 runs** on average to see both boss pieces drop.",
        ],
        "body": [
            ("h2", "How to collect a set without spending the week on it"),
            ("p", "In each set, three pieces only bind **when you equip them**. They can be sold on the Auction House or traded. Look there first, then run the dungeon for the last two."),
            ("p", "The other two drop from a boss, at about 26 to 33% according to Wowhead. At those rates it takes **four to five runs** on average to see both in Dalaran or Alcaz, and five to six in Krol'dok Stronghold. That does not count other players who want them."),
            ("h2", "Violet Sorcerer's Vestments: the caster set"),
            ("table", _set(_V, False)),
            ("list", [
                "**2 pieces**: +5 Arcane Resistance.",
                "**3 pieces**: +10 Spirit.",
                "**4 pieces**: your damaging spells can let 15% of your mana regeneration continue while casting, for 15 sec. The effect is **doubled in strongholds and cities**.",
                "**5 pieces**: your damaging spells can summon an Arcane elemental.",
            ]),
            ("p", "**Who is it for?** Mage, Warlock and Shadow Priest. A healer can wear the pieces, but the last two bonuses need damaging spells. The City of Dalaran requires the sewer key."),
            ("h2", "Krol'dok Battlegear: the tank set"),
            ("table", _set(_K, False)),
            ("list", [
                "**2 pieces**: +100 Armor.",
                "**3 pieces**: +5 Defense.",
                "**4 pieces**: blocking can heal you for 14 to 23, **doubled in strongholds and cities**.",
                "**5 pieces**: taking damage can give you 1 Stamina for 30 sec, up to 20 times.",
            ]),
            ("p", "**Who is it for?** Protection Warrior and Protection Paladin, with a shield. The heal looks small, but it can come back every second. The last bonus climbs to 20 Stamina in a long fight: it does next to nothing against a pack that dies in 20 seconds."),
            ("h2", "Defias Enforcer's Garb: the leather fighter set"),
            ("table", _set(_D, False)),
            ("list", [
                "**2 pieces**: +10 Fire Resistance.",
                "**3 pieces**: +15 Stamina.",
                "**4 pieces**: +1 Swords.",
                "**5 pieces**: your melee attacks can add 2% critical strike chance for 20 sec, **doubled in swamps**.",
            ]),
            ("p", "**Who is it for?** Sword Rogues first. A dagger Rogue or a Feral Druid wastes the 4-piece bonus. Worth knowing: Alcaz Prison sits in Dustwallow Marsh, but we could not check that the effect doubles inside the dungeon."),
            ("h2", "Should you aim for all five pieces?"),
            ("list", [
                "**Violet**: yes, if you play a damage caster. Mana slows you down most at that level, and the pieces stay useful for several levels.",
                "**Krol'dok**: two or three pieces are enough. Armor and Defense come right away, the rest is a bonus.",
                "**Defias**: only if you find the three tradable pieces at a fair price. At that level, the level 60 dungeons and their Tier 0 set are close.",
            ]),
            ("h2", "The bottom line"),
            ("p", "Start with the Auction House, finish in the dungeon, and do not force the fifth piece. The Violet set is the one that changes how you play the most."),
            ("note", "Method: levels, bonuses, bosses and rates read on the Wowhead page of each piece on January 1, 2027. We did not simulate these sets: our DPS work is at level 60. Correction: our first version, written during the beta, guessed that the Defias set came from the Deadmines."),
        ],
        "faq": [
            ("Where does the Defias Enforcer set drop in WoW Forever?", "In Alcaz Prison: the shoulders from The Questioner and the legs from Blazeroar. The mask, chest and boots can be traded between players."),
            ("Can you buy dungeon sets on the Auction House?", "Partly: three of the five pieces in each set only bind when equipped."),
            ("What level is the Violet Sorcerer set?", "27 to 30 depending on the piece. You complete it in the City of Dalaran."),
        ],
        "links": [
            ("City of Dalaran: bosses and loot", "wow-forever/dungeons/city-of-dalaran/"),
            ("Krol'dok Stronghold: bosses and loot", "wow-forever/dungeons/kroldok-stronghold/"),
            ("Alcaz Prison: bosses and loot", "wow-forever/dungeons/alcaz-prison/"),
            ("Level 60 sets", "wow-forever/sets/"),
        ],
    },
}

# ---------------------------------------------------------------- raid reset
RESET = {
    "slug": "raids-reinitialisation-hebdomadaire-barrow-deeps-onyxia-wow-forever",
    "date": "2026-12-05", "updated": "2027-01-01", "draft": False, "tag": "news", "kind": None, "class": None,
    "image": ICON + "inv_misc_head_dragon_black.jpg",
    "sources": [
        ("Blizzard via Wowhead : Weekly Lockouts Confirmed for WoW: Forever Raids (4 déc. 2026)", "https://www.wowhead.com/forever/news/weekly-lockouts-confirmed-for-wow-forever-raids-384084"),
        ("Wowhead : Reputation Locked Bosses in New Raid (4 déc. 2026)", "https://www.wowhead.com/forever/news/blizzard-confirms-reputation-locked-bosses-in-new-wow-forever-raid-384066"),
        ("Kami-Labs : which group are you tied to? (déc. 2026)", "https://kami-labs.fr/en/wow-forever/verrou-de-raid-wow-forever-groupe/"),
        ("Warcraft Logs (durées des combats)", "https://www.warcraftlogs.com/"),
    ],
    "fr": {
        "title": "Reset des raids WoW Forever : jour, heure et verrou",
        "description": "Reset des raids WoW Forever : mercredi à 5 h en France. Comment marche le verrou, les pièges à éviter et comment organiser ta semaine de raid.",
        "h1": "Reset des raids dans WoW Forever : quand, comment marche le verrou, et comment organiser ta semaine",
        "lede": "En Europe, les raids de **WoW Forever** se réinitialisent **le mercredi à 04:00 GMT**, soit 5 h du matin en France en hiver. Les trois raids repartent ensemble. Mais le verrou ne retient pas seulement les boss tués : il te **lie à un groupe**. Un seul boss aidé au mauvais moment peut te coûter la semaine.",
        "summary": [
            "**Europe** : mercredi, 5 h en France l'hiver, 6 h l'été.",
            "**Le verrou** se pose à la mort du **premier boss**, pas à l'entrée.",
            "**Un raid en cours** : si tu acceptes de le rejoindre, tu perds les boss déjà morts.",
            "**Temps de combat** : environ 26 minutes pour Barrow Deeps, 30 pour Hyjal, hors trajets et échecs.",
        ],
        "body": [
            ("clip", {"src": "sonya-3d", "name": "Sonya Darkhallow, à Barrow Deeps", "cap": "Rendu 3D réalisé avec les modèles du jeu."}),
            ("h2", "Jour et heure du reset, par région"),
            ("table", {"head": ["Région", "Réinitialisation", "Heure de Paris, en hiver"], "rows": [
                ["**Europe**", "Mercredi 04:00 GMT", "**Mercredi 5 h**"], ["Amérique du Nord et latine", "Mardi 07:00 PST", "Mardi 16 h"], ["Corée", "Jeudi 08:00 KST", "Jeudi 0 h"], ["Taïwan", "Jeudi 07:00 CST", "Jeudi 0 h"]]}),
            ("p", "Le cycle dure une semaine pour les trois raids, **Onyxia comprise**. Dans WoW Classic, elle revenait tous les cinq jours : oublie cette habitude."),
            ("h2", "Comment marche le verrou"),
            ("list", [
                "**Entrer ne t'engage pas.** Tuer les monstres du chemin non plus.",
                "**Le premier boss te lie** à cette instance, avec ce groupe, jusqu'au reset.",
                "**Chaque raid a son propre verrou.** Tuer Onyxia ne bloque ni Hyjal ni Barrow Deeps.",
                "**Rejoindre un raid commencé** ouvre une fenêtre avec le nombre de boss morts. Accepter, c'est renoncer à leur butin pour la semaine.",
            ]),
            ("h2", "Les quatre pièges qui coûtent une semaine"),
            ("cards", [
                ("inv_misc_groupneedmore", "Deux groupes qui veulent fusionner", "Impossible si chacun a déjà tué un boss, même le même. Décide de la taille avant le premier.", None),
                ("inv_misc_grouplooking", "Trouver un remplaçant", "Il lui faut le même verrou que toi, ou aucun boss tué dans ce raid. Demande avant d'inviter.", None),
                ("inv_misc_pocketwatch_01", "Manquer la deuxième soirée", "Les boss tués sans toi comptent quand même pour toi.", None),
                ("inv_misc_note_01", "« Juste un boss » avec des inconnus", "Tu es lié à leur groupe jusqu'au mercredi. Viens avec un autre personnage.", None),
            ]),
            ("h2", "Combien de temps prévoir ?"),
            ("p", "Voici la durée des combats seuls, mesurée sur les victoires que nous avons lues pour nos guides. C'est la somme des durées médianes de chaque boss."),
            ("table", {"head": ["Raid", "Boss", "Temps de combat", "Le plus long"], "rows": [
                ["**Barrow Deeps**", "9", "environ 26 min", "Umbrinoth, 8 min"], ["Dont les 5 premiers", "5", "environ 9 min", "Khalith, 2 min 07"], ["**Hyjal Summit**", "13", "environ 30 min", "Valdrus Blackthorne, 3 min 36"]]}),
            ("p", "Ajoute les déplacements, les monstres du chemin, les pauses et les échecs : c'est là que passe l'essentiel de la soirée. Ces chiffres viennent de groupes qui ont gagné, donc plutôt bien préparés."),
            ("h2", "Une semaine type pour une guilde"),
            ("list", [
                "{i:inv_misc_head_dragon_black} **Mercredi ou jeudi, Onyxia d'abord** : un seul boss, à faire pendant que tout le monde est là.",
                "{i:spell_nature_starfall} **Le même soir ou le lendemain, Hyjal** : 13 boss, c'est le raid à couper en deux si besoin.",
                "{i:inv_misc_key_03} **En fin de semaine, Barrow Deeps** : à 10 joueurs, plus facile à remplir.",
                "{i:inv_misc_pocketwatch_01} **Mardi soir, le rattrapage** : un verrou pris le mardi ne dure que quelques heures. C'est le meilleur soir pour aider des inconnus.",
            ]),
            ("h2", "Barrow Deeps : la porte des quatre derniers boss"),
            ("p", "Cinq boss sont ouverts dès le premier soir. Les quatre suivants sont derrière une porte, qui s'ouvre avec la **Brooch of the Wardens**. Chacun des cinq premiers boss en donne un fragment, et il faut être **Honoré auprès de The Watchers** pour la fabriquer. Surveille cette réputation avant de promettre le raid complet à ton groupe."),
            ("h2", "Ce qu'il faut retenir"),
            ("p", "Retiens le mercredi matin, et une règle simple : avant de tuer un premier boss, demande-toi avec qui tu veux finir la semaine. Le chef de raid, lui, demande le verrou de chacun **avant** d'inviter, pas devant le boss."),
            ("note", "Méthode : horaires annoncés par Blizzard le 4 décembre 2026 ; règles du verrou rapportées par Kami-Labs d'après des guides de joueurs, que nous n'avons pas toutes testées en jeu ; durées médianes tirées de victoires publiques de Warcraft Logs, lues entre le 28 et le 30 décembre 2026."),
        ],
        "faq": [
            ("Quand les raids de WoW Forever se réinitialisent-ils en Europe ?", "Chaque mercredi à 04:00 GMT, soit 5 h en France l'hiver et 6 h l'été, pour les trois raids en même temps."),
            ("Peut-on faire le même raid deux fois par semaine ?", "Pas avec le même personnage : dès le premier boss tué, tu es lié à cette instance jusqu'au mercredi. Un autre personnage a son propre verrou."),
            ("Onyxia se réinitialise-t-elle tous les 5 jours ?", "Non. Dans WoW Forever, elle suit le même rythme d'une semaine que les autres raids."),
        ],
        "links": [
            ("Tous les raids", "wow-forever/raids/"),
            ("Stratégie de Barrow Deeps", "wow-forever/raids/barrow-deeps/guide/"),
            ("Stratégie de Hyjal Summit", "wow-forever/raids/hyjal-summit/guide/"),
            ("Stratégie d'Onyxia", "wow-forever/raids/onyxias-lair/guide/"),
        ],
    },
    "en": {
        "title": "WoW Forever raid reset: day, time and lockout",
        "description": "WoW Forever raid reset: Wednesday 04:00 GMT in Europe, Tuesday 07:00 PST in America. How the lockout works, and how to plan your raid week.",
        "h1": "Raid reset in WoW Forever: when it happens, how the lockout works, and how to plan your week",
        "lede": "**WoW Forever** raids reset **on Wednesday at 04:00 GMT** in Europe and **on Tuesday at 07:00 PST** in America. All three raids restart together. But the lockout does more than remember dead bosses: it **ties you to a group**. Helping with a single boss at the wrong time can cost you the week.",
        "summary": [
            "**Europe**: Wednesday 04:00 GMT. **America**: Tuesday 07:00 PST.",
            "**The lockout** starts when the **first boss** dies, not when you enter.",
            "**A raid in progress**: if you accept to join, you lose the bosses already dead.",
            "**Fight time**: about 26 minutes for Barrow Deeps, 30 for Hyjal, without walking or wipes.",
        ],
        "body": [
            ("clip", {"src": "sonya-3d", "name": "Sonya Darkhallow, in Barrow Deeps", "cap": "3D render made with the game's models."}),
            ("h2", "Reset day and time, by region"),
            ("table", {"head": ["Region", "Reset"], "rows": [
                ["**Europe**", "Wednesday 04:00 GMT"], ["**North and Latin America**", "Tuesday 07:00 PST"], ["Korea", "Thursday 08:00 KST"], ["Taiwan", "Thursday 07:00 CST"]]}),
            ("p", "The cycle is one week for all three raids, **Onyxia included**. In WoW Classic she came back every five days: drop that habit."),
            ("h2", "How the lockout works"),
            ("list", [
                "**Entering does not commit you.** Neither does killing the monsters on the way.",
                "**The first boss ties you** to that instance, with that group, until the reset.",
                "**Each raid has its own lockout.** Killing Onyxia blocks neither Hyjal nor Barrow Deeps.",
                "**Joining a raid in progress** opens a window with the number of dead bosses. Accepting means giving up their loot for the week.",
            ]),
            ("h2", "Four traps that cost you a week"),
            ("cards", [
                ("inv_misc_groupneedmore", "Two groups that want to merge", "Impossible if each has killed a boss, even the same one. Settle the size before the first.", None),
                ("inv_misc_grouplooking", "Finding a substitute", "They need the same lockout as you, or no boss killed in that raid. Ask before you invite.", None),
                ("inv_misc_pocketwatch_01", "Missing the second night", "Bosses killed without you still count for you.", None),
                ("inv_misc_note_01", "\"Just one boss\" with strangers", "You are tied to their group until the reset. Bring another character.", None),
            ]),
            ("h2", "How much time should you plan?"),
            ("p", "Here is the fight time alone, measured on the kills we read for our guides. It is the sum of each boss's median length."),
            ("table", {"head": ["Raid", "Bosses", "Fight time", "Longest"], "rows": [
                ["**Barrow Deeps**", "9", "about 26 min", "Umbrinoth, 8 min"], ["First 5 only", "5", "about 9 min", "Khalith, 2 min 07"], ["**Hyjal Summit**", "13", "about 30 min", "Valdrus Blackthorne, 3 min 36"]]}),
            ("p", "Add walking, monsters on the way, breaks and wipes: that is where most of the evening goes. These figures come from groups that won, so rather well prepared ones."),
            ("h2", "A sample week for a guild"),
            ("list", [
                "{i:inv_misc_head_dragon_black} **First night after the reset, Onyxia first**: a single boss, done while everyone is there.",
                "{i:spell_nature_starfall} **Same night or the next, Hyjal**: 13 bosses, the raid to split in two if needed.",
                "{i:inv_misc_key_03} **Later in the week, Barrow Deeps**: 10 players, easier to fill.",
                "{i:inv_misc_pocketwatch_01} **Last night before the reset, catch-up**: a lockout taken then lasts only a few hours. It is the best night to help strangers.",
            ]),
            ("h2", "Barrow Deeps: the door to the last four bosses"),
            ("p", "Five bosses are open from the first night. The next four are behind a door that opens with the **Brooch of the Wardens**. Each of the first five bosses drops a fragment, and you must be **Honored with The Watchers** to craft it. Keep an eye on that reputation before you promise your group a full clear."),
            ("h2", "The bottom line"),
            ("p", "Remember your reset day, and one simple rule: before you kill a first boss, ask yourself who you want to finish the week with. Raid leaders should check everyone's lockout **before** inviting, not in front of the boss."),
            ("note", "Method: times announced by Blizzard on December 4, 2026; lockout rules reported by Kami-Labs from player guides, not all of which we tested in game; median lengths from public Warcraft Logs kills read between December 28 and 30, 2026."),
        ],
        "faq": [
            ("When do WoW Forever raids reset?", "Every Wednesday at 04:00 GMT in Europe and every Tuesday at 07:00 PST in America, for all three raids at once."),
            ("Can you run the same raid twice a week?", "Not on the same character: once the first boss dies, you are tied to that instance until the reset. Another character has its own lockout."),
            ("Does Onyxia reset every 5 days?", "No. In WoW Forever she follows the same one-week cycle as the other raids."),
        ],
        "links": [
            ("All raids", "wow-forever/raids/"),
            ("Barrow Deeps strategy", "wow-forever/raids/barrow-deeps/guide/"),
            ("Hyjal Summit strategy", "wow-forever/raids/hyjal-summit/guide/"),
            ("Onyxia strategy", "wow-forever/raids/onyxias-lair/guide/"),
        ],
    },
}

# ---------------------------------------------------------------- upgraded raid items
_IT = [("278308", "inv_belt_leather_raidroguehyjalc60_d_01", "Moonsplitter Cord", "Hyjal Summit", 11, "+13 Intelligence, +10 toucher, −6 pénétration des sorts", "+13 Intellect, +10 hit rating, −6 spell penetration"),
       ("278495", "inv_jewelry_amulet_02", "King's Covenant", "Hyjal Summit", 9, "+5 toucher, +2 puissance des sorts, −4 Intelligence", "+5 hit rating, +2 spell power, −4 Intellect"),
       ("278433", "inv_jewelry_ring_39", "Loop of Lingering Echoes", "Hyjal Summit", 8, "+1 Intelligence", "+1 Intellect"),
       ("278270", "inv_cape_cloth_raidwarlockhyjalc60_d_01", "Decayer's Drape", "Hyjal Summit", 7, "+16 puissance des sorts, −2 pénétration des sorts", "+16 spell power, −2 spell penetration"),
       ("278226", "inv_wand_1h_raidhyjalc60_d_01", "Wand of Forgotten Wails", "Hyjal Summit", 6, "+9 DPS à la baguette, +1 puissance des sorts", "+9 wand DPS, +1 spell power"),
       ("17067", "inv_misc_book_07", "Ancient Cornerstone Grimoire", "Onyxia", 6, "+1 puissance des sorts", "+1 spell power"),
       ("18204", "inv_misc_cape_07", "Eskhandar's Pelt", "Barrow Deeps", 5, "+16 puissance d'attaque, −5 Endurance", "+16 attack power, −5 Stamina"),
       ("278666", "inv_bow_1h_raidbarrowc60_d_01", "Crystalstring Hornbow", "Barrow Deeps", 4, "+3,3 DPS de l'arc, +1 toucher", "+3.3 bow DPS, +1 hit rating"),
       ("278499", "inv_bracer_mail_raidshamanhyjalc60_d_01", "Kindred Bands", "Hyjal Summit", 4, "+10 toucher, −5 Intelligence", "+10 hit rating, −5 Intellect"),
       ("278509", "inv_chest_leather_02", "Vest of the Lightless Sky", "Hyjal Summit", 3, "+10 toucher, +7 critique, −8 Endurance", "+10 hit rating, +7 crit rating, −8 Stamina"),
       ("278436", "inv_pants_03", "Leggings of Borrowed Flesh", "Hyjal Summit", 3, "+24 puissance d'attaque à distance, +1 Agilité, −10 Esprit", "+24 ranged attack power, +1 Agility, −10 Spirit"),
       ("228166", "inv_misc_key_15", "Key to the Kingdom", "Onyxia", 3, "+14 critique, +4 dégâts des sorts, −5 Endurance", "+14 crit rating, +4 spell damage, −5 Stamina")]
_items = lambda fr: [[_it(i, ic, n), r, "%d / 20" % k, f if fr else e] for i, ic, n, r, k, f, e in _IT]

RAIDITEMS = {
    "slug": "objets-raids-ameliores-hotfix-14-decembre-wow-forever",
    "date": "2026-12-15", "updated": "2027-01-01", "draft": False, "tag": "tuning", "kind": "up", "class": None,
    "image": ICON + "inv_axe_09.jpg",
    "sources": [
        ("Wowhead : Over 350 Items Buffed from Raids (14 déc. 2026)", "https://www.wowhead.com/forever/news/over-350-items-buffed-from-onyxia-barrow-deeps-hyjal-summit-in-wow-forever-384226"),
        ("Wowhead : Over 250 More Items Buffed, PvP, Tier and Barrow Deeps (15 déc. 2026)", "https://www.wowhead.com/forever/news/over-250-more-items-buffed-in-wow-forever-hotfixes-pvp-gear-tier-gear-and-barrow-384255"),
        ("WoWSims Forever (moteur de simulation)", "https://github.com/wowsims/forever"),
    ],
    "fr": {
        "title": "Objets de raid améliorés WoW Forever : lesquels viser",
        "description": "667 objets améliorés en deux jours dans WoW Forever : ceux qui comptent vraiment, avec avant/après et le nombre de spécialisations qui les portent.",
        "h1": "667 objets améliorés dans WoW Forever : ceux qui méritent vraiment une place dans ton équipement",
        "lede": "Les 14 et 15 décembre 2026, Blizzard a amélioré **667 objets** de **WoW Forever** : butin de raid, ensembles T1 et pièces JcJ. Nous avons croisé cette liste avec nos meilleurs équipements : [up]deux pièces sur trois[/up] viennent d'y gagner. Douze objets sortent du lot, et **une ceinture sert à 11 spécialisations sur 20**.",
        "summary": [
            "{up} **Niveau d'objet** : de 65 à 68, 70 ou 72 pour la plupart des pièces.",
            "{up} **La plus partagée** : Moonsplitter Cord, qui gagne du toucher et sert à 11 spécialisations.",
            "{nerf} **Le revers** : 103 objets [nerf]perdent de l'Endurance[/nerf], échangée contre des statistiques offensives.",
            "**Où aller** : Hyjal Summit donne 8 des 12 objets à viser.",
        ],
        "body": [
            ("clip", {"src": "mage-t1-3d", "name": "L'ensemble T1 du Mage", "cap": "Rendu 3D réalisé avec les modèles du jeu."}),
            ("h2", "Pourquoi cette amélioration ?"),
            ("p", "Blizzard a voulu mieux récompenser l'effort d'un groupe de raid, tout en restant prudent : les hausses sont modestes, pour ne pas faire grimper trop vite la puissance des joueurs."),
            ("h2", "Ce qui a changé, en chiffres"),
            ("table", {"head": ["Niveau d'objet", "Modifications", "Exemples"], "rows": [
                ["65 → [up]68[/up]", "316", "Loop of Lingering Echoes, Leggings of Borrowed Flesh"], ["65 → [up]70[/up]", "214", "Key to the Kingdom, Crystalstring Hornbow"], ["65 → [up]72[/up]", "65", "King's Covenant, Grimstitch Chestpiece"], ["68 → [up]70[/up]", "18", "Pièces déjà revues la veille"]]}),
            ("p", "Le niveau d'objet n'est pas le plus intéressant. Beaucoup de pièces ont reçu **une statistique qu'elles n'avaient pas** : du toucher pour 29 d'entre elles, du critique pour 16, de l'expertise pour 15."),
            ("h2", "Les 12 objets à viser"),
            ("p", "Nous avons retenu douze objets de boss parmi les plus portés dans nos meilleurs équipements, hors ensembles T1. La colonne du milieu compte les spécialisations de dégâts qui les portent."),
            ("table", {"head": ["Objet", "Raid", "Spécialisations", "Ce qui a changé"], "rows": _items(True)}),
            ("p", "À part, un anneau de réputation mérite sa place : {item:275982|inv_jewelry_ring_09|Warden's Signet of Brilliance}, porté par 7 spécialisations de lanceurs de sorts, passe de 65 à 70 et gagne un point de puissance des sorts."),
            ("h2", "Ce que ça veut dire pour toi"),
            ("list", [
                "{up} **Mêlée et Chasseur** : Moonsplitter Cord et Kindred Bands donnent maintenant du toucher. Recompte le tien : tu peux sans doute remplacer une pièce choisie seulement pour ça.",
                "{up} **Lanceurs de sorts** : Decayer's Drape n'avait aucune puissance des sorts, elle en a 16. Si tu l'avais laissée passer, regarde-la de nouveau.",
                "{up} **Mage et Démoniste** : Key to the Kingdom gagne du critique. C'est un bâton : il remplace ton arme et ton objet en main gauche.",
                "{nerf} **Tanks** : vérifie ton Endurance. Plusieurs pièces en ont perdu, et l'infobulle de ton souvenir n'est plus la bonne.",
            ]),
            ("h2", "Combien de tes pièces sont concernées ?"),
            ("p", "Sur les 330 emplacements de nos 20 meilleurs équipements, **218 portent un objet amélioré**, soit 66 %. Le Voleur Combat et le Guerrier Fureur en comptent 13 sur 17 chacun, le Guerrier Armes 8 sur 16 : c'est le moins concerné."),
            ("h2", "Trois vérifications avant ton prochain raid"),
            ("list", [
                "**Relis les objets que tu portes** : un correctif d'objet vaut en principe aussi pour les exemplaires déjà gagnés.",
                "**Refais ton compte de toucher** : c'est la statistique la plus souvent ajoutée.",
                "**Compare avant de dépenser un jeton** : un ancien conseil de début décembre peut être dépassé.",
            ]),
            ("h2", "Ce qu'il faut retenir"),
            ("p", "Ces deux jours n'ont pas bouleversé le classement des objets, mais ils ont rendu le raid plus rentable. Si tu ne dois viser qu'un raid pour tes dégâts, prends Hyjal Summit."),
            ("note", "Méthode : valeurs avant et après relevées par Wowhead les 14 et 15 décembre 2026, réunies dans nos données (375 et 310 objets, dont 18 dans les deux listes). Meilleurs équipements issus de nos simulations WoWSims Forever du 23 décembre, 20 000 combats, niveau 60, cible unique. Nous n'avons pas mesuré le gain de DPS de ce correctif seul. L'expertise et le toucher sont donnés en score, pas en pourcentage."),
        ],
        "faq": [
            ("Quels objets de raid ont été améliorés dans WoW Forever ?", "667 objets les 14 et 15 décembre 2026 : butin de Barrow Deeps, Hyjal Summit et Onyxia, ensembles T1 et équipement JcJ."),
            ("Mes objets déjà gagnés sont-ils améliorés ?", "En principe oui, car le correctif change l'objet lui-même. Relis tes infobulles, car certaines pièces ont aussi perdu de l'Endurance."),
            ("Quel raid donne les meilleurs objets ?", "Hyjal Summit : il donne 8 des 12 objets améliorés que nous avons retenus."),
        ],
        "links": [
            ("Meilleurs objets par spécialisation", "wow-forever/actualites/meilleurs-objets-bis-wow-forever-par-spe-gain-dps/"),
            ("Butin de Hyjal Summit", "wow-forever/raids/hyjal-summit/"),
            ("Butin de Barrow Deeps", "wow-forever/raids/barrow-deeps/"),
            ("Ensembles T1 : bonus et DPS", "wow-forever/actualites/bonus-ensembles-palier-1-mis-a-jour-wow-forever/"),
        ],
    },
    "en": {
        "title": "WoW Forever buffed raid items: which to aim for",
        "description": "667 items buffed in two days in WoW Forever: the ones that really matter, with before and after stats and how many specs wear each of them.",
        "h1": "667 buffed items in WoW Forever: the ones that really deserve a slot in your gear",
        "lede": "On December 14 and 15, 2026, Blizzard buffed **667 items** in **WoW Forever**: raid loot, Tier 1 sets and PvP gear. We matched that list with our best gear: [up]two pieces out of three[/up] in it just got better. Twelve items stand out, and **one belt serves 11 of the 20 specs**.",
        "summary": [
            "{up} **Item level**: from 65 to 68, 70 or 72 for most pieces.",
            "{up} **Most shared**: Moonsplitter Cord, which gains hit rating and serves 11 specs.",
            "{nerf} **The downside**: 103 items [nerf]lose Stamina[/nerf], traded for offensive stats.",
            "**Where to go**: Hyjal Summit drops 8 of the 12 items to aim for.",
        ],
        "body": [
            ("clip", {"src": "mage-t1-3d", "name": "The Mage Tier 1 set", "cap": "3D render made with the game's models."}),
            ("h2", "Why this buff?"),
            ("p", "Blizzard wanted to reward a raid group's effort more while staying careful: the gains are modest, so that player power does not climb too fast."),
            ("h2", "What changed, in numbers"),
            ("table", {"head": ["Item level", "Changes", "Examples"], "rows": [
                ["65 → [up]68[/up]", "316", "Loop of Lingering Echoes, Leggings of Borrowed Flesh"], ["65 → [up]70[/up]", "214", "Key to the Kingdom, Crystalstring Hornbow"], ["65 → [up]72[/up]", "65", "King's Covenant, Grimstitch Chestpiece"], ["68 → [up]70[/up]", "18", "Pieces already changed the day before"]]}),
            ("p", "Item level is not the interesting part. Many pieces received **a stat they did not have**: hit rating for 29 of them, crit for 16, expertise for 15."),
            ("h2", "The 12 items to aim for"),
            ("p", "We kept twelve boss drops among the most worn in our best gear, Tier 1 sets aside. The middle column counts the damage specs that wear them."),
            ("table", {"head": ["Item", "Raid", "Specs", "What changed"], "rows": _items(False)}),
            ("p", "One reputation ring deserves a mention too: {item:275982|inv_jewelry_ring_09|Warden's Signet of Brilliance}, worn by 7 caster specs, goes from 65 to 70 and gains one point of spell power."),
            ("h2", "What it means for you"),
            ("list", [
                "{up} **Melee and Hunter**: Moonsplitter Cord and Kindred Bands now give hit rating. Count yours again: you can probably swap out a piece you only wore for hit.",
                "{up} **Casters**: Decayer's Drape had no spell power at all, now it has 16. If you passed on it, look again.",
                "{up} **Mage and Warlock**: Key to the Kingdom gains crit. It is a staff: it takes the place of your weapon and your off-hand.",
                "{nerf} **Tanks**: check your Stamina. Several pieces lost some, and the tooltip you remember is out of date.",
            ]),
            ("h2", "How many of your pieces are affected?"),
            ("p", "Of the 330 slots in our 20 best gear sets, **218 hold a buffed item**, or 66%. Combat Rogue and Fury Warrior have 13 out of 17 each, Arms Warrior 8 out of 16: the least affected."),
            ("h2", "Three checks before your next raid"),
            ("list", [
                "**Read your current items again**: an item hotfix normally applies to copies you already own too.",
                "**Count your hit rating again**: it is the stat added most often.",
                "**Compare before you spend a token**: advice from early December may be out of date.",
            ]),
            ("h2", "The bottom line"),
            ("p", "These two days did not turn the item rankings upside down, but they made raiding pay better. If you only aim for one raid for your damage, make it Hyjal Summit."),
            ("note", "Method: before and after values listed by Wowhead on December 14 and 15, 2026, gathered in our data (375 and 310 items, 18 of them on both lists). Best gear from our WoWSims Forever simulations of December 23, 20,000 fights, level 60, single target. We did not measure the DPS gain of this hotfix alone. Hit and expertise are given as rating, not percent."),
        ],
        "faq": [
            ("Which raid items were buffed in WoW Forever?", "667 items on December 14 and 15, 2026: loot from Barrow Deeps, Hyjal Summit and Onyxia, Tier 1 sets and PvP gear."),
            ("Are items I already own buffed?", "Normally yes, because the hotfix changes the item itself. Read your tooltips again, because some pieces also lost Stamina."),
            ("Which raid has the best items?", "Hyjal Summit: it drops 8 of the 12 buffed items we picked."),
        ],
        "links": [
            ("Best items by spec", "wow-forever/actualites/meilleurs-objets-bis-wow-forever-par-spe-gain-dps/"),
            ("Hyjal Summit loot", "wow-forever/raids/hyjal-summit/"),
            ("Barrow Deeps loot", "wow-forever/raids/barrow-deeps/"),
            ("Tier 1 sets: bonuses and DPS", "wow-forever/actualites/bonus-ensembles-palier-1-mis-a-jour-wow-forever/"),
        ],
    },
}

REWRITES_C = {a["slug"]: a for a in (CRAFT, SETS, RESET, RAIDITEMS)}
