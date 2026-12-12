"""Texts of the 'Which race?' pages (see wow_racepick.py)."""


def finish(lang, cls, rp, guides):
    """Texts that depend on the numbers: method, FAQ, links."""
    tx = TX[lang]
    s = rp["meta"]
    rp["method"] = [m.format(fight=s["fight"], iters=s["iters"], build=s["build"]) for m in tx["method"]]
    faq = []
    for sp in rp["specs"]:
        if sp["tank"]:
            continue
        eq = [l["name"] for l in sp["lines"] if l["equiv"]]
        worst = sp["lines"][-1]
        gap = f"{abs(worst['delta']):.1f}".replace(".", ",") if lang == "fr" else f"{abs(worst['delta']):.1f}"
        if len(eq) == len(sp["lines"]):
            ans = tx["faq_equal"].format(spec=sp["name"], cls=cls["name"][lang])
        else:
            ans = tx["faq_best"].format(spec=sp["name"], cls=cls["name"][lang], best=", ".join(eq), worst=worst["name"], gap=gap)
        faq.append((tx["faq_q"].format(spec=sp["name"], cls=cls["name"][lang]), ans))
    faq.append((tx["faq_q2"], tx["faq_a2"]))
    rp["faq"] = faq
    rp["guides"] = guides
    return rp


TX = {
    "fr": {
        "title": "Meilleure race {cls} WoW Forever : racials et DPS", "desc": "Quelle race jouer pour un {cls} dans WoW: Forever : racials lus dans le client bêta et écart de DPS simulé entre les {n} races possibles.",
        "kicker": "QUELLE RACE CHOISIR", "h1": "Quelle race choisir pour un {cls} dans WoW: Forever ?",
        "intro": "Le {cls} peut être joué par {n} races. Pour chacune, voici ses capacités raciales telles que le client de la bêta les décrit et, pour les spécialisations simulées, l'écart de DPS que ces racials entraînent par rapport à la meilleure race.",
        "chips": ["{n} races possibles", "Racials : client bêta", "Simulateur niveau 60", "Mis à jour le {date}"],
        "verdict_h": "Quelle race fait le plus de dégâts ?", "verdict_p": "Pour chaque spécialisation simulée : l'écart avec la meilleure race, sur le build de notre guide. Les caractéristiques de base et les raciaux de chaque race comptent.",
        "col_race": "Race", "col_racials": "Écart de DPS (± erreur)", "best_tag": "Meilleure", "equiv_tag": "Équivalente", "tank_hint": "menace par seconde", "never_hint": "racial actif non lancé par la rotation simulée",
        "table_note": "« Équivalente » : l'écart avec la meilleure race est dans la marge d'erreur de la simulation. Les raciaux de survie, de déplacement et de métier ne changent pas ces chiffres ; ils sont listés plus bas.",
        "method_h": "Méthode et limites", "method": [
            "Chaque spécialisation est jouée avec le build de son guide (équipement, talents, consommables, rotation) par toutes ses races possibles : {fight} secondes contre un boss de niveau 63, {iters} combats par race.",
            "Moteur : <a class=\"wg-link\" href=\"https://github.com/wowsims/forever\" rel=\"noopener nofollow\" target=\"_blank\">WoWSims Forever</a> (licence MIT). Il applique les caractéristiques de base de chaque race et ses raciaux, y compris les ajustements annoncés par Blizzard les 26 et 27 octobre 2026. Les raciaux à activer sont lancés par la rotation.",
            "Ne comptent pas : les bonus contre les bêtes et les élémentaires (le boss simulé n'est ni l'un ni l'autre), la survie, les déplacements et les métiers. Pour les tanks, le chiffre mesure la menace.",
            "Les soigneurs n'ont pas de simulation : leur guide donne un calcul du débit de soin par race.",
        ],
        "races_h": "Les races du {cls} et leurs racials", "races_p": "Les descriptions viennent du client de la bêta. L'étiquette indique si la simulation en tient compte.",
        "tags": {"sim": "simulé", "dmg": "dégâts, non simulé", "util": "utilité, sans effet sur le DPS"}, "dur": "Durée", "cd": "Recharge",
        "fac": {"alliance": "Alliance", "horde": "Horde"},
        "faq_h": "Questions fréquentes", "faq_q": "Quelle est la meilleure race pour un {cls} {spec} dans WoW: Forever ?",
        "faq_best": "Dans notre simulation, {best} donne le plus de DPS au {cls} {spec} avec ses racials ; la race la moins bien placée, {worst}, est environ {gap} % derrière. Ces écarts sont petits : jouez plutôt la race que vous préférez si vous ne visez pas le dernier pourcent.",
        "faq_equal": "Dans notre simulation, aucune race ne se détache nettement pour le {cls} {spec} : les écarts sont dans la marge d'erreur.",
        "faq_q2": "Peut-on choisir n'importe quelle race ?", "faq_a2": "Non : les combinaisons race et classe viennent du client de la bêta. Les races Alliance et Horde ne se mélangent pas, et les skyborne ont leurs propres classes.",
        "links_h": "Pour aller plus loin", "l_tier": "Tier list niveau 60", "l_talents": "Talents du {cls}", "l_sim": "Simulateur DPS", "l_hub": "Toutes les classes",
        "hub_title": "Quelle race choisir dans WoW Forever : toutes les classes", "hub_desc": "Quelle race jouer dans WoW: Forever : classes possibles, racials du client bêta et écart de DPS simulé pour chaque classe.",
        "hub_classes": "Choisissez votre classe", "hub_n": "{n} races possibles", "hub_note": "Pour chaque spécialisation simulée, les races à égalité en tête du classement de DPS (écart dans la marge d'erreur) sont listées. Les écarts sont petits : consultez la page de la classe pour le détail et les limites.", "hub_h1": "Quelle race choisir dans WoW: Forever ?", "hub_intro": "Choisissez votre classe pour voir ses races possibles, leurs capacités raciales et l'écart de DPS simulé.",
    },
    "en": {
        "title": "Best {cls} race in WoW Forever: racials and DPS", "desc": "Which race to play as a {cls} in WoW: Forever: racials read from the beta client and the simulated DPS gap between the {n} possible races.",
        "kicker": "WHICH RACE TO PICK", "h1": "Which race should a {cls} pick in WoW: Forever?",
        "intro": "The {cls} can be played by {n} races. For each one, here are its racial abilities as the beta client describes them and, for the simulated specs, the DPS gap these racials create against the best race.",
        "chips": ["{n} possible races", "Racials: beta client", "Level 60 simulator", "Updated {date}"],
        "verdict_h": "Which race deals the most damage?", "verdict_p": "For each simulated spec: the gap with the best race, on our guide's build. Each race's base stats and racials both count.",
        "col_race": "Race", "col_racials": "DPS gap (± error)", "best_tag": "Best", "equiv_tag": "Equivalent", "tank_hint": "threat per second", "never_hint": "active racial not cast by the simulated rotation",
        "table_note": "\"Equivalent\": the gap with the best race is within the simulation's error margin. Survival, movement and profession racials do not change these numbers; they are listed below.",
        "method_h": "Method and limits", "method": [
            "Each spec is played with its guide's build (gear, talents, consumables, rotation) by every race it can be: {fight} seconds against a level 63 boss, {iters} fights per race.",
            "Engine: <a class=\"wg-link\" href=\"https://github.com/wowsims/forever\" rel=\"noopener nofollow\" target=\"_blank\">WoWSims Forever</a> (MIT license). It applies each race's base stats and racials, including the changes Blizzard announced on October 26 and 27, 2026. Racials you press are cast by the rotation.",
            "Not counted: the bonuses against Beasts and Elementals (the simulated boss is neither), survival, movement and professions. For tanks, the number measures threat.",
            "Healers have no simulation: their guide gives a calculated healing output per race.",
        ],
        "races_h": "{cls} races and their racials", "races_p": "The descriptions come from the beta client. The label says whether the simulation accounts for them.",
        "tags": {"sim": "simulated", "dmg": "damage, not simulated", "util": "utility, no effect on DPS"}, "dur": "Duration", "cd": "Cooldown",
        "fac": {"alliance": "Alliance", "horde": "Horde"},
        "faq_h": "Frequently asked questions", "faq_q": "What is the best race for a {spec} {cls} in WoW: Forever?",
        "faq_best": "In our simulation, {best} deals the most DPS as a {spec} {cls} with its racials; the lowest-placed race, {worst}, is about {gap}% behind. These gaps are small: play the race you prefer unless you chase the last percent.",
        "faq_equal": "In our simulation no race stands out for the {spec} {cls}: the gaps are within the error margin.",
        "faq_q2": "Can I pick any race?", "faq_a2": "No: the race and class combinations come from the beta client. Alliance and Horde races do not mix, and the Skyborne have their own classes.",
        "links_h": "Go further", "l_tier": "Level 60 tier list", "l_talents": "{cls} talents", "l_sim": "DPS simulator", "l_hub": "All classes",
        "hub_title": "Which race to pick in WoW Forever: all classes", "hub_desc": "Which race to play in WoW: Forever: possible classes, beta client racials and the simulated DPS gap for each class.",
        "hub_classes": "Pick your class", "hub_n": "{n} possible races", "hub_note": "For each simulated spec, the races tied at the top of the DPS ranking (gap within the error margin) are listed. The gaps are small: see the class page for the detail and the limits.", "hub_h1": "Which race should you pick in WoW: Forever?", "hub_intro": "Pick your class to see its possible races, their racial abilities and the simulated DPS gap.",
    },
}
