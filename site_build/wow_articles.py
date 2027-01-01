"""BrokenMeta's own WoW: Forever news articles (/wow-forever/actualites/<slug>/).

Why (SEO pass 2026-10-04): the news page is a headline index that sends readers to Wowhead / Blizzard. Our own
articles start from one of those news items and add what only this site has: simulated numbers from our engines,
the dungeon loot data, links to the class guides. The user wants an article for every class or item buff/nerf,
even when Wowhead was first, because tuning is what the site is about.

Rules for every article:
  - facts from the cited source, rewritten (never copied); our own analysis clearly separated and its method stated;
  - `draft: True` until the user has proof-read it: a draft is rendered with noindex, left out of the sitemap,
    the news page and the home page, so it can be previewed at its URL without being published;
  - `updated` moves when the text changes (shown on the page and in NewsArticle.dateModified);
  - `kind` is the overall verdict shown as a coloured badge on the article and its card: "up", "nerf" or "eq"
    (balance change: neither clearly better nor worse);
  - keywords players actually search ("WoW Forever", the class + spec, "build", "patch", "nerf"/"buff", the item
    names) go into the title, the first paragraph, the h2s and the FAQ, written as normal sentences.

Two formats (`format`, default "article"):
  - "article": a full analysis (simulation, data), written for class/item buffs and nerfs;
  - "brief" (brève, 2026-10-04): a short page for any other important headline, so the reader stays on the site:
    a lede of 3-4 sentences rewritten in our own words, then a "Ce que ça change pour toi" / "What it means for
    you" h2 with a few lines and `links` to our own pages (class guide, dungeon page, simulator, talents...).
    A brief WITHOUT links is rendered noindex (a bare summary of someone else's news adds nothing for Google).
    `kind` may be None for a brief (no up/nerf verdict).

`summary` (per language, optional, 2026-12-05): 3-4 one-line bullets shown as an "L'essentiel" / "Key takeaways" box under the lede
(skill .claude/skills/brokenmeta-article). Blocks of `body` (per language): ("p", text), ("h2", text), ("list", [text, ...]), ("table", {"head": [...],
"rows": [[...], ...]}), ("note", text). `faq` is a list of (question, answer).

Inline markup (rendered by the `artfmt` filter in build_site.py, after HTML-escaping the text):
  **bold**                      key words
  {up} {nerf} {eq}              coloured badge UP / NERF / ÉQUILIBRAGE (BALANCE in English), at the start of a line
  [up]x[/up] [nerf]x[/nerf] [eq]x[/eq]   text coloured green / red / orange (numbers, verdicts)
  {i:icon_name}                 small game icon (wow.zamimg.com icon name, the CDN the site already uses)

  {item:18329|inv_misc_gem_02|Name}   icon + name linked to Wowhead, tooltip on hover (also spell:, quest:, npc:; the icon may be empty). Use it for every item, spell or quest named
  {spec:mage-fire} {spec:mage-fire|Fire}   icon of a spec (assets/img/spec), alone or kept on the same line as its name

User rule of 2026-12-27: a short news item is written as a real article too (intro, context, change, explanation with our own figures, what to do, conclusion), never three lines and a list.

("clip", {"src": name of site_build/video/articles/<name>.mp4 + .jpg, "name": title, "cap": caption}) a 3D loop (social_content/reels/onyxia/tour.js);
("boss", {"raid": "barrow-deeps", "boss": "sonya", "only": [spell ids]}) the animated diagrams of the raid guide.
Visual blocks: ("duel", {"a": text, "b": text, "rows": [(spec image, label, colour, value a, value b, verdict), ...]}) two options compared spec by spec. More (so an article is not a wall of text): ("cards", [(icon_name, title, subtitle, kind), ...]) tiles with a
big icon and a UP/NERF/ÉQUILIBRAGE badge; ("bars", {"unit": "DPS", "rows": [(label, before, after), ...]}) a
before/after bar chart drawn in CSS.
"""
import os
import re

ARTICLES = [
    {
        "slug": "guerrier-fureur-buff-bloodthirst",
        "date": "2026-10-04",
        "updated": "2026-10-04",
        "draft": False,
        "tag": "tuning",
        "kind": "up",
        "class": "warrior",
        "image": "assets/img/spec/warrior-fury.png",
        "sources": [
            ("Wowhead : Warrior Updates in Today's WoW: Forever Beta Build (2 Oct. 2026)",
             "https://www.wowhead.com/forever/news/warrior-updates-in-todays-wow-forever-beta-build-383230"),
        ],
        "fr": {
            "title": "Buff du Guerrier Fureur dans WoW: Forever : +3,9 % de DPS",
            "description": "Bloodthirst passe de 35 à 45 % de puissance d'attaque, les critiques rendent plus de rage. Simulé au niveau 60 : +3,9 % de DPS en Fureur, +0,9 % en Armes.",
            "h1": "Guerrier Fureur : le buff du 2 octobre dans WoW Forever, simulé",
            "lede": "Le patch de la bêta de **WoW Forever** du 2 octobre 2026 est un **buff pour le Guerrier Fureur** : plus de rage sur les coups critiques, un **Bloodthirst** (Sanguinaire) plus fort et un arbre de talents Fureur réorganisé. Nous avons passé les changements chiffrés dans notre simulateur DPS niveau 60 : [up]+3,9 % de DPS en Fureur[/up], [up]+0,9 % en Armes[/up].",
            "body": [
                ("cards", [("spell_nature_bloodlust", "Sanguinaire (Bloodthirst)", "35 % → 45 % de puissance d'attaque", "up"),
                           ("ability_whirlwind", "Tourbillon (Whirlwind)", "Toujours avec les deux armes", "up"),
                           ("ability_dualwield", "Spécialisation Ambidextrie", "Plus de toucher en main gauche", "nerf"),
                           ("ability_ghoulfrenzy", "Rafale (Flurry)", "Demande Souhait mortel au lieu d'Enrager", "eq")]),
                ("h2", "Patch du Guerrier dans WoW Forever : tous les changements"),
                ("list", [
                    "{up} **Rage des coups critiques** : un critique rapporte maintenant [up]100 % de rage en plus[/up] au lieu de 75 %.",
                    "{up} {i:spell_nature_bloodlust} **Bloodthirst** (Sanguinaire) : son ratio de puissance d'attaque passe de 35 % à [up]45 %[/up].",
                    "{up} {i:ability_whirlwind} **Whirlwind** (Tourbillon) frappe désormais toujours avec les deux armes, sans talent. **Raging Blows** réduit de 3 le coût en rage de Cleave et de Whirlwind.",
                    "{up} Nouveau talent **Furious Precision** (rang 3 de Fureur) : [up]+4/7/10 % de chances de toucher[/up] avec la main gauche.",
                    "{nerf} {i:ability_dualwield} Bug corrigé : **Dual Wield Specialization** donnait son bonus de toucher aux deux armes. Elle [nerf]n'en donne plus du tout à la main gauche[/nerf].",
                    "{nerf} {i:spell_nature_stoneclawtotem} **Unbridled Wrath** ne donne plus deux fois plus de rage avec une arme à deux mains, et {i:spell_shadow_summonimp} **Blood Craze** ne se déclenche plus sur Bloodthirst.",
                    "{eq} Talents supprimés : Improved Cleave et Boundless Rage (Fureur), Toughness (Protection). Nouveaux talents : **Lingering Rage** (rang 2) et **Gore Drinker** (rang 6).",
                    "{eq} {i:ability_ghoulfrenzy} **Flurry** (Rafale) demande maintenant **Death Wish** (Souhait mortel) au lieu d'Enrage. **Berserker Rage** arrive au niveau 30 (au lieu de 32), Improved Berserker Rage passe au rang 5.",
                    "{eq} **Guerrier Protection** : Iron Will et Improved Bloodrage remontent au rang 1, Anticipation et Improved Revenge au rang 2, Improved Disarm au rang 3, Improved Shield Bash au rang 4.",
                ]),
                ("h2", "Combien de DPS en plus pour le Guerrier : la simulation"),
                ("p", "Même personnage **niveau 60**, même équipement, mêmes combats : 20 000 combats de 3 minutes contre un boss, avec les mêmes tirages aléatoires avant et après. Seuls les deux changements chiffrés sont appliqués."),
                ("bars", {"unit": "DPS", "before": "Avant", "after": "Après", "rows": [("Guerrier Fureur", 497.9, 517.4), ("Guerrier Armes", 490.3, 494.8)]}),
                ("table", {"head": ["Spécialisation", "DPS avant", "Bloodthirst à 45 %", "+ rage des critiques", "Écart"],
                           "rows": [["**Guerrier Fureur** (deux armes)", "497,9", "515,2 ([up]+3,5 %[/up])", "517,4", "[up]+3,9 %[/up]"],
                                    ["**Guerrier Armes** (arme à deux mains)", "490,3", "490,3 (inchangé)", "494,8", "[up]+0,9 %[/up]"]]}),
                ("h2", "Ce que ça change pour ton build Guerrier"),
                ("list", [
                    "**Le Guerrier Fureur est le grand gagnant** : Bloodthirst représente environ 13 % de ses dégâts dans notre simulation, donc 10 points de ratio en plus se voient tout de suite.",
                    "**Le Guerrier Armes gagne très peu** sur ces deux lignes : il n'utilise pas Bloodthirst, seule la rage des critiques l'aide un peu.",
                    "En Fureur, pense au nouveau talent **Furious Precision** : sans le bonus de toucher de Dual Wield Specialization, c'est lui qui fait toucher ta main gauche.",
                    "La réorganisation des talents (Flurry, Furious Precision, Whirlwind à deux armes) n'est [eq]pas encore dans le simulateur[/eq] : son effet n'est pas compté ici.",
                ]),
                ("note", "Méthode : simulateur DPS niveau 60 de BrokenMeta, personnage d'exemple Fureur (et la même base avec une épée à deux mains pour Armes), 20 000 combats par scénario. La bêta change souvent : ces chiffres valent pour le build du 2 octobre."),
            ],
            "faq": [
                ("Le Guerrier Fureur a-t-il été buff dans WoW Forever ?", "Oui. Le patch de la bêta du 2 octobre 2026 monte Bloodthirst de 35 à 45 % de puissance d'attaque et la rage des critiques de 75 à 100 %. Notre simulateur niveau 60 mesure +3,9 % de DPS en Fureur."),
                ("Le Guerrier Armes est-il touché par le patch du 2 octobre ?", "Peu : il ne gagne que +0,9 % de DPS dans notre simulation, grâce à la rage des coups critiques. Le buff de Bloodthirst ne le concerne pas."),
            ],
            "links": [
                ("Guide Guerrier Fureur", "wow-forever/guides/warrior/fury/"),
                ("Guide Guerrier Armes", "wow-forever/guides/warrior/arms/"),
                ("Calculateur de talents Guerrier", "wow-forever/talents/warrior/"),
            ],
        },
        "en": {
            "title": "Fury Warrior buff in WoW: Forever: +3.9% DPS, simulated",
            "description": "Bloodthirst goes from 35% to 45% attack power and crits give more rage. Simulated at level 60: +3.9% DPS for Fury, +0.9% for Arms.",
            "h1": "Fury Warrior: the October 2 buff in WoW Forever, simulated",
            "lede": "The October 2, 2026 **WoW Forever** beta patch is a **Fury Warrior buff**: more rage from critical strikes, a stronger **Bloodthirst** and a reorganized Fury talent tree. We ran the numeric changes through our level-60 DPS simulator: [up]+3.9% DPS for Fury[/up], [up]+0.9% for Arms[/up].",
            "body": [
                ("cards", [("spell_nature_bloodlust", "Bloodthirst", "35% → 45% attack power", "up"),
                           ("ability_whirlwind", "Whirlwind", "Always with both weapons", "up"),
                           ("ability_dualwield", "Dual Wield Specialization", "No more off-hand hit", "nerf"),
                           ("ability_ghoulfrenzy", "Flurry", "Requires Death Wish instead of Enrage", "eq")]),
                ("h2", "WoW Forever Warrior patch: every change"),
                ("list", [
                    "{up} **Critical strike rage**: a crit now generates [up]100% more rage[/up] instead of 75%.",
                    "{up} {i:spell_nature_bloodlust} **Bloodthirst**: its attack power ratio goes from 35% to [up]45%[/up].",
                    "{up} {i:ability_whirlwind} **Whirlwind** now always strikes with both weapons, no talent needed. **Raging Blows** reduces the rage cost of Cleave and Whirlwind by 3.",
                    "{up} New talent **Furious Precision** (Fury row 3): [up]+4/7/10% chance to hit[/up] with off-hand attacks.",
                    "{nerf} {i:ability_dualwield} Bug fix: **Dual Wield Specialization** gave its hit bonus to both weapons. It [nerf]no longer gives any hit to the off-hand[/nerf].",
                    "{nerf} {i:spell_nature_stoneclawtotem} **Unbridled Wrath** no longer gives twice as much rage with a two-handed weapon, and {i:spell_shadow_summonimp} **Blood Craze** no longer triggers from Bloodthirst.",
                    "{eq} Removed talents: Improved Cleave and Boundless Rage (Fury), Toughness (Protection). New talents: **Lingering Rage** (row 2) and **Gore Drinker** (row 6).",
                    "{eq} {i:ability_ghoulfrenzy} **Flurry** now requires **Death Wish** instead of Enrage. **Berserker Rage** is available at level 30 (was 32), Improved Berserker Rage moves to row 5.",
                    "{eq} **Protection Warrior**: Iron Will and Improved Bloodrage move up to row 1, Anticipation and Improved Revenge to row 2, Improved Disarm to row 3, Improved Shield Bash to row 4.",
                ]),
                ("h2", "How much DPS the Warrior gains: the simulation"),
                ("p", "Same **level-60** character, same gear, same fights: 20,000 three-minute boss fights with identical random rolls before and after. Only the two numeric changes are applied."),
                ("bars", {"unit": "DPS", "before": "Before", "after": "After", "rows": [("Fury Warrior", 497.9, 517.4), ("Arms Warrior", 490.3, 494.8)]}),
                ("table", {"head": ["Spec", "DPS before", "Bloodthirst at 45%", "+ crit rage", "Change"],
                           "rows": [["**Fury Warrior** (dual wield)", "497.9", "515.2 ([up]+3.5%[/up])", "517.4", "[up]+3.9%[/up]"],
                                    ["**Arms Warrior** (two-hander)", "490.3", "490.3 (unchanged)", "494.8", "[up]+0.9%[/up]"]]}),
                ("h2", "What it means for your Warrior build"),
                ("list", [
                    "**Fury Warrior is the big winner**: Bloodthirst is about 13% of its damage in our simulation, so 10 more ratio points show right away.",
                    "**Arms Warrior gains very little** from these two lines: it does not use Bloodthirst, only the crit rage helps a little.",
                    "As Fury, look at the new **Furious Precision** talent: without Dual Wield Specialization's hit bonus, it is what makes your off-hand connect.",
                    "The talent reorganization (Flurry, Furious Precision, dual-weapon Whirlwind) is [eq]not in the simulator yet[/eq]: its effect is not counted here.",
                ]),
                ("note", "Method: BrokenMeta level-60 DPS simulator, sample Fury character (and the same base with a two-handed sword for Arms), 20,000 fights per scenario. The beta changes often: these numbers are for the October 2 build."),
            ],
            "faq": [
                ("Was Fury Warrior buffed in WoW Forever?", "Yes. The October 2, 2026 beta patch raises Bloodthirst from 35% to 45% attack power and crit rage from 75% to 100%. Our level-60 simulator measures +3.9% DPS for Fury."),
                ("Is Arms Warrior affected by the October 2 patch?", "Barely: it only gains +0.9% DPS in our simulation, from the crit rage. The Bloodthirst buff does not apply to it."),
            ],
            "links": [
                ("Fury Warrior guide", "wow-forever/guides/warrior/fury/"),
                ("Arms Warrior guide", "wow-forever/guides/warrior/arms/"),
                ("Warrior talent calculator", "wow-forever/talents/warrior/"),
            ],
        },
    },
    {
        "slug": "colliers-des-livres-nerf-alternatives",
        "date": "2026-10-04",
        "updated": "2026-10-04",
        "draft": False,
        "tag": "tuning",
        "kind": "nerf",
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_jewelry_necklace_11.jpg",
        "sources": [
            ("Wowhead : Necklace Rewards from Collecting Books Nerfed to Uncommon Quality (3 Oct. 2026)",
             "https://www.wowhead.com/forever/news/necklace-rewards-from-collecting-books-nerfed-to-uncommon-quality-in-wow-forever-383231"),
            ("Wowhead : Erudite's Amulet", "https://www.wowhead.com/forever/item=277204/erudites-amulet"),
            ("Wowhead : Scholarly Pendant", "https://www.wowhead.com/forever/item=277203/scholarly-pendant"),
        ],
        "fr": {
            "title": "Colliers des livres nerfés : quel collier au niveau 30",
            "description": "Erudite's Amulet et Scholarly Pendant passent en qualité inhabituelle. Les colliers de donjon qui les remplacent, spécialisation par spécialisation.",
            "h1": "Nerf des colliers des livres dans WoW Forever : le meilleur collier au niveau 30",
            "lede": "**Nerf** dans la bêta de **WoW Forever** : les deux colliers de la quête **Friend of the Library**, obtenue en rapportant 10 livres au bibliothécaire de sa faction, passent [nerf]de qualité rare à inhabituelle[/nerf]. Nous avons cherché le **meilleur collier** pour chaque spécialisation vers le **niveau 30**, avec les poids de stats de notre simulateur DPS.",
            "body": [
                ("cards", [("inv_jewelry_necklace_01", "Erudite's Amulet", "Rare → inhabituel", "nerf"),
                           ("inv_jewelry_necklace_11", "Scholarly Pendant", "Rare → inhabituel", "nerf"),
                           ("inv_jewelry_necklace_06", "Ghostshard Talisman", "Meilleur collier physique au niveau 30", "up"),
                           ("inv_jewelry_necklace_03", "Scorn's Icy Choker", "Meilleur collier de lanceur de sorts", "up")]),
                ("h2", "Ce qui change sur les colliers des livres"),
                ("list", [
                    "{nerf} {i:inv_jewelry_necklace_01} **Erudite's Amulet** : maintenant [nerf]+2 Agilité et +3 Endurance[/nerf] (niveau d'objet 23).",
                    "{nerf} {i:inv_jewelry_necklace_11} **Scholarly Pendant** : maintenant [nerf]+3 Endurance et +2 Esprit[/nerf] (niveau d'objet 23).",
                    "{eq} La récompense des **20 livres** perd 5 niveaux d'objet (40 vers 35) mais [up]n'est plus réservée à une classe[/up].",
                ]),
                ("h2", "Ce que valent ces colliers après le nerf"),
                ("p", "Pour une spécialisation DPS, [nerf]presque rien[/nerf] : 2 points d'Agilité pèsent très peu face à de la puissance d'attaque ou de sorts, et l'Esprit ne compte pas dans nos simulations de dégâts. Ils restent un **bon collier d'attente** : avant le niveau 28, nos données de donjon n'ont aucun collier meilleur."),
                ("h2", "Le meilleur collier de donjon vers le niveau 30, par spécialisation"),
                ("table", {"head": ["Spécialisations", "Meilleur collier", "Stats", "Où le trouver"],
                           "rows": [["Guerrier, Voleur, Chasseur, Paladin Vindicte, Druide Farouche", "{i:inv_jewelry_necklace_06} **Ghostshard Talisman**", "[up]+14 puissance d'attaque[/up], +9 Endurance (niveau 30 requis)", "Monastère écarlate, Azshir the Sleepless"],
                                    ["Mage, Prêtre Ombre, Démoniste, Chaman Élémentaire, Druide Équilibre", "{i:inv_jewelry_necklace_03} **Scorn's Icy Choker**", "[up]+6 Intelligence, +7 puissance des sorts[/up], +5 Endurance (niveau 30 requis)", "Monastère écarlate, Scorn"],
                                    ["Chaman Amélioration", "**Scorn's Icy Choker**, de peu devant Ghostshard Talisman", "", "Monastère écarlate"]]}),
                ("p", "Le **Chaman Amélioration** est le seul cas serré : ses sorts profitent de la puissance des sorts, si bien que les deux colliers se valent presque dans notre simulation."),
                ("note", "Méthode : chaque collier est classé avec les poids de stats que notre simulateur calcule pour chaque spécialisation DPS (puissance d'attaque, puissance des sorts, toucher, critique). L'Endurance et l'Esprit ne sont pas comptés, et les poids sont calculés sur un personnage de niveau 30. Les tanks et les soigneurs ne sont pas couverts."),
            ],
            "faq": [
                ("Les colliers de la quête des livres ont-ils été nerfés dans WoW Forever ?", "Oui. Erudite's Amulet et Scholarly Pendant, récompenses de Friend of the Library, sont passés de qualité rare à inhabituelle : +2 Agilité et +3 Endurance pour l'un, +3 Endurance et +2 Esprit pour l'autre."),
                ("Quel est le meilleur collier au niveau 30 dans WoW Forever ?", "Dans nos données de donjon : Ghostshard Talisman pour les classes physiques et Scorn's Icy Choker pour les lanceurs de sorts, tous deux au Monastère écarlate."),
            ],
            "links": [
                ("Butin du Monastère écarlate", "wow-forever/dungeons/scarlet-monastery/"),
                ("Tous les objets des donjons", "wow-forever/dungeons/tous-les-objets/"),
            ],
        },
        "en": {
            "title": "Book necklaces nerfed: which necklace to wear at level 30",
            "description": "Erudite's Amulet and Scholarly Pendant drop to uncommon quality. The dungeon necklaces that replace them, spec by spec.",
            "h1": "WoW Forever book necklace nerf: the best necklace at level 30",
            "lede": "A **nerf** in the **WoW Forever** beta: the two necklaces from the **Friend of the Library** quest, earned by handing 10 books to your faction's librarian, go [nerf]from rare to uncommon quality[/nerf]. We looked for the **best necklace** for every spec around **level 30**, using our DPS simulator's stat weights.",
            "body": [
                ("cards", [("inv_jewelry_necklace_01", "Erudite's Amulet", "Rare → uncommon", "nerf"),
                           ("inv_jewelry_necklace_11", "Scholarly Pendant", "Rare → uncommon", "nerf"),
                           ("inv_jewelry_necklace_06", "Ghostshard Talisman", "Best physical necklace at level 30", "up"),
                           ("inv_jewelry_necklace_03", "Scorn's Icy Choker", "Best caster necklace", "up")]),
                ("h2", "What changes on the book necklaces"),
                ("list", [
                    "{nerf} {i:inv_jewelry_necklace_01} **Erudite's Amulet**: now [nerf]+2 Agility and +3 Stamina[/nerf] (item level 23).",
                    "{nerf} {i:inv_jewelry_necklace_11} **Scholarly Pendant**: now [nerf]+3 Stamina and +2 Spirit[/nerf] (item level 23).",
                    "{eq} The **20-book** reward loses 5 item levels (40 to 35) but [up]is no longer class-restricted[/up].",
                ]),
                ("h2", "What the necklaces are worth after the nerf"),
                ("p", "For a DPS spec, [nerf]almost nothing[/nerf]: 2 Agility weighs very little next to attack or spell power, and Spirit does not count in our damage simulations. They are still a **fine placeholder**: before level 28, our dungeon data has no better necklace."),
                ("h2", "Best dungeon necklace around level 30, by spec"),
                ("table", {"head": ["Specs", "Best necklace", "Stats", "Where to get it"],
                           "rows": [["Warrior, Rogue, Hunter, Retribution Paladin, Feral Druid", "{i:inv_jewelry_necklace_06} **Ghostshard Talisman**", "[up]+14 attack power[/up], +9 Stamina (requires level 30)", "Scarlet Monastery, Azshir the Sleepless"],
                                    ["Mage, Shadow Priest, Warlock, Elemental Shaman, Balance Druid", "{i:inv_jewelry_necklace_03} **Scorn's Icy Choker**", "[up]+6 Intellect, +7 spell power[/up], +5 Stamina (requires level 30)", "Scarlet Monastery, Scorn"],
                                    ["Enhancement Shaman", "**Scorn's Icy Choker**, just ahead of Ghostshard Talisman", "", "Scarlet Monastery"]]}),
                ("p", "**Enhancement Shaman** is the only close call: its spells use spell power, so both necklaces come out almost even in our simulation."),
                ("note", "Method: each necklace is ranked with the stat weights our simulator computes for every DPS spec (attack power, spell power, hit, crit). Stamina and Spirit are not counted, and the weights are computed on a level-30 character. Tanks and healers are not covered."),
            ],
            "faq": [
                ("Were the book quest necklaces nerfed in WoW Forever?", "Yes. Erudite's Amulet and Scholarly Pendant, rewards of Friend of the Library, went from rare to uncommon quality: +2 Agility and +3 Stamina for one, +3 Stamina and +2 Spirit for the other."),
                ("What is the best necklace at level 30 in WoW Forever?", "In our dungeon data: Ghostshard Talisman for physical classes and Scorn's Icy Choker for casters, both in Scarlet Monastery."),
            ],
            "links": [
                ("Scarlet Monastery loot", "wow-forever/dungeons/scarlet-monastery/"),
                ("All dungeon items", "wow-forever/dungeons/tous-les-objets/"),
            ],
        },
    },
    {
        "slug": "metiers-equipement-bonus-wow-forever",
        "format": "brief",
        "date": "2026-10-05",
        "updated": "2026-10-05",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/trade_blacksmithing.jpg",
        "sources": [
            ("Wowhead : Professions get Fun Thematic Gear Bonuses in WoW: Forever (4 Oct. 2026)",
             "https://www.wowhead.com/news=383236/professions-get-fun-thematic-gear-bonuses-in-wow-forever"),
        ],
        "fr": {
            "title": "WoW Forever : de l'équipement qui aide vos métiers",
            "description": "WoW Forever ajoute des pièces d'équipement thématiques pour les métiers : vitesse de cuisine, marteau de forgeron lancé. Ce qu'on sait.",
            "h1": "WoW Forever : du matériel de métier qui sert aussi au combat",
            "lede": "La bêta de **WoW Forever** introduit des objets d'équipement liés aux métiers. Dans les Mines de la Mort, on trouve des pièces comme les **Smelting Pants** (utiles aux mineurs de bas niveau) et, depuis la dernière build, la **Cookie's Stirring Rod**, une baguette qui accélère la cuisine. L'**Arcanite Blacksmith Hammer** est une arme de jet qui peut étourdir la cible et remplace aussi le marteau de forgeron qu'on garde en sac. Ce sont des bonus de progression « horizontale » : ils ne rendent pas forcément plus fort.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Cuisine** : la Cookie's Stirring Rod se farme dans les Mines de la Mort et sert à tous les utilisateurs de baguette.",
                    "**Forge** : l'Arcanite Blacksmith Hammer libère un emplacement de sac, en plus de son effet d'étourdissement.",
                    "**Mineurs** : les Smelting Pants aident surtout pendant les premiers niveaux.",
                    "Ces objets sont des **bonus de confort**, pas des gains de puissance : à farmer par intérêt pour le métier.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Mines de la Mort : butin", "wow-forever/dungeons/deadmines/"),
                ("Guide Cuisine", "wow-forever/professions/cooking/"),
                ("Guide Forge", "wow-forever/professions/blacksmithing/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Gear That Boosts Your Professions",
            "description": "WoW Forever adds profession-themed gear: faster cooking, a throwable Blacksmith Hammer. What we know so far from the beta.",
            "h1": "WoW Forever: profession gear that also works in combat",
            "lede": "The **WoW Forever** beta introduces gear tied to professions. The Deadmines drops pieces such as the **Smelting Pants** (handy for low-level miners) and, since the latest build, **Cookie's Stirring Rod**, a wand that speeds up cooking. The **Arcanite Blacksmith Hammer** is a throwing weapon that can stun its target and also counts as the blacksmith hammer you would otherwise carry in your bags. These are \"horizontal progression\" rewards: they do not necessarily make you stronger.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Cooking**: Cookie's Stirring Rod drops in the Deadmines and works for any wand user.",
                    "**Blacksmithing**: the Arcanite Blacksmith Hammer frees a bag slot, on top of its stun chance.",
                    "**Miners**: the Smelting Pants mostly help during the first levels.",
                    "These are **quality-of-life bonuses**, not power upgrades: farm them if you care about the profession.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Deadmines loot", "wow-forever/dungeons/deadmines/"),
                ("Cooking guide", "wow-forever/professions/cooking/"),
                ("Blacksmithing guide", "wow-forever/professions/blacksmithing/"),
            ],
        },
    },
    {
        "slug": "student-fodder-xp-repose-wow-forever",
        "format": "brief",
        "date": "2026-10-05",
        "updated": "2026-10-05",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_misc_food_15.jpg",
        "sources": [
            ("Wowhead : Student Fodder Doesn't Give Rested Experience in WoW: Forever (4 Oct. 2026)",
             "https://www.wowhead.com/news=383243/student-fodder-doesnt-give-rested-experience-in-wow-forever"),
        ],
        "fr": {
            "title": "WoW Forever : Student Fodder sans XP de repos",
            "description": "Dans la bêta de WoW Forever, Student Fodder ne donne plus d'expérience de repos. Les autres moyens d'xp plus vite pendant le leveling.",
            "h1": "WoW Forever : Student Fodder n'accorde plus d'expérience de repos",
            "lede": "La quête du sac de couchage, venue de Season of Discovery, revient dans **WoW Forever**. Sa récompense **Student Fodder** donnait quatre barres d'expérience de repos ; dans la bêta, cet effet est supprimé. Il rend toujours instantanément une partie de la ressource de ta classe, et applique **Trail Snack** : +60 % de vitesse pendant 0,75 seconde et des soins sur la durée (175 par tick).",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "Ne compte plus sur Student Fodder pour **monter plus vite** : il sert désormais de soin et de ressource.",
                    "Le **feu de camp** donne une barre d'expérience de repos, utilisable une fois par heure.",
                    "Presque toutes les **nouvelles nourritures** donnent +5 % d'expérience, et le **Cozy Sleeping Bag** jusqu'à +3 % pendant une heure.",
                    "Les **talents d'héritage** faciliteront aussi le leveling des personnages suivants.",
                ]),
            ],
            "faq": [],
            "links": [
                ("FAQ WoW Forever", "wow-forever/faq/"),
                ("Cuisine : nourritures", "wow-forever/professions/cooking/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Student Fodder Loses Rested XP",
            "description": "In the WoW Forever beta, Student Fodder no longer grants rested experience. The other ways to level faster are still there.",
            "h1": "WoW Forever: Student Fodder no longer gives rested experience",
            "lede": "The Sleeping Bag quest chain from Season of Discovery returns in **WoW Forever**. Its reward **Student Fodder** used to give four bars of rested experience; in the beta that effect is gone. It still restores part of your class resource instantly and now applies **Trail Snack**: a 60% speed boost for 0.75 seconds plus healing over time (175 per tick).",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "Do not count on Student Fodder to **level faster**: it is now a heal and resource item.",
                    "Resting at a **campfire** grants one bar of rested experience, once per hour.",
                    "Almost all **new food buffs** give +5% experience, and the **Cozy Sleeping Bag** up to +3% for an hour.",
                    "**Legacy talents** will also make levelling easier on later characters.",
                ]),
            ],
            "faq": [],
            "links": [
                ("WoW Forever FAQ", "wow-forever/faq/"),
                ("Cooking: food buffs", "wow-forever/professions/cooking/"),
            ],
        },
    },
    {"slug": "gnome-eureka-nerf-wow-forever"},   # text in wow_articles_jan01.py
    {
        "slug": "verigans-fist-buff-paladin-wow-forever",
        "date": "2026-10-05",
        "updated": "2026-10-05",
        "draft": False,
        "tag": "tuning",
        "kind": "up",
        "class": "paladin",
        "image": "https://wow.zamimg.com/images/wow/icons/large/spell_holy_innerfire.jpg",
        "sources": [
            ("Wowhead : New Proc for Verigan's Fist in WoW: Forever (1 Oct. 2026)",
             "https://www.wowhead.com/news=383221/new-proc-for-verigans-fist-in-wow-forever-alliance-paladin-weapon"),
        ],
        "fr": {
            "title": "Verigan's Fist buff dans WoW Forever : nouveau proc",
            "description": "L'arme de niveau 20 du Paladin Alliance gagne le proc Holy Forgefire (39 à 59 dégâts de feu sacré), comme Wolfsbane côté Horde.",
            "h1": "Paladin : Verigan's Fist reçoit un nouveau proc dans WoW Forever",
            "lede": "**Buff** dans le dernier build de **WoW Forever** : **Verigan's Fist**, l'arme de niveau 20 du **Paladin** Alliance (quête Test of Righteousness), gagne un effet de proc, **Holy Forgefire**. Jusque-là, la version Horde, **Wolfsbane**, obtenue par la quête Old Fire-Eye pour les Paladins réprouvés, avait un proc que l'arme Alliance n'avait pas.",
            "body": [
                ("cards", [("spell_holy_innerfire", "Holy Forgefire", "Nouveau proc de Verigan's Fist", "up"),
                           ("spell_fire_fire", "39 à 59 dégâts", "Dégâts de feu sacré", "up"),
                           ("spell_fire_selfdestruct", "x3 sur les élémentaires", "Feu et Terre", "up")]),
                ("h2", "Verigan's Fist : le nouveau proc"),
                ("list", [
                    "{up} {i:spell_holy_innerfire} **Holy Forgefire** : embrase la cible avec les flammes de la Grande Forge pour [up]39 à 59 dégâts de feu sacré[/up].",
                    "{up} Les dégâts sont [up]triplés contre les élémentaires de feu et de terre[/up].",
                    "{eq} Contexte : l'arme Horde, **Wolfsbane**, avait déjà un proc de dégâts fixes, contre les Worgen. Des joueurs Alliance avaient réclamé un rééquilibrage entre factions.",
                ]),
                ("h2", "Ce que ça change pour ton Paladin"),
                ("list", [
                    "Le proc fait des dégâts fixes, donc il pèse peu sur le DPS total d'un Paladin : il corrige surtout un écart entre factions.",
                    "Il est [eq]non simulé[/eq] dans notre simulateur niveau 60 : nous ne donnons pas de pourcentage de DPS.",
                    "Pour comparer avec les autres armes disponibles, consulte les guides Paladin.",
                ]),
                ("note", "Méthode : faits tirés de l'article Wowhead, réécrits ; aucune simulation. Le taux de déclenchement du proc n'est pas précisé dans la source."),
            ],
            "faq": [
                ("Verigan's Fist a-t-il été amélioré dans WoW Forever ?", "Oui. Le dernier build de la bêta lui ajoute le proc Holy Forgefire : 39 à 59 dégâts de feu sacré, triplés contre les élémentaires de feu et de terre."),
                ("Quelle est l'arme équivalente côté Horde ?", "Wolfsbane, obtenue avec la quête Old Fire-Eye par les Paladins réprouvés. Elle a un proc de dégâts fixes contre les Worgen."),
            ],
            "links": [
                ("Guide Paladin Vindicte", "wow-forever/guides/paladin/retribution/"),
                ("Guide Paladin Protection", "wow-forever/guides/paladin/protection/"),
                ("Calculateur de talents Paladin", "wow-forever/talents/paladin/"),
            ],
        },
        "en": {
            "title": "Verigan's Fist buff in WoW Forever: new proc",
            "description": "The level-20 Alliance Paladin weapon gains the Holy Forgefire proc (39 to 59 holyfire damage), like Wolfsbane on the Horde side.",
            "h1": "Paladin: Verigan's Fist gets a new proc in WoW Forever",
            "lede": "**Buff** in the latest **WoW Forever** build: **Verigan's Fist**, the level-20 **Paladin** weapon for the Alliance (Test of Righteousness quest), gains a proc effect, **Holy Forgefire**. Until now the Horde version, **Wolfsbane**, from the Old Fire-Eye quest for Forsaken Paladins, had a proc the Alliance weapon lacked.",
            "body": [
                ("cards", [("spell_holy_innerfire", "Holy Forgefire", "New Verigan's Fist proc", "up"),
                           ("spell_fire_fire", "39 to 59 damage", "Holyfire damage", "up"),
                           ("spell_fire_selfdestruct", "x3 on elementals", "Fire and Earth", "up")]),
                ("h2", "Verigan's Fist: the new proc"),
                ("list", [
                    "{up} {i:spell_holy_innerfire} **Holy Forgefire**: ignites the target in the flames of the Great Forge for [up]39 to 59 holyfire damage[/up].",
                    "{up} Damage is [up]tripled against Fire and Earth Elementals[/up].",
                    "{eq} Background: the Horde weapon, **Wolfsbane**, already had a flat-damage proc, against Worgen. Alliance players had asked for faction balance.",
                ]),
                ("h2", "What it means for your Paladin"),
                ("list", [
                    "The proc deals flat damage, so it weighs little in a Paladin's total DPS: it mostly closes a gap between factions.",
                    "It is [eq]not simulated[/eq] in our level-60 simulator: we give no DPS percentage.",
                    "To compare with the other available weapons, see the Paladin guides.",
                ]),
                ("note", "Method: facts taken from the Wowhead article, rewritten; no simulation. The source does not state the proc rate."),
            ],
            "faq": [
                ("Was Verigan's Fist improved in WoW Forever?", "Yes. The latest beta build adds the Holy Forgefire proc: 39 to 59 holyfire damage, tripled against Fire and Earth Elementals."),
                ("What is the Horde equivalent weapon?", "Wolfsbane, from the Old Fire-Eye quest for Forsaken Paladins. It has a flat-damage proc against Worgen."),
            ],
            "links": [
                ("Retribution Paladin guide", "wow-forever/guides/paladin/retribution/"),
                ("Protection Paladin guide", "wow-forever/guides/paladin/protection/"),
                ("Paladin talent calculator", "wow-forever/talents/paladin/"),
            ],
        },
    },
    {"slug": "livres-bibliotheque-arc-niveau-30-wow-forever"},   # text in wow_articles_jan01.py
    {
        "slug": "lfg-style-de-jeu-obligatoire-wow-forever",
        "format": "brief",
        "date": "2026-10-07",
        "updated": "2026-10-07",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_misc_groupneedmore.jpg",
        "sources": [
            ("Wowhead : New Required \"Playstyle\" Selection Added To LFG In WoW: Forever (7 Oct. 2026)",
             "https://www.wowhead.com/news=383259/new-required-playstyle-selection-added-to-lfg-in-wow-f"),
        ],
        "fr": {
            "title": "WoW Forever : un style de jeu obligatoire dans le LFG",
            "description": "WoW Forever bêta : le LFG demande de choisir Learning, Relaxed, Competitive ou Carry Offered avant de chercher un groupe de donjon.",
            "h1": "WoW Forever : le LFG impose maintenant un style de jeu",
            "lede": "Dans la bêta de **WoW Forever**, l'outil de recherche de groupe (**LFG**) affiche un nouveau menu « Playstyle » à remplir avant de pouvoir chercher un groupe de donjon. Quatre choix : **Learning**, **Relaxed**, **Competitive** et **Carry Offered**. Les deux premiers visent les runs tranquilles et les nouveaux joueurs ; « Competitive » n'a pas encore de vraie raison d'être en donjon, mais pourrait servir en raid.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Choix obligatoire** : impossible de lancer une recherche LFG sans sélectionner un style de jeu.",
                    "**Learning / Relaxed** : pour les groupes qui prennent leur temps, idéal pour découvrir un donjon.",
                    "**Carry Offered** : l'option la plus discutée, car un carry se fait souvent contre paiement ; les **GDKP** restent interdits dans WoW Forever.",
                    "Prépare ton groupe avant de chercher : consulte nos pages de **donjons** pour le loot et les boss.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Tous les donjons de WoW Forever", "wow-forever/dungeons/"),
                ("FAQ WoW Forever", "wow-forever/faq/"),
                ("Bêta de WoW Forever", "wow-forever/sortie/"),
            ],
        },
        "en": {
            "title": "WoW Forever: A Required Playstyle Choice in LFG",
            "description": "WoW Forever beta: the LFG tool now asks you to pick Learning, Relaxed, Competitive or Carry Offered before queuing for a dungeon group.",
            "h1": "WoW Forever: LFG now requires a playstyle",
            "lede": "In the **WoW Forever** beta, the group finder (**LFG**) shows a new \"Playstyle\" menu that must be filled in before you can look for a dungeon group. There are four options: **Learning**, **Relaxed**, **Competitive** and **Carry Offered**. The first two target slower runs and newer players; \"Competitive\" has no real purpose in dungeons yet but could matter for raids.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Mandatory choice**: you cannot queue in LFG without picking a playstyle.",
                    "**Learning / Relaxed**: for groups that take their time, ideal to discover a dungeon.",
                    "**Carry Offered**: the most debated option, since carries often come at a price; **GDKPs** remain banned in WoW Forever.",
                    "Prepare your group before queuing: check our **dungeon** pages for loot and bosses.",
                ]),
            ],
            "faq": [],
            "links": [
                ("All WoW Forever dungeons", "wow-forever/dungeons/"),
                ("WoW Forever FAQ", "wow-forever/faq/"),
                ("WoW Forever beta", "wow-forever/sortie/"),
            ],
        },
    },
    {
        "slug": "booty-bay-bruiser-buckshot-nerf-wow-forever",
        "format": "brief",
        "date": "2026-10-07",
        "updated": "2026-10-07",
        "draft": False,
        "tag": "tuning",
        "kind": "nerf",
        "class": "hunter",
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_weapon_rifle_05.jpg",
        "sources": [
            ("Wowhead : Booty Bay's Most Entertaining Weapon Just Got Nerfed - WoW Forever (6 Oct. 2026)",
             "https://www.wowhead.com/news=383276/booty-bays-most-entertaining-weapon-just-got-nerfed-wo"),
        ],
        "fr": {
            "title": "WoW Forever : Booty Bay Bruiser's Buckshot nerfé",
            "description": "WoW Forever bêta : le fusil Booty Bay Bruiser's Buckshot, vendu à Honoré chez Baie-du-Butin, perd son effet de projection par hotfix.",
            "h1": "WoW Forever : le Booty Bay Bruiser's Buckshot perd sa projection",
            "lede": "Cette semaine, les joueurs de la bêta de **WoW Forever** ont découvert le fusil **Booty Bay Bruiser's Buckshot**, disponible à **Honoré** auprès de la faction Baie-du-Butin. Son effet à l'utilisation projetait en arrière la cible touchée, joueur ou PNJ, ce qui a provoqué un joyeux chaos. Blizzard a depuis appliqué un **hotfix** qui supprime cette projection.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Plus de projection** : le fusil ne repousse plus la cible, l'effet d'origine est retiré.",
                    "L'arme reste accessible à **Honoré** avec la réputation de **Baie-du-Butin**.",
                    "**Chasseurs** : pense à vérifier les armes à distance de ton niveau dans nos guides.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Guide Chasseur Précision", "wow-forever/guides/hunter/marksmanship/"),
                ("Calculateur de talents Chasseur", "wow-forever/talents/hunter/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Booty Bay Bruiser's Buckshot Nerfed",
            "description": "WoW Forever beta: the Booty Bay Bruiser's Buckshot gun, sold at Honored with Booty Bay, loses its knockback effect in a hotfix.",
            "h1": "WoW Forever: Booty Bay Bruiser's Buckshot loses its knockback",
            "lede": "This week, **WoW Forever** beta players found the **Booty Bay Bruiser's Buckshot** gun, available at **Honored** with the Booty Bay faction. Its on-use effect knocked back whoever you shot, player or NPC, and chaos followed. Blizzard has since applied a **hotfix** that removes the knockback.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**No more knockback**: the gun no longer pushes its target, the original effect is gone.",
                    "The weapon is still available at **Honored** with **Booty Bay** reputation.",
                    "**Hunters**: check the ranged weapons for your level in our guides.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Marksmanship Hunter guide", "wow-forever/guides/hunter/marksmanship/"),
                ("Hunter talent calculator", "wow-forever/talents/hunter/"),
            ],
        },
    },
    {
        "slug": "druide-farouche-shifting-power-wow-forever",
        "date": "2026-10-07",
        "updated": "2026-12-31",
        "draft": False,
        "tag": "tuning",
        "kind": "up",
        "class": "druid",
        "image": "https://wow.zamimg.com/images/wow/icons/large/spell_druid_displacement.jpg",
        "sources": [
            ("Wowhead : Powershifting is Out, Shifting Power is In (6 oct. 2026)", "https://www.wowhead.com/news=383273/powershifting-is-out-shifting-power-is-in-feral-druid-changes-analysis-in-wow-forever"),
            ("WoWSims Forever : moteur de simulation open source (licence MIT)", "https://github.com/wowsims/forever"),
            ("Warcraft Logs (journaux de combat publics, API officielle)", "https://www.warcraftlogs.com/"),
        ],
        "fr": {
            "title": "Shifting Power : +16 % de DPS pour le Druide Farouche",
            "description": "WoW Forever : Shifting Power rapporte 164 DPS au Druide Farouche dans notre simulation. À quel rythme le lancer, et ce que font 25 joueurs de raid.",
            "h1": "Druide Farouche : ce que Shifting Power rapporte vraiment",
            "lede": "Dans **WoW Forever**, {spell:1322605|spell_druid_displacement|Shifting Power} (Puissance fluctuante) remplace l'ancien « powershifting » du **Druide Farouche**. Nous avons simulé le même personnage avec et sans ce sort : il apporte [up]164 DPS, soit +16 %[/up]. En raid, même les meilleurs joueurs l'utilisent encore un tiers moins souvent que notre simulation.",
            "summary": [
                "{up} **1 165 DPS** avec Shifting Power, [nerf]1 000,5 DPS[/nerf] sans, même équipement et mêmes talents.",
                "Le sort rend **40 énergie** toutes les 8 secondes contre 55 % du mana de base.",
                "Les 25 meilleurs Farouches le lancent toutes les [eq]12,6 secondes[/eq].",
                "{up} Le problème d'énergie perdue en passant en ours a été corrigé depuis la bêta.",
            ],
            "body": [
                ("clip", {"src": "felin-3d", "name": "La forme de félin de l'Elfe de la nuit en 3D", "cap": "La forme de félin de l'Elfe de la nuit. Rendu 3D BrokenMeta.gg à partir du modèle du jeu."}),
                ("h2", "Pourquoi le félin manque toujours d'énergie"),
                ("p", "Un Druide en forme de félin vit avec une seule ressource : l'énergie. Quand la barre est vide, il attend, et il ne fait plus que ses attaques automatiques."),
                ("p", "Dans WoW Classic, les joueurs avaient trouvé une parade : quitter la forme de félin et y revenir aussitôt pour récupérer de l'énergie. C'était le **powershifting**. Efficace, mais il fallait une macro et beaucoup de mana."),
                ("h2", "Ce que Blizzard a changé"),
                ("p", "WoW Forever transforme cette astuce en vrai sort. Shifting Power est le dernier talent de l'arbre Farouche. Il s'active en forme de félin, sans changer de forme."),
                ("cards", [
                    ("spell_druid_displacement", "Shifting Power", "40 énergie contre 55 % du mana de base", "up"),
                    ("ability_mount_jungletiger", "Tiger's Fury", "Supprimé", "nerf"),
                    ("ability_druid_kingofthejungle", "King of the Jungle", "Supprimé", "nerf"),
                    ("inv_helmet_04", "Wolfshead Helm", "Son bonus passe de 20 à 5 énergie", "nerf")]),
                ("p", "Certaines choses ont encore bougé après la première version de la bêta :"),
                ("table", {"head": ["", "Début octobre", "Aujourd'hui"], "rows": [
                    ["**Recharge de Shifting Power**", "16 s, ou 8 s avec un deuxième talent", "[up]8 s d'office[/up]"],
                    ["**À pleine énergie**", "Le sort partait quand même", "Impossible de le lancer pour rien"],
                    ["**Passer en ours puis revenir**", "[nerf]Toute l'énergie était perdue[/nerf]", "[up]L'énergie du félin est gardée[/up]"]]}),
                ("p", "Ce dernier point vient du talent {i:spell_holy_blessingofstamina} **Fureur** (Furor). Avec ses cinq points, tu retrouves l'énergie que tu avais en quittant le félin, plus 10 par seconde passée hors des formes d'ours. Tu peux donc de nouveau étourdir ou interrompre en ours sans casser tes dégâts."),
                ("h2", "Combien de DPS rapporte Shifting Power ?"),
                ("p", "Nous avons pris le meilleur Druide Farouche de notre classement, puis retiré ce seul sort de sa rotation. Rien d'autre ne change."),
                ("bars", {"unit": "DPS simulé", "before": "Sans", "after": "Avec", "rows": [("Druide Farouche, 3 minutes contre un boss", 1000.5, 1165.0)]}),
                ("p", "L'écart est de [up]164 DPS[/up]. Sans Shifting Power, le Farouche tomberait de la 7e à la 19e place sur nos 20 spécialisations de DPS. Peu de sorts pèsent autant à eux seuls."),
                ("p", "La simulation l'active 22 fois en 3 minutes, soit **toutes les 8 secondes**, dès que la recharge est finie. Cela représente 880 énergie de plus sur le combat."),
                ("h2", "Que font les vrais joueurs en raid ?"),
                ("p", "Nous avons lu les combats des 25 Druides Farouches les mieux classés contre **Sonya Darkhallow**, dans Barrow Deeps. Les 25 utilisent Shifting Power, mais bien moins souvent."),
                ("table", {"head": ["", "Simulation", "25 joueurs de raid"], "rows": [
                    ["**Un Shifting Power toutes les**", "[up]8 s[/up]", "[nerf]12,6 s[/nerf]"],
                    ["**Le plus rapide**", "8 s", "9,6 s"],
                    ["**Part de** {spell:9830|spell_shadow_vampiricaura|Lambeau} (Shred)", "24 %", "24 %"],
                    ["**Part de** {spell:9896|ability_ghoulfrenzy|Déchirure} (Rip)", "22 %", "21 %"],
                    ["**Part de** {spell:9904|ability_druid_disembowel|Griffure} (Rake)", "14 %", "15 %"]]}),
                ("p", "La répartition des dégâts est presque la même : ces joueurs suivent donc la bonne rotation. La vraie différence, c'est le rythme de Shifting Power."),
                ("p", "Un combat réel l'explique en partie. Il faut bouger, le boss disparaît, et le mana ne suit pas toujours. Les journaux ne disent pas quelle raison pèse le plus."),
                ("h2", "Ce que tu dois faire maintenant"),
                ("list", [
                    "**Lance-le tôt et souvent** : dès que ton énergie est basse et que la recharge est prête. Attendre, c'est perdre un lancer sur tout le combat.",
                    "**Ne le lance pas presque plein** : au-dessus de 60 énergie, une partie des 40 points est perdue.",
                    "**Surveille ton mana** : potion de mana, rune et bénédictions servent aussi à un félin. Sans mana, plus de Shifting Power.",
                    "**Laisse le Wolfshead Helm** : avec 5 énergie par lancer, il ne justifie plus sa place au niveau 60.",
                ]),
                ("h2", "Conclusion"),
                ("p", "Le powershifting n'a pas disparu, il est devenu simple. Plus de macro, plus de gymnastique : un bouton à presser au bon moment. Et si tu cherches des DPS faciles à gagner, commence par compter tes Shifting Power sur ton prochain combat."),
                ("note", "Méthode : moteur WoWSims Forever (commit 1d4cfda507), build Farouche de notre classement (Elfe de la nuit, talents 9/32/10), combats de 180 s contre un boss de niveau 63, buffs de raid, 20 000 combats par réglage, marge de 0,3 DPS. La rotation sans Shifting Power n'a pas été réoptimisée : l'écart réel peut être un peu plus petit. Combats réels : 25 victoires publiques du 16 au 30 décembre 2026, API officielle de Warcraft Logs, intervalle médian."),
            ],
            "faq": [
                ("Que fait Shifting Power dans WoW Forever ?", "Il échange 55 % de ton mana de base contre 40 énergie, instantanément, en forme de félin. Sa recharge est de 8 secondes."),
                ("Le powershifting existe-t-il encore dans WoW Forever ?", "Non, pas sous son ancienne forme. Shifting Power le remplace : un seul sort, sans macro ni changement de forme."),
                ("Combien de DPS apporte Shifting Power ?", "164 DPS dans notre simulation au niveau 60, soit +16 % pour le build Farouche de notre classement."),
            ],
            "links": [
                ("Guide du Druide Farouche", "wow-forever/guides/druid/feral-combat/"),
                ("Nerf du Wolfshead Helm", "wow-forever/actualites/wolfshead-helm-nerf-druide-wow-forever/"),
                ("Classement des DPS", "wow-forever/tier-list/"),
                ("Simulateur de DPS", "wow-forever/simulateur-dps/"),
            ],
        },
        "en": {
            "title": "Shifting Power: +16% DPS for the WoW Forever Feral Druid",
            "description": "Shifting Power is worth 164 DPS to a WoW Forever Feral Druid in our simulation. How often to press it, and what 25 top raiders actually do.",
            "h1": "Feral Druid: what Shifting Power is really worth",
            "lede": "In **WoW Forever**, {spell:1322605|spell_druid_displacement|Shifting Power} replaces the old powershifting of the **Feral Druid**. We simulated the same character with and without the spell: it adds [up]164 DPS, or +16%[/up]. In raids, even the best players still press it a third less often than our simulation does.",
            "summary": [
                "{up} **1,165 DPS** with Shifting Power, [nerf]1,000.5 DPS[/nerf] without it, same gear and talents.",
                "The spell gives **40 Energy** every 8 seconds for 55% of base mana.",
                "The 25 best Ferals press it once every [eq]12.6 seconds[/eq].",
                "{up} The Energy lost when going bear has been fixed since the beta.",
            ],
            "body": [
                ("clip", {"src": "felin-3d", "name": "Night Elf Cat Form in 3D", "cap": "The Night Elf Cat Form. 3D render by BrokenMeta.gg from the game model."}),
                ("h2", "Why a cat is always short on Energy"),
                ("p", "A Druid in Cat Form lives on a single resource: Energy. When the bar is empty, all you can do is wait and auto-attack."),
                ("p", "In WoW Classic, players found a way around it: leave Cat Form and come straight back to regain Energy. That was **powershifting**. It worked, but it took a macro and a lot of mana."),
                ("h2", "What Blizzard changed"),
                ("p", "WoW Forever turns the trick into a real spell. Shifting Power is the last talent of the Feral tree. You use it in Cat Form, without changing form."),
                ("cards", [
                    ("spell_druid_displacement", "Shifting Power", "40 Energy for 55% of base mana", "up"),
                    ("ability_mount_jungletiger", "Tiger's Fury", "Removed", "nerf"),
                    ("ability_druid_kingofthejungle", "King of the Jungle", "Removed", "nerf"),
                    ("inv_helmet_04", "Wolfshead Helm", "Its bonus drops from 20 to 5 Energy", "nerf")]),
                ("p", "A few things kept moving after the first beta version:"),
                ("table", {"head": ["", "Early October", "Today"], "rows": [
                    ["**Shifting Power cooldown**", "16 s, or 8 s with a second talent", "[up]8 s by default[/up]"],
                    ["**At full Energy**", "The spell still went off", "You cannot waste a cast"],
                    ["**Going bear and back**", "[nerf]All your Energy was lost[/nerf]", "[up]Your cat Energy is kept[/up]"]]}),
                ("p", "That last point comes from the {i:spell_holy_blessingofstamina} **Furor** talent. With all five points you get back the Energy you had when leaving Cat Form, plus 10 per second spent outside the bear forms. You can stun or interrupt as a bear again without wrecking your damage."),
                ("h2", "How much DPS is Shifting Power worth?"),
                ("p", "We took the best Feral Druid of our ranking and removed this one spell from its rotation. Nothing else changes."),
                ("bars", {"unit": "Simulated DPS", "before": "Without", "after": "With", "rows": [("Feral Druid, 3 minutes on a boss", 1000.5, 1165.0)]}),
                ("p", "The gap is [up]164 DPS[/up]. Without Shifting Power, Feral would fall from 7th to 19th among our 20 DPS specs. Few spells matter this much on their own."),
                ("p", "The simulation presses it 22 times in 3 minutes, **every 8 seconds**, as soon as the cooldown ends. That is 880 extra Energy over the fight."),
                ("h2", "What do real players do in raids?"),
                ("p", "We read the fights of the 25 highest ranked Feral Druids against **Sonya Darkhallow** in Barrow Deeps. All 25 use Shifting Power, but far less often."),
                ("table", {"head": ["", "Simulation", "25 raiders"], "rows": [
                    ["**One Shifting Power every**", "[up]8 s[/up]", "[nerf]12.6 s[/nerf]"],
                    ["**The fastest one**", "8 s", "9.6 s"],
                    ["**Share of** {spell:9830|spell_shadow_vampiricaura|Shred}", "24%", "24%"],
                    ["**Share of** {spell:9896|ability_ghoulfrenzy|Rip}", "22%", "21%"],
                    ["**Share of** {spell:9904|ability_druid_disembowel|Rake}", "14%", "15%"]]}),
                ("p", "The damage split is almost identical, so these players follow the right rotation. The real difference is the pace of Shifting Power."),
                ("p", "A real fight explains part of it. You have to move, the boss vanishes, and mana does not always keep up. The logs do not say which reason weighs the most."),
                ("h2", "What you should do now"),
                ("list", [
                    "**Press it early and often**: as soon as your Energy is low and the cooldown is ready. Waiting costs you a cast over the whole fight.",
                    "**Do not press it near full**: above 60 Energy, part of the 40 points is wasted.",
                    "**Watch your mana**: mana potions, runes and blessings help a cat too. No mana means no Shifting Power.",
                    "**Leave the Wolfshead Helm behind**: at 5 Energy per cast, it no longer earns its slot at level 60.",
                ]),
                ("h2", "Conclusion"),
                ("p", "Powershifting has not disappeared, it has become simple. No macro, no juggling: one button to press at the right time. If you want easy DPS, start by counting your Shifting Power casts on your next fight."),
                ("note", "Method: WoWSims Forever engine (commit 1d4cfda507), the Feral build of our ranking (Night Elf, 9/32/10 talents), 180 s fights against a level 63 boss, raid buffs, 20,000 fights per setting, 0.3 DPS margin. The rotation without Shifting Power was not optimized again, so the real gap may be slightly smaller. Real fights: 25 public kills from December 16 to 30, 2026, official Warcraft Logs API, median interval."),
            ],
            "faq": [
                ("What does Shifting Power do in WoW Forever?", "It trades 55% of your base mana for 40 Energy, instantly, in Cat Form. Its cooldown is 8 seconds."),
                ("Does powershifting still exist in WoW Forever?", "Not in its old form. Shifting Power replaces it: a single spell, with no macro and no form change."),
                ("How much DPS does Shifting Power add?", "164 DPS in our level 60 simulation, or +16% for the Feral build of our ranking."),
            ],
            "links": [
                ("Feral Druid guide", "wow-forever/guides/druid/feral-combat/"),
                ("Wolfshead Helm nerf", "wow-forever/actualites/wolfshead-helm-nerf-druide-wow-forever/"),
                ("DPS ranking", "wow-forever/tier-list/"),
                ("DPS simulator", "wow-forever/simulateur-dps/"),
            ],
        },
    },
    {
        "slug": "progression-pvp-honneur-rangs-wow-forever",
        "format": "brief",
        "date": "2026-10-08",
        "updated": "2026-10-08",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_misc_tabardpvp_02.jpg",
        "sources": [
            ("Wowhead : How PvP Progression Works in World of Warcraft: Forever (7 Oct. 2026)",
             "https://www.wowhead.com/news=383292/how-pvp-progression-in-world-of-warcraft-forever"),
        ],
        "fr": {
            "title": "WoW Forever : progression PvP, Honneur et rangs",
            "description": "WoW Forever : Honneur, points de rang avec plafond hebdomadaire, équipement PvP bleu puis épique, saisons PvP. Voici comment fonctionne la progression.",
            "h1": "WoW Forever : comment fonctionne la progression PvP",
            "lede": "Blizzard a détaillé le système PvP de **WoW Forever**, qui repose sur deux éléments : l'**Honneur**, une monnaie, et les **points de rang**, qui font monter dans les rangs classiques jusqu'à Grand Maréchal ou Seigneur de guerre. Les gains d'Honneur sont harmonisés entre champs de bataille pour qu'Alterac ne soit plus le choix par défaut. Les rangs ont un **plafond hebdomadaire**, et des saisons PvP avec tâches hebdomadaires s'ajoutent par-dessus.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Équipement PvP** : l'Honneur achète un set **bleu** et un set **épique** ; l'épique demande la pièce bleue plus un Emboldened Seal, bloqué par un **rang minimum**.",
                    "**Rangs** : trinket de PvP au rang 2, armes épiques au rang 14 ; les montures arrivent au rang 11.",
                    "**Toutes les spécialisations servies** : le Chaman aura par exemple des sets soigneur, mêlée et lanceur de sorts.",
                    "**Saisons** : des tâches hebdomadaires donnent Honneur et points de rang, trois d'entre elles rapportent un **point d'héritage** (Legacy Point).",
                ]),
            ],
            "faq": [],
            "links": [
                ("Bêta de WoW Forever", "wow-forever/sortie/"),
                ("Donjons de WoW Forever", "wow-forever/dungeons/"),
                ("FAQ WoW Forever", "wow-forever/faq/"),
            ],
        },
        "en": {
            "title": "WoW Forever: PvP Progression, Honor and Ranks",
            "description": "WoW Forever PvP: Honor, rank points with a weekly cap, blue then epic PvP gear and seasonal tasks. Here is how progression works.",
            "h1": "WoW Forever: how PvP progression works",
            "lede": "Blizzard has detailed the **WoW Forever** PvP system, built on two parts: **Honor**, a currency, and **rank points**, which move you up the classic ranks toward High Warlord or Grand Marshal. Honor gains are evened out across battlegrounds so Alterac Valley is no longer the default pick. Ranks have a **weekly cap**, and PvP seasons with weekly tasks sit on top.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**PvP gear**: Honor buys a **blue** set and an **epic** set; the epic needs the blue piece plus an Emboldened Seal, gated by a **minimum rank**.",
                    "**Ranks**: PvP trinket at rank 2, epic weapons at rank 14; mounts come at rank 11.",
                    "**Every spec covered**: Shaman, for example, get healer, melee and caster sets.",
                    "**Seasons**: weekly tasks grant Honor and rank points, and three of them give a **Legacy Point**.",
                ]),
            ],
            "faq": [],
            "links": [
                ("WoW Forever beta", "wow-forever/sortie/"),
                ("WoW Forever dungeons", "wow-forever/dungeons/"),
                ("WoW Forever FAQ", "wow-forever/faq/"),
            ],
        },
    },
    {
        "slug": "champ-de-bataille-iles-darkspear-wow-forever",
        "format": "brief",
        "date": "2026-10-08",
        "updated": "2026-10-08",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_bannerpvp_01.jpg",
        "sources": [
            ("Wowhead : New Battleground Preview in World of Warcraft: Forever - Battle for the Darkspear Islands (7 Oct. 2026)",
             "https://www.wowhead.com/news=383294/new-battleground-preview-in-world-of-warcraft-forever-battle-for-the-darkspear"),
        ],
        "fr": {
            "title": "WoW Forever : champ de bataille des îles Darkspear",
            "description": "WoW Forever : Battle for the Darkspear Islands, nouveau champ de bataille 15v15 niveau 30-60, premier à 2000 points. Accès, récompenses, réputation.",
            "h1": "WoW Forever : le nouveau champ de bataille des îles Darkspear",
            "lede": "Blizzard présente **Battle for the Darkspear Islands**, un nouveau champ de bataille de **WoW Forever** en **15 contre 15**, situé au large du marécage d'Âprefange (Dustwallow Marsh), pour les niveaux 30 à 60. Quatre points de capture et un drapeau central rapportent des points ; la première équipe à **2000 points** gagne. Chaque faction a sa propre réputation avec équipement et consommables à la clé.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Format** : 15v15, capture de points plus drapeau central à ramener dans une base capturée pour marquer davantage.",
                    "**Accès** : par un maître de bataille dans les capitales ou les Tarides, ou via la base des Darkspear Raiders (Horde) ou de la Theramore Expeditionary Force (Alliance).",
                    "**Récompenses** : réputation par faction, avec bijoux, anneaux, capes, armes et pièces d'armure selon le palier.",
                    "**Exalté** : une courte suite de quêtes débloque le tabard exclusif de la faction.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Bêta de WoW Forever", "wow-forever/sortie/"),
                ("Donjons de WoW Forever", "wow-forever/dungeons/"),
                ("FAQ WoW Forever", "wow-forever/faq/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Battle for the Darkspear Islands",
            "description": "WoW Forever: Battle for the Darkspear Islands, a new 15v15 battleground for levels 30-60, first to 2000 points. Access, rewards, reputation.",
            "h1": "WoW Forever: the new Battle for the Darkspear Islands battleground",
            "lede": "Blizzard has previewed **Battle for the Darkspear Islands**, a new **WoW Forever** battleground for **15v15**, set off the coast of Dustwallow Marsh for levels 30 to 60. Four capture points and a central flag score points, and the first team to **2000 points** wins. Each faction has its own reputation with gear and consumables as rewards.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Format**: 15v15, point control plus a central flag to carry to a captured base for extra score.",
                    "**Access**: through a battlemaster in the capitals or the Barrens, or via the Darkspear Raiders base (Horde) or Theramore Expeditionary Force base (Alliance).",
                    "**Rewards**: a reputation track per faction, with trinkets, rings, cloaks, weapons and armor by standing.",
                    "**Exalted**: a short questline unlocks the faction's exclusive tabard.",
                ]),
            ],
            "faq": [],
            "links": [
                ("WoW Forever beta", "wow-forever/sortie/"),
                ("WoW Forever dungeons", "wow-forever/dungeons/"),
                ("WoW Forever FAQ", "wow-forever/faq/"),
            ],
        },
    },
    {
        "slug": "skyborne-modeles-sd-formes-druide-2027-wow-forever",
        "format": "brief",
        "date": "2026-10-08",
        "updated": "2026-10-08",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": "druid",
        "image": "https://wow.zamimg.com/images/wow/icons/large/ability_druid_catform.jpg",
        "sources": [
            ("Wowhead : SD Skyborne Models and Druid Forms Arriving in Early 2027 (7 Oct. 2026)",
             "https://www.wowhead.com/news=383298/sd-skyborne-models-and-druid-forms-arriving-in-early-2027"),
        ],
        "fr": {
            "title": "WoW Forever : modèles SD Skyborne et formes de Druide",
            "description": "WoW Forever : Blizzard prépare des modèles SD pour les Skyborne, formes de Druide comprises, pour début 2027, et retouche les formes HD.",
            "h1": "WoW Forever : les Skyborne auront des modèles SD début 2027",
            "lede": "Blizzard annonce que les joueurs **Skyborne** de **WoW Forever** auront bientôt le choix entre modèles HD et **SD**, formes de **Druide** incluses, avec une sortie prévue **début 2027**. Le studio reconnaît que les Skyborne en HD détonnent à côté du monde et des modèles SD. En attendant, les formes de Druide HD sont retouchées : moins de douceur, des textures de fourrure plus détaillées et une saturation ajustée.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Choix SD / HD** : les races d'origine ont déjà ce réglage, les Skyborne l'auront **début 2027**.",
                    "**Druides** : les formes HD sont ajustées en attendant les formes SD.",
                    "**Pas de date précise** : Blizzard promet plus d'informations plus près de la sortie.",
                    "Si tu hésites sur ta classe, nos pages de classes t'aident à choisir.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Calculateur de talents Druide", "wow-forever/talents/druid/"),
                ("Bêta de WoW Forever", "wow-forever/sortie/"),
                ("Classes de WoW Forever", "wow-forever/classes/"),
            ],
        },
        "en": {
            "title": "WoW Forever: SD Skyborne Models and Druid Forms",
            "description": "WoW Forever: Blizzard is making SD models for the Skyborne, Druid forms included, for early 2027, and refining the HD Druid forms.",
            "h1": "WoW Forever: Skyborne get SD models in early 2027",
            "lede": "Blizzard says **Skyborne** players in **WoW Forever** will soon be able to choose between HD and **SD** models, **Druid** forms included, with a release planned for **early 2027**. The studio admits the HD Skyborne clash with the SD models and world. Meanwhile the HD Druid forms are being refined: less softness, more detailed fur textures and adjusted saturation.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**SD / HD choice**: the original races already have it, the Skyborne will get it in **early 2027**.",
                    "**Druids**: HD forms are adjusted in the meantime, with SD forms to follow.",
                    "**No exact date**: Blizzard promises more information closer to release.",
                    "Unsure which class to play? Our class pages can help you pick.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Druid talent calculator", "wow-forever/talents/druid/"),
                ("WoW Forever beta", "wow-forever/sortie/"),
                ("WoW Forever classes", "wow-forever/classes/"),
            ],
        },
    },
    {
        "slug": "downranking-sorts-nerf-wow-forever",
        "format": "brief",
        "date": "2026-10-09",
        "updated": "2026-10-09",
        "draft": False,
        "tag": "tuning",
        "kind": "nerf",
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/spell_holy_flashheal.jpg",
        "sources": [
            ("Wowhead : Downranking Spells Significantly Nerfed In WoW: Forever (9 Oct. 2026)",
             "https://www.wowhead.com/news=383285/downranking-spells-significantly-nerfed-in-wow-forever"),
        ],
        "fr": {
            "title": "WoW Forever : le downranking fortement nerfé",
            "description": "WoW Forever : lancer un sort de rang très inférieur à ton niveau réduit les dégâts et soins bonus et les chances de proc (Frostbite, Omen of Clarity).",
            "h1": "WoW Forever : le downranking des sorts est fortement nerfé",
            "lede": "Dans une récente build de la bêta de **WoW Forever**, Blizzard a nettement affaibli le **downranking**, cette habitude des lanceurs de sorts et des soigneurs qui consiste à utiliser un rang bas d'un sort. Un sort de rang très inférieur à ton niveau profite moins de tes dégâts et soins bonus, et a moins de chances de déclencher tes talents et capacités de classe. Exemple donné par les développeurs : un **Éclair de givre rang 1** au niveau 60 n'a plus **aucune chance** de déclencher Frostbite.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Soigneurs** : descendre d'un rang pour éviter le surplus de soins et économiser du mana devient moins intéressant, car le soin bonus est réduit.",
                    "**Mages** : il faut choisir entre un ralentissement rapide et un sort capable de déclencher **Frostbite**, plus les deux à la fois.",
                    "**Procs** : les effets comme **Omen of Clarity** sont aussi moins fréquents avec un rang très bas.",
                    "Le texte de la feuille de personnage explique désormais cette réduction.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Guide Mage Givre", "wow-forever/guides/mage/frost/"),
                ("Guide Prêtre Sacré", "wow-forever/guides/priest/holy/"),
                ("Calculateur de talents Mage", "wow-forever/talents/mage/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Downranking Spells Heavily Nerfed",
            "description": "WoW Forever: casting a spell rank far below your level now gets less spell damage and healing and a lower proc chance (Frostbite, Omen of Clarity).",
            "h1": "WoW Forever: spell downranking has been heavily nerfed",
            "lede": "In a recent **WoW Forever** beta build, Blizzard has sharply weakened **downranking**, the habit casters and healers have of using a low rank of a spell. A spell rank far below your level now benefits less from your spell damage and healing, and is less likely to trigger your class abilities and talents. The developers' example: a **rank 1 Frostbolt** at level 60 now has **no chance** to trigger Frostbite.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Healers**: dropping a rank to avoid overhealing and save mana is less attractive, since bonus healing is reduced.",
                    "**Mages**: you must choose between a quick slow and a spell that can trigger **Frostbite**, no longer both at once.",
                    "**Procs**: effects like **Omen of Clarity** also fire less often on a very low rank.",
                    "The character sheet tooltip now explains this reduction.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Frost Mage guide", "wow-forever/guides/mage/frost/"),
                ("Holy Priest guide", "wow-forever/guides/priest/holy/"),
                ("Mage talent calculator", "wow-forever/talents/mage/"),
            ],
        },
    },
    {
        "slug": "dalaran-horde-acces-donjon-wow-forever",
        "format": "brief",
        "date": "2026-10-09",
        "updated": "2026-10-09",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_misc_key_03.jpg",
        "sources": [
            ("Wowhead : Horde are Welcome in Dalaran After Completing the City of Dalaran Dungeon in WoW: Forever (8 Oct. 2026)",
             "https://www.wowhead.com/news=383338/horde-are-welcome-in-dalaran-after-completing-the-city-of-dalaran-dungeon-in-wow"),
        ],
        "fr": {
            "title": "WoW Forever : la Horde peut entrer dans Dalaran",
            "description": "WoW Forever : après le donjon City of Dalaran et la quête Heart of Disruption, les joueurs de la Horde accèdent à Dalaran. Étapes et services.",
            "h1": "WoW Forever : la Horde accède à Dalaran après le donjon",
            "lede": "Dans la bêta de **WoW Forever**, la ville de **Dalaran**, qu'on croyait réservée à l'Alliance, est aussi ouverte à la **Horde**. Il faut terminer le donjon **City of Dalaran** et la suite de quêtes **Heart of Disruption**, qui donne la clé des égouts de Dalaran. Ensuite, on rapporte la Arcane Mote du Shade of the Archmage en ville avec la quête **Shrewd Negotiations**, et les gardes deviennent neutres.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Condition** : donjon City of Dalaran fini, puis quête Shrewd Negotiations rendue à l'archimage Celindra.",
                    "**Gardes** : ils ne sont plus hostiles et laissent passer les joueurs de la Horde.",
                    "**Services** : peu de PNJ proposent des services, mais on y trouve flèches, nourriture, boissons, entraînement de Mage et écuries pour changer de familier.",
                    "**Détail** : on peut aussi pêcher des pièces dans la fontaine.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Donjons de WoW Forever", "wow-forever/dungeons/"),
                ("Bêta de WoW Forever", "wow-forever/sortie/"),
                ("Date de sortie de WoW Forever", "wow-forever/sortie/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Horde Can Enter Dalaran",
            "description": "WoW Forever: after the City of Dalaran dungeon and the Heart of Disruption questline, Horde players can enter Dalaran. Steps and services.",
            "h1": "WoW Forever: Horde gains access to Dalaran after the dungeon",
            "lede": "In the **WoW Forever** beta, the city of **Dalaran**, believed to be Alliance-only, is also open to the **Horde**. You must finish the **City of Dalaran** dungeon and the **Heart of Disruption** questline, which gives the Dalaran Sewer Key. You then bring the Arcane Mote from Shade of the Archmage into the city through **Shrewd Negotiations**, and the guards turn neutral.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Requirement**: City of Dalaran dungeon done, then the Shrewd Negotiations quest handed to Archmage Celindra.",
                    "**Guards**: no longer hostile, they let Horde players through.",
                    "**Services**: few NPCs offer services, but you can buy arrows, food and drink, train Mage skills and swap hunter pets at the stables.",
                    "**Bonus**: you can also fish for coins in the fountain.",
                ]),
            ],
            "faq": [],
            "links": [
                ("WoW Forever dungeons", "wow-forever/dungeons/"),
                ("WoW Forever beta", "wow-forever/sortie/"),
                ("WoW Forever release date", "wow-forever/sortie/"),
            ],
        },
    },
    {
        "slug": "xp-donjons-plus-20-pourcent-wow-forever",
        "format": "brief",
        "date": "2026-10-09",
        "updated": "2026-10-09",
        "draft": False,
        "tag": "tuning",
        "kind": "up",
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_misc_book_09.jpg",
        "sources": [
            ("Wowhead : Buffs to Dungeon Experience Coming in WoW: Forever (8 Oct. 2026)",
             "https://www.wowhead.com/news=383312/buffs-to-dungeon-experience-coming-in-wow-forever"),
        ],
        "fr": {
            "title": "WoW Forever : +20 % d'XP en donjon",
            "description": "WoW Forever : l'expérience gagnée sur les monstres de donjon augmente de 20 %, pour s'approcher de la vitesse d'xp optimale en quêtes.",
            "h1": "WoW Forever : l'XP des donjons augmente de 20 %",
            "lede": "Blizzard annonce dans le podcast de **WoW Forever** que l'expérience gagnée en tuant des monstres en **donjon** augmente de **20 %**. Un bug d'expérience en donjon a aussi été corrigé. L'objectif : qu'avec un jeu optimal, monter de niveau en donjon aille presque aussi vite que de suivre les meilleures quêtes, sans que les donjons deviennent la seule bonne façon de jouer.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**+20 % d'XP** sur les kills en donjon, de quoi inciter à refaire un donjon plus d'une fois.",
                    "**Correction de bug** : l'expérience en donjon doit être nettement plus agréable.",
                    "**Philosophie** : Blizzard ne veut pas de donjons « une fois et c'est fini », ni de monter uniquement en les enchaînant.",
                    "**Bêta** : ces réglages restent ajustés selon les retours.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Donjons de WoW Forever", "wow-forever/dungeons/"),
                ("FAQ WoW Forever", "wow-forever/faq/"),
            ],
        },
        "en": {
            "title": "WoW Forever: +20% Dungeon XP",
            "description": "WoW Forever: experience from killing dungeon monsters rises by 20%, bringing dungeon leveling close to optimal questing speed.",
            "h1": "WoW Forever: dungeon experience goes up by 20%",
            "lede": "Blizzard announced on the **WoW Forever** podcast that experience from killing monsters in **dungeons** is rising by **20%**. A dungeon experience bug was also fixed. The goal: with optimal play, leveling in dungeons should come close to the speed of the best questing, without dungeons becoming the only good way to play.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**+20% XP** on dungeon kills, giving a reason to run a dungeon more than once.",
                    "**Bug fix**: experience in dungeons should feel significantly better.",
                    "**Philosophy**: Blizzard wants neither one-and-done dungeons nor leveling purely by chaining them.",
                    "**Beta**: these values keep being tuned from feedback.",
                ]),
            ],
            "faq": [],
            "links": [
                ("WoW Forever dungeons", "wow-forever/dungeons/"),
                ("WoW Forever FAQ", "wow-forever/faq/"),
            ],
        },
    },
    {
        "slug": "points-heritage-16-bete-wow-forever",
        "format": "brief",
        "date": "2026-10-09",
        "updated": "2026-10-09",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_misc_book_11.jpg",
        "sources": [
            ("Wowhead : 16 Legacy Points Now Available for Testing on WoW: Forever Beta (8 Oct. 2026)",
             "https://www.wowhead.com/news=383335/16-legacy-points-now-available-for-testing-on-wow-forever-beta"),
        ],
        "fr": {
            "title": "WoW Forever : 16 points d'héritage sur la bêta",
            "description": "WoW Forever : tous les personnages de la bêta ont 16 points d'héritage (Legacy) pour tester l'arbre de talents du compte avant le 4 novembre.",
            "h1": "WoW Forever : 16 points d'héritage à tester sur la bêta",
            "lede": "Dans la dernière build de la bêta de **WoW Forever**, tous les personnages disposent de **16 points d'héritage** (Legacy Points) pour tester le nouvel arbre de talents. Le **système Legacy** est commun à tout le compte : en remplissant certains objectifs, on débloque des points à dépenser dans des bonus pour les métiers, l'aventure ou la débrouillardise. Seize points est le maximum, tous sont ouverts sur la bêta avant la sortie du **4 novembre**.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Test complet** : les 16 points sont déjà débloqués, tu peux essayer toutes les combinaisons.",
                    "**Bonus de compte** : les points améliorent les métiers, l'aventure ou la débrouillardise pour tous tes personnages.",
                    "**En jeu réel** : les points se débloqueront progressivement, via des objectifs.",
                    "**Sortie** : le jeu est prévu le 4 novembre.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Bêta de WoW Forever", "wow-forever/sortie/"),
                ("Donjons de WoW Forever", "wow-forever/dungeons/"),
                ("Date de sortie de WoW Forever", "wow-forever/sortie/"),
            ],
        },
        "en": {
            "title": "WoW Forever: 16 Legacy Points on the Beta",
            "description": "WoW Forever: every beta character now has 16 Legacy Points to test the account-wide talent tree before the November 4 release.",
            "h1": "WoW Forever: 16 Legacy Points to test on the beta",
            "lede": "In the latest **WoW Forever** beta build, every character has **16 Legacy Points** to test the new talent tree. The **Legacy System** is account-wide: completing certain objectives unlocks points you spend on bonuses for professions, adventuring or resourcefulness. Sixteen is the maximum, and all of them are open on the beta ahead of the **November 4** launch.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Full test**: all 16 points are already unlocked, so you can try every combination.",
                    "**Account bonuses**: points improve professions, adventuring or resourcefulness for all your characters.",
                    "**On live realms**: points will unlock gradually through objectives.",
                    "**Release**: the game is planned for November 4.",
                ]),
            ],
            "faq": [],
            "links": [
                ("WoW Forever beta", "wow-forever/sortie/"),
                ("WoW Forever dungeons", "wow-forever/dungeons/"),
                ("WoW Forever release date", "wow-forever/sortie/"),
            ],
        },
    },
    {
        "slug": "chaman-quete-niveau-30-armes-wow-forever",
        "format": "brief",
        "date": "2026-10-09",
        "updated": "2026-10-09",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": "shaman",
        "image": "https://wow.zamimg.com/images/wow/icons/large/spell_nature_bloodlust.jpg",
        "sources": [
            ("Wowhead : Unlock Powerful Weapons with Level 30 Shaman Quest in WoW: Forever (9 Oct. 2026)",
             "https://www.wowhead.com/news=383290/unlock-powerful-weapons-with-level-30-shaman-quest-in-wow-forever"),
        ],
        "fr": {
            "title": "WoW Forever : quête Chaman niveau 30, armes puissantes",
            "description": "WoW Forever : la quête Chaman de niveau 30 donne des armes de pugilat ou une masse à deux mains, et devient plus facile depuis la dernière build.",
            "h1": "WoW Forever : la quête d'armes du Chaman niveau 30, simplifiée",
            "lede": "Une suite de quêtes réservée au **Chaman** dans **WoW Forever**, disponible au niveau 30, récompense des armes puissantes : armes de pugilat ou masse à deux mains. Elle enchaîne après la quête du totem de vent : butin de Charlga Razorflank à Razorfen Kraul, collecte de 20 totems à travers Azeroth, puis combat contre des élites de niveau 40 à Thousand Needles. La dernière build la rend nettement plus facile.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Récompenses** : Lightning's Grasp, Tidebringer's Claw ou Rage of the Storm, plus Elementalist's Guard en bonus.",
                    "**Totems** : les créatures réapparaissent plus vite et lâchent plus souvent leurs totems tordus ; de nouveaux monstres en donnent aussi.",
                    "**Eye of the Tempest** (quête Heed My Call) peut maintenant être obtenu par plusieurs joueurs.",
                    "**Remise** : chez Bath'rah le Guetteur de vent, dans les monts d'Alterac.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Guide Chaman Amélioration", "wow-forever/guides/shaman/enhancement/"),
                ("Calculateur de talents Chaman", "wow-forever/talents/shaman/"),
                ("Razorfen Kraul", "wow-forever/dungeons/razorfen-kraul/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Level 30 Shaman Weapon Quest",
            "description": "WoW Forever: the level 30 Shaman quest line rewards fist weapons or a two-handed mace and got easier in the latest beta build.",
            "h1": "WoW Forever: the level 30 Shaman weapon quest is now easier",
            "lede": "A **Shaman**-only quest line in **WoW Forever**, available at level 30, rewards powerful weapons: fist weapons or a two-handed mace. It follows the wind totem quest: loot Charlga Razorflank in Razorfen Kraul, collect 20 totems across Azeroth, then beat level 40 elites in Thousand Needles. The latest build makes it significantly easier.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Rewards**: Lightning's Grasp, Tidebringer's Claw or Rage of the Storm, plus Elementalist's Guard as an extra.",
                    "**Totems**: creatures respawn faster and drop their twisted totems more often, and new monsters drop some too.",
                    "**Eye of the Tempest** (the Heed My Call quest) can now be looted by several players.",
                    "**Turn-in**: Bath'rah the Windwatcher, in the Alterac Mountains.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Enhancement Shaman guide", "wow-forever/guides/shaman/enhancement/"),
                ("Shaman talent calculator", "wow-forever/talents/shaman/"),
                ("Razorfen Kraul", "wow-forever/dungeons/razorfen-kraul/"),
            ],
        },
    },
    {
        "slug": "pretre-discipline-penitence-nerf-wow-forever",
        "date": "2026-10-09",
        "updated": "2026-12-31",
        "draft": False,
        "tag": "tuning",
        "kind": "eq",
        "class": "priest",
        "image": "assets/img/spec/priest-discipline.png",
        "sources": [
            ("Wowhead : New Class Changes in Latest WoW: Forever Beta Build (8 oct. 2026)", "https://www.wowhead.com/news=383327/new-class-changes-in-latest-wow-forever-beta-build"),
            ("Blizzard : WoW: Forever Hotfixes, liste du 15 décembre 2026 (forum officiel)", "https://us.forums.blizzard.com/en/wow/t/2403040"),
            ("Warcraft Logs (journaux de combat publics, API officielle)", "https://www.warcraftlogs.com/"),
        ],
        "fr": {
            "title": "Pénitence WoW Forever : nerf en bêta, soins doublés depuis",
            "description": "Prêtre Discipline : Pénitence nerfée en octobre, puis soins doublés le 15 décembre. Les valeurs, et son poids réel chez 25 soigneurs de raid.",
            "h1": "Prêtre Discipline : Pénitence soigne aujourd'hui plus qu'avant son nerf",
            "lede": "En octobre, la bêta de **WoW Forever** affaiblissait {spell:1316995|spell_holy_penance|Pénitence} (Penance), le sort signature du **Prêtre Discipline**. Depuis le 15 décembre, Blizzard a [up]doublé ses soins de base[/up]. Au dernier rang, chaque trait rend 850 points de vie, contre 673 avant le nerf. Les dégâts, eux, sont restés au niveau affaibli.",
            "summary": [
                "{up} **Soins** au dernier rang : 673 avant le nerf, 425 en octobre, [up]850 aujourd'hui[/up].",
                "{nerf} **Dégâts** : 131 avant le nerf, [nerf]92 aujourd'hui[/nerf]. Ils n'ont pas été relevés.",
                "En raid, Pénitence fait **20 %** des soins des meilleurs Prêtres Discipline.",
                "Ces joueurs ne la lancent qu'à [eq]56 %[/eq] de son rythme maximal : il reste de la marge.",
            ],
            "body": [
                ("clip", {"src": "pretre-t1-3d", "name": "Prêtre en Habits de conviction, ensemble de soin T1, en 3D", "cap": "Les Habits de conviction, l'ensemble de soin T1 du Prêtre : cinq pièces retirent 1 seconde à la recharge de Pénitence. Rendu 3D BrokenMeta.gg à partir du modèle du jeu."}),
                ("h2", "À quoi sert Pénitence ?"),
                ("p", "Pénitence envoie trois traits de lumière en deux secondes, le premier tout de suite. Sur un allié elle soigne, sur un ennemi elle blesse. Sa recharge est de 12 secondes."),
                ("p", "C'est le gros soin rapide de la spécialisation. Un changement de ses valeurs se sent donc tout de suite en donjon comme en raid."),
                ("h2", "Du nerf d'octobre au doublement de décembre"),
                ("p", "Le 8 octobre, la bêta a baissé les soins, les dégâts et la part de puissance des sorts, puis augmenté le coût en mana. Le 15 décembre, un correctif a augmenté de [up]100 %[/up] les soins de base. Voici le dernier rang, à chaque étape."),
                ("table", {"head": ["Dernier rang, par trait", "Avant le nerf", "Octobre", "Aujourd'hui"], "rows": [
                    ["**Soins de base**", "673", "[nerf]425[/nerf]", "[up]850[/up]"],
                    ["**Dégâts de base**", "131", "[nerf]92[/nerf]", "[nerf]92[/nerf]"],
                    ["**Part de la puissance des sorts**", "28,5 %", "[nerf]19 %[/nerf]", "19 %"],
                    ["**Coût en mana du sort**", "355", "[nerf]385[/nerf]", "385"]]}),
                ("p", "Le correctif vaut pour tous les rangs. Au niveau 30, le premier rang rend 260 points de vie par trait, contre 134 après le nerf."),
                ("h2", "Pénitence est-elle vraiment plus forte qu'avant ?"),
                ("p", "Oui, pour soigner. La part de puissance des sorts reste plus faible qu'au départ, mais le nouveau socle fait plus que compenser. Il faudrait dépasser **1 800 de puissance de soins** pour que l'ancienne version reprenne l'avantage."),
                ("table", {"head": ["Soin d'un trait, sans critique", "Avant le nerf", "Octobre", "Aujourd'hui"], "rows": [
                    ["Avec 500 de puissance de soins", "816", "[nerf]520[/nerf]", "[up]945[/up]"],
                    ["Avec 1 000 de puissance de soins", "958", "[nerf]615[/nerf]", "[up]1 040[/up]"],
                    ["Soins par point de mana (500 de puissance)", "6,9", "[nerf]4,1[/nerf]", "[up]7,4[/up]"]]}),
                ("p", "Même le rendement en mana dépasse celui du départ. Ce calcul utilise le sort seul, sans talent ni équipement qui réduise son coût."),
                ("h2", "Ce que font les meilleurs Prêtres Discipline en raid"),
                ("p", "Nous avons lu les combats des 25 Prêtres Discipline les mieux classés contre **Sonya Darkhallow**, le huitième boss de Barrow Deeps. Tous datent d'après le correctif."),
                ("table", {"head": ["Sort", "Part des soins"], "rows": [
                    ["{spell:10901|spell_holy_powerwordshield|Mot de pouvoir : Bouclier}", "35 %"],
                    ["{spell:1316995|spell_holy_penance|Pénitence}", "[up]20 %[/up]"],
                    ["{spell:10929|spell_holy_renew|Rénovation}", "19 %"],
                    ["{spell:10917|spell_holy_flashheal|Soins rapides}", "11 %"],
                    ["{spell:10963|spell_holy_greaterheal|Soins supérieurs}", "7 %"]]}),
                ("p", "Pénitence arrive deuxième, derrière le bouclier. C'est logique : le même correctif a fait passer de 15 à **60 %** la réduction de mana que le talent {i:spell_holy_pureofheart} Protection de l'âme accorde au bouclier."),
                ("p", "Un lancer complet rend environ **2 900 points de vie** utiles, critiques compris et soins en trop déduits. Mais ces joueurs ne la lancent que **2,8 fois par minute**, alors que sa recharge en permet 5. Aucun ne s'en est servi pour attaquer le boss."),
                ("h2", "Ce que tu dois faire maintenant"),
                ("list", [
                    "**En raid** : lance Pénitence dès qu'un allié blessé peut la recevoir en entier. La garder trop longtemps, c'est perdre un gros soin.",
                    "**En donjon** : elle redevient un bon choix pour remonter le tank, même en économisant ton mana.",
                    "**Équipement** : cinq pièces des Habits de conviction baissent sa recharge de 12 à 11 secondes.",
                    "**En attaque** : ne compte pas dessus. Ses dégâts n'ont pas été relevés depuis octobre.",
                ]),
                ("h2", "Conclusion"),
                ("p", "Si tu avais écarté Pénitence à cause du nerf de la bêta, c'est le moment d'y revenir. Le sort coûte un peu plus cher, mais il soigne mieux qu'à l'origine. Et même les meilleurs joueurs ne l'utilisent pas encore à fond."),
                ("note", "Méthode : valeurs d'octobre lues dans la liste de Wowhead, valeurs actuelles lues sur les infobulles de Wowhead le 31 décembre 2026. Soins d'un trait = base + part de la puissance de soins, sans critique, calculés et non simulés. Combats : 25 victoires publiques du 17 au 29 décembre 2026, lues par l'API officielle de Warcraft Logs, un seul boss. Parts moyennes, cadence médiane. Aucun nom de joueur n'est conservé."),
            ],
            "faq": [
                ("Pénitence est-elle nerfée dans WoW Forever ?", "Elle l'a été en octobre, pendant la bêta. Depuis le 15 décembre 2026, ses soins de base sont doublés : 850 par trait au dernier rang, plus qu'avant le nerf (673). Ses dégâts restent affaiblis."),
                ("Quelle est la recharge de Pénitence ?", "12 secondes. L'ensemble de soin T1, les Habits de conviction, la réduit d'une seconde avec cinq pièces."),
                ("Pénitence est-elle le premier soin du Prêtre Discipline ?", "Non, c'est Mot de pouvoir : Bouclier, avec 35 % des soins dans nos relevés. Pénitence est deuxième avec 20 %."),
            ],
            "links": [
                ("Guide du Prêtre Discipline", "wow-forever/guides/priest/discipline/"),
                ("Ensembles de classe du Prêtre", "wow-forever/sets/priest/"),
                ("Stratégie des boss de Barrow Deeps", "wow-forever/raids/barrow-deeps/guide/"),
                ("Calculateur de talents du Prêtre", "wow-forever/talents/priest/"),
            ],
        },
        "en": {
            "title": "WoW Forever Penance: Beta Nerf, Then Healing Doubled",
            "description": "Discipline Priest: Penance was nerfed in October, then its healing was doubled on December 15. The values, and its real share for 25 raid healers.",
            "h1": "Discipline Priest: Penance now heals for more than before its nerf",
            "lede": "In October, the **WoW Forever** beta weakened {spell:1316995|spell_holy_penance|Penance}, the signature spell of the **Discipline Priest**. Since December 15, Blizzard has [up]doubled its base healing[/up]. At max rank each bolt restores 850 health, against 673 before the nerf. Its damage stayed at the weakened level.",
            "summary": [
                "{up} **Healing** at max rank: 673 before the nerf, 425 in October, [up]850 today[/up].",
                "{nerf} **Damage**: 131 before the nerf, [nerf]92 today[/nerf]. It was never raised again.",
                "In raids, Penance is **20%** of the healing done by the best Discipline Priests.",
                "Those players cast it at only [eq]56%[/eq] of its maximum pace, so there is room to improve.",
            ],
            "body": [
                ("clip", {"src": "pretre-t1-3d", "name": "Priest in Vestments of Conviction, the T1 healing set, in 3D", "cap": "Vestments of Conviction, the Priest T1 healing set: five pieces take 1 second off the Penance cooldown. 3D render by BrokenMeta.gg from the game model."}),
                ("h2", "What does Penance do?"),
                ("p", "Penance fires three bolts of light over two seconds, the first one instantly. It heals an ally or hurts an enemy. Its cooldown is 12 seconds."),
                ("p", "It is the big, fast heal of the specialization, so any change to its values is felt right away in dungeons and raids."),
                ("h2", "From the October nerf to the December buff"),
                ("p", "On October 8, the beta cut its healing, its damage and its share of spell power, and raised its mana cost. On December 15, a hotfix increased its base healing by [up]100%[/up]. Here is the max rank at each step."),
                ("table", {"head": ["Max rank, per bolt", "Before the nerf", "October", "Today"], "rows": [
                    ["**Base healing**", "673", "[nerf]425[/nerf]", "[up]850[/up]"],
                    ["**Base damage**", "131", "[nerf]92[/nerf]", "[nerf]92[/nerf]"],
                    ["**Share of spell power**", "28.5%", "[nerf]19%[/nerf]", "19%"],
                    ["**Mana cost of the spell**", "355", "[nerf]385[/nerf]", "385"]]}),
                ("p", "The hotfix covers every rank. At level 30, the first rank restores 260 health per bolt, against 134 after the nerf."),
                ("h2", "Is Penance really stronger than before?"),
                ("p", "Yes, for healing. Its share of spell power is still lower than at the start, but the new base more than makes up for it. You would need more than **1,800 healing power** for the old version to win again."),
                ("table", {"head": ["Healing of one bolt, no crit", "Before the nerf", "October", "Today"], "rows": [
                    ["With 500 healing power", "816", "[nerf]520[/nerf]", "[up]945[/up]"],
                    ["With 1,000 healing power", "958", "[nerf]615[/nerf]", "[up]1,040[/up]"],
                    ["Healing per point of mana (500 power)", "6.9", "[nerf]4.1[/nerf]", "[up]7.4[/up]"]]}),
                ("p", "Even its mana efficiency is better than at the start. This uses the spell alone, without any talent or gear that lowers its cost."),
                ("h2", "What the best Discipline Priests do in raids"),
                ("p", "We read the fights of the 25 highest ranked Discipline Priests against **Sonya Darkhallow**, the eighth boss of Barrow Deeps. All of them took place after the hotfix."),
                ("table", {"head": ["Spell", "Share of healing"], "rows": [
                    ["{spell:10901|spell_holy_powerwordshield|Power Word: Shield}", "35%"],
                    ["{spell:1316995|spell_holy_penance|Penance}", "[up]20%[/up]"],
                    ["{spell:10929|spell_holy_renew|Renew}", "19%"],
                    ["{spell:10917|spell_holy_flashheal|Flash Heal}", "11%"],
                    ["{spell:10963|spell_holy_greaterheal|Greater Heal}", "7%"]]}),
                ("p", "Penance comes second, behind the shield. That makes sense: the same hotfix raised the mana discount that the {i:spell_holy_pureofheart} Soul Warding talent gives the shield from 15 to **60%**."),
                ("p", "One full cast restores about **2,900 useful health**, crits included and overhealing removed. Yet these players cast it only **2.8 times per minute**, while its cooldown allows 5. None of them used it to attack the boss."),
                ("h2", "What you should do now"),
                ("list", [
                    "**In raids**: cast Penance as soon as an injured ally can take all of it. Holding it too long wastes a big heal.",
                    "**In dungeons**: it is a good pick again to bring the tank back up, even when you are saving mana.",
                    "**Gear**: five pieces of Vestments of Conviction cut its cooldown from 12 to 11 seconds.",
                    "**On offense**: do not rely on it. Its damage has not been raised since October.",
                ]),
                ("h2", "Conclusion"),
                ("p", "If you dropped Penance because of the beta nerf, now is the time to come back to it. The spell costs a little more, but it heals better than it did originally. And even the best players do not use it to the full yet."),
                ("note", "Method: October values from the Wowhead list, current values read from Wowhead tooltips on December 31, 2026. Healing of one bolt = base + share of healing power, no crit, calculated and not simulated. Fights: 25 public kills from December 17 to 29, 2026, read through the official Warcraft Logs API, one boss only. Average shares, median pace. No player name is kept."),
            ],
            "faq": [
                ("Is Penance nerfed in WoW Forever?", "It was in October, during the beta. Since December 15, 2026 its base healing is doubled: 850 per bolt at max rank, more than before the nerf (673). Its damage is still weakened."),
                ("What is the cooldown of Penance?", "12 seconds. The T1 healing set, Vestments of Conviction, takes one second off with five pieces."),
                ("Is Penance the main heal of a Discipline Priest?", "No, that is Power Word: Shield, with 35% of the healing in our data. Penance is second with 20%."),
            ],
            "links": [
                ("Discipline Priest guide", "wow-forever/guides/priest/discipline/"),
                ("Priest class sets", "wow-forever/sets/priest/"),
                ("Barrow Deeps boss strategies", "wow-forever/raids/barrow-deeps/guide/"),
                ("Priest talent calculator", "wow-forever/talents/priest/"),
            ],
        },
    },
    {
        "slug": "wolfshead-helm-nerf-druide-wow-forever",
        "date": "2026-10-09",
        "updated": "2026-10-09",
        "draft": False,
        "tag": "tuning",
        "kind": "nerf",
        "class": "druid",
        "image": "assets/img/spec/druid-feral-combat.png",
        "sources": [
            ("Wowhead : Wolfshead Helm Nerfed in Latest WoW: Forever Beta Build (9 Oct. 2026)",
             "https://www.wowhead.com/news=383334/wolfshead-helm-nerfed-in-latest-wow-forever-beta-build"),
        ],
        "fr": {
            "title": "Nerf Wolfshead Helm WoW Forever : 20 à 5 énergie",
            "description": "Build bêta WoW Forever : le Wolfshead Helm du Druide Farouche ne donne plus que 5 énergie avec Shifting Power, contre 20 avant. Ce qui change.",
            "h1": "Druide Farouche : le nerf du Wolfshead Helm dans WoW Forever",
            "lede": "Le dernier build de la bêta de **WoW Forever** est un **nerf du Wolfshead Helm**, le casque de cuir de niveau 40 du **Druide Farouche**. Dans WoW Classic, il donnait de l'énergie à chaque passage en forme de félin, ce qui nourrissait le « powershifting ». Dans Forever, il agit sur **Shifting Power** : le bonus [nerf]passe de 20 à 5 énergie[/nerf], selon Wowhead.",
            "body": [
                ("cards", [("spell_druid_displacement", "Shifting Power", "Bonus du casque : 20 à 5 énergie", "nerf"),
                           ("ability_mount_jungletiger", "Wolfshead Helm", "Casque de cuir niveau 40", "nerf")]),
                ("h2", "Wolfshead Helm : ce qui change"),
                ("list", [
                    "{nerf} **Wolfshead Helm** : le bonus d'énergie obtenu en activant {i:spell_druid_displacement} **Shifting Power** tombe de [nerf]20 à 5[/nerf].",
                    "Le casque ne sert plus de moteur au powershifting : Shifting Power convertit du mana en énergie sans macro, et le casque n'ajoute qu'un petit complément.",
                ]),
                ("bars", {"unit": "énergie", "rows": [("Bonus de Shifting Power", 20, 5)]}),
                ("h2", "Ce que ça change pour ton Druide Farouche"),
                ("list", [
                    "Dans Classic, le Wolfshead Helm était le meilleur objet de son emplacement pendant tout Classic et l'essentiel de Burning Crusade : Wowhead rappelle que beaucoup de joueurs ne voulaient pas le revoir indétrônable. Ce nerf va dans ce sens.",
                    "Le casque reste utile, mais il faudra comparer avec d'autres casques de niveau 40 plutôt que le prendre par défaut.",
                    "Nous ne chiffrons pas ce changement : le build Farouche [eq]n'est pas simulé[/eq] dans notre simulateur niveau 60, donc aucun pourcentage de DPS n'est donné.",
                ]),
                ("note", "Méthode : faits tirés de l'article Wowhead du 9 octobre 2026, réécrits ; aucune simulation ni classement d'objets. La bêta change souvent."),
            ],
            "faq": [
                ("Le Wolfshead Helm est-il nerf dans WoW Forever ?", "Oui : dans le dernier build de la bêta, il ne donne plus que 5 énergie avec Shifting Power, contre 20 auparavant."),
                ("Que fait le Wolfshead Helm dans WoW Forever ?", "Il augmente l'énergie gagnée en activant Shifting Power, le talent qui convertit du mana en énergie et remplace le powershifting d'origine."),
            ],
            "links": [
                ("Guide Druide Farouche", "wow-forever/guides/druid/feral-combat/"),
                ("Calculateur de talents Druide", "wow-forever/talents/druid/"),
                ("Shifting Power : l'article", "wow-forever/actualites/druide-farouche-shifting-power-wow-forever/"),
            ],
        },
        "en": {
            "title": "Wolfshead Helm nerf WoW Forever: 20 to 5 Energy",
            "description": "WoW Forever beta build: the Feral Druid's Wolfshead Helm now gives only 5 Energy with Shifting Power, down from 20. What changes for you.",
            "h1": "Feral Druid: the Wolfshead Helm nerf in WoW Forever",
            "lede": "The latest **WoW Forever** beta build is a **nerf to the Wolfshead Helm**, the level 40 leather helm of the **Feral Druid**. In WoW Classic it granted Energy on every shift into Cat Form, which fuelled \"powershifting\". In Forever it works with **Shifting Power**: the bonus [nerf]drops from 20 to 5 Energy[/nerf], according to Wowhead.",
            "body": [
                ("cards", [("spell_druid_displacement", "Shifting Power", "Helm bonus: 20 to 5 Energy", "nerf"),
                           ("ability_mount_jungletiger", "Wolfshead Helm", "Level 40 leather helm", "nerf")]),
                ("h2", "Wolfshead Helm: what changes"),
                ("list", [
                    "{nerf} **Wolfshead Helm**: the Energy bonus gained when you activate {i:spell_druid_displacement} **Shifting Power** falls from [nerf]20 to 5[/nerf].",
                    "The helm no longer drives powershifting: Shifting Power converts mana into Energy without a macro, and the helm only adds a small extra.",
                ]),
                ("bars", {"unit": "Energy", "rows": [("Shifting Power bonus", 20, 5)]}),
                ("h2", "What it means for your Feral Druid"),
                ("list", [
                    "In Classic, the Wolfshead Helm was the best item in its slot for all of Classic and most of Burning Crusade: Wowhead notes many players did not want it to stay unbeatable. This nerf goes that way.",
                    "The helm is still useful, but you should compare it with other level 40 helms rather than take it by default.",
                    "We put no number on this change: the Feral build is [eq]not simulated[/eq] in our level-60 simulator, so no DPS percentage is given.",
                ]),
                ("note", "Method: facts taken from Wowhead's October 9, 2026 article, rewritten; no simulation or item ranking. The beta changes often."),
            ],
            "faq": [
                ("Is the Wolfshead Helm nerfed in WoW Forever?", "Yes: in the latest beta build it only gives 5 Energy with Shifting Power, down from 20."),
                ("What does the Wolfshead Helm do in WoW Forever?", "It increases the Energy gained when you activate Shifting Power, the talent that converts mana into Energy and replaces original powershifting."),
            ],
            "links": [
                ("Feral Druid guide", "wow-forever/guides/druid/feral-combat/"),
                ("Druid talent calculator", "wow-forever/talents/druid/"),
                ("The Shifting Power article", "wow-forever/actualites/druide-farouche-shifting-power-wow-forever/"),
            ],
        },
    },
    {
        "slug": "truthseekers-bow-niveau-40-nerf-wow-forever",
        "date": "2026-10-13",
        "updated": "2026-10-13",
        "draft": False,
        "tag": "tuning",
        "kind": "nerf",
        "class": "hunter",
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_weapon_bow_08.jpg",
        "sources": [
            ("Wowhead : Truthseeker's Bow is now restricted to Level 40 in WoW: Forever (8 Oct. 2026)",
             "https://www.wowhead.com/news=383326/truthseekers-bow-is-now-restricted-to-level-40-in-wow-forever"),
        ],
        "fr": {
            "title": "Nerf Truthseeker's Bow WoW Forever : niveau 40 requis",
            "description": "Bêta WoW Forever : le Truthseeker's Bow, récompense des livres de bibliothèque, exige désormais le niveau 40 au lieu du 30. Ce qui change.",
            "h1": "Nerf du Truthseeker's Bow dans WoW Forever : l'arc passe au niveau 40",
            "lede": "Dans le dernier build de la bêta de **WoW Forever**, le **Truthseeker's Bow** subit un **nerf** : cet arc, récompense de la quête des livres de bibliothèque au **niveau 30**, demande maintenant le [nerf]niveau 40[/nerf] pour être équipé. Les **Chasseurs** (et les autres porteurs d'arc) ne pourront donc plus s'en servir dès la remise des 25 livres.",
            "body": [
                ("cards", [("inv_weapon_bow_08", "Truthseeker's Bow", "Niveau requis : 30 à 40", "nerf"),
                           ("inv_misc_book_09", "Quête des livres", "25 livres rendus au niveau 30", "eq")]),
                ("h2", "Truthseeker's Bow : ce qui change"),
                ("list", [
                    "{nerf} **Truthseeker's Bow** : l'arc ne peut plus être équipé dès le niveau 30, il exige le [nerf]niveau 40[/nerf].",
                    "{eq} Statistiques inchangées : arc de niveau d'objet 45, 46 - 87 de dégâts, vitesse 2,80 (environ 23,7 DPS), +7 Agilité et +3 Endurance.",
                    "Les deux autres choix de la quête ne s'équipaient déjà qu'au niveau 40 : l'arc était le seul à être utilisable tout de suite, ce qui n'est plus le cas.",
                ]),
                ("bars", {"unit": "niveau requis", "rows": [("Truthseeker's Bow", 30, 40)]}),
                ("h2", "Ce que ça change pour ton Chasseur"),
                ("list", [
                    "Si tu comptais sur cet arc pour passer le niveau 30, oublie-le : prévois une autre arme à distance.",
                    "L'arc reste intéressant plus tard : il garde son niveau d'objet 45 et n'est plus qu'une récompense de milieu de parcours.",
                    "Nous ne chiffrons pas ce changement : aucune simulation ni classement d'objets n'a été fait ici, donc aucun pourcentage de DPS n'est donné.",
                ]),
                ("note", "Méthode : faits tirés de l'article Wowhead du 8 octobre 2026, réécrits ; aucune simulation. La bêta change souvent."),
            ],
            "faq": [
                ("Le Truthseeker's Bow est-il nerfé dans WoW Forever ?", "Oui : dans le dernier build de la bêta, il demande le niveau 40 pour être équipé, alors qu'on pouvait l'utiliser dès le niveau 30."),
                ("Comment obtenir le Truthseeker's Bow dans WoW Forever ?", "C'est l'une des récompenses de la quête de livres de bibliothèque, débloquée au niveau 30 en rendant 25 livres."),
            ],
            "links": [
                ("Guide Chasseur Précision", "wow-forever/guides/hunter/marksmanship/"),
                ("Calculateur de talents Chasseur", "wow-forever/talents/hunter/"),
                ("L'arc des livres de bibliothèque", "wow-forever/actualites/livres-bibliotheque-arc-niveau-30-wow-forever/"),
            ],
        },
        "en": {
            "title": "Truthseeker's Bow nerf WoW Forever: level 40 needed",
            "description": "WoW Forever beta: the Truthseeker's Bow, a library-book reward, now needs level 40 instead of 30. Here is what changes for you.",
            "h1": "Truthseeker's Bow nerf in WoW Forever: the bow moves to level 40",
            "lede": "In the latest **WoW Forever** beta build, the **Truthseeker's Bow** gets a **nerf**: this bow, a reward of the library-book quest at **level 30**, now requires [nerf]level 40[/nerf] to equip. **Hunters** (and other bow users) can no longer use it as soon as the 25 books are handed in.",
            "body": [
                ("cards", [("inv_weapon_bow_08", "Truthseeker's Bow", "Required level: 30 to 40", "nerf"),
                           ("inv_misc_book_09", "Library book quest", "25 books handed in at level 30", "eq")]),
                ("h2", "Truthseeker's Bow: what changes"),
                ("list", [
                    "{nerf} **Truthseeker's Bow**: the bow can no longer be equipped at level 30, it now requires [nerf]level 40[/nerf].",
                    "{eq} Stats unchanged: item level 45 bow, 46 - 87 damage, speed 2.80 (about 23.7 DPS), +7 Agility and +3 Stamina.",
                    "The quest's other two reward choices could already only be equipped at level 40: the bow was the only one usable right away, which is no longer true.",
                ]),
                ("bars", {"unit": "required level", "rows": [("Truthseeker's Bow", 30, 40)]}),
                ("h2", "What it means for your Hunter"),
                ("list", [
                    "If you counted on this bow to get through level 30, forget it: plan on another ranged weapon.",
                    "The bow stays interesting later: it keeps its item level 45 and becomes a mid-journey reward.",
                    "We put no number on this change: no simulation or item ranking was run here, so no DPS percentage is given.",
                ]),
                ("note", "Method: facts taken from Wowhead's October 8, 2026 article, rewritten; no simulation. The beta changes often."),
            ],
            "faq": [
                ("Is the Truthseeker's Bow nerfed in WoW Forever?", "Yes: in the latest beta build it requires level 40 to equip, whereas it could be used from level 30."),
                ("How do you get the Truthseeker's Bow in WoW Forever?", "It is one of the rewards of the library-book quest, unlocked at level 30 by handing in 25 books."),
            ],
            "links": [
                ("Marksmanship Hunter guide", "wow-forever/guides/hunter/marksmanship/"),
                ("Hunter talent calculator", "wow-forever/talents/hunter/"),
                ("The library-book bow", "wow-forever/actualites/livres-bibliotheque-arc-niveau-30-wow-forever/"),
            ],
        },
    },
    {"slug": "penalite-resurrection-durabilite-wow-forever"},   # text in wow_articles_jan01.py
    {
        "slug": 'recompenses-quetes-donjon-wetlands-wow-forever',
        "format": "brief",
        "date": "2026-10-10",
        "updated": "2026-10-10",
        "draft": False,
        "tag": 'tuning',
        "kind": 'nerf',
        "class": None,
        "image": 'https://wow.zamimg.com/images/wow/icons/large/inv_misc_map_01.jpg',
        "sources": [
            ('Wowhead : More Dungeon Quest Rewards Reduced in Rarity in Latest WoW: Forever Build (8 Oct. 2026)',
             'https://www.wowhead.com/news=383330/more-dungeon-quest-rewards-reduced-in-rarity-in-latest-wow-forever-build'),
        ],
        "fr": {
            "title": 'WoW Forever : quêtes du donjon Wetlands moins généreuses',
            "description": 'WoW Forever : les récompenses de quêtes du donjon Excavation Site: Wetlands perdent en rareté dans le dernier build de la bêta.',
            "h1": 'WoW Forever : les récompenses du donjon Excavation Site: Wetlands rabaissées',
            "lede": "Le dernier build de la bêta de **WoW Forever** réduit la **rareté des récompenses de quêtes** du nouveau donjon **Excavation Site: Wetlands**. Ce donjon attirait beaucoup de monde depuis le passage au niveau 30 maximum. Les quêtes restent intéressantes à faire, mais l'équipement obtenu est moins attractif qu'avant, avec des statistiques revues à la baisse sur plusieurs pièces. D'autres pièces gardent leur rareté mais changent de statistiques.",
            "body": [
                ("h2", 'Ce que ça change pour toi'),
                ("list", ["**Armes, bijoux et armures** de niveau d'objet 33 à 43 touchés : haches, masses, anneaux, bracelets, ceinture, amulettes.", "**Statistiques en baisse** sur la plupart des pièces, par exemple moins de dégâts d'arme ou moins de bonus aux sorts.", "**Quand même utile** : les quêtes du donjon restent une source d'équipement pour monter au niveau 30.", '**Dos** : deux capes gardent leur rareté mais leurs statistiques changent.']),
            ],
            "faq": [],
            "links": [('Donjons de WoW Forever', 'wow-forever/dungeons/'), ('Bêta de WoW Forever', 'wow-forever/sortie/')],
        },
        "en": {
            "title": 'WoW Forever: Wetlands Dungeon Quest Rewards Nerfed',
            "description": 'WoW Forever: quest rewards from the Excavation Site: Wetlands dungeon lose rarity in the latest beta build. Several items also get lower stats.',
            "h1": 'WoW Forever: Excavation Site: Wetlands quest rewards toned down',
            "lede": 'The latest **WoW Forever** beta build lowers the **rarity of quest rewards** from the new **Excavation Site: Wetlands** dungeon, which drew crowds once the level cap rose to 30. The quests are still worth doing, but the gear is less appealing than before, with weaker stats on several pieces. A few other items keep their rarity but get different stats.',
            "body": [
                ("h2", 'What it means for you'),
                ("list", ['**Weapons, jewelry and armor** at item level 33 to 43 are affected: axes, maces, rings, bracers, a belt, necks.', '**Lower stats** on most pieces, for example less weapon damage or smaller spell bonuses.', '**Still useful**: the dungeon quests remain a source of gear on the way to level 30.', '**Cloaks**: two keep their rarity but get different stats.']),
            ],
            "faq": [],
            "links": [('WoW Forever dungeons', 'wow-forever/dungeons/'), ('WoW Forever beta', 'wow-forever/sortie/')],
        },
    },
    {
        "slug": 'nouveaux-sets-donjon-defias-violet-kroldok-wow-forever',
        "format": "brief",
        "date": "2026-10-10",
        "updated": "2026-10-10",
        "draft": False,
        "tag": 'news',
        "kind": 'eq',
        "class": None,
        "image": 'https://wow.zamimg.com/images/wow/icons/large/inv_chest_cloth_17.jpg',
        "sources": [
            ('Wowhead : Three New Gear Sets Revealed in Latest WoW: Forever Beta Build (9 Oct. 2026)',
             'https://www.wowhead.com/news=383336/three-new-gear-sets-revealed-in-latest-wow-forever-beta-build'),
        ],
        "fr": {
            "title": 'WoW Forever : 3 nouveaux sets de donjon (Deadmines, Dalaran)',
            "description": "WoW Forever : trois sets découverts, Defias Enforcer's Garb, Violet Sorcerer's Vestments et Krol'dok Battlegear, liés à des donjons.",
            "h1": "WoW Forever : trois nouveaux sets d'équipement liés à des donjons",
            "lede": "Le dernier build de la bêta de **WoW Forever** contient trois **nouveaux sets** : **Defias Enforcer's Garb**, **Violet Sorcerer's Vestments** et **Krol'dok Battlegear**. Leurs noms laissent penser qu'ils viennent des Deadmines, du donjon City of Dalaran et de Krol'dok Stronghold, un donjon de niveau 40 pas encore jouable en bêta. Les bonus de set sont déjà visibles dans les données du jeu.",
            "body": [
                ("h2", 'Ce que ça change pour toi'),
                ("list", ["**Defias Enforcer's Garb** : +10 résistance au feu, +15 endurance, +1 épées, puis une chance d'augmenter les critiques de 2 % (doublé dans les marais).", "**Violet Sorcerer's Vestments** : +5 résistance aux arcanes, +10 esprit, régénération de mana en incantant, et une chance d'invoquer un élémentaire des arcanes.", "**Krol'dok Battlegear** : +100 armure, +5 défense, soin sur blocage et gain d'endurance cumulable quand tu subis des dégâts.", "**À vérifier** : l'origine exacte des pièces reste à confirmer en jouant les donjons."]),
            ],
            "faq": [],
            "links": [('Donjons de WoW Forever', 'wow-forever/dungeons/'), ('Donjon Deadmines', 'wow-forever/dungeons/deadmines/'), ('Bêta de WoW Forever', 'wow-forever/sortie/')],
        },
        "en": {
            "title": 'WoW Forever: 3 New Dungeon Gear Sets Found',
            "description": "WoW Forever: three new sets found in the beta, Defias Enforcer's Garb, Violet Sorcerer's Vestments and Krol'dok Battlegear, tied to dungeons.",
            "h1": 'WoW Forever: three new dungeon-themed gear sets',
            "lede": "The latest **WoW Forever** beta build contains three **new gear sets**: **Defias Enforcer's Garb**, **Violet Sorcerer's Vestments** and **Krol'dok Battlegear**. Their names point to the Deadmines, the City of Dalaran dungeon and Krol'dok Stronghold, a level 40 dungeon not yet playable on the beta. The set bonuses are already visible in the game data.",
            "body": [
                ("h2", 'What it means for you'),
                ("list", ["**Defias Enforcer's Garb**: +10 fire resistance, +15 stamina, +1 swords, then a chance to raise crit by 2% (doubled in swamps).", "**Violet Sorcerer's Vestments**: +5 arcane resistance, +10 spirit, mana regeneration while casting, and a chance to summon an Arcane Elemental.", "**Krol'dok Battlegear**: +100 armor, +5 defense, healing on block and a stacking stamina gain when you take damage.", '**To confirm**: the exact source of each piece still has to be checked in the dungeons.']),
            ],
            "faq": [],
            "links": [('WoW Forever dungeons', 'wow-forever/dungeons/'), ('Deadmines dungeon', 'wow-forever/dungeons/deadmines/'), ('WoW Forever beta', 'wow-forever/sortie/')],
        },
    },
    {
        "slug": 'gdkp-interdit-na-europe-wow-forever',
        "format": "brief",
        "date": "2026-10-10",
        "updated": "2026-10-10",
        "draft": False,
        "tag": 'news',
        "kind": None,
        "class": None,
        "image": 'https://wow.zamimg.com/images/wow/icons/large/inv_misc_coin_01.jpg',
        "sources": [
            ('Wowhead : GDKP Ban Only Applies to NA and Europe Realms - 4Gamers Interview (9 Oct. 2026)',
             'https://www.wowhead.com/news=383345/gdkp-ban-only-applies-to-na-and-europe-realms-4gamers-interview'),
        ],
        "fr": {
            "title": "WoW Forever : l'interdiction du GDKP ne vise que NA et EU",
            "description": "WoW Forever : selon Blizzard, l'interdiction du GDKP ne s'applique qu'aux royaumes d'Amérique du Nord et d'Europe. Or et économie.",
            "h1": "WoW Forever : le ban du GDKP ne concerne que l'Amérique du Nord et l'Europe",
            "lede": "Dans une interview avec 4Gamers Taiwan, Clay Stone précise que l'**interdiction du GDKP** annoncée pour **WoW Forever** ne s'applique qu'aux régions **Amérique du Nord et Europe**. Blizzard justifie le ban par la protection des joueurs aux moyens limités et par la lutte contre l'achat d'or et le blanchiment. L'équipe dit aussi que les joueurs gagneront nettement plus d'or que dans le Classic d'origine.",
            "body": [
                ("h2", 'Ce que ça change pour toi'),
                ("list", ["**Joueur européen** : le GDKP (enchères d'objets en or dans les raids) sera interdit sur tes royaumes.", '**Autres régions** : pas concernées, selon cette interview.', "**Économie** : acheter à l'hôtel des ventes reste au cœur du jeu, avec plus d'or gagné qu'en Classic."]),
            ],
            "faq": [],
            "links": [('FAQ WoW Forever', 'wow-forever/faq/'), ('Raids de WoW Forever', 'wow-forever/raids/'), ('Date de sortie de WoW Forever', 'wow-forever/sortie/')],
        },
        "en": {
            "title": 'WoW Forever: GDKP Ban Only Covers NA and EU',
            "description": 'WoW Forever: per Blizzard, the GDKP ban only applies to North America and Europe realms. What it means for gold and the economy.',
            "h1": 'WoW Forever: the GDKP ban only applies to North America and Europe',
            "lede": 'In an interview with 4Gamers Taiwan, Clay Stone clarified that the **GDKP ban** announced for **WoW Forever** only applies to **North America and Europe**. Blizzard justifies it by protecting players with fewer resources and by fighting gold buying and laundering. The team also says players will earn noticeably more gold than in the original Classic.',
            "body": [
                ("h2", 'What it means for you'),
                ("list", ['**European player**: GDKP (gold-bid loot auctions in raids) will be banned on your realms.', '**Other regions**: not covered, according to this interview.', '**Economy**: buying from the Auction House stays a core part of the game, with more gold earned than in Classic.']),
            ],
            "faq": [],
            "links": [('WoW Forever FAQ', 'wow-forever/faq/'), ('WoW Forever raids', 'wow-forever/raids/'), ('WoW Forever release date', 'wow-forever/sortie/')],
        },
    },
    {
        "slug": "classes-pas-modernisees-interview-techradar-wow-forever",
        "format": "brief",
        "date": "2026-10-13",
        "updated": "2026-10-13",
        "draft": False,
        "tag": "dev",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_misc_book_09.jpg",
        "sources": [
            ("Wowhead : WoW: Forever Classes Won't Be Modernized - TechRadar Interview with Blizzard (12 Oct. 2026)",
             "https://www.wowhead.com/news=383378/wow-forever-classes-wont-be-modernized-techradar-interview-with-blizzard"),
        ],
        "fr": {
            "title": "WoW Forever : classes non modernisées, respec chère",
            "description": "Interview de Blizzard sur WoW Forever : classes Classic conservées, respec au prix croissant, pas de races Retail, pas de pierres de rencontre.",
            "h1": "WoW Forever : Blizzard ne modernisera pas les classes",
            "lede": "Dans une série d'interviews avec TechRadar, Blizzard détaille sa vision de **WoW Forever**. Les **classes Classic** ne seront pas refondues : elles doivent rester simples, mais avec une vraie profondeur, et le rythme du combat d'origine est conservé. Le changement de spécialisation ne sera pas bon marché : son prix grimpe vite et se réinitialise une fois par semaine. Les races de Retail ne sont pas prévues, et les pierres de rencontre ne sont pas souhaitées, car les téléportations rapides rétrécissent le monde.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Classes** : les talents et les rotations que tu connais de Classic restent la base, pas de refonte à la Retail.",
                    "**Respec** : prévois de l'or, le coût augmente rapidement et retombe une fois par semaine. Choisis ton build avant de payer.",
                    "**Races** : seules les races du lore d'origine, pas de races Retail.",
                    "**Voyage** : pas de pierres de rencontre, ce qui garde son identité de classe au Démoniste.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Calculateur de talents", "wow-forever/talents/"),
                ("FAQ WoW Forever", "wow-forever/faq/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Classes Not Modernized, Pricey Respec",
            "description": "Blizzard interview on WoW Forever: Classic classes kept, rising respec price, no Retail races, no Summoning Stones.",
            "h1": "WoW Forever: Blizzard will not modernize the classes",
            "lede": "In a series of interviews with TechRadar, Blizzard lays out its vision for **WoW Forever**. The **Classic classes** will not be overhauled: they should stay simple but with real depth, and the original combat pacing is kept. Respeccing will not be cheap: the price climbs quickly and resets once a week. Retail races are not planned, and Summoning Stones are not wanted because quick teleports shrink the world.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Classes**: the Classic talents and rotations you know remain the base, no Retail-style overhaul.",
                    "**Respec**: bring gold, the cost rises fast and drops back once a week. Settle on your build before paying.",
                    "**Races**: only the original lore races, no Retail races.",
                    "**Travel**: no Summoning Stones, which keeps part of the Warlock class identity.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Talent calculator", "wow-forever/talents/"),
                ("WoW Forever FAQ", "wow-forever/faq/"),
            ],
        },
    },
    {
        "slug": "interview-jackediq-chaman-tank-collections-wow-forever",
        "format": "brief",
        "date": "2026-10-13",
        "updated": "2026-10-13",
        "draft": False,
        "tag": "dev",
        "kind": None,
        "class": "shaman",
        "image": "assets/img/spec/shaman-enhancement.png",
        "sources": [
            ("Wowhead : Shaman Tanks, Collections and Zones - JackedIQ Interview on WoW: Forever (13 Oct. 2026)",
             "https://www.wowhead.com/news=383381/shaman-tanks-collections-and-zones-jackediq-interview-on-wow-forever"),
        ],
        "fr": {
            "title": "WoW Forever : chaman tank, collections et zones",
            "description": "Interview de Blizzard par JackedIQ : chaman tank discuté mais pas prévu, collections cachées, objets qui changent le style de jeu, nouvelles zones.",
            "h1": "WoW Forever : ce que Blizzard dit du chaman tank et des zones",
            "lede": "Lors d'une interview menée par JackedIQ, des développeurs de **WoW Forever** ont abordé plusieurs sujets chers à la communauté. Le **chaman tank** est beaucoup discuté dans l'équipe, mais ce n'est pas un projet officiel pour l'instant. Le menu des **collections** n'affichera que ce que tu as déjà trouvé, pour garder les secrets du monde. Certains objets cachés, comme une épée qui fait du mage un combattant plus proche du corps à corps, pourraient changer ton style de jeu après la sortie. Côté **nouvelles zones**, rien n'est exclu (Norfendre, Pandarie), mais l'équipe se concentre d'abord sur la meilleure histoire à raconter.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Chaman** : ne compte pas sur un rôle de tank au lancement, il n'est pas officiellement prévu.",
                    "**Collections** : explore, tu ne verras une entrée qu'une fois l'objet obtenu.",
                    "**Objets cachés** : d'autres objets qui modifient ton style de jeu pourraient apparaître après la sortie.",
                    "**Zones** : pas d'annonce de nouveau continent, rien n'est exclu à long terme.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Talents du chaman", "wow-forever/talents/shaman/"),
                ("Date de sortie et éditions", "wow-forever/sortie/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Shaman Tanks, Collections, Zones",
            "description": "Blizzard on JackedIQ's interview: Shaman tanks discussed but not planned, hidden collections, playstyle items, possible new zones.",
            "h1": "WoW Forever: what Blizzard says about Shaman tanks and zones",
            "lede": "In an interview led by JackedIQ, **WoW Forever** developers covered several community favorites. **Shaman tanks** are a popular topic inside the team, but not something officially being pursued for now. The **collections** menu will only show what you have already found, to keep the world's secrets. Some hidden items, like a sword that turns Mages into more of a battle-mage, may change how you play after launch. On **new zones**, nothing is off the table (Northrend, Pandaria), but the team is first asking what the best story to tell is.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Shaman**: do not count on a tank role at launch, it is not officially planned.",
                    "**Collections**: explore, an entry appears only once you have the item.",
                    "**Hidden items**: more playstyle-changing items may turn up after release.",
                    "**Zones**: no new continent announced, nothing ruled out long term.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Shaman talents", "wow-forever/talents/shaman/"),
                ("Release date and editions", "wow-forever/sortie/"),
            ],
        },
    },
    {
        "slug": "double-specialisation-niveau-40-wow-forever",
        "date": "2026-10-13",
        "updated": "2026-12-31",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/ability_dualwield.jpg",
        "sources": [
            ("Wowhead : Dual Spec Costs 50 Gold at Level 40 (11 nov. 2026)", "https://www.wowhead.com/news=383835/dual-spec-costs-50-gold-at-level-40-unlock-secondary-talent-tree"),
            ("Wowhead : Blizzard Teases Possible Change to Unlock Level of Dual Spec (10 oct. 2026)", "https://www.wowhead.com/news=383320/blizzard-teases-possible-change-to-unlock-level-of-dual-spec-in-wow-forever"),
            ("Blizzard : WoW: Forever Hotfixes, liste du 13 novembre 2026 (forum officiel)", "https://us.forums.blizzard.com/en/wow/t/2403040"),
        ],
        "fr": {
            "title": "Double spécialisation WoW Forever : niveau 40, 50 po",
            "description": "La double spécialisation de WoW Forever s'achète au niveau 40 pour 50 pièces d'or. Où l'acheter, monture ou double spé d'abord, et quel duo choisir.",
            "h1": "Double spécialisation dans WoW Forever : prix, niveau et meilleurs duos",
            "lede": "Dans **WoW Forever**, la **double spécialisation** s'achète au **niveau 40**, chez l'entraîneur de ta classe, pour **50 pièces d'or**. Elle garde deux arbres de talents et te laisse passer de l'un à l'autre. L'idée d'un déblocage au niveau 30, évoquée avant la sortie, n'a pas été retenue.",
            "summary": [
                "**Niveau 40**, chez l'entraîneur de ta classe.",
                "**50 pièces d'or**, à payer une seule fois.",
                "La monture arrive au même niveau : il faut **150 pièces d'or** pour les deux.",
                "Elle sert surtout aux classes qui peuvent **tanker ou soigner** en plus de faire des dégâts.",
            ],
            "body": [
                ("h2", "À quoi sert la double spécialisation ?"),
                ("p", "Sans elle, tu n'as qu'un seul arbre de talents. Pour passer de DPS à soigneur, tu dois payer l'entraîneur, tout replacer, puis payer encore pour revenir. Et le prix grimpe à chaque fois."),
                ("p", "Avec la double spécialisation, tu prépares deux arbres et tu changes quand tu en as besoin. Un Guerrier peut faire ses quêtes en Fureur le jour et tanker un donjon le soir, sans repasser à la caisse."),
                ("h2", "Combien ça coûte, et où l'acheter ?"),
                ("table", {"head": ["", "Détail"], "rows": [
                    ["**Niveau requis**", "40"],
                    ["**Prix**", "50 pièces d'or"],
                    ["**Où**", "Entraîneur de ta classe"],
                    ["**Avec la monture**", "[nerf]150 pièces d'or[/nerf] en tout"]]}),
                ("p", "Avant la sortie, l'équipe se demandait si le niveau 40 était le bon et avait lancé l'idée du niveau 30 sur le ton de la plaisanterie. Le jeu est finalement sorti avec le niveau 40."),
                ("h2", "Monture ou double spécialisation : que prendre d'abord ?"),
                ("p", "Au niveau 40, peu de joueurs ont 150 pièces d'or. Il faut donc choisir, et la réponse dépend de ta façon de jouer."),
                ("list", [
                    "**Tu montes surtout en quêtes** : la monture d'abord. Tu gagnes du temps sur chaque trajet.",
                    "**Tu fais beaucoup de donjons** en tank ou en soigneur : la double spécialisation d'abord. Tu quêtes plus vite dans ton arbre de DPS et tu gardes ta place en groupe.",
                    "**Tu joues une classe de DPS pur** : la monture, sans hésiter. Un deuxième arbre de DPS peut attendre.",
                    "**Ensuite**, l'or rentre plus vite : les objets se vendent mieux et les quêtes de haut niveau paient davantage.",
                ]),
                ("h2", "Quel duo choisir selon ta classe ?"),
                ("p", "Cinq classes en profitent vraiment, car elles peuvent tenir un autre rôle en groupe. Pour chacune, voici la spécialisation de DPS la plus forte dans notre simulation au niveau 60, à garder à côté du rôle de groupe."),
                ("table", {"head": ["Classe", "Rôle en groupe", "Meilleur DPS à côté", "DPS simulé"], "rows": [
                    ["**Chaman**", "Soigneur", "{spec:shaman-enhancement|Amélioration}", "[up]1 171[/up] (6e sur 20)"],
                    ["**Druide**", "Tank ou soigneur", "{spec:druid-feral-combat|Combat farouche}", "[up]1 165[/up] (7e)"],
                    ["**Guerrier**", "Tank", "{spec:warrior-fury|Fureur}", "[up]1 149[/up] (9e)"],
                    ["**Paladin**", "Tank ou soigneur", "{spec:paladin-retribution|Vindicte}", "1 073 (15e)"],
                    ["**Prêtre**", "Soigneur", "{spec:priest-shadow|Ombre}", "1 025 (18e)"]]}),
                ("p", "Le Druide a un cas à part. Le félin et l'ours partagent le même arbre Farouche. S'il veut faire du DPS au corps à corps et tanker, il en a moins besoin que les autres. S'il veut **soigner**, elle devient très utile."),
                ("p", "Le Chasseur, le Voleur, le Mage et le Démoniste n'ont que des rôles de DPS. Pour eux, un deuxième arbre sert plutôt à séparer le JcE du JcJ."),
                ("h2", "Les bugs du lancement sont corrigés"),
                ("p", "Les premiers jours, acheter la double spécialisation pouvait vider ou dérégler les barres d'action à chaque déconnexion. Blizzard l'a corrigé le **13 novembre**. Le même correctif a réparé {i:spell_nature_crystalball} Omen of Clarity, un talent de Druide qui ne marchait plus après un changement d'arbre."),
                ("h2", "Ce que tu dois faire avant le niveau 40"),
                ("list", [
                    "**Mets 50 pièces d'or de côté** dès le niveau 30, ou 150 si tu veux aussi la monture.",
                    "**Prépare tes deux arbres** dans notre calculateur : tu n'auras plus qu'à les recopier.",
                    "**Garde l'équipement** de ton deuxième rôle au lieu de le vendre. Des talents de soin sans équipement de soin ne suffisent pas.",
                ]),
                ("h2", "Conclusion"),
                ("p", "À 50 pièces d'or payées une fois, la double spécialisation est un bon achat pour toute classe qui tanke ou qui soigne. Pour les autres, la monture passe d'abord. Dans tous les cas, prépare tes deux arbres avant : c'est gratuit."),
                ("note", "Méthode : niveau, prix et lieu lus chez Wowhead le 11 novembre 2026, après la sortie du jeu. Correctifs lus dans la liste officielle de Blizzard. DPS simulés avec le moteur WoWSims Forever, meilleur équipement connu au niveau 60, combats de 180 s contre un boss : ils aident à choisir pour la fin du jeu, pas pour le niveau 40."),
            ],
            "faq": [
                ("À quel niveau débloque-t-on la double spécialisation dans WoW Forever ?", "Au niveau 40, chez l'entraîneur de ta classe."),
                ("Combien coûte la double spécialisation dans WoW Forever ?", "50 pièces d'or, une seule fois. Avec la monture, qui arrive au même niveau, il faut 150 pièces d'or."),
                ("Faut-il acheter la monture ou la double spécialisation en premier ?", "La monture si tu montes en quêtes ou si tu joues une classe de DPS pur. La double spécialisation si tu tankes ou soignes souvent en donjon."),
            ],
            "links": [
                ("Calculateur de talents", "wow-forever/talents/"),
                ("Toutes les classes", "wow-forever/classes/"),
                ("Donjons par niveau", "wow-forever/dungeons/"),
                ("Classement des DPS", "wow-forever/tier-list/"),
            ],
        },
        "en": {
            "title": "WoW Forever Dual Spec: Level 40, 50 Gold, Best Pairs",
            "description": "WoW Forever dual spec unlocks at level 40 for 50 gold. Where to buy it, mount or dual spec first, and the best pair of specs for each class.",
            "h1": "Dual spec in WoW Forever: cost, level and best pairs",
            "lede": "In **WoW Forever**, **dual spec** is bought at **level 40** from your class trainer, for **50 gold**. It keeps two talent trees and lets you swap between them. The idea of unlocking it at level 30, floated before release, was not adopted.",
            "summary": [
                "**Level 40**, at your class trainer.",
                "**50 gold**, paid only once.",
                "The mount comes at the same level: you need **150 gold** for both.",
                "It mostly helps classes that can **tank or heal** as well as deal damage.",
            ],
            "body": [
                ("h2", "What is dual spec for?"),
                ("p", "Without it, you have a single talent tree. To go from DPS to healer you pay the trainer, place every point again, then pay once more to go back. And the price rises every time."),
                ("p", "With dual spec, you prepare two trees and swap when you need to. A Warrior can quest as Fury during the day and tank a dungeon in the evening without paying again."),
                ("h2", "How much does it cost, and where do you buy it?"),
                ("table", {"head": ["", "Detail"], "rows": [
                    ["**Required level**", "40"],
                    ["**Price**", "50 gold"],
                    ["**Where**", "Your class trainer"],
                    ["**With the mount**", "[nerf]150 gold[/nerf] in total"]]}),
                ("p", "Before release, the team wondered whether level 40 was right and jokingly floated level 30. The game finally shipped with level 40."),
                ("h2", "Mount or dual spec: which one first?"),
                ("p", "Few players have 150 gold at level 40. You have to choose, and the answer depends on how you play."),
                ("list", [
                    "**You mostly level through quests**: mount first. You save time on every trip.",
                    "**You run many dungeons** as a tank or healer: dual spec first. You quest faster in your DPS tree and keep your spot in groups.",
                    "**You play a pure DPS class**: the mount, without hesitation. A second DPS tree can wait.",
                    "**After that**, gold comes in faster: items sell for more and high level quests pay better.",
                ]),
                ("h2", "Which pair should your class pick?"),
                ("p", "Five classes really benefit from it, because they can fill another group role. For each one, here is the strongest DPS spec in our level 60 simulation, to keep next to your group role."),
                ("table", {"head": ["Class", "Group role", "Best DPS spec to pair", "Simulated DPS"], "rows": [
                    ["**Shaman**", "Healer", "{spec:shaman-enhancement|Enhancement}", "[up]1,171[/up] (6th of 20)"],
                    ["**Druid**", "Tank or healer", "{spec:druid-feral-combat|Feral Combat}", "[up]1,165[/up] (7th)"],
                    ["**Warrior**", "Tank", "{spec:warrior-fury|Fury}", "[up]1,149[/up] (9th)"],
                    ["**Paladin**", "Tank or healer", "{spec:paladin-retribution|Retribution}", "1,073 (15th)"],
                    ["**Priest**", "Healer", "{spec:priest-shadow|Shadow}", "1,025 (18th)"]]}),
                ("p", "The Druid is a special case. Cat and bear share the same Feral tree. To deal melee damage and tank, it needs dual spec less than the others. To **heal**, dual spec becomes very useful."),
                ("p", "Hunters, Rogues, Mages and Warlocks only have DPS roles. For them, a second tree is mostly a way to keep PvE and PvP apart."),
                ("h2", "The launch bugs are fixed"),
                ("p", "In the first days, buying dual spec could empty or reset your action bars at every logout. Blizzard fixed it on **November 13**. The same hotfix repaired {i:spell_nature_crystalball} Omen of Clarity, a Druid talent that stopped working after a swap."),
                ("h2", "What to do before level 40"),
                ("list", [
                    "**Set 50 gold aside** from level 30 on, or 150 if you also want the mount.",
                    "**Prepare both trees** in our calculator: you will only have to copy them.",
                    "**Keep the gear** of your second role instead of selling it. Healing talents without healing gear are not enough.",
                ]),
                ("h2", "Conclusion"),
                ("p", "At 50 gold paid once, dual spec is a good purchase for any class that tanks or heals. For the others, the mount comes first. Either way, prepare both trees beforehand: that part is free."),
                ("note", "Method: level, price and place read on Wowhead on November 11, 2026, after the release of the game. Fixes read in the official Blizzard list. DPS simulated with the WoWSims Forever engine, best known gear at level 60, 180 s fights against a boss: they help you choose for the endgame, not for level 40."),
            ],
            "faq": [
                ("At what level do you unlock dual spec in WoW Forever?", "At level 40, from your class trainer."),
                ("How much does dual spec cost in WoW Forever?", "50 gold, only once. With the mount, which comes at the same level, you need 150 gold."),
                ("Should you buy the mount or dual spec first?", "The mount if you level through quests or play a pure DPS class. Dual spec if you often tank or heal in dungeons."),
            ],
            "links": [
                ("Talent calculator", "wow-forever/talents/"),
                ("All classes", "wow-forever/classes/"),
                ("Dungeons by level", "wow-forever/dungeons/"),
                ("DPS ranking", "wow-forever/tier-list/"),
            ],
        },
    },
    {
        "slug": "pelle-fossoyeur-mousse-des-tombes-wow-forever",
        "format": "brief",
        "date": "2026-10-13",
        "updated": "2026-10-13",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/trade_herbalism.jpg",
        "sources": [
            ("Wowhead : New Item Makes Gravemoss Farming Easier in WoW: Forever (12 Oct. 2026)",
             "https://www.wowhead.com/news=383371/new-item-makes-gravemoss-farming-easier-in-wow-forever"),
        ],
        "fr": {
            "title": "WoW Forever : farmer la Mousse des tombes",
            "description": "Dans la bêta de WoW Forever, la Graverobber's Shovel permet de déterrer de la Mousse des tombes dans les cimetières.",
            "h1": "WoW Forever : la Graverobber's Shovel pour farmer la Mousse des tombes",
            "lede": "La bêta de **WoW Forever** ajoute des armes aux effets uniques, dont la **Graverobber's Shovel**. Un joueur l'a utilisée dans les cimetières de Raven Hill (Bois de la Pénombre) et du Monastère écarlate : en dépensant ses **20 charges**, il a fait apparaître plusieurs goules de niveau 30 qui donnent de l'expérience sans rien lâcher, et il a obtenu **9 Mousses des tombes**. C'est un seul essai rapporté par un joueur, donc le rendement moyen reste à confirmer. Cette herbe sert en alchimie, par exemple pour les potions de protection contre l'Ombre, utiles contre certains boss de raid.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Nouveau moyen de farmer** : creuser les tombes d'un cimetière plutôt que chercher l'herbe sur la carte.",
                    "**Attention** : chaque utilisation fait apparaître des goules de **niveau 30**, prévois de quoi les affronter.",
                    "**Alchimie** : la Mousse des tombes sert aux potions de protection contre l'Ombre, utiles en raid.",
                    "**Résultat à confirmer** : 9 herbes pour 20 charges, d'après un seul retour de joueur.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Guide de l'alchimie", "wow-forever/professions/alchemy/"),
                ("Toutes les professions", "wow-forever/professions/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Farming Grave Moss Faster",
            "description": "In the WoW Forever beta, the Graverobber's Shovel lets you dig up Grave Moss in graveyards. One player got 9 from 20 charges.",
            "h1": "WoW Forever: the Graverobber's Shovel for farming Grave Moss",
            "lede": "The **WoW Forever** beta adds weapons with unique effects, including the **Graverobber's Shovel**. One player used it in the Raven Hill Cemetery (Duskwood) and Scarlet Monastery graveyards: spending all **20 charges** spawned several level 30 ghouls that give experience but drop nothing, and yielded **9 Grave Moss**. That is a single run reported by one player, so the average yield is still to be confirmed. The herb is used in Alchemy, for example for Shadow Protection Potions, which help against some raid bosses.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**A new way to farm**: dig up graves in a cemetery instead of searching the map for the herb.",
                    "**Careful**: each use spawns **level 30** ghouls, so be ready to fight them.",
                    "**Alchemy**: Grave Moss goes into Shadow Protection Potions, useful in raids.",
                    "**To be confirmed**: 9 herbs for 20 charges, from one player report.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Alchemy guide", "wow-forever/professions/alchemy/"),
                ("All professions", "wow-forever/professions/"),
            ],
        },
    },
    {
        "slug": "test-de-charge-reporte-21-octobre-wow-forever",
        "format": "brief",
        "date": "2026-10-20",
        "updated": "2026-10-20",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_misc_groupneedmore.jpg",
        "sources": [
            ("Wowhead : Blizzard Moves WoW: Forever Stress Test to October 21 (16 Oct. 2026)",
             "https://www.wowhead.com/news=383474/blizzard-moves-wow-forever-stress-test-to-october-21"),
        ],
        "fr": {
            "title": "WoW Forever : test de charge reporté au 21 octobre",
            "description": "Le test de charge ouvert à tous de WoW Forever n'a pas lieu le 19 octobre mais le 21 octobre. Ce que ça change pour toi.",
            "h1": "WoW Forever : le test de charge est reporté au 21 octobre",
            "lede": "Blizzard corrige la date du **test de charge de WoW Forever** : il aura lieu le **21 octobre** et non le 19 octobre comme annoncé d'abord, soit deux jours plus tard. Le test reste ouvert à tous, sans clé de bêta, sans abonnement et sans invitation. Si tu avais prévu de te connecter le 19, il faut décaler ton créneau.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Nouvelle date** : le 21 octobre, pas le 19. Les anciennes annonces qui parlent du 19 octobre sont dépassées.",
                    "**Même principe** : ouvert à tous, aucun abonnement ni clé de bêta requis.",
                    "**Avant de te connecter** : installe la version de test depuis Battle.net et mets tes pilotes graphiques à jour.",
                    "Le **lancement mondial** reste annoncé pour le 4 novembre.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Test de charge : mode d'emploi", "wow-forever/actualites/test-de-charge-19-octobre-wow-forever/"),
                ("Date de sortie de WoW Forever", "wow-forever/sortie/"),
                ("Tout sur la bêta", "wow-forever/sortie/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Stress Test Moved to October 21",
            "description": "The open WoW Forever stress test is on October 21, not October 19. What the new date means for you.",
            "h1": "WoW Forever: the stress test is moved to October 21",
            "lede": "Blizzard has corrected the date of the **WoW Forever stress test**: it will take place on **October 21**, not on October 19 as first announced, so two days later. The test stays open to everyone, with no beta key, no subscription and no invitation. If you had planned to log in on the 19th, move your slot.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**New date**: October 21, not the 19th. Older posts that mention October 19 are out of date.",
                    "**Same idea**: open to all, no subscription or beta key needed.",
                    "**Before you log in**: install the test version from Battle.net and update your graphics drivers.",
                    "The **worldwide launch** is still announced for November 4.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Stress test: how to join", "wow-forever/actualites/test-de-charge-19-octobre-wow-forever/"),
                ("WoW Forever release date", "wow-forever/sortie/"),
                ("Everything about the beta", "wow-forever/sortie/"),
            ],
        },
    },
    {
        "slug": "riverglades-hyjal-apres-niveau-30-wow-forever",
        "format": "brief",
        "date": "2026-10-20",
        "updated": "2026-10-20",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_misc_map_01.jpg",
        "sources": [
            ("Wowhead : The Journey Past Level 30 in WoW: Forever - The Riverglades and Hyjal Zones (19 Oct. 2026)",
             "https://www.wowhead.com/news=383495/the-journey-past-level-30-in-wow-forever-the-riverglades-and-hyjal-zones"),
        ],
        "fr": {
            "title": "WoW Forever : Riverglades et Hyjal après le niveau 30",
            "description": "Blizzard présente les zones de leveling après le niveau 30 de WoW Forever : Riverglades, Mont Hyjal et le raid à 10 Barrow Deeps.",
            "h1": "WoW Forever : ce qui t'attend après le niveau 30 (Riverglades, Hyjal)",
            "lede": "La bêta de **WoW Forever** s'arrête au niveau 30, mais Blizzard dévoile dans une vidéo la suite du leveling jusqu'au 60 avec deux nouvelles zones. **Riverglades** reprend des factions du passé de Warcraft : l'Alliance y croise la Brotherhood of the Horse, des chevaliers de Hurlevent, et la Horde les ogres Boulderrock, anciens du Marteau du Crépuscule, avec une arène de combat au cœur de leur territoire. **Mont Hyjal** conclut le leveling, avec une route rouverte pour la première fois depuis la Troisième Guerre et un raid à **10 joueurs, Barrow Deeps**.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Deux zones à prévoir** pour la fin du leveling : Riverglades, puis **Hyjal** comme point d'orgue.",
                    "**Hyjal** met Horde et Alliance au même endroit, aux côtés des Druides du Talon et du Cercle cénarien : les tensions remontent.",
                    "**Nouveau raid à 10** : Barrow Deeps, une prison dans Hyjal, à ajouter à ton suivi de progression.",
                    "Rien de tout cela n'est jouable dans la bêta actuelle, plafonnée au **niveau 30**.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Raids de WoW Forever", "wow-forever/raids/"),
                ("Donjons par niveau", "wow-forever/dungeons/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Riverglades and Hyjal Past Level 30",
            "description": "Blizzard previews the post-level-30 leveling zones of WoW Forever: Riverglades, Mount Hyjal and the 10-player raid Barrow Deeps.",
            "h1": "WoW Forever: what waits for you past level 30 (Riverglades, Hyjal)",
            "lede": "The **WoW Forever** beta stops at level 30, but Blizzard has shown in a video what comes next on the way to 60, with two new zones. **Riverglades** builds on factions from Warcraft's past: the Alliance meets the Brotherhood of the Horse, knights from Stormwind, while the Horde meets the Boulderrock ogres, former Twilight Hammer members, with a fighting ring deep in their territory. **Mount Hyjal** closes the leveling journey, with a road reopened for the first time since the Third War and a **10-player raid, Barrow Deeps**.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Two zones to plan for** at the end of leveling: Riverglades, then **Hyjal** as the finale.",
                    "**Hyjal** puts Horde and Alliance side by side, with the Druids of the Talon and the Cenarion Circle: tensions are rising again.",
                    "**New 10-player raid**: Barrow Deeps, a prison in Hyjal, to add to your progression plans.",
                    "None of this is playable in the current beta, which is capped at **level 30**.",
                ]),
            ],
            "faq": [],
            "links": [
                ("WoW Forever raids", "wow-forever/raids/"),
                ("Dungeons by level", "wow-forever/dungeons/"),
            ],
        },
    },
    {
        "slug": "groupes-premade-champs-de-bataille-wow-forever",
        "date": "2026-10-20",
        "updated": "2026-12-31",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_bannerpvp_01.jpg",
        "sources": [
            ("Wowhead : Premade Groups Will Only Match Against Other Premades (18 oct. 2026)", "https://www.wowhead.com/news=383436/premade-groups-will-only-match-against-other-premades-in-wow-forever-battlegrounds"),
            ("Blizzard (support, forum européen) : files d'attente des champs de bataille, nov. et déc. 2026", "https://eu.forums.blizzard.com/en/wow/t/bugged-bg-queues-on-wow-forever/644089"),
            ("Blizzard : WoW: Forever Hotfixes (forum officiel)", "https://us.forums.blizzard.com/en/wow/t/2403040"),
            ("Forum officiel européen : discussion de joueurs sur les premades (29 déc. 2026)", "https://eu.forums.blizzard.com/en/wow/t/solo-players-vs-full-pvp-gear-premades-is-there-any-matchmaking-at-all/654472"),
        ],
        "fr": {
            "title": "WoW Forever : solo contre premade en BG, où en est-on ?",
            "description": "Blizzard avait promis que les joueurs solo ne croiseraient pas de premade en champ de bataille. Deux mois après la sortie, ce qui est confirmé ou non.",
            "h1": "Joueurs solo contre premades : la promesse de WoW Forever tient-elle ?",
            "lede": "Avant la sortie de **WoW Forever**, Blizzard l'avait dit clairement : un joueur inscrit **seul** en champ de bataille n'affronterait pas de groupe **premade**. Fin décembre, des joueurs affirment encore en croiser. Nous avons relu les messages officiels : les files d'attente ont reçu deux correctifs, mais [eq]rien ne confirme que la règle des premades est active[/eq].",
            "summary": [
                "**La promesse** : les premades contre les premades, les joueurs solo entre eux.",
                "**Les files solo** ont reçu un correctif le 16 décembre, mais des joueurs signalent encore plus de 45 minutes d'attente.",
                "**La règle des premades** : aucun message officiel depuis la sortie dans les sources que nous avons lues.",
                "{up} **Goulet des Chanteguerres** : un drapeau capturé rapporte 180 points d'honneur au lieu de 80.",
            ],
            "body": [
                ("h2", "Premade, solo : de quoi parle-t-on ?"),
                ("p", "Un **premade** est une équipe formée avant l'inscription. Les joueurs se connaissent, se parlent et ont souvent un bon équipement. En face, dix inconnus inscrits seuls partent avec un gros handicap."),
                ("p", "Le problème existe depuis WoW Classic. Il décourage surtout les nouveaux : sans victoire, peu d'honneur, et sans honneur, pas d'équipement pour gagner."),
                ("h2", "Ce que Blizzard avait promis"),
                ("p", "En octobre, dans le podcast officiel, l'équipe de WoW Forever a présenté une règle simple : [up]les premades n'affrontent que des premades[/up]. Les petits groupes d'amis devaient garder leur place, sans doute à **2 ou 3 joueurs**, mais ce nombre n'était pas arrêté."),
                ("p", "Un doute restait. Dans la Saison de la découverte, une règle proche s'assouplissait après une longue attente. Personne n'a dit si WoW Forever ferait pareil."),
                ("h2", "Ce qui s'est passé depuis la sortie"),
                ("table", {"head": ["Date", "Ce que dit Blizzard"], "rows": [
                    ["**24 novembre**", "Un serveur européen plaçait des joueurs dans la mauvaise région. Correctif posé, actif après redémarrage."],
                    ["**25 novembre**", "La Vallée d'Alterac récompense davantage les objectifs, et moins la mort du général."],
                    ["**10 décembre**", "Les ingénieurs pensent avoir trouvé la cause des longues attentes en solo. Le Goulet des Chanteguerres donne plus d'honneur."],
                    ["**16 décembre**", "[up]Un correctif doit réduire fortement l'attente des joueurs solo.[/up]"],
                    ["**21 décembre**", "Pas de nouvelle information. Le support demande aux joueurs encore touchés de se signaler."]]}),
                ("p", "**Le correctif du 16 décembre n'a pas tout réglé.** Entre le 21 et le 31 décembre, des joueurs européens, surtout de la Horde, signalent encore de 45 minutes à 2 heures d'attente pour le Bassin d'Arathi et les îles de Sombrelance. Le Goulet des Chanteguerres va en général plus vite."),
                ("p", "Sur les files, les messages officiels parlent du **temps d'attente**. Aucun ne parle de la séparation entre solo et premades. Le support précise aussi qu'un déséquilibre entre factions est un autre sujet, qu'il ne traite pas."),
                ("h2", "Alors, la règle est-elle active ?"),
                ("p", "**Nous ne pouvons pas le confirmer.** Le 29 décembre, un joueur solo de l'Alliance racontait sur le forum officiel une victoire pour dix défaites, et demandait si la séparation était vraiment en place. Au moment où nous écrivons, il n'a pas reçu de réponse officielle."),
                ("p", "D'autres joueurs accusent des équipes de synchroniser leurs inscriptions, chacun de son côté, pour paraître solo. C'est possible, mais ce sont des témoignages : nous n'avons pas pu le vérifier."),
                ("p", "Il faut donc séparer deux choses : l'attente trop longue est un problème reconnu par Blizzard, avec un correctif encore incomplet selon les joueurs ; tomber sur un premade reste une question sans réponse."),
                ("h2", "Ce que tu peux faire maintenant"),
                ("list", [
                    "**Inscris-toi à deux ou trois** : un soigneur et un DPS qui se suivent changent déjà une partie.",
                    "**Vise le Goulet des Chanteguerres** : chaque drapeau capturé rapporte 180 points d'honneur, contre 80 avant.",
                    "**En Alterac, joue les objectifs** : tours, cimetières et mines donnent plus de réputation qu'avant.",
                    "**File bloquée ?** Note ton personnage, ta faction, l'heure et le champ de bataille : c'est ce que le support demande.",
                ]),
                ("h2", "Conclusion"),
                ("p", "La promesse d'octobre était bonne. Mais l'attente reste longue pour une partie des joueurs, et il manque l'essentiel : un message clair de Blizzard sur la séparation des premades. Nous mettrons cette page à jour dès qu'il existe."),
                ("note", "Méthode : lecture des messages officiels de Blizzard (liste des correctifs jusqu'au 18 décembre et fil du support européen jusqu'au 31 décembre 2026) et de trois discussions de joueurs. Nous n'avons pas mesuré la composition des équipes : aucune donnée publique ne le permet. Les témoignages de joueurs sont signalés comme tels."),
            ],
            "faq": [
                ("Peut-on tomber contre un premade en solo dans WoW Forever ?", "Blizzard avait annoncé que non. Des joueurs disent encore en croiser fin décembre, et aucun message officiel ne confirme que la règle est active."),
                ("À combien peut-on s'inscrire sans être un premade ?", "Blizzard avait évoqué 2 ou 3 joueurs en octobre, sans arrêter le nombre. Il n'a pas été confirmé depuis."),
                ("Pourquoi l'attente est-elle si longue en champ de bataille ?", "Un défaut ralentissait les joueurs solo. Un correctif a été posé le 16 décembre 2026, mais des joueurs signalent encore de longues attentes. Le déséquilibre entre factions peut aussi allonger l'attente."),
            ],
            "links": [
                ("Honneur et rangs JcJ", "wow-forever/actualites/progression-pvp-honneur-rangs-wow-forever/"),
                ("Honneur en Alterac et ailleurs", "wow-forever/actualites/honneur-vallee-alterac-reduit-wow-forever/"),
                ("Bataille des îles de Sombrelance", "wow-forever/actualites/champ-de-bataille-iles-darkspear-wow-forever/"),
            ],
        },
        "en": {
            "title": "WoW Forever Battlegrounds: Solo Players vs Premades",
            "description": "Blizzard promised that solo players would not face premades in WoW Forever battlegrounds. Two months after release, here is what is confirmed.",
            "h1": "Solo players vs premades: is WoW Forever keeping its promise?",
            "lede": "Before the release of **WoW Forever**, Blizzard was clear: a player who queues **solo** for a battleground would not face a **premade** group. In late December, players say they still do. We went back through the official messages: the queues received two hotfixes, but [eq]nothing confirms that the premade rule is active[/eq].",
            "summary": [
                "**The promise**: premades against premades, solo players among themselves.",
                "**Solo queues** received a hotfix on December 16, but players still report waits of more than 45 minutes.",
                "**The premade rule**: no official message since release in the sources we read.",
                "{up} **Warsong Gulch**: a flag capture gives 180 honor instead of 80.",
            ],
            "body": [
                ("h2", "Premade or solo: what are we talking about?"),
                ("p", "A **premade** is a team formed before queueing. Its players know each other, talk to each other and often have good gear. Ten strangers who queued alone start with a big handicap."),
                ("p", "The problem dates back to WoW Classic. It mostly discourages new players: no wins means little honor, and no honor means no gear to win with."),
                ("h2", "What Blizzard promised"),
                ("p", "In October, on the official podcast, the WoW Forever team described a simple rule: [up]premades only face premades[/up]. Small groups of friends would keep their place, probably at **2 or 3 players**, but that number was not final."),
                ("p", "One doubt remained. In Season of Discovery, a similar rule was relaxed after a long wait. Nobody said whether WoW Forever would do the same."),
                ("h2", "What has happened since release"),
                ("table", {"head": ["Date", "What Blizzard says"], "rows": [
                    ["**November 24**", "One European server placed players in the wrong region. Hotfix deployed, active after a restart."],
                    ["**November 25**", "Alterac Valley rewards objectives more, and killing the general less."],
                    ["**December 10**", "Engineers think they found the cause of the long solo queues. Warsong Gulch gives more honor."],
                    ["**December 16**", "[up]A hotfix should greatly reduce the wait of solo players.[/up]"],
                    ["**December 21**", "Nothing new. Support asks players who are still affected to report it."]]}),
                ("p", "**The December 16 hotfix did not solve everything.** Between December 21 and 31, European players, mostly Horde, still report waits of 45 minutes to 2 hours for Arathi Basin and the Darkspear Islands. Warsong Gulch is usually faster."),
                ("p", "On queues, the official messages are about **waiting time**. None of them mentions the separation between solo players and premades. Support also says that faction imbalance is a different matter, one it does not handle."),
                ("h2", "So is the rule active?"),
                ("p", "**We cannot confirm it.** On December 29, a solo Alliance player described one win and ten losses on the official forum, and asked whether the separation was really turned on. At the time of writing, there is no official answer."),
                ("p", "Other players accuse teams of syncing their queues, each one signing up alone, to look like solo players. It is possible, but these are player reports: we could not verify them."),
                ("p", "So keep two things apart: long waits are an issue Blizzard acknowledges, with a hotfix that players say is still incomplete, while running into a premade is a question without an answer."),
                ("h2", "What you can do now"),
                ("list", [
                    "**Queue with one or two friends**: a healer and a DPS who stick together already change a game.",
                    "**Aim for Warsong Gulch**: each flag capture gives 180 honor, up from 80.",
                    "**In Alterac, play the objectives**: towers, graveyards and mines give more reputation than before.",
                    "**Stuck queue?** Write down your character, your faction, the time and the battleground: that is what support asks for.",
                ]),
                ("h2", "Conclusion"),
                ("p", "The October promise was a good one. But waits are still long for some players, and the key piece is missing: a clear message from Blizzard about premade separation. We will update this page as soon as there is one."),
                ("note", "Method: we read the official Blizzard messages (hotfix list up to December 18 and the European support thread up to December 31, 2026) and three player discussions. We did not measure team composition: no public data allows it. Player reports are labelled as such."),
            ],
            "faq": [
                ("Can a solo player face a premade in WoW Forever?", "Blizzard said no before release. Some players say they still do in late December, and no official message confirms that the rule is active."),
                ("How many players can queue without being a premade?", "Blizzard mentioned 2 or 3 players in October, without settling on a number. It has not been confirmed since."),
                ("Why are battleground queues so long?", "A bug slowed down solo players. A hotfix was deployed on December 16, 2026, but players still report long waits. Faction imbalance can also make the wait longer."),
            ],
            "links": [
                ("Honor and PvP ranks", "wow-forever/actualites/progression-pvp-honneur-rangs-wow-forever/"),
                ("Honor in Alterac and elsewhere", "wow-forever/actualites/honneur-vallee-alterac-reduit-wow-forever/"),
                ("Battle for the Darkspear Islands", "wow-forever/actualites/champ-de-bataille-iles-darkspear-wow-forever/"),
            ],
        },
    },
    {
        "slug": "molten-core-nouvelles-mecaniques-wow-forever",
        "format": "brief",
        "date": "2026-10-23",
        "updated": "2026-10-23",
        "draft": False,
        "tag": "dev",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_hammer_unique_sulfuras.jpg",
        "sources": [
            ("Wowhead : Blizzard Confirms Molten Core Will Have New Mechanics in WoW: Forever (22 Oct. 2026)",
             "https://www.wowhead.com/news=383543/blizzard-confirms-molten-core-will-have-new-mechanics-in-wow-forever"),
        ],
        "fr": {
            "title": "WoW Forever : Molten Core aura de nouvelles mécaniques",
            "description": "WoW Forever : Blizzard confirme que Molten Core ne sera pas une copie de Classic, avec de nouvelles mécaniques. Ce qu'on sait et ce qu'on ignore.",
            "h1": "WoW Forever : Molten Core aura de nouvelles mécaniques",
            "lede": "Dans le dernier podcast de **WoW Forever**, le game designer Josh Greenfield a confirmé que **Molten Core** ne sera pas une simple reprise du raid de 2004 ou de Classic. Blizzard veut éviter le contraste entre les nouveaux raids de Hyjal et un Molten Core que tout le monde connaît déjà par cœur. Il a cité Golemagg comme exemple : on ne le tankera plus simplement en restant immobile. Les mécaniques exactes ne sont pas encore connues.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Molten Core** : prévois de redécouvrir les combats au lieu de rejouer des stratégies apprises par cœur.",
                    "**Golemagg** : cité en exemple, son combat devrait demander plus qu'un simple tank and spank.",
                    "**À savoir** : Blizzard parle de raid « revampé » ou « réimaginé », sans détail pour l'instant.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Molten Core", "wow-forever/raids/molten-core/"),
                ("Tous les raids de WoW Forever", "wow-forever/raids/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Molten Core Gets New Mechanics",
            "description": "WoW Forever: Blizzard confirms Molten Core will not be a Classic copy and will have new mechanics. What we know and what is still unknown.",
            "h1": "WoW Forever: Molten Core will have new mechanics",
            "lede": "On the latest **WoW Forever** podcast, game designer Josh Greenfield confirmed that **Molten Core** will not be a simple rerun of the 2004 or Classic raid. Blizzard wants to avoid the gap between the new Hyjal raids and a Molten Core everyone already knows by heart. He named Golemagg as an example: you will no longer just stand still and tank him. The exact mechanics are not known yet.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Molten Core**: expect to rediscover the fights instead of replaying memorized strategies.",
                    "**Golemagg**: named as an example, his fight should ask for more than plain tank and spank.",
                    "**Good to know**: Blizzard talks of a \"revamped\" or \"reimagined\" raid, with no detail so far.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Molten Core", "wow-forever/raids/molten-core/"),
                ("All WoW Forever raids", "wow-forever/raids/"),
            ],
        },
    },
    {
        "slug": "ruleset-rp-pvp-lancement-4-novembre-wow-forever",
        "format": "brief",
        "date": "2026-10-23",
        "updated": "2026-10-23",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_misc_book_09.jpg",
        "sources": [
            ("Wowhead : RP-PvP Ruleset Coming to WoW: Forever (22 Oct. 2026)",
             "https://www.wowhead.com/news=383537/rp-pvp-ruleset-coming-to-wow-forever"),
        ],
        "fr": {
            "title": "WoW Forever : un ruleset RP-PvP au lancement du 4 nov.",
            "description": "WoW Forever : Blizzard ajoute finalement un ruleset Roleplay-PvP pour le lancement du 4 novembre, avec réservation des noms dès le 27 octobre.",
            "h1": "WoW Forever : le ruleset Roleplay-PvP sera disponible au lancement",
            "lede": "Blizzard avait exprimé des réserves sur un ruleset **Roleplay-PvP** dans **WoW Forever**, puis a changé d'avis après avoir étudié ce que cela demandait. Le ruleset sera bien présent **au lancement, le 4 novembre**. L'équipe travaille à ce qu'on puisse le choisir et y réserver ses noms dès l'ouverture de la période de réservation, le **mardi 27 octobre**.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Lancement** : le ruleset Roleplay-PvP sera là dès le **4 novembre**, comme les autres.",
                    "**Noms** : tu pourras viser ce ruleset pendant la réservation qui débute le **27 octobre**.",
                    "**À confirmer** : Blizzard dit « travailler dur » pour que le choix soit possible dès l'ouverture.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Date et heure de sortie", "wow-forever/sortie/"),
                ("FAQ WoW Forever", "wow-forever/faq/"),
            ],
        },
        "en": {
            "title": "WoW Forever: RP-PvP Ruleset at the Nov. 4 Launch",
            "description": "WoW Forever: Blizzard is adding a Roleplay-PvP ruleset for the November 4 launch, with name reservation starting October 27.",
            "h1": "WoW Forever: the Roleplay-PvP ruleset will be available at launch",
            "lede": "Blizzard had voiced concerns about a **Roleplay-PvP** ruleset in **WoW Forever**, then changed course after studying what it would take. The ruleset will be there **at launch, on November 4**. The team is working so you can pick it and reserve names on it when the reservation period opens on **Tuesday, October 27**.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Launch**: the Roleplay-PvP ruleset will be live on **November 4**, like the others.",
                    "**Names**: you should be able to target this ruleset during the reservation starting **October 27**.",
                    "**To confirm**: Blizzard says it is \"working hard\" to make the choice available from the start.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Release date and time", "wow-forever/sortie/"),
                ("WoW Forever FAQ", "wow-forever/faq/"),
            ],
        },
    },
    {
        "slug": "reservation-noms-personnages-27-octobre-wow-forever",
        "format": "brief",
        "date": "2026-10-23",
        "updated": "2026-10-23",
        "draft": False,
        "tag": "release",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_misc_note_01.jpg",
        "sources": [
            ("Wowhead : How to Reserve Your World of Warcraft: Forever Character Name on October 27th (20 Oct. 2026)",
             "https://www.wowhead.com/news=383515/how-to-reserve-your-world-of-warcraft-forever-character-name-on-october-27th"),
        ],
        "fr": {
            "title": "WoW Forever : réserver ton nom le 27 octobre, mode d'emploi",
            "description": "WoW Forever : réservation anticipée des noms du 27 octobre au 3 novembre, horaires par région, 3 personnages maximum et conditions d'accès.",
            "h1": "WoW Forever : comment réserver le nom de ton personnage le 27 octobre",
            "lede": "La **réservation anticipée des noms** de **WoW Forever** se déroule du **27 octobre au 3 novembre**. Elle ouvre le 27 octobre à **18h00 (heure de Paris)** en Europe, et à 13h00 PDT en Amérique du Nord. Chaque joueur éligible peut réserver jusqu'à **trois personnages au total**, tous rulesets confondus. Les noms sont attribués au premier arrivé, sans garantie d'obtenir celui que tu veux.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Horaire Europe** : ouverture le **27 octobre à 18h00 (CET)**, fin le 3 novembre.",
                    "**Limite** : **3 personnages** en tout. Deux sur un ruleset PvP, et il n'en reste qu'un pour les autres.",
                    "**Accès** : réservé aux comptes ayant précommandé l'édition numérique, la Collector ou l'un des packs Skyborne.",
                    "**Préparation** : installe WoW: Forever depuis l'appli Battle.net avant l'ouverture.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Date et heure de sortie", "wow-forever/sortie/"),
                ("Éditions de WoW Forever", "wow-forever/editions/"),
                ("FAQ WoW Forever", "wow-forever/faq/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Reserve Your Name on October 27 (Guide)",
            "description": "WoW Forever: early name reservation runs October 27 to November 3, with start times by region, a 3-character cap and who can take part.",
            "h1": "WoW Forever: how to reserve your character name on October 27",
            "lede": "**Early name reservation** for **WoW Forever** runs from **October 27 to November 3**. It opens on October 27 at **18:00 CET** in Europe and 13:00 PDT in North America. Each eligible player can reserve up to **three characters in total**, across all rulesets. Names are first come, first served, with no guarantee of getting the one you want.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Europe start time**: opens **October 27 at 18:00 CET**, ends November 3.",
                    "**Limit**: **3 characters** in total. Two on a PvP ruleset leaves only one for the others.",
                    "**Access**: for accounts that pre-purchased the Digital Upgrade, the Collector's Edition or a Skyborne pack.",
                    "**Preparation**: install WoW: Forever from the Battle.net app before it opens.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Release date and time", "wow-forever/sortie/"),
                ("WoW Forever editions", "wow-forever/editions/"),
                ("WoW Forever FAQ", "wow-forever/faq/"),
            ],
        },
    },
    {
        "slug": "paladin-sans-armure-mailles-puissance-sorts-wow-forever",
        "format": "brief",
        "date": "2026-10-23",
        "updated": "2026-10-23",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": "paladin",
        "image": "assets/img/spec/paladin-protection.png",
        "sources": [
            ("Wowhead : No Mail Spell Power Dungeon and Quest Armor in WoW: Forever Early Levels (22 Oct. 2026)",
             "https://www.wowhead.com/news=383520/no-mail-spell-power-dungeon-and-quest-armor-in-wow-forever-early-levels"),
        ],
        "fr": {
            "title": "Paladin WoW Forever : pas de mailles à puissance des sorts",
            "description": "WoW Forever, niveaux 1-30 : la bêta ne montre aucune maille à puissance des sorts en donjon ou quête. Seul le Paladin est touché, à vérifier.",
            "h1": "Paladin dans WoW Forever : pas de mailles à puissance des sorts avant le niveau 30",
            "lede": "D'après la base de données de Wowhead sur la bêta de **WoW Forever**, aucune pièce de **maille à puissance des sorts** n'apparaît dans les donjons ni les quêtes entre les niveaux 1 et 30. Seuls des objets verts aléatoires avec un suffixe comme « of Magic » tombent, et deux récompenses de quête, orientées soins. Cela ne touche que le **Paladin**. Ce n'est pas une preuve définitive : les joueurs n'ont simplement rien trouvé pour l'instant, et Blizzard peut encore corriger.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Paladin Sacré** : pour équiper de la maille de soins avant le niveau 30, il faudra surtout **fabriquer** ou passer par l'hôtel des ventes.",
                    "**Quêtes** : seuls les **Garrison Cuffs** et les **Silvered Gauntlets** sont aujourd'hui des mailles à effet de soins.",
                    "**Artisanat** : les patrons viennent de donjons ou des remises de Merchant's Favor.",
                    "**À surveiller** : Blizzard peut ajouter ces objets avant le lancement.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Guide Paladin Sacré", "wow-forever/guides/paladin/holy/"),
                ("Guide Paladin Protection", "wow-forever/guides/paladin/protection/"),
                ("Métiers de WoW Forever", "wow-forever/professions/"),
            ],
        },
        "en": {
            "title": "Paladin in WoW Forever: No Spell Power Mail Early On",
            "description": "WoW Forever levels 1-30: the beta shows no spell power mail from dungeons or quests. Only the Paladin is affected, and it may still change.",
            "h1": "Paladin in WoW Forever: no spell power mail before level 30",
            "lede": "According to Wowhead's database for the **WoW Forever** beta, no piece of **spell power mail** drops from dungeons or quests between levels 1 and 30. Only random green items with a suffix such as \"of Magic\" drop, plus two quest rewards aimed at healing. This affects only the **Paladin**. It is not definitive proof: players simply have not found any so far, and Blizzard may still fix it.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Holy Paladin**: to wear healing mail before level 30, you will mostly need to **craft** it or buy it on the auction house.",
                    "**Quests**: only the **Garrison Cuffs** and **Silvered Gauntlets** are healing-oriented mail today.",
                    "**Crafting**: patterns come from dungeons or Merchant's Favor turn-ins.",
                    "**Keep an eye on**: Blizzard may add these items before launch.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Holy Paladin guide", "wow-forever/guides/paladin/holy/"),
                ("Protection Paladin guide", "wow-forever/guides/paladin/protection/"),
                ("WoW Forever professions", "wow-forever/professions/"),
            ],
        },
    },
    {
        "slug": "feux-de-camp-metiers-bonus-wow-forever",
        "format": "brief",
        "date": "2026-10-23",
        "updated": "2026-10-23",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/spell_fire_fire.jpg",
        "sources": [
            ("Wowhead : Camping System Breakdown in World of Warcraft: Forever (21 Oct. 2026)",
             "https://www.wowhead.com/news=383522/camping-system-breakdown-in-world-of-warcraft-forever"),
        ],
        "fr": {
            "title": "WoW Forever : feux de camp et bonus de métiers expliqués",
            "description": "WoW Forever : le système de camping donne des bonus de stats selon les métiers autour d'un feu de camp. Fonctionnement, niveaux requis et exclusivités.",
            "h1": "WoW Forever : le système de camping et les bonus de chaque métier",
            "lede": "Blizzard a détaillé le **système de camping** de **WoW Forever**. Le feu de cuisine devient un **feu de camp de base** qui accepte jusqu'à **trois objets** posés par des joueurs proches, un par joueur. Chaque métier apporte un bonus, par exemple de la Force avec la Forge ou de l'Intelligence avec l'Herboristerie. Ces effets sont des variantes de buffs de classe et ne se cumulent pas avec eux. Il faut rester assis ou crafter au moins **1 minute** près du feu pour en profiter.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Niveau requis** : les premiers objets de camp arrivent au niveau **20** du métier, les suivants à partir de 140 via donjons et raids.",
                    "**Exclusivité** : le bonus remplace celui de la classe équivalente, par exemple l'Intelligence de l'Herboristerie et Arcane Intellect.",
                    "**Délai** : toutes les fonctions de camp partagent un **délai de 1 heure**.",
                    "**Cuisine** : les cuisiniers débloqueront des feux plus grands, de 5 à 10 objets.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Cuisine dans WoW Forever", "wow-forever/professions/cooking/"),
                ("Tous les métiers", "wow-forever/professions/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Campfires and Profession Buffs Explained",
            "description": "WoW Forever: the camping system gives stat buffs from professions around a campfire. How it works, required skill levels and exclusivity.",
            "h1": "WoW Forever: the camping system and each profession's buff",
            "lede": "Blizzard has detailed the **camping system** in **WoW Forever**. The cooking fire becomes a **Basic Campfire** that holds up to **three objects** placed by nearby players, one each. Each profession adds a buff, such as Strength from Blacksmithing or Intellect from Herbalism. These effects are variants of class buffs and do not stack with them. You need to sit or craft for at least **1 minute** near the fire to benefit.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Skill needed**: the first camp items arrive at profession skill **20**, later ones from 140 via dungeons and raids.",
                    "**Exclusivity**: the buff replaces the matching class buff, for example Herbalism's Intellect and Arcane Intellect.",
                    "**Cooldown**: all camp features share a **1-hour cooldown**.",
                    "**Cooking**: cooks will unlock bigger fires holding 5 to 10 objects.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Cooking in WoW Forever", "wow-forever/professions/cooking/"),
                ("All professions", "wow-forever/professions/"),
            ],
        },
    },
    {
        "slug": "limite-donjons-par-heure-5-wow-forever",
        "format": "brief",
        "date": "2026-11-23",
        "updated": "2026-11-23",
        "draft": False,
        "tag": "tuning",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_misc_pocketwatch_01.jpg",
        "sources": [
            ("Wowhead : Maximum Dungeons Per Hour Reduced in WoW: Forever Hotfix (21 Nov. 2026)",
             "https://www.wowhead.com/news=383950/maximum-dungeons-per-hour-reduced-in-wow-forever-hotfix-solo-gold-farming-nerf"),
        ],
        "fr": {
            "title": "WoW Forever : limite de 5 donjons par heure (hotfix)",
            "description": "WoW Forever : un hotfix ramène la limite de donjons de 10 à 5 par heure, comme en Classic Era. Ce que ça change pour le leveling et le farm d'or.",
            "h1": "WoW Forever : la limite passe à 5 donjons par heure",
            "lede": "Dans les hotfixes du 20 novembre, Blizzard a ramené la **limite de donjons par heure** de **WoW Forever** de **10 à 5**, comme dans Classic Era. On ignore si les 10 du lancement étaient voulus ou un effet du client moderne. Un donjon complet prend en général plus de 30 minutes : le leveling et la quête d'équipement ne sont pas touchés. Les farms rapides le sont, surtout ceux qui se bouclent en moins de 12 minutes.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Limite** : [nerf]5 donjons par heure[/nerf] au lieu de 10.",
                    "**Leveling et équipement** : aucun impact si tu fais des **clears complets**.",
                    "**Farm d'or** : au-delà de 5 runs par heure, il faut des runs d'**au moins 12 minutes** pour ne pas être bloqué.",
                    "**Contexte** : Wowhead y voit un frein aux farms solo qui détournent les trajets des monstres.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Tous les donjons de WoW Forever", "wow-forever/dungeons/"),
                ("FAQ WoW Forever", "wow-forever/faq/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Dungeon Limit Cut to 5 per Hour (Hotfix)",
            "description": "WoW Forever: a hotfix cuts the dungeon lockout from 10 to 5 per hour, matching Classic Era. What it means for leveling and gold farming.",
            "h1": "WoW Forever: the dungeon limit is now 5 per hour",
            "lede": "In the November 20 hotfixes, Blizzard cut the **hourly dungeon limit** in **WoW Forever** from **10 to 5**, matching Classic Era. It is unclear whether the launch value of 10 was intended or a side effect of the modern client. A full dungeon clear usually takes over 30 minutes, so leveling and gearing runs are not affected. Fast farms are, especially those finished in under 12 minutes.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Limit**: [nerf]5 dungeons per hour[/nerf] instead of 10.",
                    "**Leveling and gear**: no impact if you do **full clears**.",
                    "**Gold farming**: past 5 runs an hour, runs need to last **at least 12 minutes** to avoid the lockout.",
                    "**Context**: Wowhead sees it as a brake on solo farms that exploit mob pathing.",
                ]),
            ],
            "faq": [],
            "links": [
                ("All WoW Forever dungeons", "wow-forever/dungeons/"),
                ("WoW Forever FAQ", "wow-forever/faq/"),
            ],
        },
    },
    {
        "slug": "uldaman-obsidian-sentinel-butin-supprime-wow-forever",
        "format": "brief",
        "date": "2026-11-23",
        "updated": "2026-11-23",
        "draft": False,
        "tag": "tuning",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_axe_09.jpg",
        "sources": [
            ("Wowhead : Uldaman Boss No Longer Drops Loot (22 Nov. 2026)",
             "https://www.wowhead.com/news=383955/uldaman-boss-no-longer-drops-loot-nerf-targets-gold-farming-strategy"),
        ],
        "fr": {
            "title": "Uldaman WoW Forever : plus de butin sur Obsidian Sentinel",
            "description": "WoW Forever : Obsidian Sentinel (Uldaman) ne lâche plus d'objets bleus, et la Pendulum of Doom devient impossible à obtenir. Ce qu'on sait.",
            "h1": "Uldaman dans WoW Forever : Obsidian Sentinel ne lâche plus de butin bleu",
            "lede": "Un hotfix non documenté a retiré le butin d'**Obsidian Sentinel**, le boss accessible dès l'entrée arrière d'**Uldaman** dans **WoW Forever**. Il servait de farm d'or solo, rapide, autour de 1,77 pièce d'or par run selon Wowhead. Blizzard n'a rien publié sur ce changement, donc la raison reste une hypothèse. Un effet de bord est certain : la **Pendulum of Doom** n'est plus obtenable.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Butin** : le boss ne laisse plus d'objets bleus, seulement de l'argent et de la Solid Stone lors du test de Wowhead.",
                    "**Pendulum of Doom** : la hache, une arme de leveling niveau 39, exige l'**Axe of Lingering Dread**, qui ne tombe plus.",
                    "**Farm d'or** : ce run rapide n'est plus rentable.",
                    "**À surveiller** : un correctif ou une annonce de Blizzard peut encore changer la donne.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Donjon Uldaman", "wow-forever/dungeons/uldaman/"),
                ("Tous les donjons de WoW Forever", "wow-forever/dungeons/"),
            ],
        },
        "en": {
            "title": "Uldaman in WoW Forever: Obsidian Sentinel Loot Removed",
            "description": "WoW Forever: Obsidian Sentinel in Uldaman no longer drops blue items, so the Pendulum of Doom cannot be obtained. What we know so far.",
            "h1": "Uldaman in WoW Forever: Obsidian Sentinel no longer drops blue loot",
            "lede": "An undocumented hotfix removed the loot from **Obsidian Sentinel**, the boss near the back entrance of **Uldaman** in **WoW Forever**. It was a quick solo gold farm, about 1.77 gold per run according to Wowhead. Blizzard has not posted anything about the change, so the reason remains a guess. One side effect is certain: the **Pendulum of Doom** can no longer be obtained.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Loot**: the boss no longer drops blue items, only money and Solid Stone in Wowhead's test.",
                    "**Pendulum of Doom**: the level 39 leveling axe needs the **Axe of Lingering Dread**, which no longer drops.",
                    "**Gold farming**: this quick run is no longer profitable.",
                    "**Keep an eye on**: a fix or an announcement from Blizzard may still change this.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Uldaman dungeon", "wow-forever/dungeons/uldaman/"),
                ("All WoW Forever dungeons", "wow-forever/dungeons/"),
            ],
        },
    },
    # 2026-12-23: chili brief figures: before = ranking published before the nerf (git 5e15e511d20), after = recompute of 23 Dec (WoWSims patched, 6 specs)
    {
        "slug": "chili-souffle-de-dragon-huiles-nerf-wow-forever",
        "format": "brief",
        "date": "2026-12-23",
        "updated": "2026-12-23",
        "draft": False,
        "tag": "tuning",
        "kind": "nerf",
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_drink_17.jpg",
        "sources": [
            ("Wowhead : Nerfs to Dragonbreath Chili and Oil Consumables in WoW: Forever (22 déc. 2026)",
             "https://www.wowhead.com/news=384329/nerfs-to-dragonbreath-chili-and-oil-consumables-in-wow-forever"),
        ],
        "fr": {
            "title": "WoW Forever : nerf du Dragonbreath Chili et des huiles",
            "description": "WoW Forever : Dragonbreath Chili, Shadow Oil et Frost Oil ne profitent plus de la puissance des sorts. Chaman Amélioration et Paladin Vindicte visés.",
            "h1": "WoW Forever : le Dragonbreath Chili et les huiles d'arme perdent leur bonus de puissance des sorts",
            "lede": "Dans **WoW Forever**, les dégâts du **Dragonbreath Chili**, de la **Shadow Oil** et de la **Frost Oil** [nerf]n'augmentent plus avec la puissance des sorts[/nerf]. Repéré par Wowhead le 22 décembre 2026, le changement touche surtout les spécialisations qui frappent en mêlée tout en cumulant de la puissance des sorts : **Chaman Amélioration**, **Paladin Vindicte** et **Paladin Protection**. Ces effets se déclenchent toujours, mais avec leurs seuls dégâts de base. Plusieurs effets d'objets et de sets perdent le même bonus.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Coefficients retirés** : Dragonbreath Chili (1), Shadow Oil (0,56), Frost Oil (0,269) et Arcane Infused Gem (1) passent tous à [nerf]0[/nerf].",
                    "**Chaman Amélioration et Paladin Vindicte** : avant le nerf, le chili pesait 24,3 et 19,1 DPS dans nos simulations, soit environ 2 % de leurs dégâts. Après le nerf, il ne vaut plus que 4,2 et 1,2 DPS.",
                    "**Voleur, Druide Farouche** : le chili y valait moins de 10 DPS, la perte est faible. **Guerrier et Chasseur** : [eq]aucun changement[/eq], ils n'ont pas de puissance des sorts.",
                    "**Classement recalculé le 23 décembre** : Chaman Amélioration [nerf]1 202,7 → 1 170,6 DPS[/nerf] (4e → 6e), Paladin Vindicte [nerf]1 100,4 → 1 072,7 DPS[/nerf] (14e → 15e), Druide Farouche [nerf]−6,0 DPS[/nerf], Voleurs entre −3,5 et +0,5 DPS (dans la marge de la simulation).",
                ]),
            ],
            "faq": [],
            "links": [
                ("Meilleurs consommables Chaman", "wow-forever/consommables/shaman/"),
                ("Meilleurs consommables Paladin", "wow-forever/consommables/paladin/"),
                ("Tier list WoW Forever : meilleures classes", "wow-forever/tier-list/"),
                ("Toutes les tier lists WoW Forever", "wow-forever/tier-lists/"),
            ],
        },
        "en": {
            "title": "WoW Forever: Dragonbreath Chili and Weapon Oils Nerfed",
            "description": "WoW Forever: Dragonbreath Chili, Shadow Oil and Frost Oil no longer scale with spell power. Enhancement Shaman and Retribution Paladin hit most.",
            "h1": "WoW Forever: Dragonbreath Chili and weapon oils lose their spell power scaling",
            "lede": "In **WoW Forever**, damage from **Dragonbreath Chili**, **Shadow Oil** and **Frost Oil** [nerf]no longer increases with spell power[/nerf]. Spotted by Wowhead on December 22, 2026, the change mostly hits specs that swing a weapon while stacking spell power: **Enhancement Shaman**, **Retribution Paladin** and **Protection Paladin**. The effects still trigger, but only for their base damage. Several item and set effects lose the same scaling.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Coefficients removed**: Dragonbreath Chili (1), Shadow Oil (0.56), Frost Oil (0.269) and Arcane Infused Gem (1) all drop to [nerf]0[/nerf].",
                    "**Enhancement Shaman and Retribution Paladin**: before the nerf, the chili was worth 24.3 and 19.1 DPS in our simulations, about 2% of their damage. After the nerf it is worth only 4.2 and 1.2 DPS.",
                    "**Rogue, Feral Druid**: the chili was worth less than 10 DPS, so the loss is small. **Warrior and Hunter**: [eq]no change[/eq], they have no spell power.",
                    "**Ranking recomputed on December 23**: Enhancement Shaman [nerf]1,202.7 → 1,170.6 DPS[/nerf] (4th → 6th), Retribution Paladin [nerf]1,100.4 → 1,072.7 DPS[/nerf] (14th → 15th), Feral Druid [nerf]−6.0 DPS[/nerf], Rogues between −3.5 and +0.5 DPS (within the simulation margin).",
                ]),
            ],
            "faq": [],
            "links": [
                ("Best Shaman consumables", "wow-forever/consommables/shaman/"),
                ("Best Paladin consumables", "wow-forever/consommables/paladin/"),
                ("WoW Forever tier list: best classes", "wow-forever/tier-list/"),
                ("All WoW Forever tier lists", "wow-forever/tier-lists/"),
            ],
        },
    },
    {
        "slug": "arcanum-of-rapidity-hate-des-sorts-wow-forever",
        "date": "2026-12-23",
        "updated": "2026-12-27",
        "draft": False,
        "tag": "tuning",
        "kind": "up",
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_misc_gem_02.jpg",
        "sources": [
            ("Wowhead : Arcanum of Rapidity Enchant Buffed for Casters in WoW: Forever Hotfix (22 déc. 2026)", "https://www.wowhead.com/news=384328/arcanum-of-rapidity-enchant-buffed-for-casters-in-wow-forever-hotfix"),
            ("Wowhead : quête Libram of Rapidity", "https://www.wowhead.com/forever/quest=7483/libram-of-rapidity"),
            ("Wowhead : quête Libram of Focus", "https://www.wowhead.com/forever/quest=7484/libram-of-focus"),
            ("WoWSims Forever (moteur de simulation, licence MIT)", "https://github.com/wowsims/forever"),
        ],
        "fr": {
            "title": "Arcanum de rapidité ou focalisation ? WoW Forever, simulé",
            "description": "Rapidité donne 1 % de hâte des sorts depuis le hotfix de WoW Forever. On l’a comparé à Focalisation sur 9 spés : seules 3 ont intérêt à changer.",
            "h1": "Arcanum de rapidité : quels lanceurs de sorts doivent vraiment changer ?",
            "lede": "Depuis le hotfix du 22 décembre, {item:18329|inv_misc_gem_02|Arcanum de rapidité} (Arcanum of Rapidity) donne enfin **1 % de hâte aux sorts** dans **WoW Forever**. Faut-il pour autant remplacer {item:18330|inv_misc_gem_02|Arcanum de focalisation} (Arcanum of Focus) ? Nous avons simulé les 9 spécialisations DPS à sorts : [up]trois gagnent à changer[/up], une ne voit pas la différence, et [nerf]cinq y perdent[/nerf].",
            "summary": [
                "{spec:druid-balance}{spec:shaman-elemental} **Druide Équilibre et Chaman Élémentaire** : Rapidité sur la tête et les jambes, [up]+3 à +4 DPS[/up].",
                "{spec:mage-frost} **Mage Givre** : une Rapidité et une Focalisation, [up]+4 DPS[/up]. Avec deux Rapidité, il perd.",
                "{spec:mage-fire}{spec:warlock-affliction}{spec:warlock-destruction}{spec:warlock-demonology}{spec:priest-shadow} **Feu, Démonistes et Ombre** : garde Focalisation, tu perdrais [nerf]4 à 10 DPS[/nerf].",
                "{spec:mage-arcane} **Mage Arcanes** : égalité, garde ce que tu as.",
            ],
            "body": [
                ("h2", "Contexte : un enchantement que les lanceurs ignoraient"),
                ("p", "Les arcanums sont des enchantements réservés à deux emplacements : **la tête et les jambes**. On n’en pose qu’un par pièce, donc chaque choix en élimine un autre."),
                ("p", "Tu les obtiens au niveau 60 en rapportant un libram et quelques composants au {npc:14368||gardien du savoir Lydros}, à **Hache-tripes** (Dire Maul). Pour un lanceur de sorts, la question ne se posait pas : tout le monde prenait la puissance des sorts."),
                ("table", {
                    "head": [
                        "Arcanum",
                        "Bonus par pièce",
                        "Ce qu’il faut rapporter",
                    ],
                    "rows": [
                        [
                            "{item:18329|inv_misc_gem_02|Arcanum de rapidité}",
                            "1 % de hâte",
                            "{item:18332|inv_misc_book_02|Libram de rapidité}, 1 × {item:18335|inv_misc_gem_02|Diamant noir parfait}, 2 × {item:14344|inv_enchant_shardbrilliantlarge|Grand éclat brillant}, 2 × {item:12938|inv_potion_33|Sang des héros}",
                        ],
                        [
                            "{item:18330|inv_misc_gem_02|Arcanum de focalisation}",
                            "8 dégâts et soins des sorts",
                            "{item:18333|inv_misc_book_04|Libram de focalisation}, 1 × {item:18335|inv_misc_gem_02|Diamant noir parfait}, 4 × {item:14344|inv_enchant_shardbrilliantlarge|Grand éclat brillant}, 2 × {item:12753|inv_misc_shadowegg|Peau des ombres}",
                        ],
                    ],
                }),
                ("h2", "Ce que le hotfix du 22 décembre a changé"),
                ("p", "L’infobulle promettait « 1 % de hâte », mais l’effet n’accélérait que les attaques en mêlée et à distance. Un Mage qui l’équipait ne gagnait **rien du tout**. Blizzard a ajouté la partie manquante, et le texte affiché sur la pièce enchantée est passé de « vitesse d’attaque » à « hâte »."),
                ("table", {
                    "head": [
                        "Effet de l’Arcanum de rapidité",
                        "Avant",
                        "Depuis le 22 décembre",
                    ],
                    "rows": [
                        [
                            "Vitesse d’attaque en mêlée",
                            "1 %",
                            "1 %",
                        ],
                        [
                            "Vitesse d’attaque à distance",
                            "1 %",
                            "1 %",
                        ],
                        [
                            "**Vitesse d’incantation des sorts**",
                            "[nerf]0 %[/nerf]",
                            "[up]1 %[/up]",
                        ],
                    ],
                }),
                ("p", "Wowhead y voyait peut-être le nouveau meilleur enchantement des lanceurs. C’est ce que nous avons voulu vérifier."),
                ("h2", "Rapidité contre Focalisation : le duel, spé par spé"),
                ("p", "Le graphique montre les **DPS gagnés par rapport à une tête et des jambes sans enchantement**. À chaque ligne, le même personnage porte deux fois Focalisation, puis deux fois Rapidité."),
                ("duel", {
                    "a": "{item:18330|inv_misc_gem_02|Arcanum de focalisation}",
                    "b": "{item:18329|inv_misc_gem_02|Arcanum de rapidité}",
                    "rows": [
                        ("druid-balance", "Druide Équilibre", "#ff7d0a", 13.4, 16.1, "[up]Rapidité sur les deux pièces[/up]"),
                        ("shaman-elemental", "Chaman Élémentaire", "#5b8cff", 10.8, 14.4, "[up]Rapidité sur les deux pièces[/up]"),
                        ("mage-frost", "Mage Givre", "#69ccf0", 11.8, 10.0, "[eq]Une de chaque : +15,4[/eq]"),
                        ("mage-arcane", "Mage Arcanes", "#69ccf0", 11.1, 11.0, "Égalité"),
                        ("warlock-demonology", "Démoniste Démonologie", "#9482c9", 13.5, 9.9, "Focalisation"),
                        ("warlock-affliction", "Démoniste Affliction", "#9482c9", 14.1, 4.2, "Focalisation, largement"),
                        ("warlock-destruction", "Démoniste Destruction", "#9482c9", 13.2, 3.6, "Focalisation, largement"),
                        ("mage-fire", "Mage Feu", "#69ccf0", 12.7, 2.6, "Focalisation, largement"),
                        ("priest-shadow", "Prêtre Ombre", "#ffffff", 9.2, -0.3, "Focalisation : Rapidité n’apporte rien"),
                    ],
                }),
                ("p", "Deux enseignements. D’abord, **Focalisation est régulière** : 9 à 14 DPS partout. Ensuite, **Rapidité est un pari** : de 16 DPS pour le Druide à zéro pour le Prêtre Ombre. Les écarts restent petits, moins de 1 % de tes dégâts dans tous les cas."),
                ("h2", "Pourquoi 1 % de hâte ne vaut pas la même chose pour tous"),
                ("p", "La hâte raccourcit le temps d’incantation. Elle rapporte donc à ceux qui enchaînent un gros sort sans pause, et presque rien aux autres. En comptant les sorts lancés dans nos combats de 3 minutes, la différence saute aux yeux :"),
                ("list", [
                    "{spec:shaman-elemental}**Chaman Élémentaire** : il passe de 69,3 à [up]70,8[/up] {spell:15208|spell_nature_lightning|Éclair} par combat. Un sort et demi de plus, et c’est son attaque principale.",
                    "{spec:druid-balance}**Druide Équilibre** : [up]un {spell:9876|spell_arcane_starfire|Feu stellaire} de plus[/up] par combat (de 48,4 à 49,4), soit son sort le plus puissant.",
                    "{spec:mage-fire}**Mage Feu** : le temps gagné part dans deux {spell:10207|spell_fire_soulburn|Brûlure} de plus, un petit sort. Le nombre d’{spell:11366|spell_fire_fireball02|Explosion pyrotechnique} ne bouge pas (15,3).",
                    "{spec:warlock-affliction}**Démoniste Affliction** : [nerf]aucun sort de plus[/nerf]. Environ neuf dixièmes de ses dégâts viennent de {spell:1316697|ability_deathknight_hemorrhagicfever|Calvaire}, {spell:11713|spell_shadow_curseofsargeras|Plaie d’agonie}, {spell:11672|spell_shadow_abominationexplosion|Corruption} et {spell:18265|spell_shadow_requiem|Siphon de vie}, qu’il relance au même rythme.",
                    "{spec:priest-shadow}**Prêtre Ombre** : 0,3 {spell:15407|spell_shadow_siphonmana|Fouet mental} de plus par combat. Autant dire rien.",
                ]),
                ("p", "À l’inverse, les 8 points de {item:18330|inv_misc_gem_02|Arcanum de focalisation} renforcent **chaque** sort et **chaque** battement de tes dégâts sur la durée. Voilà pourquoi les spés à effets sur la durée la gardent."),
                ("p", "Le **Mage Givre** est un cas à part : chaque Rapidité lui donne 0,6 {spell:10181|spell_frost_frostbolt02|Éclair de givre} de plus par combat. La première rembourse la puissance perdue, la deuxième non. Le mélange bat les deux options pures : [up]+15,4 DPS[/up], contre 11,8 et 10,0."),
                ("h2", "Quel arcanum pour ta spé ? Le tableau complet"),
                ("p", "Pour les spés physiques, le hotfix ne change rien : la vitesse d’attaque marchait déjà. Voici ce que portent nos builds les plus forts, sur la tête et les jambes."),
                ("table", {
                    "head": [
                        "Arcanum à prendre",
                        "Spécialisations",
                    ],
                    "rows": [
                        [
                            "{item:18329|inv_misc_gem_02|Arcanum de rapidité}",
                            "{spec:druid-balance|Équilibre} · {spec:shaman-elemental|Élémentaire} · {spec:shaman-enhancement|Amélioration} · {spec:rogue-combat|Combat} · {spec:warrior-fury|Fureur} · {spec:warrior-arms|Armes} · {spec:paladin-retribution|Vindicte} · {spec:hunter-beast-mastery|Maîtrise des bêtes}",
                        ],
                        [
                            "{item:18330|inv_misc_gem_02|Arcanum de focalisation}",
                            "{spec:mage-fire|Feu} · {spec:mage-arcane|Arcanes} · {spec:warlock-affliction|Affliction} · {spec:warlock-demonology|Démonologie} · {spec:warlock-destruction|Destruction} · {spec:priest-shadow|Ombre}",
                        ],
                        [
                            "Un de chaque",
                            "{spec:mage-frost|Givre}",
                        ],
                        [
                            "{item:11647|inv_misc_gem_03|Arcanum inférieur de voracité} (8 Agilité)",
                            "{spec:rogue-assassination|Assassinat} · {spec:rogue-subtlety|Finesse} · {spec:druid-feral-combat|Farouche} · {spec:hunter-marksmanship|Précision} · {spec:hunter-survival|Survie}",
                        ],
                    ],
                }),
                ("h2", "Faut-il payer pour changer ?"),
                ("list", [
                    "**Tu n’as encore rien sur la tête ou les jambes** : prends directement l’arcanum du tableau. C’est là que se trouve le vrai gain, 9 à 16 DPS pour les deux pièces.",
                    "**Tu as déjà {item:18330|inv_misc_gem_02|Arcanum de focalisation} et tu joues Équilibre, Élémentaire ou Givre** : le changement vaut 3 à 4 DPS. Garde-le pour une pièce que tu ne remplaceras pas bientôt, car l’enchantement part avec elle.",
                    "**Tu joues une autre spé à sorts** : ne dépense rien.",
                    "**Le coût** : Rapidité demande deux {item:14344|inv_enchant_shardbrilliantlarge|Grand éclat brillant} de moins que Focalisation. Attention aux 2 × {item:12938|inv_potion_33|Sang des héros} : ce composant est lié quand on le ramasse, tu dois donc le trouver toi-même. C’est aussi le cas de la {item:12753|inv_misc_shadowegg|Peau des ombres} pour Focalisation.",
                ]),
                ("h2", "Conclusion"),
                ("p", "Le hotfix répare un enchantement qui mentait aux lanceurs, et c’est une bonne nouvelle. Mais {item:18329|inv_misc_gem_02|Arcanum de rapidité} ne devient pas le choix par défaut : il récompense les spés qui incantent sans arrêt, **Équilibre** et **Élémentaire** en tête. Pour les autres, la puissance des sorts reste la valeur sûre."),
                ("note", "Méthode : moteur WoWSims Forever, builds de notre classement au niveau 60, 20 000 combats de 3 minutes par ligne contre un boss, avec les buffs de raid, le 27 décembre 2026. Sorts comptés sur 4 000 combats. En dessous de 1 DPS d’écart, nous parlons d’égalité. Seuls les deux enchantements changent : une recherche d’équipement autour de la hâte pourrait donner un peu plus aux trois spés gagnantes. Notre classement n’inclut pas encore ce gain. Les soigneurs ne sont pas simulés ici."),
            ],
            "faq": [
                ("L’Arcanum de rapidité marche-t-il pour les lanceurs de sorts ?", "Oui, depuis le hotfix du 22 décembre 2026 : il donne 1 % de hâte des sorts par pièce, en plus de la vitesse d’attaque."),
                ("Rapidité ou Focalisation pour un Mage Feu ?", "Focalisation. Elle rapporte 12,7 DPS sur la tête et les jambes dans nos simulations, contre 2,6 DPS pour Rapidité."),
                ("Peut-on cumuler Rapidité et Focalisation ?", "Pas sur la même pièce. Tu peux en mettre un sur la tête et l’autre sur les jambes : c’est le meilleur choix pour le Mage Givre."),
                ("Où obtenir l’Arcanum de rapidité ?", "Rapporte un Libram de rapidité, 1 Diamant noir parfait, 2 Grands éclats brillants et 2 Sang des héros au gardien du savoir Lydros, à Hache-tripes."),
            ],
            "links": [
                ("Simulateur DPS WoW Forever", "wow-forever/simulateur-dps/"),
                ("Guide Druide Équilibre", "wow-forever/guides/druid/balance/"),
                ("Guide Chaman Élémentaire", "wow-forever/guides/shaman/elemental/"),
                ("Guide Mage Givre", "wow-forever/guides/mage/frost/"),
                ("Hache-tripes (Dire Maul) : butin et boss", "wow-forever/dungeons/dire-maul/"),
                ("Tier list WoW Forever : meilleures classes", "wow-forever/tier-list/"),
            ],
        },
        "en": {
            "title": "Arcanum of Rapidity or Focus? WoW Forever, simulated",
            "description": "Arcanum of Rapidity now gives 1% spell haste in WoW Forever. We compared it with Focus on 9 caster specs: only 3 of them should switch.",
            "h1": "Arcanum of Rapidity: which casters should really switch?",
            "lede": "Since the December 22 hotfix, {item:18329|inv_misc_gem_02|Arcanum of Rapidity} finally gives **1% haste to spells** in **WoW Forever**. Does that mean dropping {item:18330|inv_misc_gem_02|Arcanum of Focus}? We simulated all 9 caster DPS specs: [up]three gain by switching[/up], one sees no difference, and [nerf]five lose damage[/nerf].",
            "summary": [
                "{spec:druid-balance}{spec:shaman-elemental} **Balance Druid and Elemental Shaman**: Rapidity on head and legs, [up]+3 to +4 DPS[/up].",
                "{spec:mage-frost} **Frost Mage**: one Rapidity and one Focus, [up]+4 DPS[/up]. Two Rapidity is a loss.",
                "{spec:mage-fire}{spec:warlock-affliction}{spec:warlock-destruction}{spec:warlock-demonology}{spec:priest-shadow} **Fire, Warlocks and Shadow**: keep Focus, you would lose [nerf]4 to 10 DPS[/nerf].",
                "{spec:mage-arcane} **Arcane Mage**: a tie, keep what you have.",
            ],
            "body": [
                ("h2", "Background: an enchant casters used to ignore"),
                ("p", "Arcanums are enchants for two slots only: **head and legs**. Each piece takes a single one, so every choice rules out another."),
                ("p", "You get them at level 60 by bringing a libram and a few reagents to {npc:14368||Lorekeeper Lydros} in **Dire Maul**. For casters there was nothing to think about: everyone took spell power."),
                ("table", {
                    "head": [
                        "Arcanum",
                        "Bonus per piece",
                        "What to bring",
                    ],
                    "rows": [
                        [
                            "{item:18329|inv_misc_gem_02|Arcanum of Rapidity}",
                            "1% haste",
                            "{item:18332|inv_misc_book_02|Libram of Rapidity}, 1 × {item:18335|inv_misc_gem_02|Pristine Black Diamond}, 2 × {item:14344|inv_enchant_shardbrilliantlarge|Large Brilliant Shard}, 2 × {item:12938|inv_potion_33|Blood of Heroes}",
                        ],
                        [
                            "{item:18330|inv_misc_gem_02|Arcanum of Focus}",
                            "8 spell damage and healing",
                            "{item:18333|inv_misc_book_04|Libram of Focus}, 1 × {item:18335|inv_misc_gem_02|Pristine Black Diamond}, 4 × {item:14344|inv_enchant_shardbrilliantlarge|Large Brilliant Shard}, 2 × {item:12753|inv_misc_shadowegg|Skin of Shadow}",
                        ],
                    ],
                }),
                ("h2", "What the December 22 hotfix changed"),
                ("p", "The tooltip promised \"1% haste\", yet the effect only sped up melee and ranged attacks. A Mage wearing it gained **nothing at all**. Blizzard added the missing part, and the text shown on the enchanted piece went from \"attack speed\" to \"haste\"."),
                ("table", {
                    "head": [
                        "Arcanum of Rapidity effect",
                        "Before",
                        "Since December 22",
                    ],
                    "rows": [
                        [
                            "Melee attack speed",
                            "1%",
                            "1%",
                        ],
                        [
                            "Ranged attack speed",
                            "1%",
                            "1%",
                        ],
                        [
                            "**Spell casting speed**",
                            "[nerf]0%[/nerf]",
                            "[up]1%[/up]",
                        ],
                    ],
                }),
                ("p", "Wowhead suggested it might now be the best caster enchant. That is what we set out to check."),
                ("h2", "Rapidity vs Focus: the duel, spec by spec"),
                ("p", "The chart shows the **DPS gained over a head and legs with no enchant**. On each row, the same character wears Focus twice, then Rapidity twice."),
                ("duel", {
                    "a": "{item:18330|inv_misc_gem_02|Arcanum of Focus}",
                    "b": "{item:18329|inv_misc_gem_02|Arcanum of Rapidity}",
                    "rows": [
                        ("druid-balance", "Balance Druid", "#ff7d0a", 13.4, 16.1, "[up]Rapidity on both pieces[/up]"),
                        ("shaman-elemental", "Elemental Shaman", "#5b8cff", 10.8, 14.4, "[up]Rapidity on both pieces[/up]"),
                        ("mage-frost", "Frost Mage", "#69ccf0", 11.8, 10.0, "[eq]One of each: +15.4[/eq]"),
                        ("mage-arcane", "Arcane Mage", "#69ccf0", 11.1, 11.0, "Tie"),
                        ("warlock-demonology", "Demonology Warlock", "#9482c9", 13.5, 9.9, "Focus"),
                        ("warlock-affliction", "Affliction Warlock", "#9482c9", 14.1, 4.2, "Focus, by far"),
                        ("warlock-destruction", "Destruction Warlock", "#9482c9", 13.2, 3.6, "Focus, by far"),
                        ("mage-fire", "Fire Mage", "#69ccf0", 12.7, 2.6, "Focus, by far"),
                        ("priest-shadow", "Shadow Priest", "#ffffff", 9.2, -0.3, "Focus: Rapidity adds nothing"),
                    ],
                }),
                ("p", "Two takeaways. First, **Focus is steady**: 9 to 14 DPS for everyone. Second, **Rapidity is a gamble**: from 16 DPS for the Druid down to zero for the Shadow Priest. The gaps stay small, under 1% of your damage in every case."),
                ("h2", "Why 1% haste is not worth the same to everyone"),
                ("p", "Haste shortens cast times. It pays off for specs that chain one big spell without a break, and does almost nothing for the rest. Counting the spells cast in our 3-minute fights makes it obvious:"),
                ("list", [
                    "{spec:shaman-elemental}**Elemental Shaman**: from 69.3 to [up]70.8[/up] {spell:15208|spell_nature_lightning|Lightning Bolt} per fight. One and a half extra casts of its main attack.",
                    "{spec:druid-balance}**Balance Druid**: [up]one more {spell:9876|spell_arcane_starfire|Starfire}[/up] per fight (48.4 to 49.4), its hardest-hitting spell.",
                    "{spec:mage-fire}**Fire Mage**: the time saved goes into two extra {spell:10207|spell_fire_soulburn|Scorch}, a small spell. The number of {spell:11366|spell_fire_fireball02|Pyroblast} casts does not move (15.3).",
                    "{spec:warlock-affliction}**Affliction Warlock**: [nerf]not a single extra cast[/nerf]. About nine tenths of its damage comes from {spell:1316697|ability_deathknight_hemorrhagicfever|Wrack}, {spell:11713|spell_shadow_curseofsargeras|Bane of Agony}, {spell:11672|spell_shadow_abominationexplosion|Corruption} and {spell:18265|spell_shadow_requiem|Siphon Life}, refreshed at the same pace.",
                    "{spec:priest-shadow}**Shadow Priest**: 0.3 more {spell:15407|spell_shadow_siphonmana|Mind Flay} per fight. Next to nothing.",
                ]),
                ("p", "The 8 points of {item:18330|inv_misc_gem_02|Arcanum of Focus}, on the other hand, strengthen **every** spell and **every** tick of your damage over time. That is why the damage-over-time specs keep it."),
                ("p", "The **Frost Mage** is a special case: each Rapidity adds 0.6 {spell:10181|spell_frost_frostbolt02|Frostbolt} per fight. The first one pays back the spell power you give up, the second does not. The mix beats both pure options: [up]+15.4 DPS[/up], against 11.8 and 10.0."),
                ("h2", "Which arcanum for your spec? The full table"),
                ("p", "For physical specs the hotfix changes nothing: attack speed already worked. Here is what our strongest builds wear on head and legs."),
                ("table", {
                    "head": [
                        "Arcanum to take",
                        "Specs",
                    ],
                    "rows": [
                        [
                            "{item:18329|inv_misc_gem_02|Arcanum of Rapidity}",
                            "{spec:druid-balance|Balance} · {spec:shaman-elemental|Elemental} · {spec:shaman-enhancement|Enhancement} · {spec:rogue-combat|Combat} · {spec:warrior-fury|Fury} · {spec:warrior-arms|Arms} · {spec:paladin-retribution|Retribution} · {spec:hunter-beast-mastery|Beast Mastery}",
                        ],
                        [
                            "{item:18330|inv_misc_gem_02|Arcanum of Focus}",
                            "{spec:mage-fire|Fire} · {spec:mage-arcane|Arcane} · {spec:warlock-affliction|Affliction} · {spec:warlock-demonology|Demonology} · {spec:warlock-destruction|Destruction} · {spec:priest-shadow|Shadow}",
                        ],
                        [
                            "One of each",
                            "{spec:mage-frost|Frost}",
                        ],
                        [
                            "{item:11647|inv_misc_gem_03|Lesser Arcane Amalgamation} (8 Agility)",
                            "{spec:rogue-assassination|Assassination} · {spec:rogue-subtlety|Subtlety} · {spec:druid-feral-combat|Feral} · {spec:hunter-marksmanship|Marksmanship} · {spec:hunter-survival|Survival}",
                        ],
                    ],
                }),
                ("h2", "Is it worth paying to switch?"),
                ("list", [
                    "**Your head or legs have no enchant yet**: go straight for the arcanum in the table. That is where the real gain is, 9 to 16 DPS for both pieces.",
                    "**You already have {item:18330|inv_misc_gem_02|Arcanum of Focus} and play Balance, Elemental or Frost**: switching is worth 3 to 4 DPS. Save it for a piece you will not replace soon, since the enchant goes with it.",
                    "**You play another caster spec**: spend nothing.",
                    "**The cost**: Rapidity asks for two fewer {item:14344|inv_enchant_shardbrilliantlarge|Large Brilliant Shard} than Focus. Mind the 2 × {item:12938|inv_potion_33|Blood of Heroes}: they bind when picked up, so you have to find them yourself. The same goes for the {item:12753|inv_misc_shadowegg|Skin of Shadow} needed for Focus.",
                ]),
                ("h2", "Conclusion"),
                ("p", "The hotfix repairs an enchant that was misleading casters, and that is good news. Yet {item:18329|inv_misc_gem_02|Arcanum of Rapidity} does not become the default pick: it rewards specs that never stop casting, **Balance** and **Elemental** first. For everyone else, spell power remains the safe choice."),
                ("note", "Method: WoWSims Forever engine, the level 60 builds of our ranking, 20,000 three-minute boss fights per row with raid buffs, December 27, 2026. Casts counted over 4,000 fights. Below 1 DPS we call it a tie. Only the two enchants change: a gear search built around haste could give the three winning specs a little more. Our ranking does not include this gain yet. Healers are not simulated here."),
            ],
            "faq": [
                ("Does Arcanum of Rapidity work for casters?", "Yes, since the December 22, 2026 hotfix: it gives 1% spell haste per piece, on top of attack speed."),
                ("Rapidity or Focus for a Fire Mage?", "Focus. It is worth 12.7 DPS on head and legs in our simulations, against 2.6 DPS for Rapidity."),
                ("Can you use Rapidity and Focus together?", "Not on the same piece. You can put one on the head and the other on the legs: that is the best choice for the Frost Mage."),
                ("Where do you get Arcanum of Rapidity?", "Bring a Libram of Rapidity, 1 Pristine Black Diamond, 2 Large Brilliant Shards and 2 Blood of Heroes to Lorekeeper Lydros in Dire Maul."),
            ],
            "links": [
                ("WoW Forever DPS simulator", "wow-forever/simulateur-dps/"),
                ("Balance Druid guide", "wow-forever/guides/druid/balance/"),
                ("Elemental Shaman guide", "wow-forever/guides/shaman/elemental/"),
                ("Frost Mage guide", "wow-forever/guides/mage/frost/"),
                ("Dire Maul: loot and bosses", "wow-forever/dungeons/dire-maul/"),
                ("WoW Forever tier list: best classes", "wow-forever/tier-list/"),
            ],
        },
    },
    {
        "slug": "barrow-deeps-sonya-darkhallow-nerf-wow-forever",
        "date": "2026-12-23",
        "updated": "2026-12-31",
        "draft": False,
        "tag": "tuning",
        "kind": "nerf",
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_nullstone_shadow.jpg",
        "sources": [
            ("Wowhead : Eighth Boss of Barrow Deeps Nerfed in WoW: Forever (21 déc. 2026)",
             "https://www.wowhead.com/news=384318/eighth-boss-of-barrow-deeps-nerfed-in-wow-forever"),
            ("Warcraft Logs (journaux de combat publics, API officielle)", "https://www.warcraftlogs.com/"),
        ],
        "fr": {
            "title": "WoW Forever : Sonya Darkhallow nerfée, -25 % mesurés",
            "description": "Nous avons comparé 80 victoires contre Sonya Darkhallow, avant et après le nerf du 21 décembre. L'orbe d'ombre tape bien 25 % moins fort.",
            "h1": "Sonya Darkhallow nerfée : ce que 80 victoires nous disent vraiment",
            "lede": "Le hotfix du 21 décembre 2026 a affaibli la fin du combat contre **Sonya Darkhallow**, huitième boss de **Barrow Deeps** dans **WoW Forever**. Nous avons mesuré l'effet dans 80 victoires : chaque {spell:1292604|inv_nullstone_shadow|Shadow Sphere} fait [up]25 % de dégâts en moins[/up]. Le combat pardonne plus, mais le vrai danger n'a pas bougé : c'est un avatar tué trop lentement.",
            "summary": [
                "{nerf} **Shadow Sphere** : 669 points de dégâts bruts au lieu de 893, soit [up]-25 %[/up].",
                "Une victoire sur trois coûtait au moins une mort à ce sort (14 sur 40). Depuis, [up]7 sur 40[/up].",
                "Le tank encaisse **58 %** des orbes : garde-lui une technique défensive.",
                "Les groupes lents reçoivent **moitié plus** d'orbes que les rapides.",
            ],
            "body": [
                ("clip", {"src": "sonya-3d", "name": "Sonya Darkhallow en 3D, vue sous tous les angles", "cap": "Sonya Darkhallow, huitième boss de Barrow Deeps. Rendu 3D BrokenMeta.gg à partir du modèle du jeu."}),
                ("h2", "Pourquoi la fin du combat faisait si mal"),
                ("p", "Barrow Deeps est un raid à **10 joueurs** : un seul mort pèse tout de suite sur le groupe. Contre Sonya, le combat reste lisible jusqu'à sa troisième disparition dans l'ombre, à 25 % de sa vie."),
                ("p", "Sous 20 %, {spell:1295565|trade_engineering|Avatar of Vengeance} apparaît. Tant qu'il est debout, Sonya ne perd plus de vie. Toutes les dix secondes environ, un esprit de plus arrive et tire des {spell:1292604|inv_nullstone_shadow|Shadow Sphere} sur le joueur **le plus proche de lui**. On ne peut pas cibler ces esprits : la seule façon de les arrêter, c'est de tuer l'avatar."),
                ("p", "Choisis une étape dans la liste pour la voir animée, vue du dessus."),
                ("boss", {"raid": "barrow-deeps", "boss": "sonya", "only": [1292989, 1295565, 1292832]}),
                ("h2", "Ce que le hotfix du 21 décembre a changé"),
                ("p", "Blizzard a réduit les dégâts de Shadow Sphere de 25 %, la seule modification annoncée pour ce combat. Pour le vérifier, nous avons relevé chaque orbe dans 40 victoires d'avant le hotfix et 40 victoires d'après."),
                ("bars", {"unit": "Dégâts d'une Shadow Sphere", "before": "Avant", "after": "Après", "rows": [("Dégâts bruts d'une orbe", 893, 669), ("Dégâts reçus, après résistance", 578, 461)]}),
                ("p", "Les dégâts bruts tombent de 893 à 669 : c'est [up]exactement la baisse annoncée[/up]. En jeu, tu la ressens un peu moins, [up]-20 %[/up] par orbe, parce que la résistance à l'Ombre en absorbait déjà une partie."),
                ("table", {"head": ["Mesure, par victoire", "Avant (40)", "Après (40)"], "rows": [
                    ["Orbes reçues par le raid", "81", "85"],
                    ["Dégâts reçus à cause des orbes", "46 000", "[up]35 100[/up]"],
                    ["Victoires avec au moins une mort due aux orbes", "14 sur 40", "[up]7 sur 40[/up]"],
                    ["Durée du combat", "4 min 19", "4 min 17"]]}),
                ("p", "Les groupes reçoivent **autant d'orbes qu'avant** et gagnent dans le même temps. Le nerf ne raccourcit donc pas le combat, il laisse plus de marge aux soigneurs. La baisse des morts peut aussi venir en partie des joueurs, qui connaissent mieux le boss."),
                ("h2", "Qui reçoit les orbes ? Presque toujours le tank"),
                ("p", "Nous avons regardé de plus près 12 victoires récentes, soit 936 orbes. Voici qui se trouvait devant."),
                ("table", {"head": ["Rôle", "Part des orbes reçues"], "rows": [
                    ["**Tank**", "[nerf]58 %[/nerf]"], ["**DPS**", "32 %"], ["**Soigneurs**", "6 %"], ["**Familiers**", "4 %"]]}),
                ("p", "Dans ces 12 combats, le joueur le plus touché est un tank 11 fois sur 12. S'il a la vie basse, un allié en forme peut **se placer plus près de l'esprit** et prendre le tir à sa place."),
                ("h2", "Le vrai remède : tuer l'avatar plus vite"),
                ("p", "Un nouvel esprit rejoint les autres toutes les dix secondes environ, donc chaque seconde perdue coûte plus cher que la précédente. **Plus de la moitié des orbes** (54 %) tombent dans le dernier tiers de la phase. Après le hotfix, la différence entre les dix victoires les plus rapides et les dix plus lentes est nette :"),
                ("table", {"head": ["Médiane par combat", "10 plus rapides", "10 plus lentes"], "rows": [
                    ["Orbes reçues", "[up]66[/up]", "[nerf]97[/nerf]"],
                    ["Dégâts reçus à cause des orbes", "[up]31 200[/up]", "[nerf]42 300[/nerf]"],
                    ["Victoires avec une mort due aux orbes", "[up]0 sur 10[/up]", "[nerf]4 sur 10[/nerf]"]]}),
                ("p", "Autrement dit, un groupe lent subit aujourd'hui presque autant qu'un groupe rapide avant le nerf (43 900 points de dégâts). Perdre du temps sur l'avatar annule le cadeau de Blizzard."),
                ("h2", "Ce que tu dois faire maintenant"),
                ("list", [
                    "**DPS** : garde ton plus gros temps de recharge pour l'avatar, pas pour le début du combat.",
                    "**Tank** : garde une technique défensive pour les dernières secondes de l'avatar, quand le plus d'esprits tirent.",
                    "**Soigneurs** : prévois le pic à la fin de l'avatar et surveille d'abord le tank.",
                    "**Tout le monde** : dès que l'avatar tombe, Sonya est étourdie 10 secondes et subit 15 % de dégâts en plus. C'est là que le combat se termine.",
                ]),
                ("h2", "Conclusion"),
                ("p", "Si ton groupe bloquait sur la dernière phase, c'est le bon moment pour y retourner : chaque erreur coûte un quart de moins. Mais le nerf ne remplace pas la bonne stratégie. Un avatar abattu vite reste la meilleure protection de ton raid."),
                ("note", "Méthode : 80 victoires publiques lues par l'API officielle de Warcraft Logs, 40 du 17 au 20 décembre et 40 du 23 au 31 décembre 2026, réparties dans le classement de vitesse. Valeurs médianes. Dans les combats du 21 décembre, la baisse apparaît dans la soirée. La répartition par rôle et le dernier tiers viennent de 12 victoires d'après le hotfix, un échantillon plus petit. Aucun nom de joueur ni de guilde n'est conservé."),
            ],
            "faq": [
                ("De combien Sonya Darkhallow a-t-elle été nerfée ?", "Shadow Sphere fait 25 % de dégâts en moins depuis le 21 décembre 2026. Nous l'avons mesuré : 669 points de dégâts bruts par orbe, contre 893 avant."),
                ("Qui est visé par Shadow Sphere ?", "Le joueur le plus proche de l'esprit qui tire. Dans nos relevés, c'est le tank dans 58 % des cas."),
                ("Peut-on tuer les esprits de Sonya ?", "Non, on ne peut pas les cibler. Il faut tuer l'avatar : Sonya est ensuite étourdie 10 secondes et subit 15 % de dégâts en plus."),
            ],
            "links": [("Stratégie des 9 boss de Barrow Deeps", "wow-forever/raids/barrow-deeps/guide/"), ("Barrow Deeps : boss et butin", "wow-forever/raids/barrow-deeps/"), ("Tous les raids de WoW Forever", "wow-forever/raids/")],
        },
        "en": {
            "title": "WoW Forever: Sonya Darkhallow Nerf Measured at -25%",
            "description": "We compared 80 Sonya Darkhallow kills from before and after the December 21 nerf. Her Shadow Sphere really does hit 25% less hard in WoW Forever.",
            "h1": "Sonya Darkhallow nerfed: what 80 kills really tell us",
            "lede": "The December 21, 2026 hotfix toned down the end of the **Sonya Darkhallow** fight, eighth boss of **Barrow Deeps** in **WoW Forever**. We measured it across 80 kills: each {spell:1292604|inv_nullstone_shadow|Shadow Sphere} deals [up]25% less damage[/up]. The fight is more forgiving, but the real danger is the same as before: an avatar that dies too slowly.",
            "summary": [
                "{nerf} **Shadow Sphere**: 669 damage before resistance instead of 893, a [up]25% cut[/up].",
                "One kill in three used to cost at least one death to this spell (14 of 40). Now it is [up]7 of 40[/up].",
                "The tank takes **58%** of the spheres: save them a defensive ability.",
                "Slow groups take **half as many again** as fast ones.",
            ],
            "body": [
                ("clip", {"src": "sonya-3d", "name": "Sonya Darkhallow in 3D, seen from every angle", "cap": "Sonya Darkhallow, eighth boss of Barrow Deeps. 3D render by BrokenMeta.gg from the in-game model."}),
                ("h2", "Why the end of the fight hurt so much"),
                ("p", "Barrow Deeps is a **10-player** raid, so a single death weighs on the group at once. Against Sonya, the fight stays readable until she vanishes into the shadows for the third time, at 25% health."),
                ("p", "Below 20%, {spell:1295565|trade_engineering|Avatar of Vengeance} appears. While it stands, Sonya loses no more health. Roughly every ten seconds one more spirit arrives and fires {spell:1292604|inv_nullstone_shadow|Shadow Sphere} at the player **closest to it**. You cannot target these spirits: the only way to stop them is to kill the avatar."),
                ("p", "Pick a step in the list to watch it from above."),
                ("boss", {"raid": "barrow-deeps", "boss": "sonya", "only": [1292989, 1295565, 1292832]}),
                ("h2", "What the December 21 hotfix changed"),
                ("p", "Blizzard cut Shadow Sphere damage by 25%, the only change announced for this fight. To check it, we recorded every sphere in 40 kills from before the hotfix and 40 kills from after."),
                ("bars", {"unit": "Damage of one Shadow Sphere", "before": "Before", "after": "After", "rows": [("Damage of one sphere, before resistance", 893, 669), ("Damage taken, after resistance", 578, 461)]}),
                ("p", "Damage before resistance drops from 893 to 669: [up]exactly the announced cut[/up]. In play you feel slightly less of it, [up]-20%[/up] per sphere, because Shadow Resistance was already absorbing part of the hit."),
                ("table", {"head": ["Per kill", "Before (40)", "After (40)"], "rows": [
                    ["Spheres taken by the raid", "81", "85"],
                    ["Damage taken from spheres", "46,000", "[up]35,100[/up]"],
                    ["Kills with at least one death to a sphere", "14 of 40", "[up]7 of 40[/up]"],
                    ["Fight length", "4 min 19", "4 min 17"]]}),
                ("p", "Groups take **as many spheres as before** and win in the same time. So the nerf does not shorten the fight, it gives healers more room. Fewer deaths may also come partly from the players, who know the boss better."),
                ("h2", "Who takes the spheres? Almost always the tank"),
                ("p", "We looked closer at 12 recent kills, 936 spheres in all. Here is who was standing in front."),
                ("table", {"head": ["Role", "Share of spheres taken"], "rows": [
                    ["**Tank**", "[nerf]58%[/nerf]"], ["**Damage dealers**", "32%"], ["**Healers**", "6%"], ["**Pets**", "4%"]]}),
                ("p", "In these 12 fights the most-hit player is a tank 11 times out of 12. If they are low, a healthy ally can **stand closer to the spirit** and take the shot instead."),
                ("h2", "The real cure: kill the avatar faster"),
                ("p", "A new spirit joins the others roughly every ten seconds, so each second lost costs more than the one before. **More than half of the spheres** (54%) land in the last third of the phase. After the hotfix, the gap between the ten fastest and the ten slowest kills is clear:"),
                ("table", {"head": ["Median per fight", "10 fastest", "10 slowest"], "rows": [
                    ["Spheres taken", "[up]66[/up]", "[nerf]97[/nerf]"],
                    ["Damage taken from spheres", "[up]31,200[/up]", "[nerf]42,300[/nerf]"],
                    ["Kills with a death to a sphere", "[up]0 of 10[/up]", "[nerf]4 of 10[/nerf]"]]}),
                ("p", "In other words, a slow group today takes almost as much as a fast group did before the nerf (43,900 damage). Losing time on the avatar cancels Blizzard's gift."),
                ("h2", "What to do now"),
                ("list", [
                    "**Damage dealers**: save your biggest cooldown for the avatar, not for the opener.",
                    "**Tank**: keep a defensive ability for the last seconds of the avatar, when the most spirits are firing.",
                    "**Healers**: plan for the peak at the end of the avatar and watch the tank first.",
                    "**Everyone**: when the avatar falls, Sonya is stunned for 10 seconds and takes 15% more damage. That is where the fight ends.",
                ]),
                ("h2", "Conclusion"),
                ("p", "If your group was stuck on the last phase, now is a good time to go back: every mistake costs a quarter less. The nerf does not replace the right plan, though. An avatar that dies fast is still your raid's best protection."),
                ("note", "Method: 80 public kills read through the official Warcraft Logs API, 40 from December 17 to 20 and 40 from December 23 to 31, 2026, spread over the speed ranking. Median values. In fights from December 21, the drop shows up in the evening. The split by role and the last-third figure come from 12 kills after the hotfix, a smaller sample. No player or guild name is kept."),
            ],
            "faq": [
                ("How much was Sonya Darkhallow nerfed?", "Shadow Sphere has dealt 25% less damage since December 21, 2026. We measured it: 669 damage per sphere before resistance, against 893 earlier."),
                ("Who does Shadow Sphere target?", "The player closest to the spirit that fires. In our data it is the tank 58% of the time."),
                ("Can you kill Sonya's spirits?", "No, they cannot be targeted. Kill the avatar: Sonya is then stunned for 10 seconds and takes 15% more damage."),
            ],
            "links": [("Strategy for all 9 Barrow Deeps bosses", "wow-forever/raids/barrow-deeps/guide/"), ("Barrow Deeps: bosses and loot", "wow-forever/raids/barrow-deeps/"), ("All WoW Forever raids", "wow-forever/raids/")],
        },
    },
    {
        "slug": "farm-or-solo-voleur-mage-hache-tripes-nerf-wow-forever",
        "format": "brief",
        "date": "2026-12-23",
        "updated": "2026-12-23",
        "draft": False,
        "tag": "tuning",
        "kind": "nerf",
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_misc_coin_01.jpg",
        "sources": [
            ("Wowhead : Another Solo Farm Bites the Dust - Rogue DMT Nerfed (22 déc. 2026)",
             "https://www.wowhead.com/news=384327/another-solo-farm-bites-the-dust-rogue-dmt-nerfed"),
            ("Wowhead : Another Mage Gold Farm Removed - Shaper's Terrace Hotfixed in WoW: Forever (22 déc. 2026)",
             "https://www.wowhead.com/news=384321/another-mage-gold-farm-removed-shapers-terrace-hotfixed-in-wow-forever"),
        ],
        "fr": {
            "title": "Farm d'or WoW Forever : solos Voleur et Mage nerfés",
            "description": "WoW Forever : le tribut de Hache-tripes en solo Voleur et le farm Mage de Shaper's Terrace sont bloqués. Ce qui change pour ton or.",
            "h1": "WoW Forever : deux farms d'or en solo bloqués, Hache-tripes pour le Voleur et Shaper's Terrace pour le Mage",
            "lede": "Deux des farms d'or en solo les plus rentables de **WoW Forever** viennent de tomber. À **Hache-tripes** (Dire Maul), **Cho'Rush l'Observateur** est maintenant [nerf]insensible à Assommer[/nerf], ce qui casse le tribut en solo du **Voleur**. À **Shaper's Terrace**, des ennemis ont reçu des [nerf]attaques à distance[/nerf], ce qui met fin à la technique du **Mage** qui les faisait tourner autour d'un cristal. Ces deux changements ont été constatés en jeu et rapportés par Wowhead, une semaine après un correctif du même genre au Krol'dok Stronghold.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Voleur** : le tribut rapportait environ 100 à 150 pièces d'or par heure. Sans pouvoir neutraliser Cho'Rush, battre seul le **Roi Gordok** devient très difficile, voire impossible avec l'équipement actuel.",
                    "**Mage** : Shaper's Terrace rapportait environ 150 à 180 pièces d'or par heure. Les Lashers y lancent désormais un **Poison Bolt**.",
                    "**Druide et Chasseur** : leur tribut en solo ne devrait pas être touché, puisque seul Assommer est concerné.",
                    "**À savoir aussi** : le Warder Stilgiss, dans les Profondeurs de Rochenoire, serait lui aussi devenu insensible à Assommer.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Donjon Hache-tripes", "wow-forever/dungeons/dire-maul/"),
                ("Tous les donjons de WoW Forever", "wow-forever/dungeons/"),
                ("Métiers de WoW Forever", "wow-forever/professions/"),
            ],
        },
        "en": {
            "title": "WoW Forever Gold Farms: Rogue and Mage Solo Runs Nerfed",
            "description": "WoW Forever: the Rogue solo Dire Maul Tribute run and the Mage farm in Shaper's Terrace are shut down. What it means for your gold.",
            "h1": "WoW Forever: two solo gold farms shut down, Dire Maul for Rogues and Shaper's Terrace for Mages",
            "lede": "Two of the most profitable solo gold farms in **WoW Forever** are gone. In **Dire Maul**, **Cho'Rush the Observer** is now [nerf]immune to Sap[/nerf], which breaks the **Rogue** solo Tribute run. In **Shaper's Terrace**, enemies have been given [nerf]ranged attacks[/nerf], ending the **Mage** trick of making them run around a crystal. Both changes were seen in game and reported by Wowhead, a week after a similar fix in Krol'dok Stronghold.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Rogue**: the Tribute run made roughly 100 to 150 gold per hour. Without a way to disable Cho'Rush, beating **King Gordok** alone becomes very hard, maybe impossible in current gear.",
                    "**Mage**: Shaper's Terrace made roughly 150 to 180 gold per hour. The Lashers there now cast **Poison Bolt**.",
                    "**Druid and Hunter**: their solo Tribute runs should be unaffected, since only Sap is involved.",
                    "**Also worth knowing**: Warder Stilgiss in Blackrock Depths is reported to be immune to Sap as well.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Dire Maul dungeon", "wow-forever/dungeons/dire-maul/"),
                ("All WoW Forever dungeons", "wow-forever/dungeons/"),
                ("WoW Forever professions", "wow-forever/professions/"),
            ],
        },
    },
    {
        "slug": "quete-or-hebdomadaire-stratholme-scholomance-wow-forever",
        "format": "brief",
        "date": "2026-12-23",
        "updated": "2026-12-23",
        "draft": False,
        "tag": "news",
        "kind": None,
        "class": None,
        "image": "https://wow.zamimg.com/images/wow/icons/large/inv_misc_coin_01.jpg",
        "sources": [
            ("Wowhead : Complete Stratholme and Scholomance for This Week's Gold Quest in WoW: Forever (22 déc. 2026)",
             "https://www.wowhead.com/news=384325/complete-stratholme-and-scholomance-for-this-weeks-gold-quest-in-wow-forever"),
        ],
        "fr": {
            "title": "Quête d'or WoW Forever : Stratholme et Scholomance",
            "description": "WoW Forever : la quête d'or de la semaine du 22 décembre demande Balnazzar, le baron Rivendare et Gandling. Les boss et le Tier 0 à viser.",
            "h1": "Quête d'or hebdomadaire de WoW Forever : Stratholme et Scholomance pour la première fois",
            "lede": "La **quête d'or hebdomadaire** de **WoW Forever** passe pour la première fois par **Stratholme** et **Scholomance**. Elle s'appelle **In Demand - Plague Records** et demande de vaincre trois boss : **Balnazzar** et le **baron Rivendare** à Stratholme, puis **Gandling** à Scholomance. Contrairement aux donjons de la semaine dernière, ceux-ci sont souvent joués et donnent des pièces de **Tier 0**.",
            "body": [
                ("h2", "Ce que ça change pour toi"),
                ("list", [
                    "**Trois passages** : Stratholme côté vivants (Balnazzar), Stratholme côté morts-vivants (Rivendare) et Scholomance (Gandling).",
                    "**Tier 0** : Gandling peut donner le **casque** et Rivendare le **pantalon**, utiles aussi pour la suite de quêtes Tier 0.5.",
                    "**Trouver un groupe** : ces donjons attirent déjà du monde, plus que ceux de la semaine passée.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Donjon Stratholme", "wow-forever/dungeons/stratholme/"),
                ("Donjon Scholomance", "wow-forever/dungeons/scholomance/"),
                ("Tous les donjons de WoW Forever", "wow-forever/dungeons/"),
            ],
        },
        "en": {
            "title": "WoW Forever Gold Quest: Stratholme and Scholomance",
            "description": "WoW Forever: the gold quest for the week of December 22 asks for Balnazzar, Baron Rivendare and Gandling. Bosses and Tier 0 to aim for.",
            "h1": "WoW Forever weekly gold quest: Stratholme and Scholomance for the first time",
            "lede": "The **weekly gold quest** in **WoW Forever** goes through **Stratholme** and **Scholomance** for the first time. It is called **In Demand - Plague Records** and asks you to defeat three bosses: **Balnazzar** and **Baron Rivendare** in Stratholme, then **Darkmaster Gandling** in Scholomance. Unlike last week's dungeons, these are run often and drop **Tier 0** pieces.",
            "body": [
                ("h2", "What it means for you"),
                ("list", [
                    "**Three runs**: live Stratholme (Balnazzar), undead Stratholme (Rivendare) and Scholomance (Gandling).",
                    "**Tier 0**: Gandling can drop the **helm** and Rivendare the **pants**, also useful for the Tier 0.5 questline.",
                    "**Finding a group**: these dungeons already draw players, more than last week's did.",
                ]),
            ],
            "faq": [],
            "links": [
                ("Stratholme dungeon", "wow-forever/dungeons/stratholme/"),
                ("Scholomance dungeon", "wow-forever/dungeons/scholomance/"),
                ("All WoW Forever dungeons", "wow-forever/dungeons/"),
            ],
        },
    },
]

from wow_article_launch import LAUNCH_ARTICLE  # noqa: E402  (launch-day guide, kept in its own file)
ARTICLES.insert(0, LAUNCH_ARTICLE)
from wow_articles_patch1015 import PATCH1015_ARTICLES  # noqa: E402  (full articles from the 15 Oct 2026 beta build)
ARTICLES[1:1] = PATCH1015_ARTICLES
from wow_articles_racials1027 import RACIALS_TUNING  # noqa: E402  (racial tuning pass of 26-27 Oct 2026, a draft until proof-read)
ARTICLES.insert(1, RACIALS_TUNING)
from wow_articles_hunter1028 import HUNTER_HOTFIX  # noqa: E402  (Hunter hotfixes seen on live servers, 28 Oct 2026)
ARTICLES.insert(1, HUNTER_HOTFIX)
from wow_articles_tuning1030 import TUNING_1030  # noqa: E402  (Druid/Paladin talent tree hotfixes, 30 Oct 2026)
ARTICLES.insert(1, TUNING_1030)
from wow_articles_devnotes1103 import DEVNOTES_1103  # noqa: E402  (official development notes and class tuning, 3 Nov 2026)
ARTICLES.insert(1, DEVNOTES_1103)
from wow_articles_dec05 import DEC05_BRIEFS  # noqa: E402  (news of 1-5 Dec 2026, written with the brokenmeta-article skill; drafts)
ARTICLES[1:1] = DEC05_BRIEFS
from wow_articles_dec11 import DEC11_ARTICLES  # noqa: E402  (raids opening, raid nerfs, hotfixes and crafting news of 6-11 Dec 2026; drafts)
ARTICLES[1:1] = DEC11_ARTICLES
from wow_articles_dec15 import DEC15_BRIEFS  # noqa: E402  (briefs of 15 Dec 2026: raid items, Frost Mage Winter's Chill, PvP gear, weekly gold quest)
ARTICLES[1:1] = DEC15_BRIEFS
from wow_articles_jan01 import REWRITES  # noqa: E402  (four October news rewritten as full articles, 1 Jan 2027: same slugs, the old text is replaced)
ARTICLES[:] = [REWRITES.get(_a["slug"], _a) for _a in ARTICLES]
from wow_articles_summaries import SUMMARIES  # noqa: E402  ('L'essentiel' boxes of the analysis articles, 2026-12-05)
for _a in ARTICLES:
    for _l in ("fr", "en"):
        if _a["slug"] in SUMMARIES and not _a[_l].get("summary"):
            _a[_l]["summary"] = SUMMARIES[_a["slug"]][_l]

KIND_LABEL = {"up": ("UP", "UP"), "nerf": ("NERF", "NERF"), "eq": ("ÉQUILIBRAGE", "BALANCE")}
FORMAT_LABEL = {"article": ("Analyse", "Analysis"), "brief": ("Brève", "Brief"), "guide": ("Guide", "Guide")}


def check():
    for a in ARTICLES:
        assert a.get("format", "article") in FORMAT_LABEL, a["slug"]
        assert a["kind"] is None or a["kind"] in KIND_LABEL, a["slug"]   # None = plain news, no verdict
        for lang in ("fr", "en"):
            t = a[lang]
            assert len(t["title"]) <= 60, (a["slug"], lang, len(t["title"]))
            assert len(t["description"]) <= 155, (a["slug"], lang, len(t["description"]))


def published():
    """Articles listed on the site. BM_PREVIEW_DRAFTS=1 lists the drafts too, for a local proof-reading build only
    (never deploy a build made with it)."""
    if os.environ.get("BM_PREVIEW_DRAFTS") == "1":
        return list(ARTICLES)
    return [a for a in ARTICLES if not a.get("draft")]


check()


# Short news that visitors reach from Google (2 clicks or more in 3 months, Search Console 2026-12-31). Every other brief is
# noindex until it is rewritten as a full article ("format" removed): AdSense refused the site for "low value content".
BRIEFS_INDEXED = {
    "downranking-sorts-nerf-wow-forever",
    "interview-jackediq-chaman-tank-collections-wow-forever",
    "pelle-fossoyeur-mousse-des-tombes-wow-forever",
    "skyborne-modeles-sd-formes-druide-2027-wow-forever",
}


def indexable(a):
    """Drafts never are; a brief only when it is in BRIEFS_INDEXED and links to our own pages."""
    if a.get("draft"):
        return False
    if a.get("format") == "brief":
        return a["slug"] in BRIEFS_INDEXED and bool(a["fr"].get("links")) and bool(a["en"].get("links"))
    return True


def covered_urls():
    """Source urls (and Wowhead news ids) that one of our published pages already covers."""
    urls = {u for a in published() for _, u in a["sources"]}
    ids = {m.group(1) for u in urls for m in [re.search(r"(?:news=|-)(\d{5,})(?:/|$)", u)] if m}
    return urls, ids


def page_for(url):
    """Our published article/brief covering this headline url, or None."""
    m = re.search(r"(?:news=|-)(\d{5,})(?:/|$)", url)
    nid = m.group(1) if m else None
    for a in published():
        for _, u in a["sources"]:
            if u == url or (nid and nid in u):
                return a
    return None

from wow_articles_bis import BIS_ARTICLE  # noqa: E402  (best BiS items per spec, 2026-12-11, data from wow_bis_slots.json)
ARTICLES.insert(0, BIS_ARTICLE)
check()
