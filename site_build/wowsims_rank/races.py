"""Every spec played by every race its class can be, with the WoWSims Forever engine (MIT): which race to pick, shown in each spec guide and on the races pages (2026-12-12).

DPS specs and tanks: the preset the guides show (requests/page_*.json), only the race changes: same gear, talents, rotation, consumables, buffs and seed. The engine applies the race's base
stats and its racials (sim/core/racials.go), the active ones being cast by the preset's own rotation. DPS for damage dealers, threat per second for tanks.
Healers: the engine has no healing rotation. Their character sheet is computed for every race (computeStats) with Wowhead's BiS list (data/wow_healer_bis_power.json); wow_race_pick.py turns
it into the output of one spell. It is a calculation, and the site says so.
usage: py races.py [--iterations 20000] [--spec warrior_fury] [--workers 14] -> data/wow_races_wowsims.json"""
import argparse, copy, json, os, subprocess, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import max_builds

HERE = Path(__file__).parent
PROJECT = HERE.parents[1]
CLONE = Path(os.environ.get("WOWSIMS_DIR", PROJECT.parent / "wowsims-forever"))
CLI = CLONE / "bin" / ("wowsimcli.exe" if os.name == "nt" else "wowsimcli")
ns = {"CLONE": CLONE, "Path": Path, "os": os, "PROJECT": PROJECT, "HERE": HERE, "json": json}
for line in (HERE / "details.py").read_text(encoding="utf-8").splitlines():
    if line.startswith(("GO ", "GO=", "GOROOT", "EXEC", "WASM")):
        exec(line, ns)
ap = argparse.ArgumentParser()
ap.add_argument("--iterations", type=int, default=20000)
ap.add_argument("--spec", default=None)
ap.add_argument("--workers", type=int, default=14)
ap.add_argument("--out", default=str(PROJECT / "data" / "wow_races_wowsims.json"))
a = ap.parse_args()

ENUM = {"human": "RaceHuman", "orc": "RaceOrc", "dwarf": "RaceDwarf", "nightelf": "RaceNightElf", "undead": "RaceUndead", "tauren": "RaceTauren", "gnome": "RaceGnome", "troll": "RaceTroll",
        "skyborne-alliance": "RaceHighOrderSkyborne", "skyborne-horde": "RaceWindshaperSkyborne"}
TANKS = {"warrior_protection": "warrior_prot_offensive", "paladin_protection": "paladin_protection_default", "druid_bear": "druid_feralbear_bear"}
HEALERS = {"paladin/holy": "paladin_retribution", "priest/holy": "priest_shadow", "priest/discipline": "priest_shadow", "shaman/restoration": "shaman_elemental", "druid/restoration": "druid_balance"}
load = lambda n: json.loads((PROJECT / "data" / n).read_text(encoding="utf-8"))
playable = {k: v["classes"] for k, v in load("wow_racials.json")["races"].items()}
by = load("wow_ranking_wowsims_by_spec.json")
reqs = {}
for page in (HERE / "requests").glob("page_*.json"):
    reqs.update(json.loads(page.read_text(encoding="utf-8")))
reqs.update(max_builds.requests())
label = {r["spec"]: r["label"] for r in by["specs"]} | TANKS


def base(lab, race):
    q = copy.deepcopy(reqs[lab])
    q.pop("_bm", None); q.pop("requestId", None)
    q["simOptions"] = {"iterations": a.iterations, "randomSeed": "101"}
    q["raid"]["parties"][0]["players"][0]["race"] = ENUM[race]
    return q


def run(job):
    spec, race = job
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(base(label[spec], race), f)
    r = subprocess.run([str(CLI), "sim", "--infile", f.name], capture_output=True, text=True, cwd=CLONE)
    os.unlink(f.name)
    try:
        p = json.loads(r.stdout)["raidMetrics"]["parties"][0]["players"][0]
    except Exception:
        raise SystemExit(f"{job}: {(r.stderr or r.stdout)[-600:]}")
    m = p["threat" if spec in TANKS else "dps"]
    casts = {str(x["id"].get("spellId")): round(sum(t.get("casts", 0) for t in x.get("targets", [])) / a.iterations, 2) for x in p.get("actions", []) if x["id"].get("spellId") in
             (20572, 20554, 1259799, 1259812, 1259813, 1259817, 1259821, 1259823, 1259705)}
    return {"race": race, "mean": round(m["avg"], 2), "sem": round(m.get("stdev", 0) / a.iterations ** .5, 3), "racial_casts": casts}


out = {"engine_commit": by["engine_commit"], "generated": time.strftime("%Y-%m-%d"), "iterations": a.iterations, "fightLen": 180, "specs": {}, "healers": {}}
if a.spec and Path(a.out).exists():
    old = json.loads(Path(a.out).read_text(encoding="utf-8")); out["specs"], out["healers"] = old["specs"], old["healers"]
jobs = [(s, r) for s in label for r in ENUM if s.split("_")[0] in playable[r] and a.spec in (None, s)]
t0 = time.time()
with ThreadPoolExecutor(a.workers) as ex:
    res = list(ex.map(run, jobs))
for s in dict.fromkeys(s for s, _ in jobs):
    rows = sorted((x for (k, _), x in zip(jobs, res) if k == s), key=lambda x: -x["mean"])
    out["specs"][s] = {"label": label[s], "unit": "TPS" if s in TANKS else "DPS", "preset_race": next(k for k, v in ENUM.items() if v == reqs[label[s]]["raid"]["parties"][0]["players"][0]["race"]), "rows": rows}
    print(f"{s:22}", " ".join(f'{x["race"]}:{x["mean"]:.1f}({x["mean"] / rows[0]["mean"] * 100 - 100:+.2f}){x["racial_casts"] or ""}' for x in rows), flush=True)
if not a.spec:
    tmp = Path(tempfile.mkdtemp())
    sheets = {}
    for h, src in HEALERS.items():
        for r in ENUM:
            if h.split("/")[0] in playable[r]:
                q = base(label[src], r); p = q["raid"]["parties"][0]["players"][0]
                p["equipment"] = {"items": [{"id": i} for i in load("wow_healer_bis_power.json")["specs"][h]["items"]]}
                p["talentsString"] = "--"
                p.pop("rotation", None); p.pop("itemSwap", None)
                sheets[f"{h}|{r}"] = q
    (tmp / "in.json").write_text(json.dumps(sheets), encoding="utf-8")
    print(subprocess.run(["node", str(HERE / "stats.mjs"), str(ns["EXEC"]), str(ns["WASM"]), str(tmp / "in.json"), str(tmp / "out.json")], capture_output=True, text=True).stdout)
    for k, v in json.loads((tmp / "out.json").read_text(encoding="utf-8")).items():
        h, r = k.split("|"); fs, ps = v["finalStats"]["stats"], v["finalStats"]["pseudoStats"]
        out["healers"].setdefault(h, []).append({"race": r, "int": round(fs[3], 1), "spi": round(fs[13], 1), "heal": round(fs[4], 1), "sp": round(fs[5], 1), "mana": round(max(fs[30:31]), 0), "crit": round(ps[15], 3), "haste": round(ps[22], 3), "cast_mult": ps[19]})
        print(k, out["healers"][h][-1])
Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
print(f"{len(jobs)} runs in {time.time() - t0:.0f}s -> {a.out}")
