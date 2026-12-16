"""Items that only a given profession can equip ("Requires Engineering (300)"): the WoWSims database flags 3 of them, the Wowhead tooltips know them all.
usage: py item_professions.py -> data in wh_item_prof.json {item id: profession or ""}; 1.5 s per request, resumes where it stopped, stops at the first refusal"""
import html, json, os, re, time, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "wh_item_prof.json"
db = json.loads((Path(os.environ.get("WOWSIMS_DIR", HERE.parents[2] / "wowsims-forever")) / "assets" / "database" / "db.json").read_text(encoding="utf-8"))["items"]
res = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
PROF = "Engineering|Blacksmithing|Leatherworking|Tailoring|Alchemy|Enchanting|Jewelcrafting|Inscription|Mining|Herbalism|Skinning|Cooking|First Aid|Fishing|Armorsmith|Weaponsmith|Master \\w+smith|Gnomish Engineer|Goblin Engineer|Dragonscale Leatherworking|Elemental Leatherworking|Tribal Leatherworking"
todo = [x for x in db if (x.get("reqLvl") or (60 if (x["scalingOptions"]["0"].get("ilvl") or 0) >= 55 else 0)) >= 45 and (x.get("quality") or 0) >= 2 and (x.get("phase") or 1) <= 1 and (x.get("type") == 12 or any("crafted" in s for s in x.get("sources", []))) and str(x["id"]) not in res]
todo.sort(key=lambda x: x.get("type") != 12)
print(len(todo), "to read", flush=True)
for n, x in enumerate(todo):
    try:
        rq = urllib.request.Request(f"https://nether.wowhead.com/forever/tooltip/item/{x['id']}", headers={"User-Agent": "Mozilla/5.0"})
        t = json.loads(urllib.request.urlopen(rq, timeout=20).read()).get("tooltip") or ""
    except urllib.error.HTTPError as e:
        if e.code != 404:
            print("stopped:", e.code); break
        t = ""
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))
    m = re.search(rf"Requires ({PROF})\b", t)
    own = "crafted" if "Binds when picked up" in t and all("crafted" in s for s in x.get("sources") or [{}]) else ""      # soulbound: only the crafter has it
    res[str(x["id"])] = m.group(1) if m else own
    if res[str(x["id"])]:
        print(x["id"], x["name"], "->", res[str(x["id"])], flush=True)
    if n % 20 == 0:
        OUT.write_text(json.dumps(res, indent=0), encoding="utf-8")
    time.sleep(1.5)
OUT.write_text(json.dumps(res, indent=0), encoding="utf-8")
print("done" if n == len(todo) - 1 else "PARTIAL", len(res), "read,", sum(1 for v in res.values() if v), "locked")
