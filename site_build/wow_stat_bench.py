"""Stat section of the spec guides from data/wow_stat_curves.json (wowsims_rank/stat_curves.py, WoWSims engine, the build shown on the page). 2026-12-12.

Every column of the bench shows the STAT the way the character sheet does (hit 9 % -> 17 %, attack power 1 417 -> 1 517), the points added, the DPS gained and,
for hit, the cap. Caps: the engine's rules against a level 63 boss with 300 weapon skill (sim/core/target.go, spell_outcome.go) are 8 % for physical abilities and
ranged attacks, 17 % for spells, 27 % for auto attacks with two weapons (8 + 19). The one written for a spec is where ITS curve stops rising, so it is measured, not assumed."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "wow_stat_curves.json"
RATING = {"hitrtng": 10, "critstrkrtng": 14, "hastertng": 10}
KEY = {"hitrtng": "hit", "critstrkrtng": "crit", "hastertng": "haste"}
COLORS = {"hitrtng": "#2de6c4", "critstrkrtng": "#ffc23c", "hastertng": "#ff6b8b", "atkpwr": "#9b82ff", "splpwr": "#c58bff", "int": "#4da3ff", "spi": "#b7e36a", "str": "#ff8a3d", "agi": "#6be3ff"}
CASTERS = {"mage", "warlock", "priest"}
RULES = (8, 17, 27)
TX = {
    "fr": {"ctl": "Points ajoutés à chaque stat", "pts": "pts", "from": "{v} dans le build", "cap": "plafond {v}", "left": "encore {v}", "full": "atteint", "t_now": "Dans le build", "t_rate": "1 % = {n} pts", "key0": "déjà dans le build", "key1": "ajouté", "key2": "plafond",
           "c_phys": "Toucher : {now} dans le build. Les techniques ne ratent plus à partir de 8 %{ok}.", "ok": ", c'est déjà le cas", "nok": ", il manque {v} ({p} points)",
           "c_dual": " Les attaques automatiques à deux armes ratent plus souvent : le toucher leur profite jusqu'à {cap}, soit encore {v} ({p} points).",
           "c_magic": " Les effets magiques du build en profitent encore un peu, jusqu'à {cap}.", "c_end": " Au-delà, un point de toucher ne rapporte plus rien.",
           "c_spell": "Toucher : {now} affichés dans le build. Le gain s'arrête à {cap}{why}, soit encore {v} ({p} points) ; au-delà, un point de toucher ne rapporte plus rien.", "c_done": "Toucher : {now} dans le build, le plafond est déjà atteint : un point de plus ne rapporte rien.",
           "why": ", avant les 17 % de la règle générale, car les talents du build apportent le reste",
           "p": "Mesurée avec le moteur WoWSims sur le build sans raid de WoWSims : le DPS gagné par un point de plus de chaque statistique (moyenne sur les 40 premiers points, {iters} combats par mesure). La valeur relative compare chaque statistique à un point de {main}. Critique, toucher et hâte sont comptés par point de score, comme la Force ou l'Agilité, pour être comparables.",
           "chart_p": "Le curseur ajoute le même nombre de points à chaque statistique, séparément. La barre montre la valeur totale de la fiche de personnage : en sombre ce que le build a déjà, en couleur ce qui est ajouté. Le trait marque le plafond. Le DPS affiché est le gain de cette statistique seule : les gains ne s'additionnent pas. Contre un boss de niveau 63, avec 300 en compétence d'arme : 8 % pour les techniques physiques et les tirs, 17 % pour les sorts, 27 % pour les attaques automatiques à deux armes."},
    "en": {"ctl": "Points added to each stat", "pts": "pts", "from": "{v} in the build", "cap": "cap {v}", "left": "{v} to go", "full": "reached", "t_now": "In the build", "t_rate": "1% = {n} pts", "key0": "already in the build", "key1": "added", "key2": "cap",
           "c_phys": "Hit: {now} in the build. Abilities stop missing at 8%{ok}.", "ok": ", which the build already has", "nok": ", {v} short ({p} points)",
           "c_dual": " Auto attacks with two weapons miss more often: hit keeps helping them up to {cap}, another {v} ({p} points).",
           "c_magic": " The build's magic effects still gain a little from it, up to {cap}.", "c_end": " Past that, a point of hit brings nothing.",
           "c_spell": "Hit: {now} shown in the build. The gain stops at {cap}{why}, another {v} ({p} points); past that, a point of hit brings nothing.", "c_done": "Hit: {now} in the build, the cap is already reached: one more point brings nothing.",
           "why": ", short of the general 17% rule, because the build's talents bring the rest",
           "p": "Measured with the WoWSims engine on WoWSims' raid-free build: the DPS gained by one more point of each stat (mean over the first 40 points, {iters} fights per measure). The relative value compares each stat with one point of {main}. Crit, hit and haste are counted per rating point, like Strength or Agility, so they compare directly.",
           "chart_p": "The slider adds the same number of points to each stat, separately. The bar shows the total on the character sheet: dark for what the build already has, coloured for what is added. The line marks the cap. The DPS shown is the gain of that stat alone: the gains do not add up. Against a level 63 boss with 300 weapon skill: 8% for physical abilities and shots, 17% for spells, 27% for auto attacks with two weapons."},
}
_C = {}


def data():
    if "d" not in _C:
        _C["d"] = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else {"specs": {}}
    return _C["d"]


def _n(v, lang, d=1):
    s = f"{v:,.{d}f}"
    s = s.rstrip("0").rstrip(".") if "." in s else s
    return s.replace(",", " ").replace(".", ",") if lang == "fr" else s


def _p(v, lang):
    return _n(v, lang) + (" %" if lang == "fr" else "%")


def view(lang, spec_id, labels, main_names, unit_pt, unit_rating):
    """{rows, bench, main, max, p, chart_p} of a spec, or None. labels: stat key -> name; main_names: (attack power, spell power) as written in a sentence."""
    d = data()["specs"].get(spec_id)
    if not d:
        return None
    t, cls = TX[lang], spec_id.split("_")[0]
    caster = cls in CASTERS or spec_id in ("shaman_elemental", "druid_balance")
    school = "spell" if caster else ("ranged" if cls == "hunter" and spec_id != "hunter_melee" else "melee")
    val = lambda sh, s: sh[KEY[s]][school] if s in KEY else (max(sh["atkpwr"], sh["rap"]) if s == "atkpwr" and school == "ranged" else sh[s])
    main = "splpwr" if caster else "atkpwr"
    rows, series, hit = [], [], None
    at = lambda pts, x: next((a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]) for a, b in zip(pts, pts[1:]) if b[0] >= x), pts[-1][1])
    ref = at(d["stats"][main]["points"], 40) / 40
    for s, v in d["stats"].items():
        pts, rel = v["points"], at(v["points"], 40) / 40
        t0, t1, span = val(d["sheet"], s), val(v["max"], s), pts[-1][0]
        rate, per = RATING.get(s), (val(v["max"], s) - val(d["sheet"], s)) / pts[-1][0]
        none = abs(rel / ref) < 0.02
        rows.append({"stat": s, "color": COLORS[s], "label": labels[s], "per": round(rel, 3), "rel": round(rel / ref, 2), "unit": unit_rating if rate else unit_pt, "none": none,
                     "now": _p(t0, lang) if rate else _n(t0, lang, 0), "rate": t["t_rate"].format(n=rate) if rate else ""})
        cap = None
        if s == "hitrtng":
            last, flat = pts[-1][1], None
            for i, p in enumerate(pts):
                if last - p[1] < 0.12:
                    flat = i; break
            if flat is not None and flat < len(pts) - 1:
                hi = t0 + per * pts[flat][0]
                lo = t0 + per * pts[flat - 1][0] if flat else 0
                cap = next((r for r in RULES if lo - 0.05 < r <= hi + 0.05), None) or (round(hi, 1) if flat else next((r for r in reversed(RULES) if r <= t0 + 0.05), round(t0, 1)))
            hit = {"now": t0, "cap": cap}
            if cap == 17 and not caster:          # physical build: past 8 % only its few magic effects gain; under a fifth of an attack power point, the cap worth aiming at is 8 %
                x8 = max(0, (8 - t0) / per)
                x17 = (17 - t0) / per
                if (at(pts, x17) - at(pts, x8)) / (x17 - x8) < 0.2 * ref:
                    cap = 8
        if none and s != "hitrtng":
            continue
        series.append({"stat": s, "label": labels[s], "color": COLORS[s], "points": pts, "t0": round(t0, 2), "per": round(per, 4), "pct": bool(rate), "tmax": round(t1, 2), "cap": cap, "cap_txt": t["cap"].format(v=_p(cap, lang)) if cap else None,
                       "from": t["from"].format(v=_p(t0, lang) if rate else _n(t0, lang, 0))})
    start = 100
    for k in series:
        tot = k["t0"] + k["per"] * start
        k.update(value=_p(tot, lang) if k["pct"] else _n(tot, lang, 0), dps=_n(at(k["points"], start), lang, 0), base=round(k["t0"] / k["tmax"], 4) if k["tmax"] else 0, fill=round(tot / k["tmax"], 4) if k["tmax"] else 0, line=round(k["cap"] / k["tmax"], 4) if k["cap"] else None,
                 state=(t["full"] if tot >= k["cap"] - 0.05 else t["left"].format(v=_p(k["cap"] - tot, lang))) if k["cap"] else "", done=bool(k["cap"]) and tot >= k["cap"] - 0.05)
    rows.sort(key=lambda x: -x["per"])
    series.sort(key=lambda k: -at(k["points"], 200))
    # the sentence about hit
    cap_p, (now, cap) = None, (hit["now"], hit["cap"])
    pts_to = lambda v: _n(round(v * RATING["hitrtng"]), lang, 0)
    if not caster:
        miss = 8 - now
        cap_p = t["c_phys"].format(now=_p(now, lang), ok=t["ok"] if miss <= 0.05 else t["nok"].format(v=_p(miss, lang), p=pts_to(miss)))
        if cap and cap > 8.05 and cap - now > 0.05:
            cap_p += t["c_dual" if cap > 20 else "c_magic"].format(cap=_p(cap, lang), v=_p(cap - now, lang), p=pts_to(cap - now))
        if cap:
            cap_p += t["c_end"]
    elif cap:
        cap_p = t["c_done"].format(now=_p(now, lang)) if cap - now <= 0.05 else t["c_spell"].format(now=_p(now, lang), cap=_p(cap, lang), why=t["why"] if cap < 16.9 else "", v=_p(cap - now, lang), p=pts_to(cap - now))
    mname = main_names[1] if caster else main_names[0]
    return {"rows": rows, "main": mname, "max": max(abs(y["per"]) for y in rows) or 1, "p": t["p"].format(iters=_n(data()["iterations"], lang, 0), main=mname), "chart_p": t["chart_p"], "cap_p": cap_p, "btx": t,
            "bench": {"series": series, "xmax": 200, "start": start}}
