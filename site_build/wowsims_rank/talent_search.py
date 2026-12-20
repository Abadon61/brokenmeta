"""Better talents than the WoWSims preset for every ranked DPS spec, with the WoWSims Forever engine (MIT). 2026-12-18, after a visitor's Enhancement build beat ours by its talents.

Starts from the preset's 51 points and moves them: one point from a talent to another, or a whole bundle to reach a deeper talent (the points that matter least pay for it). Only legal trees (5 points per row
above, full prerequisite). Each try is fought twice, in the pre-raid preset gear and in the final BiS set, and the mean counts; a try that loses in one of the two is refused. At the end every change that
brings nothing is undone, the result is confirmed on another seed, and every race is tried with both talent builds.
Not changed: the preset's rotation. A talent that gives a new spell the rotation never casts is therefore worth nothing here, and utility (threat, range, survival) is not counted.
usage: py talent_search.py [--spec shaman_enhancement] -> data/wow_talent_search.json   (nothing on the site reads it)"""
import argparse, copy, json, re, sys, time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--spec", default="")
ap.add_argument("--races", action="store_true", help="only fill in the races of the specs already searched")
a = ap.parse_args()
HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent)]
sys.argv = ["bis_sets.py"]
_src = (HERE / "bis_sets.py").read_text(encoding="utf-8")
B = {"__file__": str(HERE / "bis_sets.py"), "__name__": "bis"}
exec(compile(_src[:_src.index("OUT = Path(a.out)")], "bis_sets.py", "exec"), B)
sims, Spec = B["sims"], B["Spec"]
OUT = PROJECT / "data" / "wow_talent_search.json"
L = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
from wow_simulator import races as _races
RACES = {r[0]: r[2] for r in _races("en")}            # race -> its classes
assert len(RACES) >= 8
CHAR = next(p for p in (Path(r"C:/Users/Vincent/AppData/Local/Temp/claude/addbd41ecfcfb8b7/ee88f8af-f8a7-4796-a913-b3dd0687b99d/scratchpad/wow-char"), HERE.parent / "dist/assets/data/wow-char") if p.exists())   # a copy: the site build empties dist
EPS = 1.0


class Tree:
    def __init__(self, cls):
        self.t = {l: L(CHAR / f"{cls}.{l}.json")["trees"] for l in ("en", "fr")}
        self.cells, self.base = [], []
        for k, t in enumerate(self.t["en"]):
            self.base.append(len(self.cells))
            for i, c in enumerate(t["cells"]):
                self.cells.append((k, c[2], c[4], c[7] + self.base[k] if c[7] >= 0 else -1, {"en": c[1], "fr": self.t["fr"][k]["cells"][i][1]}))
        self.n = [len(t["cells"]) for t in self.t["en"]]

    def read(self, s):
        out = []
        for k, p in enumerate((s.split("-") + ["", ""])[:3]):
            out += [int(c) for c in p.ljust(self.n[k], "0")]
        return tuple(out)

    def text(self, r):
        return "-".join("".join(map(str, r[b:b + n])).rstrip("0") for b, n in zip(self.base, self.n))

    def ok(self, r):
        for i, v in enumerate(r):
            if v:
                k, row, mx, pre, _ = self.cells[i]
                if v > mx or pre >= 0 and r[pre] != self.cells[pre][2] or sum(r[j] for j in range(self.base[k], self.base[k] + self.n[k]) if self.cells[j][1] < row) < 5 * row:
                    return False
        return True


def move(r, i, j):
    r = list(r); r[i] -= 1; r[j] += 1
    return tuple(r)


def search(T, score, start):
    """score(list of builds, iterations) -> [(pre-raid, raid)]"""
    cur = start
    mean = lambda p: sum(p) / 2
    for step in range(12):
        N = range(len(cur))
        one = [i for i in N if cur[i]]
        drop = {i: tuple(v - (n == i) for n, v in enumerate(cur)) for i in one}      # what each point is worth (the tree may be illegal meanwhile, the engine does not mind)
        b, *v = [mean(p) for p in score([cur, *drop.values()], 1500)]
        loss = {i: b - x for i, x in zip(drop, v)}
        tries = {m for i in one for j in N if i != j and T.ok(m := move(cur, i, j))}
        for j in N:                                        # bundles: talent j (and what it requires) up to x points, paid by the cheapest points
            for x in range(cur[j] + 1, T.cells[j][2] + 1):
                r = list(cur); r[j] = x
                p = T.cells[j][3]
                if p >= 0:
                    r[p] = T.cells[p][2]
                for rows in range(T.cells[j][1]):          # enough points above it
                    k = T.cells[j][0]
                    rng = [i for i in range(T.base[k], T.base[k] + T.n[k])]
                    while sum(r[i] for i in rng if T.cells[i][1] <= rows) < 5 * (rows + 1):
                        free = [i for i in rng if T.cells[i][1] <= rows and r[i] < T.cells[i][2]]
                        if not free:
                            break
                        r[max(free, key=lambda i: (cur[i] > 0, -T.cells[i][1]))] += 1
                keep, guard = {i for i in N if r[i] > cur[i]} | {j}, 0
                while sum(r) > sum(cur) and guard < 60:
                    guard += 1
                    can = []
                    for i in sorted((i for i in N if r[i] and i not in keep), key=lambda i: loss.get(i, 0)):
                        s = list(r); s[i] -= 1
                        if T.ok(s):
                            can.append(s); break
                    if not can:
                        break
                    r = can[0]
                if sum(r) == sum(cur) and T.ok(r):
                    tries.add(tuple(r))
        tries = [t for t in tries if t != cur]
        if not tries:
            break
        s = sorted(zip([mean(p) for p in score(tries, 600)], tries), reverse=True)[:24]
        res = score([cur] + [t for _, t in s], 6000)
        c0 = res[0]
        good = sorted(((mean(p) - mean(c0), t) for p, (_, t) in zip(res[1:], s) if min(p[0] - c0[0], p[1] - c0[1]) > -EPS), reverse=True)
        if not good or good[0][0] <= EPS:
            break
        cur = good[0][1]
        print(f"   step {step}: {len(tries)} tries, +{good[0][0]:.1f}  {T.text(cur)}", flush=True)
    while cur != start:                                    # undo what brings nothing
        back = [m for i in range(len(cur)) if cur[i] > start[i] for j in range(len(cur)) if cur[j] < start[j] and T.ok(m := move(cur, i, j))]
        if not back:
            break
        c0, *v = score([cur, *back], 10000)
        d = [mean(p) - mean(c0) for p in v]
        if max(d) < -0.5:
            break
        cur = back[d.index(max(d))]
    return cur


done = L(PROJECT / "data" / "wow_bis_sets.json")["specs"]
res = L(OUT) if OUT.exists() else {"specs": {}}
trees = {}
for row in B["by"]["specs"]:
    spec = row["spec"]
    if spec not in done or a.spec and spec not in a.spec.split(","):
        continue
    t0, cls = time.time(), spec.split("_")[0]
    T = trees.setdefault(cls, Tree(cls))
    S = Spec(spec, B["reqs"][row.get("base", row["label"])])
    p0 = S.req["raid"]["parties"][0]["players"][0]
    race0, ref = p0["race"], T.read(p0["talentsString"])
    gears = [S.request(S.preset), S.request(tuple(x["id"] if x else 0 for x in done[spec]["final"]["items"]))]
    assert T.ok(ref), (spec, "the preset is not a legal tree")
    cache = {}

    def fight(builds, n, seed="101", race=None):
        keys = [(b, g, n, seed, race) for b in builds for g in (0, 1)]
        todo = [k for k in dict.fromkeys(keys) if k not in cache]
        q = []
        for b, g, *_ in todo:
            r = copy.deepcopy(gears[g])
            p = r["raid"]["parties"][0]["players"][0]
            p["talentsString"] = T.text(b)
            p["race"] = race or race0
            r["simOptions"] = {"iterations": n, "randomSeed": seed}
            q.append(r)
        cache.update(zip(todo, sims(q) if q else []))
        return [(cache[k], cache[k2]) for k, k2 in zip(keys[::2], keys[1::2])]

    if a.races:
        if spec not in res["specs"] or res["specs"][spec]["races"]:
            continue
        best = T.read(res["specs"][spec]["best"])
    else:
        best = search(T, fight, ref)
    (r0, r1), (b0, b1) = fight([ref, best], 20000, "977")     # another seed: the gain must not be luck
    races = {}
    for r, cl in RACES.items():
        if cls in cl:
            x, y = fight([ref, best], 10000, "977", "Race" + r)
            races[r] = {"ref": [round(v, 1) for v in x], "best": [round(v, 1) for v in y]}
    ch = [{"en": c[4]["en"], "fr": c[4]["fr"], "tree": c[0], "from": ref[i], "to": best[i], "max": c[2]} for i, c in enumerate(T.cells) if ref[i] != best[i]]
    res["specs"][spec] = {"race": race0, "ref": T.text(ref), "best": T.text(best), "points": sum(best), "pre": [round(r0, 1), round(b0, 1)], "raid": [round(r1, 1), round(b1, 1)], "changes": ch, "races": races}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{spec:22} pre {r0:.1f} -> {b0:.1f}  raid {r1:.1f} -> {b1:.1f}  {T.text(ref)} -> {T.text(best)}  {time.time() - t0:.0f}s\n    ", "; ".join(f"{c['en']} {c['from']}>{c['to']}/{c['max']}" for c in ch), "\n    ", {r: v["best"] for r, v in races.items()}, flush=True)
