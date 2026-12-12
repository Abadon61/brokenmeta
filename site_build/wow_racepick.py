"""'Which race?' pages of each class (/wow-forever/races/<class>/) and their hub (/wow-forever/races/).
Sources (nothing typed by hand except the labels):
  - data/wow_racials.json    racial abilities and the classes each race can play, from the beta client tables (wow_racials_build.py)
  - data/wow_races.json      race names, factions, icons
  - data/wow_races_wowsims.json  every spec played by every race with the WoWSims engine (wowsims_rank/races.py, 2026-12-12; replaces sim60's wow_races60.json): the
    same numbers as the race box of the spec guides (wow_racebox.py)"""
import json
from pathlib import Path

import wow_racebox

PROJECT = Path(__file__).resolve().parent.parent
CLASS_BIT = {"warrior": 1, "paladin": 2, "hunter": 4, "rogue": 8, "priest": 16, "shaman": 64, "mage": 128, "warlock": 256, "druid": 1024}
# racial spell id -> how the simulator treats it
SIMULATED = {20597, 20598, 20572, 1259799, 20591, 20554, 1259710,        # Savage (20574), Earth Fury (1259719) and Endurance (20550, health only now) left the model on 2026-10-27
             1259812, 1259821, 1259823, 1259817, 1259813,   # Eureka! (all five class versions): its +10% damage for 8 s every 120 s is simulated since the 2026-10-15 rework, not its -10% cost
             1260189, 1260201, 1259803, 1259802,             # Touch of the Grave and the rogue / warrior Expansive Mind: applied by the WoWSims engine
             9000001, 9000002}                              # announced 2026-10-26/27 (data/wow_racials_announced.json): Orc Command (pet damage), Dwarf Artisan's Precision (+1% hit)
DAMAGE_NOT_SIMULATED = {20557, 1259721, 1259707}        # bonuses against Beasts / Elementals: the simulated boss is neither


def _load(name):
    return json.loads((PROJECT / "data" / name).read_text(encoding="utf-8"))


def load_racials():
    """data/wow_racials.json (client tables, build 1.60.1.70425) with the changes Blizzard announced on 2026-10-26/27 applied (data/wow_racials_announced.json):
    spells changed ('set': desc, cooldown_s, duration_s), removed ('remove') or added ('add'); a race key without a suffix ("skyborne") covers both factions."""
    data = _load("wow_racials.json")
    ov = _load("wow_racials_announced.json")
    races = data["races"]
    for key, ch in ov["races"].items():
        for rk in [k for k in races if k == key or k.startswith(key + "-")]:
            spells = races[rk]["spells"]
            for sid, fields in (ch.get("set") or {}).items():
                for s in spells:
                    if s["id"] == int(sid):
                        s.update(fields)
            if ch.get("remove"):
                spells[:] = [s for s in spells if s["id"] not in set(ch["remove"])]
            for s in ch.get("add") or []:
                spells.append(dict(s))
    data["announced"] = ov["_source"]
    return data


def tag_of(spell_id):
    if spell_id in SIMULATED:
        return "sim"
    if spell_id in DAMAGE_NOT_SIMULATED:
        return "dmg"
    return "util"


def available():
    return (PROJECT / "data" / "wow_races_wowsims.json").exists() and (PROJECT / "data" / "wow_racials.json").exists()


def race_table(lang, cls):
    """race key -> {name, faction, icon, key, spells}: the races this class can play, with the racials it gets."""
    racials = load_racials()["races"]
    names = {}
    for r in _load("wow_races.json")["races"]:
        k = "skyborne-" + r["faction"] if r["key"] == "skyborne" else r["key"]
        names[k] = {"name": r["name"][lang], "faction": r["faction"], "icon": r["icon"]}
    bit, out = CLASS_BIT[cls["id"]], {}
    for key, rec in racials.items():
        if cls["id"] not in rec["classes"]:
            continue
        spells = [{"id": s["id"], "name": s["name"][lang], "desc": s["desc"][lang], "cd": s["cooldown_s"], "dur": s["duration_s"], "tag": tag_of(s["id"]), "icon": s["icon"]}
                  for s in rec["spells"] if not (s["class_mask"] and not (s["class_mask"] & bit))]
        out[key] = dict(names[key], key=key, spells=spells)
    return out


def build(lang, cls, ranking_rows):
    """Data of one class page. cls: wt_classes entry; ranking_rows: the DPS + tank rows of the hub ranking (spec names)."""
    sim = wow_racebox.load()
    meta = {"build": load_racials().get("build") or "", "generated": sim["generated"], "fight": sim["fightLen"], "iters": sim["iterations"]}
    races = race_table(lang, cls)
    names = {r["spec_id"]: r["spec_name"] for r in ranking_rows}
    specs = []
    for (cid, gid), sids in wow_racebox.GUIDE.items():
        if cid != cls["id"]:
            continue
        gname = next(s["name"][lang] for s in cls["specs"] if s["id"] == gid)
        for sid in sids:
            rows, _ = wow_racebox.table(lang, cid, sim["specs"][sid]["rows"], races)
            lines = [{"race": r["race"], "name": r["name"], "icon": r["icon"], "factions": [r["faction"]], "delta": r["delta"], "err": r["err"], "equiv": r["equiv"], "never": bool(r["unused"])} for r in rows]
            specs.append({"id": sid, "name": names.get(sid, gname), "tank": sim["specs"][sid]["unit"] == "TPS", "lines": lines, "path": f"wow-forever/guides/{cid}/{gid}/",
                          "best": [l["name"] for l in lines if l["equiv"]]})
    specs.sort(key=lambda s: s["tank"])
    return {"races": list(races.values()), "specs": specs, "meta": meta}
