"""Add to data/wow_wowhead_raw/raidguide_<zone>.json the drops Wowhead's zone pages list and its loot guide did not have yet (read 2026-12-18),
then rerun wow_raids_build.py and wow_raids_patch.py. Items already in the file are left alone, so it is safe to run twice.
The zone lists are not complete either (Band of Fallen Ambition, Darlissa's loot...): the item lists items_*.json, whose rows name the boss of each item, are read too.
usage: py wow_raids_zone_add.py <folder with zone_<id>.json, equip.json, tips.json>"""
import json
import re
import sys
from pathlib import Path

ROOT, D = Path(__file__).parent, Path(sys.argv[1])
L = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
# the NPC that holds the loot -> the encounter's name on our pages
BOSS = {"Vaelorian": "Time-Lost Battalion", "Kathris": "Kathris the Haunted", "Mave Whisperwind": "Council of Thorns", "Lady Starsong": "Council of Thorns", "Valdrus Blackthorne": "The Wild King",
        "Bandalar, Summit Guardian": "Bandalar", "Darlissa": "Ravus and Darlissa", "Ravus": "Ravus and Darlissa", "": "Trash Drops"}
equip, tips = L(D / "equip.json"), L(D / "tips.json")
fx_file = ROOT / "data" / "wow_wowhead_raw" / "raidfx_fr.json"
fx = L(fx_file)


def green(html):                                             # same reading as wow_raids_build.tooltip_effects
    out = []
    for m in re.finditer(r'<span[^>]*class="q2"[^>]*>(.*?)</span>(?!</a>)', html or "", re.S):
        t = re.sub(r"<[^>]+>", "", m.group(1)).replace("\xa0", " ").strip()
        if t and not t.startswith("&lt;") and t not in out:
            out.append(t)
    return out


items = {x["id"]: x for f in D.glob("items_*.json") for x in L(f)}
for zone in (16597, 16871, 2159):
    f = ROOT / "data" / "wow_wowhead_raw" / f"raidguide_{zone}.json"
    g = L(f)
    have, known, new = {i["id"] for i in g["items"]}, {i["boss"] for i in g["items"]} | set(BOSS.values()), []
    listed = {x["id"]: x for x in L(D / f"zone_{zone}.json")}
    here = {i["boss"] for i in g["items"]} - {"Trash Drops"}
    for x in items.values():                                 # Wowhead leaves the zone at 0 for some bosses (Gharalis, Onyxia)
        if x["id"] not in listed and any(m[1] == zone or not m[1] and m[0] and BOSS.get(m[0], m[0]) in here for m in x["m"] or []):
            listed[x["id"]] = x
    for x in listed.values():
        t = tips.get(str(x["id"]))
        if x["id"] in have or not t or not equip.get(str(x["id"]), {}).get("slotbak"):
            continue
        html = t["en"]["tooltip"]
        boss = next((BOSS.get(m[0], m[0]) for m in x["m"]), "Trash Drops")
        assert boss in known, boss
        sc, pct = re.search(r"<!--scstart(\d+):(-?\d+)-->", html), re.search(r"Drop Chance: ([\d.]+)%", html)
        st = dict(equip[str(x["id"])])
        for n in re.findall(r"damage done by up to (\d+) for all magical spells and effects while in", re.sub(r"<[^>]+>", "", html)):
            st["splpwr"] = st["splpwr"] - int(n)             # Wowhead adds the bonus of a zone to the permanent one
            st = {k: v for k, v in st.items() if k != "splpwr" or v}
        new.append({"id": x["id"], "name": x["n"], "boss": boss, "q": x["q"], "icon": t["en"]["icon"], "lvl": x["l"], "req": x["r"], "c": int(sc[1]) if sc else None, "sc": int(sc[2]) if sc else None,
                    "st": st, "effects": [], "drop_pct": float(pct[1]) if pct else None, "tooltip": html})
        fr = green(t["fr"]["tooltip"])
        if fr and len(fr) == len(green(html)):
            fx[str(x["id"])] = fr
    g["items"] += new
    f.write_text(json.dumps(g, ensure_ascii=False), encoding="utf-8")
    print(zone, len(new), "items added")
fx_file.write_text(json.dumps(fx, ensure_ascii=False), encoding="utf-8")
