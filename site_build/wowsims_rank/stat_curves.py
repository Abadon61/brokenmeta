"""What more of each stat is worth to every ranked DPS spec, with the WoWSims Forever engine (MIT) on the build the guides show (2026-12-12).

For each spec: the best preset (data/wow_ranking_wowsims_by_spec.json, request in requests/page_*.json), then the same fight with more and more of ONE
stat added to the character (the engine's own bonusStats field), same seed everywhere. The character sheet of the engine (computeStats) gives the total the
player reads for that stat, before and after: the guides show "hit 9 % -> 17 %", not only the points added.
Rating rules (client, sim/core/base_stats_auto_gen.go): 10 hit = 1 %, 14 crit = 1 %, 10 haste = 1 %.
usage: py stat_curves.py [--iterations 10000] [--spec warrior_fury] [--workers 14] -> data/wow_stat_curves.json"""
import argparse, copy, json, os, subprocess, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
PROJECT = HERE.parents[1]
CLONE = Path(os.environ.get("WOWSIMS_DIR", PROJECT.parent / "wowsims-forever"))
CLI = CLONE / "bin" / ("wowsimcli.exe" if os.name == "nt" else "wowsimcli")
SRC = (HERE / "details.py").read_text(encoding="utf-8")
ns = {"CLONE": CLONE, "Path": Path, "os": os, "PROJECT": PROJECT, "HERE": HERE, "json": json}
for line in SRC.splitlines():                       # the WebAssembly build and its loader: same paths as details.py
    if line.startswith(("GO ", "GO=", "GOROOT", "EXEC", "WASM")):
        exec(line, ns)
EXEC, WASM = ns["EXEC"], ns["WASM"]

ap = argparse.ArgumentParser()
ap.add_argument("--iterations", type=int, default=10000)
ap.add_argument("--spec", default=None)
ap.add_argument("--workers", type=int, default=14)
ap.add_argument("--out", default=str(PROJECT / "data" / "wow_stat_curves.json"))
a = ap.parse_args()

SKIP = {"warrior_protection", "paladin_protection", "druid_bear"}
# stat -> (indexes in the engine's Stat enum, points added at each step). Attack power on an item raises melee and ranged attack power alike.
FINE, WIDE = list(range(0, 201, 10)), list(range(0, 201, 40))
STEPS = {"hitrtng": ([17], FINE), "critstrkrtng": ([18], WIDE), "hastertng": ([19], WIDE), "atkpwr": ([14, 15], WIDE), "splpwr": ([5], WIDE),
         "str": ([0], WIDE), "agi": ([1], WIDE), "int": ([3], WIDE), "spi": ([13], WIDE)}
CASTER = {"mage", "warlock", "priest"}


def stats_of(spec):
    cls = spec.split("_")[0]
    s = ["hitrtng", "critstrkrtng", "hastertng"]
    if cls in CASTER or spec in ("shaman_elemental", "druid_balance"):
        return s + ["splpwr", "int", "spi"]
    s += ["atkpwr", "str", "agi"]
    return s + (["splpwr", "int"] if cls in ("shaman", "paladin") else ["int"] if cls == "hunter" else [])


def bump(base, stat, pts):
    req = copy.deepcopy(base)
    b = req["raid"]["parties"][0]["players"][0].setdefault("bonusStats", {"apiVersion": 4, "stats": [0] * 40, "pseudoStats": [0] * 40})
    for i in STEPS[stat][0]:
        b["stats"][i] += pts
    return req


def run(req):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(req, f)
    try:
        r = subprocess.run([str(CLI), "sim", "--infile", f.name], capture_output=True, text=True, cwd=CLONE)
        d = json.loads(r.stdout)["raidMetrics"]["dps"]
        return d["avg"], d.get("stdev", 0)
    finally:
        os.unlink(f.name)


def sheet(p):
    fs, ps = p["finalStats"]["stats"], p["finalStats"]["pseudoStats"]
    g = lambda arr, i: round(arr[i], 2) if i < len(arr) else 0
    return {"str": g(fs, 0), "agi": g(fs, 1), "int": g(fs, 3), "spi": g(fs, 13), "splpwr": g(fs, 5), "atkpwr": g(fs, 14), "rap": g(fs, 15),
            "hit": {"melee": g(ps, 12), "offhand": g(ps, 28), "ranged": g(ps, 24), "spell": g(ps, 13)}, "crit": {"melee": g(ps, 14), "ranged": g(ps, 25), "spell": g(ps, 15)},
            "haste": {"melee": g(ps, 20), "ranged": g(ps, 21), "spell": g(ps, 22)}, "exp": g(ps, 27), "hit_r": g(fs, 17), "crit_r": g(fs, 18), "haste_r": g(fs, 19)}


by_spec = json.loads((PROJECT / "data" / "wow_ranking_wowsims_by_spec.json").read_text(encoding="utf-8"))
reqs = {}
for page in (HERE / "requests").glob("page_*.json"):
    reqs.update(json.loads(page.read_text(encoding="utf-8")))
out = {"engine": by_spec["engine"], "engine_commit": by_spec["engine_commit"], "generated": time.strftime("%Y-%m-%d %H:%M"), "iterations": a.iterations, "specs": {}}
if a.spec and Path(a.out).exists():
    out["specs"] = json.loads(Path(a.out).read_text(encoding="utf-8")).get("specs", {})
t0 = time.time()
tmp = Path(tempfile.mkdtemp())
for row in by_spec["specs"]:
    spec = row["spec"]
    if spec in SKIP or (a.spec and spec != a.spec):
        continue
    base = copy.deepcopy(reqs[row.get("base", row["label"])])
    base.pop("_bm", None); base.pop("requestId", None)
    base["simOptions"] = {"iterations": a.iterations, "randomSeed": "101"}
    stats = stats_of(spec)
    sheets = {"base": base, **{s: bump(base, s, STEPS[s][1][-1]) for s in stats}}
    (tmp / "in.json").write_text(json.dumps(sheets), encoding="utf-8")
    subprocess.run(["node", str(HERE / "stats.mjs"), str(EXEC), str(WASM), str(tmp / "in.json"), str(tmp / "st.json")], check=True, capture_output=True)
    sh = {k: sheet(v) for k, v in json.loads((tmp / "st.json").read_text(encoding="utf-8")).items()}
    jobs = [(s, p) for s in stats for p in STEPS[s][1][1:]]
    with ThreadPoolExecutor(a.workers) as ex:
        res = list(ex.map(lambda j: run(base if j is None else bump(base, *j)), [None] + jobs))
    b0, sd = res[0]
    eq = base["raid"]["parties"][0]["players"][0]["equipment"]["items"]
    out["specs"][spec] = {"label": row["label"], "base_dps": round(b0, 2), "sem": round(sd / a.iterations ** .5, 2), "sheet": sh["base"],
                          "stats": {s: {"max": sh[s], "points": [[0, 0.0]] + [[p, round(v[0] - b0, 2)] for (k, p), v in zip(jobs, res[1:]) if k == s]} for s in stats}}
    print(f"{spec:24} base {b0:7.1f}  {len(jobs):3} runs  {time.time() - t0:5.0f}s", flush=True)
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
print("done", a.out)
