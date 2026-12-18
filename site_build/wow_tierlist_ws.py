"""DPS ranking from the WoWSims Forever engine (2026-11-26, user decision): github.com/wowsims/forever, MIT license, credited
with a visible link. data/wow_ranking_wowsims_by_spec.json comes from site_build/wowsims_rank/ (run_requests.py + compare.py):
the presets of wowsims.com/forever (Export > CLI) simulated with their CLI. Only the DPS specs switch: tanks keep our own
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


BIS = PROJECT / "data" / "wow_bis_sets.json"        # best gear found by wowsims_rank/bis_sets.py, raids and tier 1 included (2026-12-16)
TIERS = PROJECT / "data" / "wow_tier_dps.json"      # same specs with each full tier set (bis_sets.py --tiers)


def raid_rows(rows):
    """Second view of the DPS ranking (2026-12-16, user request): each spec with its best gear once the raids are open (Barrow Deeps,
    Hyjal Summit, Onyxia, tier 1 included), same engine and preset (talents, rotation, consumables), 10 000 fights. rows: apply()'s rows."""
    if not BIS.exists():
        return None, None
    b = json.loads(BIS.read_text(encoding="utf-8"))
    t = json.loads(TIERS.read_text(encoding="utf-8"))["specs"] if TIERS.exists() else {}
    out = []
    for r in rows:
        s = b["specs"].get(r["spec_id"])
        if not s or not s.get("final"):
            continue
        n1 = sum(1 for x in s["final"]["items"] if x and (b["items"].get(str(x["id"])) or {}).get("from") == "token")
        tier = t.get(r["spec_id"], {}).get("tiers", {})
        best = lambda k: max((v["dps"] for kk, v in (tier.get(k) or {}).items() if kk != "set"), default=None)
        out.append(dict(r, dps=s["final"]["dps"], sem=None, pre=s["preset"]["dps"], t1=n1, t05_dps=best("t05"), t1_dps=best("t1")))
    out.sort(key=lambda x: x["dps"], reverse=True)
    return out, {"generated": b["generated"], "iters": b["iterations"]}


def meta(ws):
    commit = (ws.get("engine_commit") or "").split()
    return {"generated": ws["generated"][:10], "fight": 180, "iters": ws["iterations"], "build": "WoWSims " + (commit[0] if commit else "")}


CREDIT = {"fr": f'Moteur de simulation : <a href="{REPO}" rel="noopener" target="_blank">WoWSims Forever</a> (licence MIT), préréglages de <a href="{SITE}" rel="noopener" target="_blank">wowsims.com</a>.',
          "en": f'Simulation engine: <a href="{REPO}" rel="noopener" target="_blank">WoWSims Forever</a> (MIT license), presets from <a href="{SITE}" rel="noopener" target="_blank">wowsims.com</a>.'}

# text overrides of wow_tierlist.TX (same placeholders); everything not listed keeps the TX text
TX = {
    "fr": {
        "desc": "Tier list DPS WoW Forever niveau 60, simulée avec le moteur WoWSims le {date} : spécialisations classées, tanks et méthode.",
        "intro": "Chaque spécialisation DPS est simulée avec le moteur open source WoWSims Forever, sur le build Pre-BiS que WoWSims propose pour elle (équipement de donjons, de quêtes et de fabrication, sans objet de raid : les raids ouvrent le 9 décembre). Les paliers S à D viennent de l'écart avec la meilleure spécialisation : rien n'est placé à la main.",
        "chips": ["Moteur WoWSims Forever", "Builds Pre-BiS", "Mise à jour le {date}"],
        "best": "Le meilleur DPS simulé aujourd'hui est {name} avec {dps} DPS ; les paliers se calculent à partir de cette valeur.",
        "quick_top": "{top_name} est la spécialisation DPS la plus forte avec le moteur WoWSims ({top_dps} DPS).",
        "choose_intro": "Ces simulations mesurent la puissance sur une cible, pas le plaisir de jeu. Voici la meilleure spécialisation de chaque style, et ce que nous ne pouvons pas encore dire.",
        "choose_dung_p": "ces simulations portent sur une cible unique, sans dégâts de zone ; le butin et les boss sont dans les",
        "tank_note": "Les tanks sont classés à la menace par seconde (TPS) par notre propre simulateur, sans palier : WoWSims ne fournit pas encore ces chiffres ici, et la survie n'est pas simulée.",
        "meth": [
            "Moteur : <a href=\"" + REPO + "\" rel=\"noopener\" target=\"_blank\">WoWSims Forever</a> (licence MIT), le simulateur open source de la communauté, lancé chez nous avec son outil en ligne de commande ({build}).",
            "Builds : pour chaque spécialisation, le préréglage « Pre-BiS » de <a href=\"" + SITE + "\" rel=\"noopener\" target=\"_blank\">wowsims.com</a> (équipement, talents, rotation, consommables et buffs de raid), tel que leur site l'exporte. Quand une spécialisation a plusieurs préréglages, le plus fort est retenu.",
            "Combat : {fight} secondes (à 5 s près) contre un boss de niveau 63 à Hyjal Summit (le lieu de combat des préréglages WoWSims depuis le 10 décembre 2026, qui compte pour certains flacons), {iters} combats par spécialisation ; le DPS affiché est la moyenne.",
            "Paliers : S = au moins {S} % du DPS de la meilleure spécialisation, A = {A} %, B = {B} %, C = {C} %, D = en dessous. Les tanks sont comparés entre eux, sur la menace par seconde.",
            "Limites : les builds restent Pre-BiS, donc quasiment sans objet de raid (seul le Guerrier en porte un, une ceinture), et le combat se fait sur une cible sans déplacements. Le classement bougera quand WoWSims publiera des builds avec le butin des raids ouverts le 9 décembre.",
        ],
        "faq0": ("Quelle est la meilleure classe de WoW Forever au niveau 60 ?", "Avec le moteur WoWSims et les builds Pre-BiS, la spécialisation DPS la plus haute est {name} ({dps} DPS). Le palier S compte : {s_list}. Le classement complet des {n} spécialisations DPS est sur cette page, avec la méthode."),
        "chg_h": "Ce qui a changé depuis le calcul précédent",
        "chg_p": "{reason}. Les écarts ci-dessous comparent ce calcul au précédent, fait avec le même moteur WoWSims.",
        "chg_reason": "Correctifs des 8 et 9 décembre 2026 : les auto-attaques des familiers du Chasseur et du Démoniste baissent de 17 % dans les données du jeu (Blizzard annonçait 20 %), en plus des mises à jour de WoWSims au 11 décembre (préréglages simulés à Hyjal Summit avec leur meilleur flacon, rotations du Chasseur revues)",
        "chg_note": "Les tanks restent sur notre simulateur pour le moment.",
        "cond_h": "Conditions de simulation et marge d'erreur",
        "cond_p": "Chaque chiffre DPS de cette page est la moyenne de {iters} combats simulés de {fight} secondes contre un boss de niveau 63, avec le moteur WoWSims et le build Pre-BiS de chaque spécialisation.",
        "cond": ["Buffs, affaiblissements du boss et consommables : ceux du préréglage WoWSims de chaque spécialisation.",
                 "Équipement : le préréglage « Pre-BiS » de WoWSims (donjons, quêtes, fabrication), sans objet de raid.",
                 "Marge d'erreur : chaque ligne affiche l'erreur standard de la moyenne (±). La plus grande est de ± {sem_max} DPS ; l'écart le plus serré entre deux voisines est de {gap_min} DPS ({gap_pair}). {tie}"],
        "cmp_h": "D'où viennent ces chiffres",
        "cmp_p": "Le classement DPS utilise le moteur de WoWSims Forever, le simulateur de référence de la communauté, avec les builds qu'il propose. Notre ancien moteur incluait des objets de raid et donnait d'autres valeurs : les chiffres ne se comparent pas d'une version à l'autre.",
    },
    "en": {
        "desc": "WoW Forever level 60 DPS tier list, simulated with the WoWSims engine on {date}: every spec ranked, tanks and method shown.",
        "intro": "Each DPS spec is simulated with the open-source WoWSims Forever engine, on the Pre-BiS build WoWSims offers for it (dungeon, quest and crafted gear, no raid items: raids open on December 9). Tiers S to D come from the gap to the best spec: nothing is placed by hand.",
        "chips": ["WoWSims Forever engine", "Pre-BiS builds", "Updated {date}"],
        "best": "The highest simulated DPS today is {name} with {dps} DPS; the tiers are computed from that value.",
        "quick_top": "{top_name} is the strongest DPS spec with the WoWSims engine ({top_dps} DPS).",
        "choose_intro": "These simulations measure single-target power, not how fun a class is. Here is the best spec of each style, and what we cannot say yet.",
        "choose_dung_p": "these simulations are single target, with no area damage; loot and bosses are in the",
        "tank_note": "Tanks are ranked by threat per second (TPS) by our own simulator, with no tier letter: WoWSims numbers are not available here yet, and survivability is not simulated.",
        "meth": [
            "Engine: <a href=\"" + REPO + "\" rel=\"noopener\" target=\"_blank\">WoWSims Forever</a> (MIT license), the community's open-source simulator, run on our side with its command-line tool ({build}).",
            "Builds: for each spec, the \"Pre-BiS\" preset of <a href=\"" + SITE + "\" rel=\"noopener\" target=\"_blank\">wowsims.com</a> (gear, talents, rotation, consumables and raid buffs), as their site exports it. When a spec has several presets, the strongest one is kept.",
            "Fight: {fight} seconds (give or take 5 s) against a level 63 boss in Hyjal Summit (where WoWSims presets fight since December 10, 2026, which matters for some flasks), {iters} fights per spec; the DPS shown is the mean.",
            "Tiers: S = at least {S}% of the best spec's DPS, A = {A}%, B = {B}%, C = {C}%, D = below. Tanks are compared with each other, on threat per second.",
            "Limits: the builds are still Pre-BiS, so almost no raid items (only the Warrior wears one, a belt), and the fight is single target with no movement. The ranking will move when WoWSims publishes builds with loot from the raids that opened on December 9.",
        ],
        "faq0": ("What is the best class in WoW: Forever at level 60?", "With the WoWSims engine and Pre-BiS builds, the highest DPS spec is {name} ({dps} DPS). The full ranking of the {n} DPS specs is on this page, with the method."),
        "chg_h": "What changed since the previous run",
        "chg_p": "{reason}. The gaps below compare this run with the previous one, made with the same WoWSims engine.",
        "chg_reason": "Hotfixes of December 8 and 9, 2026: Hunter and Warlock pet auto attacks drop by 17% in the game data (Blizzard announced 20%), plus WoWSims updates up to December 11 (presets simulated in Hyjal Summit with their best flask, reworked Hunter rotations)",
        "chg_note": "Tanks stay on our simulator for now.",
        "cond_h": "Simulation conditions and margin of error",
        "cond_p": "Every DPS number on this page is the mean of {iters} simulated {fight}-second fights against a level 63 boss, with the WoWSims engine and each spec's Pre-BiS build.",
        "cond": ["Buffs, boss debuffs and consumables: those of each spec's WoWSims preset.",
                 "Gear: WoWSims' \"Pre-BiS\" preset (dungeons, quests, crafting), no raid items.",
                 "Margin of error: each row shows the standard error of the mean (±). The largest is ± {sem_max} DPS; the tightest gap between two neighbours is {gap_min} DPS ({gap_pair}). {tie}"],
        "cmp_h": "Where these numbers come from",
        "cmp_p": "The DPS ranking uses the engine of WoWSims Forever, the community's reference simulator, with the builds it offers. Our former engine included raid items and gave other values: the numbers do not compare from one version to the other.",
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


# texts of the "with raids and tier 1" view of the DPS ranking (2026-12-16)
RAID_TX = {
    "fr": {"tab_pre": "Sans raid (Pre-BiS)", "tab_raid": "Avec raids et T1",
           "p_pre": "Équipement Pre-BiS de WoWSims : donjons, quêtes et fabrication, sans objet de raid.",
           "p_raid": "Meilleur équipement trouvé par notre optimiseur parmi les donjons, quêtes, fabrication, réputation et les trois raids ouverts (Barrow Deeps, Hyjal Summit, Repaire d'Onyxia), pièces T1 comprises, avec les statistiques des correctifs des 14 et 15 décembre. Même moteur, mêmes talents, rotation et consommables que l'autre onglet ; {iters} combats par spécialisation, calcul du {date}.",
           "col_pre": "sans raid", "t1": "{n} pièces T1",
           "note": "Le gain vient surtout des objets de raid et du bonus T1. Le détail des pièces est dans le guide de chaque spécialisation ; la comparaison T0, T0.5 et T1 est sur la page des sets de classe."},
    "en": {"tab_pre": "No raid (Pre-BiS)", "tab_raid": "With raids and T1",
           "p_pre": "WoWSims Pre-BiS gear: dungeons, quests and crafting, no raid item.",
           "p_raid": "Best gear our optimizer finds among dungeons, quests, crafting, reputation and the three open raids (Barrow Deeps, Hyjal Summit, Onyxia's Lair), tier 1 pieces included, with the stats of the 14 and 15 December hotfixes. Same engine, talents, rotation and consumables as the other tab; {iters} fights per spec, computed on {date}.",
           "col_pre": "no raid", "t1": "{n} T1 pieces",
           "note": "Most of the gain comes from raid items and the tier 1 bonus. Every spec guide lists the pieces; the class sets page compares T0, T0.5 and T1."},
}
