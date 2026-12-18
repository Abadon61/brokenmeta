"""Items and drop sources that WoWSims added after our pinned clone (epic raid drops known since the raids opened on 2026-12-09).
Reads the database of a newer WoWSims commit, keeps what ours does not have, and writes it in the format of the pinned clone; patch_items.py merges it.
Stats only: the special effects of these items are coded in newer engine files, they are NOT played by our engine ("unsimulated").
usage: git -C <clone> fetch origin ; py upstream_items.py [commit, default origin/HEAD]   -> data/wow_items/wowsims_items_new.json"""
import json, os, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
CLONE = Path(os.environ.get("WOWSIMS_DIR", PROJECT.parent / "wowsims-forever"))
ref = sys.argv[1] if len(sys.argv) > 1 else "origin/HEAD"
git = lambda *a: subprocess.run(["git", "-C", str(CLONE), *a], check=True, capture_output=True).stdout.decode("utf-8")
new, old = (json.loads(git("show", f"{r}:assets/database/db.json")) for r in (ref, "HEAD"))
by = {i["id"]: i for i in old["items"]}
NOT_COMBAT = ("Resist ",)                     # effects that change nothing in a fight


def convert(i):
    i = json.loads(json.dumps(i))
    for k in ("procRate", "itemEffects", "limitQuantity"):
        i.pop(k, None)
    for o in i["scalingOptions"].values():
        for k in ("areaStats", "mobTypeStats"):
            if any(any(a.get("unitStats", {}).get("pseudoStats") or []) for a in o.get(k, [])):
                assert i["id"] in by, i["name"]
                o[k] = by[i["id"]]["scalingOptions"]["0"].get(k, [])      # a bonus our format cannot hold: ours stays
                continue
            for a in o.get(k, []):
                u = a.pop("unitStats", {})
                a["stats"] = {str(n): v for n, v in enumerate(u.get("stats") or []) if v}
    return i


items = [i for i in new["items"] if i["id"] not in by and (i.get("quality") or 0) >= 3]
sources = {i["id"]: i["sources"] for i in new["items"] if i.get("sources") and i["id"] in by and not by[i["id"]].get("sources")}
npc = {n["id"] for n in old["npcs"]}
# raid items whose stats were corrected since (block value and armour left out: the newer database counts them differently)
def key(i):
    o = i["scalingOptions"]["0"]
    return {k: v for k, v in (o.get("stats") or {}).items() if k not in ("24", "27", "28")}, o.get("weaponDamageMin"), o.get("weaponDamageMax"), o.get("ilvl"), o.get("areaStats") or None, o.get("mobTypeStats") or None


fixed = {i["id"]: {k: convert(i)["scalingOptions"]["0"][k] for k in ("stats", "areaStats", "mobTypeStats", "weaponDamageMin", "weaponDamageMax", "unroundedDps", "ilvl") if k in i["scalingOptions"]["0"]}
         for i in new["items"] if i["id"] in by and i["id"] >= 277000 and (i.get("quality") or 0) >= 4 and key(convert(i)) != key(by[i["id"]])}
out = {"commit": git("rev-parse", ref).strip(), "items": [convert(i) for i in items], "sources": sources, "fixed": fixed, "npcs": [n for n in new["npcs"] if n["id"] not in npc],
       "unsimulated": [i["id"] for i in items if any(not e.get("buffName", "").startswith(NOT_COMBAT) for e in i.get("itemEffects") or [])]}
(PROJECT / "data" / "wow_items" / "wowsims_items_new.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
print(len(items), "items,", len(sources), "sources,", len(fixed), "corrected raid items,", len(out["npcs"]), "NPCs,", len(out["unsimulated"]), "with an effect we do not play")
