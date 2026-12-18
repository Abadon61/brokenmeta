"""Where an item comes from according to Wowhead, for the items the WoWSims database gives no source for.
Input: a folder of Wowhead lists (zone drops and /forever/items, read in a browser, one request every 4-5 s) as [{id, n, src, m: [[name, zone, ...]]}].
usage: py wowhead_sources.py <folder> -> data/wow_items/wowhead_sources.json {id: [kind of craft_items.py, zone, name]}"""
import json, os, sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
db = json.loads((Path(os.environ.get("WOWSIMS_DIR", PROJECT.parent / "wowsims-forever")) / "assets" / "database" / "db.json").read_text(encoding="utf-8"))
ZONE, RAID = {z["id"]: z["name"] for z in db["zones"]}, {16597, 16871, 2159, 2717}
bare = {i["id"] for i in db["items"] if not i.get("sources")}
KIND = {2: "w", 3: "j", 4: "q", 5: "v"}              # Wowhead source codes: drop, PvP, quest, vendor
out = {}
for f in sorted(Path(sys.argv[1]).glob("*.json")):
    zone = int(f.stem[5:]) if f.stem.startswith("zone_") else 0
    for x in json.loads(f.read_text(encoding="utf-8")):
        kind = KIND.get((x.get("src") or [0])[0])
        if x["id"] not in bare or not kind and not zone:
            continue
        m = next((m for m in x["m"] if m[0] or m[1]), ["", 0])
        z = m[1] or zone
        new = ["r" if z in RAID and kind in ("w", None) else kind or "w", ZONE.get(z, ""), m[0]]
        if x["id"] not in out or zone:
            out[x["id"]] = new
(PROJECT / "data" / "wow_items" / "wowhead_sources.json").write_text(json.dumps({"read": "2026-12-18", "items": dict(sorted(out.items()))}, ensure_ascii=False, indent=0), encoding="utf-8")
print(len(out), "items")
