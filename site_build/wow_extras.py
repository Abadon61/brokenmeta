"""Consumables and trinkets pages of each class (/wow-forever/consommables/<class>/, /wow-forever/trinkets/<class>/), 2026-12-20 (user request: pick the spec, then the kind of consumable;
trinkets: level 48 to 60 and useful to the spec only).
Numbers: wowsims_rank/extras.py (data/wow_consumables_dps.json, data/wow_trinkets_dps.json); names, effects and sources: wowsims_rank/extras_names.py (data/wow_extras_items.json).
Healers: the engine plays no healing rotation, so their lists only show what each item says it gives."""
import json
import re
from pathlib import Path

import wow_bis_plan
import wow_rank_ws
import wow_racebox
from wow_extras_tx import HUB_TX, TX

DATA = Path(__file__).resolve().parent.parent / "data"
FILES = {"consumables": "wow_consumables_dps.json", "trinkets": "wow_trinkets_dps.json"}
PATHS = {"consumables": "wow-forever/consommables/", "trinkets": "wow-forever/trinkets/"}
CATS = {"consumables": ["flask", "elixir", "food", "potion", "weapon", "scroll", "explosive", "conjured", "other"],
        "trinkets": ["raid", "dungeon", "quest", "craft", "rep", "vendor", "pvp", "unknown"]}
CLS_ID = {"warrior": 1, "paladin": 2, "hunter": 3, "rogue": 4, "priest": 5, "shaman": 7, "mage": 8, "warlock": 9, "druid": 11}
TANKS = ("warrior_protection", "paladin_protection", "druid_bear")
TOP = 12
MIN_LEVEL = 48                                             # trinkets
HEAL_STATS = ("4", "31", "3", "13", "30")
HEAL_NO_STAT = {13444, 18253, 20520, 12662, 20748}         # mana potions, runes and oil: their effect is not a stat in the database
_C = {}


def num(v, lang, d=1):
    return wow_rank_ws.num(v, lang, d).replace(" ", "\u00a0")


def load(name):
    if name not in _C:
        f = DATA / name
        _C[name] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    return _C[name]


def available():
    return all(load(f) for f in (*FILES.values(), "wow_extras_items.json"))


def items():
    return load("wow_extras_items.json")["items"]


def hidden(cls=None):
    """Consumables nobody can get today (source not open, holiday item...)."""
    d = load("wow_consumables_unobtainable.json") or {"ids": {}, "class_only": {}}
    return set(d["ids"]) | {x for x, v in d["class_only"].items() if cls and cls not in v}


def plus(v, lang, d=1):
    return ("+" if v >= 0 else "−") + num(abs(v), lang, d)


def pct(v, lang):
    return plus(v, lang) + ("\u00a0%" if lang == "fr" else "%")


def _item(x, lang):
    it = items()[str(x)]
    fr = it.get("fr")
    name = fr if lang == "fr" and fr and not fr.startswith("[") else it["en"]
    fx = [re.sub(r"\s*\(\d+ S(?:ec)? (?:Recharge|Cooldown)\)", "", f).replace("\n", " ") for f in it["fx"].get(lang) or it["fx"]["en"]]
    if it.get("cat"):                                      # consumables: no "Use:", and for a meal only what it leaves behind
        fx = [re.sub(r"^(?:Utilise|Use)\s*:\s*", "", f) for f in fx]
        if it["cat"] == "food":
            fx = [" ".join(p for p in re.split(r"(?<=[.!]) ", f) if not re.match(r"(?:Rend |Restores |Vous devez rester assis|Must remain seated|L.exp\u00e9rience|Experience|.*experience gained)", p)) or f for f in fx]
    return it, name, re.sub(r"\s+", " ", " · ".join(fx)).strip()


def _src_cat(it):
    return {"raid": "raid", "token": "raid", "drop": "dungeon", "t05": "quest", "quest": "quest", "craft": "craft", "rep": "rep", "vendor": "vendor", "pvp": "pvp"}.get(it.get("from"), "unknown")


def _row(kind, r, lang, t, base, best, helpers, two_weapons=False):
    it, name, fx = _item(r["id"], lang)
    o = {"id": r["id"], "name": name, "icon": it.get("icon") or "inv_misc_questionmark", "q": it.get("q") or 1, "fx": fx, "gain": r["gain"], "txt": plus(r["gain"], lang),
         "err": t["margin"].format(e=num(r["err"], lang)), "pct": t["of"].format(p=pct(r["gain"] / base * 100, lang)), "w": round(max(2, r["gain"] / best * 100)), "used": r["used"],
         "tps": plus(r["tps"], lang, 0) if r["tps"] else "", "notes": [], "src": None}
    if it.get("prof") in t["profs"]:
        o["notes"].append(t["prof"].format(p=t["profs"][it["prof"]]))
    if kind == "trinkets":
        s = wow_bis_plan.source(lang, it, *helpers) if it.get("from") else {"src": t["cats"]["unknown"], "extra": "", "path": None}
        o["src"], o["cat"] = {"txt": s["src"], "extra": s["extra"], "path": s["path"]}, _src_cat(it)
        if r.get("partial"):
            o["notes"].append(t["partial"])
        tw = [n for n in dict.fromkeys(_item(x, lang)[1] for x in r.get("twins") or [] if str(x) in items()) if n != name]
        if tw:
            o["notes"].append(t["same"].format(x=", ".join(tw)))
    else:
        o["cat"], h = r["cat"], r.get("hands")
        if r.get("hand"):
            o["notes"].append(t["hand_" + r["hand"]])
        if h and two_weapons and all(h) and h[0] != h[1]:
            o["notes"].append(t["mix"].format(x=_item(h[1] if h[0] == r["id"] else h[0], lang)[1]))
    return o


def _groups(kind, rows, t):
    """One entry per category that has something to show."""
    out = []
    for c in CATS[kind]:
        l = [r for r in rows if r["cat"] == c]
        if l:
            out.append({"id": c, "label": t["cats"][c], "rule": t["rules"].get(c, "") if kind == "consumables" else "", "rows": l[:TOP], "rest": l[TOP:], "n": len(l)})
    return out


def _stones(rows):
    """The two dense stones are one choice (blade or blunt): keep the one that goes on the main hand."""
    st = [r for r in rows if r.get("hands")]
    return [r for r in rows if not r.get("hands") or r["id"] == st[0]["hands"][0]]


def _level_ok(x):
    it = items().get(str(x)) or {}
    return (it.get("req") or 0) >= MIN_LEVEL


def _sim_spec(kind, sid, lang, t, helpers):
    d = load(FILES[kind])["specs"].get(sid)
    if not d:
        return None
    k, cons = t[kind], kind == "consumables"
    src = _stones([r for r in d["rows"] if str(r["id"]) not in hidden(sid.split("_")[0])]) if cons else [r for r in d["rows"] if _level_ok(r["id"])]
    good = [r for r in src if r["gain"] > 2 * r["err"] and r["gain"] >= .5]
    best = max([r["gain"] for r in good] or [1])
    gear = ((load("wow_max_dps.json") or {"specs": {}})["specs"].get(sid) or {}).get("gear") or []
    two = len(gear) > 15 and bool(gear[15][0]) and sid.split("_")[0] in ("warrior", "rogue", "hunter")
    rows = [_row(kind, r, lang, t, d["dps"], best, helpers, two) for r in good]
    nm = lambda x: _item(x, lang)[1]
    s = {"tank": sid in TANKS, "dps": num(d["dps"], lang, 0), "groups": _groups(kind, rows, t), "none": []}
    if cons:
        gid = {r["id"] for r in good}
        s["none"] = list(dict.fromkeys(nm(r["id"]) for r in src if r["id"] not in gid and r["used"]))
        s["kit"] = [r for r in rows if r["used"]]
        s["kit_total"], s["kit_pct"] = plus(d["dps"] - d["bare"], lang), pct((d["dps"] - d["bare"]) / d["bare"] * 100, lang)
        s["kit_p"] = k["kit_p"].format(a=num(d["bare"], lang, 0), b=num(d["dps"], lang, 0))
        if d["swaps"] and d["best"] - d["dps"] >= 2:
            s["kit_up"] = k["kit_up"].format(x=t["sep"].join((k["kit_for"].format(new=nm(n), old=nm(o)) if o else k["kit_add"].format(new=nm(n))) for _, o, n in d["swaps"]), b=num(d["best"], lang, 0))
    else:
        s["kit"] = rows
        pairs = [p for p in d["pairs"] if all(p[:2]) and all(_level_ok(x) for x in p[:2])]
        a, b, g, _ = pairs[0]
        s["kit_total"], s["kit_pct"] = plus(g, lang), pct(g / d["bare"] * 100, lang)
        s["pair"] = [{"name": nm(x), "icon": _item(x, lang)[0].get("icon"), "q": _item(x, lang)[0].get("q") or 1} for x in (a, b)]
        s["kit_p"] = k["kit_p"].format(x=nm(a), y=nm(b), g=plus(g, lang))
        s["pairs"] = [{"a": nm(p[0]), "b": nm(p[1]), "g": plus(p[2], lang), "worn": set(p[:2]) == set(d["worn"])} for p in pairs[:6]]
    s["top3"] = ", ".join(f"{r['name']} ({r['txt']} DPS)" for r in rows[:3])
    return s


def _heal_spec(kind, cid, lang, t, helpers):
    rows = []
    for x, it in items().items():
        if x in hidden(cid):
            continue
        if ("kind" in it) != (kind == "trinkets") or (it.get("cls") and CLS_ID[cid] not in it["cls"]):
            continue
        st = {k: v for k, v in (it.get("st") or {}).items() if k in HEAL_STATS and v > 0}
        if not (st.keys() & {"4", "31", "3", "13"}) and int(x) not in HEAL_NO_STAT:
            continue
        if kind == "trinkets" and not _level_ok(x) or kind != "trinkets" and (it.get("lvl") or 0) < 45 and it["cat"] != "other" and int(x) not in HEAL_NO_STAT:
            continue
        r = _row(kind, {"id": int(x), "gain": 0, "err": 0, "tps": 0, "used": False, "cat": it.get("cat")}, lang, t, 1, 1, helpers)
        r["txt"] = " · ".join(f"+{num(v, lang, 0)} {t['heal_st'][k]}" for k, v in sorted(st.items(), key=lambda z: HEAL_STATS.index(z[0])))
        r["key"], r["heal"] = tuple(-st.get(k, 0) for k in HEAL_STATS), True
        rows.append(r)
    rows.sort(key=lambda r: r["key"])
    return {"heal": True, "kit": rows if kind == "trinkets" else [], "groups": _groups(kind, rows, t), "none": []}


def hub_tile(cls, xt):
    """One class of the hub (/wow-forever/consommables/, /wow-forever/trinkets/): each spec with its full kit or best pair and its best single item."""
    rows = []
    for s in xt["specs"]:
        r = {"name": s["name"] + (" (Tank)" if s["slug"].endswith("-tank") else ""), "icon": s["icon"], "href": f"{xt['path']}#{s['slug']}", "role": s["role"]}
        if not s.get("heal"):
            top = max((x for g in s["groups"] for x in [*g["rows"], *g["rest"]]), key=lambda x: x["gain"], default=None)
            r["total"], r["top"] = s["kit_total"], {k: top[k] for k in ("name", "icon", "q", "txt")} if top else None
        rows.append(r)
    return {"id": cls["id"], "color": cls.get("color"), "path": xt["path"], "rows": rows}


def build(lang, kind, cls, helpers):
    """Data of one page. helpers: (zone_fr, zone_path, prof_info) of build_site."""
    t = TX[lang]
    k, cn, meta, specs = t[kind], cls["name"][lang], load(FILES[kind]), []
    for sp in cls["specs"]:
        sids = wow_racebox.GUIDE.get((cls["id"], sp["id"]))
        base = {"slug": sp["id"], "icon": f"assets/img/spec/{cls['id']}-{sp['id']}.png", "guide": f"wow-forever/guides/{cls['id']}/{sp['id']}/", "name": sp["name"][lang]}
        if not sids:
            specs.append({**base, "role": t["healer"], **_heal_spec(kind, cls["id"], lang, t, helpers)})
            continue
        for sid in sids:
            v = _sim_spec(kind, sid, lang, t, helpers)
            if v:
                specs.append({**base, "slug": sp["id"] + ("-tank" if len(sids) > 1 and v["tank"] else ""), "role": "Tank" if v["tank"] else "DPS", **v})
    order = {"DPS": 0, "Tank": 1}
    specs.sort(key=lambda s: order.get(s["role"], 2))
    faq = []
    for s in specs:
        if s.get("heal") or s["tank"] or not s["top3"]:
            continue
        a = k["faq_a"].format(top=s["top3"], tot=s["kit_total"]) if kind == "consumables" else k["faq_a"].format(top=s["top3"], x=s["pair"][0]["name"], y=s["pair"][1]["name"], g=s["kit_total"])
        faq.append((k["faq_q"].format(cls=cn, spec=s["name"]), a))
    n = num(meta["iterations"], lang, 0)
    other = "trinkets" if kind == "consumables" else "consumables"
    return {"kind": kind, "specs": specs, "faq": faq, "method": [(m[kind] if isinstance(m, dict) else m).format(n=n, s=meta["fight"]) for m in t["method"]],
            "title": k["title"].format(cls=cn), "desc": k["desc"].format(cls=cn), "h1": k["h1"].format(cls=cn), "intro": k["intro"], "k": dict(k, other_page=k["other_page"].format(cls=cn)),
            "path": f"{PATHS[kind]}{cls['id']}/", "other": f"{PATHS[other]}{cls['id']}/", "base": PATHS[kind], "generated": meta["generated"], "n": n}
