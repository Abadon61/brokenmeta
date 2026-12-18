"""What Builder Craft (/wow-forever/optimisation/) shows about each item, on top of wow_sim_items.json: stats, weapon speed and damage, where it comes
from, required level, set, and whether its content is not open yet (WoWSims phase 2). From the WoWSims item database (MIT).
An item the database gives no source for takes Wowhead's (data/wow_items/wowhead_sources.json); flag 4: special effect our engine does not play (upstream_items.py).
usage: py craft_items.py   (rerun after sim_items.py) -> data/wow_craft_items.json"""
import json
import os
from pathlib import Path

from patch_items import TIER1, is_tier1

HERE = Path(__file__).parent
PROJECT = HERE.parents[1]
CLONE = Path(os.environ.get("WOWSIMS_DIR", PROJECT.parent / "wowsims-forever"))
db = json.loads((CLONE / "assets" / "database" / "db.json").read_text(encoding="utf-8"))
pool = {r[0] for r in json.loads((PROJECT / "data" / "wow_sim_items.json").read_text(encoding="utf-8"))["items"]}
ZONE, NPC, FAC = ({x["id"]: x["name"] for x in db[k]} for k in ("zones", "npcs", "factions"))
WH = json.loads((PROJECT / "data" / "wow_items" / "wowhead_sources.json").read_text(encoding="utf-8"))["items"]
MUTE = set(json.loads((PROJECT / "data" / "wow_items" / "wowsims_items_new.json").read_text(encoding="utf-8"))["unsimulated"])
ORDER = "rdcpqvjw"                     # raid, dungeon, crafted, reputation, quest, vendor, PvP, world drop: the first one found is the one named


def source(s):
    """(kind, zone or profession number or faction, detail)"""
    k, v = next(iter(s.items()))
    if k == "drop":
        kind = {2: "r", 1: "d"}.get(v.get("difficulty"), "w")
        return kind, ZONE.get(v.get("zoneId"), ""), NPC.get(v.get("npcId"), "") or v.get("otherName", "")
    if k == "crafted":
        return "c", v["profession"], ""
    if k == "rep":
        return "p", FAC.get(v.get("repFactionId"), ""), ""
    if k == "quest":
        return "q", v.get("name", ""), ""
    if k == "soldBy":
        return "v", v.get("npcName", ""), ZONE.get(v.get("zoneId"), "")
    return "j", "", ""


items, sets = {}, {}
for it in db["items"]:
    if it["id"] not in pool:
        continue
    o = it["scalingOptions"]["0"]
    st = sorted((int(k), round(v, 1)) for k, v in (o.get("stats") or {}).items() if v)
    src = sorted({source(s) for s in it.get("sources") or []}, key=lambda s: (ORDER.index(s[0]), str(s[1]), s[2]))
    if is_tier1(it) and TIER1[it["type"]][0]:                     # tier 1 is traded for a token: the boss that drops it
        z, boss = TIER1[it["type"]]
        src = [("r", {"onyxias-lair": "Onyxia's Lair", "hyjal-summit": "Hyjal Summit", "barrow-deeps": "The Barrow Deeps"}[z], boss)]
    if not src and str(it["id"]) in WH:
        src = [tuple(WH[str(it["id"])])]
    wpn = [round(o["weaponDamageMin"]), round(o["weaponDamageMax"]), it["weaponSpeed"]] if o.get("weaponDamageMax") and it.get("weaponSpeed") else 0
    if it.get("setId"):
        sets[it["setId"]] = it.get("setName") or ""
    items[it["id"]] = [[x for p in st for x in p], wpn, "".join(dict.fromkeys(s[0] for s in src)), list(src[0][1:]) if src else [], it.get("reqLvl") or 0, it.get("setId") or 0,
                       (1 if it.get("phase") == 2 else 0) | (2 if it.get("itemEffects") or it["id"] in MUTE else 0) | (4 if it["id"] in MUTE else 0)]
(PROJECT / "data" / "wow_craft_items.json").write_text(json.dumps({"items": items, "sets": sets}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(len(items), "items,", len(sets), "sets,", sum(1 for v in items.values() if not v[2]), "without a source,", sum(v[6] & 1 for v in items.values()), "not open yet")
