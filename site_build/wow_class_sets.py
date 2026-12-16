"""Class sets of WoW: Forever: tier 0 (dungeon set), tier 0.5 (upgraded dungeon set) and tier 1 (first raid set). 2026-12-14, user request: one section with the look and the bonuses of every class.
Data: data/wow_items/class_sets.json (class_sets_fetch.py), data/wow_tier_dps.json (wowsims_rank/bis_sets.py --tiers), pictures in assets_src/class_sets (class_sets_render.py, our own 3D viewer).
Where the tier 1 tokens drop: Wowhead's tier set guide and Method, read on 2026-12-14; hands and legs are unknown to both."""
from __future__ import annotations

import json
import re
from pathlib import Path

from wow_class_sets_tx import SOURCES, TX  # noqa: F401

P = Path(__file__).resolve().parent.parent
DATA, DPS = P / "data" / "wow_items" / "class_sets.json", P / "data" / "wow_tier_dps.json"
IMG = P / "site_build" / "assets_src" / "class_sets"
ORDER = [1, 3, 5, 6, 7, 8, 9, 10]                          # engine slot types: head, shoulder, chest, wrist, hands, waist, legs, feet
SLOT = {"fr": {1: "Tête", 3: "Épaules", 5: "Torse", 6: "Poignets", 7: "Mains", 8: "Taille", 9: "Jambes", 10: "Pieds"},
        "en": {1: "Head", 3: "Shoulders", 5: "Chest", 6: "Wrists", 7: "Hands", 8: "Waist", 9: "Legs", 10: "Feet"}}
STAT = {"fr": {0: "Force", 1: "Agilité", 3: "Intelligence", 4: "Soins", 5: "Dégâts des sorts", 9: "Dégâts du Sacré", 11: "Dégâts d'Ombre", 13: "Esprit", 14: "Puissance d'attaque", 15: "PA à distance", 17: "Toucher", 18: "Critique", 19: "Hâte",
               21: "Expertise", 22: "Défense", 23: "Blocage", 24: "Valeur de blocage", 25: "Esquive", 26: "Parade", 31: "Mana/5 s", 12: "Pénétration des sorts", 32: "Rés. Arcanes", 33: "Rés. Feu", 34: "Rés. Givre", 35: "Rés. Nature", 36: "Rés. Ombre", 2: "Endurance"},
        "en": {0: "Strength", 1: "Agility", 3: "Intellect", 4: "Healing", 5: "Spell damage", 9: "Holy damage", 11: "Shadow damage", 13: "Spirit", 14: "Attack power", 15: "Ranged AP", 17: "Hit", 18: "Crit", 19: "Haste",
               21: "Expertise", 22: "Defense", 23: "Block", 24: "Block value", 25: "Dodge", 26: "Parry", 31: "Mana/5 s", 12: "Spell penetration", 32: "Arcane res.", 33: "Fire res.", 34: "Frost res.", 35: "Nature res.", 36: "Shadow res.", 2: "Stamina"}}
T1_ROLE = {2098: "dps", 2099: "dps", 2100: "dps", 2101: "dps", 2102: "dps", 2103: "tank", 2104: "heal", 2105: "caster", 2106: "dps", 2107: "heal", 2108: "tank", 2109: "heal", 2110: "dps", 2111: "caster", 2112: "heal", 2113: "tank", 2114: "caster", 2115: "dps"}
ROLE = {"fr": {("warrior", "dps"): "Armes et Fureur", ("warrior", "tank"): "Protection", ("paladin", "dps"): "Vindicte", ("paladin", "heal"): "Sacré", ("paladin", "tank"): "Protection", ("hunter", "dps"): "Toutes spés",
               ("rogue", "dps"): "Toutes spés", ("priest", "heal"): "Discipline et Sacré", ("priest", "caster"): "Ombre", ("shaman", "caster"): "Élémentaire", ("shaman", "dps"): "Amélioration", ("shaman", "heal"): "Restauration",
               ("mage", "dps"): "Toutes spés", ("warlock", "dps"): "Toutes spés", ("druid", "caster"): "Équilibre", ("druid", "dps"): "Farouche (félin)", ("druid", "tank"): "Gardien (ours)", ("druid", "heal"): "Restauration"},
        "en": {("warrior", "dps"): "Arms and Fury", ("warrior", "tank"): "Protection", ("paladin", "dps"): "Retribution", ("paladin", "heal"): "Holy", ("paladin", "tank"): "Protection", ("hunter", "dps"): "Every spec",
               ("rogue", "dps"): "Every spec", ("priest", "heal"): "Discipline and Holy", ("priest", "caster"): "Shadow", ("shaman", "caster"): "Elemental", ("shaman", "dps"): "Enhancement", ("shaman", "heal"): "Restoration",
               ("mage", "dps"): "Every spec", ("warlock", "dps"): "Every spec", ("druid", "caster"): "Balance", ("druid", "dps"): "Feral (cat)", ("druid", "tank"): "Guardian (bear)", ("druid", "heal"): "Restoration"}}
ROLE_ORDER = ["dps", "caster", "tank", "heal"]
T1_FROM = {1: ("Onyxia", "Onyxia's Lair", "onyxias-lair"), 3: ("Kathris", "Hyjal Summit", "hyjal-summit"), 5: ("The Wild King", "Hyjal Summit", "hyjal-summit"), 10: ("Tracker Stillwind", "Hyjal Summit", "hyjal-summit")}
TOKEN = {"hunter": "Warden", "mage": "Warden", "druid": "Warden", "warrior": "Harbinger", "shaman": "Harbinger", "warlock": "Harbinger", "paladin": "Sentinel", "rogue": "Sentinel", "priest": "Sentinel"}
T05_STEP = {6: 1, 8: 2, 7: 2, 10: 3, 9: 3, 3: 3, 1: 4, 5: 4}  # which of the four hand-ins gives the piece
# bonus sentences Wowhead's French tooltip leaves empty
FR_FIX = {"+24 Attack Power.": "+24 à la puissance d'attaque.",
          "Increases damage and healing done by magical spells and effects by up to 14.": "Augmente les dégâts et les soins produits par les sorts et effets magiques de 14 au maximum."}


def clean(txt, fr):
    """A set bonus sentence: without the "(Proc chance: 5%, 1min cooldown)" note that repeats it, and with readable numbers."""
    txt = re.sub(r"\s*\((?:Proc chance|Chance d.occurr?ence)[^)]*\)", "", txt)
    txt = re.sub(r"(\d)\.0\b", r"\1", txt)
    return re.sub(r"(\d)\.(\d)", r"\1,\2", txt) if fr else txt

MODEL = {"warrior": (3, "orc"), "paladin": (1, "human"), "hunter": (8, "nightelf"), "rogue": (4, "orc"), "priest": (2, "human"), "shaman": (3, "orc"), "mage": (2, "human"), "warlock": (4, "orc"), "druid": (7, "nightelf")}


_INV = None


def inv(i):
    """Inventory type as the 3D catalogue knows it (a robe is 20, not 5)."""
    global _INV
    if _INV is None:
        _INV = {r[0]: r[5] for r in json.loads((P / "data" / "wow_transmog_catalog.json").read_text(encoding="utf-8"))["items"]}
    return _INV.get(i["id"], i["inv"])


def available() -> bool:
    return DATA.exists()


def role_of(items) -> str:
    s = {}
    for i in items:
        for k, v in i["st"].items():
            s[int(k)] = s.get(int(k), 0) + v
    if s.get(22, 0) + s.get(26, 0) + s.get(25, 0) > 15:
        return "tank"
    if s.get(4, 0) > s.get(5, 0) * 1.5:
        return "heal"
    return "caster" if s.get(5, 0) > 60 and s.get(0, 0) + s.get(1, 0) < 60 else "dps"


def variants() -> dict:
    """{class: {tier: [{role, set id, names, bonuses, items}]}}; tier 0.5 holds one full set per role under a single name."""
    out: dict = {}
    for sid, s in json.loads(DATA.read_text(encoding="utf-8"))["sets"].items():
        main = sorted((i for i in s["items"] if not i.get("craft")), key=lambda i: i["id"])
        craft = [i for i in s["items"] if i.get("craft")]
        groups = [main[n:n + 8] for n in range(0, len(main), 8)] if s["tier"] == "t05" else [main]
        for g in groups:
            role = T1_ROLE[int(sid)] if s["tier"] == "t1" else role_of(g) if len(groups) > 1 else "all"
            if s["cls"] in ("mage", "warlock", "hunter", "rogue") and s["tier"] != "t0":
                role = "dps"
            out.setdefault(s["cls"], {}).setdefault(s["tier"], []).append(
                {"role": role, "sid": int(sid), "name": s["name"], "name_fr": s.get("name_fr") or s["name"], "bonus": s["bonus"], "craft": craft, "items": sorted(g, key=lambda i: ORDER.index(i["type"]))})
    for t in out.values():
        for v in t.values():
            v.sort(key=lambda x: ROLE_ORDER.index(x["role"]) if x["role"] in ROLE_ORDER else 0)
    return out


def image_key(cls, tier, v):
    return f"{cls}-{tier}" + ("" if v["role"] in ("all",) else f"-{v['role']}")


def stat_line(st, lang, n=7):
    st = {int(k): v for k, v in st.items()}
    if st.get(4) and st.get(4) == st.get(5):               # "damage and healing" is one line on the item
        st.pop(4)
        names = STAT[lang] | {5: "Puissance des sorts" if lang == "fr" else "Spell power"}
    else:
        names = STAT[lang]
    return ", ".join(f"{v:g} {names[k]}" for k, v in sorted(st.items(), key=lambda x: list(names).index(x[0]) if x[0] in names else 99) if k in names)[:400] if n else ""


def build(lang: str, wt_classes: list, spec_names: dict, dungeon_paths: dict) -> list:
    """One entry per class. spec_names: {engine spec id: (name, guide path)}; dungeon_paths: {English dungeon name: path}."""
    fr, all_v = lang == "fr", variants()
    dps = json.loads(DPS.read_text(encoding="utf-8"))["specs"] if DPS.exists() else {}
    out = []
    for c in wt_classes:
        tiers = []
        for t in ("t0", "t05", "t1"):
            vs, seen = [], {}
            for v in all_v.get(c["id"], {}).get(t, []):
                key = image_key(c["id"], t, v)
                look = tuple(i["display"] for i in v["items"])
                img = seen.setdefault(look, key)
                en_b, fr_b = v["bonus"]["en"], v["bonus"]["fr"]
                bon: dict = {}
                for n, (k, en) in enumerate(en_b):
                    txt = en
                    if fr:
                        txt = (fr_b[n][1] if n < len(fr_b) else "") or FR_FIX.get(en, en)
                    bon.setdefault(k, []).append(clean(txt, fr))
                pieces, tot = [], {}
                for i in v["items"]:
                    for k, x in i["st"].items():
                        tot[k] = tot.get(k, 0) + x
                    nm = i["fr"] if fr and not i["fr"].startswith("[") else i["name"]
                    p = {"id": i["id"], "slot": SLOT[lang][i["type"]], "name": nm, "icon": i["icon"], "q": i["q"], "ilvl": i["ilvl"], "stats": stat_line(i["st"], lang)}
                    if t == "t0":
                        w = i["where"][0] if i["where"] else None
                        p["src"], p["zone"], p["path"] = (w[0], w[1], dungeon_paths.get(w[1])) if w else ("", "", None)
                    elif t == "t05":
                        p["step"] = T05_STEP[i["type"]]
                    else:
                        w = T1_FROM.get(i["type"])
                        p["src"], p["zone"], p["path"] = (w[0], w[1], f"wow-forever/raids/{w[2]}/") if w else ("", "", None)
                    pieces.append(p)
                crafted = [{"id": i["id"], "slot": SLOT[lang][i["type"]], "name": i["fr"] if fr and not i["fr"].startswith("[") else i["name"], "ilvl": i["ilvl"], "stats": stat_line(i["st"], lang), "icon": i["icon"], "q": i["q"]}
                           for i in sorted(v["craft"], key=lambda i: ORDER.index(i["type"]))]
                vs.append({"key": key, "role": ROLE[lang].get((c["id"], v["role"]), ""), "name": v["name"], "name_fr": v["name_fr"], "bonuses": [{"n": k, "text": x} for k, x in sorted(bon.items())], "pieces": pieces, "crafted": crafted,
                           "own_img": img == key, "img": img if (IMG / f"{img}.webp").exists() else None, "n": len(pieces), "total": stat_line({k: x for k, x in tot.items() if int(k) != 27}, lang), "ilvl": (min(i["ilvl"] for i in v["items"]), max(i["ilvl"] for i in v["items"])),
                           "look": [[inv(i), i["display"]] for i in v["items"]]})
            tiers.append({"id": t, "sets": vs, "one_bonus": len({json.dumps(v["bonuses"]) for v in vs}) == 1})
        rows = []
        for spec, d in dps.items():
            if not spec.startswith(c["id"] + "_") or spec not in spec_names:
                continue
            best = {t: max((x["dps"], int(n)) for n, x in d["tiers"][t].items() if n != "set") for t in d["tiers"]}
            rows.append({"spec": spec_names[spec][0], "path": spec_names[spec][1], "final": d["final"], "t0": best["t0"], "t05": best["t05"], "t1": best["t1"], "gain": round(best["t1"][0] - best["t05"][0], 1)})
        rows.sort(key=lambda r: -r["t1"][0])
        top = max([max(r["final"], r["t1"][0], r["t05"][0]) for r in rows], default=0)
        low = min([r["t0"][0] for r in rows], default=0)
        out.append({"id": c["id"], "name": c["name"][lang], "color": c.get("color"), "tiers": tiers, "rows": rows, "top": top, "low": low, "token": TOKEN[c["id"]], "model": MODEL[c["id"]][0]})
    return out
