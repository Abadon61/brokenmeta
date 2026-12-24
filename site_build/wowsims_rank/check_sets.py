"""Before publishing: are the sets of data/ at least as good as those of an earlier commit, in the engine as it is now?
Compares wow_bis_sets (trans, final), wow_bis_start (start) and wow_tier_dps (t0, t05, t1). Writes nothing. Exit code 1 if a set got worse.
usage: py -3.11 check_sets.py [--rev HEAD] [--spec a,b]"""
import argparse, json, subprocess, sys
from pathlib import Path

F = Path(__file__).resolve().with_name("bis_sets.py")
ap = argparse.ArgumentParser()
ap.add_argument("--rev", default="HEAD")
ap.add_argument("--spec", default=None)
a = ap.parse_args()
sys.argv = [str(F)]
src, g = F.read_text(encoding="utf-8"), {"__file__": str(F), "__name__": "bis_sets"}
exec(compile(src[:src.index("\ndef published(")], str(F), "exec"), g)      # the functions only: the passes below them do not run
R = F.parents[2]
new = lambda f: json.loads((R / "data" / f).read_text(encoding="utf-8"))["specs"]
old = lambda f: json.loads(subprocess.run(["git", "show", f"{a.rev}:data/{f}"], capture_output=True, cwd=R, check=True).stdout)["specs"]
ids = lambda l: tuple((x["id"] if isinstance(x, dict) else x) if x else 0 for x in l)


def sets(load, s):
    b, st, t = (load(f).get(s, {}) for f in ("wow_bis_sets.json", "wow_bis_start.json", "wow_tier_dps.json"))
    out = {k: ids(b[k]["items"]) for k in ("trans", "final") if b.get(k)}
    if st.get("start"):
        out["start"] = ids(st["start"]["items"])
    return out | {f"{k} {n}p": ids(v["items"]) for k, d in t.get("tiers", {}).items() for n, v in d.items() if n != "set"}


worse = 0
for row in g["by"]["specs"]:
    s = row["spec"]
    if a.spec and s not in a.spec.split(","):
        continue
    o, n = sets(old, s), sets(new, s)
    k = [x for x in n if x in o and o[x] != n[x]]
    if not k:
        continue
    v = g["character"](row).dps([q for x in k for q in (o[x], n[x])], 10000)
    for i, x in enumerate(k):
        bad = v[2 * i] > v[2 * i + 1] + 1
        worse += bad
        print(f"{s:22} {x:8} {v[2*i]:7.1f} -> {v[2*i+1]:7.1f}" + ("   WORSE" if bad else ""), flush=True)
print(f"{worse} set(s) worse than {a.rev}")
sys.exit(bool(worse))
