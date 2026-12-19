"""The improved builds of the spec guides and Builder Craft's talent buttons: data/wow_tuned_builds.json (wowsims_rank/tuned.py). 2026-12-19."""
import json
from pathlib import Path

import wow_craft
import wow_rank_ws

DATA = Path(__file__).resolve().parent.parent / "data"
TX = {
    "fr": {"h2": "Build optimisé : jusqu'à {v} DPS", "p": "Mêmes combats et mêmes buffs que le BiS plus bas. Nous avons déplacé les points de talent un par un et gardé ce qui monte, avant et après les raids. Le build simulé au-dessus reste la référence du classement.",
           "race": "Build {r}", "was": "{a} DPS avec les talents de référence", "gain": "+{v} DPS", "chg": "Points déplacés", "open": "Essayer dans Builder Craft", "calc": "Arbre sur Wowhead", "none": "Retiré",
           "th_h": "Variante avec Thaloruun", "th_p": "{v} DPS en {r}, avec Thaloruun, Crown of the Wild King. Sa provenance en jeu n'est pas connue, cette variante reste donc à part du BiS.",
           "ench": "Enchantements différents du BiS plus bas : puissance des sorts au cou et Agilité supérieure aux pieds.", "n": "{n} combats de 180 s par mesure. Les talents de menace, de portée ou de survie ne comptent pas dans ce calcul.", "btn": "Optimisé, {r}"},
    "en": {"h2": "Tuned build: up to {v} DPS", "p": "Same fights and same buffs as the BiS set below. We moved the talent points one at a time and kept what goes up, both before and in raid gear. The simulated build above stays the ranking's reference.",
           "race": "{r} build", "was": "{a} DPS with the reference talents", "gain": "+{v} DPS", "chg": "Points moved", "open": "Try it in Builder Craft", "calc": "Tree on Wowhead", "none": "Removed",
           "th_h": "Variant with Thaloruun", "th_p": "{v} DPS as {r}, with Thaloruun, Crown of the Wild King. Nobody knows its in-game source yet, so this variant stays out of the BiS set.",
           "ench": "Enchants that differ from the BiS set below: spell power on the neck and Greater Agility on the feet.", "n": "{n} fights of 180 s per measure. Threat, range and survival talents do not count here.", "btn": "Tuned, {r}"},
}


def load():
    f = DATA / "wow_tuned_builds.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"specs": {}}


def _race(r, lang):
    return wow_rank_ws.RACES.get(r, (r, r))[lang == "en"]


def _cells(cls, lang):
    return [[(c[1], c[4]) for c in t["cells"]] for t in json.loads((DATA / "wow_tuned_trees.json").read_text(encoding="utf-8"))[cls][lang]]


def href(sid, v):
    cls = sid.split("_")[0]
    tree = next(i for i, x in enumerate(wow_craft.SPECS[cls]) if x[1] == sid)
    gear = ",".join((f"{a}.{b}" if b else str(a)) if a else "" for a, b in v["gear"])
    return f"{wow_craft.PATH.strip('/')}/#b={cls}.{tree}~{sid}~{v['race']}~{v['talents']}~{gear}~180.1.1.1.3000"


def moves(sid, ref, new, lang):
    out = []
    for tree, a, b in zip(_cells(sid.split("_")[0], lang), *(((s.split("-") + ["", ""])[:3]) for s in (ref, new))):
        for i, (name, mx) in enumerate(tree):
            x, y = (int(s[i]) if i < len(s) else 0 for s in (a, b))
            if x != y:
                out.append({"name": name, "a": x, "b": y, "max": mx, "up": y > x})
    return sorted(out, key=lambda m: not m["up"])


def view(lang, sid):
    d, t = load(), TX[lang]
    s = d["specs"].get(sid)
    if not s:
        return None
    n = lambda v, k=1: wow_rank_ws.num(v, lang, k)
    main, side = [v for v in s["variants"] if not v["note"]], [v for v in s["variants"] if v["note"]]
    cls = sid.split("_")[0]
    return {"t": t, "h2": t["h2"].format(v=n(max(v["dps"] for v in main), 0)), "n": t["n"].format(n=n(d["iterations"], 0)), "ench": t["ench"] if sid == "shaman_enhancement" else "",
            "builds": [{"h": t["race"].format(r=_race(v["race"], lang)), "dps": n(v["dps"]), "gain": t["gain"].format(v=n(v["dps"] - v["ref_dps"])), "was": t["was"].format(a=n(v["ref_dps"])), "moves": moves(sid, s["ref"], v["talents"], lang),
                        "href": href(sid, v), "calc": f"https://www.wowhead.com/forever/talent-calc/{wow_rank_ws.WH_CLASS[cls]}/v2{v['talents']}"} for v in main],
            "side": [{"h": t["th_h"], "p": t["th_p"].format(v=n(v["dps"]), r=_race(v["race"], lang)), "href": href(sid, v)} for v in side]}


def buttons(lang, sid):
    """[[label, talents, race]] for Builder Craft's talent tab: the button sets the race too, the best talents depend on it."""
    return [[TX[lang]["btn"].format(r=_race(v["race"], lang)), v["talents"], v["race"]] for v in load()["specs"].get(sid, {"variants": []})["variants"] if not v["note"]]
