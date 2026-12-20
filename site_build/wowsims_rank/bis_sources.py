"""Where each item of data/wow_bis_sets.json comes from, its icon and its stats, read once from the WoWSims item database and our raid pages (the site build does not need the clone).
usage: py bis_sources.py   (after bis_sets.py) -> adds "items" to data/wow_bis_sets.json; icons missing everywhere are asked to Wowhead's tooltip API, 1.5 s apart, and cached in wh_item_icons.json"""
import json, os, time, urllib.request
from pathlib import Path
from patch_items import TIER1, is_tier1
HERE = Path(__file__).parent
PROJECT = HERE.parents[1]
OUT = PROJECT / "data" / "wow_bis_sets.json"
db = json.loads((Path(os.environ.get("WOWSIMS_DIR", PROJECT.parent / "wowsims-forever")) / "assets" / "database" / "db.json").read_text(encoding="utf-8"))
D = {i["id"]: i for i in db["items"]}
Z, N, F = ({x["id"]: x["name"] for x in db[k]} for k in ("zones", "npcs", "factions"))
NPC_ZONE = {n["id"]: n.get("zoneId") for n in db["npcs"]}
PROF = {1: "alchemy", 2: "blacksmithing", 3: "enchanting", 4: "engineering", 8: "leatherworking", 11: "tailoring"}
raid = {i["id"]: (z["name"]["en"], i) for z in json.loads((PROJECT / "data/wow_raids/raids.json").read_text(encoding="utf-8"))["raids"] if (z.get("info") or {}).get("media") for i in z["items"]}
RAID_NAME = {z["id"]: z["name"]["en"] for z in json.loads((PROJECT / "data/wow_raids/raids.json").read_text(encoding="utf-8"))["raids"]}
PVP_RANK = {6: 8, 8: 8, 10: 9, 7: 10, 9: 12, 3: 12, 5: 13, 1: 13, 13: 14, 14: 14}      # rank an epic PvP piece asks for, by item type
T05 = {1667, 1669, 1671, 1673, 1675, 1676, 1679, 1681, 1778}   # dungeon set 2
RAID_ZONE = {z["zone"]: z["name"]["en"] for z in json.loads((PROJECT / "data/wow_raids/raids.json").read_text(encoding="utf-8"))["raids"]}
dung = {i["id"]: i for z in json.loads((PROJECT / "data/wow_dungeons/dungeons.json").read_text(encoding="utf-8"))["dungeons"] for i in z.get("items", [])}
LOCKED = json.loads((HERE / "wh_item_prof.json").read_text(encoding="utf-8"))      # items only the profession can wear
cache = json.loads((HERE / "wh_item_icons.json").read_text(encoding="utf-8"))
data = json.loads(OUT.read_text(encoding="utf-8"))
ST = PROJECT / "data" / "wow_bis_start.json"
for k, s in (json.loads(ST.read_text(encoding="utf-8"))["specs"] if ST.exists() else {}).items():      # second pass (bis_sets.py --start): only if it was made for this very trans set
    if k in data["specs"] and [x["id"] if x else 0 for x in data["specs"][k]["trans"]["items"]] == s["trans"]:
        data["specs"][k].update(start=s["start"], path0=s["path0"]); data["specs"][k]["sheets"].update(s["sheets"])
so = lambda i: (i.get("scalingOptions") or {}).get("0") or {}


def sig(i):
    return json.dumps([i.get(k) for k in ("type", "armorType", "weaponType", "handType", "rangedWeaponType", "weaponSpeed", "itemEffects", "classAllowlist", "mobTypes")] + [so(i)], sort_keys=True)


twins = {}
for i in D.values():
    if i.get("factionRestriction") and (i.get("phase") or 1) == 1:
        twins.setdefault(sig(i), {}).setdefault(i["factionRestriction"], i)


def source(i):
    """{from, zone, src, by: {1: Alliance, 2: Horde}, lvl}"""
    if is_tier1(i) and not any("crafted" in x for x in i.get("sources") or []):           # raid tier 1: a boss token traded to an NPC (Wowhead and Method, 2026-12-14); hands and legs: no known source
        rid, boss = TIER1.get(i["type"], ("", ""))
        return {"from": "token", "zone": RAID_NAME.get(rid, ""), "src": boss}
    if i.get("setId") in T05:                              # handed over at the end of a quest step, the database calls it a purchase
        return {"from": "t05", "zone": "", "src": "Deliana (Ironforge), Mokvar (Orgrimmar)"}
    if i["id"] in raid and not any("soldBy" in s for s in i.get("sources") or []):
        z, r = raid[i["id"]]
        return {"from": "raid", "zone": z, "src": ", ".join(r.get("src") or [])}
    s = [next(iter(x.items())) for x in i.get("sources") or []]
    inraid = [v for k, v in s if k == "drop" and v.get("zoneId") in RAID_ZONE]
    if inraid and len(inraid) == sum(k == "drop" for k, _ in s) == len(s):                 # raid drops our raid pages do not list yet
        return {"from": "raid", "zone": RAID_ZONE[inraid[0]["zoneId"]], "src": ", ".join(dict.fromkeys(N.get(v.get("npcId")) or v.get("otherName") or "" for v in inraid))}
    if any(k == "quest" and v.get("name") in ("For All To See", "Celebrating Good Times") for k, v in s):      # Onyxia's head
        return {"from": "raid", "zone": RAID_NAME["onyxias-lair"], "src": "Onyxia"}
    for k, v in s:
        if k == "drop":
            many = {Z.get(x.get("zoneId") or NPC_ZONE.get(x.get("npcId")), "") for kk, x in s if kk == "drop"}
            bosses = list(dict.fromkeys(N.get(x.get("npcId")) or x.get("otherName") or "" for kk, x in s if kk == "drop"))
            own = dung.get(i["id"])
            return {"from": "drop", "zone": Z.get(v.get("zoneId") or NPC_ZONE.get(v.get("npcId")), ""), "src": ", ".join(b for b in (own or {}).get("src") or bosses[:2] if b), "more": len(many) - 1}
        if k == "crafted":
            return {"from": "craft", "zone": PROF.get(v.get("profession"), ""), "src": "", "bop": 1 if LOCKED.get(str(i["id"])) else 0}
        if k in ("quest", "soldBy"):
            by = {}
            for kk, x in s:
                if kk == k:
                    by.setdefault(x.get("faction") or 0, (x.get("npcName") or x.get("name") or "") + (f" ({Z[x['zoneId']]})" if x.get("zoneId") in Z else ""))
            return {"from": "quest" if k == "quest" else "vendor", "zone": "", "src": by.get(0) or by.get(1) or by.get(2) or "", "by": {str(a): b for a, b in by.items()}}
        if k == "rep":
            return {"from": "rep", "zone": F.get(v.get("repFactionId"), ""), "lvl": v.get("repLevel"), "src": ""}
        if k == "pvp":
            return {"from": "pvp", "zone": "", "src": "", "rank": PVP_RANK.get(i["type"], 0) if i.get("quality") == 4 else 0}
    return {"from": "", "zone": "", "src": ""}


ids = {x["id"] for s in data["specs"].values() for x in [*(s.get("start") or {"items": []})["items"], *s["trans"]["items"], *s["final"]["items"], *s["pvp"], *(y for l in s["slots"].values() for y in l)] if x}
items, asked = {}, 0
for x in sorted(ids):
    i = D[x]
    ic = i.get("icon") or (raid.get(x) or ("", {}))[1].get("icon") or (dung.get(x) or {}).get("icon") or cache.get(str(x))
    if not ic or ic == "inv_misc_questionmark":
        ic = cache.get(str(x))
    if not ic:
        try:
            rq = urllib.request.Request(f"https://nether.wowhead.com/forever/tooltip/item/{x}", headers={"User-Agent": "Mozilla/5.0"})
            ic = json.loads(urllib.request.urlopen(rq, timeout=20).read())["icon"]
            cache[str(x)] = ic; asked += 1; time.sleep(1.5)
        except Exception as e:
            print("no icon", x, i["name"], e)
            if "403" in str(e) or "429" in str(e):
                break
    d = {"name": i["name"], "q": i.get("quality"), "icon": ic, "ilvl": so(i).get("ilvl"), "st": so(i).get("stats") or {}, **source(i)}
    if i.get("factionRestriction"):
        d["side"] = i["factionRestriction"]
        tw = twins.get(sig(i), {}).get(3 - i["factionRestriction"])
        if tw:
            d["twin"] = {"id": tw["id"], "name": tw["name"], **source(tw)}
    items[str(x)] = d
data["items"] = items
OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
(HERE / "wh_item_icons.json").write_text(json.dumps(cache, indent=0, ensure_ascii=False), encoding="utf-8")
print(len(items), "items,", asked, "icons asked to Wowhead,", sum(not v["icon"] for v in items.values()), "without icon,", sum(not v["from"] for v in items.values()), "without source")
