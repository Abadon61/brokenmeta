"""DPS ranking from the WoWSims Forever engine (2026-11-26, user decision): github.com/wowsims/forever, MIT license, credited
with a visible link. data/wow_ranking_wowsims_by_spec.json comes from site_build/wowsims_rank/ (run_requests.py + compare.py):
the best build found for each spec (max_dps.py, 2026-12-19, user decision: the highest DPS whatever the items), simulated with their CLI. Only the DPS specs switch: tanks keep our own
simulator until their presets are exported. A spec WoWSims has no complete build for (feral cat) is left out, not guessed."""
import json
from pathlib import Path

import wow_rank_ws

PROJECT = Path(__file__).resolve().parent.parent
SRC = PROJECT / "data" / "wow_ranking_wowsims_by_spec.json"
PREV = PROJECT / "data" / "wow_ranking_wowsims_prev.json"      # the previous WoWSims run, for the "what changed" block (2026-12-05)
REPO = "https://github.com/wowsims/forever"
SITE = "https://www.wowsims.com/forever/"
NOT_RANKED = set()     # 2026-12-05: WoWSims now publishes feral presets (Cat, Hybrid), so Feral is ranked again (it was left out while only the page default existed)


def load():
    return json.loads(SRC.read_text(encoding="utf-8")) if SRC.exists() else None


def load_prev():
    return json.loads(PREV.read_text(encoding="utf-8")) if PREV.exists() else None


def apply(rows, ws):
    """DPS rows with WoWSims' DPS and margin (stdev / sqrt(iterations)); the row's page becomes the spec guide."""
    by = {r["spec"]: r for r in ws["specs"]}
    out = []
    for r in rows:
        w = by.get(r["spec_id"])
        if not w or r["spec_id"] in NOT_RANKED:
            continue
        has_page = r["spec_id"] in wow_rank_ws.load()[0]          # the spec page shows the WoWSims build (wow_rank_ws), else the row opens the guide
        out.append(dict(r, dps=w["dps"], sem=round(w["stdev"] / w["iterations"] ** 0.5, 1), ws=w,
                        page_path=f"wow-forever/classement/{r['slug']}/" if has_page else r["guide_path"]))
    out.sort(key=lambda x: x["dps"], reverse=True)
    return out


def meta(ws):
    commit = (ws.get("engine_commit") or "").split()
    return {"generated": ws["generated"][:10], "fight": 180, "iters": ws["iterations"], "build": "WoWSims " + (commit[0] if commit else "")}


CREDIT = {"fr": f'Moteur de simulation : <a href="{REPO}" rel="noopener" target="_blank">WoWSims Forever</a> (licence MIT), préréglages de <a href="{SITE}" rel="noopener" target="_blank">wowsims.com</a>.',
          "en": f'Simulation engine: <a href="{REPO}" rel="noopener" target="_blank">WoWSims Forever</a> (MIT license), presets from <a href="{SITE}" rel="noopener" target="_blank">wowsims.com</a>.'}

# text overrides of wow_tierlist.TX (same placeholders); everything not listed keeps the TX text
TX = {
    "fr": {
        "desc": "Tier list DPS WoW Forever niveau 60, simulée avec le moteur WoWSims le {date} : spécialisations classées, tanks et méthode.",
        "intro": "Chaque spécialisation DPS est classée sur le meilleur build que nous ayons trouvé pour elle : équipement, enchantements, talents et race sont optimisés ensemble avec le moteur open source WoWSims Forever, raids, T1 et JcJ compris. Dès qu'un build fait mieux, il remplace le précédent. Les paliers S à D viennent de l'écart avec la meilleure spécialisation : rien n'est placé à la main.",
        "chips": ["Moteur WoWSims Forever", "Meilleur build connu", "Mise à jour le {date}"],
        "best": "Le meilleur DPS simulé aujourd'hui est {name} avec {dps} DPS ; les paliers se calculent à partir de cette valeur.",
        "quick_top": "{top_name} est la spécialisation DPS la plus forte avec le moteur WoWSims ({top_dps} DPS).",
        "choose_intro": "Ces simulations mesurent la puissance sur une cible, pas le plaisir de jeu. Voici la meilleure spécialisation de chaque style, et ce que nous ne pouvons pas encore dire.",
        "choose_dung_p": "ces simulations portent sur une cible unique, sans dégâts de zone ; le butin et les boss sont dans les",
        "tank_note": "Les tanks sont classés à la menace par seconde (TPS) par notre propre simulateur, sans palier : WoWSims ne fournit pas encore ces chiffres ici, et la survie n'est pas simulée.",
        "meth": [
            "Moteur : <a href=\"" + REPO + "\" rel=\"noopener\" target=\"_blank\">WoWSims Forever</a> (licence MIT), le simulateur open source de la communauté, lancé chez nous avec son outil en ligne de commande ({build}).",
            "Builds : rotation et buffs de raid viennent du préréglage de <a href=\"" + SITE + "\" rel=\"noopener\" target=\"_blank\">wowsims.com</a>. L'équipement, les enchantements, les talents, la race et les consommables (parmi ceux qu'on peut obtenir aujourd'hui) sont ceux qui donnent le plus de DPS dans notre recherche, en partant de tous les builds déjà mesurés, y compris ceux envoyés par des joueurs.",
            "Objets : donjons, quêtes, fabrication, réputation, marchands, JcJ jusqu'au rang 14 et les trois raids ouverts, T1 compris. Deux métiers au plus pour les objets réservés à un métier. Les raids fermés et les objets dont personne ne connaît la source restent dehors (une exception, signalée sur la fiche quand un build la porte : Thaloruun, Crown of the Wild King).",
            "Combat : {fight} secondes (à 5 s près) contre un boss de niveau 63 à Hyjal Summit (le lieu de combat des préréglages WoWSims depuis le 10 décembre 2026, qui compte pour certains flacons), {iters} combats par spécialisation ; le DPS affiché est la moyenne.",
            "Paliers : S = au moins {S} % du DPS de la meilleure spécialisation, A = {A} %, B = {B} %, C = {C} %, D = en dessous. Les tanks sont comparés entre eux, sur la menace par seconde.",
            "Limites : combat sur une cible, sans déplacements, avec la rotation du préréglage. C'est le plafond d'une spécialisation bien équipée, pas le DPS d'un personnage qui débute les raids. Un meilleur build peut encore exister : envoie-le-nous, nous le mesurerons.",
        ],
        "faq0": ("Quelle est la meilleure classe de WoW Forever au niveau 60 ?", "Avec le moteur WoWSims et le meilleur build connu de chaque spécialisation, raids et T1 compris, la plus haute est {name} ({dps} DPS). Le palier S compte : {s_list}. Le classement complet des {n} spécialisations DPS est sur cette page, avec la méthode."),
        "chg_h": "Ce qui a changé depuis le calcul précédent",
        "chg_p": "{reason}. Les écarts ci-dessous comparent ce classement au précédent ; les autres spécialisations n'ont pas bougé.",
        "chg_reason": "Blizzard a renforcé le Mage Feu et Arcanes à la maintenance du 23 décembre (Boule de feu +13 %, Explosion pyrotechnique +11 %, Brûlure +12 %, Trait de feu +9 % de dégâts de base, Projectiles des arcanes +13 %, Déflagration des arcanes +14 %, Colère des arcanes +19 %). Nous avons appliqué ces valeurs au moteur WoWSims en attendant sa mise à jour officielle, puis recherché à nouveau le meilleur build des trois spécialisations Mage",
        "chg_note": "Les tanks restent sur notre simulateur pour le moment.",
        "cond_h": "Conditions de simulation et marge d'erreur",
        "cond_p": "Chaque chiffre DPS de cette page est la moyenne de {iters} combats simulés de {fight} secondes contre un boss de niveau 63 sans type particulier, avec le moteur WoWSims et le meilleur build connu de chaque spécialisation.",
        "cond": ["Buffs et affaiblissements du boss : ceux du préréglage WoWSims de chaque spécialisation.",
                 "Consommables : les meilleurs trouvés pour chaque spécialisation, parmi ceux qu'on peut obtenir aujourd'hui.",
                 "Équipement : le meilleur trouvé, toutes sources confondues. La fiche de chaque spécialisation donne chaque pièce et sa provenance.",
                 "Marge d'erreur : chaque ligne affiche l'erreur standard de la moyenne (±). La plus grande est de ± {sem_max} DPS ; l'écart le plus serré entre deux voisines est de {gap_min} DPS ({gap_pair}). {tie}"],
        "cmp_h": "D'où viennent ces chiffres",
        "cmp_p": "Le classement DPS utilise le moteur de WoWSims Forever, le simulateur de référence de la communauté. Les builds sont les nôtres : le simulateur de wowsims.com part d'un équipement sans raid, il affiche donc des valeurs plus basses tant que tu n'y mets pas le même équipement.",
    },
    "en": {
        "desc": "WoW Forever level 60 DPS tier list, simulated with the WoWSims engine on {date}: every spec ranked, tanks and method shown.",
        "intro": "Each DPS spec is ranked on the best build we have found for it: gear, enchants, talents and race are optimised together with the open-source WoWSims Forever engine, raids, tier 1 and PvP included. As soon as a build does better, it replaces the previous one. Tiers S to D come from the gap to the best spec: nothing is placed by hand.",
        "chips": ["WoWSims Forever engine", "Best known build", "Updated {date}"],
        "best": "The highest simulated DPS today is {name} with {dps} DPS; the tiers are computed from that value.",
        "quick_top": "{top_name} is the strongest DPS spec with the WoWSims engine ({top_dps} DPS).",
        "choose_intro": "These simulations measure single-target power, not how fun a class is. Here is the best spec of each style, and what we cannot say yet.",
        "choose_dung_p": "these simulations are single target, with no area damage; loot and bosses are in the",
        "tank_note": "Tanks are ranked by threat per second (TPS) by our own simulator, with no tier letter: WoWSims numbers are not available here yet, and survivability is not simulated.",
        "meth": [
            "Engine: <a href=\"" + REPO + "\" rel=\"noopener\" target=\"_blank\">WoWSims Forever</a> (MIT license), the community's open-source simulator, run on our side with its command-line tool ({build}).",
            "Builds: rotation and raid buffs come from the <a href=\"" + SITE + "\" rel=\"noopener\" target=\"_blank\">wowsims.com</a> preset. Gear, enchants, talents, race and consumables (among those you can get today) are the ones that bring the most DPS in our search, which starts from every build measured so far, including the ones players sent us.",
            "Items: dungeons, quests, crafting, reputation, vendors, PvP up to rank 14 and the three open raids, tier 1 included. Two professions at most for profession-locked items. Closed raids and items nobody knows the source of stay out (one exception, flagged on the spec page when a build wears it: Thaloruun, Crown of the Wild King).",
            "Fight: {fight} seconds (give or take 5 s) against a level 63 boss in Hyjal Summit (where WoWSims presets fight since December 10, 2026, which matters for some flasks), {iters} fights per spec; the DPS shown is the mean.",
            "Tiers: S = at least {S}% of the best spec's DPS, A = {A}%, B = {B}%, C = {C}%, D = below. Tanks are compared with each other, on threat per second.",
            "Limits: single target, no movement, with the preset's rotation. This is the ceiling of a well-geared spec, not the DPS of a character starting raids. A better build may still exist: send it to us and we will measure it.",
        ],
        "faq0": ("What is the best class in WoW: Forever at level 60?", "With the WoWSims engine and the best known build of each spec, raids and tier 1 included, the highest is {name} ({dps} DPS). The full ranking of the {n} DPS specs is on this page, with the method."),
        "chg_h": "What changed since the previous run",
        "chg_p": "{reason}. The gaps below compare this ranking with the previous one; the other specs did not move.",
        "chg_reason": "Blizzard buffed Fire and Arcane Mage with the 23 December maintenance (Fireball +13%, Pyroblast +11%, Scorch +12%, Fire Blast +9% base damage, Arcane Missiles +13%, Arcane Blast +14%, Arcane Wrath +19%). We applied these values to the WoWSims engine until its official update, then searched again for the best build of all three Mage specs",
        "chg_note": "Tanks stay on our simulator for now.",
        "cond_h": "Simulation conditions and margin of error",
        "cond_p": "Every DPS number on this page is the mean of {iters} simulated {fight}-second fights against a level 63 boss of no particular type, with the WoWSims engine and the best known build of each spec.",
        "cond": ["Buffs and boss debuffs: those of each spec's WoWSims preset.",
                 "Consumables: the best we found for each spec, among those you can get today.",
                 "Gear: the best we found, from any source. Each spec page lists every piece and where it comes from.",
                 "Margin of error: each row shows the standard error of the mean (±). The largest is ± {sem_max} DPS; the tightest gap between two neighbours is {gap_min} DPS ({gap_pair}). {tie}"],
        "cmp_h": "Where these numbers come from",
        "cmp_p": "The DPS ranking uses the engine of WoWSims Forever, the community's reference simulator. The builds are ours: the wowsims.com simulator starts from raid-free gear, so it shows lower values until you put the same gear in.",
    },
}


def hub_tx(hx, lang):
    """The tier-list hub's texts with the DPS ranking credited to the WoWSims engine (tanks stay on our simulator)."""
    fr = lang == "fr"
    sw = (("Dans notre simulation", "Avec le moteur WoWSims"), ("dans notre simulation", "avec le moteur WoWSims")) if fr else          (("In our simulation", "With the WoWSims engine"), ("in our simulation", "with the WoWSims engine"))
    def fix(t):
        for a, b in sw:
            t = t.replace(a, b)
        return t
    return {"chips": ["Moteur WoWSims Forever (DPS)", "Recalculé le {date}"] if fr else ["WoWSims Forever engine (DPS)", "Recomputed {date}"],
            "faq": [(q, fix(a)) for q, a in hx["faq"]], "intro": fix(hx["intro"])}
