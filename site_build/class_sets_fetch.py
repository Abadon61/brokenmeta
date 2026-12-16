"""Class sets of tier 0, 0.5 and 1 (dungeon set, upgraded dungeon set, raid set): pieces and stats from the patched WoWSims database (wowsims_rank/patch_items.py), appearance, names and
set bonuses from Wowhead's Forever item pages. 1.5 s per request, resumable, stops at the first refusal. usage: py class_sets_fetch.py -> data/wow_items/class_sets.json"""
import html, json, re, sys, time, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "wowsims_rank"))
from patch_items import CLONE, TIER1_SETS, is_tier1
OUT, RAW = ROOT.parent / "data" / "wow_items" / "class_sets.json", ROOT.parent / "data" / "wow_items" / "class_sets_raw.json"
T0 = {181: "mage", 182: "priest", 183: "warlock", 184: "rogue", 185: "druid", 186: "hunter", 187: "shaman", 188: "paladin", 189: "warrior"}
T05 = {1667: "druid", 1669: "hunter", 1671: "mage", 1673: "paladin", 1675: "priest", 1676: "rogue", 1679: "shaman", 1681: "warlock", 1778: "warrior"}
CLS = {1: "warrior", 2: "paladin", 3: "hunter", 4: "rogue", 5: "priest", 7: "shaman", 8: "mage", 9: "warlock", 11: "druid"}
db = json.loads((CLONE / "assets" / "database" / "db.json").read_text(encoding="utf-8"))
items = db["items"]
Z, N = ({x["id"]: x["name"] for x in db[k]} for k in ("zones", "npcs"))


def where(i):
    """Dungeon drops: [[boss, dungeon], ...], first two."""
    out = []
    for x in i.get("sources") or []:
        v = x.get("drop")
        if v:
            out.append([N.get(v.get("npcId")) or v.get("otherName") or "", Z.get(v.get("zoneId"), "")])
    return [list(x) for x in dict.fromkeys(map(tuple, out))][:2]
raw = json.loads(RAW.read_text(encoding="utf-8")) if RAW.exists() else {}


def get(key, url):
    if key not in raw:
        t = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read().decode("utf-8")
        raw[key] = t
        if len(raw) % 15 == 0:
            RAW.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8"); print(len(raw), flush=True)
        time.sleep(1.5)
    return raw[key]


def text(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()


def bonuses(tip):
    """[(pieces, sentence)] of a tooltip, in either language."""
    out = [[int(n), re.sub(r"\s+([.,)])", r"\1", text(b))] for n, b in re.findall(r"<span>\((\d)\) Set ?: ?(.*?)</span>", tip, re.S)]
    return out


sets = {}
try:
    for i in items:
        sid, tier = i.get("setId"), None
        tier = "t0" if sid in T0 else "t05" if sid in T05 else "t1" if i.get("setName") in TIER1_SETS else None
        if not tier:
            continue
        craft = tier == "t1" and not is_tier1(i)
        s = sets.setdefault(str(sid), {"tier": tier, "name": i["setName"], "cls": T0.get(sid) or T05.get(sid) or CLS[i["classAllowlist"][0]], "items": []})
        o = i["scalingOptions"]["0"]
        x = get(f"xml{i['id']}", f"https://www.wowhead.com/forever/item={i['id']}&xml")
        d = {"id": i["id"], "name": i["name"], "type": i["type"], "q": i.get("quality"), "ilvl": o.get("ilvl"), "st": o.get("stats") or {}, "display": int(re.search(r'displayId="(\d+)"', x).group(1)),
             "icon": re.search(r'<icon displayId="\d+">([^<]*)', x).group(1), "inv": int(re.search(r'inventorySlot id="(\d+)"', x).group(1)), "where": where(i)}
        if craft:
            d["craft"] = 1
        fr = json.loads(get(f"fr{i['id']}", f"https://nether.wowhead.com/forever/tooltip/item/{i['id']}?locale=2"))
        d["fr"] = fr.get("name") or i["name"]
        s["items"].append(d)
        if not s.get("bonus"):
            s["bonus"] = {"en": bonuses(x), "fr": bonuses(fr["tooltip"])}
            m = re.search(r'item-set=-?\d+[^>]*>([^<]+)</a>', fr["tooltip"])
            s["name_fr"] = html.unescape(m.group(1)) if m else i["setName"]
except urllib.error.HTTPError as e:
    print("stopped", e.code)
RAW.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
OUT.write_text(json.dumps({"source": "Wowhead Forever item pages; stats: WoWSims database + changes of 2026-12-14", "sets": sets}, indent=1, ensure_ascii=False), encoding="utf-8")
print(len(sets), "sets", sum(len(s["items"]) for s in sets.values()), "items")
