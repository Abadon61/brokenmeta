"""One command for the whole DPS recompute, after a tuning change of the game (2026-12-24). It replaces the chain that was typed again by hand at each nerf.

usage: py -3.11 recompute.py --spec rogue_subtlety,rogue_combat        the named DPS specs, about 1 h each
       py -3.11 recompute.py --spec x --dry-run                         the plan only, nothing runs
       py -3.11 recompute.py --resume                                   goes on after a stop, at the step that was not finished
       py -3.11 recompute.py --check                                    only the checks, on the data as it is
Before: change the engine (../wowsims-forever), rebuild bin/bmbatch, bin/bmstat and the browser engine. After: read the summary, then build the site (never done here, nor any commit).

Every step already uses all the processor cores (bmbatch: cores - 1), so the steps run one after the other: two at once would only slow each other down.
Safe to stop: each step is one spec, the state is in recompute_logs/state.json. The data files are first copied to data/_backup_<date>/.
Not done here: tanks (run_tanks.py), items added to the engine (patch_items.py), texts of the articles and of the tier list."""
import argparse, json, os, shutil, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DATA, LOGS = PROJECT / "data", HERE / "recompute_logs"
CLONE = Path(os.environ.get("WOWSIMS_DIR", PROJECT.parent / "wowsims-forever"))
STATE, LOCK = LOGS / "state.json", LOGS / "running.lock"
BY, PREV = "wow_ranking_wowsims_by_spec.json", "wow_ranking_wowsims_prev.json"

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--spec", help="comma-separated DPS specs")
ap.add_argument("--rev", default="HEAD", help="commit that holds the published data: 'before' figures, and sets that must not get worse")
ap.add_argument("--only", help="comma-separated steps, to run a part of the chain")
ap.add_argument("--resume", action="store_true")
ap.add_argument("--dry-run", action="store_true")
ap.add_argument("--check", action="store_true")
a = ap.parse_args()

git = lambda *x: subprocess.run(["git", *x], capture_output=True, cwd=PROJECT, check=True).stdout
now = lambda f: json.loads((DATA / f).read_text(encoding="utf-8"))
then = lambda f, rev: json.loads(git("show", f"{rev}:data/{f}"))
say = lambda *x: print(time.strftime("%H:%M:%S"), *x, flush=True)


def plan(specs, rev):
    """[(name, spec or None, command)] in the order the files need each other."""
    each = lambda name, *cmd: [(name, s, [*cmd, "--spec", s]) for s in specs]
    return [
        *each("max_dps", "max_dps.py"),                                       # gear, enchants, talents, race
        *each("kit", "kit.py"),                                               # best consumables
        ("prev", None, None),                                                 # the published ranking becomes the 'before' of the site
        ("details", None, ["details.py"]),                                    # the ranking itself: every spec
        *each("races", "races.py"),
        *each("sets_max", "bis_sets.py", "--max", "--redo"),
        *each("sets_start", "bis_sets.py", "--start", "--rev", rev),
        *each("sets_tiers", "bis_sets.py", "--tiers", "--rev", rev),
        ("sources", None, ["bis_sources.py"]),                                # after the three passes of bis_sets.py
        *each("stat_curves", "stat_curves.py"),
        *each("extras", "extras.py"),                                         # gain of each consumable and trinket
        ("extras_names", None, ["extras_names.py"]),
        ("package_web", None, ["package_web.py"]),                            # engine and builds of the simulator page
    ]


def check(specs, rev):
    """False if something must be looked at before the site is built."""
    ok, old, new = True, then(BY, rev), now(BY)
    rank = lambda d: {r["spec"]: (n + 1, r["dps"]) for n, r in enumerate(sorted((r for r in d["specs"] if not r["spec"].endswith(("protection", "bear"))), key=lambda r: -r["dps"]))}
    o, n = rank(old), rank(new)
    print(f"\nRanking, {rev[:11]} -> now")
    for s, (k, v) in n.items():
        k0, v0 = o.get(s, (0, 0))
        if s in specs or abs(v - v0) > 0.05 or k != k0:
            alien = s not in specs and abs(v - v0) > 0.5
            ok &= not alien
            print(f"  {s:22} {v0:7.1f} -> {v:7.1f} ({v - v0:+6.1f})   #{k0} -> #{k}" + ("   NOT ASKED FOR: the engine change touches this spec too, recompute it" if alien else ""))
    for s, t in now("wow_tier_dps.json")["specs"].items():                    # the maximum must be above every class set
        for tier, d in t["tiers"].items():
            top = max(x["dps"] for q, x in d.items() if q != "set")
            if s in n and top > n[s][1] + 1.5:
                ok = False
                print(f"  {s}: {tier} {top} is above its maximum {n[s][1]}: run the spec again from max_dps")
    print("\nGear sets (check_sets.py)", flush=True)
    ok &= subprocess.run([sys.executable, "-u", "check_sets.py", "--rev", rev, *(["--spec", ",".join(specs)] if specs else [])], cwd=HERE).returncode == 0
    print("\nALL GOOD" if ok else "\nSOMETHING TO LOOK AT ABOVE: do not publish yet")
    print("Next, by hand: texts with typed figures (wow_articles.py, chg_reason and chg_p of wow_tierlist_ws.py), data/wow_ranking_pending.json, then the site build and its checks (CLAUDE.md).")
    return ok


def preflight(specs):
    known = {r["spec"] for r in now(BY)["specs"]} - {"warrior_protection", "paladin_protection", "druid_bear"}
    if set(specs) - known or not specs:
        sys.exit(f"unknown DPS spec: {', '.join(sorted(set(specs) - known)) or '(none given)'}\nknown: {', '.join(sorted(known))}")
    for b in ("bin/bmbatch.exe", "bin/bmstat.exe", "bin/wowsimcli.exe", "dist_bm/lib_db.wasm") if os.name == "nt" else ():
        f = CLONE / b
        if not f.exists():
            sys.exit(f"missing engine program: {f}")
        late = [p for p in (CLONE / "sim").rglob("*.go") if p.stat().st_mtime > f.stat().st_mtime and not p.name.endswith("_test.go")]
        if late:
            sys.exit(f"{b} is older than {late[0].relative_to(CLONE)}" + (f" and {len(late) - 1} more" if len(late) > 1 else "") + ": rebuild the engine first, or the old numbers come back")


def run():
    LOGS.mkdir(exist_ok=True)
    if a.resume:
        if not STATE.exists():
            sys.exit("nothing to resume")
        st = json.loads(STATE.read_text(encoding="utf-8"))
    else:
        specs = [s.strip() for s in (a.spec or "").split(",") if s.strip()]
        st = {"specs": specs, "rev": git("rev-parse", a.rev).decode().strip(), "only": a.only, "started": time.strftime("%Y-%m-%d %H:%M"), "done": {}}
    preflight(st["specs"])
    steps = plan(st["specs"], st["rev"])
    if st.get("only"):
        names = set(st["only"].split(","))
        if names - {n for n, *_ in steps}:
            sys.exit(f"unknown step: {', '.join(sorted(names - {n for n, *_ in steps}))}")
        steps = [x for x in steps if x[0] in names]
    key = lambda n, s: f"{n}:{s}" if s else n
    todo = [x for x in steps if key(x[0], x[1]) not in st["done"]]
    if a.dry_run:
        for n, s, c in todo:
            print(f"  {key(n, s):34}", " ".join(c) if c else f"{PREV} = ranking of {st['rev'][:11]}")
        print(f"{len(todo)} steps, {len(st['specs'])} spec(s): count about 1 h per spec for the whole chain")
        return
    try:
        os.close(os.open(LOCK, os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        sys.exit(f"another recompute is running, or was killed: if none is, delete {LOCK}")
    try:
        STATE.write_text(json.dumps(st, indent=1), encoding="utf-8")          # from the start: a stop during the first step must resume this run, not the one before
        if not a.resume:
            back = DATA / f"_backup_{time.strftime('%Y-%m-%d')}"
            if not back.exists():                                             # the first run of the day keeps the untouched files
                back.mkdir()
                for f in DATA.glob("wow_*.json"):
                    shutil.copy2(f, back / f.name)
                say("data copied to", back.name)
        for n, s, c in todo:
            k, t0 = key(n, s), time.time()
            say(f"[{len(st['done']) + 1}/{len(steps)}]", k)
            if c:
                with open(LOGS / (k.replace(":", "_") + ".log"), "w", encoding="utf-8") as f:
                    code = subprocess.run([sys.executable, "-u", *c], cwd=HERE, stdout=f, stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONIOENCODING="utf-8")).returncode
                if code:
                    print("".join(open(LOGS / (k.replace(":", "_") + ".log"), encoding="utf-8", errors="replace").readlines()[-12:]))
                    sys.exit(f"{k} failed (exit code {code}). Fix it, then: py -3.11 recompute.py --resume")
            else:
                (DATA / PREV).write_bytes(git("show", f"{st['rev']}:data/{BY}"))
            st["done"][k] = round(time.time() - t0)
            STATE.write_text(json.dumps(st, indent=1), encoding="utf-8")
        by = {}
        for k, v in st["done"].items():
            by[k.split(":")[0]] = by.get(k.split(":")[0], 0) + v
        say("done in", f"{sum(by.values()) / 60:.0f} min:", ", ".join(f"{k} {v / 60:.1f}" for k, v in by.items()))
    finally:
        LOCK.unlink(missing_ok=True)
    sys.exit(not check(st["specs"], st["rev"]))


if __name__ == "__main__":
    if a.check:
        sys.exit(not check([s for s in (a.spec or "").split(",") if s], git("rev-parse", a.rev).decode().strip()))
    run()
