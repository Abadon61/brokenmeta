"""What the "Mon personnage" page needs from the WoWSims item database (MIT), kept in the repo: item icon, item level, weapon hand, unique flag;
enchant names. usage: py char_items.py   (rerun when the WoWSims clone is updated) -> data/wow_char_items.json"""
import json, os, re
from pathlib import Path
HERE = Path(__file__).parent
PROJECT = HERE.parents[1]
db = json.loads((Path(os.environ.get("WOWSIMS_DIR", PROJECT.parent / "wowsims-forever")) / "assets" / "database" / "db.json").read_text(encoding="utf-8"))
wh = json.loads((HERE / "wh_item_icons.json").read_text(encoding="utf-8"))
_e = json.loads((PROJECT / "data" / "wow_enchants60.json").read_text(encoding="utf-8"))["enchants"]
fr = {e["id"]: e["name"]["fr"] for e in _e} | {e["name"]["en"].lower(): e["name"]["fr"] for e in _e}
import sys; sys.path.insert(0, str(HERE.parent)); import wow_rank_ws  # noqa: E402
fr_items = wow_rank_ws._fr_items()
icons = []                                      # [icon, ilvl, flags]: 1 two-hander, 2 unique, 4 shield, 8 held in the off hand
items = {}
for it in db["items"]:
    two = it.get("type") == 13 and it.get("handType") == 4
    flags = (1 if two else 0) | (2 if it.get("unique") or it.get("limitCategory") else 0) | (4 if it.get("weaponType") == 7 else 0) | (8 if it.get("handType") == 3 else 0)
    items[it["id"]] = [it.get("icon") or wh.get(str(it["id"])) or "", ((it.get("scalingOptions") or {}).get("0") or {}).get("ilvl") or 0, flags]
# side: items only one faction can get; by_side: where each faction gets an item sold or given by a different NPC ([Alliance, Horde])
zone = {z["id"]: z["name"] for z in db["zones"]}
side, by_side = {}, {}
for it in db["items"]:
    srcs = [next(iter(s.items())) for s in it.get("sources") or []]
    facs = {v.get("faction") or v.get("factionId") or 0 for _, v in srcs}
    if it.get("factionRestriction") or facs in ({1}, {2}):
        side[it["id"]] = it.get("factionRestriction") or facs.pop()
    txt = {}
    for k, v in srcs:
        if k in ("soldBy", "quest") and v.get("faction"):
            z = zone.get(v.get("zoneId"))
            txt.setdefault(v["faction"], (v.get("npcName") or v.get("name") or "") + (f" ({z})" if z else ""))
    if len(txt) == 2:
        by_side[it["id"]] = [txt[1], txt[2]]
strip = lambda n: (lambda s: s[:1].upper() + s[1:])(re.sub(r"^(Formule|Formula|Schéma|Schematic|Plans?|Patron|Pattern)\s*:\s*", "", n))
ench = {f'{e["effectId"]}:{t}': {"fr": strip(fr.get(e.get("spellId")) or fr.get(e["name"].lower()) or fr_items.get(e.get("itemId")) or e["name"]), "en": strip(e["name"]), "spell": e.get("spellId"), "item": e.get("itemId"), "icon": e.get("icon")} for e in db["enchants"] for t in {e["type"], *(e.get("extraTypes") or [])}}          # several enchants share an effect id, the slot type tells them apart
out = PROJECT / "data" / "wow_char_items.json"
out.write_text(json.dumps({"items": items, "side": side, "by_side": by_side, "suffixes": [s["id"] for s in db["randomSuffixes"]], "enchants": ench}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(len(items), "items", len(ench), "enchants", sum(1 for e in ench.values() if e["fr"] != e["en"]), "with a French name", out.stat().st_size)
