"""What the DPS simulator page (/wow-forever/simulateur-dps/) needs besides wow_char_items.json, from the WoWSims item database (MIT) and our
own name files: the items a class can search and equip, and the name + icon of every spell or item the damage table can show.
usage: py sim_items.py   (rerun when the WoWSims clone is updated, after char_items.py) -> data/wow_sim_items.json"""
import json, os, re
from pathlib import Path
HERE = Path(__file__).parent
PROJECT = HERE.parents[1]
CLONE = Path(os.environ.get("WOWSIMS_DIR", PROJECT.parent / "wowsims-forever"))
db = json.loads((CLONE / "assets" / "database" / "db.json").read_text(encoding="utf-8"))
load = lambda p: json.loads((PROJECT / p).read_text(encoding="utf-8"))
wh = json.loads((HERE / "wh_fr_names_2026-11-26.json").read_text(encoding="utf-8"))
ok = lambda n: n and not n.startswith("[")

# French names: items from the client's transmog catalogue and Wowhead, spells from Wowhead and the client's spell tables
fr_item = {r[0]: r[2] for r in load("data/wow_transmog_catalog.json")["items"] if ok(r[2])} | {int(k): v for k, v in wh["item"].items() if ok(v)}
fr_spell, by_en, item_en = {}, {}, {}
for f in sorted((PROJECT / "data" / "wow_spells_all").glob("*.json")):
    for a in json.loads(f.read_text(encoding="utf-8"))["abilities"]:
        fr_spell[a["id"]] = a["name"]["fr"]
        by_en.setdefault(a["name"]["en"], a["name"]["fr"])


def pairs(o):                       # every {"en", "fr"} name of the ranking detail, with its spell / item id when it has one
    if isinstance(o, dict):
        n = o.get("name")
        if isinstance(n, dict) and ok(n.get("fr")) and n["fr"] != n.get("en"):
            by_en.setdefault(n["en"], n["fr"])
            if not o.get("sid"):              # a trinket and the spell it triggers can share their English name, not the French one
                item_en.setdefault(n["en"], n["fr"])
            if o.get("sid"):
                fr_spell[o["sid"]] = n["fr"]
            if o.get("iid"):
                fr_item.setdefault(o["iid"], n["fr"])
        for v in o.values():
            pairs(v)
    elif isinstance(o, list):
        for v in o:
            pairs(v)


for f in ("data/wow_ranking_wowsims_detail.json", "data/wow_bis_slots.json", "data/wow_bis_sets.json", "data/wow_items/class_sets.json", "data/wow_dungeons/dungeons.json", "data/wow_raids/raids.json"):
    pairs(load(f))
fr_spell |= {int(k): v for k, v in wh["spell"].items() if ok(v)}

# [id, en, fr or "", slot type, quality, armour type, weapon type, hand, ranged type, classes or 0]
bis = {x["id"] for s in load("data/wow_bis_slots.json")["specs"].values() for l in s["slots"].values() for x in l}
items = []
for it in db["items"]:
    if not it.get("type") or (it.get("quality") or 0) < 3 and it["id"] not in bis or not (it.get("sources") or it.get("setId") or it["id"] in bis or it["scalingOptions"]["0"].get("ilvl", 0) >= 55):   # a level 60 item whose source nobody knows yet is still offered
        continue
    if it.get("randomSuffixOptions") and it["id"] not in bis:      # "of the Bear": without its suffix the item is worth nothing
        continue
    if re.search(r"\b(test|deprecated|unused|monster|placeholder|dnt|dep)\b", it["name"], re.I):
        continue
    f = fr_item.get(it["id"]) or item_en.get(it["name"]) or ""
    items.append([it["id"], it["name"], f if f != it["name"] else "", it["type"], it["quality"], it.get("armorType") or 0, it.get("weaponType") or 0, it.get("handType") or 0, it.get("rangedWeaponType") or 0, it.get("classAllowlist") or 0])

def named(rows, fr):
    out = {}
    for r in rows:
        f = fr.get(r["id"]) or by_en.get(r["name"]) or ""
        out[r["id"]] = [r["name"], f if f != r["name"] else "", r.get("icon") or ""]
    return out

spells, others = named(db["spellIcons"], fr_spell), named([*db["consumables"], *db["itemIcons"]], fr_item)
# damage and extra-attack spells the database gives no icon for (poisons, weapon and trinket procs): name, French name and icon of the same spell at another rank
icon_of = {v[0]: v[2] for v in spells.values()}
for sid, name, body in re.findall(r'^\t\{ID: (\d+), Name: "([^"]+)"(.*?)^\t\t?\}', (CLONE / "sim" / "core" / "spelldata" / "spells_auto_gen.go").read_text(encoding="utf-8"), re.M | re.S):
    if int(sid) not in spells and re.search(r"DAMAGE|LEECH|EXTRA_ATTACKS", body):
        base, rank = re.fullmatch(r"(.+?)( [IVX]+)?", name).groups()
        f = fr_spell.get(int(sid)) or by_en.get(name) or by_en.get(base, "") and by_en[base] + (rank or "")
        spells[int(sid)] = [name, f if f != name else "", icon_of.get(name) or icon_of.get(base) or ("ability_poisons" if "Poison" in name else "")]
known = {i["id"]: i for i in db["items"]}
for i, it in known.items():        # on-use and proc items the damage table names
    if it.get("itemEffects"):
        others.setdefault(i, [it["name"], fr_item.get(i) or "", it.get("icon") or ""])
# enchants of a slot: [kind, classes or 0, [[stat index, value]]]; kind 0 any, 1 two-handers, 2 shields, 4 staves, 5 held in the off hand; classes or 0 (names: wow_char_items.json, same keys)
ench = {f'{e["effectId"]}:{t}': [e.get("enchantType") or 0, e.get("classAllowlist") or 0, [[i, v] for i, v in enumerate(e.get("stats") or []) if v]] for e in db["enchants"] if "Fishing" not in e["name"] for t in {e["type"], *(e.get("extraTypes") or [])}}
out = PROJECT / "data" / "wow_sim_items.json"
out.write_text(json.dumps({"items": items, "spells": spells, "others": others, "ench": ench}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(len(items), "items,", sum(1 for i in items if i[2]), "with a French name;", len(spells), "spells,", sum(1 for s in spells.values() if s[1]), "French;", out.stat().st_size)
miss = [i for i in items if not i[2]]
print([i[1] for i in miss[:25]])
