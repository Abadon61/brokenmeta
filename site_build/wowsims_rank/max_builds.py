"""The builds of data/wow_max_dps.json (max_dps.py) as engine requests, for every script that plays "the ranking's build" (details.py, races.py, package_web.py). 2026-12-19.
In data/wow_ranking_wowsims_by_spec.json a spec's `label` is then max_<spec>, and `base` the WoWSims preset its rotation, consumables and buffs come from."""
import copy, json, os, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "data"


ALLIANCE = {"Human", "Dwarf", "NightElf", "Gnome", "HighOrderSkyborne"}
# PvP pieces carry no faction in the engine database, only the rank in their name
SIDE = [re.compile(r"\b(Field Marshal|Grand Marshal|Marshal|Commander|Lieutenant Commander|Knight-Captain|Knight-Lieutenant|Knight-Champion)'s"),
        re.compile(r"\b(High Warlord|Warlord|General|Champion|Legionnaire|Blood Guard|Centurion)'s")]


def side_of(i):
    """1 Alliance, 2 Horde, 0 both."""
    if i.get("factionRestriction"):
        return i["factionRestriction"]
    if not any("pvp" in s for s in i.get("sources") or []):
        return 0
    return 1 if SIDE[0].search(i["name"]) else 2 if SIDE[1].search(i["name"]) else 0


def same(i):
    return json.dumps([i.get(k) for k in ("type", "armorType", "weaponType", "handType", "rangedWeaponType", "weaponSpeed", "itemEffects", "classAllowlist", "mobTypes", "quality")] + [(i.get("scalingOptions") or {}).get("0")], sort_keys=True)


def load():
    """The best builds, every item in the version the race's faction can wear (the engine counts both the same)."""
    f = DATA / "wow_max_dps.json"
    if not f.exists():
        return {"specs": {}}
    d = json.loads(f.read_text(encoding="utf-8"))
    db = json.loads((Path(os.environ.get("WOWSIMS_DIR", HERE.parents[2] / "wowsims-forever")) / "assets" / "database" / "db.json").read_text(encoding="utf-8"))["items"]
    by, twins = {i["id"]: i for i in db}, {}
    for i in db:
        if side_of(i) and (i.get("phase") or 1) == 1:
            twins.setdefault((same(i), side_of(i)), i)
    for spec, m in d["specs"].items():
        want = 1 if m["race"] in ALLIANCE else 2
        for k, (x, e) in enumerate(m["gear"]):
            i = by.get(x)
            if i and side_of(i) == 3 - want:
                t = twins.get((same(i), want))
                if not t:
                    print("NO TWIN", spec, m["race"], x, i["name"]); continue
                m["gear"][k][0] = t["id"]
                m["items"][k].update(id=t["id"], name=t["name"], icon=t.get("icon"))
    return d


def presets():
    """Every WoWSims preset we exported, by label."""
    out = {}
    for page in sorted((HERE / "requests").glob("page_*.json")):
        out.update(json.loads(page.read_text(encoding="utf-8")))
    return out


def kits():
    """{spec: consumables}: the best kit a player can get today (kit.py, 2026-12-21)."""
    f = DATA / "wow_max_kits.json"
    return {s: k["consumables"] for s, k in json.loads(f.read_text(encoding="utf-8"))["specs"].items()} if f.exists() else {}


def requests(kits=True):
    """{max_<spec>: request}: the preset with the gear, enchants, talents, race, professions and consumables of the best build, against a boss of no particular type."""
    pre, out, kit = presets(), {}, globals()["kits"]() if kits else {}
    for spec, m in load()["specs"].items():
        q = copy.deepcopy(pre[m["label"]])
        for t in q["encounter"]["targets"]:
            t.pop("mobType", None)
        p = q["raid"]["parties"][0]["players"][0]
        if spec in kit:
            p["consumables"] = copy.deepcopy(kit[spec])
        suffix = {x["id"]: x["randomSuffix"] for x in p["equipment"]["items"] if x.get("randomSuffix")}
        p["race"], p["talentsString"] = "Race" + m["race"], m["talents"]
        p["equipment"] = {"items": [({"id": a} | ({"enchant": e} if e else {}) | ({"randomSuffix": suffix[a]} if a in suffix else {})) if a else {} for a, e in m["gear"]]}
        need = [x for x in m["professions"] if x not in (p.get("profession1"), p.get("profession2"))]
        if need:                                             # an item locked to a profession the preset does not have
            keep = [x for x in (p.get("profession1"), p.get("profession2")) if x in m["professions"]]
            p["profession1"], p["profession2"] = (keep + need + [None, None])[:2]
            if not p["profession2"]:
                p.pop("profession2")
        out["max_" + spec] = q
    return out
