"""Measures the improved builds shown in the spec guides (wow_tuned.py), after bis_sets.py --final and talent_search.py. 2026-12-19.

Enhancement has hand-made variants (a visitor's talents and enchants, 2026-12-18): the best talents depend on the race. The other specs take the searched talents when they gain at least MIN DPS in raid gear.
Same fight, seed and buffs for every line: 20 000 fights of 180 s. -> data/wow_tuned_builds.json"""
import copy, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "data"
sys.path.insert(0, str(HERE))
sys.argv = ["bis_sets.py"]
_src = (HERE / "bis_sets.py").read_text(encoding="utf-8")
B = {"__file__": str(HERE / "bis_sets.py"), "__name__": "bis"}
exec(compile(_src[:_src.index("OUT = Path(a.out)")], "bis_sets.py", "exec"), B)
L = lambda f: json.loads((DATA / f).read_text(encoding="utf-8"))
MIN, ITERS, SEED = 2.0, 20000, "101"
ENH_USER = "053303102-054030210051112151-02"
# a visitor's set, with Thaloruun (278488) whose source nobody knows yet: shown apart, never as our BiS
ENH_GEAR = [[278488, 2543], [279498, 8218], [280956, 0], [18204, 7667], [280955, 1891], [278499, 7665], [280952, 2563], [278616, 0], [280954, 2543], [280953, 1887], [278921, 0], [280212, 0], [19289, 0], [278304, 0], [280206, 7662], [0, 0], [272432, 0]]


def main():
    search, sets = L("wow_talent_search.json")["specs"], L("wow_bis_sets.json")["specs"]
    out, jobs = {}, []
    for sid, t in search.items():
        S = B["Spec"](sid, B["reqs"][sets[sid]["label"]])
        gear = [[x["id"], S.ench[i] or 0] if x else [0, 0] for i, x in enumerate(sets[sid]["final"]["items"])]
        if sid == "shaman_enhancement":
            g = [[a, {1: 8218, 9: 1887}.get(i, b)] if a else [0, 0] for i, (a, b) in enumerate(gear)]
            vs = [("Dwarf", t["best"], g, ""), ("Orc", ENH_USER, g, ""), ("Orc", ENH_USER, ENH_GEAR, "thaloruun")]
        elif t["raid"][1] - t["raid"][0] >= MIN:
            vs = [(t["race"].replace("Race", ""), t["best"], gear, "")]
        else:
            continue
        out[sid] = {"ref": t["ref"], "variants": []}
        for race, tal, g, note in vs:
            v = {"race": race, "talents": tal, "gear": g, "note": note}
            out[sid]["variants"].append(v)
            for key, tt, gg in (("dps", tal, g), ("ref_dps", t["ref"], gear)):      # ref: same race, our set, the preset's talents and enchants
                q = copy.deepcopy(S.req)
                p = q["raid"]["parties"][0]["players"][0]
                p["race"], p["talentsString"] = "Race" + race, tt
                p["equipment"] = {"items": [({"id": a} | ({"enchant": b} if b else {})) if a else {} for a, b in gg]}
                q["simOptions"] = {"iterations": ITERS, "randomSeed": SEED}
                jobs.append((v, key, q))
    for (v, key, _), r in zip(jobs, B["sims"]([q for *_, q in jobs])):
        v[key] = round(r, 1)
    (DATA / "wow_tuned_builds.json").write_text(json.dumps({"iterations": ITERS, "specs": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    for sid, x in out.items():
        for v in x["variants"]:
            print(f"{sid:24}{v['race']:20}{v['ref_dps']:8} -> {v['dps']:8}  {v['talents']} {v['note']}")


main()
