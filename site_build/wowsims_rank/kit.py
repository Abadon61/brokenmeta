"""The best consumables a player can get today, for each DPS build of the ranking. 2026-12-21.
Starts from the build's own kit (WoWSims preset) and tries every consumable of data/wow_consumables_dps.json that adds something, in the place it takes (weapon coatings: each hand apart),
adopts the best one, and starts again until nothing adds more than MIN DPS. The final kit is checked against the old one with another seed.
UNOBTAINABLE items are never tried, and removed from the kit if they are in it.
usage: py kit.py [--spec x] -> "consumables" of each spec in data/wow_max_kits.json (max_builds.requests() applies them)"""
import argparse, copy, json, sys, time
ap = argparse.ArgumentParser(); ap.add_argument("--spec"); ap.add_argument("--redo", action="store_true")
o = ap.parse_args(); sys.argv = sys.argv[:1]
import extras as X          # noqa: E402

MIN = 1.0
PROF = {"Engineering": 4}     # the only profession a consumable asks for
UNOBTAINABLE = X.NOT_NOW    # data/wow_consumables_unobtainable.json
# a new item is only taken if players really have it: traded at the auction house (foreverstacks.com, read 2026-12-21), or part of a WoWSims raid preset
TRADED = set("flask-of-supreme-power flask-of-distilled-wisdom flask-of-the-titans flask-of-natural-aggression flask-of-natural-precision major-mana-potion flask-of-natural-accuracy elemental-sharpening-stone greater-mageblood-elixir greater-arcane-elixir flask-of-natural-swiftness dark-rune elixir-of-the-mongoose elixir-of-greater-strength elixir-of-the-phalanx major-frenzy-potion elixir-of-the-owl major-spellblasting-potion elixir-of-the-grizzly elixir-of-shadow-power elixir-of-greater-fortitude elixir-of-the-whale mighty-rage-potion shadow-oil elixir-of-sages elixir-of-nature-power superior-mana-potion elixir-of-holy-power saf-t-clever-dynamite arcane-elixir elixir-of-brute-force elixir-of-ferocity wizard-oil elixir-of-cunning superior-spellblasting-potion greater-stoneshield-potion elixir-of-wicked-regeneration frost-oil dense-dynamite dark-iron-bomb superior-frenzy-potion greater-frenzy-potion thorium-grenade elixir-of-greater-agility caustic-smog-potion dragonfire-potion ez-thro-thorium-grenade swiftstrike-steak smoked-desert-dumplings wicked-smoothie savory-turtle-stew bat-hachee winterfall-firewater dragonbreath-chili distilled-firewater goblin-sapper-charge gift-of-arthas ez-thro-grenade grilled-squid flank-au-poivre".split())
IN_PRESETS = {i for q in X.M.presets().values() for i in X.ids_of(X.player(q)["consumables"])}
slug = lambda n: "".join(ch for ch in n.lower().replace(" ", "-") if ch.isalnum() or ch == "-")
OUT = X.DATA / "wow_max_kits.json"
player = X.player


def variants(q, c):
    t = c.get("type")
    if t not in X.WEAPON_F:
        return X.pair(q, c)[1]
    mh, oh, smh, soh = X.WEAPON_F[t]; k0 = player(q)["consumables"]; out = []
    for fs in ((mh, smh), (oh, soh), (mh, oh, smh, soh)):
        x = copy.deepcopy(q); k = player(x)["consumables"]
        for f in fs:
            if f in (mh, oh) or k0.get(f):
                k[f] = c["id"]
        out.append(x)
    return out


def search(spec, q, rows, profs):
    for f, v in list(player(q)["consumables"].items()):
        if isinstance(v, list):
            player(q)["consumables"][f] = [x for x in v if x not in UNOBTAINABLE]
        elif v in UNOBTAINABLE:
            player(q)["consumables"].pop(f)
    old = copy.deepcopy(q)
    items = json.loads((X.DATA / "wow_extras_items.json").read_text(encoding="utf-8"))["items"]
    used = set(X.ids_of(player(q)["consumables"]))
    cs = []
    for r in rows:
        prof = (items.get(str(r["id"])) or {}).get("prof")
        if r["id"] in UNOBTAINABLE or spec.split("_")[0] not in X.CLASS_ONLY.get(r["id"], [spec.split("_")[0]]) or r["gain"] <= 2 * r["err"] or (prof and r["id"] not in used and prof not in profs):
            continue
        if r["id"] in IN_PRESETS or slug(X.C[r["id"]]["name"]) in TRADED:
            cs.append(X.C[r["id"]])
    steps, pool = [], cs
    cur = q
    while pool:
        vs = [(c, x) for c in pool for x in variants(cur, c)]
        r = X.sims([copy.deepcopy(cur)] + [x for _, x in vs], 3000)
        rank = sorted(((r[i + 1][0] - r[0][0], i) for i in range(len(vs)) if r[i + 1][0] > 0), reverse=True)
        top = [i for g, i in rank[:5] if g > 0]
        if not top:
            break
        f = X.sims([copy.deepcopy(cur)] + [vs[i][1] for i in top], 10000)
        g, i = max((f[n + 1][0] - f[0][0], i) for n, i in enumerate(top))
        se = (2 * f[0][1] ** 2 / 10000) ** .5
        if g < max(MIN, 2.5 * se):
            break
        cur = vs[i][1]; steps.append([vs[i][0]["id"], round(g, 1)])
        keep = {vs[i][0]["id"] for g2, i in rank if g2 > -3}
        pool = [c for c in pool if c["id"] in keep]
    X.SEED = 202
    a, b = X.sims([copy.deepcopy(old), copy.deepcopy(cur)], 30000)
    X.SEED = 101
    return {"consumables": player(cur)["consumables"], "steps": steps, "old": round(a[0], 1), "new": round(b[0], 1), "err": round(((a[1] ** 2 + b[1] ** 2) / 30000) ** .5, 2)}


if __name__ == "__main__":
    base = X.M.requests(kits=False) if "kits" in X.M.requests.__code__.co_varnames else X.M.requests()
    maxd = X.M.load()["specs"]
    rows = json.loads((X.DATA / "wow_consumables_dps.json").read_text(encoding="utf-8"))["specs"]
    out = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"specs": {}}
    out.update(generated=time.strftime("%Y-%m-%d"), unobtainable=sorted(UNOBTAINABLE))
    for s in maxd:
        if o.spec and s != o.spec or (not o.redo and not o.spec and s in out["specs"]):
            continue
        t = time.time(); q = copy.deepcopy(base["max_" + s]); q.pop("_bm", None); q.pop("requestId", None)
        profs = {PROF.get(player(q).get(f)) for f in ("profession1", "profession2")}
        r = search(s, q, rows[s]["rows"], profs); out["specs"][s] = r
        OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
        print(s, r["old"], "->", r["new"], "±", r["err"], [(X.C[i]["name"], g) for i, g in r["steps"]], f"{time.time() - t:.0f}s", flush=True)
