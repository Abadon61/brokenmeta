"""Second lot of 2027-01-01: four short news rewritten as full articles (downranking, Tier 1 set bonuses, campfires, Grave Moss). Same slugs as the briefs.

Tier 1 figures: read from data/wow_tier_dps.json at import; the numbers typed in the sentences come from the 24 Dec 2026 file, check them after a recompute.
Healing per mana: client spell tables read by the WoWSims engine (spells_auto_gen.go), 500 bonus healing at level 60, no talent, no crit; spell power share of old ranks = beta
measurement by players (full for 17 levels, then -5% per level). Grave Moss recipes: data/wow_professions/alchemy.json."""
import json
from pathlib import Path

ICON = "https://wow.zamimg.com/images/wow/icons/large/"
_T = json.loads((Path(__file__).resolve().parents[1] / "data" / "wow_tier_dps.json").read_text(encoding="utf-8"))["specs"]


def _sp(i, icon, name):
    return "{spell:%s|%s|%s}" % (i, icon, name)


# ---------------------------------------------------------------- downranking
_HT = [(1, 1, 0, 47, 25, 1.89), (4, 20, 0, 376, 190, 1.98), (5, 26, 15, 638, 280, 2.28), (6, 32, 45, 952, 350, 2.72), (7, 38, 75, 1296, 425, 3.05),
       (8, 44, 100, 1699, 520, 3.27), (9, 50, 100, 2046, 630, 3.25), (10, 56, 100, 2446, 755, 3.24), (11, 60, 100, 2832, 840, 3.37)]
_HEALS = [("19943", "spell_holy_flashheal", "Éclair lumineux", "Flash of Light", 6, 3.73, 4, 4.05, 9),
          ("10468", "spell_nature_healingwavelesser", "Vague de soins inférieurs", "Lesser Healing Wave", 6, 2.72, 4, 2.79, 3),
          ("25314", "spell_holy_greaterheal", "Soins supérieurs", "Greater Heal", 5, 3.36, 2, 3.42, 2),
          ("10917", "spell_holy_flashheal", "Soins rapides", "Flash Heal", 7, 2.78, 5, 2.78, 0),
          ("25297", "spell_nature_healingtouch", "Toucher guérisseur", "Healing Touch", 11, 3.37, 11, 3.37, None),
          ("25292", "spell_holy_holybolt", "Lumière sacrée", "Holy Light", 9, 2.93, 9, 2.93, None),
          ("25357", "spell_nature_magicimmunity", "Vague de soins", "Healing Wave", 10, 3.30, 10, 3.30, None)]


def _n(v, fr, d=0):
    s = f"{v:,.{d}f}"
    return s.replace(",", "\u00a0").replace(".", ",") if fr else s


def _ht(fr):
    return [[("Rang %d" if fr else "Rank %d") % r, str(l), ("%d %%" if fr else "%d%%") % sh, _n(h, fr), str(m), _n(q, fr, 2)] for r, l, sh, h, m, q in _HT]


def _heals(fr):
    out = []
    for i, ic, f, e, top, qt, best, qb, g in _HEALS:
        v = ("[eq]Le rang maximal est le meilleur[/eq]" if fr else "[eq]Top rank is best[/eq]") if g is None else ("[eq]Égalité[/eq]" if fr else "[eq]Tie[/eq]") if g == 0 else \
            ("[up]Rang %d : +%d %%[/up]" if fr else "[up]Rank %d: +%d%%[/up]") % (best, g)
        out.append([_sp(i, ic, f if fr else e), ("Rang %d : %s" if fr else "Rank %d: %s") % (top, _n(qt, fr, 2)), ("Rang %d : %s" if fr else "Rank %d: %s") % (best, _n(qb, fr, 2)), v])
    return out


DOWN = {
    "slug": "downranking-sorts-nerf-wow-forever",
    "date": "2026-10-09", "updated": "2027-01-01", "draft": False, "tag": "tuning", "kind": "eq", "class": None,
    "image": ICON + "spell_holy_greaterheal.jpg",
    "sources": [
        ("PC Games : notes de version officielles du 2 novembre 2026 citées (3 nov. 2026)", "https://www.pcgames.de/World-of-Warcraft-Spiel-42971/News/WoW-Forever-Downranking-Update-1558704/"),
        ("Wowhead : Downranking Spells Significantly Nerfed In WoW: Forever (9 Oct. 2026)", "https://www.wowhead.com/news=383285/downranking-spells-significantly-nerfed-in-wow-forever"),
        ("GAMES.GG : How to Downrank Spells and What Changed", "https://games.gg/world-of-warcraft/guides/wow-forever-downranking-how-to-downrank-spells-and-what-changed/"),
    ],
    "fr": {
        "title": "Downranking WoW Forever : encore utile au niveau 60 ?",
        "description": "Lancer un rang bas économise-t-il du mana dans WoW Forever ? 7 soins calculés rang par rang au niveau 60, et ce que le patch de novembre a changé.",
        "h1": "Downranking dans WoW Forever : faut-il encore lancer des rangs bas au niveau 60 ?",
        "lede": "Lancer un vieux rang pour économiser du mana, le **downranking**, était un réflexe de soigneur dans WoW Classic. Dans **WoW Forever**, nous avons calculé sept soins rang par rang au niveau 60 : le gain par point de mana va [eq]de zéro à 9 %[/eq]. Les rangs bas gardent pourtant un usage : **ne pas soigner pour rien**. Et depuis novembre, les talents des Mages ne sont presque plus pénalisés.",
        "summary": [
            "{up} **Talents** : un rang bas déclenche de nouveau [up]normalement[/up] la plupart des effets. Seule exception : Blizzard, le sort du Mage.",
            "{nerf} **Puissance des sorts** : un rang appris il y a plus de 17 niveaux [nerf]en profite moins[/nerf].",
            "**Au niveau 60** : sur 7 soins, seul Éclair lumineux gagne vraiment à être lancé plus bas (+9 %).",
            "**À garder** : deux ou trois rangs récents, pour soigner juste ce qui manque.",
        ],
        "body": [
            ("h2", "Le downranking, c'est quoi ?"),
            ("p", "Un sort appris au niveau 20 reste disponible au niveau 60, avec son petit coût en mana. Dans WoW Classic, ce vieux rang profitait encore largement de ton équipement : on soignait correctement pour trois fois rien."),
            ("p", "WoW Forever a gardé les rangs, mais a voulu casser cette astuce. La règle a changé deux fois en un mois, et beaucoup de guides en sont restés à la première version."),
            ("h2", "Ce qui a changé, dans l'ordre"),
            ("list", [
                "{nerf} **Octobre 2026, bêta** : un rang trop ancien perd une partie de tes dégâts et soins bonus, et déclenche moins souvent tes talents. Un " + _sp(116, "spell_frost_frostbolt02", "Éclair de givre") + " rang 1 au niveau 60 n'avait plus aucune chance de geler.",
                "{up} **2 novembre 2026, avant la sortie** : Blizzard retire la pénalité sur les talents. Éclair de givre rang 1 redevient un bon ralentissement rapide.",
                "{eq} **L'exception** : " + _sp(10, "spell_frost_icestorm", "Blizzard") + " garde sa pénalité quand le rang a été appris plus de 12 niveaux sous le tien. Impossible de s'en servir pour « pêcher » des Doigts de givre à bas prix.",
            ]),
            ("p", "La perte de dégâts et soins bonus, elle, **n'a pas été retirée**."),
            ("h2", "Combien perd un vieux rang ?"),
            ("p", "Blizzard ne donne aucun chiffre. Des joueurs l'ont mesuré pendant la bêta : un rang garde tout son bonus pendant **17 niveaux**, puis perd **5 % par niveau**. Après 37 niveaux, il ne reste que le soin de base."),
            ("p", "Voici ce que cela donne pour un Druide de niveau 60 avec 500 points de soins bonus, sur " + _sp(25297, "spell_nature_healingtouch", "Toucher guérisseur") + " :"),
            ("table", {"head": ["Rang", "Appris au niveau", "Bonus conservé", "Soin moyen", "Mana", "Soin par mana"], "rows": _ht(True)}),
            ("p", "Le tableau dit l'inverse du réflexe habituel : **plus le rang est vieux, plus il gaspille ton mana**. Le rang 4 rend 1,98 point de vie par point de mana, le rang 11 en rend 3,37."),
            ("h2", "Sept soins comparés au niveau 60"),
            ("table", {"head": ["Soin", "Dernier rang", "Rang le plus économe", "Gain"], "rows": _heals(True)}),
            ("p", "Le **Paladin** est le seul à vraiment y gagner, avec Éclair lumineux rang 4. Mais ce rang ne rend que 364 points de vie contre 523 : c'est un sort d'entretien, pas un sort d'urgence."),
            ("p", "Avec moins d'équipement, c'est encore plus net : à 300 points de soins bonus, l'avance des rangs bas **disparaît presque partout**. Elle remonte un peu vers 700."),
            ("h2", "Alors, à quoi servent encore les rangs bas ?"),
            ("p", "À éviter le **soin perdu**. S'il manque 1 500 points de vie, " + _sp(25314, "spell_holy_greaterheal", "Soins supérieurs") + " rang 2 en rend 1 556 pour 455 de mana. Le rang 5 en rend 2 388 pour 710 : tu paies 255 de mana de plus pour du soin qui ne sert à personne."),
            ("list", [
                "**Prêtre** : Soins supérieurs rang 2 et rang 5.",
                "**Druide** : Toucher guérisseur rang 8 et rang 11.",
                "**Paladin** : Éclair lumineux rang 4 pour entretenir, Lumière sacrée rang 9 pour les gros coups.",
                "**Chaman** : Vague de soins rang 8 et rang 10.",
                "**Mage** : Éclair de givre rang 1 pour ralentir vite, rang maximal pour faire des dégâts.",
            ]),
            ("h2", "Comment lancer un rang précis"),
            ("list", [
                "Ouvre le grimoire et coche **l'affichage de tous les rangs** dans son menu : ils sont cachés par défaut.",
                "Glisse le rang voulu dans ta barre d'action.",
                "Ou écris une macro, avec le nom du sort dans la langue de ton jeu : **/cast Greater Heal(Rank 2)** en anglais.",
                "**En montant de niveau**, pense à changer ces boutons : un rang placé à la main n'est pas remplacé tout seul.",
            ]),
            ("h2", "Ce qu'il faut retenir"),
            ("p", "Oublie les rangs appris avant le niveau 40, sauf pour ralentir une cible. Garde ton dernier rang et un autre qui soigne environ deux tiers de sa valeur. Le mana que tu économises vient du soin que tu **ne gaspilles pas**, pas du rang lui-même."),
            ("note", "Méthode : soins de base, coûts et coefficients lus dans les tables du jeu utilisées par le moteur WoWSims Forever, niveau 60, 500 points de soins bonus, sans talent ni coup critique. C'est un calcul, pas une simulation de combat. La perte de 5 % par niveau est une mesure de joueurs faite en bêta, jusqu'au niveau 30 : Blizzard ne l'a pas confirmée."),
        ],
        "faq": [
            ("Le downranking existe-t-il encore dans WoW Forever ?", "Oui. Les sorts gardent leurs rangs et tu peux lancer celui que tu veux, mais les rangs trop anciens profitent moins de ta puissance des sorts."),
            ("Éclair de givre rang 1 fonctionne-t-il encore ?", "Oui. Depuis les notes du 2 novembre 2026, les rangs bas déclenchent de nouveau les talents normalement, sauf pour le sort Blizzard."),
            ("Un rang bas économise-t-il du mana au niveau 60 ?", "Presque pas : de 0 à 9 % selon le soin dans nos calculs. L'intérêt est surtout d'éviter de soigner trop."),
        ],
        "links": [
            ("Guide Prêtre Sacré", "wow-forever/guides/priest/holy/"),
            ("Guide Druide Restauration", "wow-forever/guides/druid/restoration/"),
            ("Guide Paladin Sacré", "wow-forever/guides/paladin/holy/"),
            ("Guide Chaman Restauration", "wow-forever/guides/shaman/restoration/"),
            ("Guide Mage Givre", "wow-forever/guides/mage/frost/"),
        ],
    },
    "en": {
        "title": "Downranking in WoW Forever: still worth it at 60?",
        "description": "Does casting a low rank save mana in WoW Forever? 7 heals worked out rank by rank at level 60, plus what the November patch changed.",
        "h1": "Downranking in WoW Forever: should you still cast low ranks at level 60?",
        "lede": "Casting an old rank to save mana, or **downranking**, was second nature for WoW Classic healers. In **WoW Forever** we worked out seven heals rank by rank at level 60: the gain per point of mana goes [eq]from zero to 9%[/eq]. Low ranks still have one use: **not healing for nothing**. And since November, Mage talents are hardly penalized any more.",
        "summary": [
            "{up} **Talents**: a low rank triggers most effects [up]normally[/up] again. The one exception is the Mage's Blizzard.",
            "{nerf} **Spell power**: a rank learned more than 17 levels ago [nerf]gets less of it[/nerf].",
            "**At level 60**: out of 7 heals, only Flash of Light really gains from a lower rank (+9%).",
            "**Keep** two or three recent ranks, to heal just what is missing.",
        ],
        "body": [
            ("h2", "What is downranking?"),
            ("p", "A spell learned at level 20 is still there at level 60, with its small mana cost. In WoW Classic that old rank still got plenty from your gear: you healed decently for next to nothing."),
            ("p", "WoW Forever kept the ranks but set out to break the trick. The rule changed twice in a month, and many guides still describe the first version."),
            ("h2", "What changed, in order"),
            ("list", [
                "{nerf} **October 2026, beta**: a rank that is too old loses part of your bonus damage and healing, and triggers your talents less often. A rank 1 " + _sp(116, "spell_frost_frostbolt02", "Frostbolt") + " at level 60 had no chance left to freeze.",
                "{up} **November 2, 2026, before launch**: Blizzard removes the talent penalty. Rank 1 Frostbolt is a good quick slow again.",
                "{eq} **The exception**: " + _sp(10, "spell_frost_icestorm", "Blizzard") + " keeps its penalty when the rank was learned more than 12 levels below yours. No cheap fishing for Fingers of Frost.",
            ]),
            ("p", "The loss of bonus damage and healing **was not removed**."),
            ("h2", "How much does an old rank lose?"),
            ("p", "Blizzard gives no number. Players measured it during the beta: a rank keeps its full bonus for **17 levels**, then loses **5% per level**. After 37 levels only the base heal is left."),
            ("p", "Here is the result for a level 60 Druid with 500 bonus healing, on " + _sp(25297, "spell_nature_healingtouch", "Healing Touch") + ":"),
            ("table", {"head": ["Rank", "Learned at level", "Bonus kept", "Average heal", "Mana", "Healing per mana"], "rows": _ht(False)}),
            ("p", "The table says the opposite of the old habit: **the older the rank, the more mana it wastes**. Rank 4 gives 1.98 health per point of mana, rank 11 gives 3.37."),
            ("h2", "Seven heals compared at level 60"),
            ("table", {"head": ["Heal", "Top rank", "Most efficient rank", "Gain"], "rows": _heals(False)}),
            ("p", "The **Paladin** is the only one with a real gain, from rank 4 Flash of Light. But that rank heals for 364 instead of 523: it keeps people topped up, it does not save them."),
            ("p", "With less gear it is even clearer: at 300 bonus healing, the lead of low ranks **nearly vanishes everywhere**. It grows a little again around 700."),
            ("h2", "So what are low ranks still for?"),
            ("p", "Avoiding **wasted healing**. If 1,500 health is missing, rank 2 " + _sp(25314, "spell_holy_greaterheal", "Greater Heal") + " gives 1,556 for 455 mana. Rank 5 gives 2,388 for 710: you pay 255 more mana for healing nobody needed."),
            ("list", [
                "**Priest**: Greater Heal rank 2 and rank 5.",
                "**Druid**: Healing Touch rank 8 and rank 11.",
                "**Paladin**: Flash of Light rank 4 for upkeep, Holy Light rank 9 for big hits.",
                "**Shaman**: Healing Wave rank 8 and rank 10.",
                "**Mage**: Frostbolt rank 1 for a quick slow, top rank for damage.",
            ]),
            ("h2", "How to cast a given rank"),
            ("list", [
                "Open the spellbook and tick **Show All Spell Ranks** in its menu: they are hidden by default.",
                "Drag the rank you want to your action bar.",
                "Or write a macro: **/cast Greater Heal(Rank 2)**.",
                "**While leveling**, remember to swap those buttons: a rank placed by hand is not replaced for you.",
            ]),
            ("h2", "The bottom line"),
            ("p", "Forget ranks learned before level 40, unless you only need a slow. Keep your top rank and one that heals for about two thirds of it. The mana you save comes from the healing you **do not waste**, not from the rank itself."),
            ("note", "Method: base heals, costs and coefficients read from the game tables used by the WoWSims Forever engine, level 60, 500 bonus healing, no talents, no crits. This is arithmetic, not a fight simulation. The 5% per level loss was measured by players in the beta, up to level 30: Blizzard has not confirmed it."),
        ],
        "faq": [
            ("Is downranking still possible in WoW Forever?", "Yes. Spells keep their ranks and you can cast any of them, but ranks that are too old get less from your spell power."),
            ("Does rank 1 Frostbolt still work?", "Yes. Since the November 2, 2026 notes, low ranks trigger talents normally again, except for the Blizzard spell."),
            ("Does a low rank save mana at level 60?", "Hardly: 0 to 9% depending on the heal in our figures. The point is mostly to avoid overhealing."),
        ],
        "links": [
            ("Holy Priest guide", "wow-forever/guides/priest/holy/"),
            ("Restoration Druid guide", "wow-forever/guides/druid/restoration/"),
            ("Holy Paladin guide", "wow-forever/guides/paladin/holy/"),
            ("Restoration Shaman guide", "wow-forever/guides/shaman/restoration/"),
            ("Frost Mage guide", "wow-forever/guides/mage/frost/"),
        ],
    },
}

# ---------------------------------------------------------------- Tier 1 set bonuses
_SPECS = {"shaman_enhancement": ("Chaman Amélioration", "Enhancement Shaman"), "warrior_fury": ("Guerrier Fureur", "Fury Warrior"), "warrior_arms": ("Guerrier Armes", "Arms Warrior"),
          "hunter_melee": ("Chasseur de mêlée", "Melee Hunter"), "hunter_beastmastery": ("Chasseur Maîtrise des bêtes", "Beast Mastery Hunter"), "hunter_marksmanship": ("Chasseur Précision", "Marksmanship Hunter"),
          "paladin_retribution": ("Paladin Vindicte", "Retribution Paladin"), "rogue_subtlety": ("Voleur Finesse", "Subtlety Rogue"), "rogue_assassination": ("Voleur Assassinat", "Assassination Rogue"),
          "rogue_combat": ("Voleur Combat", "Combat Rogue"), "druid_balance": ("Druide Équilibre", "Balance Druid"), "druid_feral": ("Druide Farouche", "Feral Druid"),
          "mage_arcane": ("Mage Arcanes", "Arcane Mage"), "mage_fire": ("Mage Feu", "Fire Mage"), "mage_frost": ("Mage Givre", "Frost Mage"), "priest_shadow": ("Prêtre Ombre", "Shadow Priest"),
          "shaman_elemental": ("Chaman Élémentaire", "Elemental Shaman"), "warlock_affliction": ("Démoniste Affliction", "Affliction Warlock"), "warlock_demonology": ("Démoniste Démonologie", "Demonology Warlock"),
          "warlock_destruction": ("Démoniste Destruction", "Destruction Warlock")}
_IMG = {"hunter_melee": "hunter-survival", "hunter_beastmastery": "hunter-beast-mastery", "druid_feral": "druid-feral-combat"}


def tiers():
    """(spec, best T0.5 dps, best T1 dps, pieces worn, best mix dps), best T1 gain first."""
    r = []
    for k, v in _T.items():
        b = lambda t: max((x["dps"], x["worn"]) for n, x in v["tiers"][t].items() if n != "set")
        r.append((k, b("t05")[0], *b("t1"), v["final"]))
    return sorted(r, key=lambda x: x[1] - x[2])


def _tiers(fr):
    out = []
    for k, a, b, _w, f in tiers():
        img = _IMG.get(k, k.replace("_", "-"))
        out.append(["{spec:%s|%s}" % (img, _SPECS[k][0 if fr else 1]), _n(a, fr), _n(b, fr), "[up]+%s[/up]" % _n(b - a, fr), _n(f, fr), ("−%s" % _n(f - b, fr))])
    return out


TIER = {
    "slug": "bonus-ensembles-palier-1-mis-a-jour-wow-forever",
    "date": "2026-12-05", "updated": "2027-01-01", "draft": False, "tag": "tuning", "kind": "eq", "class": None,
    "image": ICON + "inv_chest_plate16.jpg",
    "sources": [
        ("Wowhead : Tier Set Bonuses Updated for WoW: Forever's First Raid Tier (4 déc. 2026)", "https://www.wowhead.com/forever/news/tier-set-bonuses-updated-for-wow-forevers-first-raid-tier-384092"),
        ("WoWSims Forever (moteur de simulation)", "https://github.com/wowsims/forever"),
    ],
    "fr": {
        "title": "Ensembles T1 WoW Forever : bonus et DPS de chaque spé",
        "description": "Bonus des ensembles T1 de WoW Forever après leur mise à jour, et DPS simulé pour 20 spécialisations : combien ils apportent, et à qui.",
        "h1": "Ensembles T1 de WoW Forever : les bonus actuels, et ce qu'ils valent pour 20 spécialisations",
        "lede": "Blizzard a revu début décembre une partie des bonus des **ensembles T1** de **WoW Forever**. Nous avons simulé l'ensemble complet pour 20 spécialisations : il rapporte [up]de 32 à 109 DPS[/up] de plus que l'ensemble de donjon amélioré. Mais pour presque tout le monde, **le meilleur équipement possible mélange encore d'autres pièces**.",
        "summary": [
            "{up} **Démoniste Destruction et Démonologie** : les plus gros gains, [up]+109 et +108 DPS[/up] face à l'ensemble de donjon amélioré.",
            "{eq} **Chaman Élémentaire et Druide Équilibre** : les plus petits, [eq]+32 et +34 DPS[/eq].",
            "**Jusqu'à 5 pièces** : tous les bonus arrivent à 2, 3, 4 et 5 pièces. La sixième n'apporte que ses statistiques.",
            "**Ce n'est pas une fin** : l'ensemble complet reste derrière notre meilleur équipement pour les 20 spécialisations.",
        ],
        "body": [
            ("clip", {"src": "pretre-t1-3d", "name": "L'ensemble T1 du Prêtre", "cap": "Rendu 3D réalisé avec les modèles du jeu."}),
            ("h2", "Comment on obtient un ensemble T1"),
            ("p", "Les boss de raid laissent un jeton partagé entre trois classes. Tu l'échanges auprès de Loren Ravenlock, à Hyjal, après une quête de donjon par pièce. Chaque classe a un ensemble par rôle : ne prends pas celui d'une autre spécialisation."),
            ("h2", "Les bonus 5 pièces des ensembles de dégâts"),
            ("p", "C'est le bonus qui définit chaque ensemble. En gras, ceux que la mise à jour de décembre a changés."),
            ("table", {"head": ["Classe", "Bonus 5 pièces"], "rows": [
                ["**Mage**", _sp(12042, "spell_nature_lightning", "Pouvoir des arcanes") + " revient 60 s plus tôt, " + _sp(11129, "spell_fire_sealoffire", "Combustion") + " dure jusqu'à 4 coups critiques, +5 % de chances de Doigts de givre"],
                ["**Guerrier**", _sp(2687, "ability_racial_bloodrage", "Rage sanguinaire") + " revient 30 s plus tôt"],
                ["**Chaman Élémentaire**", "Maîtrise de la foudre revient 30 s plus tôt"],
                ["Chaman Amélioration", "Frappe-tempête revient 0,5 s plus tôt"],
                ["Chasseur", "Visée, Flèches multiples et Strider Kick reviennent 1 s plus tôt"],
                ["Paladin Vindicte", "Jugement revient 0,5 s plus tôt"],
                ["Voleur", "Éviscération et Marque de mort coûtent 5 points d'énergie de moins"],
                ["Démoniste", "Connexion donne 20 % de mana en plus, sans coûter plus de vie"],
                ["Prêtre Ombre", "Mot de l'ombre : Mort revient 3 s plus tôt"],
                ["Druide Équilibre", "Essaim d'insectes dure 4 s de plus"],
                ["Druide Farouche", "Shifting Power revient 1 s plus tôt"],
            ]}),
            ("p", "À cela s'ajoutent, pour ces ensembles de dégâts, un bonus de toucher ou de vitesse à 2 pièces et un peu de puissance à 4 pièces. Le bonus à 3 pièces est surtout utilitaire : Contresort 5 s plus tôt pour le Mage, Cri d'intimidation 30 s plus tôt pour le Guerrier."),
            ("h2", "Combien de DPS rapporte l'ensemble T1 ?"),
            ("p", "Trois équipements par spécialisation : l'ensemble de donjon amélioré (T0.5), l'ensemble T1, et notre meilleur équipement sans contrainte. Dans les deux premiers cas, les autres emplacements reçoivent les meilleures pièces disponibles."),
            ("table", {"head": ["Spécialisation", "T0.5", "T1", "Gain", "Meilleur équipement", "T1 face au meilleur"], "rows": _tiers(True)}),
            ("h2", "Comment lire ce tableau"),
            ("list", [
                "{up} **Prends l'ensemble sans hésiter** : Voleur Finesse, Démoniste Destruction et Démonologie, Mage Arcanes et Givre. Il est à moins de 10 DPS du meilleur équipement.",
                "{eq} **Bon palier, pas une destination** : Mage Feu, Guerrier, Chasseur, Chaman Amélioration, Voleur Combat et Assassinat. Porte-le, puis remplace pièce par pièce.",
                "{nerf} **Méfiance** : Druide Équilibre et Farouche, Chaman Élémentaire et Démoniste Affliction laissent [nerf]47 à 60 DPS[/nerf] en gardant l'ensemble complet.",
                "**Paladin Vindicte** : arrête-toi à 5 pièces. C'est le seul cas où la sixième fait baisser le résultat (1 047 contre 1 055 DPS).",
            ]),
            ("h2", "Tanks et soigneurs : ce qui a bougé"),
            ("list", [
                "**Guerrier Protection** : Dernier rempart revient 60 s plus tôt (5 pièces), Cri de défi 5 minutes plus tôt (3 pièces).",
                "**Druide Gardien** : Écorce revient 20 s plus tôt (5 pièces), Rugissement provocateur 5 minutes plus tôt (3 pièces).",
                "**Druide Restauration** : Renaissance porte 15 m plus loin et coûte moitié moins de mana (3 pièces).",
            ]),
            ("p", "Ces bonus aident à survivre ou à rattraper une erreur. Nous ne les chiffrons pas : aucun DPS ne les mesure."),
            ("h2", "Faut-il dépenser tes jetons tout de suite ?"),
            ("p", "**Oui, si tu portes encore ton équipement de donjon** : chaque spécialisation y gagne. Vise 5 pièces, puis compare chaque nouvel objet avec nos listes avant de casser le bonus. Si ta spécialisation est dans la liste « Méfiance », laisse passer tes jetons après ceux qui en profitent le plus."),
            ("note", "Méthode : moteur WoWSims Forever, données du 24 décembre 2026, 10 000 combats par équipement, cible unique, niveau 60. Le tableau mesure l'ensemble entier, statistiques comprises, pas le bonus seul. Textes des bonus lus sur les pages Wowhead de chaque ensemble."),
        ],
        "faq": [
            ("Combien de pièces faut-il porter pour le T1 ?", "Cinq. Les bonus arrivent à 2, 3, 4 et 5 pièces, la sixième n'apporte que ses propres statistiques."),
            ("L'ensemble T1 est-il le meilleur équipement de WoW Forever ?", "Non. Dans nos simulations, un mélange de pièces fait mieux pour les 20 spécialisations, parfois de 3 DPS seulement, parfois de 60."),
            ("Quelle classe profite le plus du T1 ?", "Le Démoniste Destruction, avec environ 109 DPS de plus qu'avec l'ensemble de donjon amélioré."),
        ],
        "links": [
            ("Tous les ensembles par classe", "wow-forever/sets/"),
            ("Tier list DPS", "wow-forever/tier-list/"),
            ("Simulateur de DPS", "wow-forever/simulateur-dps/"),
            ("Guide Démoniste Destruction", "wow-forever/guides/warlock/destruction/"),
            ("Guide Mage Arcanes", "wow-forever/guides/mage/arcane/"),
        ],
    },
    "en": {
        "title": "WoW Forever Tier 1 sets: bonuses and DPS by spec",
        "description": "The Tier 1 set bonuses of WoW Forever after their update, with simulated DPS for 20 specs: how much each set brings, and to whom.",
        "h1": "WoW Forever Tier 1 sets: today's bonuses, and what they are worth for 20 specs",
        "lede": "In early December Blizzard reworked some of the **Tier 1 set** bonuses in **WoW Forever**. We simulated the full set for 20 specs: it brings [up]32 to 109 DPS[/up] more than the upgraded dungeon set. But for nearly everyone, **the best possible gear still mixes in other pieces**.",
        "summary": [
            "{up} **Destruction and Demonology Warlock**: the biggest gains, [up]+109 and +108 DPS[/up] over the upgraded dungeon set.",
            "{eq} **Elemental Shaman and Balance Druid**: the smallest, [eq]+32 and +34 DPS[/eq].",
            "**Up to 5 pieces**: every bonus comes at 2, 3, 4 and 5 pieces. The sixth only adds its stats.",
            "**Not the end goal**: the full set stays behind our best gear for all 20 specs.",
        ],
        "body": [
            ("clip", {"src": "pretre-t1-3d", "name": "The Priest Tier 1 set", "cap": "3D render made with the game's models."}),
            ("h2", "How you get a Tier 1 set"),
            ("p", "Raid bosses drop a token shared by three classes. You trade it with Loren Ravenlock in Hyjal, after one dungeon quest per piece. Each class has one set per role: do not take another spec's."),
            ("h2", "The 5-piece bonuses of the damage sets"),
            ("p", "This is the bonus that defines each set. In bold, the ones changed by the December update."),
            ("table", {"head": ["Class", "5-piece bonus"], "rows": [
                ["**Mage**", _sp(12042, "spell_nature_lightning", "Arcane Power") + " cooldown −60 sec, " + _sp(11129, "spell_fire_sealoffire", "Combustion") + " lasts for up to 4 crits, +5% chance of Fingers of Frost"],
                ["**Warrior**", _sp(2687, "ability_racial_bloodrage", "Bloodrage") + " cooldown −30 sec"],
                ["**Elemental Shaman**", "Lightning Mastery cooldown −30 sec"],
                ["Enhancement Shaman", "Stormstrike cooldown −0.5 sec"],
                ["Hunter", "Aimed Shot, Multi-Shot and Strider Kick cooldowns −1 sec"],
                ["Retribution Paladin", "Judgement cooldown −0.5 sec"],
                ["Rogue", "Eviscerate and Death Mark cost 5 less Energy"],
                ["Warlock", "Life Tap gives 20% more mana at no extra health cost"],
                ["Shadow Priest", "Shadow Word: Death cooldown −3 sec"],
                ["Balance Druid", "Insect Swarm lasts 4 sec longer"],
                ["Feral Druid", "Shifting Power cooldown −1 sec"],
            ]}),
            ("p", "On top of that, these damage sets all give hit or speed at 2 pieces and a bit of power at 4. The 3-piece bonus is mostly utility: Counterspell 5 sec sooner for the Mage, Intimidating Shout 30 sec sooner for the Warrior."),
            ("h2", "How much DPS does the Tier 1 set bring?"),
            ("p", "Three gear sets per spec: the upgraded dungeon set (T0.5), the Tier 1 set, and our best gear with no constraint. In the first two, the other slots get the best pieces available."),
            ("table", {"head": ["Spec", "T0.5", "T1", "Gain", "Best gear", "T1 against best"], "rows": _tiers(False)}),
            ("h2", "How to read this table"),
            ("list", [
                "{up} **Take the set without a second thought**: Subtlety Rogue, Destruction and Demonology Warlock, Arcane and Frost Mage. It sits within 10 DPS of the best gear.",
                "{eq} **A good step, not a destination**: Fire Mage, Warrior, Hunter, Enhancement Shaman, Combat and Assassination Rogue. Wear it, then replace it piece by piece.",
                "{nerf} **Be careful**: Balance and Feral Druid, Elemental Shaman and Affliction Warlock leave [nerf]47 to 60 DPS[/nerf] behind by keeping the full set.",
                "**Retribution Paladin**: stop at 5 pieces. It is the only case where the sixth lowers the result (1,047 against 1,055 DPS).",
            ]),
            ("h2", "Tanks and healers: what moved"),
            ("list", [
                "**Protection Warrior**: Last Stand cooldown −60 sec (5 pieces), Challenging Shout −5 minutes (3 pieces).",
                "**Guardian Druid**: Barkskin cooldown −20 sec (5 pieces), Challenging Roar −5 minutes (3 pieces).",
                "**Restoration Druid**: Rebirth reaches 15 yards further and costs half the mana (3 pieces).",
            ]),
            ("p", "Those bonuses help you survive or recover from a mistake. We put no number on them: no DPS figure measures that."),
            ("h2", "Should you spend your tokens right away?"),
            ("p", "**Yes, if you still wear dungeon gear**: every spec gains. Aim for 5 pieces, then check each new item against our lists before you break the bonus. If your spec is in the \"be careful\" list, let your tokens go first to those who gain the most."),
            ("note", "Method: WoWSims Forever engine, data of December 24, 2026, 10,000 fights per gear set, single target, level 60. The table measures the whole set, stats included, not the bonus alone. Bonus texts read on the Wowhead page of each set."),
        ],
        "faq": [
            ("How many Tier 1 pieces should you wear?", "Five. Bonuses come at 2, 3, 4 and 5 pieces; the sixth only brings its own stats."),
            ("Is Tier 1 the best gear in WoW Forever?", "No. In our simulations a mix of pieces does better for all 20 specs, sometimes by only 3 DPS, sometimes by 60."),
            ("Which class gains the most from Tier 1?", "The Destruction Warlock, with about 109 DPS more than in the upgraded dungeon set."),
        ],
        "links": [
            ("All sets by class", "wow-forever/sets/"),
            ("DPS tier list", "wow-forever/tier-list/"),
            ("DPS simulator", "wow-forever/simulateur-dps/"),
            ("Destruction Warlock guide", "wow-forever/guides/warlock/destruction/"),
            ("Arcane Mage guide", "wow-forever/guides/mage/arcane/"),
        ],
    },
}

# ---------------------------------------------------------------- campfires
_CAMP = [("trade_fishing", "Pêche", "Fishing", "Fishing Bowl", "+8 % à toutes les caractéristiques", "+8% to all stats", "Bénédiction des rois", "Blessing of Kings"),
         ("inv_misc_pelt_wolf_01", "Dépeçage", "Skinning", "Camp Chair", "+2 % de coups critiques", "+2% critical strike", "Aura de sélénien", "Moonkin Aura"),
         ("trade_blacksmithing", "Forge", "Blacksmithing", "Sharpening Wheel", "+6 à 34 Force", "+6 to 34 Strength", "Totem de force de la terre", "Strength of Earth Totem"),
         ("trade_mining", "Minage", "Mining", "Lodestone", "Puissance d'attaque en mêlée", "Melee attack power", "Bénédiction de puissance", "Blessing of Might"),
         ("trade_herbalism", "Herboristerie", "Herbalism", "Incense Candle", "+2 à 25 Intelligence", "+2 to 25 Intellect", "Intelligence des arcanes", "Arcane Intellect"),
         ("trade_alchemy", "Alchimie", "Alchemy", "Mana Well", "10 à 29 mana toutes les 5 s", "10 to 29 mana every 5 sec", "Bénédiction de sagesse", "Blessing of Wisdom"),
         ("spell_holy_sealofsacrifice", "Secourisme", "First Aid", "First Aid Kit", "+3 à 56 Endurance", "+3 to 56 Stamina", "Mot de pouvoir : Robustesse", "Power Word: Fortitude"),
         ("trade_engraving", "Enchantement", "Enchanting", "Enchanted Lute", "Armure, caractéristiques et résistances", "Armor, all stats and resistances", "Marque du fauve", "Mark of the Wild"),
         ("trade_tailoring", "Couture", "Tailoring", "Faction Banner", "+14 à 32 Esprit, pour ta faction", "+14 to 32 Spirit, for your faction", "Esprit divin", "Divine Spirit"),
         ("trade_leatherworking", "Travail du cuir", "Leatherworking", "Camp Tent", "Repos : 5 % d'un niveau", "Rested: 5% of a level", "—", "—"),
         ("trade_engineering", "Ingénierie", "Engineering", "Reagent Bot", "Un marchand de composants", "A reagent vendor", "—", "—")]
# station, profession fr/en, skill, boss, dungeon fr, dungeon en, slug
_ST = [("Tanning Rack", "Travail du cuir", "Leatherworking", 125, "Razorclaw the Butcher", "Donjon d'Ombrecroc", "Shadowfang Keep"),
       ("Fermenter", "Alchimie", "Alchemy", 140, "Rath'mael", "Ruines de Lordaeron", "Ruins of Lordaeron"),
       ("Spinning Wheel", "Couture", "Tailoring", 140, "Unstable Sentinel", "Cité de Dalaran", "City of Dalaran"),
       ("Master Forge", "Forge", "Blacksmithing", 300, "Golem Lord Argelmach", "Profondeurs de Blackrock", "Blackrock Depths"),
       ("Molten Foundry", "Minage", "Mining", 300, "Ambassador Flamelash", "Profondeurs de Blackrock", "Blackrock Depths"),
       ("Alchemy Laboratory", "Alchimie", "Alchemy", 300, "Ras Frostwhisper", "Scholomance", "Scholomance"),
       ("Sewing Machine", "Travail du cuir", "Leatherworking", 300, "Vectus", "Scholomance", "Scholomance"),
       ("Loom", "Couture", "Tailoring", 300, "Baroness Anastari", "Stratholme", "Stratholme"),
       ("Anarchist's Workbench", "Ingénierie", "Engineering", 300, "Ezra Grimm", "Stratholme", "Stratholme"),
       ("Arcane Forge", "Enchantement", "Enchanting", 300, "Nanaya", "Shaper's Terrace", "Shaper's Terrace"),
       ("Iron Oven", "Cuisine", "Cooking", 300, "Quartermaster Zigris", "Pic Blackrock (partie basse)", "Lower Blackrock Spire")]


def _camp(fr):
    return [["{i:%s} %s" % (i, f if fr else e), obj, ef if fr else ee, xf if fr else xe] for i, f, e, obj, ef, ee, xf, xe in _CAMP]


def _st(fr):
    return [["**%s**" % s, f if fr else e, str(k), b, df if fr else de] for s, f, e, k, b, df, de in _ST]


CAMP = {
    "slug": "feux-de-camp-metiers-bonus-wow-forever",
    "date": "2026-10-23", "updated": "2027-01-01", "draft": False, "tag": "news", "kind": None, "class": None,
    "image": ICON + "spell_fire_fire.jpg",
    "sources": [
        ("Blizzard : Gather Around the Campfire in World of Warcraft: Forever", "https://news.blizzard.com/en-us/article/24301516/gather-around-the-campfire-in-world-of-warcraft-forever"),
        ("WoW Professions : Camping Guide", "https://www.wow-professions.com/forever/camping-guide"),
        ("Warcraft Tavern : Camping Guide", "https://www.warcrafttavern.com/forever/guides/camping/"),
    ],
    "fr": {
        "title": "Feux de camp WoW Forever : tous les bonus de métier",
        "description": "Camping dans WoW Forever : le bonus d'une heure de chaque métier, les trois objets à poser selon ta classe, et où trouver les ateliers d'artisanat.",
        "h1": "Feux de camp dans WoW Forever : les bonus de chaque métier, et quoi poser selon ta classe",
        "lede": "Une minute assis près d'un feu, une heure de bonus : le **camping** de **WoW Forever** offre en solo des améliorations proches de celles d'un groupe. Chaque métier pose **son** objet, de la Force au mana. C'est aussi le passage obligé de nombreuses recettes. Voici ce que donne chaque métier, et les trois objets à choisir selon ta classe.",
        "summary": [
            "**Comment** : pose un feu, chacun ajoute un objet de métier, assieds-toi **1 minute**.",
            "**Durée** : le bonus tient **1 heure**. Poser un objet lance aussi un délai d'1 heure.",
            "**Le meilleur objet** : le bocal du pêcheur, +8 % à toutes les caractéristiques. La Pêche est ouverte à tous.",
            "**Attention** : ces bonus ne se cumulent pas avec l'amélioration de classe équivalente.",
        ],
        "body": [
            ("h2", "Comment marche un feu de camp"),
            ("list", [
                "Apprends la **Cuisine** chez un maître : le premier feu (Basic Campfire Kit) vient avec, dès le niveau 1.",
                "Fabrique-le avec **un morceau de bois simple** (Simple Wood), vendu chez les marchands, puis pose-le.",
                "Chaque joueur présent ajoute **un seul objet** de son métier. Un feu de base en accepte trois.",
                "Assieds-toi (**/sit**) pendant **1 minute**. Tous les bonus se regroupent en un seul, qui dure **1 heure**.",
            ]),
            ("p", "Rien ne t'oblige à attendre des amis. Seul, tu poses ton objet et tu repars avec son bonus. À trois, chacun repart avec les trois."),
            ("h2", "Le bonus de chaque métier"),
            ("p", "Ces premiers objets s'apprennent au **niveau 20 du métier**, chez le maître. Les valeurs montent avec ton niveau."),
            ("table", {"head": ["Métier", "Objet", "Bonus", "Ne se cumule pas avec"], "rows": _camp(True)}),
            ("h2", "Quels objets poser selon ta classe"),
            ("p", "Un feu de base n'a que trois places. Notre choix, en partant de ce que chaque rôle utilise :"),
            ("table", {"head": ["Tu joues", "Les trois objets", "Pourquoi"], "rows": [
                ["**Guerrier, Voleur, Paladin Vindicte**", "Fishing Bowl, Sharpening Wheel, Camp Chair", "Caractéristiques, Force et coups critiques. Le Voleur préfère Lodestone à la Force"],
                ["**Mage, Démoniste, Prêtre**", "Fishing Bowl, Incense Candle, Mana Well", "Plus de mana et moins de pauses pour boire. Le Mage a déjà son Intelligence : il prend Camp Chair"],
                ["**Chasseur**", "Fishing Bowl, Camp Chair, Mana Well", "Les bonus de mêlée ne servent pas à tes tirs"],
                ["**Tank**", "Fishing Bowl, First Aid Kit, Enchanted Lute", "Vie, armure et résistances"],
                ["**En montée de niveau**", "Camp Tent, Fishing Bowl, First Aid Kit", "L'expérience de repos, puis de quoi survivre"],
            ]}),
            ("note", "Ce tableau est notre avis, tiré de la liste des bonus : nous n'avons pas simulé les feux de camp. En raid ou en groupe complet, les améliorations de tes coéquipiers les remplacent presque tous."),
            ("h2", "Des feux plus grands : 5 puis 10 objets"),
            ("list", [
                "**Journeyman Campfire** : 5 objets, Cuisine 90. Le plan tombe sur Lord Serpentis, aux Cavernes des Lamentations.",
                "**Expert Campfire** : 10 objets, Cuisine 220. Le plan tombe sur Slavecrusher Grox, au Bastion Krol'dok.",
            ]),
            ("h2", "Les ateliers : indispensables aux artisans"),
            ("p", "C'est la partie que beaucoup découvrent trop tard. De nombreuses recettes demandent un atelier à proximité, et l'auteur de WoW Professions **n'en a trouvé aucun dans le monde** : il faut un camp. Le plan de chacun tombe sur un boss."),
            ("table", {"head": ["Atelier", "Métier", "Niveau", "Boss", "Donjon"], "rows": _st(True)}),
            ("p", "**Tu n'as pas le plan ?** L'atelier fabriqué s'achète à l'hôtel des ventes, si ton métier a le niveau pour le poser. Encore plus simple : installe-toi au camp de quelqu'un qui l'a. Tout le monde peut s'en servir, sans condition de niveau."),
            ("h2", "Trois habitudes à prendre"),
            ("list", [
                "**Garde une pile de feux** dans ton sac : elle ne prend qu'une place, et tu peux en donner.",
                "**Monte la Pêche et le Secourisme à 20** : ces métiers secondaires s'ajoutent à tes deux métiers, et leurs objets servent à toutes les classes.",
                "**Pose ton camp devant le donjon**, avant d'entrer. Le bonus d'une heure couvre la plupart des donjons. Sur un royaume JcJ, choisis un coin discret.",
            ]),
            ("h2", "Ce qu'il faut retenir"),
            ("p", "En solo, le feu de camp vaut largement sa minute d'attente : +8 % à toutes les caractéristiques, c'est une amélioration de Paladin sans Paladin. En groupe, regarde d'abord quelles classes sont là, et complète ce qui manque. Et si tu es artisan, repère dès maintenant le boss qui a ton atelier."),
            ("note", "Méthode : valeurs et règles tirées de l'article de Blizzard ; objets supérieurs, plans et boss relevés par WoW Professions. Les noms d'objets sont laissés en anglais. Warcraft Tavern donne un autre niveau pour le feu à 5 places (140 au lieu de 90) : vérifie chez ton maître de Cuisine."),
        ],
        "faq": [
            ("Combien de temps durent les bonus d'un feu de camp ?", "Une heure, après une minute passée assis près du feu."),
            ("Peut-on cumuler un bonus de camp et une amélioration de classe ?", "Pas s'ils sont équivalents : l'Intelligence de l'Herboristerie ne s'ajoute pas à celle du Mage. Les autres se cumulent."),
            ("Faut-il un métier pour profiter d'un camp ?", "Non. Il suffit de t'asseoir près du feu d'un autre joueur pour recevoir tous les bonus posés."),
            ("Où trouver un Tanning Rack ou un Loom ?", "Dans un camp. Le plan du Tanning Rack tombe au Donjon d'Ombrecroc, celui du Loom à Stratholme, et l'objet fabriqué s'achète à l'hôtel des ventes."),
        ],
        "links": [
            ("Tous les métiers", "wow-forever/professions/"),
            ("Guide Cuisine", "wow-forever/professions/cooking/"),
            ("Guide Secourisme", "wow-forever/professions/first-aid/"),
            ("Donjons et butin", "wow-forever/dungeons/"),
        ],
    },
    "en": {
        "title": "WoW Forever campfires: every profession buff",
        "description": "Camping in WoW Forever: the one-hour buff of each profession, the three items to place for your class, and where crafting stations drop.",
        "h1": "Campfires in WoW Forever: every profession buff, and what to place for your class",
        "lede": "One minute sitting by a fire, one hour of buffs: **camping** in **WoW Forever** gives solo players something close to group buffs. Each profession places **its own** item, from Strength to mana. It is also required for many recipes. Here is what every profession gives, and the three items to pick for your class.",
        "summary": [
            "**How**: place a fire, each player adds one profession item, sit for **1 minute**.",
            "**Length**: the buff lasts **1 hour**. Placing an item also starts a 1-hour cooldown.",
            "**Best item**: the Fishing Bowl, +8% to all stats. Anyone can learn Fishing.",
            "**Careful**: these buffs do not stack with the matching class buff.",
        ],
        "body": [
            ("h2", "How a campfire works"),
            ("list", [
                "Learn **Cooking** from a trainer: the first fire (Basic Campfire Kit) comes with it at skill 1.",
                "Craft it from **one Simple Wood**, sold by vendors, then place it.",
                "Each player there adds **one item** from their profession. A basic fire takes three.",
                "Sit down (**/sit**) for **1 minute**. All the buffs merge into one that lasts **1 hour**.",
            ]),
            ("p", "You do not have to wait for friends. Alone, you place your item and leave with its buff. With three players, everyone leaves with all three."),
            ("h2", "The buff of each profession"),
            ("p", "These first items are learned at **profession skill 20**, from the trainer. The values grow with your level."),
            ("table", {"head": ["Profession", "Item", "Buff", "Does not stack with"], "rows": _camp(False)}),
            ("h2", "Which items to place for your class"),
            ("p", "A basic fire only has three slots. Our pick, based on what each role uses:"),
            ("table", {"head": ["You play", "The three items", "Why"], "rows": [
                ["**Warrior, Rogue, Retribution Paladin**", "Fishing Bowl, Sharpening Wheel, Camp Chair", "Stats, Strength and crit. Rogues prefer the Lodestone to Strength"],
                ["**Mage, Warlock, Priest**", "Fishing Bowl, Incense Candle, Mana Well", "More mana and fewer drinking breaks. Mages already have their Intellect: take the Camp Chair"],
                ["**Hunter**", "Fishing Bowl, Camp Chair, Mana Well", "Melee buffs do nothing for your shots"],
                ["**Tank**", "Fishing Bowl, First Aid Kit, Enchanted Lute", "Health, armor and resistances"],
                ["**Leveling**", "Camp Tent, Fishing Bowl, First Aid Kit", "Rested experience, then survival"],
            ]}),
            ("note", "This table is our opinion, based on the list of buffs: we did not simulate campfires. In a raid or a full group, your teammates' buffs replace nearly all of them."),
            ("h2", "Bigger fires: 5, then 10 items"),
            ("list", [
                "**Journeyman Campfire**: 5 items, Cooking 90. The blueprint drops from Lord Serpentis in Wailing Caverns.",
                "**Expert Campfire**: 10 items, Cooking 220. The blueprint drops from Slavecrusher Grox in Krol'dok Stronghold.",
            ]),
            ("h2", "Crafting stations: a must for crafters"),
            ("p", "This is the part many find out too late. Plenty of recipes need a station nearby, and the author of WoW Professions **has found none out in the world**: you need a camp. Each blueprint drops from a boss."),
            ("table", {"head": ["Station", "Profession", "Skill", "Boss", "Dungeon"], "rows": _st(False)}),
            ("p", "**No blueprint?** The finished station is sold on the Auction House, if your skill is high enough to place it. Simpler still: join the camp of someone who has it. Anyone can use it, whatever their skill."),
            ("h2", "Three habits worth taking"),
            ("list", [
                "**Carry a stack of fires**: it takes one bag slot, and you can hand some out.",
                "**Get Fishing and First Aid to 20**: these secondary professions come on top of your two main ones, and their items suit every class.",
                "**Camp outside the dungeon** before you go in. One hour covers most dungeons. On a PvP realm, pick a quiet corner.",
            ]),
            ("h2", "The bottom line"),
            ("p", "Solo, a campfire is well worth its minute: +8% to all stats is a Paladin buff without a Paladin. In a group, see which classes are there first and fill the gaps. And if you craft, find out now which boss has your station."),
            ("note", "Method: values and rules from Blizzard's article; upgraded items, blueprints and bosses listed by WoW Professions. Warcraft Tavern gives another skill for the 5-slot fire (140 instead of 90): check with your Cooking trainer."),
        ],
        "faq": [
            ("How long do campfire buffs last?", "One hour, after one minute sitting by the fire."),
            ("Do camp buffs stack with class buffs?", "Not with the matching one: Herbalism's Intellect does not add to the Mage's. The others stack."),
            ("Do you need a profession to use a camp?", "No. Sit by another player's fire and you receive every buff placed there."),
            ("Where do you find a Tanning Rack or a Loom?", "At a camp. The Tanning Rack blueprint drops in Shadowfang Keep, the Loom's in Stratholme, and the finished item is sold on the Auction House."),
        ],
        "links": [
            ("All professions", "wow-forever/professions/"),
            ("Cooking guide", "wow-forever/professions/cooking/"),
            ("First Aid guide", "wow-forever/professions/first-aid/"),
            ("Dungeons and loot", "wow-forever/dungeons/"),
        ],
    },
}

# ---------------------------------------------------------------- Grave Moss
_ZONES = [("Désolace", "Desolace", "31-39", 25, 5, 10), ("Bois de la Pénombre", "Duskwood", "19-30", 18, 3, 6), ("Les Paluns", "Wetlands", "20-29", 9, 2, 1), ("Hautes-terres d'Arathi", "Arathi Highlands", "30-39", 6, 1, 1),
          ("Les Tarides", "The Barrens", "10-23", 4, 1, 1), ("Montagnes d'Alterac", "Alterac Mountains", "30-40", 3, 1, 1), ("Maleterres de l'est", "Eastern Plaguelands", "53-59", 3, 2, 1)]
_REC = [("210708", "inv_potion_19", "Élixir des regrets accumulés", "Elixir of Coalesced Regret", 90, 5), ("6048", "inv_potion_44", "Potion de protection contre l'Ombre", "Shadow Protection Potion", 135, 1),
        ("250934", "inv_potiond_2", "Potion d'explosion de sorts", "Spellblasting Potion", 140, 1), ("3824", "inv_potion_23", "Huile des ténèbres", "Shadow Oil", 165, 4),
        ("250952", "trade_alchemy_dpotion_c24", "Potion de brume déroutante", "Disorienting Smog Potion", 185, 2), ("250951", "trade_alchemy_dpotion_c26", "Potion de brume caustique", "Caustic Smog Potion", 270, 2)]
_z = lambda fr: [[("**%s**" if i < 2 else "%s") % (z[0] if fr else z[1]), z[2], str(z[3]), str(z[4]), ("environ %d min" if fr else "about %d min") % z[5]] for i, z in enumerate(_ZONES)]
_r = lambda fr: [["{item:%s|%s|%s}" % (i, ic, f if fr else e), str(l), str(n)] for i, ic, f, e, l, n in _REC]

MOSS = {
    "slug": "pelle-fossoyeur-mousse-des-tombes-wow-forever",
    "date": "2026-10-13", "updated": "2027-01-01", "draft": False, "tag": "news", "kind": None, "class": None,
    "image": ICON + "inv_misc_dust_02.jpg",
    "sources": [
        ("Wowhead : New Item Makes Gravemoss Farming Easier in WoW: Forever (12 Oct. 2026)", "https://www.wowhead.com/news=383371/new-item-makes-gravemoss-farming-easier-in-wow-forever"),
        ("Guided : Find the Graverobber's Shovel and Dig Up Graves (11 Nov. 2026)", "https://guided.news/en/guides/wow-forever-graverobbers-shovel-find-dig-graves/"),
        ("MetaBot : Grave Moss spawn map", "https://metabot.gg/en/wow-forever/map/grave-moss"),
        ("WoW Forever patch notes, December 17, 2026", "https://classicwowforever.com/blue-tracker/wow-forever-hotfixes-december-17-2026/"),
    ],
    "fr": {
        "title": "Tombeline WoW Forever : où la farmer, pelle ou cueillette",
        "description": "Où farmer la Tombeline dans WoW Forever : 7 zones comparées, le rendement réel de la pelle du Graverobber, et les potions qui en demandent.",
        "h1": "Tombeline dans WoW Forever : les meilleures zones, et pourquoi la pelle n'est pas un bon farm",
        "lede": "La **Tombeline** (Grave Moss) ne pousse que près des tombes, et **WoW Forever** a ajouté une arme pour la déterrer : la **Graverobber's Shovel**. Sur le papier, c'est tentant. En pratique, ses 20 charges demandent [nerf]au moins 38 minutes pour environ 9 herbes[/nerf], soit deux ou trois plantes cueillies à la main. Voici où aller à la place.",
        "summary": [
            "**Meilleures zones** : Désolace (25 emplacements) et le Bois de la Pénombre (18).",
            "**Niveau requis** : Herboristerie 120.",
            "**Depuis le 17 décembre** : la plupart des plantes donnent deux fois plus d'herbes, hors plantes rares.",
            "**La pelle** : amusante, mais deux minutes d'attente entre chaque tombe. Garde-la pour l'arme, pas pour l'or.",
        ],
        "body": [
            ("h2", "Où trouver la Tombeline"),
            ("p", "{item:3369|inv_misc_dust_02|Tombeline} pousse dans les cimetières et les ruines hantées de sept zones. Une plante cueillie repousse ailleurs dans la même zone, environ 5 minutes plus tard."),
            ("table", {"head": ["Zone", "Niveau", "Emplacements", "Plantes en même temps", "Boucle à monture"], "rows": _z(True)}),
            ("list", [
                "**Alliance** : commence par le Bois de la Pénombre. Le cimetière de Colline-aux-Corbeaux, à l'ouest, regroupe l'essentiel des plantes. Évite Mor'Ladim, l'élite de niveau 35 qui y patrouille.",
                "**Horde** : va en Désolace. La boucle est plus longue, mais elle compte plus de plantes.",
                "**Si la zone est vide** : les Paluns et les Hautes-terres d'Arathi se touchent. Leurs petits cimetières se visitent à la suite.",
            ]),
            ("h2", "La pelle du Graverobber : comment elle marche"),
            ("p", "La {item:273817|inv_misc_shovel_01|Graverobber's Shovel} est une masse à deux mains de niveau 23, liée quand on la ramasse. Elle figure dans le butin possible de Dextren Ward, à la Prison de Stormwind, sans taux de chute fiable."),
            ("list", [
                "Elle ne fonctionne qu'à **deux endroits** : le cimetière de Colline-aux-Corbeaux, et l'aile Cimetière du Monastère écarlate.",
                "Chaque utilisation prend 5 secondes et consomme **une charge sur 20**.",
                "Il faut ensuite attendre **2 minutes**.",
                "Une fois sur deux environ, c'est une **goule de niveau 30** qui sort de terre.",
            ]),
            ("h2", "Pelle ou cueillette ? Le calcul"),
            ("p", "Un seul essai complet a été documenté, pendant la bêta : 20 charges, **9 Tombelines et 11 goules**. Avec 2 minutes d'attente entre deux tombes, vider la pelle prend au moins 38 minutes."),
            ("table", {"head": ["Méthode", "Temps", "Tombelines"], "rows": [["Une pelle entière", "38 min au moins", "[nerf]9[/nerf]"], ["Trois plantes cueillies", "une boucle de 6 min au Bois de la Pénombre", "[up]environ 12[/up]"]]}),
            ("p", "MetaBot donne 2 à 6 herbes par plante, soit environ 4 en moyenne. **Trois plantes font mieux que toute la pelle**, et il y en a trois en même temps dans le seul Bois de la Pénombre."),
            ("p", "La pelle garde une qualité : tu peux creuser pendant que tu fais tes quêtes au cimetière. N'organise pas ta soirée autour d'elle."),
            ("h2", "À quoi sert la Tombeline"),
            ("table", {"head": ["Recette d'alchimie", "Niveau requis", "Tombelines"], "rows": _r(True)}),
            ("p", "L'**Huile des ténèbres** reste utile au niveau 60 : elle entre dans la potion de protection contre l'Ombre supérieure. Une fabrication donne deux huiles."),
            ("h2", "Vendre ou garder ?"),
            ("p", "Le 1er janvier 2027, MetaBot relevait environ **5 pièces d'argent** l'unité sur un royaume, avec près de 4 700 exemplaires en vente. C'est peu : douze herbes valent environ 60 pièces d'argent. Ramasse-la si tu es alchimiste ou si elle est sur ta route. Ne compte pas sur elle pour faire fortune, et regarde le prix de ton royaume."),
            ("h2", "Ce qu'il faut retenir"),
            ("p", "Herboristerie 120, une boucle à Colline-aux-Corbeaux ou en Désolace, et tu auras de quoi monter ton alchimie. La pelle est une jolie trouvaille pour qui aime déranger les morts, pas un outil de farm."),
            ("note", "Méthode : emplacements et quantités relevés par MetaBot à partir des données de WoW Classic, donc à confirmer dans Forever ; recettes tirées de nos données d'alchimie. L'essai de la pelle vient d'un seul joueur, en bêta : 9 herbes sur 20 n'est pas un taux. Les témoignages se contredisent sur l'expérience donnée par les goules. Correction : cet article appelait l'herbe « Mousse des tombes », son nom français en jeu est Tombeline."),
        ],
        "faq": [
            ("Où farmer la Tombeline dans WoW Forever ?", "Au cimetière de Colline-aux-Corbeaux, dans le Bois de la Pénombre, ou en Désolace. Il faut 120 en Herboristerie."),
            ("Où trouver la Graverobber's Shovel ?", "Elle figure dans le butin possible de Dextren Ward, à la Prison de Stormwind. Son taux de chute n'est pas connu."),
            ("La pelle est-elle rentable ?", "Non : environ 9 Tombelines pour au moins 38 minutes dans le seul essai publié. Trois plantes cueillies donnent davantage."),
        ],
        "links": [
            ("Guide Alchimie", "wow-forever/professions/alchemy/"),
            ("Prison de Stormwind : butin", "wow-forever/dungeons/stockade/"),
            ("Monastère écarlate : butin", "wow-forever/dungeons/scarlet-monastery/"),
            ("Tous les métiers", "wow-forever/professions/"),
        ],
    },
    "en": {
        "title": "Grave Moss in WoW Forever: where to farm it",
        "description": "Where to farm Grave Moss in WoW Forever: 7 zones compared, what the Graverobber's Shovel really yields, and the potions that need it.",
        "h1": "Grave Moss in WoW Forever: the best zones, and why the shovel is a poor farm",
        "lede": "**Grave Moss** only grows near graves, and **WoW Forever** added a weapon that digs it up: the **Graverobber's Shovel**. Tempting on paper. In practice its 20 charges take [nerf]at least 38 minutes for about 9 herbs[/nerf], the same as two or three plants picked by hand. Here is where to go instead.",
        "summary": [
            "**Best zones**: Desolace (25 spots) and Duskwood (18).",
            "**Skill needed**: Herbalism 120.",
            "**Since December 17**: most plants give twice as many herbs, rare ones aside.",
            "**The shovel**: fun, but two minutes of waiting between graves. Keep it as a weapon, not for gold.",
        ],
        "body": [
            ("h2", "Where to find Grave Moss"),
            ("p", "{item:3369|inv_misc_dust_02|Grave Moss} grows in the graveyards and haunted ruins of seven zones. A picked plant comes back elsewhere in the same zone about 5 minutes later."),
            ("table", {"head": ["Zone", "Level", "Spots", "Plants up at once", "Mounted loop"], "rows": _z(False)}),
            ("list", [
                "**Alliance**: start with Duskwood. Raven Hill Cemetery, in the west, holds most of the plants. Avoid Mor'Ladim, the level 35 elite that patrols there.",
                "**Horde**: go to Desolace. The loop is longer, but it has more plants.",
                "**If the zone is picked clean**: the Wetlands and Arathi Highlands are next to each other. Visit their small graveyards in a row.",
            ]),
            ("h2", "The Graverobber's Shovel: how it works"),
            ("p", "The {item:273817|inv_misc_shovel_01|Graverobber's Shovel} is a level 23 two-handed mace, bound when picked up. It is listed as possible loot from Dextren Ward in the Stockade, with no reliable drop rate."),
            ("list", [
                "It only works in **two places**: Raven Hill Cemetery, and the Graveyard wing of the Scarlet Monastery.",
                "Each use takes 5 seconds and spends **one of 20 charges**.",
                "Then you wait **2 minutes**.",
                "About half the time, a **level 30 ghoul** comes out of the ground.",
            ]),
            ("h2", "Shovel or picking? The math"),
            ("p", "Only one full test has been documented, in the beta: 20 charges, **9 Grave Moss and 11 ghouls**. With 2 minutes between graves, emptying the shovel takes at least 38 minutes."),
            ("table", {"head": ["Method", "Time", "Grave Moss"], "rows": [["A whole shovel", "at least 38 min", "[nerf]9[/nerf]"], ["Three picked plants", "a 6-minute loop in Duskwood", "[up]about 12[/up]"]]}),
            ("p", "MetaBot lists 2 to 6 herbs per plant, about 4 on average. **Three plants beat the entire shovel**, and three are up at once in Duskwood alone."),
            ("p", "The shovel keeps one perk: you can dig while you quest in the cemetery. Do not plan your evening around it."),
            ("h2", "What Grave Moss is for"),
            ("table", {"head": ["Alchemy recipe", "Skill needed", "Grave Moss"], "rows": _r(False)}),
            ("p", "**Shadow Oil** stays useful at level 60: it goes into the Greater Shadow Protection Potion. One craft makes two oils."),
            ("h2", "Sell it or keep it?"),
            ("p", "On January 1, 2027, MetaBot listed about **5 silver** each on one realm, with close to 4,700 for sale. That is not much: twelve herbs are worth about 60 silver. Pick it if you are an alchemist or it is on your way. Do not count on it to get rich, and check the price on your realm."),
            ("h2", "The bottom line"),
            ("p", "Herbalism 120, a loop at Raven Hill or in Desolace, and you have enough to level your alchemy. The shovel is a lovely find if you enjoy disturbing the dead, not a farming tool."),
            ("note", "Method: spots and amounts listed by MetaBot from WoW Classic data, so still to be confirmed in Forever; recipes from our own alchemy data. The shovel test comes from one player, in the beta: 9 herbs out of 20 is not a drop rate. Reports disagree on whether the ghouls give experience."),
        ],
        "faq": [
            ("Where do you farm Grave Moss in WoW Forever?", "At Raven Hill Cemetery in Duskwood, or in Desolace. You need Herbalism 120."),
            ("Where does the Graverobber's Shovel drop?", "It is listed as possible loot from Dextren Ward in the Stockade. Its drop rate is not known."),
            ("Is the shovel worth farming with?", "No: about 9 Grave Moss for at least 38 minutes in the only published test. Three picked plants give more."),
        ],
        "links": [
            ("Alchemy guide", "wow-forever/professions/alchemy/"),
            ("The Stockade: loot", "wow-forever/dungeons/stockade/"),
            ("Scarlet Monastery: loot", "wow-forever/dungeons/scarlet-monastery/"),
            ("All professions", "wow-forever/professions/"),
        ],
    },
}

REWRITES_B = {a["slug"]: a for a in (DOWN, TIER, CAMP, MOSS)}
