"""Put the raid item buff of 14 December 2026 (data/wow_items/raid_patch_2026-12-14.json, read on Wowhead) into data/wow_raids/raids.json, whose own source (Wowhead tooltips) still shows the old stats.
Run it after wow_raids_build.py as long as that stays true. Safe to run twice: a stat only moves from its listed old value to its new one; anything else is reported and left alone.  usage: py wow_raids_patch.py"""
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent
F = ROOT / "data" / "wow_raids" / "raids.json"
SENTENCE = {"Healingspell": r"((?:healing done by up to|augmente les soins d.un maximum de) )(\d+)(?=$)", "Frostspell": r"((?:by up to|maximum de) )(\d+)(?=\.$)", "Spellpenetration": r"((?:pierce|pénètrent) )(\d+)", "Expertiserating": r"(Parried by )([\d.]+)(?=%)"}   # stats the page writes as a sentence
FIXED = {(278450, "Spellpower"): 16}                       # the page also counted the +6 "in Haunted areas"
KEY = {"Stamina": "sta", "Armor": "armor", "Intellect": "int", "Strength": "str", "Spirit": "spi", "Agility": "agi", "Spellpower": "splpwr", "Hitrating": "hitrtng", "Criticalstrikerating": "critstrkrtng", "Expertiserating": "exprtng",
       "Defenserating": "defrtng", "Attackpower": "atkpwr", "Damagespell": "spldmg", "Healingspell": "splheal", "Manaregeneration": "manargn", "Natureresistance": "natres", "Fireresistance": "firres", "Frostresistance": "frores",
       "Shadowresistance": "shares", "Arcaneresistance": "arcres", "Hasterating": "hastertng", "Parryrating": "parryrtng", "Dodgerating": "dodgertng", "Spellpenetration": "splpen", "Weapon Speed": "speed", "DPS": "dps",
       "Holyspell": "holsplpwr", "Frostspell": "frosplpwr", "Shadowspell": "shasplpwr", "Naturespell": "natsplpwr", "Rangedattackpower": "rgdatkpwr", "Healthregeneration": "healthrgn", "Shieldblockrating": "blockrtng"}
num = lambda s: round(float(s or 0), 2)
tidy = lambda v: int(v) if v == int(v) else v
LISTS = [json.loads((ROOT / "data" / "wow_items" / f).read_text(encoding="utf-8"))["changes"] for f in ("raid_patch_2026-12-14.json", "raid_patch_2026-12-15.json")]   # applied in order
R = json.loads(F.read_text(encoding="utf-8"))
n, odd, seen = 0, Counter(), Counter()
for P, r in ((P, r) for P in LISTS for r in R["raids"]):
    for i in r["items"]:
        ch = P.get(str(i["id"]))
        seen.update(i["st"])
        if not ch:
            continue
        n += 1
        for f, (a, b) in ch.items():
            if f == "Item Level":
                i["lvl"] = int(b); continue
            if f == "Damages":
                continue                                   # the pages show DPS and speed only
            k, a, b = KEY[f], num(a), num(b)
            cur = round(i["st"].get(k, 0), 2)
            if f in SENTENCE and k not in i["st"]:
                sp = [num(x) for x in ch.get("Spellpower", [0, 0])]; same = i["st"].get("splpwr", 0) if "Spellpower" not in ch else None
                old = {a, a + (same if same is not None else sp[0])}; hit = 0
                for t in (i.get("effects") or {}).values():
                    for m, e in enumerate(t):
                        x = re.search(SENTENCE[f], e)
                        if not x or (f == "Healingspell" and "spell" in e.lower()):
                            continue
                        v, was = float(x[2]) * (10 if f == "Expertiserating" else 1), a
                        if abs(v - a) < .01: new = b
                        elif f == "Healingspell" and v in old: new = b + (same if same is not None else sp[1])
                        else: continue
                        t[m] = e[:x.start(2)] + (f"{new / 10:.1f}" if f == "Expertiserating" else str(tidy(new))) + e[x.end(2):]; hit += 1
                if hit or i["st"].get("spldmg") and f == "Healingspell" and ch.get("Damagespell") == ch[f]:
                    continue                               # (one "damage and healing" line on the page: Damagespell moved it)
            if abs(cur - a) > .02 and abs(cur - b) > .02 and FIXED.get((i["id"], f)) != cur:
                odd[f] += 1; print("left alone:", i["id"], i["name"], f, "page", cur, "list", a, "->", b); continue
            if b:
                i["st"][k] = tidy(b)
            else:
                i["st"].pop(k, None)
            if f == "DPS" and "rgddps" in i["st"]:
                i["st"]["rgddps"] = tidy(b)
print(n, "items,", dict(odd)); print(dict(seen))
if __name__ == "__main__":
    import sys
    if "--check" not in sys.argv:
        F.write_text(json.dumps(R, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
