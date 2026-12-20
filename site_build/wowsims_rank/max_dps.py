"""The highest DPS each ranked spec can reach, whatever the items: gear, enchants, talents and race searched together with the WoWSims Forever engine (MIT). 2026-12-19, user decision: the ranking
shows this number, and a better build replaces the one before it.

On top of bis_sets.py's pool: epic PvP pieces, profession-locked pieces (two professions at most, Engineering counted when the preset uses it) and EXTRA, real items whose source nobody has found yet.
Still out: items of raids that are not open, items without any known source (other than EXTRA), weapons the user ruled out for a spec, caster items on physical specs.
Starts from every build already measured (preset, both BiS sets, tier sets, searched talents, visitors' builds), so the result is never below them. The preset's rotation, consumables and buffs are kept.
usage: py max_dps.py [--spec druid_feral]   -> data/wow_max_dps.json (specs already there are done again only when named)"""
import collections, copy, json, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "data"
ONLY = sys.argv[sys.argv.index("--spec") + 1].split(",") if "--spec" in sys.argv else None
sys.argv = ["talent_search.py"]
_src = (HERE / "talent_search.py").read_text(encoding="utf-8")
TS = {"__file__": str(HERE / "talent_search.py"), "__name__": "ts"}
exec(compile(_src[:_src.index("done = L(PROJECT")], "talent_search.py", "exec"), TS)
B, RACES = TS["B"], TS["RACES"]
D, sims, info = B["D"], B["sims"], B["info"]
L = lambda f: json.loads((DATA / f).read_text(encoding="utf-8"))
OUT = DATA / "wow_max_dps.json"
EXTRA = {278488}                                            # Thaloruun, Crown of the Wild King
LOCKED = {int(k): v for k, v in json.loads((HERE / "wh_item_prof.json").read_text(encoding="utf-8")).items() if v}
B["LOCK"].clear()
_kind = B["kind"]
B["kind"] = lambda i: _kind(i) or ("unknown" if i["id"] in EXTRA else None)
ITERS, SEED = 20000, "977"


def prof(x):
    """The profession an item is locked to."""
    v = LOCKED.get(x)
    if v != "crafted":
        return v
    return next((B["PROF_ENUM"].get(s["crafted"].get("profession"), "?") for s in D[x].get("sources") or [] if "crafted" in s), "?")


class Max(B["Spec"]):
    def __init__(self, spec, req):
        super().__init__(spec, req)
        for x, l in self.pvp.items():
            self.pool[x] = list(dict.fromkeys(self.pool[x] + l))
        p = self.player()
        self.eng = {"Engineering"} & {p.get("profession1"), p.get("profession2")}

    def player(self):
        return self.req["raid"]["parties"][0]["players"][0]

    def ok(self, eq):
        return super().ok(eq) and len(self.eng | {prof(x) for x in eq if x in LOCKED}) <= 2

    def use(self, b):
        """Plays this build (race, talents, enchants) from now on."""
        p = self.player()
        p["race"], p["talentsString"], self.ench = "Race" + b["race"], b["tal"], list(b["ench"])
        self.cache = {}

    def full(self, b, n, seed="101"):
        self.use(b)
        return dict(self.request(b["gear"]), simOptions={"iterations": n, "randomSeed": seed})


def best_of(S, builds, n, seed="101"):
    v = sims([S.full(b, n, seed) for b in builds])
    return max(zip(v, range(len(v))))[1], v


def enchants(S, b):
    """The best enchant of each slot, one slot at a time, twice."""
    cls, out = B["CLASS"][S.cls], dict(b)
    for turn in range(2):
        tries = []
        for i, x in enumerate(out["gear"]):
            if not x or i in (10, 11, 12, 13):
                continue
            it = D[x]
            for e in B["DB"]["enchants"]:
                if it["type"] not in [e.get("type")] + (e.get("extraTypes") or []) or (e.get("phase") or 1) > 1 or not e.get("sources") or e.get("classAllowlist") and cls not in e["classAllowlist"]:
                    continue
                t = e.get("enchantType")
                if t == 1 and it.get("handType") != 4 or t == 2 and it.get("weaponType") != 7 or t == 4 and it.get("weaponType") != 8 or e["effectId"] == out["ench"][i]:
                    continue
                k = list(out["ench"]); k[i] = e["effectId"]
                tries.append((i, dict(out, ench=k)))
        base, *v = sims([S.full(q, 1000) for q in [out] + [t for _, t in tries]])
        top = [t for _, t in sorted(zip(v, tries), key=lambda z: -z[0])[:30]]
        base, *v = sims([S.full(q, 8000) for q in [out] + [t for _, t in top]])
        k, used = list(out["ench"]), set()
        for d, (i, t) in sorted(zip(v, top), key=lambda z: -z[0]):
            if d > base + 0.5 and i not in used:
                k[i] = t["ench"][i]; used.add(i)
        if not used:
            break
        out = dict(out, ench=k)
    return out


def talents(S, T, b):
    S.use(b)
    def score(builds, n):
        return [(v, v) for v in sims([S.full(dict(b, tal=T.text(x)), n) for x in builds])]
    return dict(b, tal=T.text(TS["search"](T, score, T.read(b["tal"]))))


def gear(S, b, wide):
    S.use(b)
    S.two_now = not b["gear"][15]
    if wide:
        return dict(b, gear=S.best([b["gear"]], True))
    S.screen(b["gear"], True)
    return dict(b, gear=S.climb(b["gear"]))


def main():
    sets, tiers, search = L("wow_bis_sets.json")["specs"], L("wow_tier_dps.json")["specs"], L("wow_talent_search.json")["specs"]
    tuned = L("wow_tuned_builds.json")["specs"]
    res = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"specs": {}}
    for row in B["by"]["specs"]:
        spec = row["spec"]
        if spec not in sets or (spec not in ONLY if ONLY else spec in res["specs"]):
            continue
        t0, T = time.time(), TS["Tree"](spec.split("_")[0])
        S = Max(spec, B["reqs"][row.get("base", row["label"])])
        race0, tal0, ench0 = S.player()["race"][4:], S.player()["talentsString"], (S.ench + [0] * 17)[:17]
        say = lambda t, v=None: print(f"{spec:22} {time.time() - t0:6.0f}s  {t} {v if v is None else round(v, 1)}", flush=True)
        ids = lambda x: tuple((y["id"] if isinstance(y, dict) else y) or 0 if y else 0 for y in x)
        races = [r for r, c in RACES.items() if S.cls in c]
        mk = lambda g, e=ench0, t=tal0, r=race0: {"gear": g, "ench": list(e), "tal": t, "race": r}
        ref = mk(ids(sets[spec]["final"]["items"]))
        gears = [mk(S.preset), mk(ids(sets[spec]["trans"]["items"])), ref] + [mk(ids(v["items"])) for k, t in tiers.get(spec, {}).get("tiers", {}).items() for n, v in t.items() if n != "set"]
        gears += [mk(tuple(x for x, _ in v["gear"]), [e for _, e in v["gear"]]) for v in tuned.get(spec, {}).get("variants", [])]
        if spec in res["specs"]:                            # a spec done again never goes down
            o = res["specs"][spec]
            gears.append(mk(tuple(x for x, _ in o["gear"]), [e for _, e in o["gear"]], o["talents"], o["race"]))
            gears += [mk(ids(v["items"]), [e for _, e in o["gear"]], o["talents"], o["race"]) for k, t in tiers.get(spec, {}).get("tiers", {}).items() for n, v in t.items() if n != "set"]   # a class set can need the talents found since
        tals = list(dict.fromkeys([tal0, search[spec]["best"]] + [v["talents"] for v in tuned.get(spec, {}).get("variants", [])] + [g["tal"] for g in gears]))
        k, v = best_of(S, gears, 5000)
        g3 = [gears[i] for _, i in sorted(zip(v, range(len(v))), reverse=True)[:3]]
        seeds = [dict(g, tal=t, race=r) for g in g3 for t in tals for r in races]
        k, v = best_of(S, seeds, 5000)
        cur = seeds[k]; say(f"start, {len(seeds)} builds", v[k])
        stages = [ref, cur]
        cur = gear(S, cur, True); stages.append(cur); say("gear"); cur = enchants(S, cur); stages.append(cur); say("enchants")
        cur = talents(S, T, cur); stages.append(cur); say("talents " + cur["tal"])
        more = [dict(cur, race=r, tal=t) for r in races for t in dict.fromkeys([cur["tal"]] + tals)]
        k, v = best_of(S, more, 8000)
        cur = more[k]; stages.append(cur); say("race " + cur["race"], v[k])
        cur = gear(S, cur, False); stages.append(cur); say("gear again")
        cur = enchants(S, cur); stages.append(cur)
        k, v = best_of(S, stages, ITERS, SEED)               # another seed: the best build must not be a lucky one
        cur = stages[k]
        by_race = dict(zip(races, (round(x, 1) for x in sims([S.full(dict(cur, race=r), ITERS, SEED) for r in races]))))
        g = cur["gear"]
        locked = sorted({prof(x) for x in g if x in LOCKED})
        res["specs"][spec] = {"label": row.get("base", row["label"]), "dps": round(v[k], 1), "was": round(v[0], 1), "race": cur["race"], "talents": cur["tal"], "gear": [[x, cur["ench"][i] if x else 0] for i, x in enumerate(g)],
                              "items": [dict(info(x), prof=prof(x), pvp=_kind(D[x]) == "pvp" and (D[x].get("quality") or 0) >= 4) if x else None for x in g], "professions": sorted(S.eng | set(locked)), "races": by_race}
        res.update(engine=B["by"]["engine"], engine_commit=B["by"]["engine_commit"], generated=time.strftime("%Y-%m-%d"), iterations=ITERS)
        OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        say(f"DONE was {v[0]:.1f}, stages {[round(x, 1) for x in v]}, now", v[k])
        print("   ", cur["race"], cur["tal"], "; ".join(f"{D[x]['name']} [{B['kind'](D[x])}{' ' + prof(x) if x in LOCKED else ''}]" for x in g if x), "\n    ench", cur["ench"], by_race, flush=True)


main()
