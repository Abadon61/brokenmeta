"""'Which race?' of one spec: the box of every spec guide and the tables of the /wow-forever/races/ pages (2026-12-12).
Data: data/wow_races_wowsims.json (wowsims_rank/races.py): every playable race simulated with the WoWSims Forever engine on the guide's build; tanks in threat;
healers: no simulation exists, the output of one spell is calculated here from the engine's character sheet, and the texts say so."""
import json
from functools import lru_cache
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
FILE = PROJECT / "data" / "wow_races_wowsims.json"
# guide (class, spec) -> simulated spec(s)
GUIDE = {("warrior", "fury"): ["warrior_fury"], ("warrior", "arms"): ["warrior_arms"], ("warrior", "protection"): ["warrior_protection"],
         ("paladin", "retribution"): ["paladin_retribution"], ("paladin", "protection"): ["paladin_protection"],
         ("hunter", "beast-mastery"): ["hunter_beastmastery"], ("hunter", "marksmanship"): ["hunter_marksmanship"], ("hunter", "survival"): ["hunter_melee"],
         ("rogue", "assassination"): ["rogue_assassination"], ("rogue", "combat"): ["rogue_combat"], ("rogue", "subtlety"): ["rogue_subtlety"],
         ("priest", "shadow"): ["priest_shadow"], ("shaman", "elemental"): ["shaman_elemental"], ("shaman", "enhancement"): ["shaman_enhancement"],
         ("mage", "arcane"): ["mage_arcane"], ("mage", "fire"): ["mage_fire"], ("mage", "frost"): ["mage_frost"],
         ("warlock", "affliction"): ["warlock_affliction"], ("warlock", "demonology"): ["warlock_demonology"], ("warlock", "destruction"): ["warlock_destruction"],
         ("druid", "balance"): ["druid_balance"], ("druid", "feral-combat"): ["druid_feral", "druid_bear"]}
# racials the engine applies to the numbers against a boss; ACTIVE: cast by the rotation, {spell: what races.py counted}
COUNTED = {20597, 20598, 20572, 9000001, 9000002, 1259799, 1260189, 1260201, 20591, 1259803, 1259802, 1259812, 1259821, 1259823, 1259817, 1259813, 20554, 1259710}
COUNTED_HEAL = {20597, 20572, 1259799, 1259823, 20554, 1259710}
ACTIVE = {20572, 20554, 1259799, 1259812, 1259813, 1259817, 1259821, 1259823}
# healers: the single-target heal with a cast time that the guide's table lists, from healing60.json (base, coefficient, cast)
HEAL = {"paladin": ("Holy Light", "Lumière sacrée"), "priest": ("Greater Heal", "Soins supérieurs"), "shaman": ("Healing Wave", "Vague de soins"), "druid": ("Healing Touch", "Toucher guérisseur")}
SIGMA = 2.0

TX = {
    "fr": {
        "nav": "Quelle race", "h2": "Quelle race choisir pour un {cls} {spec} ?",
        "p_dps": "Nous avons rejoué le build de ce guide avec les {n} races qui peuvent être {cls} : même équipement, mêmes talents, même rotation, seule la race change.",
        "p_tank": "Nous avons joué le préréglage {cls} {spec} de WoWSims avec les {n} races possibles : même équipement, mêmes talents, même rotation, seule la race change. Cet équipement n'est pas celui de ce guide, seuls les écarts entre races comptent.",
        "p_heal": "Aucun simulateur ne sait encore jouer un soigneur dans WoW Forever. Nous avons donc calculé le débit de {spell} pour les {n} races possibles, avec la liste BiS de Wowhead : ce n'est pas une simulation de combat.",
        "ally": "Alliance", "horde": "Horde", "best": "Première du classement", "first": "N°1", "tie": "À égalité avec {r}", "behind": "{d} derrière la première",
        "why": "Ce qui compte", "none": "Aucun racial qui change ce chiffre",
        "gap": "Écart entre la première et la dernière race : {pct}{abs}.", "gap_abs": " ({v} {u})",
        "small": "C'est peu : moins de 1 %. Prenez la race qui vous plaît.", "mid": "L'écart existe, mais il reste faible à côté de l'équipement et de la rotation.",
        "axis": "Écart avec la meilleure race", "mana": "mana", "eq": "à égalité",
        "unused": "{s} n'est jamais lancé par cette rotation : le chiffre du {r} est donc un minimum.",
        "preset": "Le DPS affiché en haut de ce guide est celui du préréglage, joué en {r}.",
        "tank": "Pour un tank, le chiffre mesure la menace par seconde, pas la survie : la santé en plus du Tauren et la Forme de pierre du Nain n'y sont pas comptées.",
        "method": "Méthode et limites", "cat": "Chat (DPS)", "bear": "Ours (menace)",
        "m_sim": "Moteur <a class=\"wg-link\" href=\"https://github.com/wowsims/forever\" rel=\"noopener nofollow\" target=\"_blank\">WoWSims Forever</a> (licence MIT, version {commit}) : {iters} combats de {fight} s par race contre un boss de niveau 63, calculés le {date}. Marge d'erreur : ± {err} %. Deux races sont dites à égalité quand leur écart tient dans cette marge.",
        "m_stats": "Le moteur applique les caractéristiques de base de chaque race et ses raciaux, y compris ceux qui se déclenchent à la main (Fureur sanguinaire, Berserker, Lumière d'Élune, Eurêka !), lancés par la rotation.",
        "m_not": "Ne comptent pas ici : les raciaux de survie, de déplacement ou de métier, et les bonus contre les bêtes ou les élémentaires, car la cible est un boss sans ce type. Avec un autre équipement, l'ordre des races proches peut changer.",
        "m_heal": "Calcul : soin moyen de {spell} (valeurs du client, puissance de soin, critique et hâte lues sur la fiche de personnage du moteur WoWSims pour chaque race), divisé par son temps d'incantation. Les raciaux à activer sont étalés sur un combat de {fight} s. Les talents ne sont pas comptés ; la régénération non plus.",
        "m_mana": "Le mana affiché est le total au début du combat. L'Humain gagne aussi 10 % d'Esprit et l'Éolide de l'Alliance récupère plus de mana avec Read Leyline : utile sur les combats longs, mais absent du débit.",
        "all": "Tous les raciaux du {cls}", "qa": "{a}. {h}. L'écart entre la première et la dernière race est de {gap}{how}.", "how_heal": " (débit de soin calculé, pas simulé)", "how_tps": " de menace", "how_dps": " de DPS", "qa_side": "{side} : {r}",
    },
    "en": {
        "nav": "Which race", "h2": "Which race for a {spec} {cls}?",
        "p_dps": "We replayed this guide's build with the {n} races that can be a {cls}: same gear, same talents, same rotation, only the race changes.",
        "p_tank": "We played WoWSims' {spec} {cls} preset with the {n} possible races: same gear, same talents, same rotation, only the race changes. That gear is not this guide's, only the gaps between races matter.",
        "p_heal": "No simulator can play a healer in WoW Forever yet. So we calculated the output of {spell} for the {n} possible races with Wowhead's BiS list: this is not a fight simulation.",
        "ally": "Alliance", "horde": "Horde", "best": "First overall", "first": "#1", "tie": "Tied with {r}", "behind": "{d} behind the first",
        "why": "What counts", "none": "No racial that changes this number",
        "gap": "Gap between the first and the last race: {pct}{abs}.", "gap_abs": " ({v} {u})",
        "small": "That is small: under 1%. Pick the race you like.", "mid": "The gap is real, but it stays small next to gear and rotation.",
        "axis": "Gap with the best race", "mana": "mana", "eq": "tied",
        "unused": "This rotation never casts {s}: the {r} number is therefore a minimum.",
        "preset": "The DPS at the top of this guide is the preset's, played as {r}.",
        "tank": "For a tank, the number measures threat per second, not survival: the Tauren's extra health and the Dwarf's Stoneform are not counted.",
        "method": "Method and limits", "cat": "Cat (DPS)", "bear": "Bear (threat)",
        "m_sim": "<a class=\"wg-link\" href=\"https://github.com/wowsims/forever\" rel=\"noopener nofollow\" target=\"_blank\">WoWSims Forever</a> engine (MIT license, version {commit}): {iters} fights of {fight} s per race against a level 63 boss, run on {date}. Error margin: ± {err}%. Two races are called tied when their gap fits in that margin.",
        "m_stats": "The engine applies each race's base stats and its racials, including the ones you press (Blood Fury, Berserking, Elune's Light, Eureka!), cast by the rotation.",
        "m_not": "Not counted here: survival, movement and profession racials, and the bonuses against Beasts or Elementals, because the target is a boss without that type. With other gear, the order of close races can change.",
        "m_heal": "Calculation: average heal of {spell} (client values, healing power, crit and haste read from the WoWSims engine's character sheet for each race), divided by its cast time. Racials you press are spread over a {fight} s fight. Talents are not counted, nor is regeneration.",
        "m_mana": "The mana shown is the total at the start of the fight. Humans also gain 10% Spirit and the Alliance Skyborne restores more mana with Read Leyline: useful in long fights, but not part of the output.",
        "all": "All {cls} racials", "qa": "{a}. {h}. The gap between the first and the last race is {gap}{how}.", "how_heal": " (calculated healing output, not simulated)", "how_tps": " of threat", "how_dps": " of DPS", "qa_side": "{side}: {r}",
    },
}


def available():
    return FILE.exists()


@lru_cache(None)
def load():
    return json.loads(FILE.read_text(encoding="utf-8"))


def _num(v, lang, d=0):
    s = f"{v:,.{d}f}"
    return s.replace(",", " ").replace(".", ",") if lang == "fr" else s


def _pct(v, lang, d=1):
    return _num(v, lang, d) + (" %" if lang == "fr" else "%")


def _heal_rows(cls_id, guide_spec):
    """Output of the class's main heal per race: (base + coeff x healing power) x (1 + crit / 2) x haste / cast, the pressed racials averaged over the fight."""
    sp = next(s for s in json.loads((PROJECT / "data" / "wow_guides" / "healing60.json").read_text(encoding="utf-8"))["classes"][cls_id]["spells"] if s["name"] == HEAL[cls_id][0])
    d, T = load(), load()["fightLen"]
    rows = []
    for s in d["healers"][f"{cls_id}/{guide_spec}"]:
        def hps(hp=1.0, crit=0.0, haste=1.0, dmg=1.0):
            return (sp["direct"]["base"] + sp["direct"]["coeff"] * s["heal"] * hp) * (1 + (s["crit"] + crit) / 200) * s["cast_mult"] * haste * dmg / sp["cast"]
        use = {"orc": (30, {"hp": 1.1}), "troll": (15, {"haste": 1.1}), "nightelf": (15, {"crit": 10}), "gnome": (16, {"dmg": 1.1})}.get(s["race"])   # seconds active: 2 min cooldowns fit twice, 3 min once
        v = hps() if not use else (hps() * (T - use[0]) + hps(**use[1]) * use[0]) / T
        rows.append({"race": s["race"], "mean": v, "sem": 0.0, "mana": s["mana"], "racial_casts": {}})
    return sorted(rows, key=lambda r: -r["mean"])


def table(lang, cls_id, rows, races, heal=False):
    """Rows ready to draw. races: key -> {name, faction, icon, spells} (wow_racepick.race_table)."""
    top = rows[0]
    out = []
    for r in rows:
        rc = races[r["race"]]
        delta = 100 * (r["mean"] / top["mean"] - 1)
        err = 100 * (r["sem"] ** 2 + top["sem"] ** 2) ** .5 / top["mean"]
        why = [s for s in rc["spells"] if s["id"] in (COUNTED_HEAL if heal else COUNTED) and not (s["id"] == 20598 and cls_id in ("warrior", "rogue"))]
        unused = [s["name"] for s in why if not heal and s["id"] in ACTIVE and r["racial_casts"].get(str(s["id"]), 0) < .5]
        out.append({"race": r["race"], "name": rc["name"], "icon": rc["icon"], "faction": rc["faction"], "mean": r["mean"], "delta": delta, "err": err,
                    "equiv": delta >= -max(SIGMA * err, .05), "why": why, "unused": unused, "mana": r.get("mana")})
    worst = max(.5, -out[-1]["delta"])
    scale = next(s for s in (.5, 1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 15, 20) if s >= worst)
    for o in out:
        o["pos"] = round(100 * (1 + o["delta"] / scale), 2)
        o["d_txt"] = "0" if abs(o["delta"]) < .005 else "−" + _pct(abs(o["delta"]), lang, 2)
        o["v_txt"] = _num(o["mean"], lang)
    return out, scale


def guide_box(lang, cls, spec, races, date_txt, preset_race_dps=True):
    """The box of one guide, or None. cls / spec: wt_classes entries; races: wow_racepick.race_table(lang, cls)."""
    if not available():
        return None
    d, t = load(), TX[lang]
    cid, gid = cls["id"], spec["id"]
    heal = f"{cid}/{gid}" in d["healers"]
    ids = [None] if heal else [s for s in GUIDE.get((cid, gid), []) if s in d["specs"]]
    if not ids:
        return None
    spell = HEAL[cid][0 if lang == "en" else 1] if heal else ""
    f = {"cls": cls["name"][lang], "spec": spec["name"][lang], "n": len(races), "spell": spell}
    blocks = []
    for sid in ids:
        src = _heal_rows(cid, gid) if heal else d["specs"][sid]["rows"]
        unit = "HPS" if heal else d["specs"][sid]["unit"]
        rows, scale = table(lang, cid, src, races, heal)
        picks = []
        for fac in ("alliance", "horde"):
            own = [r for r in rows if r["faction"] == fac]
            if not own:
                continue
            b = own[0]
            lim = max(SIGMA * 1.4143 * 100 * src[0]["sem"] / src[0]["mean"], .05)
            ties = [r["name"] for r in own[1:] if b["delta"] - r["delta"] <= lim]
            picks.append({"fac": fac, "side": t["ally" if fac == "alliance" else "horde"], "r": b, "tie": t["tie"].format(r=", ".join(ties)) if ties else None, "ties": ties,
                          "state": t["best"] if b is rows[0] else (t["eq"] if b["equiv"] else t["behind"].format(d=_pct(-b["delta"], lang, 2)))})
        gap = -rows[-1]["delta"]
        show_abs = unit == "DPS"
        notes = [t["unused"].format(s=s, r=r["name"]) for r in rows for s in r["unused"]]
        if unit == "DPS":
            notes.append(t["preset"].format(r=races[d["specs"][sid]["preset_race"]]["name"]))
        if unit == "TPS":
            notes.append(t["tank"])
        blocks.append({"label": (t["cat"] if sid == "druid_feral" else t["bear"]) if len(ids) > 1 else None, "unit": unit, "rows": rows, "scale": _pct(scale, lang, 0 if scale == int(scale) else 1), "half": _pct(scale / 2, lang, 0 if scale / 2 == int(scale / 2) else 2 if scale / 2 * 10 % 1 else 1),
                       "picks": picks, "show_val": unit != "TPS", "mana": heal and cid != "warrior",
                       "gap": t["gap"].format(pct=_pct(gap, lang, 2), abs=t["gap_abs"].format(v=_num(rows[0]["mean"] - rows[-1]["mean"], lang), u=unit) if show_abs else "") + " " + t["small" if gap < 1 else "mid"], "gap_pct": _pct(gap, lang, 2), "notes": notes})
    err = max(100 * r["sem"] / r["mean"] for s in ids if s for r in d["specs"][s]["rows"]) if not heal else 0
    mf = {"commit": d["engine_commit"].split()[0], "iters": _num(d["iterations"], lang), "fight": d["fightLen"], "date": date_txt, "err": _num(err, lang, 2), "spell": spell}
    side = lambda p: t["qa_side"].format(side=p["side"], r=", ".join([p["r"]["name"]] + p["ties"]))
    b0 = blocks[0]
    return {"t": t, "h2": t["h2"].format(**f), "p": t["p_heal" if heal else "p_tank" if blocks[0]["unit"] == "TPS" else "p_dps"].format(**f), "blocks": blocks, "heal": heal,
            "method": [m.format(**mf) for m in ([t["m_heal"], t["m_mana"]] if heal else [t["m_sim"], t["m_stats"], t["m_not"]])], "all": t["all"].format(**f), "href": f"wow-forever/races/{cid}/",
            "qa": t["qa"].format(a=side(b0["picks"][0]), h=side(b0["picks"][1]), gap=b0["gap_pct"], how=t["how_" + {"HPS": "heal", "TPS": "tps", "DPS": "dps"}[b0["unit"]]]) if len(b0["picks"]) == 2 else None}
