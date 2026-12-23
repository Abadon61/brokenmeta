"""What every consumable and every trinket adds to each spec, measured with the WoWSims Forever engine (MIT). 2026-12-20.
Character: the best build of the ranking (max_builds.py; tanks: the preset of the tank ranking), its raid buffs, a boss of no particular type, 180 s.
 - consumable: the build with its usual consumables, minus whatever takes the same place (flask, food, potion, weapon coating...) or gives the same stat (elixirs, scrolls);
   gain = fight with the consumable - fight without. A potion is tried in each place the rotation can drink it from, the best one counts.
 - trinket: both trinket slots empty; gain = the trinket worn alone - nothing.
Warriors and bears: their rotation only casts a fixed list of trinkets and explosives, so "cast the other cooldowns" is added to it (with and without alike).
Fights: SCREEN to drop what does nothing, then ITER. Needs bin/bmstat (bmbatch/stat.go.txt, go build --tags=with_db ./cmd/bmstat).
usage: py extras.py [--only consumables|trinkets] [--spec x] -> data/wow_consumables_dps.json, data/wow_trinkets_dps.json   (then extras_names.py)"""
import argparse, copy, json, os, re, subprocess, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DATA = PROJECT / "data"
CLONE = Path(os.environ.get("WOWSIMS_DIR", PROJECT.parent / "wowsims-forever"))
ap = argparse.ArgumentParser()
ap.add_argument("--only"); ap.add_argument("--spec"); ap.add_argument("--iterations", type=int, default=10000); ap.add_argument("--screen", type=int, default=3000)
ap.add_argument("--items", help="comma-separated consumable ids: re-measure only these, keep the other rows of the spec (2026-12-23)")
a = ap.parse_args()
sys.argv = sys.argv[:1]
import types              # noqa: E402
_src = (HERE / "bis_sets.py").read_text(encoding="utf-8")      # its item rules only: everything above its search (the file runs a whole search when imported)
S = types.ModuleType("bis_rules"); S.__dict__["__file__"] = str(HERE / "bis_sets.py")
exec(compile(_src[:_src.index("\nclass Spec:")], "bis_sets.py", "exec"), S.__dict__)
import max_builds as M    # noqa: E402

DB = S.DB
C = {c["id"]: c for c in DB["consumables"]}
TANKS = {"warrior_protection": "warrior_prot_offensive", "paladin_protection": "paladin_protection_default", "druid_bear": "druid_feralbear_bear"}
MISSING = {int(x) for x in re.findall(r"^\t\t(\d+), //", (CLONE / "ui/sim/constants/missing_effects_auto_gen.ts").read_text(encoding="utf-8").split("MISSING_ENCHANT_EFFECTS")[0], re.M)}
SEED = 101
_un = json.loads((DATA / "wow_consumables_unobtainable.json").read_text(encoding="utf-8"))
CLASS_ONLY = {int(x): v for x, v in _un["class_only"].items()}
NOT_NOW = {int(x) for x in _un["ids"]}      # no source open today


def sims(reqs, iters):
    """[(dps, stdev, tps)] in one engine process."""
    p = subprocess.Popen([str(CLONE / "bin" / "bmstat.exe")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(os.environ["BM_ERR"], "a") if os.environ.get("BM_ERR") else subprocess.DEVNULL, env=dict(os.environ, GOGC="500"), creationflags=0x4000 if os.name == "nt" else 0)
    res = [None] * len(reqs)
    def feed():
        for q in reqs:
            q["simOptions"] = dict(q.get("simOptions") or {}, iterations=iters, randomSeed=str(SEED))
            p.stdin.write((json.dumps(q, separators=(",", ":")) + "\n").encode())
        p.stdin.write(b"\n"); p.stdin.flush()
    th = threading.Thread(target=feed); th.start()
    for line in p.stdout:
        if line.strip() == b"end":
            break
        k, *v = line.split()
        res[int(k)] = tuple(map(float, v))
    th.join(); p.stdin.close(); p.wait()
    if None in res:
        raise RuntimeError(f"{res.count(None)} fights unanswered")
    return res                                             # (-1, 0, 0): the engine refused the fight


def base(spec, reqs, pre):
    q = copy.deepcopy(reqs["max_" + spec] if spec not in TANKS else pre[TANKS[spec]])
    q.pop("_bm", None); q.pop("requestId", None)
    for t in q["encounter"]["targets"]:
        t.pop("mobType", None)
    p = q["raid"]["parties"][0]["players"][0]
    if p["consumables"].get("mhImbueId") == 20749:         # the Paladin tank preset carries an oil nobody can craft yet: the one below
        p["consumables"]["mhImbueId"] = 20750
    rot = p["rotation"]
    if "autocastOtherCooldowns" not in json.dumps(rot):
        rot["priorityList"].insert(5, {"action": {"autocastOtherCooldowns": {}}})
    while len(p["equipment"]["items"]) < 17:
        p["equipment"]["items"].append({})
    return q


player = lambda q: q["raid"]["parties"][0]["players"][0]
EXTRA_FOOD = {12217}
STONES = (12404, 12643)
WEAPON_F = {6: ("mhImbueId", "ohImbueId", "swapMhImbueId", "swapOhImbueId"), 13: ("mhWeaponImbueId", "ohWeaponImbueId", "swapMhWeaponImbueId", "swapOhWeaponImbueId")}


def cat(c):
    t, g = c.get("type"), c.get("groupKey") or ""
    if t == 3 or g == "Hit food" or c["id"] in (22236, 22238, 22239, 23326, 23435):
        return "food"
    return {1: "potion", 2: "flask", 4: "scroll", 5: "explosive", 6: "weapon", 13: "weapon", 11: "elixir", 12: "conjured"}.get(t, "other")


def amounts(c):
    return {("s", i) for i, v in enumerate(c.get("stats") or []) if v > 0} | {("p", i) for i, v in enumerate(c.get("pseudoStats") or []) if v > 0}


elixirlike = lambda c: c.get("type") in (4, 11) or c.get("countsWithElixirs")


def conflict(c, o):
    if c["id"] == o["id"] or (c.get("groupKey") and c.get("groupKey") == o.get("groupKey")) or cat(c) == cat(o) == "explosive":
        return True
    return bool(elixirlike(c) and elixirlike(o) and amounts(c) & amounts(o))


def candidates(cls, used):
    out = []
    for c in C.values():
        if c["id"] in NOT_NOW or cls not in CLASS_ONLY.get(c["id"], [cls]):
            continue
        if c.get("classAllowlist") and S.CLASS[cls] not in c["classAllowlist"] or c.get("type") == 10:
            continue
        lv = c.get("lvl") or 0
        if c["id"] not in used and c.get("type") not in (6, 7, None) and lv < (46 if c.get("type") == 13 else 35):
            continue
        out.append(c)
    return out


def pair(q, c):
    """(without, [with, ...])"""
    w = copy.deepcopy(q); k = player(w)["consumables"]; t = c.get("type")
    extra = t in (4, 7, 11, None) or c["id"] in EXTRA_FOOD or c.get("groupKey") in ("Rum", "Hit food")
    if extra:
        for f in ("elixirIds", "extraIds"):
            k[f] = [x for x in k.get(f) or [] if x not in C or not conflict(c, C[x])]
        x = copy.deepcopy(w); player(x)["consumables"].setdefault("extraIds" if t != 11 else "elixirIds", []).append(c["id"])
        return w, [x]
    if t == 1:
        for f in ("resourcePotId", "defensivePotId", "offensivePotId"):
            k.pop(f, None)
        k["potions"] = []
        out = []
        for f in ("resourcePotId", "defensivePotId", "offensivePotId"):
            x = copy.deepcopy(w); kx = player(x)["consumables"]; kx[f] = c["id"]; kx["potions"] = [c["id"]]; out.append(x)
        return w, out
    if t == 12:
        k.pop("conjuredId", None); k["conjuredItems"] = []
        x = copy.deepcopy(w); player(x)["consumables"].update(conjuredId=c["id"], conjuredItems=[c["id"]])
        return w, [x]
    if t == 5:
        k.pop("explosiveId", None); k["extraIds"] = [x for x in k.get("extraIds") or [] if C.get(x, {}).get("type") != 5]
        x = copy.deepcopy(w); player(x)["consumables"]["explosiveId"] = c["id"]
        return w, [x]
    if t in WEAPON_F:
        swap = any(k.get(f) for f in WEAPON_F[t][2:]) or "itemSwap" in player(q) and player(q).get("enableItemSwap")
        for f in WEAPON_F[t]:
            k.pop(f, None)
        sets = [(c["id"], c["id"])] if c["id"] not in STONES else [(x, y) for x in STONES for y in STONES]   # dense stones: the sharpening one on blades, the weight on blunt weapons
        out = []
        for m, o in sets:
            x = copy.deepcopy(w); player(x)["consumables"].update({f: (m if f.startswith(("mh", "swapMh")) else o) for f in WEAPON_F[t][:4 if swap else 2]}); out.append(x)
        return w, out
    f = {2: "flaskId", 3: "foodId"}[t]
    k.pop(f, None)
    x = copy.deepcopy(w); player(x)["consumables"][f] = c["id"]
    return w, [x]


def poison(q, c, f):
    """(build without the poison of hand f, the same with c on hand f)"""
    w = copy.deepcopy(q); player(w)["consumables"].pop(f, None)
    x = copy.deepcopy(w); player(x)["consumables"][f] = c["id"]
    return w, [x]


def ids_of(k):
    return [x for f, v in k.items() if f not in ("potions", "conjuredItems") for x in (v if isinstance(v, list) else [v]) if x]


def measure(pairs):
    """[(gain dps, error, gain tps)] for [(without, [with...])], the idle ones only screened."""
    flat, where, seen = [], [], {}
    def add(q):
        key = json.dumps(q, sort_keys=True)
        if key not in seen:
            seen[key] = len(flat); flat.append(q)
        return seen[key]
    for w, xs in pairs:  # noqa: E501
        where.append((add(w), [add(x) for x in xs]))
    r = sims(flat, a.screen)
    keep, best = [], []
    for w, xs in where:
        b = max(xs, key=lambda i: r[i][0]); best.append(b)
        se = ((r[w][1] ** 2 + r[b][1] ** 2) / a.screen) ** .5
        keep.append(r[b][0] - r[w][0] > 1.0 * se or abs(r[b][2] - r[w][2]) > 8)
    idx = sorted({i for (w, _), b, k in zip(where, best, keep) if k for i in (w, b)})
    f = dict(zip(idx, sims([flat[i] for i in idx], a.iterations))) if idx else {}
    out = []
    for (w, _), b, k in zip(where, best, keep):
        if r[b][0] < 0 or r[w][0] < 0:
            out.append(None); continue
        x, y, n = (f[w], f[b], a.iterations) if k else (r[w], r[b], a.screen)
        out.append((round(y[0] - x[0], 2), round(((x[1] ** 2 + y[1] ** 2) / n) ** .5, 2), round(y[2] - x[2], 1), player(flat[b])["consumables"]))
    return out


def consumables(spec, q):
    cls, k = spec.split("_")[0], player(q)["consumables"]
    used = set(ids_of(k))
    cs = candidates(cls, used)
    if a.items:
        keep = {int(x) for x in a.items.split(",")}; cs = [c for c in cs if c["id"] in keep]
    bare = copy.deepcopy(q); player(bare)["consumables"] = {}
    hands = cls == "rogue"        # rogues: each poison measured on one hand, the other keeps the build's poison
    ps = [pair(q, c) if not (hands and C[c["id"]].get("type") == 13) else poison(q, c, "mhWeaponImbueId") for c in cs]
    oh = [i for i, c in enumerate(cs) if hands and C[c["id"]].get("type") == 13]
    m = measure(ps + [poison(q, cs[i], "ohWeaponImbueId") for i in oh])
    m, side = m[:len(cs)], dict(zip(oh, m[len(cs):]))
    hand = {}
    for i, v in side.items():
        if v and (not m[i] or v[0] > m[i][0]):
            m[i] = v
        if m[i]:
            hand[cs[i]["id"]] = "oh" if m[i] is v else "mh"
    rows = [{"id": c["id"], "cat": cat(c), "gain": g, "err": e, "tps": t, "used": c["id"] in used} | ({"hands": [k2.get("mhImbueId"), k2.get("ohImbueId")]} if c["id"] in STONES else {}) | ({"hand": hand[c["id"]]} if c["id"] in hand else {}) for c, (g, e, t, k2) in ((c, v) for c, v in zip(cs, m) if v)]
    refused = [c["id"] for c, v in zip(cs, m) if not v]
    full, none = sims([copy.deepcopy(q), bare], a.iterations)
    if a.items:       # the other rows of the spec stay as they were measured
        rows += [r for r in OLD.get(spec, {}).get("rows", []) if r["id"] not in keep]
        refused = sorted(set(refused) | {i for i in OLD.get(spec, {}).get("refused", []) if i not in keep})
    # the kit made of the best of each exclusive place, when it beats the one the build carries
    best = copy.deepcopy(q); kb = player(best)["consumables"]; by = {r["id"]: r for r in rows}; swaps = []
    for f, t in (("flaskId", 2), ("foodId", 3), ("conjuredId", 12), ("mhImbueId", 6), ("mhWeaponImbueId", 13)):
        if hands and t == 13:
            continue
        top = max((r for r in rows if C[r["id"]].get("type") == t and C[r["id"]]["id"] not in EXTRA_FOOD), key=lambda r: r["gain"], default=None)
        cur = by.get(kb.get(f))
        if top and top["gain"] > 2 * top["err"] and top["gain"] - (cur["gain"] if cur else 0) > 2 * top["err"]:
            _, xs = pair(best, C[top["id"]]); best = max(zip(xs, sims([copy.deepcopy(x) for x in xs], a.iterations)), key=lambda z: z[1][0])[0] if len(xs) > 1 else xs[0]
            kb = player(best)["consumables"]; swaps.append([f, cur and cur["id"], top["id"]])
    top = sims([best], a.iterations)[0] if swaps else full
    return {"dps": round(full[0], 1), "tps": round(full[2], 1), "bare": round(none[0], 1), "bare_tps": round(none[2], 1), "best": round(top[0], 1), "swaps": swaps, "kit": sorted(used), "refused": refused, "rows": sorted(rows, key=lambda r: -r["gain"])}


def trinkets(spec, q):
    cls = spec.split("_")[0]
    caster = cls in S.CASTERS or spec in ("shaman_elemental", "druid_balance")
    worn = [x.get("id") for x in player(q)["equipment"]["items"][12:14]]
    cs, seen = [], {}
    for i in sorted(S.D.values(), key=lambda i: i["id"] not in worn):
        if i.get("type") != 12 or (i["id"] not in worn and (not S.kind(i) or i["id"] in S.CLOSED or (i.get("phase") or 1) > 1 or S.level(i) < 48 or (i.get("quality") or 0) < 2)):
            continue
        if i.get("classAllowlist") and S.CLASS[cls] not in i["classAllowlist"]:
            continue
        st = {int(x) for x in (S.so(i).get("stats") or {})}
        if not caster and {3, 5, 6, 7, 8, 9, 10, 11} & st and not {0, 1, 14, 15} & st:
            continue
        sg = S.signature(i)
        if sg in seen:
            seen[sg].append(i["id"]); continue
        seen[sg] = [i["id"]]; cs.append(i)
    w = copy.deepcopy(q); e = player(w)["equipment"]["items"]; e[12], e[13] = {}, {}
    ps = []
    for i in cs:
        x = copy.deepcopy(w); player(x)["equipment"]["items"][12] = {"id": i["id"]}; ps.append((w, [x]))
    m = measure(ps)
    rows = [{"id": i["id"], "twins": seen[S.signature(i)][1:], "src": S.kind(i), "gain": g, "err": e_, "tps": t, "used": i["id"] in worn, "partial": i["id"] in MISSING} for i, (g, e_, t, _) in ((i, v) for i, v in zip(cs, m) if v)]
    full, none = sims([copy.deepcopy(q), copy.deepcopy(w)], a.iterations)
    rows.sort(key=lambda r: -r["gain"])
    # the two best alone, worn together: is the build's pair still the best one?
    top = [r["id"] for r in rows[:6]]
    prs = [(x, y) for n, x in enumerate(top) for y in top[n + 1:]] + [tuple(worn)]
    qs = []
    for x, y in prs:
        z = copy.deepcopy(w); player(z)["equipment"]["items"][12:14] = [{"id": x}, {"id": y}]; qs.append(z)
    d = sims(qs, a.iterations)
    pr = sorted(([x, y, round(v[0] - none[0], 1), round(v[2] - none[2], 1)] for (x, y), v in zip(prs, d)), key=lambda z: -z[2])
    return {"dps": round(full[0], 1), "tps": round(full[2], 1), "bare": round(none[0], 1), "worn": worn, "pairs": pr, "refused": [i["id"] for i, v in zip(cs, m) if not v], "rows": rows}


if __name__ == "__main__":
    reqs, pre = M.requests(), M.presets()
    commit = subprocess.run(["git", "log", "-1", "--format=%h %cs"], capture_output=True, text=True, cwd=CLONE).stdout.strip()
    specs = [x[4:] for x in reqs] + list(TANKS)
    for name, fn in (("consumables", consumables), ("trinkets", trinkets)):
        if a.only and a.only != name:
            continue
        f = DATA / f"wow_{name}_dps.json"
        out = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"specs": {}}
        OLD = copy.deepcopy(out["specs"])
        out.update(engine_commit=commit, generated=time.strftime("%Y-%m-%d"), iterations=a.iterations, screen=a.screen, fight=180)
        for s in specs:
            if a.spec and s not in a.spec.split(","):
                continue
            t0 = time.time(); r = fn(s, base(s, reqs, pre)); out["specs"][s] = r
            f.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
            print(name, s, r["dps"], "bare", r["bare"], r.get("best"), r.get("swaps") or r.get("pairs", [])[:2], "refused", r["refused"], [(x["id"], x["gain"]) for x in r["rows"][:6]], f"{time.time()-t0:.0f}s", flush=True)
