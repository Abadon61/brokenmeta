"""Final BiS set, transition (pre-raid) set and the road between them, for every ranked DPS spec, with the WoWSims Forever engine (MIT). 2026-12-13.

bis_slots.py tested one item at a time in the WoWSims pre-raid preset, so a hit item looked bad (the preset is already at the cap) and nobody was told what the finished character wears.
Here the WHOLE set is optimised: every move is a full fight, so caps, set bonuses and procs count.
  pool   every item of the WoWSims database with a known source today (dungeon, raid, quest, crafted, reputation, vendor, blue PvP) plus the open raids of our pages; not in it: items whose source
         nobody has found yet, random-suffix items (except the preset's), items of one faction without a twin, epic PvP pieces (rank 8 to 14, weekly cap): those are listed apart (pvp)
  trans  best set without any raid item, started from the preset
  final  best set with everything, started from trans and from the preset
  path   from trans to final, one piece at a time, always the one that brings the most at that point; `now` = the same piece alone in the trans set (negative: do not rush it)
  slots  per slot, the gap between each item and the final piece, measured in the final set
Target: level 63 boss of no particular type (some presets fight a mechanical or a dragonkin, which would favour the items made against them).
usage: py bis_sets.py [--spec shaman_enhancement] [--workers 14]   -> data/wow_bis_sets.json   (about 8 min per spec)"""
import argparse, collections, copy, json, os, re, subprocess, sys, tempfile, threading, time
from pathlib import Path

HERE = Path(__file__).parent
PROJECT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))
CLONE = Path(os.environ.get("WOWSIMS_DIR", PROJECT.parent / "wowsims-forever"))
ns = {"CLONE": CLONE, "Path": Path, "os": os, "PROJECT": PROJECT, "HERE": HERE, "json": json}
for line in (HERE / "details.py").read_text(encoding="utf-8").splitlines():
    if line.startswith(("GO ", "GO=", "GOROOT", "EXEC", "WASM")):
        exec(line, ns)
ap = argparse.ArgumentParser()
ap.add_argument("--spec", default=None)
ap.add_argument("--out", default=str(PROJECT / "data" / "wow_bis_sets.json"))
ap.add_argument("--start", action="store_true", help="second pass: the dungeon + quest set and the road from it to trans -> data/wow_bis_start.json")
ap.add_argument("--tiers", action="store_true", help="third pass: the class sets of tier 0, 0.5 and 1 worn by the finished character -> data/wow_tier_dps.json")
ap.add_argument("--final", action="store_true", help="new raid items only: the transition set is kept and the search for the final set starts from the one already found")
ap.add_argument("--max", action="store_true", help="the final set is the gear of data/wow_max_dps.json (max_dps.py), only the road and the per-slot gaps are computed")
ap.add_argument("--rev", default=None, help="git revision whose published sets are also tried (--start, --tiers), on top of those of the current file")
ap.add_argument("--redo", action="store_true", help="with --max: measure again even if the build is the same (needed when the engine changed)")
ap.add_argument("--verbose", action="store_true")
a = ap.parse_args()
from patch_items import TIER1, is_tier1  # noqa: E402
import wow_bis_optimizer as O  # noqa: E402  (weapon proficiencies, as corrected by the user)

load = lambda n: json.loads((PROJECT / "data" / n).read_text(encoding="utf-8"))
DB = json.loads((CLONE / "assets" / "database" / "db.json").read_text(encoding="utf-8"))
D = {i["id"]: i for i in DB["items"]}
FAC = {f["id"]: f["name"] for f in DB["factions"]}
RAIDS = {i["id"]: z["id"] for z in load("wow_raids/raids.json")["raids"] if (z.get("info") or {}).get("media") for i in z["items"]}
CLOSED = {i["id"] for z in load("wow_raids/raids.json")["raids"] if not (z.get("info") or {}).get("media") for i in z["items"]}
NOT_OPEN = {"Brood of Nozdormu"}
UNMODELLED = {int(x) for x in re.findall(r"^\s*//\s*\{ItemID: (\d+)", (CLONE / "sim/common/forever/stat_bonus_procs_auto_gen.go").read_text(encoding="utf-8"), re.M)}
CLASS = {"warrior": 1, "paladin": 2, "hunter": 3, "rogue": 4, "priest": 5, "shaman": 7, "mage": 8, "warlock": 9, "druid": 11}
ARMOR_MAX = {"warrior": 4, "paladin": 4, "hunter": 3, "shaman": 3, "rogue": 2, "druid": 2, "priest": 1, "mage": 1, "warlock": 1}
WEAPON = {1: "Axes", 2: "Daggers", 3: "Fist Weapons", 4: "Maces", 6: "Polearms", 8: "Staves", 9: "Swords"}
RANGED = {"warrior": {1, 2, 3, 4}, "rogue": {1, 2, 3, 4}, "hunter": {1, 2, 3}, "druid": {6}, "paladin": {7}, "shaman": {8}, "priest": {5}, "mage": {5}, "warlock": {5}}
TYPE = {1: 0, 2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 6, 8: 7, 9: 8, 10: 9}
PROF_ENUM = {1: "Alchemy", 2: "Blacksmithing", 3: "Enchanting", 4: "Engineering", 5: "Herbalism", 8: "Leatherworking", 9: "Mining", 10: "Skinning", 11: "Tailoring"}
CASTERS = {"mage", "warlock", "priest"}
SKIP = {"warrior_protection", "paladin_protection", "druid_bear"}
so = lambda i: (i.get("scalingOptions") or {}).get("0") or {}


T1 = {i["id"] for i in D.values() if is_tier1(i)}         # raid tier 1: bought with a token, so the database gives no source (user, 2026-12-14)
RAIDS.update({x: TIER1[D[x]["type"]][0] for x in T1})
_ZONE = {z["zone"]: z["id"] if (z.get("info") or {}).get("media") else "" for z in load("wow_raids/raids.json")["raids"]}   # raid zones; "" = not open yet
ONYXIA_HEAD = {"For All To See", "Celebrating Good Times"}  # quest rewards that cost a raid boss's head
for _i in D.values():                                   # raid pieces our raid pages do not list yet (new sources of 2026-12-14), and the rewards of the Onyxia head quest
    _s = [next(iter(x.items())) for x in _i.get("sources") or []]
    if _i["id"] in RAIDS or not _s:
        continue
    _r = [_ZONE[v["zoneId"]] if k == "drop" and v.get("zoneId") in _ZONE else "onyxias-lair" if k == "quest" and v.get("name") in ONYXIA_HEAD else None for k, v in _s]
    if None in _r:
        continue                                           # also found outside a raid
    if any(_r):
        RAIDS[_i["id"]] = next(r for r in _r if r)
    else:
        CLOSED.add(_i["id"])
for _i in D.values():                                   # a raid drop that a vendor also sells does not need the raid
    if any("soldBy" in s for s in _i.get("sources") or []):
        RAIDS.pop(_i["id"], None)


def kind(i):
    """raid / dungeon / world / quest / craft / rep / vendor / pvp, or None when nobody knows where it comes from."""
    if i["id"] in RAIDS:
        return "raid"
    for s in i.get("sources") or []:
        k, v = next(iter(s.items()))
        if k == "rep" and FAC.get(v.get("repFactionId")) in NOT_OPEN:
            continue
        return {"drop": "drop", "crafted": "craft", "quest": "quest", "rep": "rep", "soldBy": "vendor", "pvp": "pvp"}[k]
    return None


def level(i):
    """Required level; quest rewards and the whole dungeon set 2 (tier 0.5) have none in the database: they were wrongly left out until 2026-12-14."""
    return i.get("reqLvl") or (60 if (so(i).get("ilvl") or 0) >= 55 else 0)


def signature(i):
    return json.dumps([i.get(k) for k in ("type", "armorType", "weaponType", "handType", "rangedWeaponType", "weaponSpeed", "itemEffects", "classAllowlist", "mobTypes")] + [so(i)], sort_keys=True)


_sides = collections.defaultdict(set)
for _i in D.values():
    _sides[signature(_i)].add(_i.get("factionRestriction") or 0)


_lock = HERE / "wh_item_prof.json"                       # item_professions.py: pieces only one profession can wear, or only their crafter can have
LOCK = {int(k) for k, v in json.loads(_lock.read_text(encoding="utf-8")).items() if v} if _lock.exists() else set()


DUAL = ("hunter", "rogue", "warrior")                   # SPEC_CAN_DUAL_WIELD of the engine: nobody else holds a weapon in the off hand


def pool(spec, preset):
    """{slot index: [item id]} the class can wear today; epic PvP pieces apart."""
    cls, out, pvp = spec.split("_")[0], collections.defaultdict(list), collections.defaultdict(list)
    caster = cls in CASTERS or spec in ("shaman_elemental", "druid_balance")
    seen = set()
    names = O.WEAPON_PROFICIENCY[cls]
    for i in D.values():
        k, st, t = kind(i), {int(x): v for x, v in (so(i).get("stats") or {}).items()}, i.get("type")
        if not k or not t or i["id"] in CLOSED or i["id"] in LOCK or i.get("requiredProfession") or (i.get("phase") or 1) > 1 or level(i) < 45 or (i.get("quality") or 0) < 2 or i.get("randomSuffixOptions"):
            continue
        if i.get("classAllowlist") and CLASS[cls] not in i["classAllowlist"]:
            continue
        if i.get("factionRestriction") and not (0 in _sides[signature(i)] or {1, 2} <= _sides[signature(i)]):
            continue
        sig = signature(i) + str(i.get("setId") or "")
        if sig in seen:                                    # twins (Alliance / Horde, two vendors): one is enough
            continue
        useful = {0, 1, 3, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15, 17, 18, 19, 20, 21}
        if not (useful & set(st)) and not i.get("itemEffects") and not i.get("setId") and t not in (13, 14):
            continue
        if not caster and {3, 5, 6, 7, 8, 9, 10, 11} & set(st) and not {0, 1, 14, 15} & set(st):
            continue                                       # a caster's item on a physical spec (user, 2026-12-11)
        if t in TYPE:
            if t != 4 and (i.get("armorType") or 1) > ARMOR_MAX[cls]:
                continue
            idx = [TYPE[t]]
        elif t == 11:
            idx = [10]
        elif t == 12:
            idx = [12]
        elif t == 14:
            if i.get("rangedWeaponType") not in RANGED[cls]:
                continue
            idx = [16]
        else:
            w, h = i.get("weaponType"), i.get("handType")
            if w in (5, 7):
                if not caster or w == 7 and cls not in ("shaman", "paladin", "warrior"):
                    continue
                idx = [15]
            else:
                n = WEAPON.get(w)
                if not n or (("Two-Handed " + n) if h == 4 and w in (1, 4, 9) else n) not in names:
                    continue
                if h == 3 and w not in (5, 7) and cls not in DUAL:
                    continue
                idx = {1: [14], 2: [14, 15] if cls in DUAL else [14], 3: [15], 4: [99]}[h]
        seen.add(sig)
        for x in idx:
            (pvp if k == "pvp" and i.get("quality", 0) >= 4 else out)[x].append(i["id"])
    return out, pvp


BATCH = CLONE / "bin" / ("bmbatch.exe" if os.name == "nt" else "bmbatch")
_P = {}


def sims(reqs):
    """Average DPS of each request, all in one engine process (bmbatch: the CLI reloads the item database for every fight)."""
    if "p" not in _P:
        _P["p"] = subprocess.Popen([str(BATCH)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(os.environ["BM_ERR"], "a") if os.environ.get("BM_ERR") else subprocess.DEVNULL, env=dict(os.environ, GOGC="500"), creationflags=0x4000 if os.name == "nt" else 0, cwd=CLONE, text=True, encoding="utf-8", bufsize=1 << 20)
    p, res = _P["p"], [None] * len(reqs)
    def feed():
        for q in reqs:
            p.stdin.write(json.dumps(q, separators=(",", ":")) + "\n")
        p.stdin.write("\n"); p.stdin.flush()
    th = threading.Thread(target=feed); th.start()
    for line in p.stdout:
        if line.strip() == "end":
            break
        k, v = line.split()
        res[int(k)] = float(v)
    th.join()
    if None in res:
        raise RuntimeError(f"bmbatch: {res.count(None)} of {len(res)} fights unanswered, exit code {p.wait(30)}")
    return res


class Spec:
    def __init__(self, spec, req):
        self.spec, self.cls = spec, spec.split("_")[0]
        self.req = copy.deepcopy(req)
        self.req.pop("_bm", None); self.req.pop("requestId", None)
        for t in self.req["encounter"]["targets"]:
            t.pop("mobType", None)
        p = self.req["raid"]["parties"][0]["players"][0]
        self.items0 = {x["id"]: x for x in p["equipment"]["items"] if x.get("id")}
        eq = [x.get("id") or 0 for x in p["equipment"]["items"]]
        self.preset = tuple((eq + [0] * 17)[:17])
        self.ench = [x.get("enchant") or 0 for x in p["equipment"]["items"]] + [0] * 17
        self.two = not self.preset[15]
        self.free = self.cls in CASTERS or spec in ("shaman_elemental", "druid_balance", "druid_feral", "hunter_marksmanship", "hunter_beastmastery")   # the weapon is a stat stick: both structures are tried
        self.pool, self.pvp = pool(spec, {"player": p})
        self.begin = list(self.preset)                     # the preset without its profession-locked and raid pieces: where the search starts
        for n, x in enumerate(self.preset):
            if x and (x in LOCK or kind(D[x]) == "raid"):
                self.begin[n] = next((y for y in self.pool.get({11: 10, 13: 12}.get(n, n), []) if y not in self.begin and kind(D[y]) != "raid"), 0)
        self.begin = tuple(self.begin)
        self.cache, self.home = {}, True                   # home: the preset's own items are always allowed

    def request(self, eq):
        q = copy.deepcopy(self.req)
        items = []
        for i, x in enumerate(eq):
            o = {}
            if x:
                o = {"id": x}
                if (self.items0.get(x) or {}).get("randomSuffix"):
                    o["randomSuffix"] = self.items0[x]["randomSuffix"]
                e, w = self.ench[i], D[x]
                if i == 14 and e == 2646 and w.get("handType") != 4:
                    e = 2564
                if i == 15 and w.get("weaponType") == 5:
                    e = 0
                if e:
                    o["enchant"] = e
            items.append(o)
        q["raid"]["parties"][0]["players"][0]["equipment"] = {"items": items}
        return q

    def ok(self, eq):
        w = [x for x in eq if x]
        for x, n in collections.Counter(w).items():
            if n > 1 and (D[x].get("unique") or D[x].get("type") in (11, 12)):
                return False
        if eq[14] and D[eq[14]].get("handType") == 4 and eq[15]:
            return False
        if getattr(self, "need", None) and sum(D[x].get("setId") == self.need[0] for x in w) < self.need[1]:
            return False
        lim = collections.Counter(D[x]["limitCategory"] for x in w if D[x].get("limitCategory"))
        return all(n == 1 for n in lim.values())

    def dps(self, sets, n):
        todo = [s for s in dict.fromkeys(sets) if (s, n) not in self.cache]
        t = time.time()
        for s, v in zip(todo, sims([dict(self.request(s), simOptions={"iterations": n, "randomSeed": "101"}) for s in todo]) if todo else []):
            self.cache[s, n] = v
        if a.verbose and len(todo) > 5:
            print(f"      {len(todo)} x {n}: {time.time() - t:.1f}s, best {max(self.cache[s, n] for s in todo):.1f}", flush=True)
        return [self.cache[s, n] for s in sets]

    def put(self, eq, i, x):
        e = list(eq)
        e[i] = x
        if i == 14 and x and D[x].get("handType") == 4:
            e[15] = 0
        return tuple(e)

    def cand(self, i, raid):
        src = self.pool[99] if i == 14 and self.two_now else self.pool[{11: 10, 13: 12}.get(i, i)]
        if i == 15 and self.two_now:
            return []
        worn = [x for x in {self.preset[i], *( [self.preset[10], self.preset[11]] if i in (10, 11) else [self.preset[12], self.preset[13]] if i in (12, 13) else [])} if x and x not in LOCK]
        if i in (14, 15) and worn and (D[worn[0]].get("handType") == 4) != self.two_now:
            worn = []
        if raid == "start":                                # dungeon drops and quest rewards only (a Darkmoon deck is bought, not a quest)
            return [x for x in src if kind(D[x]) == "drop" or kind(D[x]) == "quest" and not re.search(r"Deck|Tickets", json.dumps(D[x]["sources"]))]
        return [x for x in dict.fromkeys(src + worn) if raid or kind(D[x]) != "raid"]

    def screen(self, eq, raid, n=400):
        """The best items of each slot, seen from this set AND from the same set without its hit (a hit item must not look useless because the set is capped)."""
        low = copy.deepcopy(self.req)
        hit = sum((so(D[x]).get("stats") or {}).get("17", 0) for x in eq if x)
        b = self.req["raid"]["parties"][0]["players"][0].get("bonusStats")
        keep = {}
        jobs = [(i, x) for i in range(17) for x in self.cand(i, raid) if i not in (11, 13) and eq[i] != x]
        rough = getattr(self, "rough", {}).get((raid, self.two_now))
        if rough:
            jobs = [j for j in jobs if j in rough]
        sets = [self.put(eq, i, x) if not (i in (10, 12) and eq[i + 1] == x) else None for i, x in jobs]
        for drop in (0, min(hit, 60)):
            if drop:
                p = low["raid"]["parties"][0]["players"][0]
                st = copy.deepcopy(b) if b else {"apiVersion": 4}
                st["stats"] = (st.get("stats") or [0] * 40)[:]; st["stats"][17] -= drop; p["bonusStats"] = st
                save, cache = self.req, self.cache
                self.req, self.cache = low, {}
            if not rough:                                  # a quick look at everything, then only the 22 best of each slot, from both points of view
                q, res = iter(self.dps([s for s in sets if s], 150)), collections.defaultdict(list)
                for (i, x), s in zip(jobs, sets):
                    if s:
                        res[i].append((next(q), x, s))
                top = [(i, x, s) for i, l in res.items() for _, x, s in sorted(l, reverse=True)[:22]]
                self.__dict__.setdefault("rough", {}).setdefault((raid, self.two_now, "new"), set()).update((i, x) for i, x, _ in top)
                jobs2, sets2 = [(i, x) for i, x, _ in top], [s for *_, s in top]
            else:
                jobs2, sets2 = jobs, sets
            vals = iter(self.dps([s for s in sets2 if s], n))
            res = collections.defaultdict(list)
            for (i, x), s in zip(jobs2, sets2):
                if s:
                    res[i].append((next(vals), x))
            for i, l in res.items():
                keep.setdefault(i, []).extend(x for _, x in sorted(l, reverse=True)[:6])
            if drop:
                self.req, self.cache = save, cache
            else:
                self.single = {(i, x): v for i, l in res.items() for v, x in l}
        if not rough:
            self.rough[raid, self.two_now] = self.rough.pop((raid, self.two_now, "new"))
        self.short = {i: list(dict.fromkeys(v)) for i, v in keep.items()}
        for i in (10, 12):
            self.short[i + 1] = self.short.get(i, [])
        return len(jobs)

    def moves(self, eq):
        for i in range(17):
            for x in dict.fromkeys(self.short.get(i, []) + [y for y in (self.preset[i],) if y and y not in LOCK and self.home and (i not in (14, 15) or self.two_now == self.two)]):
                if x != eq[i] and not (i == 15 and self.two_now):
                    s = self.put(eq, i, x)
                    if self.ok(s):
                        yield i, x, s

    def climb(self, eq, n=1000, eps=0.6, pairs=True):
        """Best single moves until nothing helps, then pairs of moves (drop a hit piece here, take one there)."""
        while True:
            mv = list(self.moves(eq))
            cur, *vals = self.dps([eq] + [s for _, _, s in mv], n)
            rank = sorted(zip(vals, mv), key=lambda t: -t[0])
            # take the good moves of different slots together when the engine agrees, else the best one
            good, used = eq, set()
            for v, (i, x, s) in rank:
                if v - cur > eps and i not in used and {i} & {10, 11} != {i} & used:
                    t = self.put(good, i, x)
                    if self.ok(t) and x not in good:
                        good = t; used.add(i)
            if used:
                best = rank[0][1][2]
                a1, a2 = self.dps([good, best], n)
                nxt = good if a1 >= a2 else best
                if max(a1, a2) > cur + eps:
                    eq = nxt
                    continue
            if not pairs:
                return eq
            near = collections.defaultdict(list)
            for v, (i, x, s) in rank:
                if v - cur > -14 and len(near[i]) < 4:
                    near[i].append((v - cur, x))
            pr = []
            for i in near:
                for j in near:
                    if i < j:
                        for d1, x in near[i]:
                            for d2, y in near[j]:
                                t = self.put(self.put(eq, i, x), j, y)
                                if d1 + d2 > -14 and self.ok(t):
                                    pr.append((d1 + d2, t))
            pr = [t for _, t in sorted(pr, reverse=True)[:260]]
            vals = self.dps(pr, 700)
            cur7 = self.dps([eq], 700)[0]
            top = [t for v, t in sorted(zip(vals, pr), reverse=True)[:12] if v > cur7]
            vals = self.dps(top, 5000)
            cur5 = self.dps([eq], 5000)[0]
            if not top or max(vals) <= cur5 + eps:
                return eq
            eq = top[vals.index(max(vals))]

    def sets(self, eq, raid, n=1500):
        """Set bonuses only pay with several pieces: the k best pieces of each set of the pool, tried together."""
        by = collections.defaultdict(dict)
        for i in range(17):
            for x in self.cand(i, raid) if i not in (11, 13) else []:
                if D[x].get("setId"):
                    cur = by[D[x]["setId"]].get(i)
                    v = self.single.get((i, x), 0)
                    if cur is None or v > cur[0]:
                        by[D[x]["setId"]][i] = (v, x)
        tries = []
        for sid, m in by.items():
            l = sorted(((v, i, x) for i, (v, x) in m.items()), reverse=True)
            for k in range(2, len(l) + 1):
                s = eq
                for _, i, x in l[:k]:
                    s = self.put(s, i, x)
                if self.ok(s):
                    tries.append(s)
        return [t for v, t in sorted(zip(self.dps(tries, n), tries), reverse=True)[:2]]

    def bare(self, eq):
        cnt = collections.Counter(D[x].get("setId") for x in eq if x and D[x].get("setId"))
        out = eq
        for i, x in enumerate(eq):
            if x and cnt.get(D[x].get("setId"), 0) > 1:
                l = sorted(((v, y) for (j, y), v in self.single.items() if j == {11: 10, 13: 12}.get(i, i) and not D[y].get("setId") and y not in out), reverse=True)
                if not l:
                    return None
                out = self.put(out, i, l[0][1])
        return out if out != eq and self.ok(out) else None

    def prune(self, eq, ref, tol=1.0):
        """Back to the transition piece wherever the final one brings nothing measurable: nobody should chase a raid drop for 0.3 DPS."""
        while True:
            back = [(i, self.put(eq, i, ref[i])) for i in range(17) if eq[i] != ref[i] and ref[i] and not (i in (14, 15) and bool(eq[15]) != bool(ref[15])) and ref[i] not in eq]
            back = [x for x in back if self.ok(x[1])]
            if not back:
                return eq
            cur, *v = self.dps([eq] + [s for _, s in back], 10000)
            if max(v) < cur - tol:
                return eq
            eq = back[v.index(max(v))][1]

    def best(self, starts, raid):
        done = []
        for st in starts:
            for two in ([self.two, not self.two] if self.free else [self.two]):
                self.two_now, eq = two, st
                if two != (not eq[15]):                    # the other weapon structure: best main hand, then best off hand
                    for i in ([14] if two else [14, 15]):
                        c = self.cand(i, raid)
                        if not c:
                            eq = None
                            break
                        l = [self.put(eq, i, x) for x in c]
                        l = [x for x in l if self.ok(x) or i == 14] or None
                        if not l:
                            eq = None
                            break
                        v = self.dps(l, 500)
                        eq = l[v.index(max(v))]
                    if not eq or not self.ok(eq):
                        continue
                self.screen(eq, raid)
                eq = self.climb(eq, pairs=False)
                tries = [eq] + [self.climb(t, pairs=False) for t in self.sets(eq, raid)]
                bare = self.bare(eq)                       # the same character without any set: a 6-piece bonus hides every other road otherwise
                if bare:
                    bare = self.climb(bare, pairs=False)
                    tries += [bare] + [self.climb(t, pairs=False) for t in self.sets(bare, raid)[:1]]
                v = self.dps(tries, 5000)
                done.append((max(v), two, tries[v.index(max(v))]))
        done.sort(reverse=True)
        _, self.two_now, eq = done[0]
        self.screen(eq, raid)
        eq = self.climb(eq)
        return eq


def align(a1, b1):
    """Same rings / trinkets in the same place in both sets, so a step of the path is one piece."""
    b1 = list(b1)
    for i in (10, 12):
        if b1[i] == a1[i + 1] or b1[i + 1] == a1[i]:
            b1[i], b1[i + 1] = b1[i + 1], b1[i]
    return tuple(b1)


def walk(S, trans, final, dt):
    """The road between two sets: one piece at a time, the best one first; a weapon change of structure is one step."""
    steps, eq, left = [], trans, [i for i in range(17) if trans[i] != final[i]]
    swap = bool(trans[15]) != bool(final[15])
    if swap and 15 in left:
        left.remove(15)
        if 14 not in left:
            left.append(14)
    def go(e, i):
        e = list(e); e[i] = final[i]
        if i == 14 and swap:
            e[15] = final[15]
        return tuple(e)
    alone = dict(zip(left, (v - dt for v in S.dps([go(trans, i) for i in left], 10000))))
    cur = dt
    while left:
        opts = [(i, go(eq, i)) for i in left]
        opts = [o for o in opts if S.ok(o[1])] or opts
        v = S.dps([s for _, s in opts], 4000)
        i, s = opts[v.index(max(v))]
        d = S.dps([s], 10000)[0]
        steps.append({"slot": i, "out": eq[i], "in": final[i], "dps": round(d, 1), "gain": round(d - cur, 1), "now": round(alone[i], 1), "eq": s})
        eq, cur = s, d
        left.remove(i)
    return steps


def sheets_of(S, stages):
    tmp = Path(tempfile.mkdtemp())
    (tmp / "in.json").write_text(json.dumps({k: S.request(v) for k, v in stages.items()}), encoding="utf-8")
    subprocess.run(["node", str(HERE / "stats.mjs"), str(ns["EXEC"]), str(ns["WASM"]), str(tmp / "in.json"), str(tmp / "out.json")], capture_output=True, text=True)
    return {k: {"stats": v["finalStats"]["stats"], "pseudo": v["finalStats"]["pseudoStats"], "sets": v.get("sets") or []} for k, v in json.loads((tmp / "out.json").read_text(encoding="utf-8")).items()}


def info(x):
    i = D[x]
    st = {k: v for k, v in (so(i).get("stats") or {}).items()}
    return {"id": x, "name": i["name"], "q": i.get("quality"), "icon": i.get("icon"), "ilvl": so(i).get("ilvl"), "kind": kind(i) or "", "raid": RAIDS.get(x), "hit": st.get("17", 0), "crit": st.get("18", 0), "set": i.get("setName"),
            "partial": x in UNMODELLED}


by = load("wow_ranking_wowsims_by_spec.json")
reqs = {}
for page in (HERE / "requests").glob("page_*.json"):
    reqs.update(json.loads(page.read_text(encoding="utf-8")))
sys.path.insert(0, str(HERE))
import max_builds
MAXB, KITS = max_builds.load()["specs"], max_builds.kits()


def character(row):
    """The spec with the race, talents and enchants of its best build (max_dps.py): the guide, the road and the ranking play the same character."""
    S, m = Spec(row["spec"], reqs[row.get("base", row["label"])]), MAXB.get(row["spec"])
    if m:
        p = S.req["raid"]["parties"][0]["players"][0]
        p["race"], p["talentsString"] = "Race" + m["race"], m["talents"]
        if row["spec"] in KITS:
            p["consumables"] = copy.deepcopy(KITS[row["spec"]])
        S.ench = [e if g else S.ench[i] for i, (g, e) in enumerate(m["gear"])]
    return S


def published(name, get):
    """Sets already published for a spec (current file, and --rev): the search also starts from them, so a rerun is never worse than what was there."""
    files = [json.loads((PROJECT / "data" / name).read_text(encoding="utf-8"))] if (PROJECT / "data" / name).exists() else []
    if a.rev:
        files.append(json.loads(subprocess.run(["git", "show", f"{a.rev}:data/{name}"], capture_output=True, cwd=PROJECT, check=True).stdout))
    out = []
    for f in files:
        try:
            out.append(tuple((x["id"] if isinstance(x, dict) else x) or 0 if x else 0 for x in get(f["specs"])))
        except KeyError:
            pass
    return list(dict.fromkeys(out))


OUT = Path(a.out)
if a.start:
    done, START = json.loads(OUT.read_text(encoding="utf-8"))["specs"], PROJECT / "data" / "wow_bis_start.json"
    res = json.loads(START.read_text(encoding="utf-8")) if START.exists() else {"specs": {}}
    for row in by["specs"]:
        spec = row["spec"]
        if spec not in done or a.spec and spec not in a.spec.split(","):
            continue
        t0, S = time.time(), character(row)
        trans = tuple(x["id"] if x else 0 for x in done[spec]["trans"]["items"])
        S.home, S.two_now, S.free = False, not trans[15], False
        S.two = S.two_now
        eq = trans                                         # every slot without a dungeon or quest item stays as it is only if nothing exists for it
        for i in range(17):
            c = [x for x in S.cand(i, "start") if x not in eq or x == eq[i]]
            if eq[i] and c and eq[i] not in c:
                l = [s for s in (S.put(eq, i, x) for x in c) if S.ok(s)]
                if l:
                    v = S.dps(l, 150)
                    eq = l[v.index(max(v))]
        src = [set(S.cand(i, "start")) for i in range(17)]     # an old piece must still be a dungeon or quest item, or fill a slot where none exists
        was = [w for w in published("wow_bis_start.json", lambda f: f[spec]["start"]["items"]) if S.ok(w) and (not w[15]) == S.two and all(x in src[i] or x == eq[i] for i, x in enumerate(w))]
        l = [S.best([eq] + was, "start")] + was
        v = S.dps(l, 10000)
        start = align(trans, l[v.index(max(v))])
        dt, ds = S.dps([trans, start], 10000)
        steps = walk(S, start, trans, ds)
        sh = sheets_of(S, {"start": start} | {f"p{n}": s["eq"] for n, s in enumerate(steps)})
        for s in steps:
            s.pop("eq")
        res["specs"][spec] = {"trans": trans, "start": {"dps": round(ds, 1), "items": [info(x) if x else None for x in start]}, "path0": steps, "sheets": sh}
        START.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"{spec:22} start {ds:7.1f}  trans {dt:7.1f}  {time.time() - t0:.0f}s"); print("   start:", ", ".join(D[x]["name"] for x in start if x)); print("   path:", [(s["slot"], D[s["in"]]["name"], s["gain"], s["now"]) for s in steps]); print("   end", flush=True)
    raise SystemExit
TIER0 = {"mage": 181, "priest": 182, "warlock": 183, "rogue": 184, "druid": 185, "hunter": 186, "shaman": 187, "paladin": 188, "warrior": 189}
TIER05 = {"druid": 1667, "hunter": 1669, "mage": 1671, "paladin": 1673, "priest": 1675, "rogue": 1676, "shaman": 1679, "warlock": 1681, "warrior": 1778}
TIER1_OF = {"mage": 2098, "rogue": 2099, "warlock": 2100, "hunter": 2101, "warrior": 2102, "priest": 2105, "paladin": 2106, "shaman_enhancement": 2110, "shaman_elemental": 2111, "druid_balance": 2114, "druid_feral": 2115}
if a.tiers:
    """Same finished character (every source allowed), but forced to wear n pieces of one class set; every other slot is optimised again around them."""
    done, TD = json.loads(OUT.read_text(encoding="utf-8"))["specs"], PROJECT / "data" / "wow_tier_dps.json"
    res = json.loads(TD.read_text(encoding="utf-8")) if TD.exists() else {"specs": {}}
    res.update(engine=by["engine"], engine_commit=by["engine_commit"], generated=time.strftime("%Y-%m-%d"), iterations=10000)
    for row in by["specs"]:
        spec = row["spec"]
        if spec not in done or a.spec and spec not in a.spec.split(","):
            continue
        t0, S = time.time(), character(row)
        final = tuple(x["id"] if x else 0 for x in done[spec]["final"]["items"])
        S.two_now = not final[15]
        S.screen(final, True)
        short, o = copy.deepcopy(S.short), {"final": round(S.dps([final], 10000)[0], 1), "tiers": {}}
        for tier, sid, full in (("t0", TIER0[S.cls], 6), ("t05", TIER05[S.cls], 6), ("t1", TIER1_OF.get(spec) or TIER1_OF[S.cls], 5)):
            own = collections.defaultdict(list)
            for i in D.values():
                if i.get("setId") == sid and i.get("type") in TYPE and not (tier == "t1" and i["id"] not in T1):
                    own[TYPE[i["type"]]].append(i["id"])
            S.short = {i: list(dict.fromkeys(own.get(i, []) + short.get(i, []))) for i in range(17)}
            S.need, eq = None, final
            for i, l in own.items():                       # every piece, the best version of each slot
                v = S.dps([S.put(eq, i, x) for x in l], 1000)
                eq = S.put(eq, i, l[v.index(max(v))])
            o["tiers"][tier] = {"set": sid}
            for n in (len(own), full):
                S.need = (sid, n)
                if not S.ok(eq):                           # a unique ring or a crafted tier 1 piece can clash with the set: free those slots
                    S.need = None
                    for i in range(17):
                        if eq[i] and D[eq[i]].get("limitCategory") and D[eq[i]].get("setId") != sid:
                            eq = S.put(eq, i, next((x for x in short.get(i, []) if not D[x].get("limitCategory")), 0))
                    S.need = (sid, n)
                known = {x for q in [*S.pool.values(), *S.pvp.values()] for x in q} | {x for q in own.values() for x in q} | set(final) | set(S.preset)
                was = [w for w in published("wow_tier_dps.json", lambda f: f[spec]["tiers"][tier][str(n)]["items"]) if S.ok(w) and (not w[15]) == S.two_now and all(not x or x in known for x in w)]
                l = [S.climb(w, pairs=False) for w in [eq] + was] + was
                v = S.dps(l, 10000)
                best = l[v.index(max(v))]
                o["tiers"][tier][str(n)] = {"dps": round(S.dps([best], 10000)[0], 1), "worn": sum(D[x].get("setId") == sid for x in best if x), "items": best}
                eq = best
        S.need = None
        res["specs"][spec] = o
        TD.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"{spec:22} final {o['final']}", {k: {n: x["dps"] for n, x in t.items() if n != "set"} for k, t in o["tiers"].items()}, f"{time.time() - t0:.0f}s", flush=True)
    raise SystemExit
out = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"specs": {}}
out.update(engine=by["engine"], engine_commit=by["engine_commit"], generated=time.strftime("%Y-%m-%d"), iterations=10000)
for row in by["specs"]:
    spec = row["spec"]
    if spec in SKIP or a.spec and spec not in a.spec.split(","):
        continue
    stamp = json.dumps([MAXB[spec][k] for k in ("race", "talents", "gear")] + [KITS.get(spec)], separators=(",", ":")) if a.max else None
    if a.max and not a.redo and (out["specs"].get(spec) or {}).get("max") == stamp:      # already done with this very build: an interrupted run goes on
        continue
    t0, S = time.time(), character(row)
    if a.max:
        S.pvp = {}                                         # max_dps.py already tried every PvP piece: the set holds those that win
        t1, trans = time.time(), tuple(x["id"] if x else 0 for x in out["specs"][spec]["trans"]["items"])
        final = align(trans, tuple(g for g, _ in MAXB[spec]["gear"]))
        S.two_now = not final[15]
        S.screen(final, True)                              # S.short: the items the per-slot table compares
    elif a.final:
        trans, was = (tuple(x["id"] if x else 0 for x in out["specs"][spec][k]["items"]) for k in ("trans", "final"))
        t1 = time.time()
        final = S.prune(align(trans, S.best([was], True)), trans)
        if S.dps([was], 10000)[0] >= S.dps([final], 10000)[0]:    # never worse than what was there
            final = was
        S.two_now = not final[15]
    else:
        trans = S.best([S.begin], False)
        t1 = time.time()
        final = S.prune(align(trans, S.best([trans], True)), trans)
    two_f = S.two_now
    base, dt, df = S.dps([S.preset, trans, final], 10000)
    steps = walk(S, trans, final, dt)
    # per slot, measured in the final set; the transition piece is always listed
    S.two_now = two_f
    slots = {}
    for i in [x for x in range(17) if x not in (11, 13)]:
        if not final[i]:
            continue
        pair = i in (10, 12)
        worn = {final[i], final[i + 1]} if pair else {final[i]}
        c = [x for x in dict.fromkeys(S.short.get(i, []) + [trans[i]] + ([trans[i + 1]] if pair else []) + [S.preset[i]]) if x and x not in LOCK and x not in worn and (i not in (14, 15) or x in S.cand(i, True))]
        jobs = [(x, s) for x in c for s in ([S.put(final, i, x)] + ([S.put(final, i + 1, x)] if pair else [])) if S.ok(s)]
        best = {}
        for (x, _), v in zip(jobs, S.dps([s for _, s in jobs], 5000)):
            best[x] = max(best.get(x, -1e9), v)
        ref = S.dps([final], 5000)[0]
        slots[str(i)] = [dict(info(x), delta=round(v - ref, 1)) for x, v in sorted(best.items(), key=lambda t: -t[1])][:10]
    jobs = [(i, x, S.put(final, j, x)) for i, l in S.pvp.items() if i != 99 or two_f for x in l for j in ([14] if i == 99 else [i, i + 1] if i in (10, 12) else [i]) if not (i in (14, 15) and two_f)]
    jobs = [j for j in jobs if S.ok(j[2])]
    v = S.dps([s for *_, s in jobs], 1500)
    ref = S.dps([final], 1500)[0]
    top = [j for d, j in sorted(zip(v, jobs), key=lambda t: -t[0]) if d > ref + 1.5][:14]
    ref, *v = S.dps([final] + [s for *_, s in top], 8000)
    pv = {}
    for (i, x, _), d in zip(top, v):
        if d > ref + 1 and d - ref > pv.get(i, {"delta": 0})["delta"]:
            pv[i] = dict(info(x), delta=round(d - ref, 1), slot=14 if i == 99 else i)
    sheets = sheets_of(S, {"preset": S.preset, "trans": trans, "final": final} | {f"s{n}": s["eq"] for n, s in enumerate(steps)})
    for s in steps:
        s.pop("eq")
    out["specs"][spec] = (dict(out["specs"][spec]) if a.final or a.max else {}) | {"label": row.get("base", row["label"]), "pool": len({x for l in S.pool.values() for x in l}), "preset": {"dps": round(base, 1), "items": S.preset}, "trans": {"dps": round(dt, 1), "items": [info(x) if x else None for x in trans]},
                          "final": {"dps": round(df, 1), "items": [info(x) if x else None for x in final]}, "ench": S.ench[:17], "path": steps, "slots": slots, "pvp": sorted(pv.values(), key=lambda x: -x["delta"]), "sheets": sheets} | ({"max": stamp} if a.max else {})
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{spec:22} preset {base:7.1f}  trans {dt:7.1f}  final {df:7.1f}  {len(S.cache)} fights sets, {t1 - t0:.0f}+{time.time() - t1:.0f}s", flush=True)
    print("   trans:", ", ".join(D[x]["name"] for x in trans if x)); print("   final:", ", ".join(D[x]["name"] for x in final if x)); print("   path:", [(s["slot"], D[s["in"]]["name"], s["gain"], s["now"]) for s in steps]); print("   pvp:", [(x["name"], x["delta"]) for x in pv.values()], flush=True)
