"""WoW: Forever briefs of 15 December 2026 (raid item buffs and hotfixes, Frost Mage Winter's Chill, PvP gear, weekly gold quest).
Written by the scheduled task wow-forever-breves-2 from Wowhead headlines, facts only, rewritten. Sources read on 2026-12-15."""

I = "https://wow.zamimg.com/images/wow/icons/large/"
TL_FR = ("Tier list WoW Forever : meilleures classes", "wow-forever/tier-list/")
TL_EN = ("WoW Forever tier list: best classes", "wow-forever/tier-list/")

RAID_ITEMS = {
    "slug": "objets-raids-ameliores-hotfix-14-decembre-wow-forever",
    "format": "brief", "date": "2026-12-15", "updated": "2026-12-15", "draft": False,
    "tag": "tuning", "kind": "up", "class": None,
    "image": I + "inv_axe_09.jpg",
    "sources": [("Wowhead : Over 350 Items Buffed from Raids and End-Game in WoW: Forever (14 déc. 2026)",
                 "https://www.wowhead.com/news=384226/over-350-items-buffed-from-onyxia-barrow-deeps-hyjal-summit-in-wow-forever"),
                ("Wowhead : Raid Fixes - WoW: Forever Hotfixes for December 14, 2026",
                 "https://www.wowhead.com/news=384230/patch-wow-forever-hotfixes-december-14-2026")],
    "fr": {
        "title": "Objets de raid améliorés dans WoW Forever : hotfix du 14/12",
        "description": "WoW Forever : plus de 350 objets de Barrow Deeps, Hyjal Summit et Onyxia gagnent en niveau d'objet et en stats. Exemples et ce que ça change.",
        "h1": "WoW Forever : plus de 350 objets de raid améliorés par le hotfix du 14 décembre",
        "lede": "Le hotfix du **14 décembre 2026** de **WoW Forever** améliore « modestement » la plupart des récompenses d'équipement de **Barrow Deeps**, **Hyjal Summit** et **Onyxia**. Wowhead compte plus de 350 objets touchés : le niveau d'objet monte souvent de 65 à 68, 70 ou 72, et certaines statistiques sont redistribuées. Blizzard explique vouloir rester prudent pour ne pas faire grimper la puissance des joueurs, tout en récompensant l'effort d'un groupe de raid.",
        "body": [
            ("h2", "Ce que ça change pour toi"),
            ("list", [
                "**Niveau d'objet** : les armes de raid comme Deathbringer ou Quel'Serrar passent de 65 à [up]70[/up], et beaucoup de pièces d'armure et de bijoux de 65 à [up]68[/up].",
                "**Stats redistribuées** : certains objets perdent un peu d'endurance ou d'esprit au profit de toucher, de critique ou de puissance d'attaque ; vérifie l'objet avant de le farmer.",
                "**Raids** : Barrow Deeps, Hyjal Summit et Onyxia sont plus intéressants à farmer ; le hotfix réduit aussi la puissance de mêlée des Underdusk Frenzies à Hyjal.",
                "**Bug corrigé** : le Power Overwhelming ne bloque plus les sorts quand il est actif avec Clearcasting au Well of Sorrow, et ne peut plus sortir des raids.",
            ]),
        ],
        "faq": [],
        "links": [("Raids de WoW Forever : butin et boss", "wow-forever/raids/"),
                  ("Raid Barrow Deeps", "wow-forever/raids/barrow-deeps/"),
                  ("Raid Hyjal Summit", "wow-forever/raids/hyjal-summit/"), TL_FR],
    },
    "en": {
        "title": "WoW Forever Raid Items Buffed: December 14 Hotfix",
        "description": "WoW Forever: over 350 items from Barrow Deeps, Hyjal Summit and Onyxia gain item level and better stats. Examples and what it means for you.",
        "h1": "WoW Forever: over 350 raid items improved by the December 14 hotfix",
        "lede": "The **December 14, 2026** hotfix for **WoW Forever** \"modestly\" improves most gear rewards from **Barrow Deeps**, **Hyjal Summit** and **Onyxia**. Wowhead counts more than 350 items: item level often rises from 65 to 68, 70 or 72, and some stats are redistributed. Blizzard says it is being careful not to inflate player power, while still rewarding the effort of a raid group.",
        "body": [
            ("h2", "What it means for you"),
            ("list", [
                "**Item level**: raid weapons such as Deathbringer or Quel'Serrar go from 65 to [up]70[/up], and many armor pieces and trinkets from 65 to [up]68[/up].",
                "**Stats redistributed**: some items lose a little Stamina or Spirit in exchange for Hit, Crit or Attack Power; check the item before you farm it.",
                "**Raids**: Barrow Deeps, Hyjal Summit and Onyxia are more worth running; the hotfix also cuts the melee power of the Underdusk Frenzies in Hyjal.",
                "**Bug fixed**: Power Overwhelming no longer blocks spells while active with Clearcasting in the Well of Sorrow, and can no longer leave raid instances.",
            ]),
        ],
        "faq": [],
        "links": [("WoW Forever raids: loot and bosses", "wow-forever/raids/"),
                  ("Barrow Deeps raid", "wow-forever/raids/barrow-deeps/"),
                  ("Hyjal Summit raid", "wow-forever/raids/hyjal-summit/"), TL_EN],
    },
}

MAGE_WC = {
    # 2026-12-16: brief turned into an article with our own simulation (user request): WoWSims engine with and without the fix
    # (upstream commits 49728b8ce3 + fcd5131d1e applied to our pinned clone), presets "Frost Incineration" and "Frost (Medium)", 12 500 fights, seed 101
    "slug": "mage-givre-winters-chill-frostbolt-wow-forever",
    "format": "article", "date": "2026-12-15", "updated": "2026-12-16", "draft": False,
    "tag": "tuning", "kind": "eq", "class": "mage",
    "image": "assets/img/spec/mage-frost.png",
    "sources": [("Blizzard (via Wowhead) : Raid Fixes - WoW: Forever Hotfixes for December 14, 2026",
                 "https://www.wowhead.com/news=384230/patch-wow-forever-hotfixes-december-14-2026"),
                ("WoWSims Forever : moteur de simulation open source (licence MIT)", "https://github.com/wowsims/forever")],
    "fr": {
        "title": "Mage Givre WoW Forever : Winter's Chill, 0 DPS d'écart",
        "description": "Hotfix du 14/12 : Winter's Chill dépend du temps d'incantation de Frostbolt. Simulé : 868,5 DPS avant comme après au rang max. Ce qui change vraiment.",
        "h1": "Mage Givre dans WoW Forever : le changement de Winter's Chill ne coûte rien au rang max, simulé",
        "lede": "Depuis le hotfix du **14 décembre 2026**, la chance de **Frostbolt** d'appliquer **Winter's Chill** dépend du temps d'incantation du rang lancé. Pour un **Mage Givre** qui joue Frostbolt au rang maximal, notre simulation ne mesure **aucune différence** : 868,5 DPS avant comme après. Seuls les rangs bas de Frostbolt appliquent désormais le debuff moins souvent.",
        "summary": [
            "{eq} Frostbolt au rang max : [eq]0 DPS d'écart[/eq] (868,5 DPS avant et après, 12 500 combats).",
            "{nerf} Rangs bas de Frostbolt : chance de Winter's Chill [nerf]réduite[/nerf] en proportion du temps d'incantation.",
            "{eq} Classement DPS du Mage Givre : inchangé par ce correctif.",
            "{eq} En ligne depuis le 14 décembre 2026 (hotfix).",
        ],
        "body": [
            ("h2", "Combien de DPS perd le Mage Givre avec le nouveau Winter's Chill ?"),
            ("p", "Aucun, s'il lance Frostbolt au rang maximal. Nous avons simulé les deux builds Givre de WoWSims avec le moteur avant et après le correctif, sur les mêmes combats : le résultat est identique au dixième près."),
            ("table", {"head": ["Build", "Avant le correctif", "Après le correctif", "Écart"], "rows": [
                ["**Frost (Medium)**", "868,5 DPS", "868,5 DPS", "[eq]0[/eq]"],
                ["**Frost Incineration**", "850,3 DPS", "850,3 DPS", "[eq]0[/eq]"],
            ]}),
            ("p", "La raison est simple : pour le rang maximal, le rapport entre son temps d'incantation et celui du rang maximal vaut 1. La chance reste donc celle du talent, comme avant."),
            ("h2", "Qu'est-ce qui change dans Winter's Chill ?"),
            ("list", [
                "**Avant** : chaque Frostbolt, quel que soit son rang, avait la pleine chance du talent d'appliquer Winter's Chill.",
                "**Maintenant** : la chance est multipliée par le temps d'incantation du rang lancé, divisé par celui du rang maximal.",
                "**Exemples de Blizzard** : 40 % pour une incantation d'1 seconde avec Improved Frostbolt, 50 % pour 1,5 seconde sans ce talent.",
                "**But annoncé** : atteindre 5 cumuls prend en moyenne le même temps qu'avec 5 Frostbolt de rang maximal, quel que soit le rang utilisé.",
            ]),
            ("h2", "Ce que ça change pour toi"),
            ("list", [
                "**Tu joues Frostbolt au rang max** : rien ne change, garde ta rotation.",
                "**Tu spammais un rang bas** pour monter les cumuls plus vite ou économiser du mana : ça ne marche plus, le rang bas applique le debuff moins souvent.",
                "**Improved Frostbolt** : le talent réduit le temps d'incantation de tous les rangs ; le correctif en tient compte, donc il garde sa valeur.",
            ]),
            ("h2", "Ce que nous n'avons pas simulé"),
            ("p", "Les builds WoWSims ne lancent que le rang maximal de Frostbolt : nous n'avons pas chiffré un jeu à rang bas, qui n'était pas une rotation recommandée. Le combat est sur cible unique : l'effet de Winter's Chill sur Cone of Cold en zone n'est pas mesuré ici."),
            ("note", "Méthode : moteur WoWSims Forever (commit 1d4cfda507, avec le correctif de Winter's Chill repris du dépôt officiel), builds Frost (Medium) et Frost Incineration de wowsims.com, combat de 180 s contre un boss, 12 500 combats avec la même graine aléatoire avant et après, calcul du 16 décembre 2026. Correctif en ligne depuis le 14 décembre 2026."),
        ],
        "faq": [
            ("Le Mage Givre est-il nerf dans WoW Forever ?", "Pas au rang maximal de Frostbolt : notre simulation donne 868,5 DPS avant et après le hotfix du 14 décembre. Seuls les rangs bas de Frostbolt appliquent Winter's Chill moins souvent."),
            ("Faut-il encore jouer des rangs bas de Frostbolt ?", "Non pour Winter's Chill : un rang bas applique désormais le debuff en proportion de son temps d'incantation, donc il ne fait plus monter les cumuls plus vite que le rang maximal."),
        ],
        "links": [("Guide du Mage Givre WoW Forever", "wow-forever/guides/mage/frost/"),
                  ("Calculateur de talents du Mage", "wow-forever/talents/mage/"),
                  ("Simulateur DPS WoW Forever", "wow-forever/simulateur-dps/"), TL_FR],
    },
    "en": {
        "title": "Frost Mage WoW Forever: Winter's Chill Change, 0 DPS Lost",
        "description": "Dec 14 hotfix: Winter's Chill now depends on Frostbolt cast time. Simulated: 868.5 DPS before and after at max rank. What really changes.",
        "h1": "Frost Mage in WoW Forever: the Winter's Chill change costs nothing at max rank, simulated",
        "lede": "Since the **December 14, 2026** hotfix, the chance for **Frostbolt** to apply **Winter's Chill** depends on the cast time of the rank you cast. For a **Frost Mage** casting max-rank Frostbolt, our simulation measures **no difference**: 868.5 DPS before and after. Only lower Frostbolt ranks now apply the debuff less often.",
        "summary": [
            "{eq} Max-rank Frostbolt: [eq]0 DPS difference[/eq] (868.5 DPS before and after, 12,500 fights).",
            "{nerf} Lower Frostbolt ranks: Winter's Chill chance [nerf]reduced[/nerf] in proportion to cast time.",
            "{eq} Frost Mage DPS ranking: unchanged by this fix.",
            "{eq} Live since December 14, 2026 (hotfix).",
        ],
        "body": [
            ("h2", "How much DPS does Frost Mage lose with the new Winter's Chill?"),
            ("p", "None, if you cast max-rank Frostbolt. We simulated both WoWSims Frost builds with the engine before and after the fix, on the same fights: the result is identical to the decimal."),
            ("table", {"head": ["Build", "Before the fix", "After the fix", "Difference"], "rows": [
                ["**Frost (Medium)**", "868.5 DPS", "868.5 DPS", "[eq]0[/eq]"],
                ["**Frost Incineration**", "850.3 DPS", "850.3 DPS", "[eq]0[/eq]"],
            ]}),
            ("p", "The reason is simple: for the max rank, its cast time divided by the max rank's cast time is 1. The chance stays the talent's own, as before."),
            ("h2", "What changes in Winter's Chill?"),
            ("list", [
                "**Before**: every Frostbolt, whatever its rank, had the talent's full chance to apply Winter's Chill.",
                "**Now**: the chance is multiplied by the cast time of the rank you cast, divided by the max rank's cast time.",
                "**Blizzard's examples**: 40% for a 1-second cast with Improved Frostbolt, 50% for a 1.5-second cast without that talent.",
                "**Stated goal**: reaching 5 stacks takes on average the same time as 5 max-rank Frostbolts, whatever rank you use.",
            ]),
            ("h2", "What it means for you"),
            ("list", [
                "**You cast max-rank Frostbolt**: nothing changes, keep your rotation.",
                "**You spammed a low rank** to stack faster or save mana: that no longer works, a low rank applies the debuff less often.",
                "**Improved Frostbolt**: the talent shortens every rank's cast; the fix accounts for it, so the talent keeps its value.",
            ]),
            ("h2", "What we did not simulate"),
            ("p", "The WoWSims builds only cast max-rank Frostbolt, so we did not put a number on low-rank play, which was never a recommended rotation. The fight is single-target: the Winter's Chill effect on area Cone of Cold is not measured here."),
            ("note", "Method: WoWSims Forever engine (commit 1d4cfda507, with the Winter's Chill fix taken from the official repository), Frost (Medium) and Frost Incineration builds from wowsims.com, 180 s fight against one boss, 12,500 fights with the same random seed before and after, computed on December 16, 2026. Fix live since December 14, 2026."),
        ],
        "faq": [
            ("Is Frost Mage nerfed in WoW Forever?", "Not at max-rank Frostbolt: our simulation gives 868.5 DPS before and after the December 14 hotfix. Only lower Frostbolt ranks apply Winter's Chill less often."),
            ("Should you still cast low-rank Frostbolt?", "Not for Winter's Chill: a low rank now applies the debuff in proportion to its cast time, so it no longer stacks faster than the max rank."),
        ],
        "links": [("WoW Forever Frost Mage guide", "wow-forever/guides/mage/frost/"),
                  ("Mage talent calculator", "wow-forever/talents/mage/"),
                  ("WoW Forever DPS simulator", "wow-forever/simulateur-dps/"), TL_EN],
    },
}

PVP_GEAR = {
    "slug": "equipement-pvp-ameliore-niveau-objet-wow-forever",
    "format": "brief", "date": "2026-12-15", "updated": "2026-12-15", "draft": False,
    "tag": "tuning", "kind": "up", "class": None,
    "image": I + "inv_misc_tabardpvp_02.jpg",
    "sources": [("Wowhead : Blizzard Buffing PvP Gear Soon in WoW: Forever (15 déc. 2026)",
                 "https://www.wowhead.com/news=384232/blizzard-buffing-pvp-gear-soon-in-wow-forever")],
    "fr": {
        "title": "Équipement PvP WoW Forever : niveaux d'objet en hausse",
        "description": "WoW Forever : Blizzard prépare un buff de l'équipement PvP épique (niveau 68 à 70) et des armes de rang 14 (niveau 68, plus d'endurance).",
        "h1": "WoW Forever : Blizzard va améliorer l'équipement PvP",
        "lede": "Blizzard a confirmé travailler sur une mise à jour des objets PvP de **WoW Forever**. L'armure PvP épique passerait au niveau d'objet 68, et les torses et jambières épiques au niveau 70. Les armes de rang 14 (High Warlord et Grand Marshal) passent au niveau 68, avec des statistiques redistribuées vers l'endurance. Le déploiement était attendu « probablement demain » (soit autour du 16 décembre), puis confirmé dans le prochain hotfix.",
        "body": [
            ("h2", "Ce que ça change pour toi"),
            ("list", [
                "**Armure PvP épique** : niveau d'objet [up]68[/up] ; torses et jambières : [up]70[/up].",
                "**Armes de rang 14** : niveau [up]68[/up], avec plus d'endurance et moins des autres stats.",
                "**Calendrier** : les changements ne sont pas encore en jeu ; Blizzard doit les confirmer dans un prochain hotfix.",
                "**Pour le PvE** : un niveau d'objet plus haut rend le PvP plus compétitif face à l'équipement de raid, lui aussi revu à la hausse.",
            ]),
        ],
        "faq": [],
        "links": [("Progression PvP : honneur et rangs", "wow-forever/actualites/progression-pvp-honneur-rangs-wow-forever/"),
                  ("Objets de raid améliorés par le hotfix du 14/12", "wow-forever/actualites/objets-raids-ameliores-hotfix-14-decembre-wow-forever/")],
    },
    "en": {
        "title": "WoW Forever PvP Gear Buff: Higher Item Levels Coming",
        "description": "WoW Forever: Blizzard is buffing epic PvP armor (item level 68 to 70) and Rank 14 weapons (item level 68, more Stamina). What we know.",
        "h1": "WoW Forever: Blizzard is about to improve PvP gear",
        "lede": "Blizzard confirmed it is working on an update to **WoW Forever** PvP items. Epic PvP armor would move to item level 68, and epic chests and legs to item level 70. Rank 14 weapons (High Warlord and Grand Marshal) go to item level 68, with stats shifted toward Stamina. The rollout was expected \"probably tomorrow\" (around December 16) and will then be confirmed in the next hotfix notes.",
        "body": [
            ("h2", "What it means for you"),
            ("list", [
                "**Epic PvP armor**: item level [up]68[/up]; chests and legs: [up]70[/up].",
                "**Rank 14 weapons**: item level [up]68[/up], with more Stamina and less of the other stats.",
                "**Timing**: the changes are not live yet; Blizzard still has to confirm them in a coming hotfix.",
                "**Compared with PvE**: a higher item level keeps PvP gear competitive with raid gear, which was also revised upward.",
            ]),
        ],
        "faq": [],
        "links": [("PvP progression: honor and ranks", "wow-forever/actualites/progression-pvp-honneur-rangs-wow-forever/"),
                  ("Raid items improved by the Dec 14 hotfix", "wow-forever/actualites/objets-raids-ameliores-hotfix-14-decembre-wow-forever/")],
    },
}

GOLD_QUEST = {
    "slug": "quete-or-hebdomadaire-blackmaw-hold-sunken-temple-wow-forever",
    "format": "brief", "date": "2026-12-15", "updated": "2026-12-15", "draft": False,
    "tag": "news", "kind": None, "class": None,
    "image": I + "inv_misc_coin_01.jpg",
    "sources": [("Wowhead : Weekly Gold Quest Returns to Blackmaw Hold, Sunken Temple and Shaper's Terrace in WoW: Forever (15 déc. 2026)",
                 "https://www.wowhead.com/news=384237/weekly-gold-quest-returns-to-blackmaw-hold-sunken-temple-and-shapers-terrace-in")],
    "fr": {
        "title": "Quête d'or hebdo WoW Forever : Blackmaw Hold, Sunken Temple",
        "description": "WoW Forever : la quête d'or hebdomadaire revient à Blackmaw Hold, Sunken Temple et Shaper's Terrace. Récompense moyenne faible, selon Wowhead.",
        "h1": "Quête d'or hebdomadaire de WoW Forever : Blackmaw Hold, Sunken Temple et Shaper's Terrace",
        "lede": "Après une semaine d'absence, la **quête d'or hebdomadaire** de **WoW Forever** revient, cette fois dans trois des donjons de haut niveau les moins joués : **Blackmaw Hold**, **Sunken Temple** et **Shaper's Terrace**. La semaine dernière, elle portait sur les donjons de Blackrock Spire. Wowhead a mesuré environ 50 % de chances d'obtenir 10 pièces d'or dans l'Undermine Satchel de récompense, ce qui reste léger pour un détour. Ces donjons ne lâchent pas de Tier 0 et ne servent pas à la quête Tier 0.5.",
        "body": [
            ("h2", "Ce que ça change pour toi"),
            ("list", [
                "**Donjons concernés** : Blackmaw Hold, Sunken Temple et Shaper's Terrace, cette semaine.",
                "**Gain** : environ une chance sur deux d'obtenir 10 pièces d'or dans l'Undermine Satchel (mesure Wowhead), donc à faire seulement si tu y passes déjà.",
                "**Équipement** : aucun Tier 0 ne tombe dans ces donjons, ils n'aident pas à préparer le raid.",
                "**À venir** : Wowhead a trouvé dans les données du jeu une version pour Stratholme et Scholomance, qui lâchent le pantalon et le torse Tier 0, mais elle n'est pas encore apparue.",
            ]),
        ],
        "faq": [],
        "links": [("Donjon Blackmaw Hold", "wow-forever/dungeons/blackmaw-hold/"),
                  ("Donjon Sunken Temple", "wow-forever/dungeons/sunken-temple/"),
                  ("Tous les donjons de WoW Forever", "wow-forever/dungeons/")],
    },
    "en": {
        "title": "WoW Forever Weekly Gold Quest: Blackmaw Hold, Sunken Temple",
        "description": "WoW Forever: the weekly gold quest is back in Blackmaw Hold, Sunken Temple and Shaper's Terrace. Low average reward, according to Wowhead.",
        "h1": "WoW Forever weekly gold quest: Blackmaw Hold, Sunken Temple and Shaper's Terrace",
        "lede": "After a week off, the **weekly gold quest** in **WoW Forever** is back, this time in three of the least-run high-level dungeons: **Blackmaw Hold**, **Sunken Temple** and **Shaper's Terrace**. Last week it was on the Blackrock Spire dungeons. Wowhead measured roughly a 50% chance of getting 10 gold from the reward Undermine Satchel, which is thin for a detour. These dungeons drop no Tier 0 and are not part of the Tier 0.5 questline.",
        "body": [
            ("h2", "What it means for you"),
            ("list", [
                "**Dungeons**: Blackmaw Hold, Sunken Temple and Shaper's Terrace this week.",
                "**Payout**: about a one in two chance of 10 gold from the Undermine Satchel (Wowhead's data), so only worth it if you are going anyway.",
                "**Gear**: no Tier 0 drops here, so these runs do not help raid preparation.",
                "**Coming later**: Wowhead found a Stratholme and Scholomance version in the game data, dungeons that drop the Tier 0 pants and chest, but it has not appeared yet.",
            ]),
        ],
        "faq": [],
        "links": [("Blackmaw Hold dungeon", "wow-forever/dungeons/blackmaw-hold/"),
                  ("Sunken Temple dungeon", "wow-forever/dungeons/sunken-temple/"),
                  ("All WoW Forever dungeons", "wow-forever/dungeons/")],
    },
}

DEC15_BRIEFS = [RAID_ITEMS, MAGE_WC, PVP_GEAR, GOLD_QUEST]
