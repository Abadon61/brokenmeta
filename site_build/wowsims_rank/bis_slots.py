"""Best item per slot for every ranked DPS spec, measured with the WoWSims Forever engine (MIT).

For each spec, the build is the best WoWSims preset (data/wow_ranking_wowsims_by_spec.json, request in requests/page_*.json).
For each equipment slot, every candidate item from our dungeon and raid data is put in that slot in place of the preset's
item (same enchant kept), and the whole fight is simulated again: the DPS gain or loss against the preset is the item's
value for that spec. Rings and trinkets are tried in both slots, the better one is kept.

Candidates: the items our pages already advise (wow_bis_optimizer.dungeon_picks rules: class proficiency, armor type at
level 60, Enhancement / Feral two-handers, no caster item for a physical spec), required level 55 or more, the PRE_TOP best per
slot by our stat weights, plus the preset's own item. Fight: the preset's (180 s +-5, one boss, Hyjal Summit), ITER fights,
same seed for every run so the differences are not drowned in noise.
usage: py bis_slots.py [--iterations 3000] [--top 10] [--spec warrior_fury] -> data/wow_bis_slots.json"""
import argparse, copy, json, os, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
PROJECT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))
CLONE = Path(os.environ.get("WOWSIMS_DIR", PROJECT.parent / "wowsims-forever"))
CLI = CLONE / "bin" / ("wowsimcli.exe" if os.name == "nt" else "wowsimcli")

ap = argparse.ArgumentParser()
ap.add_argument("--iterations", type=int, default=3000)
ap.add_argument("--top", type=int, default=10)
ap.add_argument("--spec", default=None)
ap.add_argument("--workers", type=int, default=12)
ap.add_argument("--out", default=str(PROJECT / "data" / "wow_bis_slots.json"))
a = ap.parse_args()

import build_site as B          # noqa: E402  (race / class base stats for the stat weights)
import wow_bis_optimizer as O   # noqa: E402

# WoWSims equipment order (ItemSlot enum) and our data's slot codes that can go there
WS_SLOTS = ["head", "neck", "shoulder", "back", "chest", "wrist", "hands", "waist", "legs", "feet",
            "finger1", "finger2", "trinket1", "trinket2", "main_hand", "off_hand", "ranged"]
CODES = {0: {1}, 1: {2}, 2: {3}, 3: {16}, 4: {5, 20}, 5: {9}, 6: {10}, 7: {6}, 8: {7}, 9: {8}, 10: {11}, 12: {12},
         14: {13, 21, 17}, 15: {13, 22, 14, 23}, 16: {15, 25, 26, 28}}
PAIRS = {10: 11, 12: 13}
# WoWSims spec id -> our sim60 spec id (stat weights + slot rules); Survival has no sim60 profile: Marksmanship weights,
# its two-handed melee weapon checked against the Hunter's proficiency
SIM60 = {"hunter_beastmastery": "hunter_beast_mastery", "hunter_melee": "hunter_marksmanship"}
SKIP = {"warrior_protection", "paladin_protection", "druid_bear"}


def pool():
    items = {}
    for f, key in (("wow_dungeons/dungeons.json", "dungeons"), ("wow_raids/raids.json", "raids")):
        data = json.loads((PROJECT / "data" / f).read_text(encoding="utf-8"))
        for z in data[key]:
            if key == "raids" and not (z.get("info") or {}).get("media"):
                continue                                   # a raid without a page (not open yet)
            zname = z["name"] if isinstance(z["name"], dict) else {"en": z["name"], "fr": z["name"]}
            for it in z.get("items", []):
                if (it.get("req") or 0) < 55 or not it.get("st"):
                    continue
                it = dict(it, zone_id=z["id"], zone=zname, zone_kind=key[:-1])
                items.setdefault(it["id"], it)
    return list(items.values())


def prerank(sid60, ws_spec, cls, items):
    """{ws slot index: [item, ...]} best PRE_TOP per slot by our stat weights, after our advice rules."""
    out = {}
    w = O._cached_weights(sid60, O._spec_baseline(sid60, B.OP_RACE_BASE_STATS, B.OP_CLASS_BONUS_STATS))
    weapons = O.WEAPON_PROFICIENCY.get(cls, set())
    for it in items:
        picked = O.dungeon_picks(sid60, [it], 60, B.OP_RACE_BASE_STATS, B.OP_CLASS_BONUS_STATS, top=1)
        val = picked[0][1] if picked else None
        if val is None and ws_spec == "hunter_melee" and it["slot"] == 17 and (it.get("type") or {}).get("en") in weapons:
            st = it.get("st", {})
            if st.get("agi") or st.get("atkpwr") or st.get("str"):
                val = O._score(w["stats"], O._item_stat_contribution(sid60, it)) + w["wdps"] * st.get("dps", 0)
        if val is None:
            continue
        for idx, codes in CODES.items():
            if it["slot"] in codes:
                out.setdefault(idx, []).append((val, it))
    return {k: [it for _, it in sorted(v, key=lambda x: -x[0])[:a.top]] for k, v in out.items()}


def run(req):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(req, f)
    try:
        r = subprocess.run([str(CLI), "sim", "--infile", f.name], capture_output=True, text=True, cwd=CLONE)
        return json.loads(r.stdout)["raidMetrics"]["dps"]["avg"]
    except Exception:
        return None
    finally:
        os.unlink(f.name)


def with_item(base, idx, item):
    req = copy.deepcopy(base)
    eq = req["raid"]["parties"][0]["players"][0]["equipment"]["items"]
    while len(eq) < 17:
        eq.append({})
    old = eq[idx] or {}
    new = {"id": item["id"]}
    if old.get("enchant"):
        new["enchant"] = old["enchant"]
    eq[idx] = new
    if idx == 14 and item["slot"] == 17:
        eq[15] = {}                                        # a two-hander frees the off hand
    return req


by_spec = json.loads((PROJECT / "data" / "wow_ranking_wowsims_by_spec.json").read_text(encoding="utf-8"))
reqs = {}
for page in (HERE / "requests").glob("page_*.json"):
    reqs.update(json.loads(page.read_text(encoding="utf-8")))
items = pool()
out = {"engine": by_spec["engine"], "engine_commit": by_spec["engine_commit"], "generated": time.strftime("%Y-%m-%d %H:%M"),
       "iterations": a.iterations, "top": a.top, "specs": {}}
prev = Path(a.out)
if a.spec and prev.exists():
    out["specs"] = json.loads(prev.read_text(encoding="utf-8")).get("specs", {})
t0 = time.time()
for row in by_spec["specs"]:
    ws_spec = row["spec"]
    if ws_spec in SKIP or (a.spec and ws_spec != a.spec):
        continue
    sid60 = SIM60.get(ws_spec, ws_spec)
    cls = ws_spec.split("_")[0]
    base = copy.deepcopy(reqs[row["label"]])
    base.pop("_bm", None); base.pop("requestId", None)
    base["simOptions"] = {"iterations": a.iterations, "randomSeed": "101"}
    eq = base["raid"]["parties"][0]["players"][0]["equipment"]["items"]
    cands = prerank(sid60, ws_spec, cls, items)
    preset_2h = any(it.get("id") == eq[14].get("id") and it["slot"] == 17 for it in items) or not (eq[15] if len(eq) > 15 else {})
    jobs = []
    for idx, lst in cands.items():
        if idx == 15 and preset_2h:
            continue                                       # no off hand in a two-handed build
        for it in lst:
            if idx == 14 and (it["slot"] == 17) != preset_2h:
                continue                                   # keep the build's weapon structure
            if it["id"] in [x.get("id") for x in eq]:
                continue                                   # already worn
            jobs.append((idx, it))
            if idx in PAIRS:
                jobs.append((PAIRS[idx], it))
    with ThreadPoolExecutor(a.workers) as ex:
        base_dps = run(base)
        res = list(ex.map(lambda j: run(with_item(base, j[0], j[1])), jobs))
    slots = {}
    for (idx, it), dps in zip(jobs, res):
        if dps is None:
            continue
        key = PAIRS.get(idx, idx) if idx in (11, 13) else idx
        key = min(key, {11: 10, 13: 12}.get(key, key))
        d = round(dps - base_dps, 1)
        cur = slots.setdefault(key, {})
        if it["id"] not in cur or d > cur[it["id"]]["delta"]:
            cur[it["id"]] = {"id": it["id"], "name": it["name"], "q": it.get("q"), "icon": it.get("icon"), "ilvl": it.get("lvl"),
                             "type": it.get("type"), "src": it.get("src"), "zone_id": it["zone_id"], "zone": it["zone"],
                             "zone_kind": it["zone_kind"], "delta": d}
    worn = {idx: (eq[idx] or {}).get("id") for idx in range(min(len(eq), 17))}
    out["specs"][ws_spec] = {"label": row["label"], "preset": row.get("preset"), "base_dps": round(base_dps, 1), "worn": worn,
                             "slots": {WS_SLOTS[k]: sorted(v.values(), key=lambda x: -x["delta"]) for k, v in sorted(slots.items())}}
    print(f"{ws_spec:24} base {base_dps:7.1f}  {len(jobs):3} swaps  {time.time() - t0:5.0f}s", flush=True)
    Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
print("done", a.out)
