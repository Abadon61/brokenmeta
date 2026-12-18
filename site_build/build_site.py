"""Static-site generator for the real brokenmeta.gg production site.

Reads the exact same pipeline output the Claude Artifact prototype uses
(data/output/*.json) and renders real, crawlable, per-page-SEO static HTML
into site_build/dist/ -- one page per comp, one per champion, plus list
pages, sitemap.xml and robots.txt. No fabricated content: every number here
traces back to the same real Riot Match-V1 data as the Artifact version.

Run from anywhere:  py site_build/build_site.py
Output:              site_build/dist/  (upload this folder's CONTENTS to
                      Hostinger's public_html/)
"""
from __future__ import annotations

import hashlib
import json
import os
import zipfile
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import requests
from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup, escape

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
sys.path.insert(0, str(PROJECT / "src"))
from tft_tracker.champion_images import (  # noqa: E402
    build_augment_data, build_champion_image_map, build_family_docs, build_full_item_catalog, build_item_image_map,
    build_locale_champion_text_map, build_locale_item_text_map, build_locale_trait_name_map,
    build_team_planner_codes, build_trait_data, classify_item_offense,
)
from tft_tracker import config as tft_config  # noqa: E402 -- MIN_SAMPLE_FOR_TIER, shared with the rank filter's client-side re-tiering (see rank_filter_data below)
from tft_tracker.tierlist import TIER_BUCKETS, SHRINKAGE_PRIOR_GAMES  # noqa: E402 -- same reason

from lol_guide_view import build_guide_view, build_combo_view, patch_label, build_role_context, build_item_usage_index, item_usage_view  # noqa: E402
from lol_guides_editorial import EDITORIAL as LOL_GUIDE_EDITORIAL  # noqa: E402
import wow_content  # noqa: E402
import wow_talents  # noqa: E402
import wow_guides  # noqa: E402
import wow_spells  # noqa: E402
import wow_dps_sim  # noqa: E402
import wow_ah  # noqa: E402
import wow_bis_optimizer  # noqa: E402
import wow_transmog_texts  # noqa: E402
import wow_news  # noqa: E402
import game_news  # noqa: E402
import site_policy  # noqa: E402 -- removed pages, noindex, ads, TFT config (2026-12-17)
import wow_rank_texts  # noqa: E402
import wow_tierlist  # noqa: E402
import wow_tierlist_ws  # noqa: E402 -- the DPS ranking from the WoWSims Forever engine
import wow_rank_ws  # noqa: E402 -- its spec pages (/wow-forever/classement/<spec>/)
import wow_char  # noqa: E402
import wow_stat_bench  # noqa: E402
import wow_talent_matrix  # noqa: E402
import wow_article_bis  # noqa: E402 -- the "best BiS items per spec" article (2026-12-11)
import wow_launch  # noqa: E402
import wow_guide_seo  # noqa: E402
import wow_racepick  # noqa: E402
import wow_racepick_tx  # noqa: E402
import wow_racebox  # noqa: E402
import wow_bis_plan  # noqa: E402
import wow_class_sets  # noqa: E402
import wow_sets  # noqa: E402
import wow_dungeon_extras as dgx  # noqa: E402
import wow_guide_rotation  # noqa: E402
import wow_articles  # noqa: E402
import wow_simulator  # noqa: E402

# Level-1 base stats: race base + class bonus (both flat, additive tables -- this is how vanilla-style
# character creation actually works, not a per-race-and-class combined lookup). Read by hand from
# https://rankedboost.com/world-of-warcraft/classic-stats/ (user-provided source). No growth-per-level
# curve exists in our data, so this is explicitly labelled "level 1" wherever it's shown, never blended
# silently into level-60 gear stats. The new Forever-only "Skyborne" race has no published values yet.
# Module-level (not per-language-loop-local) since both the character optimizer page and
# wow_bis_optimizer.py's own engine-driven BIS pass (2026-09-26) need this same static table.
OP_RACE_BASE_STATS = {
    "human": {"str": 20, "agi": 20, "sta": 20, "int": 20, "spi": 21},
    "dwarf": {"str": 22, "agi": 16, "sta": 23, "int": 19, "spi": 19},
    "nightelf": {"str": 17, "agi": 25, "sta": 19, "int": 20, "spi": 20},
    "gnome": {"str": 15, "agi": 23, "sta": 19, "int": 24, "spi": 20},
    "orc": {"str": 23, "agi": 17, "sta": 22, "int": 17, "spi": 23},
    "undead": {"str": 19, "agi": 18, "sta": 21, "int": 18, "spi": 25},
    "tauren": {"str": 25, "agi": 15, "sta": 22, "int": 15, "spi": 22},
    "troll": {"str": 21, "agi": 22, "sta": 21, "int": 16, "spi": 21},
}
OP_CLASS_BONUS_STATS = {
    "warrior": {"str": 3, "agi": 0, "sta": 2, "int": 0, "spi": 0},
    "paladin": {"str": 2, "agi": 0, "sta": 2, "int": 0, "spi": 1},
    "shaman": {"str": 1, "agi": 0, "sta": 1, "int": 1, "spi": 1},
    "warlock": {"str": 0, "agi": 0, "sta": 1, "int": 2, "spi": 2},
    "hunter": {"str": 0, "agi": 3, "sta": 1, "int": 0, "spi": 1},
    "druid": {"str": 1, "agi": 0, "sta": 0, "int": 2, "spi": 2},
    "mage": {"str": 0, "agi": 0, "sta": 0, "int": 3, "spi": 2},
    "rogue": {"str": 1, "agi": 3, "sta": 1, "int": 0, "spi": 0},
    "priest": {"str": 0, "agi": 0, "sta": 0, "int": 2, "spi": 3},
}
OP_STATS_SOURCE = {"label": "RankedBoost — WoW Classic Stats", "url": "https://rankedboost.com/world-of-warcraft/classic-stats/"}


# Simulator ranking (site_build/sim60/ranking.mjs -> data/wow_ranking60.json): the simulator's spec id -> (class id, Forever spec id, suffix key)
# Survival hunters are melee in WoW: Forever (user, 2026-10-10): the simulator's "hunter_survival" (ranged) entry is not ranked;
# "hunter_melee" is THE Survival entry, shown as "Survival" without a suffix.
SIM60_RANK_SPECS = {
    "warrior_fury": ("warrior", "fury", ""), "warrior_arms": ("warrior", "arms", ""), "warrior_protection": ("warrior", "protection", ""),
    "rogue_combat": ("rogue", "combat", ""), "rogue_assassination": ("rogue", "assassination", ""), "rogue_subtlety": ("rogue", "subtlety", ""),
    "mage_fire": ("mage", "fire", ""), "mage_frost": ("mage", "frost", ""), "mage_arcane": ("mage", "arcane", ""),
    "warlock_affliction": ("warlock", "affliction", ""), "warlock_destruction": ("warlock", "destruction", ""), "warlock_demonology": ("warlock", "demonology", ""),
    "hunter_marksmanship": ("hunter", "marksmanship", ""), "hunter_beastmastery": ("hunter", "beast-mastery", ""), "hunter_melee": ("hunter", "survival", ""),
    "priest_shadow": ("priest", "shadow", ""), "shaman_elemental": ("shaman", "elemental", ""), "shaman_enhancement": ("shaman", "enhancement", ""),
    "druid_balance": ("druid", "balance", ""), "druid_feral": ("druid", "feral-combat", ""), "druid_bear": ("druid", "feral-combat", "bear"), "paladin_retribution": ("paladin", "retribution", ""),
    "paladin_protection": ("paladin", "protection", ""),
}
SIM60_SUFFIX = {"fr": {"ranged": " (distance)", "melee": " (mêlée)", "bear": " (ours)"}, "en": {"ranged": " (ranged)", "melee": " (melee)", "bear": " (bear)"}}


def build_wow_ranking60(wt_classes, lang, fname="wow_ranking60.json"):
    """Rows of the hub's DPS ranking (and, apart, the tanks by threat per second) from the level-60 simulator's data/wow_ranking60.json.
    Returns ([], []) when the file does not exist, so the caller can fall back to the older engine."""
    path = PROJECT / "data" / fname
    if not path.exists():
        return [], []
    data = json.loads(path.read_text(encoding="utf-8"))
    classes = {c["id"]: c for c in wt_classes}
    dps_rows, tank_rows = [], []
    for r in data["specs"]:
        m = SIM60_RANK_SPECS.get(r["spec"])
        cls = classes.get(m[0]) if m else None
        if not m or not cls:
            continue
        spec_name = next((x["name"][lang] for x in cls.get("specs", []) if x["id"] == m[1]), m[1]) + SIM60_SUFFIX[lang].get(m[2], "")
        row = {
            "spec_id": r["spec"], "class_id": m[0], "class_name": cls["name"][lang], "class_color": cls.get("color"), "spec_icon": f"assets/img/spec/{m[0]}-{m[1]}.png",
            "spec_name": spec_name, "role": r["role"], "dps": r["dps"], "sem": r.get("sem"), "guide_path": f"wow-forever/guides/{m[0]}/{m[1]}/",
            "slug": r["spec"].replace("_", "-"), "detail": r.get("detail"), "guide_spec": m[1],
        }
        row["page_path"] = f"wow-forever/classement/{row['slug']}/" if row["detail"] else row["guide_path"]      # the detail page needs the simulator's detail data
        if r["role"] == "tank":
            row.update({"tps": r["tps"], "dtps": r["dtps"], "health": r["health"], "dps": r["tps"], "aoe": r.get("aoe"), "spells": r.get("spells") or []})
            tank_rows.append(row)
        else:
            dps_rows.append(row)
    dps_rows.sort(key=lambda x: x["dps"], reverse=True)
    tank_rows.sort(key=lambda x: x["dps"], reverse=True)
    return dps_rows, tank_rows


OUT = PROJECT / "data" / "output"

_MONTHS = {"fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"],
           "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]}


def _fmt_int(n):
    return f"{int(round(n)):,}".replace(",", " ")


_SPELL_IDS = {}


def _spell_ids():
    """name (EN and FR) -> Wowhead Forever spell id, highest rank of the simulator's tables first, then the glossary."""
    if _SPELL_IDS:
        return _SPELL_IDS
    sp = json.loads((ROOT / "sim60" / "data" / "spells60.json").read_text(encoding="utf-8"))
    for cls_data in sp.values():
        for name, rec in (cls_data.get("extra") or {}).items():
            _SPELL_IDS.setdefault(name, rec["spell_id"])
    for gp in sorted((PROJECT / "data" / "wow_spells").glob("*.json")):
        g = json.loads(gp.read_text(encoding="utf-8"))
        cls = gp.stem
        for ab in g.get("abilities", []):
            nm = ab.get("name") or {}
            top = ((sp.get(cls) or {}).get("top") or {}).get(ab.get("id"))
            sid = top["spell_id"] if top else ab.get("wowhead_spell_id")
            for n in (nm.get("en"), nm.get("fr")):
                if n and sid:
                    _SPELL_IDS.setdefault(n, sid)
    for k in [k for k in _SPELL_IDS if len(k) < 4]:
        del _SPELL_IDS[k]
    return _SPELL_IDS


_SL_RE = []


def spell_links(text):
    """Jinja filter: escapes a text and turns every known spell name into a Wowhead Forever link with its icon (the page's tooltip script draws both)."""
    from markupsafe import Markup, escape
    if not _SL_RE:
        ids = _spell_ids()
        names = sorted(ids, key=len, reverse=True)
        _SL_RE.append((re.compile(r"(?<![\w>])(" + "|".join(re.escape(str(escape(n))) for n in names) + r")(?![\w])"), {str(escape(n)): ids[n] for n in names}))
    rx, ids = _SL_RE[0]
    s = str(escape(text))
    return Markup(rx.sub(lambda m: f'<a class="rs-spell" href="https://www.wowhead.com/forever/spell={ids[m.group(1)]}" data-wh-icon-size="small" rel="noopener nofollow" target="_blank">{m.group(1)}</a>', s))


def _curve_svg(c, lang, stat_label, rx):
    """One stat curve as an inline SVG line chart (DPS against the stat), with the current gear and the estimated cap marked."""
    W, H, L, R, T, B = 460, 210, 46, 16, 16, 38
    xs = [p[0] for p in c["points"]]
    ys = [p[1] for p in c["points"]]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    pad = (y1 - y0) * 0.1 or 1.0
    y0 -= pad
    y1 += pad
    sx = lambda x: L + (x - x0) / ((x1 - x0) or 1) * (W - L - R)
    sy = lambda y: T + (1 - (y - y0) / ((y1 - y0) or 1)) * (H - T - B)
    num = lambda v, d=0: (f"{v:.{d}f}".replace(".", ",") if lang == "fr" else f"{v:.{d}f}")
    unit = "%" if c["unit"] == "pct" else ""
    parts = [f'<svg class="cv-svg" viewBox="0 0 {W} {H}" role="img" aria-label="{stat_label}" xmlns="http://www.w3.org/2000/svg">']
    for k in range(5):
        v = y0 + (y1 - y0) * k / 4
        parts.append(f'<line class="cv-grid" x1="{L}" x2="{W - R}" y1="{sy(v):.1f}" y2="{sy(v):.1f}"/><text class="cv-t" x="{L - 6}" y="{sy(v) + 3:.1f}" text-anchor="end">{v:.0f}</text>')
    for k in range(5):
        v = x0 + (x1 - x0) * k / 4
        parts.append(f'<text class="cv-t" x="{sx(v):.1f}" y="{H - B + 15}" text-anchor="middle">{num(v, 1 if c["unit"] == "pct" else 0)}{unit}</text>')
    parts.append(f'<text class="cv-t cv-axis" x="{(L + W - R) / 2:.0f}" y="{H - 5}" text-anchor="middle">{stat_label}</text>')
    pts = " ".join(f"{sx(p[0]):.1f},{sy(p[1]):.1f}" for p in c["points"])
    parts.append(f'<polygon class="cv-area" points="{sx(x0):.1f},{sy(y0):.1f} {pts} {sx(x1):.1f},{sy(y0):.1f}"/><polyline class="cv-line" points="{pts}"/>')
    for p in c["points"]:
        parts.append(f'<circle class="cv-dot" cx="{sx(p[0]):.1f}" cy="{sy(p[1]):.1f}" r="2.6"><title>{num(p[0], 1 if c["unit"] == "pct" else 0)}{unit} : {p[1]:.0f} DPS</title></circle>')
    parts.append(f'<line class="cv-now" x1="{sx(xs[0]):.1f}" x2="{sx(xs[0]):.1f}" y1="{T}" y2="{H - B}"/><text class="cv-t cv-tnow" x="{sx(xs[0]) + 4:.1f}" y="{T + 9}">{rx["cv_now"]}</text>')
    if c.get("cap") is not None and x0 < c["cap"] <= x1:
        parts.append(f'<line class="cv-cap" x1="{sx(c["cap"]):.1f}" x2="{sx(c["cap"]):.1f}" y1="{T}" y2="{H - B}"/><text class="cv-t cv-tcap" x="{sx(c["cap"]) - 4:.1f}" y="{T + 22}" text-anchor="end">{rx["cv_cap_label"]} ≈ {num(c["cap"], 1 if c["unit"] == "pct" else 0)}{unit}</text>')
    parts.append("</svg>")
    return "".join(parts)


def _curves_and_procs(lang, rx, d, r):
    """Chart blocks and proc rows of a ranking page, from the ranking's detail.curves / detail.procs."""
    stat_names = wow_guide_rotation.G60[lang]["stats"]
    curves = []
    for c in d.get("curves") or []:
        label = stat_names.get(c["stat"], c["stat"])
        pts = c["points"]
        step = (pts[1][0] - pts[0][0]) or 1
        gain = max(0.0, (pts[1][1] - pts[0][1]) / step)
        unit = ("point de %" if lang == "fr" else "1%") if c["unit"] == "pct" else ("point" if lang == "fr" else "point")
        fmt = lambda v, dg=1: (f"{v:.{dg}f}".replace(".", ",") if lang == "fr" else f"{v:.{dg}f}")
        if c.get("cap") is not None:
            cap_txt = rx["cv_cap"].format(x=fmt(c["cap"], 1 if c["unit"] == "pct" else 0) + (" %" if lang == "fr" and c["unit"] == "pct" else "%" if c["unit"] == "pct" else ""), stat=label.lower() if lang == "en" else label)
        else:
            cap_txt = rx["cv_nocap"].format(stat=label, g=fmt(gain * (1 if c["unit"] == "pt" else 1), 2), u=("1 %" if c["unit"] == "pct" else ("point" if lang == "fr" else "point")))
        curves.append({"label": label, "svg": _curve_svg(c, lang, label, rx), "text": cap_txt, "capped": c.get("cap") is not None})
    procs = []
    talents = {t["name"]["en"]: t for t in d.get("talents") or []}
    for p in d.get("procs") or []:
        tx = wow_rank_texts.PROC_TX.get(p["name"])
        lab = (tx[0] if lang == "fr" else tx[1]) if tx else p["name"]
        desc = None
        for tn in wow_rank_texts.PROC_TALENT.get(p["name"], []):
            if tn in talents:
                desc = talents[tn]["desc"][lang]
                lab = talents[tn]["name"][lang] if p["name"] not in ("Maelstrom Weapon", "Vengeance", "Frenzy", "Lightning Bolt (Overload)", "Clearcasting") else lab
                break
        if desc is None and tx and tx[2]:
            desc = tx[2][0 if lang == "fr" else 1]
        procs.append({"label": lab, "perMin": (f"{p['perMin']:.1f}".replace(".", ",") if lang == "fr" else f"{p['perMin']:.1f}"), "desc": desc})
    return curves, procs


def _talent_view(lang, rx, r, d, cls, notes=True):
    """Talent section of a ranking page: the class's real talent trees with the build's points, the constraints and the measured value of each talent."""
    if not cls:
        return None
    where = {t["name"]["en"]: (sp, t) for sp in cls["specs"] for t in sp["talents"]}
    flags = [{"id": where[t["name"]["en"]][1]["id"], "points": t["rank"], "why": {"fr": "", "en": ""}} for t in d["talents"] if t["name"]["en"] in where]
    suffix = r["spec_id"].split("_", 1)[1]
    own = next((sp for sp in cls["specs"] if sp["id"].replace("-", "") == suffix or sp["id"].startswith(suffix)), None)
    if own is None:
        pts = {sp["id"]: sum(f["points"] for f in flags if where_id(cls, f["id"]) == sp["id"]) for sp in cls["specs"]}
        own = next(sp for sp in cls["specs"] if sp["id"] == max(pts, key=pts.get))
    tpl = wow_guides.template_tree(cls, own, {"talents": flags})
    unit = rx["unit_tank"] if r["role"] == "tank" else rx["unit_dps"]
    tv = d.get("talentValues") or {}
    rows = []
    for t in d["talents"]:
        en = t["name"]["en"]
        sp, td = where.get(en, (None, None))
        v = tv.get(en, "missing")
        if v == "missing" or v is None:
            kind, txt = "gate", rx["val_none"]
        elif v["pct"] >= 0.3:
            kind, txt = "value", rx["val_lost"].format(g=(f"{v['gain']:.1f}".replace(".", ",") if lang == "fr" else f"{v['gain']:.1f}"), u=unit, p=(f"{v['pct']:.1f}".replace(".", ",") if lang == "fr" else f"{v['pct']:.1f}"))
        else:
            kind, txt = "zero", rx["val_zero"]
        rows.append({"name": t["name"][lang], "rank": t["rank"], "max": t["max"], "tier": td["row"] if td else "", "tree": sp["name"][lang] if sp else "", "kind": kind, "text": txt, "gain": (v or {}).get("gain", -1) if isinstance(v, dict) else -1, "desc": t["desc"][lang]})
    rows.sort(key=lambda x: (-x["gain"], x["tier"] if isinstance(x["tier"], int) else 99))
    cons = []
    for sp in cls["specs"]:
        mine = [(t, where[t["name"]["en"]][1]) for t in d["talents"] if t["name"]["en"] in where and where[t["name"]["en"]][0] is sp]
        if not mine:
            continue
        deep = max(mine, key=lambda x: x[1]["row"])[1]
        need = max([g["points"] for g in (deep.get("gates") or [])] or [0])
        cons.append(rx["why_tree"].format(tree=sp["name"][lang], pts=sum(x[0]["rank"] for x in mine), name=deep["name"][lang], row=deep["row"], need=need))
    top = [x for x in rows if x["kind"] == "value"][:3]
    gates = [x["name"] for x in rows if x["kind"] == "gate"]
    pts = {sp["name"][lang]: sum(t["rank"] for t in d["talents"] if t["name"]["en"] in where and where[t["name"]["en"]][0] is sp) for sp in cls["specs"]}
    tx = {"legend": rx["tl_legend"], "points": rx["tl_points"], "col_talent": rx["col_talent"], "col_tier": rx["col_tier"], "col_value": rx["col_value"]}
    return {"tpl": tpl, "rows": rows, "cons": cons, "rules": rx["why_rules"], "points": pts, "tx": tx,
            "top": rx["why_top"].format(top=", ".join(f"{x['name']} ({x['text'].split(' sans')[0].split(' without')[0]})" for x in top)) if top else None,
            "gates": rx["why_gate"].format(gates=", ".join(gates)) if gates else None,
            "notes": (wow_rank_texts.TALENT_NOTES.get(r["spec_id"]) or {}).get(lang, []) if notes else []}


def _alt_view(lang, rx, r, cls):
    """The build with the spell the ranking build does not take: trees, talent values, damage by ability, opening, DPS compared with the ranked build."""
    a = (r.get("detail") or {}).get("alt")
    if not a or not cls:
        return None
    tl = _talent_view(lang, rx, r, {"talents": a["talents"], "talentValues": a["talentValues"]}, cls, notes=False)
    tot = sum(x["dps"] for x in a["abilities"]) or 1.0
    abilities = [dict(x, cpm=round(x["casts"] / 3.0, 1) if x["casts"] else 0) for x in a["abilities"] if not x["name"].startswith(("Smokey", "Ephemeral"))][:12]
    delta = a["dps"] - r["dps"]
    f1 = lambda v: (f"{v:.1f}".replace(".", ",") if lang == "fr" else f"{v:.1f}")
    sign = lambda v: ("+" if v >= 0 else "−") + f1(abs(v))
    return {"title": rx["alt_title"].format(spell=a["spell"]), "intro": rx["alt_intro"].format(spell=a["spell"], best=f1(r["dps"]), dps=f1(a["dps"]), delta=sign(delta), pct=sign(100 * delta / r["dps"])),
            "dps": f1(a["dps"]), "delta": sign(delta), "dps_label": rx["alt_dps"], "delta_label": rx["alt_delta"], "rows_h": rx["alt_rows"], "abil_h": rx["alt_abil"], "open_h": rx["alt_open"],
            "col_ability": rx["col_ability"], "col_dps": rx["col_dps"], "col_casts": rx["col_casts"], "tl": tl, "abilities": abilities,
            "opening": [o for o in (a.get("opening") or []) if "(off-hand)" not in o["n"]]}


def where_id(cls, tid):
    return next(sp["id"] for sp in cls["specs"] for t in sp["talents"] if t["id"] == tid)


def _render_rank_spec(render, canonical_for, lang, wow_ui, r, rlist, i, wt_classes):
    """One detail page of the ranking: /wow-forever/classement/<spec>/ (talents, gear, rotation, damage by ability)."""
    rx = wow_rank_texts.TX[lang]
    d = r["detail"]
    cls = next((c for c in wt_classes if c["id"] == r["class_id"]), None)
    tot = sum(a["dps"] for a in d["abilities"]) or 1.0
    abilities = [dict(a, share=round(100 * a["dps"] / tot, 1), cpm=round(a["casts"] / 3.0, 1) if a["casts"] else 0) for a in d["abilities"]]
    # talents grouped by tree, in the class's tree order
    trees = []
    for sp in (cls or {}).get("specs", []):
        ts = [t for t in d["talents"] if t["tree"] == sp["id"]]
        if ts:
            trees.append({"name": sp["name"][lang] if isinstance(sp["name"], dict) else sp["name"], "points": sum(t["rank"] for t in ts),
                          "talents": [{"name": t["name"][lang], "rank": t["rank"], "max": t["max"], "desc": t["desc"][lang]} for t in sorted(ts, key=lambda t: (t["row"], t["name"]["en"]))]})
    order = {k: n for n, k in enumerate(wow_rank_texts.SLOT_ORDER)}
    labels = wow_rank_texts.SLOTS[lang]
    items = _gear_items(lang, d, labels, order)
    st = d.get("stats") or {}
    pct = lambda v: f"{v * 100:.1f} %" if lang == "fr" else f"{v * 100:.1f}%"
    stats = []
    prim = st.get("prim") or {}
    for k in ("str", "agi", "sta", "int", "spi"):
        if prim.get(k):
            stats.append((wow_rank_texts.STAT_LABELS[lang][k], _fmt_int(prim[k])))
    if st.get("ap"):
        stats.append((rx["st_ap"], _fmt_int(st["ap"])))
    if st.get("sp"):
        stats.append((rx["st_sp"], _fmt_int(st["sp"])))
    if st.get("crit") is not None:
        stats.append((rx["st_crit"], pct(st["crit"])))
    if st.get("hit") is not None:
        stats.append((rx["st_hit"], pct(st["hit"])))
    if st.get("armor"):
        stats.append((rx["st_armor"], _fmt_int(st["armor"])))
    if st.get("mana") and r["role"] != "tank" and r["class_id"] in ("mage", "warlock", "priest", "druid", "shaman", "paladin", "hunter"):
        stats.append((rx["st_mana"], _fmt_int(st["mana"])))
    kpis = [(rx["st_crit"], pct(st["crit"]))] if st.get("crit") is not None else []
    if st.get("sp") and r["class_id"] in ("mage", "warlock", "priest") or r["spec_id"] in ("shaman_elemental", "druid_balance"):
        kpis.append((rx["st_sp"], _fmt_int(st.get("sp") or 0)))
    elif st.get("ap"):
        kpis.append((rx["st_ap"], _fmt_int(st["ap"])))
    value = _fmt_int(r["dps"]) + (" TPS" if r["role"] == "tank" else " DPS")
    tank = st.get("tank") or {}
    if r["role"] == "tank" and tank:
        L = {"fr": ("Défense", "Esquive", "Parade", "Blocage", "Valeur de blocage", "Armure"), "en": ("Defense", "Dodge", "Parry", "Block", "Block value", "Armor")}[lang]
        stats = [(wow_rank_texts.STAT_LABELS[lang][k], _fmt_int(prim[k])) for k in ("str", "agi", "sta") if prim.get(k)]
        stats += [(L[0], _fmt_int(tank.get("defense", 0))), (L[1], pct(tank.get("dodge", 0))), (L[2], pct(tank.get("parry", 0))), (L[3], pct(tank.get("block", 0))),
                  (L[4], _fmt_int(tank.get("blockValue", 0))), (L[5], _fmt_int(tank.get("armor", 0)))]
        kpis = []
    # weapon procs named like a class spell (the Gatorbite Axe's "Rend") are not part of the rotation
    setup = d.get("setup") or {}
    pick = lambda e: {"name": (wow_rank_texts.SETUP_FR.get(e["id"]) or e["name"]) if lang == "fr" else e["name"], "eff": wow_rank_texts.setup_effect(lang, e), "sid": e.get("sid")}
    setup_groups = [
        {"title": rx["buffs_buffs"], "items": [pick(e) for e in setup.get("buffs", [])], "note": None},
        {"title": rx["buffs_cons"], "items": [pick(e) for e in setup.get("consumables", [])], "note": rx["cons_rule"]},
        {"title": rx["buffs_debuffs"], "items": [pick(e) for e in setup.get("debuffs", [])], "note": None},
    ]
    # stat priority: the measured weights, only the stats that bring something
    gx = wow_guide_rotation.G60[lang]
    rating = {"critstrkrtng": 14, "hitrtng": 10, "hastertng": 10}
    caps = {c["stat"]: c.get("cap") for c in (d.get("curves") or [])}
    prio = []
    for x in sorted(d.get("weights") or [], key=lambda w: -w["per"] / rating.get(w["stat"], 1)):
        k = rating.get(x["stat"], 1)
        if x["per"] <= 0 or x["rel"] / k < 0.05:
            continue
        g = f"{x['per'] / k:.2f}"
        t = rx["prio_row"].format(stat=gx["stats"][x["stat"]], g=g.replace(".", ",") if lang == "fr" else g, u=gx["w_unit_rating"] if k > 1 else gx["w_unit_pt"])
        if caps.get(x["stat"]) is not None and k > 1:
            cv = f"{caps[x['stat']]:.1f}".replace(".", ",") if lang == "fr" else f"{caps[x['stat']]:.1f}"
            t += " (" + rx["prio_cap"].format(x=cv + (" %" if lang == "fr" else "%")) + ")"
        prio.append({"text": t})
    curves, procs = _curves_and_procs(lang, rx, d, r)
    tl = _talent_view(lang, rx, r, d, cls)
    alt = _alt_view(lang, rx, r, cls)
    opening = [o for o in (d.get("opening") or []) if "(off-hand)" not in o["n"] and not (o["n"] == "Rend" and r["class_id"] != "warrior")]
    pg = {
        "title": rx["title"].format(cls=r["class_name"], spec=r["spec_name"]), "desc": rx["desc"].format(cls=r["class_name"], spec=r["spec_name"]),
        "h1": rx["h1"].format(cls=r["class_name"], spec=r["spec_name"]), "intro": rx["intro"].format(cls=r["class_name"], spec=r["spec_name"]),
        "value": value, "rank": i + 1, "rank_of": rx["rank_of"].format(n=len(rlist)), "kpis": kpis[:2],
        "dtps": _fmt_int(r.get("dtps") or 0), "health": _fmt_int(r.get("health") or 0),
        "rotation": wow_rank_texts.ROTATION[r["spec_id"]][lang],
        "opening": opening, "abilities": abilities, "uptimes": d.get("uptimes") or [], "trees": trees, "gear": items,
        "effects": d.get("effects") or [], "setup": [g for g in setup_groups if g["items"]], "prio": prio, "curves": curves, "procs": procs, "tl": tl, "alt": alt, "stats": stats, "prev": rlist[i - 1] if i > 0 else None, "next": rlist[i + 1] if i + 1 < len(rlist) else None,
        "duo": _tank_duo(lang, r),
    }
    # WoWSims' threat for the tank presets it publishes (wowsims_rank/run_tanks.py): shown next to our figure, the ranking stays on our simulator (2026-11-28)
    _tf = PROJECT / "data" / "wow_tanks_wowsims.json"
    _trows = [x for x in (json.loads(_tf.read_text(encoding="utf-8"))["rows"] if _tf.exists() else []) if x["spec"] == r["spec_id"]] if r["role"] == "tank" else []
    if _trows:
        _n = lambda v: f"{v:,.0f}".replace(",", " " if lang == "fr" else ",")
        _parts = ", ".join(f"{_n(x['tps'])} TPS ({(x['preset'] or '').replace('Pre-BiS - ', '')})" for x in _trows)
        pg["ws_tank"] = (f"Avec le moteur WoWSims et les préréglages Pre-BiS de wowsims.com (sans objet de raid) : {_parts}. Le classement des tanks reste calculé par notre simulateur, avec un autre équipement : les deux chiffres ne se comparent pas directement."
                         if lang == "fr" else f"With the WoWSims engine and the Pre-BiS presets of wowsims.com (no raid item): {_parts}. The tank ranking is still computed by our simulator, with other gear: the two figures do not compare directly.")
    if r["role"] == "tank":                      # tanks are ranked by threat, not damage
        swap = (("DPS par technique", "menace et dégâts par technique"), ("et DPS", "et menace"), ("DPS", "menace")) if lang == "fr" else (("DPS by ability", "threat and damage by ability"), ("and DPS", "and threat"), ("DPS", "threat"))
        for k in ("title", "desc", "h1", "intro"):
            for x, y in swap:
                pg[k] = pg[k].replace(x, y)
    path = "/wow-forever/" + "classement/" + r["slug"] + "/"
    url = canonical_for(path, lang)
    # SEO limits (2026-10-13): title <= 60, description <= 155; the longest tank names overflow, so drop the least useful words
    if len(pg["title"]) > 60:
        pg["title"] = pg["title"].replace(", rotation", "")
    if len(pg["desc"]) > 155:
        pg["desc"] = pg["desc"].replace(", calculés par simulation", ", simulés").replace(", calculated by simulation", ", simulated")
    assert len(pg["title"]) <= 60 and len(pg["desc"]) <= 155, (pg["title"], len(pg["title"]), len(pg["desc"]))
    render("wow_rank_spec.html", path, lang, active_nav="wow", active_sub="wow-index", rx=rx, pg=pg, r=r, wow_disclaimer=wow_content.DISCLAIMER[lang],
           breadcrumb_schema=breadcrumb_schema([(wow_ui["section"], canonical_for("/", lang)), (r["class_name"] + " " + r["spec_name"], url)]),
           article_schema=build_article_schema(pg["h1"], url, pg["desc"]))


_ZONE_FR = {}


def zone_fr(zone, lang):
    """French name of a dungeon or raid (the WoWSims database names zones in English); other zones keep their English name."""
    if lang != "fr" or not zone:
        return zone
    if not _ZONE_FR:
        for f, k in ((PROJECT / "data" / "wow_dungeons" / "dungeons.json", "dungeons"), (PROJECT / "data" / "wow_raids" / "raids.json", "raids")):
            for d in json.loads(f.read_text(encoding="utf-8"))[k]:
                _ZONE_FR[d["name"]["en"]] = d["name"]["fr"]
    return _ZONE_FR.get(zone, zone)


def _render_rank_ws(render, canonical_for, lang, wow_ui, r, rlist, i):
    """Spec page of the WoWSims ranking: /wow-forever/classement/<spec>/ (the build WoWSims ranks, checked against Wowhead)."""
    pg = wow_rank_ws.page(lang, r, i, rlist, zone_path, _prof_info, zone_fr)
    if not pg:
        return False
    path = "/wow-forever/classement/" + r["slug"] + "/"
    url = canonical_for(path, lang)
    assert len(pg["title"]) <= 60 and len(pg["desc"]) <= 155, (pg["title"], len(pg["title"]), pg["desc"], len(pg["desc"]))
    render("wow_rank_ws.html", path, lang, active_nav="wow", active_sub="wow-index", tx=wow_rank_ws.TX[lang], pg=pg, r=r, wow_disclaimer=wow_content.DISCLAIMER[lang],
           breadcrumb_schema=breadcrumb_schema([(wow_ui["section"], canonical_for("/", lang)), (r["class_name"] + " " + r["spec_name"], url)]),
           article_schema=build_article_schema(pg["h1"], url, pg["desc"]))
    return True


_HEAL_BIS_CACHE = {}


def _HEAL_BIS():
    if "d" not in _HEAL_BIS_CACHE:
        f = PROJECT / "data" / "wow_healer_bis_power.json"
        _HEAL_BIS_CACHE["d"] = json.loads(f.read_text(encoding="utf-8"))["specs"] if f.exists() else {}
    return _HEAL_BIS_CACHE["d"]


def _healing_table(lang, cls_id, power=350, bis=None):
    """Efficiency of the class's healing spells at level 60 from the client numbers (data/wow_guides/healing60.json), at `power` healing power and no talents."""
    path = PROJECT / "data" / "wow_guides" / "healing60.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))["classes"].get(cls_id)
    if not data:
        return None
    tx = wow_guide_rotation.HEAL_TX[lang]
    fmt = lambda n: f"{int(round(n)):,}".replace(",", " " if lang == "fr" else ",")
    dec = lambda x: (f"{x:.2f}".replace(".", ",") if lang == "fr" else f"{x:.2f}")
    rows, duo = [], []
    for sp in data["spells"]:
        direct = sp["direct"]["base"] + sp["direct"]["coeff"] * power if sp.get("direct") else 0
        hot = sp["hot"]["ticks"] * (sp["hot"]["tick"] + sp["hot"]["coeff"] * power) if sp.get("hot") else 0
        ab = sp["absorb"]["base"] + (sp["absorb"].get("coeff") or 0) * power if sp.get("absorb") else 0
        one = direct + hot + ab
        t = max(sp["cast"], 1.5)
        extra = tx["hot"] if hot and direct else (tx["absorb"] if ab else "")
        jumps = HEAL_CHAIN.get(sp["spell_id"])
        eff = (lambda k, j=jumps: sum(j[:k])) if jumps else (lambda k, n=sp["targets"]: min(k, n))      # heals landed when k allies are hurt
        rows.append({"name": sp["name"], "id": sp["spell_id"], "cast": tx["instant"] if sp["cast"] == 0 else (f"{sp['cast']:g} s".replace(".", ",") if lang == "fr" else f"{sp['cast']:g} s"),
                     "cost": fmt(sp["cost"]), "heal": fmt(one), "hpm": one / sp["cost"], "hpm_txt": dec(one / sp["cost"]), "hps": fmt(one / t),
                     "multi": (f"×{dec(eff(5)).rstrip('0').rstrip(',.')} : {dec(one * eff(5) / sp['cost'])}" if eff(5) > 1 else ""), "extra": extra})
        # a heal over time cast again on the same ally replaces the running one: chained every t seconds over k allies, each ally keeps only k*t/D of it (D = its duration)
        hot_d = sp["hot"]["ticks"] * sp["hot"]["interval"] if sp.get("hot") else 0
        rate = lambda k: max(t, sp.get("cd") or 0)          # seconds between two casts of the spell
        kept = lambda k: (direct + ab + hot * min(1.0, k * rate(k) / hot_d)) if hot_d and not jumps and sp["targets"] == 1 else one
        duo.append({"name": sp["name"], "id": sp["spell_id"], "a": kept(1) * eff(1) / t, "b": kept(5) * eff(5) / t, "ma": kept(1) * eff(1) / sp["cost"], "mb": kept(5) * eff(5) / sp["cost"],
                    "n": (len(jumps) if jumps else sp["targets"]), "cd": sp.get("cd") or 0})
    rows.sort(key=lambda r: -r["hpm"])
    if bis:          # computed at the healing power of Wowhead's BiS set for the spec
        tx = dict(tx, p=tx["p_bis"].format(power=power, n=bis["n_items"], short=(tx["p_short"] if bis["n_items"] < 17 else "")), src=bis["source"])
    # 1 hurt ally against 5 hurt allies: the same spells, the area ones landing on every hurt ally they can reach (Chain Heal: 3 jumps, each half the one before)
    duo.sort(key=lambda r: -r["b"])
    top = max(max(r["a"], r["b"]) for r in duo) or 1
    chain = [r for r in duo if not r["cd"]] or duo          # the headline: spells that can be cast over and over (a cooldown spell is one cast now and then)
    ba, bb = max(chain, key=lambda r: r["a"]), max(chain, key=lambda r: r["b"])
    ma, mb = max(duo, key=lambda r: r["ma"]), max(duo, key=lambda r: r["mb"])
    d = {"h2": tx["duo_h2"], "p": tx["duo_p"] + ("" if any(r["b"] > r["a"] * 1.01 for r in duo) else " " + tx["duo_none"]), "unit": tx["duo_unit"], "ca": tx["duo_a"], "cb": tx["duo_b"], "c_name": tx["c_spell"], "c_n": tx["duo_n"],
         "kpis": [{"label": tx["duo_a"], "value": fmt(ba["a"]), "sub": tx["duo_sub"].format(name=ba["name"], mname=ma["name"], m=dec(ma["ma"]))},
                  {"label": tx["duo_b"], "value": fmt(bb["b"]), "sub": tx["duo_sub"].format(name=bb["name"], mname=mb["name"], m=dec(mb["mb"]))}],
         "rows": [{"name": r["name"], "href": f"https://www.wowhead.com/forever/spell={r['id']}", "a": fmt(r["a"]), "b": fmt(r["b"]), "wa": round(100 * r["a"] / top, 1), "wb": round(100 * r["b"] / top, 1),
                   "n": r["n"], "up": r["b"] > r["a"] * 1.01, "note": (tx["duo_cd"].format(cd=(f"{r['cd']:g}".replace(".", ",") if lang == "fr" else f"{r['cd']:g}")) if r["cd"] else "")} for r in duo],
         "foot": tx["duo_foot"]}
    return {"rows": rows, "special": ", ".join(data["special"]), "tx": tx, "power": power, "duo": d}


TANK_DUO = {
    "fr": {"h2": "Sur 1 ennemi ou sur 5 ennemis", "a": "1 ennemi", "b": "5 ennemis", "unit": "menace/s", "c_name": "Technique", "rows_h": "Dégâts par seconde de chaque technique",
           "bars_h": "Menace sur chacun des 5 ennemis", "main": "Ennemi principal", "other": "Ennemi {n}",
           "sub_a": "{dt} dégâts subis par seconde", "sub_b": "{main} sur l'ennemi principal, {low} sur le moins menacé",
           "p": "Le même personnage que le classement (équipement, talents, consommables), une fois contre le boss seul, une fois contre 5 ennemis. Les 5 ennemis se partagent les dégâts du boss : 5 fois plus de coups, chacun 5 fois plus faible, la même pression au total. Ce partage est une hypothèse, pas une mesure ; il compte, car tout ce qui se déclenche sur une esquive ou un blocage revient 5 fois plus souvent. {aoe} Les techniques à une cible restent sur l'ennemi principal ; la menace due à la rage gagnée sans frapper est partagée entre les 5 ennemis.",
           "foot": "Simulation de {fight} s, {it} combats. Ne sont pas simulés : le ralentissement des ennemis par Coup de tonnerre, la baisse de puissance d'attaque des cris et rugissements, la provocation et le changement de cible.",
           "aoe": {"warrior_protection": "À 5 ennemis, la rotation ajoute Coup de tonnerre à chaque recharge (4 ennemis, 103 + 7 % de la puissance d'attaque), Enchaînement à la place de Frappe héroïque (2 ennemis) et Cri démoralisant (sur tous).",
                   "paladin_protection": "À 5 ennemis, la rotation ajoute Consécration à chaque recharge : 8 impulsions sur tous les ennemis, plus fortes sur les 4 premiers.",
                   "druid_bear": "À 5 ennemis, Balayage (3 ennemis, menace ×1,75) passe avant Lacération et Rugissement démoralisant (sur tous) est maintenu."}},
    "en": {"h2": "On 1 enemy or on 5 enemies", "a": "1 enemy", "b": "5 enemies", "unit": "threat/s", "c_name": "Ability", "rows_h": "Damage per second of each ability",
           "bars_h": "Threat on each of the 5 enemies", "main": "Main enemy", "other": "Enemy {n}",
           "sub_a": "{dt} damage taken per second", "sub_b": "{main} on the main enemy, {low} on the least threatened one",
           "p": "The same character as the ranking (gear, talents, consumables), once against the boss alone, once against 5 enemies. The 5 enemies share the boss's damage: 5 times as many swings, each 5 times weaker, the same pressure in total. That split is an assumption, not a measurement; it matters, since everything that triggers on a dodge or a block comes 5 times as often. {aoe} Single-target abilities stay on the main enemy; threat from rage gained without hitting is shared by the 5 enemies.",
           "foot": "{fight} s simulation, {it} fights. Not simulated: Thunder Clap's slow on the enemies, the attack power cut of shouts and roars, taunting and switching targets.",
           "aoe": {"warrior_protection": "On 5 enemies the rotation adds Thunder Clap on every cooldown (4 enemies, 103 + 7% of attack power), Cleave instead of Heroic Strike (2 enemies) and Demoralizing Shout (on all).",
                   "paladin_protection": "On 5 enemies the rotation adds Consecration on every cooldown: 8 pulses on every enemy, stronger on the first 4.",
                   "druid_bear": "On 5 enemies Swipe (3 enemies, threat x1.75) comes before Lacerate and Demoralizing Roar (on all) is kept up."}},
}


def _tank_duo(lang, r, fight=180, iters=6000):
    """1 enemy against 5 for a tank (sim60 ranking.mjs: row.aoe, the same character with targets = 5)."""
    a = r.get("aoe")
    if not a or r.get("role") != "tank":
        return None
    t = TANK_DUO[lang]
    n = lambda v: f"{v:,.0f}".replace(",", " " if lang == "fr" else ",")
    per = a["tpsPerTarget"]
    top_b = max(per) or 1
    sp_a = {x[0]: x[1] for x in r.get("spells") or []}
    sp_b = {x[0]: x[1] for x in a["spells"]}
    names = sorted(set(sp_a) | set(sp_b), key=lambda k: -max(sp_a.get(k, 0), sp_b.get(k, 0)))
    names = [k for k in names if max(sp_a.get(k, 0), sp_b.get(k, 0)) >= 1 and not k.startswith("Smokey")]
    top = max([max(sp_a.get(k, 0), sp_b.get(k, 0)) for k in names] or [1]) or 1
    return {"id": "gs-duo-tank", "h2": t["h2"], "unit": t["unit"], "ca": t["a"], "cb": t["b"], "c_name": t["c_name"], "rows_h": t["rows_h"],
            "p": t["p"].format(aoe=t["aoe"].get(r["spec_id"], "")),
            "kpis": [{"label": t["a"], "value": n(r["tps"]), "sub": t["sub_a"].format(dt=n(r["dtps"]))},
                     {"label": t["b"], "value": n(a["tps"]), "sub": t["sub_b"].format(main=n(per[0]), low=n(a["tpsMin"]))}],
            "bars": {"h": t["bars_h"], "rows": [{"label": t["main"] if i == 0 else t["other"].format(n=i + 1), "value": n(v), "w": round(100 * v / top_b, 1), "main": i == 0} for i, v in enumerate(per)]},
            "rows": [{"name": k, "a": n(sp_a.get(k, 0)) if k in sp_a else "—", "b": n(sp_b.get(k, 0)) if k in sp_b else "—", "wa": round(100 * sp_a.get(k, 0) / top, 1), "wb": round(100 * sp_b.get(k, 0) / top, 1),
                      "up": sp_b.get(k, 0) > sp_a.get(k, 0) * 1.01} for k in names],
            "foot": t["foot"].format(fight=fight, it=n(iters))}


# Chain Heal rank 3 (client spell 10623, read by WoWSims Forever spells_auto_gen.go): 3 targets, each jump heals half the one before
HEAL_CHAIN = {10623: [1, 0.5, 0.25]}


_PROF_KEYS = [(("mining", "minage"), "mining"), (("blacksmith", "forge"), "blacksmithing"), (("engineer", "ingénierie"), "engineering"), (("cooking", "cuisine"), "cooking"),
              (("fishing", "pêche"), "fishing"), (("skinning", "dépeçage"), "skinning"), (("leatherworking", "travail du cuir"), "leatherworking"), (("herbalism", "herboristerie"), "herbalism"),
              (("alchemy", "alchimie"), "alchemy"), (("tailoring", "couture"), "tailoring"), (("enchanting", "enchantement"), "enchanting"), (("first aid", "premiers soins"), "first-aid")]
EXTRA_LEVELS = {"hall-of-thanes": "13-18", "ruins-of-lordaeron": "15-20"}      # dungeon levels announced by Blizzard, absent from the client data
_PROF_STATIC = {"mining": ({"fr": "Minage", "en": "Mining"}, "trade_mining"), "fishing": ({"fr": "Pêche", "en": "Fishing"}, "trade_fishing"),
                "skinning": ({"fr": "Dépeçage", "en": "Skinning"}, "inv_misc_pelt_wolf_01"), "herbalism": ({"fr": "Herboristerie", "en": "Herbalism"}, "trade_herbalism")}
_PROF_CACHE = {}
_ZONE_CACHE = {}


def prof_chips(text, lang):
    """The professions named in a guide's suggested-professions line, with their icon and, when the site has a build for them, the link to it."""
    if not _PROF_CACHE:
        for f in (PROJECT / "data" / "wow_professions").glob("*.json"):
            j = json.loads(f.read_text(encoding="utf-8"))
            _PROF_CACHE[j["id"]] = {"name": j["name"], "icon": j["icon"], "path": f"wow-forever/professions/{j['id']}/"}
        for k, (nm, ic) in _PROF_STATIC.items():
            _PROF_CACHE[k] = {"name": nm, "icon": f"https://wow.zamimg.com/images/wow/icons/large/{ic}.jpg", "path": None}
    low = text.lower()
    chips = []
    for words, pid in _PROF_KEYS:
        if any(w in low for w in words) and pid in _PROF_CACHE:
            p = _PROF_CACHE[pid]
            chips.append({"name": p["name"][lang], "icon": p["icon"], "path": p["path"]})
    return chips


def _prof_info(pid):
    prof_chips("", "fr")                                       # fills the cache
    return _PROF_CACHE.get(pid)


def zone_path(zone):
    """Site page of the dungeon or raid an item drops in (None when the site has no page for the zone)."""
    if not _ZONE_CACHE:
        for d in json.loads((PROJECT / "data" / "wow_dungeons" / "dungeons.json").read_text(encoding="utf-8"))["dungeons"]:
            _ZONE_CACHE[d["name"]["en"]] = f"wow-forever/dungeons/{d['id']}/"
        for d in json.loads((PROJECT / "data" / "wow_raids" / "raids.json").read_text(encoding="utf-8"))["raids"]:
            _ZONE_CACHE[d["name"]["en"]] = f"wow-forever/raids/{d['id']}/"
    return _ZONE_CACHE.get(zone)


def _item_source(lang, it):
    """Where an item comes from: the dungeon / raid page and the boss, or the profession (page) and the skill needed for a crafted item."""
    if it.get("from") == "craft":
        p = _prof_info(it.get("zone"))
        if p:
            return {"zone": p["name"][lang], "zone_path": p["path"], "boss": (f"niveau {it['skill']}" if lang == "fr" else f"skill {it['skill']}")}
    return {"zone": it.get("zone") or "", "zone_path": zone_path(it.get("zone") or ""), "boss": it.get("src") or ""}


def _gear_items(lang, d, labels, order):
    """Rows of a spec's gear table: slot, item, where it drops (linked to the dungeon / raid page) and the best enchantment of the slot."""
    ench = d.get("enchants") or {}
    items = []
    for it in sorted(d["items"], key=lambda it: order.get(it["slot"], 99)):
        e = ench.get(it["slot"])
        kit = d.get("kit")
        kit_here = kit if kit and it["slot"] in kit["slots"] else None
        items.append({"slot_label": labels.get(it["slot"], it["slot"]), "name": it.get("name") or "?", "q": it.get("q"), "id": it.get("id"),
                      **_item_source(lang, it),
                      "ench": ({"name": e["name"][lang], "href": f"https://www.wowhead.com/forever/{'item' if e.get('kind') == 'scope' else 'spell'}={e['id']}", "eff": wow_rank_texts.setup_effect(lang, e["stats"])} if e else None),
                      "kit": ({"name": kit_here["name"][lang], "href": f"https://www.wowhead.com/forever/item={kit_here['id']}", "eff": wow_rank_texts.setup_effect(lang, kit_here["stats"])} if kit_here else None)})
    return items


def _guide_level60(lang, cls_id, spec_id, rows, cls=None):
    """Level-60 sections of a specialization guide: rotation (simulator vs Icy Veins), gear and stat weights from the ranking's simulation."""
    key = f"{cls_id}/{spec_id}"
    gx = wow_guide_rotation.G60[lang]
    out = {"alts": [(r["spec_name"] if len(rows) > 1 else None, _alt_view(lang, wow_rank_texts.TX[lang], r, cls)) for r in rows if r.get("detail") and (r["detail"].get("alt")) and cls], "cons": [], "cons_heal": None, "rot": None, "gear": [], "weights": [], "has_weights": False, "tank_rows": any(r["role"] == "tank" for r in rows), "heal_table": None}
    sim_rows = [r for r in rows if r.get("detail")]
    if sim_rows:
        out["rot"] = {"sim": [{"label": r["spec_name"] if len(sim_rows) > 1 else None, "steps": wow_rank_texts.ROTATION[r["spec_id"]][lang]} for r in sim_rows],
                      "iv": wow_guide_rotation.IV[key][lang], "verdict": wow_guide_rotation.VERDICT[key][lang], "heal": None, "heal_note": None}
    elif key in wow_guide_rotation.HEALER_MAIN:
        out["rot"] = {"sim": [{"label": None, "steps": wow_guide_rotation.HEALER_MAIN[key][lang]}], "iv": wow_guide_rotation.IV[key][lang], "verdict": wow_guide_rotation.VERDICT[key][lang], "heal": True, "heal_note": wow_guide_rotation.HEALER_NOTE[lang]}
        _hb = _HEAL_BIS().get(key)          # the healing power of Wowhead's BiS set for the spec (wowsims_rank/healer_bis.py), else the old flat 350
        out["heal_table"] = _healing_table(lang, cls_id, power=_hb["healing_power"] if _hb else 350, bis=_hb)
        out["cons_heal"] = wow_guide_rotation.HEALER_CONS[lang]
    order = {k: n for n, k in enumerate(wow_rank_texts.SLOT_ORDER)}
    labels = wow_rank_texts.SLOTS[lang]
    for r in sim_rows:
        d = r["detail"]
        items = _gear_items(lang, d, labels, order)
        out["gear"].append({"label": r["spec_name"] if len(sim_rows) > 1 else None, "items": items, "ench_any": any(i["ench"] or i["kit"] for i in items)})
        cs = d.get("consumables") or {}
        sl = cs.get("slots") or {}
        nm = lambda c: (wow_rank_texts.SETUP_FR.get(c["id"]) or c["name"]) if lang == "fr" else c["name"]
        top3 = lambda lst: [{"name": nm(c), "sid": c.get("sid"), "gain": (f"{c['gain']:.1f}".replace(".", ",") if lang == "fr" else f"{c['gain']:.1f}"), "pct": (f"{c['pct']:.1f}".replace(".", ",") if lang == "fr" else f"{c['pct']:.1f}"), "chosen": c["chosen"]} for c in sorted(lst, key=lambda c: -c["gain"]) if c["gain"] > 0.05][:3]
        cats = [(gx["cons_scroll"], top3(sl.get("scroll", []))), (gx["cons_elixir"], top3(sl.get("elixir", []))),
                (gx["cons_other"], top3(list(sl.get("food", [])) + list(sl.get("oil", [])) + list(cs.get("extras", []))))]
        cats = [(t, rows_c) for t, rows_c in cats if rows_c]
        if cats:
            out["cons"].append({"label": r["spec_name"] if len(sim_rows) > 1 else None, "cats": cats})
        # stats of the simulated build: values per point, character sheet totals and caps (wow_stat_bench.py, 2026-12-12; the sim60 weights used before came from another build)
        w = wow_stat_bench.view(lang, r["spec_id"], gx["stats"], (gx["w_main_ap"], gx["w_main_sp"]), gx["w_unit_pt"], gx["w_unit_rating"])
        if w:
            out["weights"].append({"label": r["spec_name"] if len(sim_rows) > 1 else None, **w})
    out["has_weights"] = bool(out["weights"])
    return out


def _news_date(iso, lang):
    y, m, d = int(iso[:4]), int(iso[5:7]), int(iso[8:10])
    return f"{d} {_MONTHS['fr'][m - 1]} {y}" if lang == "fr" else f"{_MONTHS['en'][m - 1]} {d}, {y}"


def class_banner(class_id):
    """Site path of the class illustration banner (logo/wow_class_art, see wow_class_art_build.py); the generic
    "WoW: Forever" banner (all nine classes) when the subject is no single class; None if neither file exists."""
    for name in ([class_id] if class_id else []) + ["forever"]:
        if (PROJECT / "logo" / "wow_class_art" / f"{name}.jpg").exists():
            return f"assets/img/wow-class/{name}.jpg"
    return None


def tile_banner(class_id):
    """Image of a news tile: the class banner, else the text-free generic one (the tile writes its own title)."""
    if class_id and (PROJECT / "logo" / "wow_class_art" / f"{class_id}.jpg").exists():
        return f"assets/img/wow-class/{class_id}.jpg"
    return "assets/img/wow-class/forever-plain.jpg" if (PROJECT / "logo" / "wow_class_art" / "forever-plain.jpg").exists() else class_banner(None)


def build_wow_featured(news_items, wt_classes, lang, n=12):
    """Cards of the home page's "featured" block (2026-10-04, user request: news with an image, at the top).
    Our own published articles come first, then the newest headlines. Images are always the site's own assets
    (spec / class icons, the WoW: Forever logo, item icons from the game CDN already used site-wide), never a
    picture taken from the source article."""
    cards = []
    by_name = {}
    for c in wt_classes or []:
        for nm in (c["name"]["en"], c["name"]["fr"]):
            by_name[nm.lower()] = c
    for a in sorted(wow_articles.published(), key=lambda a: a["date"], reverse=True):
        cls = next((c for c in wt_classes or [] if c["id"] == a.get("class")), None)
        cards.append({"title": a[lang]["title"], "href": f"wow-forever/actualites/{a['slug']}/", "external": False, "banner": tile_banner(a.get("class")),
                      "date_label": _news_date(a["date"], lang), "tag": a["tag"], "tag_label": wow_news.TAGS[a["tag"]][0 if lang == "fr" else 1],
                      "image": a["image"], "color": (cls or {}).get("color"), "source_label": "BrokenMeta.gg", "kind": a["kind"],
                      "format_label": wow_articles.FORMAT_LABEL[a.get("format", "article")][0 if lang == "fr" else 1]})
    # Only our own pages (user, 2026-10-04: a tile sending the reader to Wowhead is a lost visitor). Headlines
    # without a page of ours stay in the full news list.
    return cards[:n]


GAME_NEWS_TX = {
    "tft": {
        "fr": {"title": "Actualités TFT : patchs, méta et set 19", "desc": "Les dernières actualités de Teamfight Tactics : notes de patch, changements d'équilibrage, méta et compos, mises à jour en continu.",
               "kicker": "TEAMFIGHT TACTICS", "h1": "Actualités TFT"},
        "en": {"title": "TFT News: patches, meta and Set 19", "desc": "The latest Teamfight Tactics news: patch notes, balance changes, meta and comps, kept up to date.",
               "kicker": "TEAMFIGHT TACTICS", "h1": "TFT News"},
    },
    "lol": {
        "fr": {"title": "Actualités League of Legends : patchs et méta", "desc": "Les dernières actualités de League of Legends : notes de patch, changements d'équilibrage, méta et classé, mises à jour en continu.",
               "kicker": "LEAGUE OF LEGENDS", "h1": "Actualités League of Legends"},
        "en": {"title": "League of Legends News: patches and meta", "desc": "The latest League of Legends news: patch notes, balance changes, meta and ranked, kept up to date.",
               "kicker": "LEAGUE OF LEGENDS", "h1": "League of Legends News"},
    },
    "common": {
        "fr": {"all": "Tout", "filter_label": "Filtrer par type",
               "intro": "Les titres importants du jeu au même endroit : notes de patch, équilibrage, méta et guides, rassemblés depuis la presse spécialisée et les sources officielles. Chaque ligne renvoie à l'article original.",
               "note": "Liste mise à jour à chaque mise en ligne du site ; l'historique est conservé. BrokenMeta.gg n'est pas affilié à Riot Games ni aux médias cités : seuls le titre, la date et le lien vers la source sont repris."},
        "en": {"all": "All", "filter_label": "Filter by type",
               "intro": "The game's key headlines in one place: patch notes, balance, meta and guides, gathered from the specialised press and official sources. Each line links to the original article.",
               "note": "The list is refreshed with every site update and the history is kept. BrokenMeta.gg is not affiliated with Riot Games or the outlets cited: only the title, date and a link to the source are shown."},
    },
}


NEWS_TX = {
    "fr": {"title": "Actualités WoW: Forever : bêta, classes, patchs", "desc": "Les dernières actualités de WoW: Forever : changements de la bêta, équilibrage des classes, posts de Blizzard et guides, mises à jour en continu.",
           "kicker": "WORLD OF WARCRAFT: FOREVER", "h1": "Actualités WoW: Forever", "all": "Tout", "filter_label": "Filtrer par type",
           "intro": "Toutes les nouvelles de WoW: Forever au même endroit : changements de chaque build de la bêta, équilibrage des classes, messages des développeurs et guides. Nous rassemblons les titres de Wowhead, MMO-Champion et des posts Blizzard, et chaque ligne renvoie à l'article original. Les titres restent en anglais, comme à la source.",
           "note": "Liste à jour à chaque mise en ligne du site ; l'historique est conservé. BrokenMeta.gg n'est pas affilié à Wowhead, MMO-Champion ni à Blizzard : seuls le titre, la date et le lien vers la source sont repris."},
    "en": {"title": "WoW: Forever News: beta, classes, patches", "desc": "The latest WoW: Forever news: beta build changes, class tuning, Blizzard posts and guides, kept up to date.",
           "kicker": "WORLD OF WARCRAFT: FOREVER", "h1": "WoW: Forever News", "all": "All", "filter_label": "Filter by type",
           "intro": "Every WoW: Forever headline in one place: changes in each beta build, class tuning, developer posts and guides. We gather the headlines of Wowhead, MMO-Champion and Blizzard's own posts, and each line links to the original article.",
           "note": "The list is refreshed with every site update and the history is kept. BrokenMeta.gg is not affiliated with Wowhead, MMO-Champion or Blizzard: only the title, date and a link to the source are shown."},
}
DIST = ROOT / "dist"
# Persistent, git-tracked (unlike data/output/*.json, which is gitignored and
# gets fully overwritten by every refresh) -- see build_hors_meta_comps() for
# why this exists: a comp that doesn't clear MIN_PLAY_COUNT in one refresh's
# sample isn't necessarily a dead comp, just an unlucky sample, and shouldn't
# silently 404 an already-published/indexed URL.
COMP_ARCHIVE_PATH = PROJECT / "data" / "comp_archive.json"
SET_MUTATOR = "TFTSet19"
# Single source of truth for the human-facing set name used in SEO-critical
# spots (titles, on-page kickers, intro copy): "TFT" is what players actually
# type into Google (confirmed via Google Trends: "tft" outweighs "comp tft"
# ~15:1 in France), so this is deliberately the abbreviation, not "Teamfight
# Tactics Set 18". Same string in FR and EN -- real players use it unchanged
# in both languages. Bump this (and SET_MUTATOR) together when Set 19 ships.
SET_LABEL = "TFT Set 19"
# Where each dungeon's entrance is (WoW Classic locations, shown as such on the page: Forever is a
# Classic-based branch; the two Forever-only dungeons are left out rather than guessed).
DUNGEON_LOCATION = {
    "ragefire-chasm": {"en": "Orgrimmar", "fr": "Orgrimmar"},
    "deadmines": {"en": "Westfall, under Moonbrook", "fr": "Marche de l'Ouest, sous Ruisselune"},
    "wailing-caverns": {"en": "the Barrens", "fr": "les Tarides"},
    "shadowfang-keep": {"en": "Silverpine Forest", "fr": "forêt des Pins-Argentés"},
    "blackfathom-deeps": {"en": "Ashenvale, on the coast", "fr": "Orneval, sur la côte"},
    "stockade": {"en": "Stormwind City", "fr": "Cité de Stormwind"},
    "gnomeregan": {"en": "Dun Morogh", "fr": "Dun Morogh"},
    "scarlet-monastery": {"en": "Tirisfal Glades", "fr": "clairières de Tirisfal"},
    "razorfen-kraul": {"en": "the southern Barrens", "fr": "sud des Tarides"},
    "razorfen-downs": {"en": "the southern Barrens", "fr": "sud des Tarides"},
    "uldaman": {"en": "the Badlands", "fr": "Terres ingrates"},
    "zulfarrak": {"en": "Tanaris", "fr": "Tanaris"},
    "maraudon": {"en": "Desolace", "fr": "Désolace"},
    "sunken-temple": {"en": "the Swamp of Sorrows", "fr": "marais des Chagrins"},
    "blackrock-depths": {"en": "Blackrock Mountain", "fr": "mont Rochenoire"},
    "dire-maul": {"en": "Feralas", "fr": "Féralas"},
    "stratholme": {"en": "the Eastern Plaguelands", "fr": "Maleterres de l'Est"},
    "scholomance": {"en": "Caer Darrow, Western Plaguelands", "fr": "Caer Darrow, Maleterres de l'Ouest"},
    # Forever-only dungeons added 2026-12-04: entrance from the Wowhead Forever dungeon guides (news 384055 / 384056), not a Classic location
    "alcaz-prison": {"en": "Dustwallow Marsh", "fr": "marécage d'Âprefange"},
    "blackmaw-hold": {"en": "Azshara", "fr": "Azshara"},
    # added 2026-12-05 from the Warcraft Wiki dungeon pages (Forever-only, entrance coordinates given there)
    "excavation-site-wetlands": {"en": "the Wetlands, through Whelgar's Excavation Site", "fr": "les Paluns, par le site d'excavation de Whelgar"},
    "city-of-dalaran": {"en": "Dalaran, Alterac Mountains (western sewer grate, Dalaran Sewer Key required)", "fr": "Dalaran, montagnes d'Alterac (grille des égouts à l'ouest, Clé des égouts de Dalaran requise)"},
    "drowned-city": {"en": "Stranglethorn Vale, underwater west of Grom'gol", "fr": "vallée de Strangleronce, sous l'eau à l'ouest de Grom'gol"},
    "kroldok-stronghold": {"en": "the Riverglades, north of Sunnyglade", "fr": "Riverglades, au nord de Sunnyglade"},
}
# entrances read from Wowhead's Forever guides (new dungeons): labelled as such instead of "WoW Classic location"
DUNGEON_LOC_FOREVER = {"alcaz-prison": "Wowhead", "blackmaw-hold": "Wowhead", "excavation-site-wetlands": "Warcraft Wiki", "city-of-dalaran": "Warcraft Wiki", "drowned-city": "Warcraft Wiki", "kroldok-stronghold": "Warcraft Wiki"}      # id -> source of the entrance
DUNGEON_LOC_LABEL = {"Wowhead": {"fr": "guide Wowhead Forever", "en": "Wowhead Forever guide"}, "Warcraft Wiki": {"fr": "page Warcraft Wiki", "en": "Warcraft Wiki page"}}
# dungeons added after the 17 Oct data refresh: their page date is the day they were added
DUNGEON_ADDED = {"alcaz-prison": "2026-12-05", "blackmaw-hold": "2026-12-05", "excavation-site-wetlands": "2026-12-05", "city-of-dalaran": "2026-12-05", "drowned-city": "2026-12-05", "kroldok-stronghold": "2026-12-05"}
# Whose territory the entrance zone is (WoW Classic, flagged as such on the page; to check against the Territory field of the Wowhead Forever
# zone pages at the post-launch collection). Only the zone's side, nothing about the travel time.
DUNGEON_SIDE = {
    "ragefire-chasm": "horde", "deadmines": "alliance", "wailing-caverns": "horde", "shadowfang-keep": "horde", "blackfathom-deeps": "contested",
    "stockade": "alliance", "gnomeregan": "alliance", "scarlet-monastery": "horde", "razorfen-kraul": "horde", "razorfen-downs": "horde",
    "uldaman": "contested", "zulfarrak": "contested", "maraudon": "contested", "sunken-temple": "contested", "blackrock-depths": "contested",
    "dire-maul": "contested", "stratholme": "contested", "scholomance": "contested",
    "alcaz-prison": "contested", "blackmaw-hold": "contested",
    "excavation-site-wetlands": "contested", "city-of-dalaran": "contested", "drowned-city": "contested",      # kroldok-stronghold: Riverglades is not a Classic zone, no side given
}
DUNGEON_SIDE_TX = {
    "fr": {"alliance": " Cette zone est en territoire de l'Alliance dans WoW Classic : un groupe de la Horde doit traverser des terres ennemies pour s'y rendre.",
           "horde": " Cette zone est en territoire de la Horde dans WoW Classic : un groupe de l'Alliance doit traverser des terres ennemies pour s'y rendre.",
           "contested": " Cette zone est contestée dans WoW Classic : les deux factions peuvent s'y rendre."},
    "en": {"alliance": " This zone is Alliance territory in WoW Classic, so a Horde group has to cross enemy land to get there.",
           "horde": " This zone is Horde territory in WoW Classic, so an Alliance group has to cross enemy land to get there.",
           "contested": " This zone is contested in WoW Classic: both factions can reach it."},
}
# Last time the dungeon page content itself changed (the page date is the later of this and the data's own date).
WOW_DUNGEON_CONTENT_DATE = "2026-10-24"
# the short names players search with ("sfk loot table wow forever"), shown in dungeon snippets
DUNGEON_ABBR = {"ragefire-chasm": "RFC", "deadmines": "VC", "wailing-caverns": "WC", "shadowfang-keep": "SFK",
                "blackfathom-deeps": "BFD", "stockade": "Stocks", "gnomeregan": "Gnomer", "scarlet-monastery": "SM",
                "razorfen-kraul": "RFK", "razorfen-downs": "RFD", "uldaman": "Ulda", "zulfarrak": "ZF",
                "maraudon": "Mara", "sunken-temple": "ST", "blackrock-depths": "BRD", "dire-maul": "DM",
                "stratholme": "Strat", "scholomance": "Scholo"}
BASE_URL = "https://brokenmeta.gg/"

# PWA service worker, served from DIST root so its scope covers the whole
# site (FR root + /en/) with one registration. Deliberately two different
# strategies per request type: navigations go network-first (a stats site
# whose whole value is fresh data must never serve yesterday's tier list
# just because it's cached -- the cache here is purely an offline
# fallback), while static assets (css/img/fonts) go stale-while-revalidate
# since those rarely change and don't need to block on the network.
SERVICE_WORKER_JS = """// BrokenMeta.gg service worker -- offline fallback + faster repeat visits.
// Regenerated by site_build/build_site.py; do not edit dist/sw.js by hand.
// v2: only successful (2xx) responses are ever cached -- v1 cached errors and
// error pages too, so a visitor who loaded the site mid-deploy or during an
// outage could be stuck on a broken page.
const CACHE = 'brokenmeta-v2';
const APP_SHELL = ['/', '/assets/css/style.css', '/favicon.svg'];

// Shown when the network is down and the exact page isn't cached. Deliberately
// NOT the home page: relative asset links only resolve at their own URL depth,
// so serving '/' under another URL renders an unstyled, mislinked page.
const OFFLINE_PAGE = '<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>BrokenMeta.gg</title>'
  + '<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#100b26;color:#f0e7d8;font-family:system-ui,sans-serif;text-align:center;padding:24px}'
  + 'h1{font-size:22px;margin:0 0 8px}p{margin:0 0 18px;color:#bdb4cf}a{color:#f0e7d8;background:#d72638;padding:10px 18px;text-decoration:none;font-weight:700}</style></head>'
  + '<body><div><h1>Site momentanément inaccessible</h1><p>Connexion impossible pour le moment. Réessaie dans un instant.<br>Site temporarily unreachable. Please try again shortly.</p>'
  + '<a href="/">BrokenMeta.gg</a></div></body></html>';

function cacheIfOk(req, res) {
  if (res && res.ok && res.type === 'basic') {
    const copy = res.clone(); // clone NOW: once the page reads the body, a later clone() throws
    caches.open(CACHE).then((cache) => cache.put(req, copy)).catch(() => {});
  }
  return res;
}

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(APP_SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return; // leave fonts CDN / analytics alone

  if (req.mode === 'navigate') {
    event.respondWith(
      fetch(req)
        .then((res) => cacheIfOk(req, res))
        .catch(() => caches.match(req).then((cached) => cached || new Response(OFFLINE_PAGE, {
          status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8' },
        })))
    );
    return;
  }

  event.respondWith(
    caches.match(req).then((cached) => {
      const fresh = fetch(req)
        .then((res) => cacheIfOk(req, res))
        .catch(() => cached || Response.error());
      return cached || fresh;
    })
  );
});
"""

# Was 10 (matching the Artifact's export_data.py), same as everywhere real
# TFT trackers set a low floor -- but with the raw match cache now spanning
# 20k+ real ranked games instead of ~4-5k, a 10-game comp can cross that bar
# on pure variance (TFT placement has high game-to-game swing). Raised to
# 100 on 2026-09-06 after checking the actual distribution: ~537 comps
# qualify at 10 vs ~158 at 100, and every comp at 100+ games has a real
# statistical base instead of a lucky handful of games. The Artifact
# (export_data.py) still uses 10 -- deliberately diverged, not kept in sync,
# since it doesn't have this site's real match volume to support a higher bar.
MIN_PLAY_COUNT = 100
MAX_AVG_PLACEMENT = 6.00
MIN_CORE_BOARD_SIZE = 7

TIER_VAR = {"S": "var(--red)", "A": "var(--gold)", "B": "var(--teal)", "C": "var(--gray)", "?": "var(--gray)",
            "HM": "var(--text-faint)"}

# Progressive enhancement only -- every comp is already in the static HTML
# (crawlable, works with JS off); Région/Rang are real separate pages, but
# Type (Reroll/Fast/Slow) and search don't need their own data slice, just
# combined show/hide among rows already rendered on the current page.
# Ported from the Artifact's matchesSearch()/render() filter chain, with
# each row's search haystack precomputed server-side into data-search
# (see build_row_vm's "search_blob") instead of scraping DOM text.
#
# Two different page shapes use this: list_page.html (a single flat #rows
# list, plus the Type chips) and overview.html (the homepage/scope preview,
# grouped into one [data-tier-group] block per tier, no Type chips there).
# Selecting every ".comp-row" on the page (not scoped to #rows) covers
# both; group visibility is handled separately so an emptied-out preview
# group (e.g. "Tier S" has zero matches) disappears header and all, not
# just its rows. The two empty-state messages ("no comp matches this
# filter" vs "...this search") come from window.BM_I18N_EMPTY_* set by
# each template's own <script>, so this one shared file needs no
# per-language copy, and works whether or not BM_I18N_EMPTY_FILTER is
# defined at all (overview.html only ever needs the search one, since it
# has no Type filter to produce a filter-only empty state).
LIST_FILTERS_JS = """
(function () {
  var rows = Array.prototype.slice.call(document.querySelectorAll('.comp-row'));
  if (!rows.length) return;
  var groups = Array.prototype.slice.call(document.querySelectorAll('[data-tier-group]'));
  var bar = document.getElementById('typeFilterBar');
  var searchInput = document.getElementById('compSearch');
  var emptyState = document.getElementById('emptyState');
  var activeType = 'ALL';

  // Homepage only (see macros.html's comp_summary_row): a row past the
  // top-15-per-tier default view ships its unit/item board as a JSON blob
  // instead of real <img> markup -- real icon markup for ~90% of the
  // comps most visitors never scroll to was most of the homepage's DOM
  // weight (SEO/perf audit, 2026-09-16). Built for real the first time
  // this row is actually about to be shown (search match or a rank-filter
  // recombination puts it back in view), then never touched again.
  var STAR_SVG_UNIT = '<svg viewBox="0 0 24 24"><path d="M12 2.5l2.97 6.28 6.93.7-5.13 4.75 1.4 6.87L12 17.9l-6.17 3.2 1.4-6.87-5.13-4.75 6.93-.7z"/></svg>';
  function hydrateRow(row) {
    var el = row.querySelector('.units-row[data-units-lazy]');
    if (!el) return;
    var units;
    try { units = JSON.parse(el.dataset.unitsLazy); } catch (e) { units = null; }
    el.removeAttribute('data-units-lazy');
    if (!units) return;
    var root = window.BM_ROOT || '';
    el.innerHTML = units.map(function (u) {
      var corners = u.is_top ? '<span class="unit-corner tl"></span><span class="unit-corner tr"></span><span class="unit-corner bl"></span><span class="unit-corner br"></span>' : '';
      var stars = u.three_star ? '<span class="star-row">' + STAR_SVG_UNIT + STAR_SVG_UNIT + STAR_SVG_UNIT + '</span>' : '';
      var itemsHtml = (u.shown_items || []).map(function (item) {
        return '<img class="item-icon" src="' + root + 'assets/items/' + item.slug + '.png" alt="' + item.name + '" title="' + item.name + '" loading="lazy">';
      }).join('');
      return '<div class="unit-cell"><div class="unit-icon-wrap">' + corners
        + '<img class="unit-icon champ-link-icon" src="' + root + 'assets/champions/' + u.slug + '.png" alt="' + u.champion + '" loading="lazy" style="border-color:var(--cost-' + (u.cost || 1) + ')" data-champ-slug="' + u.slug + '" data-champ-href="' + root + 'champions/' + u.slug + '/">'
        + stars + '</div><div class="unit-items">' + itemsHtml + '</div></div>';
    }).join('');
  }

  function applyFilters() {
    var q = (searchInput ? searchInput.value.trim().toLowerCase() : '');
    var visible = 0;
    rows.forEach(function (row) {
      var typeOk = activeType === 'ALL' || row.dataset.playstyleCat === activeType;
      var searchOk = !q || (row.dataset.search || '').indexOf(q) !== -1;
      // rankHidden is owned by assets/js/rank-filter.js (homepage only) --
      // it's how the 15-per-tier preview cap AND the rank checkbox filter
      // both hide rows, so a comp-row's real visibility is normally the AND
      // of all three, computed in this one place. EXCEPT while actively
      // searching: a real bug report caught this -- typing an exact comp
      // name (e.g. "greenfather tristana", ranked #80 of 95 in its tier,
      // so outside the top-15 preview) matched searchOk fine but still
      // never appeared, because the preview cap's rankHidden=true silently
      // won the AND. A text search is an explicit "find this specific
      // comp" intent, so it should surface any real match regardless of
      // the preview cap -- bypass rankHidden entirely whenever there's a
      // query, instead of only defeating it for the (rare) case of a
      // comp disqualified by an actively-selected rank bracket.
      var rankOk = q ? true : row.dataset.rankHidden !== 'true';
      var show = typeOk && searchOk && rankOk;
      if (show) hydrateRow(row);
      row.style.display = show ? '' : 'none';
      if (show) visible++;
    });
    groups.forEach(function (group) {
      var groupVisible = group.querySelectorAll('.comp-row').length
        && Array.prototype.some.call(group.querySelectorAll('.comp-row'), function (r) { return r.style.display !== 'none'; });
      group.style.display = groupVisible ? '' : 'none';
    });
    if (emptyState) {
      emptyState.hidden = visible !== 0;
      if (visible === 0) {
        emptyState.textContent = q
          ? (window.BM_I18N_EMPTY_SEARCH || '').replace('__Q__', searchInput.value.trim())
          : (window.BM_I18N_EMPTY_FILTER || '');
      }
    }
  }

  if (bar) {
    bar.addEventListener('click', function (e) {
      var btn = e.target.closest('[data-filter-type]');
      if (!btn) return;
      [].forEach.call(bar.querySelectorAll('[data-filter-type]'), function (b) { b.dataset.active = String(b === btn); });
      activeType = btn.dataset.filterType;
      applyFilters();
    });
  }
  if (searchInput) searchInput.addEventListener('input', applyFilters);
  window.BM_applyListFilters = applyFilters;
})();
"""

# Search (+ optional class filter chips) over a League glossary icon grid
# (champions or items) -- deliberately its own small script rather than
# reusing list-filters.js: that one is hardcoded to .comp-row's own
# dataset shape (data-playstyle-cat/data-search) and TFT's tier-group
# preview cap, neither of which apply here. Scoped by container id so it
# can never touch the TFT glossary's own .glossary-icon-grid pages
# (shared CSS class, deliberately not shared behavior).
LOL_GLOSSARY_FILTER_JS = """
(function () {
  var grid = document.getElementById('lolGlossaryGrid');
  if (!grid) return;
  var items = Array.prototype.slice.call(grid.querySelectorAll('.glossary-icon-item'));
  var searchInput = document.getElementById('lolGlossarySearch');
  var filterBar = document.getElementById('lolClassFilterBar');
  var emptyState = document.getElementById('lolGlossaryEmpty');
  var activeClass = 'ALL';

  function apply() {
    var q = (searchInput ? searchInput.value.trim().toLowerCase() : '');
    var visible = 0;
    items.forEach(function (el) {
      var classOk = activeClass === 'ALL' || (el.dataset.classes || '').indexOf(activeClass) !== -1;
      var searchOk = !q || (el.dataset.search || '').indexOf(q) !== -1;
      var show = classOk && searchOk;
      el.style.display = show ? '' : 'none';
      if (show) visible++;
    });
    if (emptyState) emptyState.hidden = visible !== 0;
  }
  if (filterBar) {
    filterBar.addEventListener('click', function (e) {
      var btn = e.target.closest('[data-filter-class]');
      if (!btn) return;
      [].forEach.call(filterBar.querySelectorAll('[data-filter-class]'), function (b) { b.dataset.active = String(b === btn); });
      activeClass = btn.dataset.filterClass;
      apply();
    });
  }
  if (searchInput) searchInput.addEventListener('input', apply);
})();
"""

# Homepage-only: lets a visitor check any combination of rank brackets
# (not just click one at a time like the region/rank chips) and see the
# tier list recombine live -- see build_site.py's rank_filter_data comment
# (the math this ports from src/tft_tracker/tierlist.py) and macros.html's
# rank_filter_dropdown(). Composes with list-filters.js via the shared
# `rankHidden` dataset flag + window.BM_applyListFilters(), never touches
# board art/icons/planner code (those stay whatever the combined "all
# ranks" data already baked into the card -- only tier + the three pills
# change).
RANK_FILTER_JS = """
(function () {
  var dropdown = document.getElementById('rankFilterDropdown');
  if (!dropdown) return;
  var summaryEl = document.getElementById('rankFilterSummary');
  var applyBtn = document.getElementById('rankFilterApply');
  var checks = Array.prototype.slice.call(dropdown.querySelectorAll('.rank-option-check'));
  var rows = Array.prototype.slice.call(document.querySelectorAll('.comp-row[data-key]'));
  if (!rows.length) return;
  var groups = {};
  Array.prototype.slice.call(document.querySelectorAll('[data-tier-group]')).forEach(function (g) {
    groups[g.dataset.tierGroup] = g.querySelector('.tier-rows');
  });
  var seeFullLinks = Array.prototype.slice.call(document.querySelectorAll('.see-full-tier-link'));
  var summaryChip = dropdown.querySelector('summary');
  var I18N = window.BM_RANK_FILTER_I18N || {};

  // Snapshot the server-rendered ("all ranks", full real dataset) truth --
  // restored verbatim whenever every bracket ends up checked again, so
  // re-checking everything never leaves the page showing the smaller
  // live-collected per-bracket sample instead of the site's real numbers.
  var original = {};
  rows.forEach(function (row) {
    var pills = row.querySelectorAll('.p-value');
    original[row.dataset.key] = {
      tier: row.dataset.tier,
      rankHidden: row.dataset.previewHidden === 'true',
      placementText: pills[0] ? pills[0].textContent : '',
      top4Text: pills[1] ? pills[1].textContent : '',
      contestText: pills[2] ? pills[2].textContent : '',
      contestLevel: pills[2] ? pills[2].getAttribute('data-level') : '',
    };
    row.dataset.rankHidden = original[row.dataset.key].rankHidden ? 'true' : 'false';
  });
  if (window.BM_applyListFilters) window.BM_applyListFilters();

  var data = null;
  fetch((window.BM_ROOT || '') + 'assets/data/rank-filter.json').then(function (r) { return r.json(); }).then(function (d) { data = d; }).catch(function () {});

  function updateSummary(selected) {
    if (!summaryEl) return;
    if (selected.length === checks.length) { summaryEl.textContent = I18N.allLabel || ''; return; }
    if (selected.length === 1) {
      var opt = dropdown.querySelector('.rank-option-check[value="' + selected[0] + '"]');
      var nameEl = opt && opt.closest('.rank-option').querySelector('.rank-option-name');
      summaryEl.textContent = nameEl ? nameEl.textContent : selected[0];
      return;
    }
    summaryEl.textContent = (I18N.nSelectedTpl || '__N__').replace('__N__', String(selected.length));
  }

  function reappend(tierOf) {
    ['S', 'A', 'B', 'C'].forEach(function (tierName) {
      var rowsEl = groups[tierName];
      if (!rowsEl) return;
      rows.filter(function (row) { return tierOf(row) === tierName; })
          .forEach(function (row) { rowsEl.appendChild(row); });
    });
  }

  function resetToDefault() {
    rows.forEach(function (row) {
      var o = original[row.dataset.key];
      if (!o) return;
      row.dataset.tier = o.tier;
      row.dataset.rankHidden = o.rankHidden ? 'true' : 'false';
      var badge = row.querySelector('.tier-badge');
      if (badge) badge.textContent = o.tier;
      var pills = row.querySelectorAll('.p-value');
      if (pills[0]) pills[0].textContent = o.placementText;
      if (pills[1]) pills[1].textContent = o.top4Text;
      if (pills[2]) { pills[2].textContent = o.contestText; pills[2].setAttribute('data-level', o.contestLevel || 'Low'); }
    });
    reappend(function (row) { return original[row.dataset.key] ? original[row.dataset.key].tier : null; });
    seeFullLinks.forEach(function (a) { a.style.display = ''; });
    if (summaryChip) summaryChip.dataset.active = 'false';
    updateSummary(checks.map(function (c) { return c.value; }));
    if (window.BM_applyListFilters) window.BM_applyListFilters();
  }

  function recompute(selectedKeys) {
    if (!data) return;
    var selectedSet = {};
    selectedKeys.forEach(function (k) { selectedSet[k] = true; });

    // Sum play_count, weight-average the three rates -- correct because
    // each bracket is a disjoint slice of the same real matches (a match
    // is played at exactly one rank), same reasoning as tierlist.py
    // computing everything from one flat match list.
    var combined = {};
    Object.keys(data.comps).forEach(function (key) {
      var perBracket = data.comps[key];
      var playCount = 0, placementSum = 0, top4Sum = 0, winSum = 0;
      selectedKeys.forEach(function (b) {
        var v = perBracket[b];
        if (!v) return;
        playCount += v[0];
        placementSum += v[1] * v[0];
        top4Sum += v[2] * v[0];
        winSum += v[3] * v[0];
      });
      if (playCount > 0) {
        combined[key] = { playCount: playCount, avgPlacement: placementSum / playCount, top4Rate: top4Sum / playCount, winRate: winSum / playCount };
      }
    });

    // Same "does it get a real page" gate as build_site.py's
    // filter_quality() (board-size/all-5-cost are structural and already
    // guaranteed -- every key here already has a real /compo/ page).
    var quality = Object.keys(combined).filter(function (key) {
      var c = combined[key];
      return c.playCount >= data.min_play_count && c.avgPlacement <= data.max_avg_placement;
    });
    // Same S/A/B/C assignment as tierlist.py's build_tier_list(): rank by
    // (-top4Rate, avgPlacement) among comps with enough sample, bucket by
    // cumulative fraction.
    var ranked = quality.filter(function (key) { return combined[key].playCount >= data.min_sample_for_tier; });
    ranked.sort(function (a, b) {
      var ca = combined[a], cb = combined[b];
      return cb.top4Rate - ca.top4Rate || ca.avgPlacement - cb.avgPlacement;
    });
    var tierOf = {};
    var n = ranked.length, cursor = 0;
    data.tier_buckets.forEach(function (bucket) {
      var tierName = bucket[0], end = tierName === 'C' ? n : Math.min(n, Math.round(n * bucket[1]));
      for (var i = cursor; i < Math.max(end, cursor); i++) tierOf[ranked[i]] = tierName;
      cursor = Math.max(end, cursor);
    });

    // Contestation pill: same play-rate-percentile idea as tierlist.py,
    // over this filtered scope's own ranked comps (the broader pre-
    // quality-filter pool Python uses isn't shipped to the client) --
    // a reasonable approximation for a display-only pill, not the tier.
    var totalParticipants = 0;
    data.brackets.forEach(function (b) { if (selectedSet[b.key]) totalParticipants += b.total_participants; });
    var playRates = ranked.map(function (key) { return totalParticipants ? combined[key].playCount / totalParticipants : 0; }).sort(function (a, b) { return a - b; });
    function percentileOf(rate) {
      if (!playRates.length) return 0;
      var idx = 0;
      while (idx < playRates.length && playRates[idx] <= rate) idx++;
      return (idx / playRates.length) * 100;
    }
    function levelOf(p) { return p >= 66 ? 'High' : (p >= 33 ? 'Medium' : 'Low'); }

    rows.forEach(function (row) {
      var key = row.dataset.key, tier = tierOf[key];
      if (!tier) { row.dataset.rankHidden = 'true'; return; }
      row.dataset.rankHidden = 'false';
      row.dataset.tier = tier;
      var badge = row.querySelector('.tier-badge');
      if (badge) badge.textContent = tier;
      var c = combined[key];
      var pills = row.querySelectorAll('.p-value');
      if (pills[0]) pills[0].textContent = c.avgPlacement.toFixed(2);
      if (pills[1]) pills[1].textContent = Math.round(c.top4Rate * 100) + '%';
      if (pills[2]) {
        var p = percentileOf(totalParticipants ? c.playCount / totalParticipants : 0);
        pills[2].textContent = String(Math.round(p));
        pills[2].setAttribute('data-level', levelOf(p));
      }
    });
    reappend(function (row) { return tierOf[row.dataset.key] || null; });
    // Within each now-settled group, order by the recombined placement --
    // reappending in this sorted order both re-sorts and re-parents.
    ['S', 'A', 'B', 'C'].forEach(function (tierName) {
      var rowsEl = groups[tierName];
      if (!rowsEl) return;
      rows.filter(function (row) { return tierOf[row.dataset.key] === tierName; })
          .sort(function (a, b) { return combined[a.dataset.key].avgPlacement - combined[b.dataset.key].avgPlacement; })
          .forEach(function (row) { rowsEl.appendChild(row); });
    });
    seeFullLinks.forEach(function (a) { a.style.display = 'none'; });
    if (summaryChip) summaryChip.dataset.active = 'true';
    updateSummary(selectedKeys);
    if (window.BM_applyListFilters) window.BM_applyListFilters();
  }

  if (applyBtn) {
    applyBtn.addEventListener('click', function () {
      var selected = checks.filter(function (c) { return c.checked; }).map(function (c) { return c.value; });
      if (!selected.length) { if (summaryEl) summaryEl.textContent = I18N.noneLabel || ''; return; }
      if (selected.length === checks.length) resetToDefault();
      else recompute(selected);
      if (window.gtag) gtag('event', 'rank_filter_apply', {rank_count: selected.length, ranks: selected.join(',')});
      dropdown.removeAttribute('open');
    });
  }
})();
"""
# /contres/ page: search any comp, see who counters it and what it counters,
# site-wide -- the same "Counters" section every comp page already has
# (matchups_by_comp in main(), unrelated to this file-scope block), just
# searchable instead of scoped to one comp. Ships as one static JSON
# (matchup-finder.json, see main()) plus the already-shipped comp-index.json
# (MetaScope's worker autocomplete data, reused as-is here for the search
# box) instead of a page per comp -- hundreds of comps, most matchup
# pairs shared, so one client-side lookup beats hundreds of near-duplicate
# static pages. Renders using the exact same .fiche-matchup-row/-list
# classes as a comp page's own Counters section, so the two look identical.
COUNTER_FINDER_JS = """
(function () {
  var searchInput = document.getElementById('counterSearch');
  if (!searchInput) return;
  var resultsEl = document.getElementById('counterSearchResults');
  var outputEl = document.getElementById('counterOutput');
  var emptyEl = document.getElementById('counterEmpty');
  var selectedNameEl = document.getElementById('counterSelectedName');
  var forListEl = document.getElementById('counterForList');
  var againstListEl = document.getElementById('counterAgainstList');
  var root = window.BM_ROOT || '';
  var compIndex = null, matchupData = null;

  Promise.all([
    fetch(root + 'assets/data/comp-index.json').then(function (r) { return r.json(); }),
    fetch(root + 'assets/data/matchup-finder.json').then(function (r) { return r.json(); }),
  ]).then(function (res) {
    compIndex = res[0];
    matchupData = res[1];
  }).catch(function () {});

  function renderResults(query) {
    resultsEl.innerHTML = '';
    if (!query || !compIndex || !matchupData) { resultsEl.hidden = true; return; }
    var q = query.toLowerCase();
    var matches = [];
    for (var key in compIndex) {
      if (!matchupData[key]) continue; // only comps with real matchup data are searchable
      if (compIndex[key].display_label.toLowerCase().indexOf(q) !== -1) {
        matches.push(key);
        if (matches.length >= 8) break;
      }
    }
    if (!matches.length) { resultsEl.hidden = true; return; }
    matches.forEach(function (key) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'counter-result-item';
      btn.textContent = compIndex[key].display_label;
      btn.addEventListener('click', function () { selectComp(key); });
      resultsEl.appendChild(btn);
    });
    resultsEl.hidden = false;
  }

  function matchupRow(m) {
    var side = m.aheadPct >= 50 ? 'ahead' : 'behind';
    var row = document.createElement('div');
    row.className = 'fiche-matchup-row';
    row.dataset.side = side;
    var nameHtml = m.oppSlug
      ? '<a href="' + root + 'compo/' + m.oppSlug + '/" style="color:inherit">' + m.oppLabel + '</a>'
      : m.oppLabel;
    row.innerHTML =
      '<span class="m-name">' + nameHtml + '</span>' +
      '<span class="m-encounters nums">' + m.encounters + '</span>' +
      '<span class="matchup-bar-wrap"><span class="matchup-bar" style="width:' + m.aheadPct + '%"></span></span>' +
      '<span class="m-pct nums">' + m.aheadPct + '%</span>';
    return row;
  }

  function selectComp(key) {
    searchInput.value = compIndex[key].display_label;
    resultsEl.hidden = true;
    resultsEl.innerHTML = '';
    var rows = matchupData[key] || [];
    var against = rows.filter(function (m) { return m.aheadPct < 50; })
                       .sort(function (a, b) { return a.aheadPct - b.aheadPct; });
    var forUs = rows.filter(function (m) { return m.aheadPct >= 50; })
                     .sort(function (a, b) { return b.aheadPct - a.aheadPct; });
    againstListEl.innerHTML = '';
    forListEl.innerHTML = '';
    against.forEach(function (m) { againstListEl.appendChild(matchupRow(m)); });
    forUs.forEach(function (m) { forListEl.appendChild(matchupRow(m)); });
    if (selectedNameEl) selectedNameEl.textContent = compIndex[key].display_label;
    outputEl.hidden = false;
    emptyEl.hidden = true;
    if (window.gtag) gtag('event', 'counter_finder_search', {comp_key: key});
  }

  searchInput.addEventListener('input', function () {
    outputEl.hidden = true;
    renderResults(searchInput.value.trim());
  });
  document.addEventListener('click', function (e) {
    if (!e.target.closest('.counter-search-wrap')) resultsEl.hidden = true;
  });
})();
"""
# Header search (base.html's .site-search-wrap, every page site-wide) --
# one flat index (site-search.json / site-search_fr.json, see main())
# covering every champion, item, and published comp, searched client-side
# the same way list-filters.js does a comp-row's data-search: plain
# substring match, no server round-trip. Loaded lazily (only once the
# panel is actually opened) since it's fetched on every single page load
# otherwise -- most visits never touch it.
SITE_SEARCH_JS = """
(function () {
  var toggle = document.getElementById('siteSearchToggle');
  var panel = document.getElementById('siteSearchPanel');
  var input = document.getElementById('siteSearchInput');
  var resultsEl = document.getElementById('siteSearchResults');
  if (!toggle || !panel || !input || !resultsEl) return;
  var root = window.BM_ROOT || '';
  var lang = document.documentElement.lang === 'fr' ? 'fr' : 'en';
  var TYPE_LABELS = {
    fr: {champion: 'Champion', item: 'Objet', comp: 'Compo'},
    en: {champion: 'Champion', item: 'Item', comp: 'Comp'},
  }[lang];
  var EMPTY_TEXT = lang === 'fr' ? 'Aucun r\\u00e9sultat.' : 'No results.';
  var index = null, indexPromise = null;

  function loadIndex() {
    if (indexPromise) return indexPromise;
    var file = lang === 'fr' ? 'site-search_fr.json' : 'site-search.json';
    indexPromise = fetch(root + 'assets/data/' + file).then(function (r) { return r.json(); })
      .then(function (d) { index = d; return d; });
    return indexPromise;
  }

  function iconSrc(entry) {
    if (entry.type === 'champion') return root + 'assets/champions/' + entry.slug + '.png';
    if (entry.type === 'item') return root + 'assets/items/' + entry.slug + '.png';
    return null;
  }

  function renderResults(q) {
    if (!q || !index) { resultsEl.innerHTML = ''; return; }
    var needle = q.toLowerCase();
    var matches = index.filter(function (e) { return e.name.toLowerCase().indexOf(needle) !== -1; }).slice(0, 12);
    resultsEl.innerHTML = '';
    if (!matches.length) {
      var empty = document.createElement('div');
      empty.className = 'site-search-empty';
      empty.textContent = EMPTY_TEXT;
      resultsEl.appendChild(empty);
      return;
    }
    matches.forEach(function (entry) {
      var a = document.createElement('a');
      a.className = 'site-search-result-item';
      a.href = root + entry.href;
      var icon = iconSrc(entry);
      a.innerHTML =
        (icon ? '<img class="site-search-result-icon" src="' + icon + '" alt="" loading="lazy">'
              : '<span class="site-search-result-icon"></span>') +
        '<span class="site-search-result-type">' + TYPE_LABELS[entry.type] + '</span>' +
        '<span class="site-search-result-name">' + entry.name + '</span>';
      resultsEl.appendChild(a);
    });
  }

  function openPanel() {
    panel.hidden = false;
    toggle.setAttribute('aria-expanded', 'true');
    loadIndex().then(function () { renderResults(input.value.trim()); });
    setTimeout(function () { input.focus(); }, 0);
  }
  function closePanel() {
    panel.hidden = true;
    toggle.setAttribute('aria-expanded', 'false');
    input.value = '';
    resultsEl.innerHTML = '';
  }

  toggle.addEventListener('click', function (e) {
    e.stopPropagation();
    if (panel.hidden) openPanel(); else closePanel();
  });
  input.addEventListener('input', function () { renderResults(input.value.trim()); });
  document.addEventListener('click', function (e) {
    if (!panel.hidden && !e.target.closest('.site-search-wrap')) closePanel();
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && !panel.hidden) closePanel();
  });
})();
"""
STAR_SVG = '<svg viewBox="0 0 24 24"><path d="M12 2.5l2.97 6.28 6.93.7-5.13 4.75 1.4 6.87L12 17.9l-6.17 3.2 1.4-6.87-5.13-4.75 6.93-.7z"/></svg>'
COPY_SVG = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            'stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"></rect>'
            '<path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>')

# Progressive enhancement, same pattern as TYPE_FILTER_JS -- every comp's
# planner_code is already baked into the button's data-code attribute at
# build time (no client-side lookup table needed, unlike the Artifact).
COPY_COMP_JS = """
(function () {
  var CHECK_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg>';
  async function copyToClipboard(text) {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return;
    }
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    document.execCommand('copy');
    document.body.removeChild(ta);
  }
  document.querySelectorAll('.copy-comp-btn').forEach(function (btn) {
    var originalHTML = btn.innerHTML;
    var originalTitle = btn.title;
    btn.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      copyToClipboard(btn.dataset.code).then(function () {
        btn.dataset.copied = 'true';
        btn.innerHTML = CHECK_SVG;
        btn.title = btn.dataset.copiedTitle;
        if (window.gtag) gtag('event', 'copy_comp_code');
      }, function () {
        btn.title = btn.dataset.failedTitle;
      });
      setTimeout(function () {
        btn.dataset.copied = 'false';
        btn.innerHTML = originalHTML;
        btn.title = originalTitle;
      }, 2200);
    });
  });
})();
"""

# Client-side-only "saved comps" -- no account system on this site, so
# favorites live in the visitor's own browser (localStorage) and nowhere
# else. Wires every server-rendered .fav-btn (comp rows + fiche header,
# see macros.html's favorite_button()) for add/remove + persisted state,
# and, when the current page is /favoris/ (detected by the #favoritesList
# container macros.html doesn't emit anywhere else), renders the saved
# list itself since that page carries no server-side data of its own.
FAVORITES_JS = """
(function () {
  var KEY = 'bm_favorites';
  var RECENT_KEY = 'bm_recently_viewed';
  var RECENT_MAX = 12;
  var STAR_SVG = '<svg viewBox="0 0 24 24"><path d="M12 2.5l2.97 6.28 6.93.7-5.13 4.75 1.4 6.87L12 17.9l-6.17 3.2 1.4-6.87-5.13-4.75 6.93-.7z"/></svg>';

  function load() {
    try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch (e) { return []; }
  }
  function save(list) {
    try { localStorage.setItem(KEY, JSON.stringify(list)); } catch (e) {}
  }
  function loadRecent() {
    try { return JSON.parse(localStorage.getItem(RECENT_KEY)) || []; } catch (e) { return []; }
  }
  function saveRecent(list) {
    try { localStorage.setItem(RECENT_KEY, JSON.stringify(list)); } catch (e) {}
  }
  function isSaved(list, key) {
    return list.some(function (f) { return f.key === key; });
  }
  function toggle(btn) {
    var list = load();
    var key = btn.dataset.favKey;
    var idx = list.findIndex(function (f) { return f.key === key; });
    if (idx === -1) {
      list.push({
        key: key, slug: btn.dataset.favSlug, label: btn.dataset.favLabel,
        tier: btn.dataset.favTier, carrySlug: btn.dataset.favCarrySlug || null,
      });
      if (window.gtag) gtag('event', 'favorite_add');
    } else {
      list.splice(idx, 1);
    }
    save(list);
    return idx === -1; // now saved
  }
  function applyState(btn, saved) {
    btn.setAttribute('aria-pressed', saved ? 'true' : 'false');
    var addTitle = btn.dataset.addTitle, removeTitle = btn.dataset.removeTitle;
    if (addTitle && removeTitle) btn.title = saved ? removeTitle : addTitle;
  }

  // Re-reads localStorage and re-applies every button's pressed state --
  // not just run once at load, because a plain "read once at script start"
  // goes stale the moment a visitor un-favorites a comp on /favoris/ then
  // hits the browser's Back button: bfcache restores the tier-list page's
  // DOM exactly as it was (including that comp's stale aria-pressed=true)
  // WITHOUT re-running this script, so the star never got a chance to
  // notice the localStorage change made on the other page.
  function syncButtonStates() {
    var favorites = load();
    document.querySelectorAll('.fav-btn[data-fav-key]').forEach(function (btn) {
      applyState(btn, isSaved(favorites, btn.dataset.favKey));
    });
  }
  syncButtonStates();
  // fires on the normal first load too (persisted: false, a harmless
  // no-op re-sync) and, critically, on a bfcache restore (persisted: true).
  window.addEventListener('pageshow', function (e) { if (e.persisted) syncButtonStates(); });

  // Passive "Vus récemment" tracking: every real /compo/<slug>/ visit
  // records itself (see comp.html's window.BM_CURRENT_COMP), no ★ click
  // needed. De-duped by moving an already-seen comp back to the front
  // instead of listing it twice; capped so the list stays a quick
  // "what was I just looking at", not an unbounded history dump.
  if (window.BM_CURRENT_COMP && window.BM_CURRENT_COMP.key) {
    var recent = loadRecent().filter(function (f) { return f.key !== window.BM_CURRENT_COMP.key; });
    recent.unshift(window.BM_CURRENT_COMP);
    saveRecent(recent.slice(0, RECENT_MAX));
  }

  document.querySelectorAll('.fav-btn[data-fav-key]').forEach(function (btn) {
    btn.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      var nowSaved = toggle(btn);
      applyState(btn, nowSaved);
      // A remove click on the favorites page itself should drop that row
      // immediately rather than wait for a reload.
      if (!nowSaved) {
        var row = btn.closest('.fav-row');
        if (row) { row.remove(); maybeShowEmptyState(); }
      }
    });
  });

  var list = document.getElementById('favoritesList');
  if (!list) return;

  var root = window.BM_ROOT || '';
  var emptyText = list.dataset.emptyText || '';
  var addTitle = list.dataset.addTitle || '';
  var removeTitle = list.dataset.removeTitle || '';

  function maybeShowEmptyState() {
    if (!list.querySelector('.fav-row')) {
      list.innerHTML = '<p class="favorites-empty">' + emptyText + '</p>';
    }
  }

  function renderRow(f) {
    var a = document.createElement('a');
    a.className = 'comp-row fav-row';
    a.setAttribute('data-tier', f.tier || '');
    a.href = root + 'compo/' + f.slug + '/';
    var carryImg = f.carrySlug
      ? '<img class="carry-portrait" src="' + root + 'assets/champions/' + f.carrySlug + '.png" alt="" loading="lazy">'
      : '';
    a.innerHTML =
      '<span class="corner tl"></span><span class="corner tr"></span><span class="corner bl"></span><span class="corner br"></span>' +
      '<div class="tier-badge">' + (f.tier || '') + '</div>' +
      '<div class="row-body"><div class="row-top"><div class="row-name-block">' + carryImg +
      '<div class="row-name">' + f.label + '</div></div></div></div>' +
      '<button type="button" class="fav-btn" data-fav-key="' + f.key + '" data-add-title="' + addTitle + '" ' +
      'data-remove-title="' + removeTitle + '" title="' + removeTitle + '" aria-label="' + removeTitle + '" aria-pressed="true">' + STAR_SVG + '</button>';
    var removeBtn = a.querySelector('.fav-btn');
    removeBtn.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      toggle(removeBtn);
      a.remove();
      maybeShowEmptyState();
    });
    list.appendChild(a);
  }

  var favorites = load();
  if (!favorites.length) {
    maybeShowEmptyState();
  } else {
    favorites.forEach(renderRow);
  }

  // "Vus récemment" -- same page, separate container, separate storage key.
  // Each row gets its own ★ (reusing toggle()/applyState() as-is) so a
  // comp you just glanced at can be favorited straight from here too,
  // without hunting it back down on a list page.
  var recentList = document.getElementById('recentlyViewedList');
  var clearBtn = document.getElementById('recentlyViewedClear');
  if (!recentList) return;

  var recentEmptyText = recentList.dataset.emptyText || '';

  function maybeShowRecentEmptyState() {
    if (!recentList.querySelector('.recent-row')) {
      recentList.innerHTML = '<p class="favorites-empty">' + recentEmptyText + '</p>';
      if (clearBtn) clearBtn.hidden = true;
    }
  }

  function renderRecentRow(f) {
    var a = document.createElement('a');
    a.className = 'comp-row recent-row';
    a.setAttribute('data-tier', f.tier || '');
    a.href = root + 'compo/' + f.slug + '/';
    var carryImg = f.carrySlug
      ? '<img class="carry-portrait" src="' + root + 'assets/champions/' + f.carrySlug + '.png" alt="" loading="lazy">'
      : '';
    var isFav = isSaved(load(), f.key);
    a.innerHTML =
      '<span class="corner tl"></span><span class="corner tr"></span><span class="corner bl"></span><span class="corner br"></span>' +
      '<div class="tier-badge">' + (f.tier || '') + '</div>' +
      '<div class="row-body"><div class="row-top"><div class="row-name-block">' + carryImg +
      '<div class="row-name">' + f.label + '</div></div></div></div>' +
      '<button type="button" class="fav-btn" data-fav-key="' + f.key + '" data-fav-slug="' + f.slug + '" data-fav-label="' + f.label +
      '" data-fav-tier="' + (f.tier || '') + '" data-fav-carry-slug="' + (f.carrySlug || '') + '" data-add-title="' + addTitle +
      '" data-remove-title="' + removeTitle + '" title="' + (isFav ? removeTitle : addTitle) + '" aria-pressed="' + (isFav ? 'true' : 'false') + '">' + STAR_SVG + '</button>';
    var favBtn = a.querySelector('.fav-btn');
    favBtn.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      applyState(favBtn, toggle(favBtn));
    });
    recentList.appendChild(a);
  }

  var recent = loadRecent();
  if (!recent.length) {
    maybeShowRecentEmptyState();
  } else {
    if (clearBtn) clearBtn.hidden = false;
    recent.forEach(renderRecentRow);
  }
  if (clearBtn) {
    clearBtn.addEventListener('click', function () {
      saveRecent([]);
      recentList.innerHTML = '';
      maybeShowRecentEmptyState();
    });
  }

  // League profiles favorited/recently searched -- separate localStorage
  // keys from the comp favorites above (see LEAGUE_JS), only ever rendered
  // here on /favoris/ (this script loads on every page, but these two
  // containers only exist on that one).
  var lolFavList = document.getElementById('leagueFavoritesList');
  var lolRecentList = document.getElementById('leagueRecentList');
  if (!lolFavList && !lolRecentList) return;

  function loadLol(key) {
    try { return JSON.parse(localStorage.getItem(key)) || []; } catch (e) { return []; }
  }
  function saveLol(key, list) {
    try { localStorage.setItem(key, JSON.stringify(list)); } catch (e) {}
  }
  function lolProfileHref(f) {
    return root + 'league/?riotId=' + encodeURIComponent(f.riotId) + '&region=' + encodeURIComponent(f.region);
  }
  function renderLolRow(container, f, isFav) {
    var a = document.createElement('a');
    a.className = 'comp-row fav-row';
    a.href = lolProfileHref(f);
    var parts = f.riotId.split('#');
    a.innerHTML =
      '<div class="duo-partner-row" style="padding:14px 16px;align-items:center">'
      + '<div class="duo-partner-info"><div class="duo-partner-name">' + parts[0] + (parts[1] ? ' <span class="tag">#' + parts[1] + '</span>' : '') + '</div>'
      + '<div class="duo-partner-meta">' + f.region + '</div></div>'
      + '<button type="button" class="fav-btn inline" data-fav-key="' + f.key + '" aria-pressed="true">' + STAR_SVG + '</button></div>';
    var btn = a.querySelector('.fav-btn');
    btn.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      var key = isFav ? LOL_FAV_KEY : LOL_RECENT_KEY;
      saveLol(key, loadLol(key).filter(function (x) { return x.key !== f.key; }));
      a.remove();
      maybeShowLolEmptyState();
    });
    (isFav ? lolFavList : lolRecentList).appendChild(a);
  }
  function maybeShowLolEmptyState() {
    if (lolFavList && !lolFavList.querySelector('.fav-row')) {
      lolFavList.innerHTML = '<p class="favorites-empty">' + (lolFavList.dataset.emptyText || '') + '</p>';
    }
    if (lolRecentList && !lolRecentList.querySelector('.fav-row')) {
      lolRecentList.innerHTML = '<p class="favorites-empty">' + (lolRecentList.dataset.emptyText || '') + '</p>';
      if (lolRecentClear) lolRecentClear.hidden = true;
    }
  }
  var LOL_FAV_KEY = 'bm_lol_favorites';
  var LOL_RECENT_KEY = 'bm_lol_recent';
  var lolRecentClear = document.getElementById('leagueRecentClear');
  var lolFavorites = loadLol(LOL_FAV_KEY);
  var lolRecent = loadLol(LOL_RECENT_KEY);
  if (lolFavList) lolFavorites.forEach(function (f) { renderLolRow(lolFavList, f, true); });
  if (lolRecentList) lolRecent.forEach(function (f) { renderLolRow(lolRecentList, f, false); });
  maybeShowLolEmptyState();
  if (lolRecentClear) {
    lolRecentClear.hidden = !lolRecent.length;
    lolRecentClear.addEventListener('click', function () {
      saveLol(LOL_RECENT_KEY, []);
      lolRecentList.innerHTML = '';
      maybeShowLolEmptyState();
    });
  }
})();
"""

# /discord/ page: subscribe/unsubscribe a visitor's own Discord webhook
# with discord-notify-worker (see that directory) -- both actions hit the
# same endpoint shape, just /subscribe vs /unsubscribe, picked by which
# button was clicked (the form has two submit buttons, not one).
DISCORD_NOTIFY_JS = """
(function () {
  var API = window.BM_DISCORD_API;
  var I = window.BM_I18N_DISCORD || {};
  var form = document.getElementById('discordForm');
  var input = document.getElementById('discordWebhookUrl');
  var statusEl = document.getElementById('discordStatus');
  if (!form || !API) return;

  function setStatus(text, isError) {
    if (!text) { statusEl.hidden = true; statusEl.textContent = ''; return; }
    statusEl.hidden = false;
    statusEl.textContent = text;
    statusEl.dataset.error = isError ? 'true' : 'false';
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var action = (e.submitter && e.submitter.dataset.action) || 'subscribe';
    var webhookUrl = input.value.trim();
    var games = [];
    form.querySelectorAll('input[name="game"]').forEach(function (c) { if (c.checked) games.push(c.value); });
    if (action === 'subscribe' && !games.length) { setStatus(I.errorNoGame, true); return; }
    var buttons = form.querySelectorAll('button');
    buttons.forEach(function (b) { b.disabled = true; });
    setStatus('', false);

    fetch(API + '/' + action, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(action === 'subscribe' ? { webhookUrl: webhookUrl, games: games } : { webhookUrl: webhookUrl }),
    })
      .then(function (res) { return res.json().then(function (data) { return { ok: res.ok, data: data }; }); })
      .then(function (r) {
        if (r.ok) {
          setStatus(action === 'subscribe' ? I.successSubscribed : I.successUnsubscribed, false);
          if (window.gtag) gtag('event', 'discord_' + action);
          form.reset();
        } else {
          setStatus((r.data && r.data.error) || I.errorGeneric, true);
        }
      })
      .catch(function () { setStatus(I.errorGeneric, true); })
      .finally(function () { buttons.forEach(function (b) { b.disabled = false; }); });
  });
})();
"""

# Progressive enhancement, ported from the Artifact's wireChampionIcons():
# any ".champ-link-icon" (unit portraits, item-combo headers, board-variant
# icons, ...) shows a real stat tooltip on hover and jumps to that
# champion's page on click. Unlike the Artifact (one big embedded data
# object), stats are fetched once from assets/data/champions.json -- see
# main()'s champion_tooltip_data write-out -- and the click target is
# baked into each icon's own data-champ-href at build time, so this file
# needs no per-page templating. FR/EN labels are embedded directly here
# (not routed through the Jinja `t()` system) since this one static file
# is shared, unchanged, across every language's pages.
#
# Event DELEGATION on `document` (not per-icon listeners) on purpose: every
# other page's icons exist at load time, but MetaScope (see metascope.js)
# renders its whole profile/analysis view from a live API response AFTER
# this script has already run -- delegation means those icons get the same
# hover/click behavior for free, no re-init call needed from that script.
CHAMP_ICON_JS = """
(function () {
  var LABELS = {
    fr: {playrate: 'Popularité', avgplacement: 'Placement moyen', avgstar: 'Étoile moyenne',
         items: function (s) { return 'Objets fréquents : ' + s; }},
    en: {playrate: 'Play rate', avgplacement: 'Avg placement', avgstar: 'Avg star',
         items: function (s) { return 'Common items: ' + s; }}
  };
  var L = LABELS[document.documentElement.lang === 'en' ? 'en' : 'fr'];
  var tooltip = document.getElementById('tooltip');
  var champData = null;
  var champFile = document.documentElement.lang === 'fr' ? 'champions_fr.json' : 'champions.json';
  fetch((window.BM_ROOT || '') + 'assets/data/' + champFile).then(function (r) { return r.json(); }).then(function (d) { champData = d; }).catch(function () {});

  function showTooltip(icon, e) {
    if (!champData || !tooltip) return;
    var d = champData[icon.dataset.champSlug];
    if (!d) return;
    var traitsHtml = (d.traits || []).map(function (t) {
      return '<span class="tt-trait-chip"><img src="' + (window.BM_ROOT || '') + 'assets/traits/' + t.slug + '.png" alt="">' + t.name + '</span>';
    }).join('');
    tooltip.innerHTML = '<div class="tt-name">' + d.name + '</div>'
      + (traitsHtml ? '<div class="tt-traits">' + traitsHtml + '</div>' : '')
      + '<div class="tt-row"><span>' + L.playrate + '</span><b class="nums">' + d.pick_rate_pct + '</b></div>'
      + '<div class="tt-row"><span>' + L.avgplacement + '</span><b class="nums">' + d.avg_placement.toFixed(2) + '</b></div>'
      + '<div class="tt-row"><span>' + L.avgstar + '</span><b class="nums">' + d.avg_star_level.toFixed(1) + '\\u2605</b></div>'
      + (d.top_items && d.top_items.length ? '<div class="tt-items">' + L.items(d.top_items.join(', ')) + '</div>' : '');
    tooltip.dataset.visible = 'true';
    moveTooltip(e);
  }
  function moveTooltip(e) {
    if (!tooltip) return;
    var pad = 14, x = e.clientX + pad, y = e.clientY + pad;
    if (x + 190 > window.innerWidth) x = e.clientX - 190 - pad;
    if (y + 130 > window.innerHeight) y = e.clientY - 130 - pad;
    tooltip.style.left = x + 'px';
    tooltip.style.top = y + 'px';
  }
  function hideTooltip() { if (tooltip) tooltip.dataset.visible = 'false'; }

  document.addEventListener('mouseover', function (e) {
    var icon = e.target.closest('.champ-link-icon');
    if (icon) showTooltip(icon, e);
  });
  document.addEventListener('mousemove', function (e) {
    if (e.target.closest('.champ-link-icon')) moveTooltip(e);
  });
  document.addEventListener('mouseout', function (e) {
    if (e.target.closest('.champ-link-icon')) hideTooltip();
  });
  document.addEventListener('click', function (e) {
    var icon = e.target.closest('.champ-link-icon');
    if (!icon) return;
    e.preventDefault();
    e.stopPropagation();
    var href = icon.dataset.champHref;
    if (href) location.href = href;
  });
})();
"""

# Same tooltip mechanism as CHAMP_ICON_JS above (shared #tooltip div, one
# lazy-fetched static JSON), for the Glossary's item icon grid: hovering an
# item shows its real crafting components (the ".item-icon"/".item-icon-sm"
# used everywhere else on the site already have a native `title` tooltip for
# this, deliberately not reused here so this one richer version -- icons,
# not just names -- doesn't fight the plain-text one on the exact same class).
GLOSSARY_ITEM_JS = """
(function () {
  var tooltip = document.getElementById('tooltip');
  var itemData = null;
  var itemFile = document.documentElement.lang === 'fr' ? 'glossary-items_fr.json' : 'glossary-items.json';
  fetch((window.BM_ROOT || '') + 'assets/data/' + itemFile).then(function (r) { return r.json(); }).then(function (d) { itemData = d; }).catch(function () {});

  function showTooltip(icon, e) {
    if (!itemData || !tooltip) return;
    var d = itemData[icon.dataset.itemSlug];
    if (!d) return;
    var compHtml = (d.composition || []).map(function (c) {
      return '<span class="tt-trait-chip"><img src="' + (window.BM_ROOT || '') + 'assets/items/' + c.slug + '.png" alt="">' + c.name + '</span>';
    }).join('');
    tooltip.innerHTML = '<div class="tt-name">' + d.name + '</div>'
      + (compHtml ? '<div class="tt-traits">' + compHtml + '</div>' : '');
    tooltip.dataset.visible = 'true';
    moveTooltip(e);
  }
  function moveTooltip(e) {
    if (!tooltip) return;
    var pad = 14, x = e.clientX + pad, y = e.clientY + pad;
    if (x + 190 > window.innerWidth) x = e.clientX - 190 - pad;
    if (y + 130 > window.innerHeight) y = e.clientY - 130 - pad;
    tooltip.style.left = x + 'px';
    tooltip.style.top = y + 'px';
  }
  function hideTooltip() { if (tooltip) tooltip.dataset.visible = 'false'; }

  document.addEventListener('mouseover', function (e) {
    var icon = e.target.closest('.item-tt-icon');
    if (icon) showTooltip(icon, e);
  });
  document.addEventListener('mousemove', function (e) {
    if (e.target.closest('.item-tt-icon')) moveTooltip(e);
  });
  document.addEventListener('mouseout', function (e) {
    if (e.target.closest('.item-tt-icon')) hideTooltip();
  });
})();
"""

# Gameplan tabs on a comp fiche (see build_comp_vm's "gameplan" field, itself
# precomputed offline by compute_gameplans.py) -- delegated on document like
# CHAMP_ICON_JS above, one static block per page, no re-init needed. Panels
# default to only the first one visible (server-rendered, see comp.html) so
# there's a sane no-JS fallback: the tabs just don't switch, first step
# still reads fine on its own.
GAMEPLAN_TABS_JS = """
(function () {
  document.addEventListener('click', function (e) {
    var btn = e.target.closest('.gameplan-tab-btn');
    if (!btn) return;
    var block = btn.closest('.gameplan-block');
    if (!block) return;
    var idx = btn.dataset.gameplanTab;
    block.querySelectorAll('.gameplan-tab-btn').forEach(function (b) {
      var active = b.dataset.gameplanTab === idx;
      b.dataset.active = String(active);
      b.setAttribute('aria-selected', String(active));
    });
    block.querySelectorAll('.gameplan-tab-panel').forEach(function (p) {
      p.hidden = p.dataset.gameplanPanel !== idx;
    });
  });
})();
"""

# The one page on the whole site that renders itself: a Riot ID typed by any
# visitor can't be pre-built at deploy time, so this fetches from
# metascope-worker (see metascope-worker/, a separate Cloudflare Worker --
# the only live backend BrokenMeta.gg has) and builds the same markup/CSS
# classes the static player.html/game_analysis.html templates already use,
# by hand, in JS. Two "screens" (profile, then one game's analysis) toggled
# in place, with the URL kept in sync via history.pushState so a result is
# still linkable/shareable and survives a refresh or the back button.
METASCOPE_JS = """
(function () {
  var API = window.BM_METASCOPE_API;
  var ROOT = window.BM_ROOT || '';
  var I = window.BM_I18N_MS || {};
  var form = document.getElementById('metascopeForm');
  var riotIdInput = document.getElementById('metascopeRiotId');
  var regionSelect = document.getElementById('metascopeRegion');
  var statusEl = document.getElementById('metascopeStatus');
  var results = document.getElementById('metascopeResults');
  if (!form || !API) return;

  var currentProfile = null; // cached so "back" from an analysis doesn't refetch

  function el(tag, className, html) {
    var e = document.createElement(tag);
    if (className) e.className = className;
    if (html !== undefined) e.innerHTML = html;
    return e;
  }
  function champIcon(slug, alt, cls, style) {
    if (!slug) return '';
    return '<img class="champ-link-icon' + (cls ? ' ' + cls : '') + '" src="' + ROOT + 'assets/champions/' + slug + '.png" alt="' + alt + '" loading="lazy"'
      + (style ? ' style="' + style + '"' : '') + ' data-champ-slug="' + slug + '" data-champ-href="' + ROOT + 'champions/' + slug + '/">';
  }
  function pill(label, value) {
    return '<div class="pill"><div class="p-label">' + label + '</div><div class="p-value nums">' + value + '</div></div>';
  }
  function esc(s) { var d = document.createElement('div'); d.textContent = s == null ? '' : String(s); return d.innerHTML; }
  function initials(riotId) { var name = (riotId || '').split('#')[0].trim(); return (name.slice(0, 2) || '?').toUpperCase(); }

  function setStatus(text, isError) {
    if (!text) { statusEl.hidden = true; statusEl.textContent = ''; return; }
    statusEl.hidden = false;
    statusEl.textContent = text;
    statusEl.dataset.error = isError ? 'true' : 'false';
  }

  function setUrl(params) {
    var qs = new URLSearchParams(params).toString();
    var url = location.pathname + (qs ? '?' + qs : '');
    history.pushState(params, '', url);
  }

  async function fetchJson(url) {
    var res = await fetch(url);
    var data = await res.json().catch(function () { return {}; });
    if (!res.ok) throw new Error(data.error || ('HTTP ' + res.status));
    return data;
  }

  function renderProfile(data) {
    currentProfile = data;
    var total = (data.wins || 0) + (data.losses || 0);
    var wr = total ? Math.round((data.wins / total) * 100) + '%' : null;

    var header = el('div', 'player-header',
      '<div class="player-avatar">' + esc(initials(data.riotId)) + '</div>'
      + '<div><div class="player-name-row"><span class="player-name">' + esc(data.riotId) + '</span>'
      + (data.tier ? '<span class="lb-tier-tag" data-tier="' + data.tier + '">' + data.tier + '</span>' : '')
      + (data.hotStreak ? '<span class="lb-hot" title="' + esc(I.hotStreakTitle) + '">\\ud83d\\udd25</span>' : '')
      + '</div><div class="player-meta">' + esc(data.region) + '</div></div>'
      + '<div class="player-stats pill-row">'
      + pill('LP', data.leaguePoints != null ? data.leaguePoints : '—')
      + pill(I.recordLabel, total ? (data.wins + 'W / ' + data.losses + 'L') : '—')
      + pill(I.winrateLabel, wr || I.winrateUnavailable)
      + '</div>');

    var statsBox = el('div', 'metascope-box',
      '<div class="metascope-box-title">' + esc(I.statsTitle) + '</div>'
      + '<div class="metascope-stat-row"><span>LP</span><b class="nums">' + (data.leaguePoints != null ? data.leaguePoints : '—') + '</b></div>'
      + (data.avgPlacement != null ? '<div class="metascope-stat-row"><span>' + esc(I.placementLabel) + '</span><b class="nums">' + data.avgPlacement.toFixed(2) + '</b></div>' : ''));

    var habitsInner = '<div class="metascope-box-title">' + esc(I.habitsTitle) + '</div>';
    if (data.isRerollLover) habitsInner += '<div class="metascope-habit-badge">\\ud83c\\udfb2 ' + esc(I.rerollLover) + '</div>';
    if (data.topPlayed && data.topPlayed.length) {
      habitsInner += '<div class="metascope-top-played-label">' + esc(I.topPlayed) + '</div>';
      data.topPlayed.forEach(function (tp) {
        habitsInner += '<div class="metascope-top-played-row">' + champIcon(tp.carrySlug, tp.label)
          + (tp.compSlug ? '<a class="metascope-top-played-name" href="' + ROOT + 'compo/' + tp.compSlug + '/">' + esc(tp.label) + '</a>'
                          : '<span class="metascope-top-played-name">' + esc(tp.label) + '</span>')
          + '<span class="metascope-top-played-count nums">\\u00d7' + tp.count + '</span></div>';
      });
    } else if (!data.isRerollLover) {
      habitsInner += '<div class="matchup-empty">' + esc(I.noHabits) + '</div>';
    }
    var habitsBox = el('div', 'metascope-box', habitsInner);

    var sidebar = el('div', 'metascope-sidebar');
    sidebar.appendChild(statsBox);
    sidebar.appendChild(habitsBox);

    var gamesHtml = '';
    (data.recentGames || []).forEach(function (g) {
      gamesHtml += '<div class="profile-comp-row" style="cursor:default">'
        + '<span class="lb-square ' + (g.placement <= 4 ? 'win' : 'loss') + '">' + g.placement + '</span>'
        + champIcon(g.carrySlug, g.carry, null, 'width:26px;height:26px;object-fit:cover;border:1px solid var(--border-bright)')
        + (g.compSlug ? '<a class="profile-comp-name" href="' + ROOT + 'compo/' + g.compSlug + '/">' + esc(g.compLabel) + '</a>'
                       : '<span class="profile-comp-name">' + esc(g.compLabel) + '</span>')
        + '<a class="metascope-analyze-link" href="javascript:;" data-match-id="' + g.matchId + '">' + esc(I.analyzeButton) + ' \\u2192</a>'
        + '</div>';
    });
    var main = el('div', 'metascope-main',
      '<h2 class="fiche-section-title" style="margin-top:0">' + esc(I.last10GamesTitle) + '</h2>'
      + (data.recentGames && data.recentGames.length ? '<p class="metascope-hint">' + esc(I.analyzeHint) + '</p>' : '')
      + '<div class="profile-comp-list">' + (gamesHtml || '<div class="matchup-empty">' + esc(I.noRecentGames) + '</div>') + '</div>');

    var layout = el('div', 'metascope-layout');
    layout.appendChild(sidebar);
    layout.appendChild(main);

    results.innerHTML = '';
    results.appendChild(header);
    results.appendChild(layout);

    main.querySelectorAll('[data-match-id]').forEach(function (btn) {
      btn.addEventListener('click', function () { runAnalyze(btn.dataset.matchId); });
    });
  }

  function renderAnalysis(data) {
    var insightsHtml = (data.insights || []).map(function (ins) {
      var icon = ins.type === 'good' ? '\\u2713' : ins.type === 'warning' ? '\\u26a0' : '\\u2139';
      return '<div class="metascope-insight-row" data-type="' + ins.type + '">'
        + '<span class="metascope-insight-icon">' + icon + '</span>'
        + '<div><span class="metascope-insight-category">' + esc(ins.category) + '</span>'
        + '<span class="metascope-insight-text">' + esc(ins.text) + '</span></div></div>';
    }).join('');

    var unitsHtml = (data.units || []).map(function (u) {
      var itemsHtml = (u.items || []).map(function (it) {
        return '<img class="item-icon" src="' + ROOT + 'assets/items/' + it.slug + '.png" alt="' + esc(it.name) + '" title="' + esc(it.name) + '" loading="lazy">';
      }).join('');
      var stars = u.star >= 3 ? '\\u2605\\u2605\\u2605' : u.star === 2 ? '\\u2605\\u2605' : '';
      return '<div class="unit-cell"><div class="unit-icon-wrap">'
        + champIcon(u.slug, u.champion, 'unit-icon', 'border-color:var(--cost-' + (u.cost || 1) + ')')
        + (stars ? '<span class="star-row">' + stars + '</span>' : '')
        + '</div><div class="unit-items">' + itemsHtml + '</div></div>';
    }).join('');

    var lobbyHtml = '<div class="profile-comp-row" style="cursor:default;background:transparent;border-color:transparent">'
      + '<span class="lb-square" style="background:transparent;border:none;color:var(--text-faint)">\\u2014</span>'
      + champIcon(data.carrySlug, data.carry, null, 'width:26px;height:26px;object-fit:cover;border:1px solid var(--cyan)')
      + '<span class="profile-comp-name"><b>' + esc(currentProfile ? currentProfile.riotId : '') + '</b> \\u2014 ' + esc(data.compLabel) + '</span>'
      + '<span class="lb-square ' + (data.placement <= 4 ? 'win' : 'loss') + '">' + data.placement + '</span></div>';
    (data.lobby || []).forEach(function (l) {
      lobbyHtml += '<div class="profile-comp-row" style="cursor:default" data-counter="' + (l.isCounter ? 'true' : 'false') + '">'
        + '<span class="lb-square ' + (l.placement <= 4 ? 'win' : 'loss') + '">' + l.placement + '</span>'
        + champIcon(l.carrySlug, l.carry, null, 'width:26px;height:26px;object-fit:cover;border:1px solid var(--border-bright)')
        + (l.compSlug ? '<a class="profile-comp-name" href="' + ROOT + 'compo/' + l.compSlug + '/">' + esc(l.riotId) + ' \\u2014 ' + esc(l.compLabel) + '</a>'
                       : '<span class="profile-comp-name">' + esc(l.riotId) + ' \\u2014 ' + esc(l.compLabel) + '</span>')
        + (l.isCounter ? '<span class="metascope-counter-tag">' + esc(I.counterTag) + '</span>' : '')
        + '</div>';
    });

    var container = el('div', '',
      '<a class="back-link" href="javascript:;" id="msBackLink">' + esc(I.backButton) + '</a>'
      + '<div class="fiche-header">' + champIcon(data.carrySlug, data.carry, 'champ-fiche-icon')
      + '<div><h1 class="fiche-title">' + (data.compSlug ? '<a href="' + ROOT + 'compo/' + data.compSlug + '/" style="color:inherit">' + esc(data.compLabel) + '</a>' : esc(data.compLabel)) + '</h1></div>'
      + '<div class="fiche-stats pill-row">' + pill(I.placementLabel, data.placement)
      + (data.level ? pill(I.levelLabel, data.level) : '') + (data.goldLeft != null ? pill(I.goldLeftLabel, data.goldLeft) : '') + '</div></div>'
      + (unitsHtml ? '<h2 class="fiche-section-title">' + esc(I.yourBoardTitle) + '</h2><div class="fiche-board-wrap"><div class="fiche-board">' + unitsHtml + '</div></div>' : '')
      + '<h2 class="fiche-section-title">' + esc(I.insightsTitle) + '</h2>'
      + (I.lang === 'en' ? '<div class="metascope-lang-note">' + esc(I.insightsFrOnly) + '</div>' : '')
      + (insightsHtml ? '<div class="metascope-insight-list">' + insightsHtml + '</div>' : '<div class="matchup-empty">' + esc(I.noInsights) + '</div>')
      + '<h2 class="fiche-section-title">' + esc(I.lobbyTitle) + '</h2>'
      + (data.lobby && data.lobby.length ? '<div class="profile-comp-list">' + lobbyHtml + '</div>' : '<div class="matchup-empty">' + esc(I.noLobby) + '</div>'));

    results.innerHTML = '';
    results.appendChild(container);
    document.getElementById('msBackLink').addEventListener('click', function () {
      setUrl({ riotId: currentProfile.riotId, region: currentProfile.region });
      if (currentProfile) renderProfile(currentProfile);
    });
    window.scrollTo(0, 0);
  }

  function skeletonProfileHtml() {
    var rows = '';
    for (var i = 0; i < 6; i++) {
      rows += '<div class="skel-row"><span class="skel" style="width:30px;height:30px"></span><span class="skel" style="flex:1;height:12px"></span><span class="skel" style="width:70px;height:12px"></span></div>';
    }
    return '<div class="skel-stack" aria-hidden="true"><span class="skel" style="width:260px;max-width:100%;height:40px"></span>' + rows + '</div>';
  }

  async function runProfile(riotId, region) {
    setStatus(I.loading, false);
    results.innerHTML = skeletonProfileHtml();
    try {
      var data = await fetchJson(API + '/profile?riotId=' + encodeURIComponent(riotId) + '&region=' + encodeURIComponent(region));
      setStatus(null);
      results.innerHTML = '';
      setUrl({ riotId: riotId, region: region });
      renderProfile(data);
      if (window.gtag) gtag('event', 'metascope_lookup', {region: region, success: true});
    } catch (e) {
      results.innerHTML = '';
      setStatus(e.message || String(e), true);
      if (window.gtag) gtag('event', 'metascope_lookup', {region: region, success: false});
    }
  }

  async function runAnalyze(matchId) {
    if (!currentProfile) return;
    setStatus(I.loading, false);
    try {
      var data = await fetchJson(API + '/analyze?region=' + encodeURIComponent(currentProfile.region) + '&matchId=' + encodeURIComponent(matchId) + '&puuid=' + encodeURIComponent(currentProfile.puuid));
      setStatus(null);
      setUrl({ riotId: currentProfile.riotId, region: currentProfile.region, match: matchId });
      renderAnalysis(data);
    } catch (e) {
      setStatus(e.message || String(e), true);
    }
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var riotId = riotIdInput.value.trim();
    var region = regionSelect.value;
    if (riotId) runProfile(riotId, region);
  });

  window.addEventListener('popstate', function (e) {
    var p = new URLSearchParams(location.search);
    var riotId = p.get('riotId');
    if (!riotId) { results.innerHTML = ''; setStatus(null); return; }
    riotIdInput.value = riotId;
    regionSelect.value = p.get('region') || 'EUW';
    runProfile(riotId, regionSelect.value).then(function () {
      var matchId = p.get('match');
      if (matchId) runAnalyze(matchId);
    });
  });

  // Auto-run on load if the URL already carries a lookup (shared link, or a
  // refresh/back-navigation onto a result).
  var initial = new URLSearchParams(location.search);
  var initialRiotId = initial.get('riotId');
  if (initialRiotId) {
    riotIdInput.value = initialRiotId;
    regionSelect.value = initial.get('region') || 'EUW';
    runProfile(initialRiotId, regionSelect.value).then(function () {
      var matchId = initial.get('match');
      if (matchId) runAnalyze(matchId);
    });
  }
})();
"""


# League of Legends profile lookup -- same real-backend pattern as
# METASCOPE_JS above (fetch a Worker, render real data, nothing client-side
# is invented), pointed at lol-worker instead of metascope-worker. Only the
# in-game comms panel stays illustrative on purpose: Riot doesn't expose
# per-game pings/chat at all, at any endpoint. LP progress is real -- see
# recordLpSnapshot in lol-worker/src/index.ts: since Match-V5 only ever
# gives the CURRENT LP, not a history, every real lookup appends one real
# point to that player's own history in KV instead.
LEAGUE_JS = """
(function () {
  // Straight port of the BrokenMeta League concept Artifact's rendering
  // (same HTML structure/CSS classes as league_profile's <style>, see
  // build_site.py), but every function here reads from the REAL worker
  // payload instead of a seeded mock generator -- no MATCH_HISTORY, no
  // fabricated duo data. Only the comms section stays illustrative (see
  // devSectionsHtml): Riot's API exposes no ping/chat data at any endpoint.
  var API = window.BM_LEAGUE_API;
  var I = window.BM_I18N_LEAGUE || {};
  var form = document.getElementById('leagueForm');
  var riotIdInput = document.getElementById('leagueRiotId');
  var regionSelect = document.getElementById('leagueRegion');
  var statusEl = document.getElementById('leagueStatus');
  var results = document.getElementById('leagueResults');
  if (!form || !API) return;

  // Favorited League profiles + recently searched ones -- same localStorage
  // pattern as FAVORITES_JS (TFT comps), separate keys so the two never mix,
  // rendered back out on /favoris/ by FAVORITES_JS itself.
  var LOL_FAV_KEY = 'bm_lol_favorites';
  var LOL_RECENT_KEY = 'bm_lol_recent';
  var LOL_RECENT_MAX = 8;
  var STAR_SVG = '<svg viewBox="0 0 24 24"><path d="M12 2.5l2.97 6.28 6.93.7-5.13 4.75 1.4 6.87L12 17.9l-6.17 3.2 1.4-6.87-5.13-4.75 6.93-.7z"/></svg>';

  function lolFavKey(riotId, region) { return region + '|' + riotId; }
  function loadLolFavorites() {
    try { return JSON.parse(localStorage.getItem(LOL_FAV_KEY)) || []; } catch (e) { return []; }
  }
  function saveLolFavorites(list) {
    try { localStorage.setItem(LOL_FAV_KEY, JSON.stringify(list)); } catch (e) {}
  }
  function isLolFavorite(riotId, region) {
    return loadLolFavorites().some(function (f) { return f.key === lolFavKey(riotId, region); });
  }
  function toggleLolFavorite(riotId, region) {
    var list = loadLolFavorites();
    var key = lolFavKey(riotId, region);
    var idx = list.findIndex(function (f) { return f.key === key; });
    if (idx === -1) {
      list.unshift({ key: key, riotId: riotId, region: region });
      if (window.gtag) gtag('event', 'favorite_add', { kind: 'league_profile' });
    } else {
      list.splice(idx, 1);
    }
    saveLolFavorites(list);
    return idx === -1; // now saved
  }
  function recordLolRecentSearch(riotId, region) {
    try {
      var key = lolFavKey(riotId, region);
      var list = JSON.parse(localStorage.getItem(LOL_RECENT_KEY)) || [];
      list = list.filter(function (f) { return f.key !== key; });
      list.unshift({ key: key, riotId: riotId, region: region });
      localStorage.setItem(LOL_RECENT_KEY, JSON.stringify(list.slice(0, LOL_RECENT_MAX)));
    } catch (e) {}
  }

  var ROLE_ICON = {
    top: '<path opacity="0.5" fill="#785a28" fill-rule="evenodd" d="M21,14H14v7h7V14Zm5-3V26L11.014,26l-4,4H30V7.016Z"/><polygon fill="#c8aa6e" points="4 4 4.003 28.045 9 23 9 9 23 9 28.045 4.003 4 4"/>',
    jungle: '<path fill="#c8aa6e" fill-rule="evenodd" d="M25,3c-2.128,3.3-5.147,6.851-6.966,11.469A42.373,42.373,0,0,1,20,20a27.7,27.7,0,0,1,1-3C21,12.023,22.856,8.277,25,3ZM13,20c-1.488-4.487-4.76-6.966-9-9,3.868,3.136,4.422,7.52,5,12l3.743,3.312C14.215,27.917,16.527,30.451,17,31c4.555-9.445-3.366-20.8-8-28C11.67,9.573,13.717,13.342,13,20Zm8,5a15.271,15.271,0,0,1,0,2l4-4c0.578-4.48,1.132-8.864,5-12C24.712,13.537,22.134,18.854,21,25Z"/>',
    mid: '<path opacity="0.5" fill="#785a28" fill-rule="evenodd" d="M30,12.968l-4.008,4L26,26H17l-4,4H30ZM16.979,8L21,4H4V20.977L8,17,8,8h8.981Z"/><polygon fill="#c8aa6e" points="25 4 4 25 4 30 9 30 30 9 30 4 25 4"/>',
    adc: '<path opacity="0.5" fill="#785a28" fill-rule="evenodd" d="M13,20h7V13H13v7ZM4,4V26.984l3.955-4L8,8,22.986,8l4-4H4Z"/><polygon fill="#c8aa6e" points="29.997 5.955 25 11 25 25 11 25 5.955 29.997 30 30 29.997 5.955"/>',
    support: '<path fill="#c8aa6e" fill-rule="evenodd" d="M26,13c3.535,0,8-4,8-4H23l-3,3,2,7,5-2-3-4h2ZM22,5L20.827,3H13.062L12,5l5,6Zm-5,9-1-1L13,28l4,3,4-3L18,13ZM11,9H0s4.465,4,8,4h2L7,17l5,2,2-7Z"/>',
  };
  var ROLE_LABEL = { top: 'Top', jungle: 'Jungle', mid: 'Mid', adc: 'ADC', support: 'Support' };
  var QUEUE_LABEL = { solo: I.queueSolo, flex: I.queueFlex, aram: I.queueAram };
  // Toutes les files existantes ne sont pas listées (URF, Nexus Blitz,
  // événements temporaires...) -- fallback générique plutôt que de
  // deviner un libellé pour une file absente de cette table.
  var QUEUE_ID_LABEL = { 400: I.queueNormalDraft, 420: I.queueSolo, 430: I.queueNormalBlind, 440: I.queueFlex, 450: I.queueAram, 700: I.queueClash };
  function liveGameQueueLabel(id) { return QUEUE_ID_LABEL[id] || I.queueCustom; }

  // Bandeau "en partie" -- Spectator-V5, vérifié à chaque recherche de
  // profil (voir index.ts). Même style de ligne que le scoreboard d'une
  // partie terminée (.scoreboard-row/-team) : équipe du joueur cherché
  // d'abord, classée "ally" même si Riot lui a attribué teamId 200 cette
  // partie-ci (le bleu/rouge alterne, ce qui compte c'est "son équipe").
  function buildLiveGameHtml(lg) {
    var selfP = lg.participants.filter(function (p) { return p.isSelf; })[0];
    var selfTeam = selfP ? selfP.teamId : 100;
    var otherP = lg.participants.filter(function (p) { return p.teamId !== selfTeam; })[0];
    var enemyTeam = otherP ? otherP.teamId : (selfTeam === 100 ? 200 : 100);
    var mins = Math.floor(lg.gameLengthSeconds / 60), secs = lg.gameLengthSeconds % 60;
    function teamRows(list) {
      return list.map(function (p) {
        var spellsHtml = p.spells.map(function (s) {
          return s.iconUrl ? '<img class="spell-icon league-icon-fallback" style="width:18px;height:18px" src="' + s.iconUrl + '" alt="" title="' + esc(s.name) + '" loading="lazy">' : '';
        }).join('');
        var runeHtml = p.runes.keystoneIconUrl ? '<img class="rune-icon small league-icon-fallback" src="' + p.runes.keystoneIconUrl + '" alt="" title="' + esc(p.runes.keystoneName) + '" loading="lazy">' : '';
        return '<div class="scoreboard-row' + (p.isSelf ? ' is-self' : '') + '">'
          + '<span class="champ-portrait">' + (p.championName ? champPortraitInner(p.championName) : '?') + '</span>'
          + '<span class="scoreboard-name">' + (p.isSelf ? esc(p.riotId || '') + ' ' + I.you : esc(p.riotId || '?')) + (p.bot ? ' <span class="profile-section-note">' + I.bot + '</span>' : '') + '</span>'
          + '<span class="scoreboard-items" style="gap:2px">' + spellsHtml + runeHtml + '</span>'
          + '</div>';
      }).join('');
    }
    function bansHtml(teamId) {
      var bans = (lg.bannedChampions || []).filter(function (b) { return b.teamId === teamId && b.championName; });
      if (!bans.length) return '<span class="live-game-bans-empty">' + I.noBans + '</span>';
      return bans.map(function (b) {
        return '<span class="champ-portrait live-game-ban"><span class="champ-portrait">' + champPortraitInner(b.championName) + '</span></span>';
      }).join('');
    }
    var hasBans = (lg.bannedChampions || []).some(function (b) { return b.championName; });
    return '<div class="live-game-header"><span class="live-dot"></span>' + esc(I.liveGameLabel) + ' — ' + esc(liveGameQueueLabel(lg.gameQueueConfigId)) + ' — ' + mins + ':' + (secs < 10 ? '0' : '') + secs + '</div>'
      + '<div class="scoreboard-grid">'
      + '<div class="scoreboard-team ally">' + teamRows(lg.participants.filter(function (p) { return p.teamId === selfTeam; })) + '</div>'
      + '<div class="scoreboard-team enemy">' + teamRows(lg.participants.filter(function (p) { return p.teamId !== selfTeam; })) + '</div>'
      + '</div>'
      + (hasBans ? '<div class="live-game-bans"><span class="live-game-bans-label">' + esc(I.bannedChampionsTitle) + '</span>'
        + '<div class="live-game-bans-row">' + bansHtml(selfTeam) + '</div>'
        + '<div class="live-game-bans-row">' + bansHtml(enemyTeam) + '</div>'
        + '</div>' : '');
  }

  function roleIcon(role, cls) { return '<svg class="' + (cls || 'champ-role-icon') + '" viewBox="0 0 34 34" xmlns="http://www.w3.org/2000/svg">' + (ROLE_ICON[role] || '') + '</svg>'; }
  function esc(s) { var d = document.createElement('div'); d.textContent = s == null ? '' : String(s); return d.innerHTML; }
  function initials(name) { return (name || '?').replace(/[^A-Za-z]/g, '').slice(0, 2).toUpperCase() || '?'; }
  function tierLabel(tier) { return tier ? tier.charAt(0) + tier.slice(1).toLowerCase() : ''; }

  // Real LP-over-time chart (see recordLpSnapshot in lol-worker/src/index.ts)
  // -- each point is a REAL rank recorded on a real lookup, no fabricated
  // history. A promotion resets the raw leaguePoints counter back near 0
  // even though it's a real gain, so points are scored on a continuous
  // tier+division ladder (100 "LP" per division, matching the real
  // promotion threshold) instead of plotting raw leaguePoints, which would
  // otherwise draw a promotion as a misleading drop.
  var LP_TIER_ORDER = ['IRON', 'BRONZE', 'SILVER', 'GOLD', 'PLATINUM', 'EMERALD', 'DIAMOND', 'MASTER', 'GRANDMASTER', 'CHALLENGER'];
  var LP_DIV_ORDER = { IV: 0, III: 1, II: 2, I: 3 };
  function lpScore(p) {
    var tierIdx = LP_TIER_ORDER.indexOf((p.tier || '').toUpperCase());
    if (tierIdx < 0) tierIdx = 0;
    return tierIdx * 400 + (LP_DIV_ORDER[p.rank] || 0) * 100 + (p.leaguePoints || 0);
  }
  // Serialises a Bklit chart payload (see charts-ui/src/embed.tsx) into an
  // HTML attribute value; the markup around it stays as the fallback.
  function bmAttr(payload) { return JSON.stringify(payload).replace(/&/g, '&amp;').replace(/"/g, '&quot;'); }
  function buildRealLpChartSvg(points) {
    var w = 740, h = 170, padX = 10, padTop = 14, padBottom = 14;
    var scores = points.map(lpScore);
    var min = Math.min.apply(null, scores), max = Math.max.apply(null, scores);
    var range = (max - min) || 1;
    var n = points.length;
    var coords = scores.map(function (s, i) {
      var x = padX + (n === 1 ? 0 : (i / (n - 1)) * (w - 2 * padX));
      var y = h - padBottom - ((s - min) / range) * (h - padTop - padBottom);
      return [x, y];
    });
    var lineStr = coords.map(function (c) { return c[0].toFixed(1) + ',' + c[1].toFixed(1); }).join(' ');
    var last = coords[coords.length - 1];
    var svg = '<svg viewBox="0 0 740 170" class="lp-chart-svg"><line x1="8" y1="' + (h - padBottom) + '" x2="732" y2="' + (h - padBottom) + '" class="lp-chart-zero"/>'
      + '<polygon points="' + lineStr + ' ' + last[0].toFixed(1) + ',156 ' + coords[0][0].toFixed(1) + ',156" class="lp-chart-area"/>'
      + '<polyline points="' + lineStr + '" class="lp-chart-line" pathLength="1"/><circle cx="' + last[0].toFixed(1) + '" cy="' + last[1].toFixed(1) + '" r="4.5" class="lp-chart-dot"/></svg>';
    // Bklit AreaChart island (assets/js/bm-charts.js, loaded on demand below)
    // replaces this SVG once ready; the SVG stays as the no-JS / load-failure fallback.
    var payload = {
      aspectRatio: '3.4 / 1',
      series: [{ key: 'lp', label: 'LP', color: 'var(--magenta)' }],
      data: points.map(function (p, i) {
        var tier = (p.tier || '').charAt(0) + (p.tier || '').slice(1).toLowerCase();
        return { date: p.ts, lp: scores[i], tip: tier + ' ' + (p.rank || '') + ' - ' + (p.leaguePoints || 0) + ' LP' };
      })
    };
    return '<div class="bm-chart-mount" data-bm-chart="' + bmAttr(payload) + '">' + svg + '</div>';
  }

  // Loads the Bklit chart bundle once, on the first profile that has an LP
  // curve, then mounts every pending [data-bm-chart]. A MutationObserver
  // covers tab switches / re-renders, which rebuild this markup from scratch.
  var bmChartsState = 0;
  function hydrateBmCharts() {
    if (!document.querySelector('[data-bm-chart]:not([data-bm-mounted])')) return;
    if (window.bmCharts && window.bmCharts.mountAll) { window.bmCharts.mountAll(); return; }
    if (bmChartsState) return;
    bmChartsState = 1;
    var sc = document.createElement('script');
    sc.src = (window.BM_ROOT || '/') + 'assets/js/bm-charts.js?v=__BM_CHARTS_V__';
    sc.async = true;
    document.head.appendChild(sc);
  }
  new MutationObserver(hydrateBmCharts).observe(document.body, { childList: true, subtree: true });

  // Portraits de champion réels (Data Dragon, clé = championName renvoyé
  // tel quel par Match-V5 -- garanti identique à la clé ddragon par Riot,
  // aucune table de correspondance à maintenir). Version résolue une fois
  // au chargement plutôt que codée en dur, pour ne pas se périmer à
  // chaque patch.
  var ddragonVersion = null;
  var ddragonReady = fetch('https://ddragon.leagueoflegends.com/api/versions.json')
    .then(function (r) { return r.json(); })
    .then(function (v) { ddragonVersion = v[0]; })
    .catch(function () {});
  function champPortraitInner(championName) {
    if (ddragonVersion) {
      return '<img class="league-icon-fallback" src="https://ddragon.leagueoflegends.com/cdn/' + ddragonVersion + '/img/champion/' + encodeURIComponent(championName) + '.png" alt="' + esc(championName) + '" loading="lazy">';
    }
    return esc(initials(championName));
  }

  // Glossaire des objets (nom réel, description courte, prix) -- source
  // Data Dragon, la même que pour ddragonVersion ci-dessus, en FR ou EN
  // selon la langue de la page. Alimente uniquement l'infobulle au survol
  // d'une icône d'objet (voir wireItemTooltip) ; les icônes elles-mêmes
  // viennent toujours de itemIconMap côté worker (CommunityDragon), ce
  // fichier ne sert qu'à retrouver le nom/texte à partir de l'id Riot.
  var lolItemGlossary = null;
  ddragonReady.then(function () {
    if (!ddragonVersion) return;
    var locale = document.documentElement.lang === 'fr' ? 'fr_FR' : 'en_US';
    return fetch('https://ddragon.leagueoflegends.com/cdn/' + ddragonVersion + '/data/' + locale + '/item.json')
      .then(function (r) { return r.json(); })
      .then(function (d) {
        lolItemGlossary = {};
        Object.keys(d.data || {}).forEach(function (id) {
          var it = d.data[id];
          lolItemGlossary[id] = { name: it.name, plaintext: it.plaintext || '', price: it.gold ? it.gold.total : null };
        });
      });
  }).catch(function () {});

  function el(tag, className, html) {
    var e = document.createElement(tag);
    if (className) e.className = className;
    if (html !== undefined) e.innerHTML = html;
    return e;
  }
  function setStatus(text, isError) {
    if (!text) { statusEl.hidden = true; statusEl.textContent = ''; return; }
    statusEl.hidden = false;
    statusEl.textContent = text;
    statusEl.dataset.error = isError ? 'true' : 'false';
  }
  function setUrl(params) {
    var qs = new URLSearchParams(params).toString();
    history.pushState(params, '', location.pathname + (qs ? '?' + qs : ''));
  }
  async function fetchJson(url) {
    var res = await fetch(url);
    var data = await res.json().catch(function () { return {}; });
    if (!res.ok) {
      var err = new Error(data.error || ('HTTP ' + res.status));
      err.rateLimited = !!data.rateLimited || res.status === 429;
      err.retryAfter = data.retryAfter;
      throw err;
    }
    return data;
  }
  function bindIconFallback(container) {
    container.querySelectorAll('.league-icon-fallback').forEach(function (img) {
      img.addEventListener('error', function () { img.style.visibility = 'hidden'; });
    });
  }

  // Infobulle au survol d'une icône d'objet -- même mécanisme (#tooltip
  // partagé, classes .tt-*) que CHAMP_ICON_JS/GLOSSARY_ITEM_JS pour la
  // partie TFT du site. Délégation sur `document` : les lignes de partie
  // sont réinjectées via innerHTML à chaque rendu (renderProfile,
  // renderQueue...), pas la peine de re-brancher un listener par icône.
  var lolTooltip = document.getElementById('tooltip');
  function showItemTooltip(icon, e) {
    if (!lolItemGlossary || !lolTooltip) return;
    var d = lolItemGlossary[icon.dataset.itemId];
    if (!d) return;
    lolTooltip.innerHTML = '<div class="tt-name">' + esc(d.name) + '</div>'
      + (d.price ? '<div class="tt-row"><span>Prix</span><b class="nums">' + d.price + '</b></div>' : '')
      + (d.plaintext ? '<div class="tt-items">' + esc(d.plaintext) + '</div>' : '');
    lolTooltip.dataset.visible = 'true';
    moveItemTooltip(e);
  }
  function moveItemTooltip(e) {
    if (!lolTooltip) return;
    var pad = 14, x = e.clientX + pad, y = e.clientY + pad;
    if (x + 190 > window.innerWidth) x = e.clientX - 190 - pad;
    if (y + 130 > window.innerHeight) y = e.clientY - 130 - pad;
    lolTooltip.style.left = x + 'px';
    lolTooltip.style.top = y + 'px';
  }
  function hideItemTooltip() { if (lolTooltip) lolTooltip.dataset.visible = 'false'; }
  document.addEventListener('mouseover', function (e) {
    var icon = e.target.closest('.item-slot[data-item-id]');
    if (icon) showItemTooltip(icon, e);
  });
  document.addEventListener('mousemove', function (e) {
    if (e.target.closest('.item-slot[data-item-id]')) moveItemTooltip(e);
  });
  document.addEventListener('mouseout', function (e) {
    if (e.target.closest('.item-slot[data-item-id]')) hideItemTooltip();
  });
  function timeAgo(ts) {
    var mins = Math.round((Date.now() - ts) / 60000);
    if (mins < 60) return mins + ' ' + I.minAbbr;
    var hours = Math.round(mins / 60);
    if (hours < 24) return hours + ' ' + I.hourAbbr;
    return Math.round(hours / 24) + ' ' + I.dayAbbr;
  }
  // Anneau de winrate -- rayon 27 (circonférence ~169.65), même tracé que
  // l'artefact mais avec le pourcentage RÉEL du joueur, pas une valeur
  // figée dans le markup.
  function rankRingSvg(pct, good) {
    var c = 169.65;
    var offset = Math.round((c * (1 - pct / 100)) * 10) / 10;
    return '<svg viewBox="0 0 64 64" class="rank-ring">'
      + '<circle cx="32" cy="32" r="27" fill="none" stroke="var(--border-bright)" stroke-width="6"/>'
      + '<circle cx="32" cy="32" r="27" fill="none" stroke="var(--' + (good ? 'good' : 'warn') + ')" stroke-width="6" stroke-linecap="round" stroke-dasharray="' + c + '" stroke-dashoffset="' + offset + '" transform="rotate(-90 32 32)"/>'
      + '</svg>';
  }

  var currentData = null;
  var currentQueue = 'solo';
  var currentTab = 'history';

  function buildLoadoutHtml(m) {
    var itemsHtml = m.items.map(function (it) {
      return it.iconUrl ? '<img class="item-slot league-icon-fallback" src="' + it.iconUrl + '" data-item-id="' + it.id + '" alt="" loading="lazy">' : '<span class="item-slot"></span>';
    }).join('');
    var spellsHtml = m.spells.map(function (s) {
      return s.iconUrl ? '<img class="spell-icon league-icon-fallback" src="' + s.iconUrl + '" alt="" title="' + esc(s.name) + '" loading="lazy">' : '';
    }).join('');
    var runesHtml = (m.runes.keystoneIconUrl ? '<img class="rune-icon league-icon-fallback" src="' + m.runes.keystoneIconUrl + '" alt="" title="' + esc(m.runes.keystoneName) + '" loading="lazy">' : '')
      + (m.runes.secondaryStyleIconUrl ? '<img class="rune-icon small league-icon-fallback" src="' + m.runes.secondaryStyleIconUrl + '" alt="" title="' + esc(m.runes.secondaryStyleName) + '" loading="lazy">' : '');
    return '<div class="match-loadout">'
      + '<div class="spell-col">' + spellsHtml + '</div>'
      + '<div class="spell-col">' + runesHtml + '</div>'
      + '<div class="match-loadout-items">' + itemsHtml + '</div>'
      + '</div>';
  }

  function matchRowHtml(m, idx) {
    var kdaRatio = ((m.kills + m.assists) / Math.max(1, m.deaths)).toFixed(1);
    var csPerMin = (m.cs / m.durationMin).toFixed(1);
    return '<div class="match-row-wrap">'
      + '<div class="match-row ' + (m.win ? 'win' : 'loss') + '">'
      + '<div class="match-result">' + (m.win ? I.win : I.loss) + '</div>'
      + '<div class="match-champ-block">' + roleIcon(m.role, 'champ-role-icon')
      + '<span class="champ-portrait-wrap"><span class="champ-portrait">' + champPortraitInner(m.champion) + '</span>'
      + (m.runes.keystoneIconUrl ? '<img class="champ-rune-badge league-icon-fallback" src="' + m.runes.keystoneIconUrl + '" alt="" title="' + esc(m.runes.keystoneName) + '" loading="lazy">' : '') + '</span>'
      + '<div><div class="match-champ-name">' + esc(m.champion) + '</div><div class="match-queue">' + QUEUE_LABEL[currentQueue] + '</div></div></div>'
      + buildLoadoutHtml(m)
      + '<div class="match-kda"><div class="match-kda-v mono">' + m.kills + '/' + m.deaths + '/' + m.assists + '</div><div class="match-kda-ratio">' + kdaRatio + ' KDA</div></div>'
      + '<div class="match-cs"><div class="mono">' + m.cs + ' CS</div><div class="match-cs-l">' + csPerMin + '/min</div></div>'
      + (m.dmgPerMin != null ? '<div class="match-cs match-dpm"><div class="mono">' + fmtInt(m.dmgPerMin) + '</div><div class="match-cs-l">' + esc(I.dpmLabel) + '</div></div>' : '')
      + '<div class="match-meta">' + m.durationMin.toFixed(0) + ' min<br>' + timeAgo(m.startedAt) + '</div>'
      + '<button type="button" class="match-expand-btn" id="matchExpandBtn' + idx + '" aria-expanded="false" aria-label="' + esc(I.viewMatchAria) + '">'
      + '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><polyline points="6 9 12 15 18 9"/></svg></button>'
      + '</div>'
      + '<div class="match-detail" id="matchDetail' + idx + '" hidden></div>'
      + '</div>';
  }

  function renderScoreboardTeam(players, label, sideClass, durationMin) {
    return '<div class="scoreboard-team ' + sideClass + '"><div class="scoreboard-team-label">' + label + '</div>'
      + players.map(function (p) {
        var kdaText = p.isSelf ? '' : '<span class="scoreboard-kda mono">' + p.kills + '/' + p.deaths + '/' + p.assists + '</span>';
        var itemsHtml = p.items.map(function (it) {
          return it.iconUrl ? '<img class="item-slot league-icon-fallback" src="' + it.iconUrl + '" data-item-id="' + it.id + '" alt="" loading="lazy">' : '<span class="item-slot"></span>';
        }).join('');
        return '<div class="scoreboard-row' + (p.isSelf ? ' is-self' : '') + '">'
          + roleIcon(p.role, 'champ-role-icon') + '<span class="champ-portrait">' + champPortraitInner(p.champion) + '</span>'
          + '<span class="scoreboard-name">' + (p.isSelf ? esc(p.champion) + ' ' + I.you : esc(p.name)) + '</span>'
          + kdaText
          + '<span class="scoreboard-cs mono">' + p.cs + ' CS</span>'
          + (p.dmg != null && durationMin ? '<span class="scoreboard-cs scoreboard-dpm mono">' + fmtInt(p.dmg / durationMin) + ' ' + esc(I.dpmLabel) + '</span>' : '')
          + '<span class="scoreboard-gold mono">' + (p.gold / 1000).toFixed(1) + 'k</span>'
          + '<span class="scoreboard-items">' + itemsHtml + '</span>'
          + '</div>';
      }).join('') + '</div>';
  }

  // Badges de perf + classement dans la partie -- calculés sur le K/D/A
  // RÉEL du joueur et comparés aux 9 AUTRES vrais scores du scoreboard
  // (pas de simulation). Pas de ligne "elo moyen" ici : Riot n'expose pas
  // le rang des autres joueurs d'une partie, contrairement au mockup.
  function buildMatchSummary(m) {
    var badges = [];
    if (m.deaths === 0) badges.push(I.badgeDeathless);
    if (m.kills >= 7) badges.push(I.badgeTripleKill);
    else if (m.kills >= 5) badges.push(I.badgeDoubleKill);
    if (m.assists >= 10) badges.push(I.badgeGoodSupport);

    function score(p) { return p.kills * 2 + p.assists - p.deaths * 1.5; }
    var mySelf = m.scoreboard.filter(function (p) { return p.isSelf; })[0];
    var ranked = m.scoreboard.slice().sort(function (a, b) { return score(b) - score(a); });
    var rank = ranked.indexOf(mySelf) + 1;
    var medal = rank <= 3 ? I.medalGold : rank <= 6 ? I.medalSilver : I.medalBronze;
    badges.unshift(medal + ' ' + rank + '/10');

    var badgesHtml = badges.map(function (b, i) {
      return '<span class="perf-badge' + (i === 0 ? ' medal' : '') + '">' + b + '</span>';
    }).join('');
    return '<div class="match-summary-strip"><div class="summary-badges">' + badgesHtml + '</div></div>';
  }

  function toggleMatchDetail(idx, m) {
    var detail = document.getElementById('matchDetail' + idx);
    var willOpen = detail.hidden;
    detail.hidden = !willOpen;
    document.getElementById('matchExpandBtn' + idx).setAttribute('aria-expanded', willOpen ? 'true' : 'false');
    if (willOpen && !detail.dataset.built) {
      var allies = m.scoreboard.filter(function (p) { return p.team === 'ally'; });
      var enemies = m.scoreboard.filter(function (p) { return p.team === 'enemy'; });
      detail.innerHTML = buildMatchSummary(m) + '<div class="scoreboard-grid">'
        + renderScoreboardTeam(allies, I.allies, 'ally', m.durationMin)
        + renderScoreboardTeam(enemies, I.enemies, 'enemy', m.durationMin)
        + '</div>';
      detail.dataset.built = '1';
      bindIconFallback(detail);
    }
  }

  function renderMatchList(matches) {
    var list = document.getElementById('matchHistoryList');
    if (!matches.length) { list.innerHTML = '<div class="matchup-empty">' + esc(I.noRecentMatches) + '</div>'; return; }
    list.innerHTML = matches.map(matchRowHtml).join('');
    bindIconFallback(list);
    matches.forEach(function (m, idx) {
      document.getElementById('matchExpandBtn' + idx).addEventListener('click', function () { toggleMatchDetail(idx, m); });
    });
  }

  function champKda(c) { return c.kda.toFixed(1); }

  function renderChampionsTable(champions) {
    var wrap = document.getElementById('championsTableWrap');
    if (!champions.length) { wrap.innerHTML = '<div class="matchup-empty" style="padding:16px">' + esc(I.noChampionsPlayed) + '</div>'; return; }
    var hasDpm = champions.some(function (c) { return c.dpm != null; });
    var rows = champions.map(function (c) {
      return '<tr><td><div class="champ-cell"><span class="champ-portrait">' + champPortraitInner(c.champ) + '</span>' + esc(c.champ) + '</div></td>'
        + '<td class="num mono">' + c.games + '</td>'
        + '<td class="num"><span class="' + (c.wr >= 50 ? 'good' : 'warn') + '">' + c.wr + '%</span></td>'
        + '<td class="num mono">' + c.avgKills.toFixed(1) + ' / ' + c.avgDeaths.toFixed(1) + ' / ' + c.avgAssists.toFixed(1) + '</td>'
        + '<td class="num mono">' + champKda(c) + '</td>'
        + (hasDpm ? '<td class="num mono">' + (c.dpm != null ? fmtInt(c.dpm) : '-') + '</td>' : '') + '</tr>';
    }).join('');
    wrap.innerHTML = '<div class="champions-table-scroll"><table class="champions-table"><thead><tr><th>' + esc(I.thChampion) + '</th><th class="num">' + esc(I.thGames) + '</th><th class="num">' + esc(I.thWinrate) + '</th><th class="num">' + esc(I.thAvgKda) + '</th><th class="num">' + esc(I.thRatio) + '</th>' + (hasDpm ? '<th class="num">' + esc(I.thDpm) + '</th>' : '') + '</tr></thead><tbody>' + rows + '</tbody></table></div>';
    bindIconFallback(wrap);
  }

  // LP progress is now real (see recordLpSnapshot in lol-worker/src/
  // index.ts): every lookup appends one real point to that player's own
  // history in KV, so the chart grows as real visits happen. Comms stays a
  // clearly-labeled illustrative example below -- Riot's API doesn't
  // expose pings or chat messages at any endpoint, so there's no real data
  // to fall back to there at all.
  function lpSectionHtml() {
    var lpQueue = currentQueue === 'flex' ? 'flex' : 'solo';
    var points = (currentData.lpHistory && currentData.lpHistory[lpQueue]) || [];
    var queueLabel = lpQueue === 'flex' ? I.queueFlex : I.queueSolo;
    var inner;
    if (points.length >= 2) {
      inner = '<p class="profile-section-note" style="display:block;margin-bottom:10px">' + esc(I.lpRealNote).replace('{queue}', queueLabel).replace('{n}', points.length) + '</p>'
        + buildRealLpChartSvg(points);
    } else {
      var badge = '<div class="league-dev-badge"><span class="dot"></span>' + esc(points.length === 1 ? I.lpTrackingBadge : I.devBadge) + '</div>';
      inner = badge + '<p class="profile-section-note" style="display:block;margin-bottom:10px">' + esc(points.length === 1 ? I.lpOnePointNote : I.lpProgressNote) + '</p>';
    }
    return '<div class="stats-section"><div class="lp-chart-card">'
      + '<div class="stats-block-title" style="margin-bottom:8px">' + esc(I.lpProgressTitle) + '</div>' + inner + '</div></div>';
  }

  function fmtInt(n) {
    var s = String(Math.round(n)), out = '';
    for (var i = s.length; i > 0; i -= 3) out = s.slice(Math.max(0, i - 3), i) + (out ? String.fromCharCode(160) + out : '');
    return out;
  }
  // Measured rank averages (worker: rankExpected). Set at the start of each
  // stats-tab render; null when unranked / not sampled / ARAM.
  var currentRankMetrics = null, currentRankInfo = null;
  function cmpSub(you, key, mode) {
    var m = currentRankMetrics;
    if (!m || m[key] == null || !(m[key] > 0)) return '';
    var pct = ((you - m[key]) / m[key]) * 100;
    var tone = mode === 'neutral' ? 'dim' : ((mode === 'low' ? pct <= 0 : pct >= 0) ? 'good' : 'warn');
    return '<span class="' + tone + '">' + (pct >= 0 ? '+' : '') + Math.round(pct) + '%</span> ' + esc(I.kpiVsRank);
  }
  function joinSub(a, b) { return [a, b].filter(Boolean).join(' &middot; '); }
  function rankNoteHtml() {
    var r = currentRankInfo;
    if (!r) return '';
    var txt = r.approximate
      ? I.rankNoteApprox.replace('{tier}', tierLabel(r.tier)).replace('{used}', tierLabel(r.comparedTo))
      : I.rankNote.replace('{tier}', tierLabel(r.tier)).replace('{n}', fmtInt(r.sample));
    return '<p class="profile-section-note" style="display:block;margin:0 0 10px">' + esc(txt) + '</p>';
  }
  function kpiTile(label, value, sub, tone) {
    return '<div class="kpi-tile"><div class="kpi-label">' + esc(label) + '</div>'
      + '<div class="kpi-value mono' + (tone ? ' ' + tone : '') + '">' + value + '</div>'
      + (sub ? '<div class="kpi-sub">' + sub + '</div>' : '') + '</div>';
  }
  function kpiSection(title, note, tiles) {
    return '<div class="stats-section"><div class="stats-block-title">' + esc(title)
      + (note ? ' <span class="profile-section-note">' + esc(note) + '</span>' : '') + '</div>'
      + '<div class="kpi-grid">' + tiles.join('') + '</div></div>';
  }

  // Real pings (Match-V5 exposes every ping type; only chat text is missing).
  function realCommsHtml(q) {
    var pg = q && q.pings;
    if (!pg || !q.matches.length || !(pg.perGame > 0)) return null;
    var types = Object.keys(pg.byType).filter(function (k) { return pg.byType[k] > 0; })
      .sort(function (a, b) { return pg.byType[b] - pg.byType[a]; }).slice(0, 8);
    var top = pg.byType[types[0]] || 1;
    var rows = types.map(function (k) {
      return '<div class="comms-ping-row"><span class="comms-ping-label">' + esc((I.pingLabels && I.pingLabels[k]) || k) + '</span>'
        + '<div class="comms-ping-bar-track"><div class="comms-ping-bar-fill" style="width:' + Math.round((pg.byType[k] / top) * 100) + '%"></div></div>'
        + '<span class="comms-ping-value mono">' + pg.byType[k].toFixed(1) + '</span></div>';
    }).join('');
    return '<div class="stats-section"><div class="lp-chart-card">'
      + '<div class="stats-block-title" style="margin-bottom:8px">' + esc(I.commsRealTitle) + '</div>'
      + '<p class="profile-section-note" style="display:block;margin-bottom:10px">' + esc(I.commsRealNote).replace('{n}', q.matches.length) + '</p>'
      + '<div class="stats-comms-grid"><div class="stats-comms-msg"><div class="stats-comms-msg-value mono">' + pg.perGame.toFixed(1) + '</div>'
      + '<div class="stats-comms-msg-label">' + esc(I.pingsPerGame) + '</div>'
      + (cmpSub(pg.perGame, 'pingsPerGame', 'neutral') ? '<div class="stats-comms-msg-label" style="margin-top:4px">' + cmpSub(pg.perGame, 'pingsPerGame', 'neutral') + '</div>' : '')
      + '</div><div class="comms-ping-list">' + rows + '</div></div></div></div>';
  }

  function combatSectionHtml(q) {
    var c = q.combat;
    if (!c || !q.matches.length) return '';
    var per = '<span class="dim">' + esc(I.perGameUnit) + '</span>';
    return kpiSection(I.combatTitle, I.perGameNote, [
      kpiTile(I.kpiDpm, fmtInt(c.dpm), cmpSub(c.dpm, 'dpm', 'high'), 'accent'),
      kpiTile(I.kpiDmgTaken, fmtInt(c.damageTakenPerMin), cmpSub(c.damageTakenPerMin, 'damageTakenPerMin', 'neutral')),
      kpiTile(I.kpiMitigated, fmtInt(c.mitigatedPerMin), cmpSub(c.mitigatedPerMin, 'mitigatedPerMin', 'neutral')),
      kpiTile(I.kpiCc, c.ccTime.toFixed(0) + ' s', joinSub(per, cmpSub(c.ccTime, 'ccTime', 'high'))),
      kpiTile(I.kpiDead, c.deadPct.toFixed(1) + '%', cmpSub(c.deadPct, 'deadPct', 'low')),
      kpiTile(I.kpiHeal, fmtInt(c.healPerMin), cmpSub(c.healPerMin, 'healPerMin', 'neutral'))
    ]);
  }

  function visionSectionHtml(q) {
    if (currentQueue === 'aram' || !q.vision || !q.objectives || !q.matches.length) return '';
    var v = q.vision, o = q.objectives, per = '<span class="dim">' + esc(I.perGameUnit) + '</span>';
    return kpiSection(I.visionTitle, I.perGameNote, [
      kpiTile(I.kpiVisionMin, v.scorePerMin.toFixed(1), cmpSub(v.scorePerMin, 'visionPerMin', 'high'), 'accent'),
      kpiTile(I.kpiWardsPlaced, v.wardsPlaced.toFixed(1), joinSub(per, cmpSub(v.wardsPlaced, 'wardsPlaced', 'high'))),
      kpiTile(I.kpiWardsKilled, v.wardsKilled.toFixed(1), joinSub(per, cmpSub(v.wardsKilled, 'wardsKilled', 'high'))),
      kpiTile(I.kpiControlWards, v.controlWards.toFixed(1), joinSub(per, cmpSub(v.controlWards, 'controlWards', 'high'))),
      kpiTile(I.kpiTurrets, o.turrets.toFixed(1), joinSub(per, cmpSub(o.turrets, 'turrets', 'high'))),
      kpiTile(I.kpiPlates, o.plates.toFixed(1), joinSub(per, cmpSub(o.plates, 'plates', 'high'))),
      kpiTile(I.kpiDragons, o.dragons.toFixed(1), joinSub(per, cmpSub(o.dragons, 'dragons', 'high'))),
      kpiTile(I.kpiBarons, o.barons.toFixed(1), joinSub(per, cmpSub(o.barons, 'barons', 'high'))),
      kpiTile(I.kpiHeralds, o.heralds.toFixed(1), joinSub(per, cmpSub(o.heralds, 'heralds', 'high'))),
      kpiTile(I.kpiObjDmg, fmtInt(o.objDamagePerMin), cmpSub(o.objDamagePerMin, 'objDmgPerMin', 'high'))
    ]);
  }

  function recordsSectionHtml(q) {
    var r = q.records, f = q.form;
    if (!r || !q.matches.length) return '';
    var tiles = [];
    if (r.bestKda) tiles.push(kpiTile(I.kpiBestKda, r.bestKda.kills + '/' + r.bestKda.deaths + '/' + r.bestKda.assists, esc(r.bestKda.champion) + ' &middot; ' + r.bestKda.kda.toFixed(1) + ' KDA', r.bestKda.win ? 'good' : ''));
    if (r.mostKills) tiles.push(kpiTile(I.kpiMostKills, r.mostKills.kills, esc(r.mostKills.champion)));
    if (r.bestDpm) tiles.push(kpiTile(I.kpiBestDpm, fmtInt(r.bestDpm.dpm), esc(r.bestDpm.champion), 'accent'));
    tiles.push(kpiTile(I.kpiPentas, r.pentas, r.quadras + ' ' + esc(I.quadrasLabel)));
    tiles.push(kpiTile(I.kpiSpree, r.longestSpree));
    tiles.push(kpiTile(I.kpiFirstBlood, r.firstBloodPct + '%'));
    tiles.push(kpiTile(I.kpiSoloKills, r.soloKills));
    if (f) {
      tiles.push(kpiTile(f.streak.type === 'win' ? I.kpiStreakWin : I.kpiStreakLoss, f.streak.length, null, f.streak.type === 'win' ? 'good' : 'warn'));
      if (f.afterLoss) tiles.push(kpiTile(I.kpiAfterLoss, f.afterLoss.wr + '%', f.afterLoss.games + ' ' + esc(I.gamesUnitShort), f.afterLoss.wr >= 50 ? 'good' : 'warn'));
    }
    var bucketLabel = { short: I.kpiShort, mid: I.kpiMid, long: I.kpiLong };
    (q.durationStats || []).forEach(function (b) {
      tiles.push(kpiTile(bucketLabel[b.bucket], b.wr + '%', b.games + ' ' + esc(I.gamesUnitShort), b.wr >= 50 ? 'good' : 'warn'));
    });
    return kpiSection(I.recordsTitle, null, tiles);
  }

  function masterySectionHtml() {
    var list = currentData && currentData.mastery;
    if (!list || !list.length) return '';
    var top = list[0].points || 1;
    var rows = list.map(function (m) {
      return '<div class="mastery-row"><span class="champ-portrait">' + champPortraitInner(m.champ) + '</span>'
        + '<span class="mastery-name">' + esc(m.champ) + '</span>'
        + '<span class="mastery-level mono">' + esc(I.masteryLevel) + ' ' + m.level + '</span>'
        + '<div class="mastery-bar-track"><div class="mastery-bar-fill" style="width:' + Math.round((m.points / top) * 100) + '%"></div></div>'
        + '<span class="mastery-pts mono">' + fmtInt(m.points) + ' ' + esc(I.masteryPts) + '</span></div>';
    }).join('');
    return '<div class="stats-section"><div class="stats-block-title">' + esc(I.masteryTitle) + '</div><div class="mastery-list">' + rows + '</div></div>';
  }

  function devSectionsHtml() {
    var badge = '<div class="league-dev-badge"><span class="dot"></span>' + esc(I.devBadge) + '</div>';
    var perGame = I.lang === 'fr' ? ' / partie' : ' / game';
    var realComms = realCommsHtml(currentData.queues[currentQueue]);
    if (realComms) return lpSectionHtml() + realComms;
    return lpSectionHtml()
      + '<div class="stats-section"><div class="lp-chart-card">' + badge
      + '<div class="stats-block-title" style="margin-bottom:8px">' + esc(I.commsTitle) + '</div>'
      + '<p class="profile-section-note" style="display:block;margin-bottom:10px">' + esc(I.commsNote) + '</p>'
      + '<div class="stats-comms-grid"><div class="stats-comms-msg"><div class="stats-comms-msg-value mono">6.4</div><div class="stats-comms-msg-label">' + esc(I.messagesPerGame) + '</div></div>'
      + '<div class="comms-ping-list">'
      + '<div class="comms-ping-row"><span class="comms-ping-label">' + esc(I.pingOnMyWay) + '</span><div class="comms-ping-bar-track"><div class="comms-ping-bar-fill" style="width:70%"></div></div><span class="comms-ping-value mono">2.1' + perGame + '</span></div>'
      + '<div class="comms-ping-row"><span class="comms-ping-label">' + esc(I.pingMissing) + '</span><div class="comms-ping-bar-track"><div class="comms-ping-bar-fill" style="width:60%"></div></div><span class="comms-ping-value mono">1.8' + perGame + '</span></div>'
      + '<div class="comms-ping-row"><span class="comms-ping-label">' + esc(I.pingDanger) + '</span><div class="comms-ping-bar-track"><div class="comms-ping-bar-fill" style="width:40%"></div></div><span class="comms-ping-value mono">1.2' + perGame + '</span></div>'
      + '</div></div></div></div>';
  }

  function renderStatsTab(q, rankAverages) {
    var wrap = document.getElementById('statsTabWrap');
    var topChamps = q.champions.filter(function (c) { return c.games >= 2; }).slice().sort(function (a, b) { return b.kda - a.kda; }).slice(0, 3);
    var topChampsHtml = topChamps.length ? topChamps.map(function (c, i) {
      return '<div class="stats-top-champ-card"><span class="stats-top-champ-rank">#' + (i + 1) + '</span>'
        + '<span class="champ-portrait">' + champPortraitInner(c.champ) + '</span>'
        + '<div class="stats-top-champ-info"><div class="stats-top-champ-name">' + esc(c.champ) + '</div>'
        + '<div class="stats-top-champ-sub">' + c.games + ' parties &middot; <span class="' + (c.wr >= 50 ? 'good' : 'warn') + '">' + c.wr + '% WR</span></div></div>'
        + '<div class="stats-top-champ-kda mono">' + c.kda.toFixed(1) + ' <span>KDA</span></div></div>';
    }).join('') : '<div class="matchup-empty">' + esc(I.notEnoughSameChamp) + '</div>';

    var maxRoleGames = Math.max.apply(null, q.roleStats.map(function (r) { return r.games; })) || 1;
    var roleHtml = q.roleStats.length ? q.roleStats.map(function (r) {
      var pct = Math.round((r.games / maxRoleGames) * 100);
      return '<div class="role-stat-row"><div class="role-stat-role">' + roleIcon(r.role) + (ROLE_LABEL[r.role] || r.role) + '</div>'
        + '<div class="role-stat-bar-track"><div class="role-stat-bar-fill" style="width:' + pct + '%"></div></div>'
        + '<div class="role-stat-games mono">' + r.games + ' ' + esc(I.partiesUnit) + '</div>'
        + '<div class="role-stat-wr ' + (r.wr >= 50 ? 'good' : 'warn') + '">' + r.wr + '%</div></div>';
    }).join('') : '<div class="matchup-empty">' + esc(I.noMatchesInQueue) + '</div>';

    function compareCard(label, you, rankAvg, unit, decimals) {
      var scale = Math.max(you, rankAvg) * 1.15 || 1;
      var diff = you - rankAvg;
      return '<div class="stats-compare-card"><div class="stats-compare-label">' + label + '</div>'
        + '<div class="stats-compare-row"><span class="stats-compare-name">' + esc(I.youLabel) + '</span><div class="stats-compare-track"><div class="stats-compare-fill you" style="width:' + Math.round((you / scale) * 100) + '%"></div></div><span class="stats-compare-value mono">' + you.toFixed(decimals) + unit + '</span></div>'
        + '<div class="stats-compare-row"><span class="stats-compare-name">' + esc(I.rankAvgLabel) + '</span><div class="stats-compare-track"><div class="stats-compare-fill rank" style="width:' + Math.round((rankAvg / scale) * 100) + '%"></div></div><span class="stats-compare-value mono">' + rankAvg.toFixed(decimals) + unit + '</span></div>'
        + '<div class="stats-compare-diff ' + (diff >= 0 ? 'good' : 'warn') + '">' + (diff >= 0 ? '+' : '') + diff.toFixed(decimals) + unit + ' ' + esc(I.vsAvg) + '</div></div>';
    }
    var sa = q.statsAvg;
    var rx = q.rankExpected ? q.rankExpected.metrics : null;
    var ra = rx ? { csPerMin: rx.csPerMin, goldPerMin: rx.goldPerMin, dmgPerMin: rx.dpm, killParticipation: rx.killParticipation } : rankAverages;
    currentRankInfo = q.rankExpected || null;
    currentRankMetrics = rx;
    var compareHtml = !q.matches.length ? '<div class="matchup-empty">' + esc(I.notEnoughToCompare) + '</div>'
      : !ra ? '<div class="matchup-empty">' + esc(I.noRankData) + '</div>'
      : [
      compareCard(I.csPerMin, sa.csPerMin, ra.csPerMin, '', 1),
      compareCard(I.goldPerMin, sa.goldPerMin, ra.goldPerMin, '', 0),
      compareCard(I.dmgPerMin, sa.dmgPerMin, ra.dmgPerMin, '', 0),
      compareCard(I.killParticipation, sa.killParticipation, ra.killParticipation, '%', 0),
    ].join('');

    // Radar (Bklit): shape of the profile vs the rank average at a glance.
    // Each metric is normalised to its own max(you, rank avg) so the axes are
    // comparable; the exact numbers stay in the four cards below.
    var radarHtml = '';
    if (q.matches.length && ra) {
      var radarMetrics = [
        { key: 'cs', label: 'CS/min', you: sa.csPerMin, avg: ra.csPerMin },
        { key: 'gold', label: '\\u00a0\\u00a0Gold/min', you: sa.goldPerMin, avg: ra.goldPerMin },
        { key: 'dmg', label: 'Dmg/min', you: sa.dmgPerMin, avg: ra.dmgPerMin },
        { key: 'kp', label: 'KP', you: sa.killParticipation, avg: ra.killParticipation }
      ];
      if (rx && q.vision && currentQueue !== 'aram') radarMetrics.push({ key: 'vision', label: 'Vision/min', you: q.vision.scorePerMin, avg: rx.visionPerMin });
      var youVals = {}, avgVals = {};
      radarMetrics.forEach(function (m) {
        var top = Math.max(m.you, m.avg) || 1;
        youVals[m.key] = Math.round((m.you / top) * 100);
        avgVals[m.key] = Math.round((m.avg / top) * 100);
      });
      radarHtml = '<div class="stats-radar" data-bm-chart="' + bmAttr({
        type: 'radar', size: 320,
        metrics: radarMetrics.map(function (m) { return { key: m.key, label: m.label }; }),
        radar: [{ label: I.youLabel, color: 'var(--magenta)', values: youVals }, { label: I.rankAvgLabel, color: 'var(--cream)', values: avgVals }]
      }) + '"></div>';
    }

    var maxWeekday = Math.max.apply(null, q.weekdayStats.map(function (d) { return d.games; })) || 1;
    var weekdayHtml = q.weekdayStats.map(function (d) {
      var pct = Math.round((d.games / maxWeekday) * 100);
      var labelClass = d.idx === 5 ? ' sam' : d.idx === 6 ? ' dim' : '';
      // d.label vient du worker, toujours en français (WEEKDAY_LABELS y est
      // codé en dur) -- recalculé ici depuis l'index numérique plutôt que
      // d'ajouter un paramètre de langue à l'API pour un simple libellé.
      return '<div class="weekday-bar-col"><div class="weekday-bar-value mono">' + d.games + '</div>'
        + '<div class="weekday-bar-track"><div class="weekday-bar-fill ' + (d.games === 0 ? '' : (d.wr >= 50 ? 'good' : 'warn')) + '" style="height:' + pct + '%"></div></div>'
        + '<div class="weekday-bar-label' + labelClass + '">' + esc(I.weekdayLabels[d.idx]) + '</div></div>';
    }).join('');
    var weekdayPayload = {
      type: 'bar', aspectRatio: '2.6 / 1',
      series: [{ key: 'good', label: 'WR >= 50%', color: 'var(--good)' }, { key: 'warn', label: 'WR < 50%', color: 'var(--warn)' }],
      data: q.weekdayStats.map(function (d) {
        return { name: I.weekdayLabels[d.idx], good: d.wr >= 50 ? d.games : 0, warn: d.wr >= 50 ? 0 : d.games, tip: d.games + ' ' + I.gamesUnit + ' - ' + d.wr + '%' };
      })
    };
    var hourlyHtml = q.hourlyStats.filter(function (h) { return h.games > 0; }).map(function (h) {
      return '<div class="hourly-row"><span class="hourly-time mono">' + (h.hour < 10 ? '0' : '') + h.hour + ':00</span>'
        + '<span class="hourly-badge ' + (h.wr >= 50 ? 'good' : 'warn') + '">' + h.games + ' ' + esc(I.gamesUnit) + '</span>'
        + '<span class="hourly-wr mono">' + h.wr + '%</span></div>';
    }).join('') || '<div class="matchup-empty">' + esc(I.notEnoughHourly) + '</div>';

    wrap.innerHTML =
      '<div class="stats-section"><div class="stats-block-title">' + esc(I.seasonBestTitle) + ' <span class="profile-section-note">' + esc(I.seasonBestSub) + '</span></div><div class="stats-top-champs">' + topChampsHtml + '</div></div>'
      + masterySectionHtml()
      + '<div class="stats-section"><div class="stats-block-title">' + esc(I.roleDistTitle) + ' <span class="profile-section-note">' + q.matches.length + ' ' + esc(I.partiesUnit) + '</span></div><div class="role-stats-list">' + roleHtml + '</div></div>'
      + '<div class="stats-section"><div class="stats-block-title">' + esc(I.youVsRankTitle) + '</div>' + rankNoteHtml() + radarHtml + '<div class="stats-compare-grid">' + compareHtml + '</div></div>'
      + combatSectionHtml(q) + visionSectionHtml(q) + recordsSectionHtml(q)
      + '<div class="stats-section"><div class="stats-block-title-row"><div class="stats-block-title" style="margin-bottom:0">' + esc(I.activityTitle) + '</div></div>'
      + '<div class="activity-subtitle">' + esc(I.weekdaysLabel) + '</div><div class="weekday-chart" data-bm-chart="' + bmAttr(weekdayPayload) + '">' + weekdayHtml + '</div>'
      + '<div class="activity-subtitle" style="margin-top:18px">' + esc(I.hourlyLabel) + '</div><div class="hourly-list">' + hourlyHtml + '</div></div>'
      + devSectionsHtml();
    bindIconFallback(wrap);
  }

  function renderSidebarQueueBits(q) {
    var most = q.champions.slice(0, 4);
    document.getElementById('mostPlayedGrid').innerHTML = most.length ? most.map(function (c) {
      return '<div class="most-played-row"><span class="champ-portrait">' + champPortraitInner(c.champ) + '</span>'
        + '<span class="most-played-name">' + esc(c.champ) + '</span>'
        + '<span class="most-played-kda mono">' + c.kda.toFixed(1) + ' KDA</span>'
        + '<span class="most-played-wr ' + (c.wr >= 50 ? 'good' : 'warn') + '">' + c.wr + '%</span></div>';
    }).join('') : '<div class="matchup-empty">' + esc(I.noRecentGame) + '</div>';
    bindIconFallback(document.getElementById('mostPlayedGrid'));

    var hasPlayedWith = q.playedWith.length > 0;
    document.getElementById('duoPartnerDivider').hidden = !hasPlayedWith;
    document.getElementById('duoPartnerTitle').hidden = !hasPlayedWith;
    document.getElementById('duoPartnerList').innerHTML = q.playedWith.map(function (p) {
      return '<div class="duo-partner-row"><div class="duo-partner-info"><div class="duo-partner-name">' + esc(p.riotId) + '</div>'
        + '<div class="duo-partner-meta">' + p.games + ' ' + esc(I.gamesTogether) + '</div></div>'
        + '<div class="duo-partner-stats"><div class="duo-partner-wr ' + (p.wr >= 50 ? 'good' : 'warn') + '">' + p.wr + '%</div>'
        + '<div class="duo-partner-record">' + p.wins + I.winAbbr + ' ' + (p.games - p.wins) + I.lossAbbr + '</div></div></div>';
    }).join('');
  }

  function setProfileTab(tab) {
    currentTab = tab;
    document.getElementById('tabHistory').setAttribute('data-active', tab === 'history' ? 'true' : 'false');
    document.getElementById('tabChampions').setAttribute('data-active', tab === 'champions' ? 'true' : 'false');
    document.getElementById('tabStats').setAttribute('data-active', tab === 'stats' ? 'true' : 'false');
    document.getElementById('matchHistoryList').hidden = tab !== 'history';
    document.getElementById('championsTableWrap').hidden = tab !== 'champions';
    document.getElementById('statsTabWrap').hidden = tab !== 'stats';
    renderActiveTab();
  }

  function renderActiveTab() {
    var q = currentData.queues[currentQueue];
    if (currentTab === 'history') renderMatchList(q.matches);
    else if (currentTab === 'champions') renderChampionsTable(q.champions);
    else renderStatsTab(q, currentData.rankAverages);
  }

  function renderQueue(queueKey) {
    currentQueue = queueKey;
    document.querySelectorAll('.queue-filter-btn').forEach(function (btn) {
      btn.setAttribute('data-active', btn.dataset.queue === queueKey ? 'true' : 'false');
    });
    renderSidebarQueueBits(currentData.queues[queueKey]);
    renderActiveTab();
  }

  function renderProfile(data) {
    currentData = data;
    currentQueue = data.ranks.solo || !data.ranks.flex ? 'solo' : 'flex';
    currentTab = 'history';

    var primary = data.ranks.solo || data.ranks.flex;
    var secondary = data.ranks.solo ? data.ranks.flex : null;
    var wr = primary ? Math.round((primary.wins / Math.max(1, primary.wins + primary.losses)) * 100) : 0;

    var avatarHtml = data.profileIconId
      ? '<img class="league-icon-fallback" src="https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/default/v1/profile-icons/' + data.profileIconId + '.jpg" alt="">'
      : esc(initials(data.riotId));

    var sidebarHtml =
      '<div class="profile-id">' + esc(data.riotId.split('#')[0]) + ' <span class="tag">#' + esc(data.riotId.split('#')[1] || '') + '</span></div>'
      + (primary ? '<div class="rank-emblem-wrap"><img class="rank-emblem league-icon-fallback" src="' + primary.emblemUrl + '" alt=""></div>'
        + '<div class="rank-tier-name">' + tierLabel(primary.tier) + ' ' + primary.rank + '</div>'
        + '<div class="rank-lp mono">' + primary.leaguePoints + ' LP</div>'
        + '<div class="rank-ring-wrap" data-bm-chart="' + bmAttr({ type: 'gauge', value: wr, suffix: '%', label: primary.wins + I.winAbbr, color: wr >= 50 ? 'var(--good)' : 'var(--warn)', size: 112 }) + '">' + rankRingSvg(wr, wr >= 50) + '<div class="rank-ring-label"><div class="rank-ring-pct">' + wr + '%</div><div class="rank-ring-sub">' + primary.wins + I.winAbbr + '</div></div></div>'
        + '<div class="rank-record">' + primary.wins + I.winAbbr + ' ' + primary.losses + I.lossAbbr + '</div>'
        : '<div class="rank-tier-name" style="color:var(--text-faint)">' + esc(I.unranked) + '</div>')
      + '<div class="sidebar-divider"></div>'
      + (secondary
        ? '<div class="flex-rank-row"><span class="sidebar-subtitle" style="margin-bottom:0">' + esc(I.queueFlex) + '</span><span class="flex-rank-value">' + tierLabel(secondary.tier) + ' ' + secondary.rank + ' <span class="mono">' + secondary.leaguePoints + ' LP</span></span></div>'
        : '<div class="flex-rank-row"><span class="sidebar-subtitle" style="margin-bottom:0">' + esc(I.queueFlex) + '</span><span class="flex-rank-value" style="color:var(--text-faint)">' + esc(I.unranked) + '</span></div>')
      + '<div class="sidebar-divider"></div>'
      + '<div class="sidebar-subtitle">' + esc(I.mostPlayed) + ' <span class="profile-section-note">' + QUEUE_LABEL[currentQueue] + '</span></div>'
      + '<div class="most-played-list" id="mostPlayedGrid"></div>'
      + '<button type="button" class="see-all-champs-btn" id="seeAllChampsBtn">' + esc(I.seeAllChamps) + '</button>'
      + '<div class="sidebar-divider" id="duoPartnerDivider" hidden></div>'
      + '<div class="sidebar-subtitle" id="duoPartnerTitle" hidden>' + esc(I.playedWith) + ' <span class="profile-section-note">' + esc(I.recentMatches) + '</span></div>'
      + '<div class="duo-partner-list" id="duoPartnerList"></div>';

    var card = el('div', 'profile-card', '');
    card.style.setProperty('--tc', 'var(--gold)');
    card.innerHTML =
      '<span class="corner tl"></span><span class="corner tr"></span><span class="corner bl"></span><span class="corner br"></span>'
      + '<div class="profile-sidebar">' + sidebarHtml + '</div>'
      + '<div class="profile-main">'
      + '<div class="profile-main-tabs">'
      + '<button type="button" class="profile-main-tab" id="tabHistory" data-active="true">' + esc(I.tabHistory) + '</button>'
      + '<button type="button" class="profile-main-tab" id="tabChampions">' + esc(I.tabChampions) + '</button>'
      + '<button type="button" class="profile-main-tab" id="tabStats">' + esc(I.tabStats) + '</button>'
      + '</div>'
      + '<div id="queueFilterBar" class="queue-filter-bar">'
      + '<button type="button" class="queue-filter-btn" data-queue="solo" data-active="' + (currentQueue === 'solo' ? 'true' : 'false') + '">' + esc(I.queueSolo) + '</button>'
      + '<button type="button" class="queue-filter-btn" data-queue="flex" data-active="' + (currentQueue === 'flex' ? 'true' : 'false') + '">' + esc(I.queueFlex) + '</button>'
      + '<button type="button" class="queue-filter-btn" data-queue="aram" data-active="' + (currentQueue === 'aram' ? 'true' : 'false') + '">' + esc(I.queueAram) + '</button>'
      + '</div>'
      + '<div class="match-history-list" id="matchHistoryList"></div>'
      + '<div id="championsTableWrap" hidden></div>'
      + '<div id="statsTabWrap" hidden></div>'
      + '</div>';

    var isFav = isLolFavorite(data.riotId, data.region);
    var header = el('div', 'player-header',
      '<div class="player-avatar">' + avatarHtml + '</div>'
      + '<div><div class="player-name-row"><span class="player-name">' + esc(data.riotId) + '</span>'
      + '<button type="button" class="fav-btn inline" id="lolFavBtn" aria-pressed="' + (isFav ? 'true' : 'false') + '" '
      + 'title="' + esc(isFav ? I.favRemove : I.favAdd) + '" aria-label="' + esc(isFav ? I.favRemove : I.favAdd) + '">' + STAR_SVG + '</button></div>'
      + '<div class="lol-fav-hint" id="lolFavHint"' + (isFav ? ' hidden' : '') + '>' + esc(I.favHint) + '</div>'
      + '<div class="player-meta">' + esc(data.region) + (data.summonerLevel ? ' &middot; ' + esc(I.level) + ' ' + data.summonerLevel : '') + '</div></div>');

    results.innerHTML = '';
    results.appendChild(header);
    bindIconFallback(header);
    var lolFavBtn = document.getElementById('lolFavBtn');
    if (lolFavBtn) {
      lolFavBtn.addEventListener('click', function () {
        var nowSaved = toggleLolFavorite(data.riotId, data.region);
        lolFavBtn.setAttribute('aria-pressed', nowSaved ? 'true' : 'false');
        var label = nowSaved ? I.favRemove : I.favAdd;
        lolFavBtn.title = label;
        lolFavBtn.setAttribute('aria-label', label);
        var hint = document.getElementById('lolFavHint');
        if (hint) hint.hidden = nowSaved;
      });
    }
    if (data.liveGame) {
      var liveEl = el('div', 'live-game-banner', buildLiveGameHtml(data.liveGame));
      results.appendChild(liveEl);
      bindIconFallback(liveEl);
    }
    results.appendChild(card);
    bindIconFallback(card);

    document.getElementById('tabHistory').addEventListener('click', function () { setProfileTab('history'); });
    document.getElementById('tabChampions').addEventListener('click', function () { setProfileTab('champions'); });
    document.getElementById('tabStats').addEventListener('click', function () { setProfileTab('stats'); });
    document.getElementById('seeAllChampsBtn').addEventListener('click', function () { setProfileTab('champions'); });
    document.querySelectorAll('.queue-filter-btn').forEach(function (btn) {
      btn.addEventListener('click', function () { renderQueue(btn.dataset.queue); });
    });

    renderSidebarQueueBits(data.queues[currentQueue]);
    renderActiveTab();
    window.scrollTo(0, 0);
  }

  // The Riot dev key allows 100 requests / 2 min for ALL visitors combined
  // (one profile costs ~36), so the worker caches profiles for 2 min and this
  // cooldown only stops double-clicks (short) or backs off after a rate-limit
  // answer (long). Kept in localStorage so a page refresh doesn't skip it.
  var submitBtn = form.querySelector('button[type="submit"]');
  var submitLabel = submitBtn ? submitBtn.textContent : '';
  var COOLDOWN_KEY = 'bmLolCooldownUntil';
  var cooldownTimer = null;
  function cooldownLeft() {
    var until = 0;
    try { until = Number(localStorage.getItem(COOLDOWN_KEY)) || 0; } catch (e) {}
    return Math.ceil((until - Date.now()) / 1000);
  }
  function tickCooldown() {
    clearTimeout(cooldownTimer);
    if (!submitBtn) return;
    var left = cooldownLeft();
    if (left > 0) {
      submitBtn.disabled = true;
      submitBtn.textContent = I.cooldownLabel.replace('{s}', left);
      cooldownTimer = setTimeout(tickCooldown, 1000);
    } else {
      submitBtn.disabled = false;
      submitBtn.textContent = submitLabel;
    }
  }
  function startCooldown(seconds) {
    try { localStorage.setItem(COOLDOWN_KEY, String(Date.now() + seconds * 1000)); } catch (e) {}
    tickCooldown();
  }
  tickCooldown();

  // Skeleton shaped like the profile card, shown while the worker answers
  // (2-10 s, longer when Riot is rate-limited).
  function skeletonProfileHtml() {
    var rows = '';
    for (var i = 0; i < 6; i++) {
      rows += '<div class="skel-row"><span class="skel" style="width:58px;height:14px"></span><span class="skel skel-circle" style="width:38px;height:38px"></span>'
        + '<span class="skel" style="flex:1;height:12px"></span><span class="skel" style="width:64px;height:12px"></span></div>';
    }
    return '<div class="profile-card skel-card" aria-hidden="true">'
      + '<div class="profile-sidebar"><span class="skel" style="width:120px;height:16px;align-self:flex-start;margin-bottom:14px"></span>'
      + '<span class="skel skel-circle" style="width:88px;height:88px;margin-bottom:12px"></span>'
      + '<span class="skel" style="width:110px;height:14px;margin-bottom:8px"></span><span class="skel" style="width:70px;height:12px;margin-bottom:16px"></span>'
      + '<span class="skel skel-circle" style="width:80px;height:80px"></span></div>'
      + '<div class="profile-main"><div class="skel-tabs"><span class="skel" style="width:90px;height:28px"></span><span class="skel" style="width:90px;height:28px"></span><span class="skel" style="width:90px;height:28px"></span></div>' + rows + '</div></div>';
  }

  async function runProfile(riotId, region) {
    setStatus(I.loading, false);
    results.innerHTML = skeletonProfileHtml();
    try {
      await ddragonReady;
      var data = await fetchJson(API + '/profile?riotId=' + encodeURIComponent(riotId) + '&region=' + encodeURIComponent(region));
      setStatus(null);
      results.innerHTML = '';
      setUrl({ riotId: riotId, region: region });
      renderProfile(data);
      recordLolRecentSearch(data.riotId, data.region);
      var ageMin = data.generatedAt ? Math.round((Date.now() - data.generatedAt) / 60000) : 0;
      if (ageMin >= 3) setStatus(I.staleNote.replace('{min}', ageMin), false);
      startCooldown(8);
      if (window.gtag) gtag('event', 'league_lookup', { region: region, success: true });
    } catch (e) {
      results.innerHTML = '';
      setStatus(e.message || String(e), true);
      if (e && e.rateLimited) startCooldown(e.retryAfter || 75);
      if (window.gtag) gtag('event', 'league_lookup', { region: region, success: false });
    }
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (cooldownLeft() > 0) return;
    var riotId = riotIdInput.value.trim();
    if (riotId) runProfile(riotId, regionSelect.value);
  });

  window.addEventListener('popstate', function () {
    var p = new URLSearchParams(location.search);
    var riotId = p.get('riotId');
    if (!riotId) { results.innerHTML = ''; setStatus(null); return; }
    riotIdInput.value = riotId;
    regionSelect.value = p.get('region') || 'EUW';
    runProfile(riotId, regionSelect.value);
  });

  var initial = new URLSearchParams(location.search);
  var initialRiotId = initial.get('riotId');
  if (initialRiotId) {
    riotIdInput.value = initialRiotId;
    regionSelect.value = initial.get('region') || 'EUW';
    runProfile(initialRiotId, regionSelect.value);
  }
})();
"""

# /league/comparer/: fetch two real profiles from the same lol-worker
# /profile endpoint as league.js and render their real stats side by side
# -- rank, solo-queue win rate, and the same real per-minute averages
# league.js already computes server-side (statsAvg), just "Player A vs
# Player B" instead of "You vs rank average". No new worker route, no
# fabricated numbers -- two ordinary profile lookups, rendered together.
LOL_COMPARE_JS = """
(function () {
  var API = window.BM_LEAGUE_API;
  var I = window.BM_I18N_LEAGUE || {};
  var form = document.getElementById('lolCompareForm');
  var statusEl = document.getElementById('lolCompareStatus');
  var results = document.getElementById('lolCompareResults');
  if (!form || !API) return;

  function esc(s) { var d = document.createElement('div'); d.textContent = s == null ? '' : String(s); return d.innerHTML; }
  function tierLabel(tier) { return tier ? tier.charAt(0) + tier.slice(1).toLowerCase() : ''; }
  function setStatus(text, isError) {
    if (!text) { statusEl.hidden = true; statusEl.textContent = ''; return; }
    statusEl.hidden = false;
    statusEl.textContent = text;
    statusEl.dataset.error = isError ? 'true' : 'false';
  }
  async function fetchProfile(riotId, region) {
    var res = await fetch(API + '/profile?riotId=' + encodeURIComponent(riotId) + '&region=' + encodeURIComponent(region));
    var data = await res.json().catch(function () { return {}; });
    if (!res.ok) {
      var err = new Error((data && data.error) || ('HTTP ' + res.status));
      err.rateLimited = !!(data && data.rateLimited) || res.status === 429;
      err.retryAfter = data && data.retryAfter;
      throw err;
    }
    return data;
  }

  // Same shared back-off as the profile page (one localStorage key): a
  // comparison costs TWO profile lookups against the shared Riot dev-key
  // quota, so a short debounce after success and a long one after a 429.
  var submitBtn = form.querySelector('button[type="submit"]');
  var submitLabel = submitBtn ? submitBtn.textContent : '';
  var COOLDOWN_KEY = 'bmLolCooldownUntil';
  var cooldownTimer = null;
  function cooldownLeft() {
    var until = 0;
    try { until = Number(localStorage.getItem(COOLDOWN_KEY)) || 0; } catch (e) {}
    return Math.ceil((until - Date.now()) / 1000);
  }
  function tickCooldown() {
    clearTimeout(cooldownTimer);
    if (!submitBtn) return;
    var left = cooldownLeft();
    if (left > 0) {
      submitBtn.disabled = true;
      submitBtn.textContent = (I.cooldownLabel || 'Retry in {s}s').replace('{s}', left);
      cooldownTimer = setTimeout(tickCooldown, 1000);
    } else {
      submitBtn.disabled = false;
      submitBtn.textContent = submitLabel;
    }
  }
  function startCooldown(seconds) {
    try { localStorage.setItem(COOLDOWN_KEY, String(Date.now() + seconds * 1000)); } catch (e) {}
    tickCooldown();
  }
  tickCooldown();

  // Bklit charts (assets/js/bm-charts.js) load on demand, like on the profile page.
  var bmChartsState = 0;
  function bmAttr(payload) { return JSON.stringify(payload).replace(/&/g, '&amp;').replace(/"/g, '&quot;'); }
  function hydrateBmCharts() {
    if (!document.querySelector('[data-bm-chart]:not([data-bm-mounted])')) return;
    if (window.bmCharts && window.bmCharts.mountAll) { window.bmCharts.mountAll(); return; }
    if (bmChartsState) return;
    bmChartsState = 1;
    var sc = document.createElement('script');
    sc.src = (window.BM_ROOT || '/') + 'assets/js/bm-charts.js?v=__BM_CHARTS_V__';
    sc.async = true;
    document.head.appendChild(sc);
  }
  new MutationObserver(hydrateBmCharts).observe(document.body, { childList: true, subtree: true });

  function playerHeaderHtml(data) {
    var primary = data.ranks.solo || data.ranks.flex;
    var avatarHtml = data.profileIconId
      ? '<img class="league-icon-fallback" src="https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/default/v1/profile-icons/' + data.profileIconId + '.jpg" alt="">'
      : '';
    return '<div class="lol-compare-player-header">'
      + '<div class="player-avatar">' + avatarHtml + '</div>'
      + '<div><div class="player-name">' + esc(data.riotId) + '</div>'
      + '<div class="player-meta">' + esc(data.region) + '</div>'
      + (primary
        ? '<div class="rank-tier-name">' + tierLabel(primary.tier) + ' ' + primary.rank + ' <span class="mono">' + primary.leaguePoints + ' LP</span></div>'
        : '<div class="rank-tier-name" style="color:var(--text-faint)">' + esc(I.unranked) + '</div>') + '</div></div>';
  }

  function compareCard(label, a, b, unit, decimals, aName, bName) {
    var scale = Math.max(a, b) * 1.15 || 1;
    return '<div class="stats-compare-card"><div class="stats-compare-label">' + esc(label) + '</div>'
      + '<div class="stats-compare-row"><span class="stats-compare-name">' + esc(aName) + '</span><div class="stats-compare-track"><div class="stats-compare-fill you" style="width:' + Math.round((a / scale) * 100) + '%"></div></div><span class="stats-compare-value mono">' + a.toFixed(decimals) + unit + '</span></div>'
      + '<div class="stats-compare-row"><span class="stats-compare-name">' + esc(bName) + '</span><div class="stats-compare-track"><div class="stats-compare-fill rank" style="width:' + Math.round((b / scale) * 100) + '%"></div></div><span class="stats-compare-value mono">' + b.toFixed(decimals) + unit + '</span></div>'
      + '</div>';
  }

  // Left value | label | right value, the better side highlighted.
  function duelRow(label, aVal, bVal, aText, bText, lowerIsBetter) {
    var win = aVal === bVal ? 0 : ((lowerIsBetter ? aVal < bVal : aVal > bVal) ? 1 : 2);
    return '<div class="lol-compare-most-played">'
      + '<div class="' + (win === 1 ? 'lol-duel-win' : '') + '">' + aText + '</div>'
      + '<div class="stats-compare-label">' + esc(label) + '</div>'
      + '<div class="' + (win === 2 ? 'lol-duel-win' : '') + '">' + bText + '</div></div>';
  }
  function section(title, inner) {
    return '<div class="stats-section"><div class="stats-block-title">' + esc(title) + '</div>' + inner + '</div>';
  }

  function soloOrFlex(data) {
    return data.ranks.solo ? data.queues.solo : (data.ranks.flex ? data.queues.flex : data.queues.solo);
  }

  function renderCompare(dataA, dataB) {
    var nameA = dataA.riotId.split('#')[0], nameB = dataB.riotId.split('#')[0];
    var qa = soloOrFlex(dataA), qb = soloOrFlex(dataB);
    var wrA = qa.matches.length ? Math.round(qa.matches.filter(function (m) { return m.win; }).length / qa.matches.length * 100) : 0;
    var wrB = qb.matches.length ? Math.round(qb.matches.filter(function (m) { return m.win; }).length / qb.matches.length * 100) : 0;
    var topA = qa.champions[0], topB = qb.champions[0];

    var cardsHtml = (qa.matches.length && qb.matches.length) ? [
      compareCard(I.thWinrate, wrA, wrB, '%', 0, nameA, nameB),
      compareCard(I.csPerMin, qa.statsAvg.csPerMin, qb.statsAvg.csPerMin, '', 1, nameA, nameB),
      compareCard(I.goldPerMin, qa.statsAvg.goldPerMin, qb.statsAvg.goldPerMin, '', 0, nameA, nameB),
      compareCard(I.dmgPerMin, qa.statsAvg.dmgPerMin, qb.statsAvg.dmgPerMin, '', 0, nameA, nameB),
      compareCard(I.killParticipation, qa.statsAvg.killParticipation, qb.statsAvg.killParticipation, '%', 0, nameA, nameB),
    ].join('') : '<div class="matchup-empty">' + esc(I.notEnoughToCompare) + '</div>';

    var both = qa.matches.length && qb.matches.length;
    var sections = '';
    if (both) {
      // Radar: each axis normalised to the larger of the two players.
      var axes = [
        { key: 'cs', label: 'CS/min', a: qa.statsAvg.csPerMin, b: qb.statsAvg.csPerMin },
        { key: 'gold', label: '\\u00a0\\u00a0Gold/min', a: qa.statsAvg.goldPerMin, b: qb.statsAvg.goldPerMin },
        { key: 'dpm', label: 'DPM', a: qa.statsAvg.dmgPerMin, b: qb.statsAvg.dmgPerMin },
        { key: 'kp', label: 'KP', a: qa.statsAvg.killParticipation, b: qb.statsAvg.killParticipation }
      ];
      if (qa.vision && qb.vision) axes.push({ key: 'vision', label: 'Vision/min', a: qa.vision.scorePerMin, b: qb.vision.scorePerMin });
      var va = {}, vb = {};
      axes.forEach(function (ax) { var top = Math.max(ax.a, ax.b) || 1; va[ax.key] = Math.round((ax.a / top) * 100); vb[ax.key] = Math.round((ax.b / top) * 100); });
      sections += '<div class="stats-radar" data-bm-chart="' + bmAttr({
        type: 'radar', size: 320,
        metrics: axes.map(function (ax) { return { key: ax.key, label: ax.label }; }),
        radar: [{ label: nameA, color: 'var(--magenta)', values: va }, { label: nameB, color: 'var(--cream)', values: vb }]
      }) + '"></div>'
        + '<div class="lol-compare-legend"><span style="color:var(--magenta)">&#9632; ' + esc(nameA) + '</span><span style="color:var(--cream)">&#9632; ' + esc(nameB) + '</span></div>';

      if (qa.combat && qb.combat) {
        sections += section(I.combatTitle, '<div class="stats-compare-grid">'
          + compareCard(I.kpiDmgTaken, qa.combat.damageTakenPerMin, qb.combat.damageTakenPerMin, '', 0, nameA, nameB)
          + compareCard(I.kpiDead, qa.combat.deadPct, qb.combat.deadPct, '%', 1, nameA, nameB)
          + compareCard(I.kpiCc, qa.combat.ccTime, qb.combat.ccTime, ' s', 0, nameA, nameB) + '</div>');
      }
      if (qa.vision && qb.vision && qa.objectives && qb.objectives) {
        sections += section(I.visionTitle, '<div class="stats-compare-grid">'
          + compareCard(I.kpiVisionMin, qa.vision.scorePerMin, qb.vision.scorePerMin, '', 1, nameA, nameB)
          + compareCard(I.kpiControlWards, qa.vision.controlWards, qb.vision.controlWards, '', 1, nameA, nameB)
          + compareCard(I.kpiTurrets, qa.objectives.turrets, qb.objectives.turrets, '', 1, nameA, nameB)
          + compareCard(I.kpiDragons, qa.objectives.dragons, qb.objectives.dragons, '', 1, nameA, nameB) + '</div>');
      }
      if (qa.records && qb.records) {
        var ra = qa.records, rb = qb.records;
        var rows = '';
        if (ra.bestKda && rb.bestKda) rows += duelRow(I.kpiBestKda, ra.bestKda.kda, rb.bestKda.kda, ra.bestKda.kills + '/' + ra.bestKda.deaths + '/' + ra.bestKda.assists + ' <span class="mono">' + ra.bestKda.kda.toFixed(1) + '</span>', rb.bestKda.kills + '/' + rb.bestKda.deaths + '/' + rb.bestKda.assists + ' <span class="mono">' + rb.bestKda.kda.toFixed(1) + '</span>');
        if (ra.bestDpm && rb.bestDpm) rows += duelRow(I.kpiBestDpm, ra.bestDpm.dpm, rb.bestDpm.dpm, '<span class="mono">' + ra.bestDpm.dpm + '</span>', '<span class="mono">' + rb.bestDpm.dpm + '</span>');
        rows += duelRow(I.kpiSpree, ra.longestSpree, rb.longestSpree, '<span class="mono">' + ra.longestSpree + '</span>', '<span class="mono">' + rb.longestSpree + '</span>');
        rows += duelRow(I.kpiPentas, ra.pentas, rb.pentas, '<span class="mono">' + ra.pentas + '</span>', '<span class="mono">' + rb.pentas + '</span>');
        rows += duelRow(I.kpiSoloKills, ra.soloKills, rb.soloKills, '<span class="mono">' + ra.soloKills + '</span>', '<span class="mono">' + rb.soloKills + '</span>');
        if (qa.pings && qb.pings) rows += duelRow(I.pingsPerGame, qa.pings.perGame, qb.pings.perGame, '<span class="mono">' + qa.pings.perGame.toFixed(1) + '</span>', '<span class="mono">' + qb.pings.perGame.toFixed(1) + '</span>');
        sections += section(I.recordsTitle, '<div class="lol-duel-list">' + rows + '</div>');
      }
    }

    var mostPlayedHtml = '<div class="lol-compare-most-played">'
      + '<div>' + (topA ? esc(topA.champ) + ' <span class="mono">' + topA.kda.toFixed(1) + ' KDA</span>' : '') + '</div>'
      + '<div class="stats-compare-label">' + esc(I.mostPlayed) + '</div>'
      + '<div>' + (topB ? esc(topB.champ) + ' <span class="mono">' + topB.kda.toFixed(1) + ' KDA</span>' : '') + '</div>'
      + '</div>';

    results.innerHTML =
      '<div class="lol-compare-headers">' + playerHeaderHtml(dataA) + '<div class="lol-compare-form-vs">' + esc(I.compareVs || 'VS') + '</div>' + playerHeaderHtml(dataB) + '</div>'
      + mostPlayedHtml
      + '<div class="stats-compare-grid">' + cardsHtml + '</div>'
      + sections;
    results.querySelectorAll('.league-icon-fallback').forEach(function (img) {
      img.addEventListener('error', function () { img.style.visibility = 'hidden'; });
    });
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (cooldownLeft() > 0) return;
    var riotIdA = document.getElementById('lolCompareRiotIdA').value.trim();
    var riotIdB = document.getElementById('lolCompareRiotIdB').value.trim();
    var regionA = document.getElementById('lolCompareRegionA').value;
    var regionB = document.getElementById('lolCompareRegionB').value;
    if (!riotIdA || !riotIdB) return;
    setStatus(I.loading, false);
    var skelCards = '';
    for (var i = 0; i < 4; i++) skelCards += '<span class="skel" style="height:96px"></span>';
    results.innerHTML = '<div class="skel-stack" aria-hidden="true"><div class="skel-duo"><span class="skel" style="height:64px"></span><span class="skel" style="height:64px"></span></div>'
      + '<span class="skel skel-circle" style="width:200px;height:200px;margin:8px auto"></span><div class="stats-compare-grid">' + skelCards + '</div></div>';
    Promise.all([fetchProfile(riotIdA, regionA), fetchProfile(riotIdB, regionB)]).then(function (r) {
      setStatus(null);
      renderCompare(r[0], r[1]);
      startCooldown(20);
    }).catch(function (err) {
      results.innerHTML = '';
      setStatus(err.message || String(err), true);
      if (err && err.rateLimited) startCooldown(err.retryAfter || 75);
    });
  });
})();
"""

# Real Challenger/Grandmaster/Master ladder -- see lol-worker's
# handleLeaderboard for how it's computed/cached. This client script only
# renders whatever the worker returns (no fabricated rows): a null riotId
# (privacy-restricted account -- Riot allows opting out of the account-v1
# name lookup) shows I.anonymous instead of a name, never a guessed one.
LOL_LEADERBOARD_JS = """
(function () {
  var API = window.BM_LEAGUE_API;
  var I = window.BM_I18N_LOL_LB || {};
  var bar = document.getElementById('lolLbRegionBar');
  var statusEl = document.getElementById('lolLbStatus');
  var tableWrap = document.getElementById('lolLbTableWrap');
  var tbody = document.getElementById('lolLbTableBody');
  if (!bar || !API) return;
  var currentRegion = 'EUW';
  var cache = {};

  function esc(s) { var d = document.createElement('div'); d.textContent = s == null ? '' : String(s); return d.innerHTML; }

  function setStatus(text, isError) {
    if (!text) { statusEl.hidden = true; statusEl.textContent = ''; return; }
    statusEl.hidden = false;
    statusEl.textContent = text;
    statusEl.dataset.error = isError ? 'true' : 'false';
  }

  function rowHtml(e) {
    var name = e.riotId ? esc(e.riotId) : '<i>' + esc(I.anonymous) + '</i>';
    var href = e.riotId ? I.root + 'league/?riotId=' + encodeURIComponent(e.riotId) + '&region=' + currentRegion : null;
    var total = e.wins + e.losses;
    var wr = total ? Math.round((e.wins / total) * 100) : 0;
    return '<tr' + (href ? " onclick=\\"location.href='" + href + "'\\" style=\\"cursor:pointer\\"" : '') + '>'
      + '<td class="num"><span class="lb-rank" data-top="' + (e.rank <= 3) + '">#' + e.rank + '</span></td>'
      + '<td><span class="lb-player-cell"><span class="lb-riotid">' + name + '</span>'
      + (e.hotStreak ? '<span class="lb-hot" title="' + esc(I.hotStreakTitle) + '">\\ud83d\\udd25</span>' : '') + '</span></td>'
      + '<td><span class="lb-tier-tag" data-tier="' + e.tier + '">' + e.tier + '</span></td>'
      + '<td class="num mono">' + e.leaguePoints + ' LP</td>'
      + '<td class="num mono">' + e.wins + I.wins + ' ' + e.losses + I.losses + ' <span class="' + (wr >= 50 ? 'good' : 'warn') + '">(' + wr + '%)</span></td>'
      + '</tr>';
  }

  function render(entries) {
    tbody.innerHTML = entries.map(rowHtml).join('');
    tableWrap.hidden = false;
  }

  function skeletonRows() {
    var out = '';
    for (var i = 0; i < 12; i++) {
      out += '<tr class="skel-tr" aria-hidden="true"><td class="num"><span class="skel" style="width:26px;height:12px;margin-left:auto"></span></td>'
        + '<td><span class="skel" style="width:' + (110 + (i * 37) % 70) + 'px;height:12px"></span></td>'
        + '<td><span class="skel" style="width:44px;height:16px"></span></td>'
        + '<td class="num"><span class="skel" style="width:54px;height:12px;margin-left:auto"></span></td>'
        + '<td class="num"><span class="skel" style="width:80px;height:12px;margin-left:auto"></span></td></tr>';
    }
    return out;
  }

  function load(region) {
    currentRegion = region;
    setStatus(I.loading, false);
    tableWrap.hidden = true;
    if (cache[region]) { setStatus(null); render(cache[region]); return; }
    tbody.innerHTML = skeletonRows();
    tableWrap.hidden = false;
    fetch(API + '/leaderboard?region=' + region)
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        if (!res.ok || res.data.error) throw new Error(res.data.error || 'error');
        cache[region] = res.data.entries;
        if (region !== currentRegion) return; // a newer region was picked while this one loaded
        setStatus(null);
        render(res.data.entries);
      })
      .catch(function () { if (region !== currentRegion) return; tbody.innerHTML = ''; tableWrap.hidden = true; setStatus(I.error, true); });
  }

  bar.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-region]');
    if (!btn) return;
    [].forEach.call(bar.querySelectorAll('[data-region]'), function (b) { b.dataset.active = String(b === btn); });
    load(btn.dataset.region);
  });

  load(currentRegion);
})();
"""


TEAM_BUILDER_JS = """
(function () {
  var ROOT = window.BM_ROOT || '';
  var I = window.BM_BUILDER_I18N || {};
  var ROWS = 4, COLS = 7;

  var picker = document.getElementById('champPicker');
  var boardEl = document.getElementById('hexBoard');
  var traitPanel = document.getElementById('traitPanel');
  var searchInput = document.getElementById('builderSearch');
  var costFilters = document.getElementById('builderCostFilters');
  var emptyHint = document.getElementById('builderEmptyHint');
  var resetBtn = document.getElementById('builderReset');
  var shareBtn = document.getElementById('builderShare');
  var copyGameBtn = document.getElementById('builderCopyGame');
  var shareStatus = document.getElementById('builderShareStatus');
  var itemPicker = document.getElementById('itemPicker');
  var itemSearchInput = document.getElementById('builderItemSearch');
  if (!picker || !boardEl) return;

  var MAX_ITEMS_PER_UNIT = 3;
  var champions = [];
  var champBySlug = {};
  var traitDefs = [];
  var items = [];
  var itemBySlug = {};
  var plannerHeader = '02';
  var setMutator = '';
  // Each board cell is null (empty) or {slug, items: [itemSlug, ...]} (up
  // to MAX_ITEMS_PER_UNIT) -- items travel with a champion when it's moved
  // or swapped, same object reference, never resynthesized.
  var board = new Array(ROWS * COLS).fill(null);
  var activeCostFilter = 'ALL';
  var armedItemSlug = null, armedItemEl = null;

  function champImg(slug) {
    return ROOT + 'assets/champions/' + slug + '.png';
  }
  function traitImg(slug) {
    return ROOT + 'assets/traits/' + slug + '.png';
  }
  function itemImg(slug) {
    return ROOT + 'assets/items/' + slug + '.png';
  }
  function itemLabel(it) {
    return (I.lang === 'fr' && it.name_fr) ? it.name_fr : it.name;
  }

  // ---- Placement: two ways in, on purpose --------------------------------
  // 1) Drag and drop (mouse + touch via Pointer Events): pick up a champion
  //    from the picker, or an already-placed one straight off the board,
  //    and drop it on any hex cell. Dropping outside the board removes it.
  //    (No bench -- deliberate: it doesn't count toward traits in the real
  //    game either, so it added a UI section without adding anything a
  //    comp-building tool needs.)
  // 2) Tap-to-arm: a plain click/tap (no real movement) on a picker
  //    champion "arms" it instead -- a persistent border/glow, not a
  //    fleeting mid-drag one -- and the next tap on any cell places it
  //    there. Needed because a real drag's "currently held" highlight
  //    collapses to a few milliseconds for a plain click, invisible in
  //    practice; this is what actually answers "show me what I picked".
  var dragGhost = null, dragSlug = null, dragItems = [], dragOrigin = null, dragOverEl = null;
  var dragSourcePickerEl = null, dragStartX = 0, dragStartY = 0, dragMoved = false;
  var armedSlug = null, armedPickerEl = null;
  var TAP_THRESHOLD = 6; // px of movement below which a press counts as a tap, not a drag

  function setArmed(slug, pickerEl) {
    if (armedPickerEl) armedPickerEl.dataset.armed = 'false';
    armedSlug = slug;
    armedPickerEl = pickerEl || null;
    if (armedPickerEl) armedPickerEl.dataset.armed = 'true';
    if (slug) setArmedItem(null, null); // mutually exclusive with an armed item
  }
  function setArmedItem(slug, el) {
    if (armedItemEl) armedItemEl.dataset.armed = 'false';
    armedItemSlug = slug;
    armedItemEl = el || null;
    if (armedItemEl) armedItemEl.dataset.armed = 'true';
    if (slug) setArmed(null, null); // mutually exclusive with an armed champion
  }
  function clearDragSourceHighlight() {
    if (dragSourcePickerEl) { dragSourcePickerEl.dataset.dragging = 'false'; dragSourcePickerEl = null; }
  }

  function beginDrag(slug, origin, x, y, pickerEl, sourceItems) {
    dragSlug = slug;
    dragItems = sourceItems || [];
    dragOrigin = origin; // null if fresh from the picker, else the board index it came from
    dragStartX = x; dragStartY = y; dragMoved = false;
    dragSourcePickerEl = pickerEl || null;
    if (dragSourcePickerEl) dragSourcePickerEl.dataset.dragging = 'true';
    dragGhost = document.createElement('img');
    dragGhost.src = champImg(slug);
    dragGhost.className = 'builder-drag-ghost';
    document.body.appendChild(dragGhost);
    document.body.classList.add('builder-dragging');
    positionGhost(x, y);
  }
  function positionGhost(x, y) {
    if (dragGhost) { dragGhost.style.left = x + 'px'; dragGhost.style.top = y + 'px'; }
  }
  function cellUnder(x, y) {
    var el = document.elementFromPoint(x, y);
    if (!el) return null;
    var hex = el.closest('.hex-slot');
    if (hex) return { idx: parseInt(hex.dataset.idx, 10), el: hex };
    return null;
  }
  function placeArmedOn(idx) {
    board[idx] = { slug: armedSlug, items: [] };
    setArmed(null, null);
    renderCells();
    renderTraitPanel();
    syncUrl();
  }
  function attachArmedItemOn(idx) {
    var cellData = board[idx];
    if (!cellData) return; // items only attach to an already-placed champion, leave it armed
    if (cellData.items.length >= MAX_ITEMS_PER_UNIT) {
      showStatus(I.itemSlotsFull, true);
      return;
    }
    cellData.items.push(armedItemSlug);
    setArmedItem(null, null);
    renderCells();
    syncUrl();
  }
  function removeItemFrom(idx, itemSlug) {
    var cellData = board[idx];
    if (!cellData) return;
    var pos = cellData.items.indexOf(itemSlug);
    if (pos === -1) return;
    cellData.items.splice(pos, 1);
    renderCells();
    syncUrl();
  }
  document.addEventListener('pointermove', function (e) {
    if (!dragGhost) return;
    positionGhost(e.clientX, e.clientY);
    if (Math.abs(e.clientX - dragStartX) + Math.abs(e.clientY - dragStartY) > TAP_THRESHOLD) dragMoved = true;
    var hit = cellUnder(e.clientX, e.clientY);
    var el = hit ? hit.el : null;
    if (el !== dragOverEl) {
      if (dragOverEl) dragOverEl.dataset.dragover = 'false';
      if (el) el.dataset.dragover = 'true';
      dragOverEl = el;
    }
  });
  document.addEventListener('pointerup', function (e) {
    if (!dragGhost) return;
    document.body.removeChild(dragGhost);
    dragGhost = null;
    document.body.classList.remove('builder-dragging');
    if (dragOverEl) { dragOverEl.dataset.dragover = 'false'; dragOverEl = null; }

    if (!dragMoved && dragOrigin === null) {
      // A tap (not a drag) on a picker champion: arm it instead of
      // cancelling. Re-tapping the already-armed one toggles it off.
      // (Grab the source element BEFORE clearing it -- clearDragSourceHighlight()
      // nulls out dragSourcePickerEl as a side effect.)
      var tappedEl = dragSourcePickerEl;
      var wasThisOneArmed = armedPickerEl === tappedEl;
      clearDragSourceHighlight();
      setArmed(wasThisOneArmed ? null : dragSlug, wasThisOneArmed ? null : tappedEl);
      dragSlug = null; dragOrigin = null;
      return;
    }
    clearDragSourceHighlight();

    var hit = cellUnder(e.clientX, e.clientY);
    if (hit) {
      var displaced = board[hit.idx];
      board[hit.idx] = { slug: dragSlug, items: dragItems };
      if (dragOrigin !== null && displaced) {
        // swap instead of losing the champion that was already there
        board[dragOrigin] = displaced;
      }
    }
    // hit === null (dropped outside the board): already removed from its
    // origin below on pickup, so this is how a unit (and its items) gets discarded.
    renderCells();
    renderTraitPanel();
    syncUrl();
    dragSlug = null; dragItems = []; dragOrigin = null;
  });
  document.addEventListener('pointercancel', function () {
    if (!dragGhost) return;
    document.body.removeChild(dragGhost);
    dragGhost = null;
    document.body.classList.remove('builder-dragging');
    if (dragOverEl) { dragOverEl.dataset.dragover = 'false'; dragOverEl = null; }
    clearDragSourceHighlight();
    // Interrupted mid-drag (e.g. OS gesture) -- put it back where it came from.
    if (dragOrigin !== null) {
      board[dragOrigin] = { slug: dragSlug, items: dragItems };
      renderCells();
    }
    dragSlug = null; dragItems = []; dragOrigin = null;
  });

  // ---- Board DOM (built once; only its filled state changes) ----
  function wireCellDrag(cell) {
    cell.addEventListener('pointerdown', function (e) {
      var idx = parseInt(cell.dataset.idx, 10);
      // Tapping directly on an already-equipped item icon, with nothing
      // armed, removes just that item -- checked first so it never falls
      // through to "pick up the whole champion to move it".
      var iconHit = e.target.closest('.hex-item-icon');
      if (iconHit && !armedSlug && !armedItemSlug) {
        e.preventDefault();
        e.stopPropagation();
        removeItemFrom(idx, iconHit.dataset.itemSlug);
        return;
      }
      if (armedSlug) {
        e.preventDefault();
        placeArmedOn(idx);
        return;
      }
      if (armedItemSlug) {
        e.preventDefault();
        attachArmedItemOn(idx);
        return;
      }
      var cellData = board[idx];
      if (!cellData) return;
      e.preventDefault();
      board[idx] = null;
      renderCells();
      renderTraitPanel();
      beginDrag(cellData.slug, idx, e.clientX, e.clientY, null, cellData.items);
    });
  }
  function buildBoard() {
    boardEl.innerHTML = '';
    for (var r = 0; r < ROWS; r++) {
      var rowEl = document.createElement('div');
      rowEl.className = 'hex-row';
      if (r % 2 === 1) rowEl.dataset.offset = 'true';
      for (var c = 0; c < COLS; c++) {
        var idx = r * COLS + c;
        var cell = document.createElement('div');
        cell.className = 'hex-slot';
        cell.dataset.idx = String(idx);
        wireCellDrag(cell);
        rowEl.appendChild(cell);
      }
      boardEl.appendChild(rowEl);
    }
  }

  function renderCells() {
    var boardCells = boardEl.querySelectorAll('.hex-slot');
    board.forEach(function (cellData, i) { paintCell(boardCells[i], cellData); });
    if (emptyHint) emptyHint.hidden = board.some(Boolean);
  }
  function paintCell(el, cellData) {
    if (!el) return;
    var slug = cellData && cellData.slug;
    if (slug && champBySlug[slug]) {
      el.dataset.filled = 'true';
      var itemsHtml = (cellData.items || []).map(function (itSlug) {
        var it = itemBySlug[itSlug];
        var label = it ? itemLabel(it) : '';
        return '<img class="hex-item-icon" data-item-slug="' + itSlug + '" src="' + itemImg(itSlug) + '" alt="' + label + '" title="' + label + '" loading="lazy">';
      }).join('');
      el.innerHTML = '<div class="hex-cell"><img class="hex-champ-icon" src="' + champImg(slug) + '" alt="' + champBySlug[slug].name + '" loading="lazy"></div>' +
        (itemsHtml ? '<div class="hex-item-row">' + itemsHtml + '</div>' : '');
    } else {
      el.dataset.filled = 'false';
      el.innerHTML = '<div class="hex-cell"></div>';
    }
  }

  // ---- Champion picker ----
  function buildPicker() {
    picker.innerHTML = '';
    if (!champions.length) {
      picker.innerHTML = '<div class="champ-picker-empty"></div>';
      return;
    }
    champions.forEach(function (c) {
      var item = document.createElement('div');
      item.className = 'champ-picker-item';
      item.dataset.slug = c.slug;
      item.dataset.cost = String(c.cost || 1);
      item.dataset.name = c.name.toLowerCase();
      item.style.setProperty('--picker-cost-color', 'var(--cost-' + (c.cost || 1) + ')');
      item.title = c.name;
      item.innerHTML = '<img src="' + champImg(c.slug) + '" alt="' + c.name + '" loading="lazy">';
      item.addEventListener('pointerdown', function (e) {
        e.preventDefault();
        if (armedPickerEl && armedPickerEl !== item) setArmed(null, null);
        beginDrag(c.slug, null, e.clientX, e.clientY, item);
      });
      picker.appendChild(item);
    });
  }
  function applyPickerFilters() {
    var q = (searchInput && searchInput.value.trim().toLowerCase()) || '';
    picker.querySelectorAll('.champ-picker-item').forEach(function (el) {
      var costOk = activeCostFilter === 'ALL' || el.dataset.cost === activeCostFilter;
      var searchOk = !q || el.dataset.name.indexOf(q) !== -1;
      el.dataset.hidden = (costOk && searchOk) ? 'false' : 'true';
    });
  }
  if (searchInput) searchInput.addEventListener('input', applyPickerFilters);
  if (costFilters) {
    costFilters.addEventListener('click', function (e) {
      var btn = e.target.closest('[data-cost-filter]');
      if (!btn) return;
      costFilters.querySelectorAll('[data-cost-filter]').forEach(function (b) { b.dataset.active = String(b === btn); });
      activeCostFilter = btn.dataset.costFilter;
      applyPickerFilters();
    });
  }

  // ---- Item picker: tap an item to arm it (same persistent-highlight
  // convention as an armed champion, see setArmed), then tap an
  // already-placed champion's hex to equip it there. Deliberately no
  // drag-and-drop for items -- they attach to an existing unit, not to a
  // hex coordinate, so "tap the target" reads clearer than dragging a small
  // icon onto an even smaller part of the board. ----
  function buildItemPicker() {
    if (!itemPicker) return;
    itemPicker.innerHTML = '';
    items.forEach(function (it) {
      var el = document.createElement('div');
      el.className = 'item-picker-item';
      el.dataset.slug = it.slug;
      el.dataset.name = it.name.toLowerCase();
      var label = itemLabel(it);
      el.title = label;
      el.innerHTML = '<img src="' + itemImg(it.slug) + '" alt="' + label + '" loading="lazy">';
      el.addEventListener('click', function () {
        var wasArmed = armedItemSlug === it.slug;
        setArmedItem(wasArmed ? null : it.slug, wasArmed ? null : el);
      });
      itemPicker.appendChild(el);
    });
  }
  if (itemSearchInput) {
    itemSearchInput.addEventListener('input', function () {
      var q = itemSearchInput.value.trim().toLowerCase();
      itemPicker.querySelectorAll('.item-picker-item').forEach(function (el) {
        el.dataset.hidden = (!q || el.dataset.name.indexOf(q) !== -1) ? 'false' : 'true';
      });
    });
  }

  // ---- Trait synergy panel (board only, matches real TFT rules) ----
  function renderTraitPanel() {
    if (!traitPanel) return;
    var counts = {};
    board.forEach(function (cellData) {
      var c = cellData && champBySlug[cellData.slug];
      if (!c) return;
      (c.traits || []).forEach(function (t) { counts[t] = (counts[t] || 0) + 1; });
    });
    var rows = [];
    traitDefs.forEach(function (t) {
      var count = counts[t.name] || 0;
      if (!count) return;
      var effects = t.effects; // ascending by min_units
      var activeIdx = -1;
      for (var i = 0; i < effects.length; i++) {
        if (count >= effects[i].min_units) activeIdx = i;
      }
      var next = effects[activeIdx + 1];
      rows.push({ t: t, count: count, activeIdx: activeIdx, nextMin: next ? next.min_units : null });
    });
    rows.sort(function (a, b) {
      if ((a.activeIdx >= 0) !== (b.activeIdx >= 0)) return (a.activeIdx >= 0) ? -1 : 1;
      return b.count - a.count;
    });
    if (!rows.length) {
      traitPanel.innerHTML = '<div class="champ-picker-empty">' + (I.noTraits || '') + '</div>';
      return;
    }
    traitPanel.innerHTML = rows.map(function (r) {
      var label = r.nextMin ? (r.count + '/' + r.nextMin) : String(r.count);
      var traitName = I.lang === 'fr' && r.t.name_fr ? r.t.name_fr : r.t.name;
      return '<div class="trait-row" data-active="' + (r.activeIdx >= 0) + '"' +
        (r.activeIdx >= 0 ? ' data-tier="' + r.activeIdx + '"' : '') + '>' +
        '<img src="' + traitImg(r.t.slug) + '" alt="' + traitName + '" loading="lazy">' +
        '<span class="trait-row-name">' + traitName + '</span>' +
        '<span class="trait-row-count">' + label + '</span></div>';
    }).join('');
  }

  // ---- Shareable URL state ----
  function syncUrl() {
    var b = [];
    board.forEach(function (cellData, i) {
      if (!cellData) return;
      // "." can't appear inside a slug (kebab-case: letters/digits/hyphens
      // only), so it's a safe separator for the item list appended after
      // the champion slug -- old share links with no items still parse
      // fine (rest.slice(1) is just empty).
      var entry = i + ':' + cellData.slug;
      if (cellData.items && cellData.items.length) entry += '.' + cellData.items.join('.');
      b.push(entry);
    });
    var qs = b.length ? ('b=' + b.join(',')) : '';
    history.replaceState(null, '', location.pathname + (qs ? '?' + qs : ''));
  }
  function loadFromUrl() {
    var params = new URLSearchParams(location.search);
    (params.get('b') || '').split(',').forEach(function (pair) {
      if (!pair) return;
      var m = pair.split(':');
      var idx = parseInt(m[0], 10);
      var rest = (m[1] || '').split('.');
      var slug = rest[0];
      var itemSlugs = rest.slice(1).filter(function (s) { return itemBySlug[s]; });
      if (slug && champBySlug[slug] && idx >= 0 && idx < board.length) {
        board[idx] = { slug: slug, items: itemSlugs.slice(0, MAX_ITEMS_PER_UNIT) };
      }
    });
  }

  async function copyToClipboard(text) {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return;
    }
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    document.execCommand('copy');
    document.body.removeChild(ta);
  }
  function showStatus(text, isError) {
    if (!shareStatus) return;
    shareStatus.hidden = false;
    shareStatus.textContent = text || '';
    shareStatus.dataset.error = isError ? 'true' : 'false';
    setTimeout(function () { shareStatus.hidden = true; }, 2200);
  }

  if (resetBtn) {
    resetBtn.addEventListener('click', function () {
      board = new Array(ROWS * COLS).fill(null);
      setArmed(null, null);
      setArmedItem(null, null);
      renderCells();
      renderTraitPanel();
      history.replaceState(null, '', location.pathname);
    });
  }
  if (shareBtn) {
    shareBtn.addEventListener('click', function () {
      copyToClipboard(location.href).then(function () { showStatus(I.shareCopied, false); });
    });
  }
  if (copyGameBtn) {
    // Same encoding the real /compo/ pages' copy button uses (see
    // team_planner_code() in build_site.py): header + 10 slots of
    // 3-hex-digit per-champion codes (blank = "000") + the set mutator.
    // Board order (top-left to bottom-right by hex index) is as good an
    // order as any -- the game's planner doesn't care about slot order,
    // only which champions are in it.
    copyGameBtn.addEventListener('click', function () {
      var placed = board.filter(Boolean);
      if (!placed.length) { showStatus(I.copyGameEmpty, true); return; }
      // Items aren't part of this format at all -- the real in-game Team
      // Planner paste is champions only, confirmed against a live test
      // (see team_planner_code()'s docstring in build_site.py).
      var slots = placed.slice(0, 10).map(function (cellData) {
        var c = champBySlug[cellData.slug];
        return (c && c.planner_code) || '000';
      });
      while (slots.length < 10) slots.push('000');
      var code = plannerHeader + slots.join('') + setMutator;
      copyToClipboard(code).then(function () {
        showStatus(I.copyGameCopied, false);
        if (window.gtag) gtag('event', 'team_builder_copy', {champion_count: placed.length});
      });
    });
  }

  fetch(ROOT + 'assets/data/builder.json').then(function (r) { return r.json(); }).then(function (data) {
    champions = data.champions || [];
    traitDefs = data.traits || [];
    items = data.items || [];
    plannerHeader = data.plannerHeader || plannerHeader;
    setMutator = data.setMutator || '';
    champions.forEach(function (c) { champBySlug[c.slug] = c; });
    items.forEach(function (it) { itemBySlug[it.slug] = it; });
    // No Team Planner codes published for this set yet: the copy would
    // only paste an empty board in game, so the button stays hidden.
    if (copyGameBtn && !champions.some(function (c) { return c.planner_code; })) copyGameBtn.style.display = "none";
    buildPicker();
    buildItemPicker();
    buildBoard();
    loadFromUrl();
    renderCells();
    renderTraitPanel();
  }).catch(function () {});
})();
"""


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "x"


def initials(riot_id: str) -> str:
    """Same convention as the Artifact's initials() -- first two characters
    of the name part (before the #tag), uppercased. A no-op on CJK names,
    same as the Artifact's JS .toUpperCase() on those, so behavior matches."""
    name = (riot_id or "").split("#")[0].strip()
    return (name[:2] or "?").upper()


def player_url_slug(rank: int, riot_id: str) -> str:
    """Rank prefix guarantees uniqueness within a region even when the name
    slugifies to nothing (CJK names collapse to 'x' -- verified on real
    leaderboard data, e.g. dozens of Korean riotIds all slugify to 'x')."""
    name = (riot_id or "").split("#")[0].strip()
    return f"{rank}-{slugify(name)}"


def load(name: str) -> dict:
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def pct(x: float) -> str:
    return f"{round((x or 0) * 100)}%"


def is_complete_item(name: str) -> bool:
    return not name.startswith("Component_")


def is_emblem(name: str) -> bool:
    return "Emblem" in name


def filter_quality(raw_comps: list[dict]) -> list[dict]:
    """Same quality bar the Artifact's export applies to every slice
    (combined, per-region, per-rank) -- keeps only comps with a real tier
    and enough of a real sample to trust."""
    return [
        c for c in raw_comps
        if c.get("tier") != "?"
        and c.get("play_count", 0) >= MIN_PLAY_COUNT
        and c.get("avg_placement", 99) <= MAX_AVG_PLACEMENT
        and len(c.get("core_units") or []) >= MIN_CORE_BOARD_SIZE
        and not all(u.get("cost") == 5 for u in (c.get("core_units") or []))
    ]


def load_comp_archive() -> dict:
    if not COMP_ARCHIVE_PATH.exists():
        return {}
    return json.loads(COMP_ARCHIVE_PATH.read_text(encoding="utf-8"))


def save_comp_archive(archive: dict) -> None:
    COMP_ARCHIVE_PATH.write_text(json.dumps(archive, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")


def build_hors_meta_comps(comps_filtered: list[dict], *,
                          observed_at: str | None = None) -> tuple[list[dict], dict]:
    """"Hors Meta" archive: a comp that qualified for a real /compo/ page in
    a past refresh but doesn't clear filter_quality() this time isn't
    necessarily dead -- a Riot dev API key's 24h TTL means every refresh
    re-samples a bounded slice of matches (never the full history in one
    go), so a real, previously-strong comp can legitimately miss
    MIN_PLAY_COUNT purely on sample luck, not because it stopped working.
    Silently dropping its page would 404 an already-published, possibly
    Google-indexed URL over nothing but that variance.

    data/comp_archive.json (git-tracked, unlike data/output/*.json which is
    gitignored and fully overwritten every refresh) is the persistent memory
    across refreshes: every comp that qualifies gets its full record
    refreshed when source data carries a live observation date, so the
    archive holds each comp's latest-known-good snapshot without treating a
    static-site rebuild as a new observation. `observed_at` is the UTC date
    of the live Riot sampling run that produced the current dataset; it is
    absent for legacy data and --from-cache. Anything in the archive for the CURRENT set
    that doesn't qualify this run becomes a "Hors Meta" comp -- same full
    record, tier overwritten to "HM", carrying its last real tier/date
    alongside so comp.html can be honest about it being archived instead of
    live. Gated on SET_LABEL so a set rotation doesn't resurrect Set 17
    comps forever; TFT sets share no champions/traits/items, so an old
    comp's board wouldn't even render sensibly under a new set's assets.

    Returns (hors_meta_comps, updated_archive) -- the caller renders the
    comps then writes the archive back with save_comp_archive() once the
    build actually succeeds, not before."""
    archive = load_comp_archive()
    live_keys = {c["key"] for c in comps_filtered}

    for c in comps_filtered:
        previous = archive.get(c["key"], {})
        entry = {**previous, **c, "_set": SET_LABEL}
        if observed_at:
            entry["_last_seen"] = observed_at
        elif "_last_seen" in previous:
            entry["_last_seen"] = previous["_last_seen"]
        else:
            entry.pop("_last_seen", None)
        archive[c["key"]] = entry

    hors_meta = []
    for key, entry in archive.items():
        if key in live_keys or entry.get("_set") != SET_LABEL:
            continue
        hm = {**entry, "tier": "HM", "last_known_tier": entry.get("tier"), "is_hors_meta": True}
        hors_meta.append(hm)
    return hors_meta, archive


RANK_WORD = {
    "fr": {"IRON": "Fer", "BRONZE": "Bronze", "SILVER": "Argent", "GOLD": "Or", "PLATINUM": "Platine",
           "EMERALD": "Émeraude", "DIAMOND": "Diamant", "MASTER": "Maître", "GRANDMASTER": "Grand Maître",
           "CHALLENGER": "Challenger"},
    "en": {"IRON": "Iron", "BRONZE": "Bronze", "SILVER": "Silver", "GOLD": "Gold", "PLATINUM": "Platinum",
           "EMERALD": "Emerald", "DIAMOND": "Diamond", "MASTER": "Master", "GRANDMASTER": "Grandmaster",
           "CHALLENGER": "Challenger"},
}


def rank_bracket_label(key: str, lang: str = "fr") -> str:
    """Turns a rank-bracket key (whatever config.RANK_BRACKETS currently
    produces -- broad merged buckets like "IRON_SILVER" today, or individual
    tiers like "PLATINUM" if the pipeline is re-run with the newer 8-bucket
    config) into a readable label, without hardcoding which shape is
    current."""
    if key == "MASTER_PLUS":
        return "Maître+" if lang == "fr" else "Master+"
    words = [RANK_WORD[lang].get(p, p.title()) for p in key.split("_")]
    return "-".join(words)


REGION_SHORT = {"EUW": "EUW", "NA": "NA", "BR": "BR", "KR": "KR"}


REGION_COLOR_VAR = {"EUW": "var(--magenta)", "NA": "var(--cyan)", "BR": "var(--gold)", "KR": "var(--teal)"}
MONTHS = {
    "fr": ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
}


def short_date(iso: str, lang: str = "fr") -> str:
    y, m, d = iso.split("-")
    return f"{d} {MONTHS[lang][int(m) - 1]}" if lang == "fr" else f"{MONTHS[lang][int(m) - 1]} {d}"


def build_elo_chart_svg(snapshots: list[dict], regions: list[str], lang: str = "fr") -> str:
    """Ports the Artifact's eloChartSVG()/renderEloChart(): a real avg-LP-
    over-time line per region, from leaderboard_history.json snapshots --
    grows one point every time the leaderboard gets refreshed, never
    interpolated or faked."""
    W, H, padL, padR, padT, padB = 760, 300, 46, 18, 18, 34
    plot_w, plot_h = W - padL - padR, H - padT - padB
    n = len(snapshots)
    if not snapshots or not regions:
        return f'<div class="empty-state">{translate(lang, "no_leaderboard_chart")}</div>'

    all_values = [s["avgLp"][r] for s in snapshots for r in regions if s.get("avgLp", {}).get(r) is not None]
    if not all_values:
        return f'<div class="empty-state">{translate(lang, "no_lp_data")}</div>'
    y_min, y_max = min(all_values), max(all_values)
    if y_min == y_max:
        y_min -= 10
        y_max += 10
    y_pad = (y_max - y_min) * 0.12
    y_min, y_max = max(0, y_min - y_pad), y_max + y_pad

    def x_for(i: int) -> float:
        return padL + plot_w / 2 if n == 1 else padL + (plot_w * i) / (n - 1)

    def y_for(v: float) -> float:
        return padT + plot_h - ((v - y_min) / (y_max - y_min)) * plot_h

    grid = []
    GRID_STEPS = 4
    for g in range(GRID_STEPS + 1):
        v = y_min + (y_max - y_min) * g / GRID_STEPS
        y = y_for(v)
        grid.append(f'<line x1="{padL}" y1="{y:.1f}" x2="{W - padR}" y2="{y:.1f}" stroke="var(--border)" stroke-width="1" />')
        grid.append(f'<text x="{padL - 8}" y="{y + 3:.1f}" text-anchor="end" font-size="10">{round(v)}</text>')

    x_labels = []
    step = -(-n // 6)  # ceil(n/6)
    for i, s in enumerate(snapshots):
        if n > 1 and i % step != 0 and i != n - 1:
            continue
        x_labels.append(f'<text x="{x_for(i):.1f}" y="{H - padB + 18}" text-anchor="middle" font-size="10">{short_date(s["date"], lang)}</text>')

    defs = []
    lines = []
    for r_idx, region in enumerate(regions):
        pts = [(i, s["avgLp"][region]) for i, s in enumerate(snapshots) if s.get("avgLp", {}).get(region) is not None]
        if not pts:
            continue
        color = REGION_COLOR_VAR[region]
        if len(pts) == 1:
            i, v = pts[0]
            lines.append(f'<circle class="ws-pulse" cx="{x_for(i):.1f}" cy="{y_for(v):.1f}" r="5" fill="none" stroke="{color}" stroke-width="1.5" style="--d:{r_idx * 0.15:.2f}s" />')
            lines.append(f'<circle class="ws-dot" cx="{x_for(i):.1f}" cy="{y_for(v):.1f}" r="5" fill="{color}" stroke="var(--bg)" stroke-width="2" style="--d:{r_idx * 0.15:.2f}s"><title>{region} · {round(v)} LP · {short_date(snapshots[i]["date"], lang)}</title></circle>')
        else:
            d = " ".join(f'{"M" if idx == 0 else "L"}{x_for(i):.1f},{y_for(v):.1f}' for idx, (i, v) in enumerate(pts))
            base_y = padT + plot_h
            area_d = f'{d} L{x_for(pts[-1][0]):.1f},{base_y:.1f} L{x_for(pts[0][0]):.1f},{base_y:.1f} Z'
            defs.append(f'<linearGradient id="wsg-{region}" x1="0" y1="0" x2="0" y2="1">'
                        f'<stop offset="0" stop-color="{color}" stop-opacity="0.30" /><stop offset="1" stop-color="{color}" stop-opacity="0" /></linearGradient>')
            delay = f'--d:{r_idx * 0.15:.2f}s'
            lines.append(f'<path class="ws-area" d="{area_d}" fill="url(#wsg-{region})" style="{delay}" />')
            lines.append(f'<path class="ws-line" pathLength="1" d="{d}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" style="{delay}" />')
            for i, v in pts:
                lines.append(f'<circle class="ws-dot" cx="{x_for(i):.1f}" cy="{y_for(v):.1f}" r="3.5" fill="{color}" style="{delay}"><title>{region} · {round(v)} LP · {short_date(snapshots[i]["date"], lang)}</title></circle>')

    return (f'<svg class="ws-chart-svg" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img">'
            f'<defs>{"".join(defs)}</defs>'
            + "".join(grid) + "".join(x_labels) + "".join(lines) + "</svg>")


def build_area_chart_payload(snapshots: list[dict], regions: list[str]) -> dict | None:
    """Data for the Bklit AreaChart island (charts-ui/, mounted by
    assets/js/bm-charts.js) -- same avg-LP snapshots as build_elo_chart_svg,
    which stays in the page as the no-JS / single-point fallback. Only
    snapshots where every plotted region has a value are kept, so a series
    never has to be interpolated. None below 2 usable points."""
    rows = []
    for s in snapshots:
        avg = s.get("avgLp", {})
        if regions and all(avg.get(r) is not None for r in regions):
            rows.append({"date": s["date"], **{r: avg[r] for r in regions}})
    if len(rows) < 2:
        return None
    return {"series": [{"key": r, "label": REGION_SHORT.get(r, r), "color": REGION_COLOR_VAR[r]} for r in regions],
            "data": rows}


def build_comp_sparkline(history: list[dict]) -> dict | None:
    """A tiny inline trend chart for a comp's own /compo/<slug>/ page: avg
    placement across the same comp_history.json snapshots that already back
    /tendances/ and each row's up/down trend badge (see trend_for() above).
    A 2-point history reduces to exactly what the badge's single delta
    already shows, so this only adds anything from 3 points on. Returns
    None below that -- the caller skips rendering rather than showing a
    flat two-dot line that looks like a chart but isn't one.

    Lower avgPlacement is better, and SVG y grows downward, so mapping the
    value straight to y (no inversion) already draws "improving" as an
    upward-sloping line -- the intuitive reading for a stat where down is
    actually good needs no special-casing here."""
    if len(history) < 3:
        return None
    values = [h["avgPlacement"] for h in history]
    W, H, pad = 200, 48, 4
    y_min, y_max = min(values), max(values)
    if y_min == y_max:
        y_min, y_max = y_min - 0.5, y_max + 0.5
    y_pad = (y_max - y_min) * 0.15
    y_min, y_max = y_min - y_pad, y_max + y_pad
    n = len(values)

    def x_for(i: int) -> float:
        return pad + (W - 2 * pad) * i / (n - 1)

    def y_for(v: float) -> float:
        return pad + (H - 2 * pad) * (v - y_min) / (y_max - y_min)

    pts = [(x_for(i), y_for(v)) for i, v in enumerate(values)]
    line_d = " ".join(f'{"M" if i == 0 else "L"}{x:.1f},{y:.1f}' for i, (x, y) in enumerate(pts))
    area_d = f'{line_d} L{pts[-1][0]:.1f},{H - pad} L{pts[0][0]:.1f},{H - pad} Z'
    last_x, last_y = pts[-1]

    delta = values[0] - values[-1]  # positive = placement improved (dropped) over the window
    direction = "stable" if abs(delta) < 0.3 else ("up" if delta > 0 else "down")

    svg = (f'<svg class="sparkline-svg" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg">'
           f'<path class="sparkline-area" d="{area_d}" />'
           f'<path class="sparkline-line" pathLength="1" d="{line_d}" />'
           f'<circle class="sparkline-dot" cx="{last_x:.1f}" cy="{last_y:.1f}" r="3.5" />'
           f'</svg>')
    return {"svg": svg, "direction": direction}


# ---------------------------------------------------------------------------
# i18n: FR (default, root URLs) / EN (/en/ prefix, real separate pages with
# hreflang alternates -- not a client-side toggle, since the whole point of
# this rebuild over the Artifact is real per-page SEO in each language).
# `t` is registered once as a Jinja global (see env.globals below) so every
# template and macro can call it directly as t(lang, 'key', ...args) without
# threading a bound closure through every render() call.
# ---------------------------------------------------------------------------
I18N: dict[str, dict] = {
    "fr": {
        "breadcrumb_home": "Accueil",
        "nav_tierlists": "Tier List TFT",
        "nav_comps": "Compo List", "nav_champions": "Champion List", "nav_patchnotes": "Patch Notes", "nav_leaderboard": "Leaderboard",
        "nav_metascope": "Analyse ton profil",
        "nav_builder": "Team Builder",
        "nav_games": "Jeux",
        "nav_league": "League of Legends",
        "league_tools_soon": "Outils LoL — bientôt",
        "nav_lol_items": "Objet", "nav_lol_champions": "Champion", "nav_lol_runes": "Runes", "nav_lol_tier_list": "Tier List",
        "nav_lol_compare": "Comparateur de profil",
        "nav_discord": "Alertes Discord",
        "discord_page_title": "Recevoir les mises à jour sur Discord",
        "discord_intro": "Branche ton propre serveur Discord pour recevoir automatiquement les prochaines alertes BrokenMeta pour Teamfight Tactics et League of Legends (nouveaux patchs, plus grosses hausses et chutes, changements de tier, top comps) -- dès qu'une alerte est publiée, elle arrive directement chez toi. Aucun compte, aucun bot à inviter : juste un webhook.",
        "discord_games_label": "Quelles alertes veux-tu recevoir ?",
        "discord_game_tft": "Teamfight Tactics (top comps, tendances, patchs)",
        "discord_game_lol": "League of Legends (hausses et chutes de champions, changements de tier, patchs)",
        "discord_error_no_game": "Choisis au moins un jeu.",
        "discord_how_title": "Comment créer un webhook Discord",
        "discord_how_step1": "Dans Discord, va dans les paramètres du salon où tu veux recevoir les mises à jour.",
        "discord_how_step2": "Intégrations → Webhooks → Nouveau webhook.",
        "discord_how_step3": "Clique sur « Copier l'URL du webhook », puis colle-la ci-dessous.",
        "discord_form_placeholder": "https://discord.com/api/webhooks/…",
        "discord_subscribe_button": "S'abonner",
        "discord_unsubscribe_button": "Se désabonner",
        "discord_success_subscribed": "C'est fait ! Un message de bienvenue vient d'arriver sur ton salon Discord.",
        "discord_success_unsubscribed": "Désabonné. Tu ne recevras plus les digests sur ce webhook.",
        "discord_error_invalid": "Cette URL ne ressemble pas à un webhook Discord valide.",
        "discord_error_generic": "Une erreur est survenue -- vérifie l'URL et réessaie.",
        "discord_privacy_note": "On stocke uniquement l'URL de ton webhook et les jeux que tu as cochés, rien d'autre (pas d'IP, pas de cookie, pas de compte). Pour changer ton choix, recolle la même URL et abonne-toi à nouveau ; pour te désabonner, recolle-la et clique sur « Se désabonner ».",
        "discord_see_alerts": "Recevoir ces alertes sur Discord →",
        "builder_title": "Team Builder — Teamfight Tactics Set 19",
        "builder_desc": "Compose librement ta comp TFT Set 19 sur un vrai plateau hexagonal : place tes champions, suis tes synergies de familles en direct, et partage le résultat par lien.",
        "builder_h1": "Team Builder",
        "builder_intro": "Place des champions sur le plateau pour voir tes synergies de familles se calculer en direct.",
        "builder_search_placeholder": "Rechercher un champion…",
        "builder_reset": "Réinitialiser",
        "builder_share": "Copier le lien de partage",
        "builder_share_copied": "Lien copié !",
        "builder_copy_game": "Copier pour le jeu",
        "builder_copy_game_copied": "Copié ! (colle-le dans le Team Planner du jeu)",
        "builder_copy_game_empty": "Place au moins un champion avant de copier.",
        "builder_empty_hint": "Le plateau est vide — clique un champion ci-dessus puis une case pour le placer.",
        "builder_traits_title": "Familles",
        "builder_no_traits": "Aucune synergie active pour l'instant.",
        "builder_items_title": "Objets",
        "builder_items_hint": "Clique un objet puis clique un champion posé pour l'équiper. Reclique un objet déjà équipé pour le retirer.",
        "builder_item_search_placeholder": "Chercher un objet...",
        "builder_item_slots_full": "3 objets max par champion.",
        "builder_next_at": lambda n: f"prochain palier à {n}",
        "overlay_cta_title": "L'overlay Overwolf est en cours de développement, pas encore disponible au téléchargement.",
        "overlay_cta_soon": "Bientôt",
        "footer_generated": lambda date, s: f"Généré le {date} · Set {s}",
        "footer_disclaimer": "BrokenMeta.gg n'est pas approuvé par Riot Games et ne reflète pas les opinions de Riot Games ou de quiconque impliqué officiellement dans la production ou la gestion des propriétés de Riot Games. Riot Games et toutes les propriétés associées sont des marques commerciales ou déposées de Riot Games, Inc. BrokenMeta.gg a été créé selon la politique « Legal Jibber Jabber » de Riot Games, avec des ressources appartenant à Riot Games. Riot Games ne cautionne ni ne parraine ce projet.",
        "footer_nav_title": "Navigation", "footer_about_title": "À propos",
        "nav_privacy": "Confidentialité", "nav_terms": "CGU", "nav_methodology": "Méthodologie",
        "lbl_region": "Région", "lbl_rank": "Rang", "lbl_tier": "Tier", "lbl_type": "Type",
        "region_all": "Toutes", "rank_all": "Tous rangs", "tier_all": "Tout",
        "rank_filter_n_selected": lambda n: f"{n} rangs sélectionnés",
        "rank_filter_apply": "Appliquer",
        "rank_filter_none": "Sélectionne au moins un rang",
        "placement_label": "Placement", "top4_label": "Top 4", "contest_label": "Contest.",
        "level_badge": lambda n: f"Niveau {n}",
        "home_intro": lambda n, m: f"{n} compositions {SET_LABEL} calculées à partir de {m} parties classées réelles, collectées via l'API officielle de Riot (Match-V1). Aucune donnée inventée ou estimée : chaque statistique vient d'un vrai match.",
        "faq_best_comp_q": f"Quelle est la meilleure comp {SET_LABEL} en ce moment ?",
        "faq_best_comp_a": lambda label, tier, placement, top4, matches: f"D'après {matches} vraies parties classées analysées, la meilleure comp {SET_LABEL} en ce moment est {label} (Tier {tier}), avec un placement moyen de {placement} et {top4} de top 4.",
        "faq_comp_tier_q": lambda label: f"Quel tier a {label} sur {SET_LABEL} ?",
        "faq_comp_tier_a": lambda label, tier, placement, top4, matches: f"{label} est actuellement Tier {tier} sur {SET_LABEL}, avec un placement moyen de {placement} et {top4} de top 4 sur {matches} vraies parties classées analysées.",
        "scope_intro": lambda n, suffix: f"{n} compositions {SET_LABEL}{suffix} classées, triées par taux de top 4 puis placement moyen. Données réelles issues de l'API Riot Match-V1.",
        "tier_scope_intro": lambda n, tier, suffix: f"{n} compositions {SET_LABEL} classées Tier {tier}{suffix}, triées par taux de top 4 puis placement moyen.",
        "see_full_tier": lambda n, tier: f"Voir les {n} compos Tier {tier} →",
        "tier_word": "Tier",
        # Hors Meta (see build_hors_meta_comps in build_site.py): a comp that
        # qualified for a real page in a past refresh but missed the quality
        # bar this time purely on live-sample luck, kept archived instead of
        # 404ing.
        "tier_hors_meta": "Hors Meta",
        "see_full_hors_meta": lambda n: f"Voir les {n} compos Hors Meta →",
        "hors_meta_scope_intro": lambda n, suffix: f"{n} compositions {SET_LABEL}{suffix} anciennement classées, gardées ici pour référence : elles ne recueillent plus assez de parties récentes pour rester classées activement, mais restent consultables.",
        "hors_meta_note": lambda tier, date: f"Cette compo était Tier {tier} lors d'un précédent calcul (dernière fois vue le {date}), mais ne recueille plus assez de parties récentes pour être classée activement ce cycle-ci. Elle reste consultable pour référence.",
        "type_all": "Tout type",
        "search_placeholder": "Rechercher une comp, un carry, un champion…",
        "empty_no_comp_filter": "Aucune comp ne correspond à ce filtre.",
        "empty_no_comp_search": lambda q: f"Aucune comp ne correspond à « {q} ».",
        "view_full_sheet": "Voir la fiche complète →",
        "copy_comp_title": "Copier la compo pour le Team Planner du jeu — expérimental, champions seulement (pas les objets).",
        "copy_comp_aria": "Copier la compo", "copied_title": "Copié ! (champions seulement, pas les objets)", "copy_failed_title": "Échec de la copie",
        "fav_add_title": "Ajouter aux favoris", "fav_remove_title": "Retirer des favoris",
        "nav_favorites": "Mes favoris",
        "favorites_title": "Mes favoris — Teamfight Tactics Set 19",
        "favorites_intro": "Les comps que tu as sauvegardées, gardées uniquement dans ce navigateur (aucun compte, aucun serveur).",
        "favorites_empty": "Aucune comp sauvegardée pour l'instant. Clique sur l'étoile ★ d'une comp pour l'ajouter ici.",
        "favorites_promo_hint": "Ajoute des comps à tes favoris avec l'étoile",
        "favorites_promo_button": "Retrouver mes favoris",
        "recently_viewed_title": "Vus récemment",
        "recently_viewed_empty": "Aucune comp consultée pour l'instant sur ce navigateur.",
        "recently_viewed_clear": "Vider l'historique",
        "lol_favorites_title": "Profils League favoris",
        "lol_favorites_empty": "Aucun profil League sauvegardé pour l'instant. Clique sur l'étoile ★ à côté d'un pseudo sur sa fiche pour l'ajouter ici.",
        "lol_recent_searches_title": "Recherches League récentes",
        "lol_recent_searches_empty": "Aucune recherche League pour l'instant sur ce navigateur.",
        "full_composition_title": "Composition complète",
        "item_combos_title": "Combinaisons d'objets — persos principaux (top 10)",
        "combo_col_header": "Combinaison", "avg_placement_col": "Placement moyen",
        "no_main_carries": "Pas assez de données pour dégager des persos principaux sur cette comp.",
        "top_ladders_title": "Joué dans le TOP ladders",
        "no_ladder_sightings": "Aucun joueur du leaderboard n'a joué cette compo dans les 10 dernières parties observées.",
        "placement_colon": lambda p: f"Placement : {p}",
        "matchups_vs_title": "Match-up vs", "vs_word": "vs",
        "encounters_count": lambda n: f"{n} rencontres",
        "not_enough_shared_lobby_comp": "Pas assez de rencontres en lobby partagée pour cette comp dans cet échantillon.",
        "gameplan_title": "Plan de jeu",
        "gameplan_disclaimer": "Ces chiffres supposent un joueur seul, sans contestation par les autres joueurs de la partie. Une contestation réelle sur ces champions peut rendre ces estimations optimistes.",
        "gameplan_fr_only": "Le détail de chaque étape est pour l'instant généré uniquement en français.",
        "board_variants_title": "Variantes de board",
        "not_enough_variants": "Pas assez de parties pour dégager des variantes fiables de cette comp.",
        "baseline_tag": "Référence", "share_of_games": lambda p: f"{p} des parties", "avg_placement_inline": "placement moyen",
        "board_variants_note": "Versions réelles du board final de cette comp : quel groupe exact de champions apparaît ensemble, à quelle fréquence, et le placement moyen de ces parties. Pas un historique de partie (Riot n'expose que le board de fin de partie, jamais son évolution) : une comparaison de builds, pas un chemin dans le temps.",
        "board_addons_title": "Compléments de board (9e/10e unité)",
        "no_base_board_data": "Pas assez de données pour dégager un board de base fiable sur cette comp.",
        "base_board_label": lambda n: f"Board de base — {n} unités",
        "not_enough_exact_board": "Pas assez de parties avec exactement ce board, sans ajout",
        "games_count": lambda n: f"{n} partie{'s' if n > 1 else ''}",
        "plus_one_title": lambda n: f"+1 unité ({n} au total)", "plus_two_title": lambda n: f"+2 unités ({n} au total)",
        "not_enough_extra_unit": "Pas assez de parties avec une unité en plus pour dégager un signal fiable.",
        "board_addons_note": 'Le board principal ci-dessus s\'arrête à 9 unités : atteindre un 10e emplacement demande le niveau 10, qui à lui seul corrèle déjà fortement avec un bon placement. Ci-dessous, le placement moyen des parties ayant ce board de base <b style="color:var(--cream)">plus</b> une ou deux unités en plus, présenté comme une corrélation à interpréter, pas une recommandation causale.',
        "incomplete_attempts_title": "Tentatives incomplètes regroupées ici",
        "units_word": lambda n: f"{n} unités",
        "similar_variants_note": "Ces compos partagent un sous-ensemble strict des unités ci-dessus (jamais d'unité en plus) — des tentatives probables de cette même comp, arrêtées en cours de route plutôt que des archétypes distincts.",
        "augments_title": "Chemin d'augments",
        "augments_note": '<b>Donnée indisponible.</b> L\'API Riot ne renseigne pas le champ des augments pour ce set — vérifié directement sur l\'échantillon collecté (le champ "augments" n\'apparaît même pas dans la réponse, sur 23 000+ participants réels examinés). Le champ existe bien dans le schéma officiel et fonctionnait sur d\'anciens sets, donc ce n\'est probablement pas définitif — cette section s\'activera automatiquement dès qu\'il se remplit à nouveau.',
        "champions_title": "Champions — Teamfight Tactics Set 19",
        "champ_list_title": "Liste des champions", "th_rank": "Rang", "th_champion": "Champion",
        "th_playrate": "Popularité", "th_avgplacement": "Placement moyen", "th_top4": "Top 4",
        "th_avgstar": "Étoile moyenne", "th_commonitems": "Objets fréquents",
        "tt_common_items": lambda items: f"Objets fréquents : {items}",
        "champ_unranked_note": 'Les champions marqués <b style="color:var(--cream)">?</b> n\'ont pas encore assez de parties observées dans cet échantillon pour un rang fiable — ils restent affichés avec leurs stats brutes.',
        "nav_items": "Item List",
        "items_title": "Tier List Objets — Teamfight Tactics Set 19",
        "items_intro": "Tous les objets finis de TFT Set 19, classés S/A/B/C par placement moyen réel sur toutes les parties où ils ont été portés — toutes compositions confondues, pas juste une combo précise.",
        "th_item": "Objet", "th_winrate": "Winrate", "th_bestchampions": "Meilleurs champions",
        "items_unranked_note": "Seuls les objets finis (2 composants ou emblème) avec au moins 100 parties observées sont classés ici ; les consommables (potions) et objets trop rares ne sont pas inclus.",
        "nav_trends": "Tendances",
        "trends_title": "Tendances — Teamfight Tactics Set 19",
        "trends_intro": lambda prev, latest: f"Écarts de placement moyen entre le calcul du {prev} et celui du {latest} — comps déjà classées dans les deux, données réelles.",
        "trends_risers": "▲ Plus fortes progressions",
        "trends_fallers": "▼ Plus grosses chutes",
        "trends_none": "Aucun mouvement significatif sur cette période.",
        "trends_no_history": "Pas encore assez d'historique pour calculer des tendances — reviens après le prochain refresh de données.",
        "nav_lol_trends": "Tendances",
        "lol_trends_title": "Tendances — League of Legends",
        "lol_trends_desc": "Les champions et rôles dont le winrate progresse ou chute le plus depuis le dernier calcul, sur données réelles collectées via l'API Riot.",
        "lol_trends_intro": lambda prev, latest: f"Écarts de winrate entre la collecte du {prev} et celle du {latest} — champion+rôle avec au moins 100 parties dans les deux, données réelles.",
        "lol_trends_risers": "▲ Plus fortes progressions",
        "lol_trends_fallers": "▼ Plus grosses chutes",
        "lol_trends_none": "Aucun mouvement significatif sur cette période.",
        "lol_trends_no_history": "Pas encore assez d'historique pour calculer des tendances — reviens après la prochaine collecte de parties.",
        "nav_changelog": "Changements de tier",
        "changelog_title": "Changements de tier — Teamfight Tactics Set 19",
        "changelog_intro": lambda prev, latest: f"Chaque comp dont la lettre de tier a changé entre le calcul du {prev} et celui du {latest} — un changement de tier visible sur toutes les pages du site, pas juste un écart de placement.",
        "changelog_promotions": "▲ Montées de tier",
        "changelog_demotions": "▼ Descentes de tier",
        "changelog_none": "Aucun changement de tier sur cette période.",
        "changelog_no_history": "Pas encore assez d'historique pour calculer les changements de tier — reviens après le prochain refresh de données.",
        "nav_counters": "Contres",
        "nav_tools": "Outils",
        "nav_meta": "Méta",
        "counters_title": "Chercheur de contres — Teamfight Tactics Set 19",
        "counters_intro": "Cherche une comp pour voir, sur données réelles de rencontres en jeu, quelles compositions la contrent et lesquelles elle contre.",
        "counters_search_placeholder": "Rechercher une comp…",
        "counters_empty_state": "Tape le nom d'une comp ci-dessus pour voir ses contres.",
        "counters_against_title": "▼ La contrent",
        "counters_for_title": "▲ Elle contre",
        "confidence_high": "Élevée", "confidence_medium": "Moyenne", "confidence_low": "Faible",
        "confidence_note": lambda level, n: f"Confiance de l'échantillon : {level} ({n} parties).",
        "methodology_link_text": "Voir comment c'est calculé →",
        "sparkline_tooltip": "Placement moyen dans le temps",
        "nav_sleepers": "Pépites cachées",
        "sleepers_title": "Pépites cachées — Teamfight Tactics Set 19",
        "sleepers_intro": "Les champions et compos les plus performants malgré un faible taux de sélection ce cycle-ci -- de vraies pépites que peu de joueurs exploitent encore. Seuil basé sur la médiane réelle du cycle, pas un pourcentage fixe.",
        "sleepers_champions_title": "Champions sous-cotés",
        "sleepers_comps_title": "Compos sous-cotées",
        "nav_combos": "Combos d'objets",
        "combos_title": "Tier List Combos d'Objets — Teamfight Tactics Set 19",
        "combos_intro": "Les meilleures combinaisons de 3 objets finis, tous champions confondus, classées S/A/B/C par placement moyen réel.",
        "th_combo": "Combo", "th_games": "Parties",
        "combos_note": "Top 60 combos sur au moins 100 parties observées. Une combinaison peut apparaître sur plusieurs champions différents ; les chiffres cumulent toutes les parties où elle a été construite, peu importe qui la portait.",
        "site_search_placeholder": "Rechercher un champion, un objet, une comp…",
        "best_items_title": "Meilleurs objets",
        "no_combo_data": "Pas assez de données de combinaisons pour ce champion dans cet échantillon.",
        "games_col": "Parties", "winrate_col": "Winrate",
        "compositions_title": "Compositions",
        "champ_not_in_comp": "Ce champion n'apparaît dans aucune comp classée de cet échantillon.",
        "balance_history_title": "Historique d'équilibrage",
        "back_to_leaderboard": "← Retour au leaderboard",
        "leaderboard_title": "Leaderboard — Teamfight Tactics Set 19",
        "th_player": "Joueur", "th_tier": "Palier", "th_form": "Forme (5 dernières)", "th_record": "Bilan",
        "hot_streak_title": "Série en cours",
        "lb_note": 'Classement réel (League-v1, Challenger complété par Grandmaster/Master si le serveur en a moins de 100), trié par LP. TFT n\'a pas de victoire/défaite au sens strict : <b style="color:var(--good)">W</b> = top 4 sur la partie, <b style="color:var(--warn)">L</b> = 5ᵉ-8ᵉ — une convention d\'affichage, pas une donnée Riot.',
        "player_page_desc": lambda riot_id, region: f"Profil réel de {riot_id} sur le leaderboard {region} de Teamfight Tactics Set 19 : LP, palier, winrate et 10 dernières parties classées, via l'API officielle de Riot.",
        "region_rank_of": lambda region, rank: f"{region} · Rang #{rank}",
        "record_label": "Bilan", "record_wl": lambda w, l: f"{w}W / {l}L", "winrate_label": "Winrate",
        "last10_games_title": "10 dernières parties classées",
        "no_recent_games": "Pas de partie récente enregistrée pour ce joueur.",
        "ms_stats_title": "Statistiques", "ms_regional_rank": "Rang régional",
        "ms_habits_title": "Habitudes de jeu", "ms_reroll_lover": "Adepte du reroll",
        "ms_top_played": "Compos favorites", "ms_no_habits": "Pas assez de parties récentes pour dégager une habitude de jeu.",
        "ms_analyze_hint": "Clique sur « Analyser la partie » pour voir en détail ce qui a bien (ou moins bien) marché dans une de ces parties.",
        "ms_analyze_button": "Analyser la partie",
        # Was riot_id only -- every one of a tracked player's ~10 match
        # pages shared byte-for-byte the same title (confirmed live: 100%
        # of match pages shared a title with another). Placement + comp
        # make each match's title/description genuinely distinct from a
        # player's other matches (SEO audit, 2026-09-07).
        "ms_analysis_of": lambda riot_id, placement, comp: f"Analyse de partie — {riot_id} : Top {placement}, {comp}",
        "ms_analysis_desc": lambda riot_id, comp, placement, level: (
            f"Partie classée réelle de {riot_id} sur {comp}, terminée Top {placement}"
            + (f" (niveau {level})" if level else "")
            + " : comparaison aux moyennes de la comp, qualité du build, adversaires rencontrés — via l'API officielle de Riot."
        ),
        "ms_back_to_profile": lambda riot_id: f"← Retour au profil de {riot_id}",
        "ms_level_label": "Niveau", "ms_gold_left_label": "Or restant",
        "ms_your_board_title": "Ton board en fin de partie",
        "ms_insights_title": "Ce qui a marché (ou non)",
        "ms_insights_fr_only": "Ces observations sont pour l'instant générées uniquement en français.",
        "ms_no_insights": "Pas assez de données pour comparer cette partie à des moyennes fiables.",
        "ms_lobby_title": "Classement de la partie",
        "ms_counter_tag": "Contre ta compo",
        "ms_no_lobby": "Détail des adversaires indisponible pour cette partie.",
        "ms_page_intro": "Entre ton Riot ID pour voir ton profil réel — LP, placement moyen, habitudes de jeu — et analyser en détail une de tes parties récentes : ce qui a bien (ou moins bien) marché, et si des adversaires contraient ta compo.",
        "ms_riotid_placeholder": "Pseudo#TAG",
        "ms_search_button": "Voir mon profil",
        "ms_loading": "Recherche en cours…",
        "ms_back_button": "← Retour au profil",
        "ms_winrate_unavailable": "Palier non classé pour l'instant.",
        "ms_profile_of": lambda riot_id: f"Profil de {riot_id}",
        "worldstat_title": "World Stat — Teamfight Tactics Set 19",
        "worldstat_elo_title": "Élo moyen du top 100 par région",
        "no_leaderboard_chart": "Pas encore de relevé de classement pour construire la courbe.",
        "no_lp_data": "Pas encore de donnée de LP moyen.",
        "worldstat_single_point_note": "Premier relevé — un seul point par région pour l'instant. La courbe se construira au fil des prochains rafraîchissements du classement.",
        "worldstat_top10_title": "Top 10 par région — palier & winrate",
        "not_enough_ranked_players": "Pas assez de joueurs classés.",
        "worldstat_topcomps_title": "Compos les plus jouées par le top 10",
        "not_enough_recent_top10": "Pas assez de parties récentes chez le top 10.",
        "patch_notes_title": "Patch Notes — Teamfight Tactics Set 19",
        "patch_notes_title_dynamic": lambda v: f"Patch TFT {v} : notes de patch Set 19 résumées",
        "patch_last_updated": lambda v, d: f"Dernier patch couvert : {v} ({d}).",
        "patch_banner": 'Riot ne publie pas les patch notes TFT via une API — seulement en articles sur son site officiel, et pas toujours pour les petits correctifs d\'équilibrage entre deux patchs. Voici une sélection résumée à la main des derniers patchs ; chaque carte renvoie vers l\'article complet, sur <a href="https://teamfighttactics.leagueoflegends.com/en-us/news/" target="_blank" rel="noopener">teamfighttactics.leagueoflegends.com</a> quand Riot en a publié un, sinon vers une source communautaire de référence.',
        "patch_word": "Patch", "read_full_article": "Lire l'article complet →",
        "nav_glossary": "Glossaire",
        "nav_glossary_champions": "Champions", "nav_glossary_families": "Familles",
        "nav_glossary_augments": "Augments", "nav_glossary_items": "Objets",
        "glossary_title": f"Glossaire {SET_LABEL}",
        "glossary_desc": f"Glossaire complet {SET_LABEL} : tous les champions, familles, augments et objets, avec leurs effets réels.",
        "glossary_intro": "Référence complète du set : champions, familles, augments et objets, avec leurs vraies fiches (effets, composants, synergies).",
        "glossary_count": lambda n: f"{n} entrées",
        "glossary_champions_hub_desc": "Tous les champions du set, avec accès direct à leur fiche complète.",
        "glossary_families_hub_desc": "Toutes les familles (traits) : comment elles fonctionnent, qui en fait partie, quelles comps s'appuient dessus.",
        "glossary_augments_hub_desc": "Tous les augments du set, triés par rareté (Argent, Or, Prismatique).",
        "glossary_items_hub_desc": "Tous les objets complets du set, leurs composants et les champions qui en tirent le meilleur parti.",
        "glossary_champions_title": f"Champions — Glossaire {SET_LABEL}",
        "glossary_champions_desc": f"Liste illustrée de tous les champions {SET_LABEL} classés, avec accès direct à la fiche de chacun.",
        "glossary_champions_intro": "Clique un champion pour voir sa fiche complète (objets, compositions, historique d'équilibrage).",
        "glossary_families_title": f"Familles — Glossaire {SET_LABEL}",
        "glossary_families_desc": f"Toutes les familles (traits) de {SET_LABEL} : paliers, champions membres, compositions basées dessus.",
        "glossary_families_intro": "Clique une famille pour voir comment elle fonctionne, ses champions membres, et les comps qui s'appuient dessus.",
        "family_detail_desc": lambda name: f"Famille {name} sur {SET_LABEL} : comment elle fonctionne, ses champions membres, et les compositions réelles construites autour d'elle.",
        "family_h1_dynamic": lambda name: f"Compo {name} {SET_LABEL} : synergie et meilleures compositions",
        "family_breakpoints_title": "Paliers de la famille",
        "family_breakpoint_fallback": lambda n: f"({n}) Palier actif.",
        "family_members_title": "Champions de la famille",
        "family_no_members": "Aucun champion trouvé pour cette famille.",
        "family_comps_title": "Compositions basées sur cette famille",
        "family_no_comps": "Aucune comp classée n'est actuellement construite autour de cette famille dans cet échantillon.",
        "glossary_augments_title": f"Augments — Glossaire {SET_LABEL}",
        "glossary_augments_desc": f"Tous les augments {SET_LABEL}, triés par rareté (Argent, Or, Prismatique), avec leur effet réel.",
        "glossary_augments_intro": 'Riot ne publie pas quel augment un joueur a pris via l\'API Match-V1 pour ce set (voir la note sur les fiches de comp) — cette liste est donc une référence statique, sans statistique de pick rate ou de winrate.',
        "augment_tier_silver": "Argent", "augment_tier_gold": "Or", "augment_tier_prismatic": "Prismatique", "augment_tier_unknown": "Rareté pas encore publiée",
        "glossary_items_title": f"Objets — Glossaire {SET_LABEL}",
        "glossary_items_desc": f"Tous les objets complets {SET_LABEL}, leurs composants et les champions qui en tirent le meilleur winrate.",
        "glossary_items_intro": "Survole une icône pour voir ses composants. Clique un objet pour voir sa fiche complète.",
        "item_detail_desc": lambda name: f"{name} sur {SET_LABEL} : effet, composants nécessaires, et les champions avec le meilleur winrate en le portant.",
        "item_composition_title": "Composants nécessaires",
        "item_top_champions_title": "Champions avec un fort winrate sur cet objet",
        "item_no_champion_data": "Pas assez de parties observées avec cet objet pour dégager des champions fiables.",

        # ---- Glossaire League of Legends (objets + champions) -- données
        # réelles Data Dragon (Riot), pas de pipeline de collecte à grande
        # échelle côté LoL pour l'instant (contrairement au TFT), voir
        # lol_champ_roles_pending. ----
        "lol_glossary_items_title": "Objets — Glossaire League of Legends",
        "lol_glossary_items_desc": "Tous les objets achetables de League of Legends sur Faille de l'invocateur : coût, statistiques et composants requis pour les fabriquer.",
        "lol_glossary_items_intro": "Survole une icône pour un aperçu. Clique un objet pour voir sa fiche complète (statistiques, coût, composants).",
        "lol_item_detail_desc": lambda name: f"{name} sur League of Legends : statistiques, coût et composants nécessaires pour le fabriquer.",
        "lol_item_stats_title": "Statistiques",
        "lol_item_cost_title": "Coût",
        "lol_item_cost_base": "Coût de base", "lol_item_cost_total": "Coût total", "lol_item_cost_sell": "Prix de revente",
        "lol_item_composition_title": "Composants nécessaires",
        "lol_item_no_composition": "Objet de base -- ne nécessite aucun composant.",
        "lol_item_builds_into_title": "Se transforme en",
        "lol_glossary_champions_title": "Champions — Glossaire League of Legends",
        "lol_glossary_champions_desc": "Tous les champions de League of Legends, avec leur histoire, leur classe et leurs statistiques de base réelles.",
        "lol_glossary_champions_intro": "Clique un champion pour voir sa fiche complète (histoire, classe, statistiques).",
        "lol_champ_detail_desc": lambda name, title: f"{name}, {title} -- histoire, classe et statistiques de base réelles sur League of Legends.",
        "lol_champ_lore_title": "Histoire",
        "lol_champ_class_title": "Classe",
        "lol_champ_difficulty_title": "Profil de difficulté",
        "lol_champ_attack_label": "Attaque", "lol_champ_defense_label": "Défense", "lol_champ_magic_label": "Magie", "lol_champ_difficulty_label": "Difficulté",
        "lol_champ_base_stats_title": "Statistiques de base (niveau 1)",
        "lol_champ_stat_hp": "Points de vie", "lol_champ_stat_hpregen": "Régén. PV (/5s)", "lol_champ_stat_mp": "Ressource",
        "lol_champ_stat_armor": "Armure", "lol_champ_stat_spellblock": "Résistance magique", "lol_champ_stat_attackdamage": "Dégâts d'attaque",
        "lol_champ_stat_attackspeed": "Vitesse d'attaque", "lol_champ_stat_movespeed": "Vitesse de déplacement", "lol_champ_stat_attackrange": "Portée",
        "lol_champ_roles_title": "Répartition par rôle",
        "lol_champ_roles_soon_badge": "En développement",
        "lol_champ_roles_real_note": "Taux de pick réels (parmi les parties classées Or à Challenger collectées sur EUW/NA/BR/KR) et winrate réel, à partir d'un échantillon encore modeste -- pas encore à l'échelle du tracker de compositions TFT de ce site. Un rôle sans assez de parties observées n'apparaît pas ici.",
        "lol_champ_roles_pending": "Bientôt : taux de pick et de victoire réels par rôle (Top/Jungle/Mid/ADC/Support) -- nécessite une collecte de parties League à grande échelle, sur le même principe que le tracker de compositions TFT de ce site, pas encore mise en place pour League of Legends. Aucun chiffre inventé en attendant.",
        "lol_champ_items_title": "Objets les plus construits",
        "lol_champ_items_note": "Taux de pick et winrate réels parmi les parties collectées, tous rôles confondus.",
        "lol_champ_items_empty": "Pas encore assez de parties observées avec un objet sur ce champion.",
        "lol_champ_matchups_title": "Contres en lane",
        "lol_champ_matchups_note": "Winrate réel face à chaque adversaire de lane rencontré dans les parties collectées -- un adversaire non listé n'a pas encore assez de parties observées.",
        "lol_champ_matchups_empty": "Pas encore assez de parties observées face à un adversaire de lane sur ce champion.",
        "lol_champ_matchups_see_all": "Voir tous les contres",
        "th_role": "Rôle",
        "lol_counters_title": lambda name: f"Contres de {name} — League of Legends",
        "lol_counters_desc": lambda name: f"Quels champions contrent {name} en lane, et contre qui {name} gagne le plus souvent -- winrate réel par adversaire, à partir de vraies parties classées.",
        "lol_counters_intro": lambda name: f"Winrate réel de {name} face à chaque adversaire de lane rencontré dans les parties collectées, rôle par rôle -- un adversaire non listé n'a pas encore assez de parties observées.",
        "lol_counters_faq_toughest_q": lambda name: f"Quel champion contre le mieux {name} ?",
        "lol_counters_faq_toughest_a": lambda name, enemy, role, wr: f"{enemy} est le contre le plus dur pour {name} en {role}, avec seulement {wr}% de winrate pour {name} dans cette confrontation, d'après les vraies parties classées collectées.",
        "lol_counters_faq_easiest_q": lambda name: f"Quel champion {name} contre le plus facilement ?",
        "lol_counters_faq_easiest_a": lambda name, enemy, role, wr: f"{name} gagne le plus souvent face à {enemy} en {role}, avec {wr}% de winrate réel dans cette confrontation.",
        "lol_champ_runes_title": "Runes les plus jouées",
        "lol_champ_runes_note": "Taux de pick et winrate réels de chaque combo précepte + arbre secondaire, parmi les parties collectées.",
        "lol_champ_runes_empty": "Pas encore assez de parties observées avec une page de runes sur ce champion.",
        "th_runes": "Runes",
        "lol_champ_abilities_title": "Compétences",
        "lol_champ_passive_label": "Passif",
        "lol_ability_cooldown_label": "Rechargement", "lol_ability_cost_label": "Coût", "lol_ability_range_label": "Portée",
        "lol_glossary_runes_title": "Runes & Sorts — Glossaire League of Legends",
        "lol_glossary_runes_desc": "Les 5 arbres de runes complets et les sorts d'invocateur de Faille de l'invocateur, avec leur effet réel.",
        "lol_glossary_runes_intro": "Les 5 arbres de runes (précepte + 3 lignes) et les sorts d'invocateur utilisables sur Faille de l'invocateur, avec leur effet réel.",
        "lol_summoner_spells_title": "Sorts d'invocateur",
        "lol_search_champion_placeholder": "Rechercher un champion…",
        "lol_search_item_placeholder": "Rechercher un objet…",
        "lol_filter_all_classes": "Toutes les classes",
        "lol_glossary_empty": "Aucun résultat.",
        "lol_patch_notes_title": "Patch notes LoL : résumés de patchs League of Legends",
        "lol_patch_notes_desc": lambda v: f"Résumés de patchs League of Legends jusqu'au patch {v}, avec liens vers les articles officiels complets.",
        "lol_patch_last_updated": lambda v, d: f"Résumés jusqu'au patch {v} ({d}). Cette page n'est pas mise à jour à chaque patch : pour les patchs suivants, consulte les notes officielles de Riot.",
        "lol_patch_banner": 'Riot ne publie pas les patch notes League of Legends via une API -- uniquement sous forme d\'articles sur son site officiel. Voici un résumé de synthèse (nos mots, pas une reprise du texte de Riot) de ces patchs ; chaque carte renvoie vers l\'article complet sur <a href="https://www.leagueoflegends.com/en-us/news/tags/patch-notes/" target="_blank" rel="noopener">leagueoflegends.com</a>.',
        "lol_leaderboard_title": "Leaderboard — League of Legends",
        "lol_leaderboard_desc": "Classement réel Challenger/Grandmaster/Master par région (EUW, NA, BR, KR) sur League of Legends, via l'API League-v4 de Riot.",
        "lol_leaderboard_intro": "Top 20 réel par région (Challenger, Grandmaster puis Master), tiré en direct de l'API Riot. Clique un joueur pour voir sa fiche complète.",
        "lol_leaderboard_note": "Classement mis en cache une quinzaine de minutes côté serveur -- un rafraîchissement peut prendre jusqu'à une minute la première fois après cette fenêtre (deux appels API par joueur sont nécessaires pour retrouver son vrai pseudo).",
        "see_worldstat": "Voir World Stat →",
        "lol_see_worldstat": "Voir World Stat →",
        "back_to_lol_leaderboard": "← Retour au leaderboard",
        "lol_worldstat_title": "World Stat — League of Legends",
        "lol_worldstat_desc": "Évolution de l'élo moyen (LP) du top 100 Challenger/Grandmaster/Master par région sur League of Legends, données réelles Riot.",
        "lol_worldstat_elo_title": "Élo moyen du top 100 par région",
        "nav_lol_changelog": "Changements",
        "lol_changelog_title": "Changements de tier — League of Legends",
        "lol_changelog_desc": "Chaque champion+rôle dont la lettre de tier a changé entre les deux dernières collectes de parties League of Legends.",
        "lol_changelog_intro": lambda prev, latest: f"Chaque champion+rôle dont la lettre de tier a changé entre la collecte du {prev} et celle du {latest} -- données réelles, échantillon d'au moins 300 parties dans la collecte précédente pour éviter le bruit d'un petit échantillon.",
        "lol_changelog_promotions": "▲ Montées de tier",
        "lol_changelog_demotions": "▼ Descentes de tier",
        "lol_changelog_none": "Aucun changement de tier sur cette période.",
        "lol_changelog_no_history": "Pas encore assez d'historique pour calculer les changements de tier -- reviens après la prochaine collecte de parties.",
        "lol_tier_list_title": "Tier List — League of Legends",
        "lol_tier_list_desc": "Classement réel des champions par rôle (Top/Jungle/Mid/ADC/Support) sur League of Legends, à partir de vraies parties classées collectées via l'API Riot.",
        "lol_tier_list_intro": "Winrate et pick rate réels par champion et par rôle, à partir d'un échantillon de parties classées réellement collectées (Or à Challenger, EUW/NA/BR/KR) -- pas encore à l'échelle du tracker de compositions TFT de ce site. Classement par winrate, limité aux champions avec au moins 100 parties observées à ce rôle (en dessous, un petit échantillon chanceux peut fausser le classement) -- les autres n'apparaissent pas encore ici.",
        "lol_tier_list_empty": "Pas encore assez de données collectées pour ce rôle.",
        "lol_tier_list_overview": "Vue d'ensemble",
        "lol_tier_list_bracket_desc": lambda bracket: f"Classement réel des champions par rôle en {bracket}, à partir de vraies parties classées collectées via l'API Riot dans ce palier de rang uniquement.",
        "th_pickrate": "Pick rate",
        "lol_compare_title": "Comparer deux profils — League of Legends",
        "lol_compare_desc": "Compare deux profils League of Legends côte à côte : rang, winrate, CS/min, dégâts/min et participation aux kills, à partir de vraies parties classées.",
        "lol_compare_intro": "Cherche deux invocateurs pour comparer leurs statistiques réelles côte à côte (file classée solo/duo).",
        "lol_compare_player_a": "Joueur A", "lol_compare_player_b": "Joueur B", "lol_compare_vs": "VS",
        "lol_compare_button": "Comparer",
    },
    "en": {
        "breadcrumb_home": "Home",
        "nav_tierlists": "TFT Tier Lists",
        "nav_comps": "Comp List", "nav_champions": "Champion List", "nav_patchnotes": "Patch Notes", "nav_leaderboard": "Leaderboard",
        "nav_metascope": "Analyze your profile",
        "nav_builder": "Team Builder",
        "nav_games": "Games",
        "nav_league": "League of Legends",
        "league_tools_soon": "LoL tools — coming soon",
        "nav_lol_items": "Item", "nav_lol_champions": "Champion", "nav_lol_runes": "Runes", "nav_lol_tier_list": "Tier List",
        "nav_lol_compare": "Compare",
        "nav_discord": "Discord Alerts",
        "discord_page_title": "Get updates on Discord",
        "discord_intro": "Hook up your own Discord server to automatically get BrokenMeta's next alerts for Teamfight Tactics and League of Legends (new patches, biggest risers and fallers, tier changes, top comps) -- as soon as an alert is published, it lands right in your server. No account, no bot to invite: just a webhook.",
        "discord_games_label": "Which alerts do you want?",
        "discord_game_tft": "Teamfight Tactics (top comps, trends, patches)",
        "discord_game_lol": "League of Legends (champion risers and fallers, tier changes, patches)",
        "discord_error_no_game": "Pick at least one game.",
        "discord_how_title": "How to create a Discord webhook",
        "discord_how_step1": "In Discord, go to the settings of the channel where you want updates.",
        "discord_how_step2": "Integrations → Webhooks → New Webhook.",
        "discord_how_step3": "Click \"Copy Webhook URL\", then paste it below.",
        "discord_form_placeholder": "https://discord.com/api/webhooks/…",
        "discord_subscribe_button": "Subscribe",
        "discord_unsubscribe_button": "Unsubscribe",
        "discord_success_subscribed": "Done! A welcome message just landed in your Discord channel.",
        "discord_success_unsubscribed": "Unsubscribed. You won't get digests on this webhook anymore.",
        "discord_error_invalid": "That doesn't look like a valid Discord webhook URL.",
        "discord_error_generic": "Something went wrong -- check the URL and try again.",
        "discord_privacy_note": "We only store your webhook URL and the games you ticked, nothing else (no IP, no cookie, no account). To change your choice, paste the same URL and subscribe again; to leave, paste it and click \"Unsubscribe\".",
        "discord_see_alerts": "Get these alerts on Discord →",
        "builder_title": "Team Builder — Teamfight Tactics Set 19",
        "builder_desc": "Freely build your TFT Set 19 comp on a real hex board: place champions, track trait synergies live, and share the result with a link.",
        "builder_h1": "Team Builder",
        "builder_intro": "Place champions on the board to see your trait synergies calculated live.",
        "builder_search_placeholder": "Search a champion…",
        "builder_reset": "Reset",
        "builder_share": "Copy share link",
        "builder_share_copied": "Link copied!",
        "builder_copy_game": "Copy for the game",
        "builder_copy_game_copied": "Copied! (paste it into the game's Team Planner)",
        "builder_copy_game_empty": "Place at least one champion before copying.",
        "builder_empty_hint": "The board is empty — click a champion above, then a cell to place it.",
        "builder_traits_title": "Traits",
        "builder_no_traits": "No active synergy yet.",
        "builder_items_title": "Items",
        "builder_items_hint": "Click an item, then click a placed champion to equip it there. Click an equipped item again to remove it.",
        "builder_item_search_placeholder": "Search an item...",
        "builder_item_slots_full": "3 items max per champion.",
        "builder_next_at": lambda n: f"next tier at {n}",
        "overlay_cta_title": "The Overwolf overlay is in development, not yet available for download.",
        "overlay_cta_soon": "Soon",
        "footer_generated": lambda date, s: f"Generated on {date} · Set {s}",
        "footer_disclaimer": "BrokenMeta.gg isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games and all associated properties are trademarks or registered trademarks of Riot Games, Inc. BrokenMeta.gg was created under Riot Games' \"Legal Jibber Jabber\" policy using assets owned by Riot Games. Riot Games does not endorse or sponsor this project.",
        "footer_nav_title": "Navigation", "footer_about_title": "About",
        "nav_privacy": "Privacy", "nav_terms": "Terms", "nav_methodology": "Methodology",
        "lbl_region": "Region", "lbl_rank": "Rank", "lbl_tier": "Tier", "lbl_type": "Type",
        "region_all": "All", "rank_all": "All ranks", "tier_all": "All",
        "rank_filter_n_selected": lambda n: f"{n} ranks selected",
        "rank_filter_apply": "Apply",
        "rank_filter_none": "Pick at least one rank",
        "placement_label": "Placement", "top4_label": "Top 4", "contest_label": "Contest.",
        "level_badge": lambda n: f"Level {n}",
        "home_intro": lambda n, m: f"{n} {SET_LABEL} comps calculated from {m} real ranked games, collected via Riot's official API (Match-V1). No invented or estimated data: every stat comes from a real match.",
        "faq_best_comp_q": f"What's the best {SET_LABEL} comp right now?",
        "faq_best_comp_a": lambda label, tier, placement, top4, matches: f"Based on {matches} real ranked games analyzed, the best {SET_LABEL} comp right now is {label} (Tier {tier}), with a {placement} average placement and {top4} top 4 rate.",
        "faq_comp_tier_q": lambda label: f"What tier is {label} on {SET_LABEL}?",
        "faq_comp_tier_a": lambda label, tier, placement, top4, matches: f"{label} is currently Tier {tier} on {SET_LABEL}, with a {placement} average placement and {top4} top 4 rate over {matches} real ranked games analyzed.",
        "scope_intro": lambda n, suffix: f"{n} {SET_LABEL} ranked comps{suffix}, sorted by top 4 rate then average placement. Real data from the Riot Match-V1 API.",
        "tier_scope_intro": lambda n, tier, suffix: f"{n} {SET_LABEL} comps ranked Tier {tier}{suffix}, sorted by top 4 rate then average placement.",
        "see_full_tier": lambda n, tier: f"See all {n} Tier {tier} comps →",
        "tier_word": "Tier",
        "tier_hors_meta": "Off-Meta",
        "see_full_hors_meta": lambda n: f"See all {n} Off-Meta comps →",
        "hors_meta_scope_intro": lambda n, suffix: f"{n} previously-ranked {SET_LABEL} comps{suffix}, kept here for reference: they no longer get enough recent games to stay actively ranked, but are still viewable.",
        "hors_meta_note": lambda tier, date: f"This comp was Tier {tier} in a previous refresh (last seen {date}), but doesn't get enough recent games to stay actively ranked this cycle. Kept here for reference.",
        "type_all": "All types",
        "search_placeholder": "Search a comp, a carry, a champion…",
        "empty_no_comp_filter": "No comp matches this filter.",
        "empty_no_comp_search": lambda q: f'No comp matches "{q}".',
        "view_full_sheet": "View full sheet →",
        "copy_comp_title": "Copy the comp to the game's Team Planner — experimental, champions only (no items).",
        "copy_comp_aria": "Copy comp", "copied_title": "Copied! (champions only, no items)", "copy_failed_title": "Copy failed",
        "fav_add_title": "Add to favorites", "fav_remove_title": "Remove from favorites",
        "nav_favorites": "My Favorites",
        "favorites_title": "My Favorites — Teamfight Tactics Set 19",
        "favorites_intro": "The comps you've saved, kept only in this browser (no account, no server).",
        "favorites_empty": "No saved comps yet. Click a comp's ★ star to add it here.",
        "favorites_promo_hint": "Add comps to your favorites with the star",
        "favorites_promo_button": "View my favorites",
        "recently_viewed_title": "Recently Viewed",
        "recently_viewed_empty": "No comps viewed yet on this browser.",
        "recently_viewed_clear": "Clear history",
        "lol_favorites_title": "Favorite League profiles",
        "lol_favorites_empty": "No saved League profile yet. Click the ★ star next to a name on their sheet to add it here.",
        "lol_recent_searches_title": "Recent League searches",
        "lol_recent_searches_empty": "No League searches yet on this browser.",
        "full_composition_title": "Full composition",
        "item_combos_title": "Item combos — main carries (top 10)",
        "combo_col_header": "Combo", "avg_placement_col": "Avg placement",
        "no_main_carries": "Not enough data to identify main carries for this comp.",
        "top_ladders_title": "Seen on the TOP ladders",
        "no_ladder_sightings": "No leaderboard player has played this comp in the last 10 observed games.",
        "placement_colon": lambda p: f"Placement: {p}",
        "matchups_vs_title": "Matchups vs", "vs_word": "vs",
        "encounters_count": lambda n: f"{n} encounters",
        "not_enough_shared_lobby_comp": "Not enough shared-lobby encounters for this comp in this sample.",
        "gameplan_title": "Game Plan",
        "gameplan_disclaimer": "These numbers assume a solo player with no contest from other players in the lobby. Real contest on these champions can make these estimates optimistic.",
        "gameplan_fr_only": "Each step's detail is currently only generated in French.",
        "board_variants_title": "Board variants",
        "not_enough_variants": "Not enough games to identify reliable variants for this comp.",
        "baseline_tag": "Baseline", "share_of_games": lambda p: f"{p} of games", "avg_placement_inline": "avg placement",
        "board_variants_note": "Real versions of this comp's final board: which exact group of champions shows up together, how often, and the average placement of those games. Not a game-by-game history (Riot only exposes the end-of-game board, never how it got there): a comparison of builds, not a timeline.",
        "board_addons_title": "Board add-ons (9th/10th unit)",
        "no_base_board_data": "Not enough data to identify a reliable base board for this comp.",
        "base_board_label": lambda n: f"Base board — {n} units",
        "not_enough_exact_board": "Not enough games with exactly this board, no add-ons",
        "games_count": lambda n: f"{n} game{'s' if n > 1 else ''}",
        "plus_one_title": lambda n: f"+1 unit ({n} total)", "plus_two_title": lambda n: f"+2 units ({n} total)",
        "not_enough_extra_unit": "Not enough games with an extra unit for a reliable signal.",
        "board_addons_note": 'The main board above stops at 9 units: reaching a 10th slot needs level 10, which on its own already correlates strongly with a good placement. Below, the average placement of games with this base board <b style="color:var(--cream)">plus</b> one or two extra units, shown as a correlation to interpret, not a causal recommendation.',
        "incomplete_attempts_title": "Incomplete attempts grouped here",
        "units_word": lambda n: f"{n} units",
        "similar_variants_note": "These comps share a strict subset of the units above (never an extra one) — likely attempts at this same comp, stopped partway rather than distinct archetypes.",
        "augments_title": "Augment path",
        "augments_note": '<b>Data unavailable.</b> Riot\'s API doesn\'t populate the augments field for this set — verified directly on the collected sample (the "augments" field doesn\'t even appear in the response, across 23,000+ real participants checked). The field does exist in the official schema and worked on older sets, so this probably isn\'t permanent — this section will activate automatically as soon as it fills in again.',
        "champions_title": "Champions — Teamfight Tactics Set 19",
        "champ_list_title": "Champion list", "th_rank": "Rank", "th_champion": "Champion",
        "th_playrate": "Play rate", "th_avgplacement": "Avg placement", "th_top4": "Top 4",
        "th_avgstar": "Avg star", "th_commonitems": "Common items",
        "tt_common_items": lambda items: f"Common items: {items}",
        "champ_unranked_note": 'Champions marked <b style="color:var(--cream)">?</b> don\'t have enough observed games in this sample yet for a reliable rank — they\'re still shown with their raw stats.',
        "nav_items": "Item List",
        "items_title": "Item Tier List — Teamfight Tactics Set 19",
        "items_intro": "Every finished TFT Set 19 item, ranked S/A/B/C by real average placement across every game it was held in — across all comps, not one specific combo.",
        "th_item": "Item", "th_winrate": "Win rate", "th_bestchampions": "Best champions",
        "items_unranked_note": "Only finished items (2-component combines or emblems) with at least 100 observed games are ranked here; consumables (potions) and items too rare to trust aren't included.",
        "nav_trends": "Trends",
        "trends_title": "Trends — Teamfight Tactics Set 19",
        "trends_intro": lambda prev, latest: f"Average-placement swings between the {prev} and {latest} refreshes -- comps already ranked in both, real data.",
        "trends_risers": "▲ Biggest gains",
        "trends_fallers": "▼ Biggest drops",
        "trends_none": "No significant movement over this period.",
        "trends_no_history": "Not enough history yet to compute trends -- check back after the next data refresh.",
        "nav_lol_trends": "Trends",
        "lol_trends_title": "Trends — League of Legends",
        "lol_trends_desc": "The champions and roles with the biggest win-rate gains or drops since the last refresh, from real data collected via Riot's API.",
        "lol_trends_intro": lambda prev, latest: f"Win-rate swings between the {prev} and {latest} collections -- champion+role with at least 100 games in both, real data.",
        "lol_trends_risers": "▲ Biggest gains",
        "lol_trends_fallers": "▼ Biggest drops",
        "lol_trends_none": "No significant movement over this period.",
        "lol_trends_no_history": "Not enough history yet to compute trends -- check back after the next match collection.",
        "nav_changelog": "Tier Changes",
        "changelog_title": "Tier Changes — Teamfight Tactics Set 19",
        "changelog_intro": lambda prev, latest: f"Every comp whose letter tier changed between the {prev} and {latest} refreshes -- a change visible everywhere on the site, not just a placement swing.",
        "changelog_promotions": "▲ Tier promotions",
        "changelog_demotions": "▼ Tier demotions",
        "changelog_none": "No tier changes over this period.",
        "changelog_no_history": "Not enough history yet to compute tier changes -- check back after the next data refresh.",
        "nav_counters": "Counters",
        "nav_tools": "Tools",
        "nav_meta": "Meta",
        "counters_title": "Counter Finder — Teamfight Tactics Set 19",
        "counters_intro": "Search any comp to see, from real in-game encounter data, which comps counter it and which ones it beats.",
        "counters_search_placeholder": "Search a comp…",
        "counters_empty_state": "Type a comp name above to see its counters.",
        "counters_against_title": "▼ Counter it",
        "counters_for_title": "▲ It counters",
        "confidence_high": "High", "confidence_medium": "Medium", "confidence_low": "Low",
        "confidence_note": lambda level, n: f"Sample confidence: {level} ({n} games).",
        "methodology_link_text": "See how this is calculated →",
        "sparkline_tooltip": "Average placement over time",
        "nav_sleepers": "Sleeper Picks",
        "sleepers_title": "Sleeper Picks — Teamfight Tactics Set 19",
        "sleepers_intro": "The best-performing champions and comps despite a low pick/play rate this cycle -- real hidden gems few players use yet. Threshold is the real median for this cycle, not a fixed percentage.",
        "sleepers_champions_title": "Underrated champions",
        "sleepers_comps_title": "Underrated comps",
        "nav_combos": "Item Combos",
        "combos_title": "Item Combo Tier List — Teamfight Tactics Set 19",
        "combos_intro": "The best 3-finished-item combos, across every champion, ranked S/A/B/C by real average placement.",
        "th_combo": "Combo", "th_games": "Games",
        "combos_note": "Top 60 combos with at least 100 observed games. A combo can appear on several different champions; the numbers pool every game it was built in, regardless of who carried it.",
        "site_search_placeholder": "Search a champion, item, comp…",
        "best_items_title": "Best items",
        "no_combo_data": "Not enough item-combo data for this champion in this sample.",
        "games_col": "Games", "winrate_col": "Winrate",
        "compositions_title": "Comps",
        "champ_not_in_comp": "This champion doesn't appear in any ranked comp in this sample.",
        "balance_history_title": "Balance history",
        "back_to_leaderboard": "← Back to leaderboard",
        "leaderboard_title": "Leaderboard — Teamfight Tactics Set 19",
        "th_player": "Player", "th_tier": "Tier", "th_form": "Form (last 5)", "th_record": "Record",
        "hot_streak_title": "On a streak",
        "lb_note": 'Real standings (League-v1, Challenger topped up with Grandmaster/Master if the server has fewer than 100), sorted by LP. TFT doesn\'t have a strict win/loss: <b style="color:var(--good)">W</b> = top 4 that game, <b style="color:var(--warn)">L</b> = 5th-8th — a display convention, not a Riot-provided stat.',
        "player_page_desc": lambda riot_id, region: f"Real profile for {riot_id} on the {region} Teamfight Tactics Set 19 leaderboard: LP, tier, winrate and the last 10 ranked games, via Riot's official API.",
        "region_rank_of": lambda region, rank: f"{region} · Rank #{rank}",
        "record_label": "Record", "record_wl": lambda w, l: f"{w}W / {l}L", "winrate_label": "Winrate",
        "last10_games_title": "Last 10 ranked games",
        "no_recent_games": "No recent games recorded for this player.",
        "ms_stats_title": "Stats", "ms_regional_rank": "Regional rank",
        "ms_habits_title": "Playstyle habits", "ms_reroll_lover": "Reroll enthusiast",
        "ms_top_played": "Favorite comps", "ms_no_habits": "Not enough recent games to identify a playstyle habit.",
        "ms_analyze_hint": "Click \"Analyze this game\" to see in detail what worked (or didn't) in one of these games.",
        "ms_analyze_button": "Analyze this game",
        "ms_analysis_of": lambda riot_id, placement, comp: f"Game analysis — {riot_id}: Top {placement}, {comp}",
        "ms_analysis_desc": lambda riot_id, comp, placement, level: (
            f"Real ranked game by {riot_id} on {comp}, finished Top {placement}"
            + (f" (level {level})" if level else "")
            + ": comparison against the comp's averages, build quality, opponents faced — via Riot's official API."
        ),
        "ms_back_to_profile": lambda riot_id: f"← Back to {riot_id}'s profile",
        "ms_level_label": "Level", "ms_gold_left_label": "Gold left",
        "ms_your_board_title": "Your board at the end of the game",
        "ms_insights_title": "What worked (or didn't)",
        "ms_insights_fr_only": "These insights are currently only generated in French.",
        "ms_no_insights": "Not enough data to compare this game against reliable averages.",
        "ms_lobby_title": "Game standings",
        "ms_counter_tag": "Counters your comp",
        "ms_no_lobby": "Opponent detail unavailable for this game.",
        "ms_page_intro": "Enter your Riot ID to see your real profile — LP, average placement, playstyle habits — and analyze one of your recent games in detail: what worked (or didn't), and whether any opponents countered your comp.",
        "ms_riotid_placeholder": "Name#TAG",
        "ms_search_button": "View my profile",
        "ms_loading": "Searching…",
        "ms_back_button": "← Back to profile",
        "ms_winrate_unavailable": "Not ranked yet.",
        "ms_profile_of": lambda riot_id: f"{riot_id}'s profile",
        "worldstat_title": "World Stat — Teamfight Tactics Set 19",
        "worldstat_elo_title": "Average Elo of the top 100 by region",
        "no_leaderboard_chart": "Not enough leaderboard data yet to build the chart.",
        "no_lp_data": "Not enough average LP data yet.",
        "worldstat_single_point_note": "First reading — a single point per region for now. The chart will build up over future leaderboard refreshes.",
        "worldstat_top10_title": "Top 10 by region — tier & winrate",
        "not_enough_ranked_players": "Not enough ranked players.",
        "worldstat_topcomps_title": "Most played comps by the top 10",
        "not_enough_recent_top10": "Not enough recent games from the top 10.",
        "patch_notes_title": "Patch Notes — Teamfight Tactics Set 19",
        "patch_notes_title_dynamic": lambda v: f"TFT Patch Notes {v}: Set 19 changes summarized",
        "patch_last_updated": lambda v, d: f"Latest patch covered: {v} ({d}).",
        "patch_banner": 'Riot doesn\'t publish TFT patch notes through an API — only as articles on its official site, and not always for smaller mid-patch balance hotfixes. Here\'s a hand-written summary of the latest patches; each card links to the full article, on <a href="https://teamfighttactics.leagueoflegends.com/en-us/news/" target="_blank" rel="noopener">teamfighttactics.leagueoflegends.com</a> when Riot published one, otherwise to a reliable community source.',
        "patch_word": "Patch", "read_full_article": "Read full article →",
        "nav_glossary": "Glossary",
        "nav_glossary_champions": "Champions", "nav_glossary_families": "Families",
        "nav_glossary_augments": "Augments", "nav_glossary_items": "Items",
        "glossary_title": f"{SET_LABEL} Glossary",
        "glossary_desc": f"Complete {SET_LABEL} glossary: every champion, family, augment and item, with their real effects.",
        "glossary_intro": "The set's full reference: champions, families, augments and items, each with a real page (effects, components, synergies).",
        "glossary_count": lambda n: f"{n} entries",
        "glossary_champions_hub_desc": "Every champion in the set, with direct access to their full sheet.",
        "glossary_families_hub_desc": "Every family (trait): how it works, its members, and which comps build around it.",
        "glossary_augments_hub_desc": "Every augment in the set, sorted by rarity (Silver, Gold, Prismatic).",
        "glossary_items_hub_desc": "Every finished item in the set, its components, and the champions who get the most out of it.",
        "glossary_champions_title": f"Champions — {SET_LABEL} Glossary",
        "glossary_champions_desc": f"Illustrated list of every ranked {SET_LABEL} champion, with direct access to each one's sheet.",
        "glossary_champions_intro": "Click a champion to see their full sheet (items, comps, balance history).",
        "glossary_families_title": f"Families — {SET_LABEL} Glossary",
        "glossary_families_desc": f"Every {SET_LABEL} family (trait): breakpoints, member champions, and comps built around it.",
        "glossary_families_intro": "Click a family to see how it works, its member champions, and the comps built around it.",
        "family_detail_desc": lambda name: f"The {name} family on {SET_LABEL}: how it works, its member champions, and the real comps built around it.",
        "family_h1_dynamic": lambda name: f"{name} {SET_LABEL} Comp: Synergy and Best Compositions",
        "family_breakpoints_title": "Family breakpoints",
        "family_breakpoint_fallback": lambda n: f"({n}) Active breakpoint.",
        "family_members_title": "Family champions",
        "family_no_members": "No champion found for this family.",
        "family_comps_title": "Comps built around this family",
        "family_no_comps": "No ranked comp is currently built around this family in this sample.",
        "glossary_augments_title": f"Augments — {SET_LABEL} Glossary",
        "glossary_augments_desc": f"Every {SET_LABEL} augment, sorted by rarity (Silver, Gold, Prismatic), with its real effect.",
        "glossary_augments_intro": "Riot's Match-V1 API doesn't expose which augment a player took for this set (see the note on comp sheets) — this list is a static reference, with no pick rate or win rate stat.",
        "augment_tier_silver": "Silver", "augment_tier_gold": "Gold", "augment_tier_prismatic": "Prismatic", "augment_tier_unknown": "Rarity not published yet",
        "glossary_items_title": f"Items — {SET_LABEL} Glossary",
        "glossary_items_desc": f"Every finished {SET_LABEL} item, its components, and the champions with the best win rate holding it.",
        "glossary_items_intro": "Hover an icon to see its components. Click an item to see its full sheet.",
        "item_detail_desc": lambda name: f"{name} on {SET_LABEL}: effect, required components, and the champions with the best win rate holding it.",
        "item_composition_title": "Required components",
        "item_top_champions_title": "Champions with a high win rate on this item",
        "item_no_champion_data": "Not enough observed games with this item to identify reliable champions.",

        # ---- League of Legends glossary (items + champions) -- real Data
        # Dragon (Riot) data, no large-scale collection pipeline for LoL
        # yet (unlike TFT), see lol_champ_roles_pending. ----
        "lol_glossary_items_title": "Items — League of Legends Glossary",
        "lol_glossary_items_desc": "Every purchasable Summoner's Rift item in League of Legends: cost, stats and the components needed to build it.",
        "lol_glossary_items_intro": "Hover an icon for a quick preview. Click an item to see its full sheet (stats, cost, components).",
        "lol_item_detail_desc": lambda name: f"{name} in League of Legends: stats, cost and the components needed to build it.",
        "lol_item_stats_title": "Stats",
        "lol_item_cost_title": "Cost",
        "lol_item_cost_base": "Base cost", "lol_item_cost_total": "Total cost", "lol_item_cost_sell": "Sell price",
        "lol_item_composition_title": "Required components",
        "lol_item_no_composition": "Basic item -- needs no components.",
        "lol_item_builds_into_title": "Builds into",
        "lol_glossary_champions_title": "Champions — League of Legends Glossary",
        "lol_glossary_champions_desc": "Every League of Legends champion, with their lore, class and real base stats.",
        "lol_glossary_champions_intro": "Click a champion to see their full sheet (lore, class, stats).",
        "lol_champ_detail_desc": lambda name, title: f"{name}, {title} -- lore, class and real base stats in League of Legends.",
        "lol_champ_lore_title": "Lore",
        "lol_champ_class_title": "Class",
        "lol_champ_difficulty_title": "Difficulty profile",
        "lol_champ_attack_label": "Attack", "lol_champ_defense_label": "Defense", "lol_champ_magic_label": "Magic", "lol_champ_difficulty_label": "Difficulty",
        "lol_champ_base_stats_title": "Base stats (level 1)",
        "lol_champ_stat_hp": "Health", "lol_champ_stat_hpregen": "HP regen (/5s)", "lol_champ_stat_mp": "Resource",
        "lol_champ_stat_armor": "Armor", "lol_champ_stat_spellblock": "Magic resist", "lol_champ_stat_attackdamage": "Attack damage",
        "lol_champ_stat_attackspeed": "Attack speed", "lol_champ_stat_movespeed": "Movement speed", "lol_champ_stat_attackrange": "Range",
        "lol_champ_roles_title": "Role distribution",
        "lol_champ_roles_soon_badge": "In development",
        "lol_champ_roles_real_note": "Real pick rate (among Gold-to-Challenger ranked games collected on EUW/NA/BR/KR) and real win rate, from a still-modest sample -- not yet at the scale of this site's TFT comp tracker. A role without enough observed games doesn't show up here.",
        "lol_champ_roles_pending": "Coming soon: real pick rate and win rate by role (Top/Jungle/Mid/ADC/Support) -- this needs a large-scale League match collection, on the same principle as this site's TFT comp tracker, not yet built for League of Legends. No invented numbers in the meantime.",
        "lol_champ_items_title": "Most built items",
        "lol_champ_items_note": "Real pick rate and win rate among collected games, all roles combined.",
        "lol_champ_items_empty": "Not enough observed games with an item on this champion yet.",
        "lol_champ_matchups_title": "Lane matchups",
        "lol_champ_matchups_note": "Real win rate against each lane opponent seen in the collected games -- an opponent not listed doesn't have enough observed games yet.",
        "lol_champ_matchups_empty": "Not enough observed games against a lane opponent on this champion yet.",
        "lol_champ_matchups_see_all": "See all counters",
        "th_role": "Role",
        "lol_counters_title": lambda name: f"{name} Counters — League of Legends",
        "lol_counters_desc": lambda name: f"Which champions counter {name} in lane, and who {name} beats most often -- real win rate per opponent, from real ranked games.",
        "lol_counters_intro": lambda name: f"{name}'s real win rate against every lane opponent seen in the collected games, role by role -- an opponent not listed doesn't have enough observed games yet.",
        "lol_counters_faq_toughest_q": lambda name: f"Which champion counters {name} best?",
        "lol_counters_faq_toughest_a": lambda name, enemy, role, wr: f"{enemy} is {name}'s toughest counter in {role}, with only a {wr}% win rate for {name} in that matchup, from real collected ranked games.",
        "lol_counters_faq_easiest_q": lambda name: f"Which champion does {name} counter most easily?",
        "lol_counters_faq_easiest_a": lambda name, enemy, role, wr: f"{name} wins most often against {enemy} in {role}, with a real {wr}% win rate in that matchup.",
        "lol_champ_runes_title": "Most played runes",
        "lol_champ_runes_note": "Real pick rate and win rate for each keystone + secondary tree combo, among collected games.",
        "lol_champ_runes_empty": "Not enough observed games with a rune page on this champion yet.",
        "th_runes": "Runes",
        "lol_champ_abilities_title": "Abilities",
        "lol_champ_passive_label": "Passive",
        "lol_ability_cooldown_label": "Cooldown", "lol_ability_cost_label": "Cost", "lol_ability_range_label": "Range",
        "lol_glossary_runes_title": "Runes & Spells — League of Legends Glossary",
        "lol_glossary_runes_desc": "All 5 rune trees and the summoner spells usable on Summoner's Rift, with their real effect.",
        "lol_glossary_runes_intro": "The 5 rune trees (keystone + 3 rows) and the summoner spells usable on Summoner's Rift, with their real effect.",
        "lol_summoner_spells_title": "Summoner spells",
        "lol_search_champion_placeholder": "Search a champion…",
        "lol_search_item_placeholder": "Search an item…",
        "lol_filter_all_classes": "All classes",
        "lol_glossary_empty": "No results.",
        "lol_patch_notes_title": "LoL Patch Notes: League of Legends patch summaries",
        "lol_patch_notes_desc": lambda v: f"League of Legends patch summaries up to patch {v}, with links to the full official articles.",
        "lol_patch_last_updated": lambda v, d: f"Summaries up to patch {v} ({d}). This page is not updated with every patch: for later patches, see Riot's official notes.",
        "lol_patch_banner": 'Riot doesn\'t publish League of Legends patch notes through an API -- only as articles on its official site. Here\'s a summary (our own words, not lifted from Riot\'s copy) of these patches; each card links to the full article on <a href="https://www.leagueoflegends.com/en-us/news/tags/patch-notes/" target="_blank" rel="noopener">leagueoflegends.com</a>.',
        "lol_leaderboard_title": "Leaderboard — League of Legends",
        "lol_leaderboard_desc": "Real Challenger/Grandmaster/Master standings by region (EUW, NA, BR, KR) on League of Legends, via Riot's League-v4 API.",
        "lol_leaderboard_intro": "Real top 20 per region (Challenger, then Grandmaster, then Master), pulled live from Riot's API. Click a player to see their full sheet.",
        "lol_leaderboard_note": "The leaderboard is cached server-side for about 15 minutes -- a refresh past that window can take up to a minute the first time (each player needs 2 API calls to recover their real name).",
        "see_worldstat": "See World Stat →",
        "lol_see_worldstat": "See World Stat →",
        "back_to_lol_leaderboard": "← Back to the leaderboard",
        "lol_worldstat_title": "World Stat — League of Legends",
        "lol_worldstat_desc": "Average Elo (LP) over time for the Challenger/Grandmaster/Master top 100 by region on League of Legends, real Riot data.",
        "lol_worldstat_elo_title": "Average Elo of the top 100 by region",
        "nav_lol_changelog": "Tier Changes",
        "lol_changelog_title": "Tier Changes — League of Legends",
        "lol_changelog_desc": "Every champion+role whose letter tier changed between the last two League of Legends match collections.",
        "lol_changelog_intro": lambda prev, latest: f"Every champion+role whose letter tier changed between the {prev} and {latest} collections -- real data, at least 300 games in the previous collection to filter out small-sample noise.",
        "lol_changelog_promotions": "▲ Tier promotions",
        "lol_changelog_demotions": "▼ Tier demotions",
        "lol_changelog_none": "No tier changes over this period.",
        "lol_changelog_no_history": "Not enough history yet to compute tier changes -- check back after the next match collection.",
        "lol_tier_list_title": "Tier List — League of Legends",
        "lol_tier_list_desc": "Real champion rankings by role (Top/Jungle/Mid/ADC/Support) on League of Legends, from real ranked games collected via Riot's API.",
        "lol_tier_list_intro": "Real win rate and pick rate per champion and role, from an actually-collected ranked sample (Gold-Challenger, EUW/NA/BR/KR) -- not yet at the scale of this site's TFT comp tracker. Ranked by win rate, limited to champions with at least 100 observed games at that role (below that, a small lucky sample can skew the ranking) -- others don't show up here yet.",
        "lol_tier_list_empty": "Not enough data collected for this role yet.",
        "lol_tier_list_overview": "Overview",
        "lol_tier_list_bracket_desc": lambda bracket: f"Real champion rankings by role in {bracket}, from real ranked games collected via Riot's API in that rank bracket only.",
        "th_pickrate": "Pick rate",
        "lol_compare_title": "Compare two profiles — League of Legends",
        "lol_compare_desc": "Compare two League of Legends profiles side by side: rank, win rate, CS/min, damage/min and kill participation, from real ranked games.",
        "lol_compare_intro": "Look up two summoners to compare their real stats side by side (ranked solo/duo queue).",
        "lol_compare_player_a": "Player A", "lol_compare_player_b": "Player B", "lol_compare_vs": "VS",
        "lol_compare_button": "Compare",
    },
}

# ---- League profile page UI strings (league.js) -- serialized whole via
# tojson into window.BM_I18N_LEAGUE in league_profile.html, rather than the
# dozens of individual {% if lang == 'fr' %}...{% else %}...{% endif %}
# blocks that would otherwise take to cover every string league.js builds.
# Kept separate from I18N above (which is keyed by translate()/t() used by
# every *server-rendered* template) since these are consumed client-side
# by one specific script instead.
LEAGUE_UI_I18N = {
    "fr": {
        "loading": "Recherche en cours…",
        "queueSolo": "Classé en solo/duo", "queueFlex": "Classé flexible", "queueAram": "ARAM",
        "queueNormalDraft": "Normale (Draft)", "queueNormalBlind": "Normale (Aveugle)", "queueClash": "Clash", "queueCustom": "Partie personnalisée",
        "liveGameLabel": "EN PARTIE", "you": "(toi)", "bot": "(bot)",
        "win": "Victoire", "loss": "Défaite", "winAbbr": "V", "lossAbbr": "D",
        "viewMatchAria": "Voir la partie",
        "badgeDeathless": "Increvable", "badgeTripleKill": "Triple Kill", "badgeDoubleKill": "Double Kill", "badgeGoodSupport": "Soutien exemplaire",
        "medalGold": "Or", "medalSilver": "Argent", "medalBronze": "Bronze",
        "allies": "Alliés", "enemies": "Adversaires",
        "noRecentMatches": "Aucune partie récente dans cette file.",
        "noChampionsPlayed": "Aucun champion joué dans cette file.",
        "thChampion": "Champion", "thGames": "Parties", "thWinrate": "Winrate", "thAvgKda": "KDA moyen", "thRatio": "Ratio",
        "devBadge": "En développement -- en attente de l'API de production Riot",
        "lpProgressTitle": "Progression de LP",
        "rankNote": "Comparé à la moyenne mesurée des joueurs {tier} de nos parties échantillonnées ({n} joueurs), pour les rôles que tu as réellement joués.",
        "rankNoteApprox": "Ton rang ({tier}) n'est pas encore échantillonné : comparaison avec {used}, le rang mesuré le plus proche.",
        "noRankData": "Pas encore de moyenne de rang mesurée pour ton niveau.",
        "cooldownLabel": "Réessaie dans {s} s", "staleNote": "Résultat mis en cache il y a {min} min (limite de l'API Riot atteinte). Réessaie un peu plus tard pour l'actualiser.",
        "thDpm": "DPM", "dpmLabel": "DPM",
        "commsRealTitle": "Communication en jeu (pings)",
        "commsRealNote": "Pings réellement envoyés, moyenne par partie sur tes {n} dernières parties. Riot n'expose pas les messages de chat, uniquement les pings.",
        "pingsPerGame": "pings / partie",
        "pingLabels": {"allInPings": "All-in", "assistMePings": "Aide-moi", "basicPings": "Basique", "commandPings": "Commande", "dangerPings": "Danger", "enemyMissingPings": "Ennemi disparu", "enemyVisionPings": "Ennemi repéré", "getBackPings": "Reculez", "holdPings": "Tenir", "needVisionPings": "Besoin de vision", "onMyWayPings": "En chemin", "pushPings": "Poussez", "retreatPings": "Retraite", "visionClearedPings": "Vision nettoyée"},
        "combatTitle": "Profil de combat", "perGameNote": "Moyennes sur tes parties de cette file.",
        "kpiDpm": "Dégâts / min (DPM)", "kpiDmgTaken": "Dégâts subis / min", "kpiMitigated": "Dégâts mitigés / min", "kpiCc": "Contrôle infligé", "kpiDead": "Temps passé mort", "kpiHeal": "Soins / min", "kpiVsRank": "vs moyenne du rang",
        "visionTitle": "Vision & objectifs", "kpiVisionMin": "Vision / min", "kpiWardsPlaced": "Balises posées", "kpiWardsKilled": "Balises détruites", "kpiControlWards": "Balises de contrôle", "kpiTurrets": "Tours", "kpiPlates": "Plaques", "kpiDragons": "Dragons", "kpiBarons": "Barons", "kpiHeralds": "Hérauts", "kpiObjDmg": "Dégâts obj. / min", "perGameUnit": "/ partie",
        "recordsTitle": "Records & tendances", "kpiBestKda": "Meilleur KDA", "kpiMostKills": "Plus de kills", "kpiBestDpm": "Meilleur DPM", "kpiPentas": "Pentakills", "kpiSpree": "Plus longue série", "kpiFirstBlood": "Premier sang", "kpiSoloKills": "Solo kills",
        "kpiStreakWin": "Série de victoires", "kpiStreakLoss": "Série de défaites", "kpiAfterLoss": "Winrate après une défaite", "kpiShort": "Parties < 25 min", "kpiMid": "Parties 25-35 min", "kpiLong": "Parties 35 min +", "gamesUnitShort": "parties", "quadrasLabel": "quadras",
        "masteryTitle": "Maîtrise des champions", "masteryLevel": "Niv.", "masteryPts": "pts",
        "lpProgressNote": "Non classé dans cette file, ou aucun relevé de LP enregistré pour l'instant -- revient plus tard une fois que ce profil aura été recherché en étant classé.",
        "lpTrackingBadge": "Suivi démarré -- 1 seul relevé pour l'instant",
        "lpOnePointNote": "Premier relevé de LP réel enregistré. Reviens après une nouvelle recherche (idéalement après quelques parties) pour voir la courbe se dessiner.",
        "lpRealNote": "{n} relevés réels de LP en {queue}, enregistrés à chaque recherche de ce profil -- aucune valeur inventée.",
        "commsTitle": "Communication en jeu",
        "commsNote": "Les pings et les messages de chat ne sont exposés par l'API Riot à aucun endpoint -- cette section restera un exemple tant que ça n'aura pas changé. Exemple illustratif :",
        "messagesPerGame": "Messages / partie",
        "pingOnMyWay": "En chemin", "pingMissing": "Ennemi manquant", "pingDanger": "Attention",
        "notEnoughSameChamp": "Pas assez de parties sur un même champion dans cette file (min. 2).",
        "noMatchesInQueue": "Aucune partie dans cette file.",
        "youLabel": "Toi", "rankAvgLabel": "Rang",
        "csPerMin": "CS / min", "goldPerMin": "Gold / min", "dmgPerMin": "Dégâts / min", "killParticipation": "Participation aux kills",
        "vsAvg": "vs moyenne",
        "notEnoughToCompare": "Pas assez de parties pour comparer.",
        "gamesUnit": "jeux", "partiesUnit": "parties",
        "notEnoughHourly": "Pas assez de parties pour un historique horaire.",
        "seasonBestTitle": "Meilleures perfs de la saison", "seasonBestSub": "classé par KDA, min. 2 parties",
        "roleDistTitle": "Répartition par rôle",
        "youVsRankTitle": "Toi vs moyenne du rang",
        "activityTitle": "Modèles d'activité", "weekdaysLabel": "En semaine", "hourlyLabel": "Par heure",
        "noRecentGame": "Aucune partie.",
        "gamesTogether": "parties ensemble",
        "unranked": "Non classé",
        "seeAllChamps": "Voir tous les champions →",
        "playedWith": "Joué avec", "recentMatches": "derniers matchs",
        "tabHistory": "Historique", "tabChampions": "Champions", "tabStats": "Statistiques",
        "level": "Niveau",
        "mostPlayed": "Le plus joué",
        "weekdayLabels": ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"],
        "bannedChampionsTitle": "Champions bannis",
        "noBans": "Aucun ban",
        "minAbbr": "min", "hourAbbr": "h", "dayAbbr": "j",
        "favAdd": "Ajouter aux favoris", "favRemove": "Retirer des favoris",
        "favHint": "Pour suivre ce profil, ajoute-le à tes favoris",
    },
    "en": {
        "loading": "Looking it up…",
        "queueSolo": "Ranked Solo/Duo", "queueFlex": "Ranked Flex", "queueAram": "ARAM",
        "queueNormalDraft": "Normal (Draft)", "queueNormalBlind": "Normal (Blind)", "queueClash": "Clash", "queueCustom": "Custom game",
        "liveGameLabel": "LIVE GAME", "you": "(you)", "bot": "(bot)",
        "win": "Victory", "loss": "Defeat", "winAbbr": "W", "lossAbbr": "L",
        "viewMatchAria": "View match",
        "badgeDeathless": "Deathless", "badgeTripleKill": "Triple Kill", "badgeDoubleKill": "Double Kill", "badgeGoodSupport": "Great Support",
        "medalGold": "Gold", "medalSilver": "Silver", "medalBronze": "Bronze",
        "allies": "Allies", "enemies": "Enemies",
        "noRecentMatches": "No recent matches in this queue.",
        "noChampionsPlayed": "No champions played in this queue.",
        "thChampion": "Champion", "thGames": "Games", "thWinrate": "Winrate", "thAvgKda": "Avg KDA", "thRatio": "Ratio",
        "devBadge": "In development -- pending Riot's production API",
        "lpProgressTitle": "LP progress",
        "rankNote": "Compared with the measured average of {tier} players in our sampled games ({n} players), for the roles you actually played.",
        "rankNoteApprox": "Your rank ({tier}) isn't sampled yet: compared with {used}, the closest measured rank.",
        "noRankData": "No measured rank average for your level yet.",
        "cooldownLabel": "Retry in {s}s", "staleNote": "Cached result from {min} min ago (Riot API limit reached). Try again a bit later to refresh it.",
        "thDpm": "DPM", "dpmLabel": "DPM",
        "commsRealTitle": "In-game communication (pings)",
        "commsRealNote": "Pings you actually sent, average per game over your last {n} games. Riot doesn't expose chat messages, only pings.",
        "pingsPerGame": "pings / game",
        "pingLabels": {"allInPings": "All-in", "assistMePings": "Assist me", "basicPings": "Basic", "commandPings": "Command", "dangerPings": "Danger", "enemyMissingPings": "Enemy missing", "enemyVisionPings": "Enemy vision", "getBackPings": "Get back", "holdPings": "Hold", "needVisionPings": "Need vision", "onMyWayPings": "On my way", "pushPings": "Push", "retreatPings": "Retreat", "visionClearedPings": "Vision cleared"},
        "combatTitle": "Combat profile", "perGameNote": "Averages over your games in this queue.",
        "kpiDpm": "Damage / min (DPM)", "kpiDmgTaken": "Damage taken / min", "kpiMitigated": "Damage mitigated / min", "kpiCc": "Crowd control dealt", "kpiDead": "Time spent dead", "kpiHeal": "Healing / min", "kpiVsRank": "vs rank average",
        "visionTitle": "Vision & objectives", "kpiVisionMin": "Vision / min", "kpiWardsPlaced": "Wards placed", "kpiWardsKilled": "Wards destroyed", "kpiControlWards": "Control wards", "kpiTurrets": "Turrets", "kpiPlates": "Plates", "kpiDragons": "Dragons", "kpiBarons": "Barons", "kpiHeralds": "Heralds", "kpiObjDmg": "Obj. damage / min", "perGameUnit": "/ game",
        "recordsTitle": "Records & trends", "kpiBestKda": "Best KDA", "kpiMostKills": "Most kills", "kpiBestDpm": "Best DPM", "kpiPentas": "Pentakills", "kpiSpree": "Longest spree", "kpiFirstBlood": "First blood", "kpiSoloKills": "Solo kills",
        "kpiStreakWin": "Win streak", "kpiStreakLoss": "Loss streak", "kpiAfterLoss": "Winrate after a loss", "kpiShort": "Games < 25 min", "kpiMid": "Games 25-35 min", "kpiLong": "Games 35 min +", "gamesUnitShort": "games", "quadrasLabel": "quadras",
        "masteryTitle": "Champion mastery", "masteryLevel": "Lvl", "masteryPts": "pts",
        "lpProgressNote": "Unranked in this queue, or no LP recorded yet -- check back once this profile has been looked up while ranked.",
        "lpTrackingBadge": "Tracking started -- only 1 point so far",
        "lpOnePointNote": "First real LP point recorded. Come back after another lookup (ideally after a few games) to watch the curve take shape.",
        "lpRealNote": "{n} real LP points in {queue}, recorded on every lookup of this profile -- nothing invented.",
        "commsTitle": "In-game communication",
        "commsNote": "Pings and chat messages aren't exposed by Riot's API at any endpoint -- this section will stay an example until that changes. Illustrative example:",
        "messagesPerGame": "Messages / game",
        "pingOnMyWay": "On my way", "pingMissing": "Missing enemy", "pingDanger": "Danger",
        "notEnoughSameChamp": "Not enough games on the same champion in this queue (min. 2).",
        "noMatchesInQueue": "No matches in this queue.",
        "youLabel": "You", "rankAvgLabel": "Rank",
        "csPerMin": "CS / min", "goldPerMin": "Gold / min", "dmgPerMin": "Damage / min", "killParticipation": "Kill participation",
        "vsAvg": "vs average",
        "notEnoughToCompare": "Not enough games to compare.",
        "gamesUnit": "games", "partiesUnit": "games",
        "notEnoughHourly": "Not enough games for an hourly breakdown.",
        "seasonBestTitle": "Best performances this season", "seasonBestSub": "ranked by KDA, min. 2 games",
        "roleDistTitle": "Role distribution",
        "youVsRankTitle": "You vs rank average",
        "activityTitle": "Activity patterns", "weekdaysLabel": "Weekdays", "hourlyLabel": "By hour",
        "noRecentGame": "No games.",
        "gamesTogether": "games together",
        "unranked": "Unranked",
        "seeAllChamps": "See all champions →",
        "playedWith": "Played with", "recentMatches": "recent matches",
        "tabHistory": "History", "tabChampions": "Champions", "tabStats": "Stats",
        "level": "Level",
        "mostPlayed": "Most played",
        "weekdayLabels": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "bannedChampionsTitle": "Banned champions",
        "noBans": "No bans",
        "minAbbr": "min", "hourAbbr": "h", "dayAbbr": "d",
        "favAdd": "Add to favorites", "favRemove": "Remove from favorites",
        "favHint": "To track this profile, add it to your favorites",
    },
}


def translate(lang: str, key: str, *args):
    entry = I18N.get(lang, I18N["fr"]).get(key, key)
    return entry(*args) if callable(entry) else entry


def playstyle_cat(tag: str | None) -> str:
    return (tag or "").split(" ")[0]


def units_worth_itemizing(units: list[dict], carry: str | None) -> set[str]:
    """Mirrors the Artifact's unitsWorthItemizing(): the carry always, plus
    the 2 non-carry units holding the most complete items."""
    with_items = [
        (u["champion"], [i for i in (u.get("items") or []) if is_complete_item(i)])
        for u in units if u["champion"] != carry
    ]
    with_items = [(c, i) for c, i in with_items if i]
    with_items.sort(key=lambda x: -len(x[1]))
    top_n = 2 if carry else 3
    top = {c for c, _ in with_items[:top_n]}
    if carry and any(u["champion"] == carry for u in units):
        top.add(carry)
    return top


class ImageCache:
    """Downloads champion/item images to real files once, dedup by slug."""

    def __init__(self, dist: Path):
        self.champ_dir = dist / "assets" / "champions"
        self.item_dir = dist / "assets" / "items"
        self.trait_dir = dist / "assets" / "traits"
        self.augment_dir = dist / "assets" / "augments"
        self.champ_dir.mkdir(parents=True, exist_ok=True)
        self.item_dir.mkdir(parents=True, exist_ok=True)
        self.trait_dir.mkdir(parents=True, exist_ok=True)
        self.augment_dir.mkdir(parents=True, exist_ok=True)
        self._done: set[str] = set()
        # Which source URL each file came from. Saved next to the images and
        # deployed with them, so the next build only reuses a deployed copy
        # when it came from the SAME url: a TFT set rotation keeps slugs
        # ("ahri", "lux"...) but changes the art, and the old rule ("same
        # slug = same image") kept Set 18 portraits on Set 19 pages.
        self._root = dist
        self._sources: dict[str, str] = {}
        kept_manifest = Path(r"D:/Site internet/brokenmeta-deploy") / "assets" / "_image_sources.json"
        try:
            self._kept_sources = json.loads(kept_manifest.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            self._kept_sources = {}
        import atexit
        atexit.register(self._save_sources)

    def _save_sources(self) -> None:
        out = self._root / "assets" / "_image_sources.json"
        if out.parent.exists():
            out.write_text(json.dumps(self._sources, sort_keys=True), encoding="utf-8")

    def _fetch(self, url: str, dest: Path) -> None:
        key = str(dest)
        rel = dest.relative_to(self._root).as_posix()
        if key in self._done or dest.exists():
            self._done.add(key)
            self._sources.setdefault(rel, url)
            return
        # reuse the copy of the last deployment when it came from the same url (no network, and no build failure when the image host is down)
        kept = Path(r"D:/Site internet/brokenmeta-deploy") / rel
        if kept.exists() and self._kept_sources.get(rel) == url:
            dest.write_bytes(kept.read_bytes())
            self._done.add(key)
            self._sources[rel] = url
            return
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            dest.write_bytes(resp.content)
            self._sources[rel] = url
        except requests.RequestException as e:
            print(f"[images] {url}: {e} -> image skipped")
        self._done.add(key)

    def champion(self, slug: str, url: str) -> None:
        self._fetch(url, self.champ_dir / f"{slug}.png")

    def item(self, slug: str, url: str) -> None:
        self._fetch(url, self.item_dir / f"{slug}.png")

    def trait(self, slug: str, url: str) -> None:
        self._fetch(url, self.trait_dir / f"{slug}.png")

    def augment(self, slug: str, url: str) -> None:
        self._fetch(url, self.augment_dir / f"{slug}.png")


# ---------- League of Legends glossary (objets + champions) --------------
# Unlike the TFT glossary above (built from this project's own run.py
# collection, data/output/*.json), League has no equivalent large-scale
# match-collection pipeline yet -- lol-worker only ever sees the matches of
# whoever looks their own profile up (see league_profile.html). So this
# glossary is Riot's own reference data (Data Dragon), not an analytics
# product: real items (cost/stats/recipe) and real champions (lore, class,
# base stats), but no aggregate pick rate / win rate by role -- that would
# need a TFT-style collection built for League too, which doesn't exist
# yet (see lol_champ_roles_pending in I18N). Nothing here is invented to
# fill that gap.
#
# Images are hotlinked straight to Data Dragon's CDN (same as
# league_profile's live JS) rather than downloaded into assets/ like the
# TFT ImageCache above -- keeps this consistent with how the rest of the
# League side already sources its art, and avoids doubling the already
# sizeable dist/ with ~450 more images that Riot already serves reliably.
LOL_CLASS_LABEL = {
    "fr": {"Fighter": "Combattant", "Mage": "Mage", "Assassin": "Assassin", "Tank": "Tank", "Support": "Support", "Marksman": "Tireur"},
    "en": {"Fighter": "Fighter", "Mage": "Mage", "Assassin": "Assassin", "Tank": "Tank", "Support": "Support", "Marksman": "Marksman"},
}


def fetch_ddragon_version() -> str:
    resp = requests.get("https://ddragon.leagueoflegends.com/api/versions.json", timeout=30)
    resp.raise_for_status()
    return resp.json()[0]


def fetch_lol_champion_full(ddragon_version: str, champ_id: str, locale: str) -> dict:
    url = f"https://ddragon.leagueoflegends.com/cdn/{ddragon_version}/data/{locale}/champion/{champ_id}.json"
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    return resp.json()["data"][champ_id]


def fetch_lol_glossary_data(ddragon_version: str) -> tuple[list[dict], dict[str, dict], list[dict], list[dict], list[dict]]:
    """Returns (items, items_lookup, champions, rune_trees, summoner_spells)
    -- see module comment above. items_lookup covers EVERY item Data Dragon
    knows (including ones filtered out of the public `items` list below) so
    a component/upgrade reference in a recipe can always show a real
    name+icon, linking to its own page only when that item passed the
    filter."""

    def fetch(locale: str, kind: str) -> dict:
        url = f"https://ddragon.leagueoflegends.com/cdn/{ddragon_version}/data/{locale}/{kind}.json"
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        return resp.json()["data"]

    items_fr, items_en = fetch("fr_FR", "item"), fetch("en_US", "item")
    champs_fr, champs_en = fetch("fr_FR", "champion"), fetch("en_US", "champion")

    # Full per-champion files (lore, passive, 4 spells) -- the summary
    # champion.json above only has the short "blurb", not the actual
    # abilities. ~350 small CDN requests (173 champions x 2 locales);
    # parallelized since Data Dragon is a plain CDN, not a rate-limited
    # Riot API like the live worker -- no throttling concern here.
    champ_ids = list(champs_en.keys())
    print(f"  Fetching full champion data (lore + abilities) for {len(champ_ids)} champions x 2 locales...")
    with ThreadPoolExecutor(max_workers=16) as pool:
        full_fr = dict(zip(champ_ids, pool.map(lambda cid: fetch_lol_champion_full(ddragon_version, cid, "fr_FR"), champ_ids)))
        full_en = dict(zip(champ_ids, pool.map(lambda cid: fetch_lol_champion_full(ddragon_version, cid, "en_US"), champ_ids)))

    def fetch_list(locale: str, kind: str) -> list:
        # runesReforged.json is a bare top-level array, unlike item/champion/
        # summoner.json which wrap their entries in a top-level "data" object.
        url = f"https://ddragon.leagueoflegends.com/cdn/{ddragon_version}/data/{locale}/{kind}.json"
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        return resp.json()

    runes_fr, runes_en = fetch_list("fr_FR", "runesReforged"), fetch_list("en_US", "runesReforged")
    summ_fr, summ_en = fetch("fr_FR", "summoner"), fetch("en_US", "summoner")

    items_lookup: dict[str, dict] = {}
    for item_id, en in items_en.items():
        fr = items_fr.get(item_id, {})
        items_lookup[item_id] = {
            "id": item_id, "slug": item_id, "icon_file": en["image"]["full"],
            "name_fr": fr.get("name") or en.get("name"), "name_en": en.get("name"),
        }

    items = []
    for item_id, en in items_en.items():
        gold = en.get("gold") or {}
        maps = en.get("maps") or {}
        # Only real Summoner's Rift, purchasable items -- Data Dragon's
        # item.json also carries ARAM/Arena-only, tutorial and deprecated
        # entries that would just clutter a Faille de l'invocateur glossary.
        if not gold.get("purchasable") or not maps.get("11"):
            continue
        fr = items_fr.get(item_id, {})
        items.append({
            "id": item_id, "slug": item_id, "icon_file": en["image"]["full"],
            "name_fr": fr.get("name") or en.get("name"), "name_en": en.get("name"),
            "plaintext_fr": fr.get("plaintext") or "", "plaintext_en": en.get("plaintext") or "",
            "desc_fr": fr.get("description") or "", "desc_en": en.get("description") or "",
            "gold": gold, "stats": en.get("stats") or {},
            "from_ids": en.get("from") or [], "into_ids": en.get("into") or [],
        })
        items_lookup[item_id]["has_page"] = True
    for entry in items_lookup.values():
        entry.setdefault("has_page", False)
    items.sort(key=lambda it: (-(it["gold"].get("total") or 0), it["name_en"]))

    def ability_view(spell: dict, resource_name: str) -> dict:
        # costType is a literal, un-substituted "{{ abilityresourcename }}"
        # template placeholder for most champions (Data Dragon leaves it to
        # the client to fill in) -- swap it for the champion's own real
        # resource name (partype) we already have, e.g. "Mana"/"Energie"/
        # "Fureur", so the page never shows raw template syntax.
        cost_type = (spell.get("costType") or "").strip()
        if "{{" in cost_type:
            cost_type = resource_name
        return {
            "name": spell.get("name") or "", "desc": spell.get("description") or "",
            "icon_file": spell["image"]["full"], "cooldown": spell.get("cooldownBurn") or "",
            "cost": spell.get("costBurn") or "", "cost_type": cost_type,
            "range": spell.get("rangeBurn") or "",
        }

    champions = []
    for champ_id, en in champs_en.items():
        fr = champs_fr.get(champ_id, {})
        full_fr_c, full_en_c = full_fr[champ_id], full_en[champ_id]
        champions.append({
            "id": champ_id, "slug": champ_id.lower(), "icon_file": en["image"]["full"],
            "name_fr": fr.get("name") or en.get("name"), "name_en": en.get("name"),
            "title_fr": fr.get("title") or "", "title_en": en.get("title") or "",
            "blurb_fr": fr.get("blurb") or "", "blurb_en": en.get("blurb") or "",
            "lore_fr": full_fr_c.get("lore") or fr.get("blurb") or "", "lore_en": full_en_c.get("lore") or en.get("blurb") or "",
            "partype_fr": fr.get("partype") or "", "partype_en": en.get("partype") or "",
            "tags": en.get("tags") or [], "info": en.get("info") or {}, "stats": en.get("stats") or {},
            "allytips_fr": full_fr_c.get("allytips") or [], "allytips_en": full_en_c.get("allytips") or [],
            "enemytips_fr": full_fr_c.get("enemytips") or [], "enemytips_en": full_en_c.get("enemytips") or [],
            "passive_fr": {"name": full_fr_c["passive"]["name"], "desc": full_fr_c["passive"]["description"], "icon_file": full_fr_c["passive"]["image"]["full"]},
            "passive_en": {"name": full_en_c["passive"]["name"], "desc": full_en_c["passive"]["description"], "icon_file": full_en_c["passive"]["image"]["full"]},
            "spells_fr": [ability_view(s, fr.get("partype") or "") for s in full_fr_c["spells"]],
            "spells_en": [ability_view(s, en.get("partype") or "") for s in full_en_c["spells"]],
        })
    champions.sort(key=lambda c: c["name_en"])

    def rune_tree_view(trees: list) -> list:
        return [{
            "id": t["id"], "name": t["name"], "icon_file": t["icon"],
            "slots": [[{"id": r["id"], "name": r["name"], "icon_file": r["icon"], "short_desc": r["shortDesc"]}
                       for r in slot["runes"]] for slot in t["slots"]],
        } for t in trees]

    rune_trees = []
    for tree_fr, tree_en in zip(rune_tree_view(runes_fr), rune_tree_view(runes_en)):
        rune_trees.append({
            "id": tree_en["id"], "icon_file": tree_en["icon_file"],
            "name_fr": tree_fr["name"], "name_en": tree_en["name"],
            "slots": [
                [{"id": r_en["id"], "icon_file": r_en["icon_file"],
                  "name_fr": r_fr["name"], "name_en": r_en["name"],
                  "short_desc_fr": r_fr["short_desc"], "short_desc_en": r_en["short_desc"]}
                 for r_fr, r_en in zip(slot_fr, slot_en)]
                for slot_fr, slot_en in zip(tree_fr["slots"], tree_en["slots"])
            ],
        })

    summoner_spells = []
    for sid, en in summ_en.items():
        if "CLASSIC" not in (en.get("modes") or []):
            continue  # Summoner's Rift only -- skip ARAM/URF/Arena-exclusive spells
        fr = summ_fr.get(sid, {})
        summoner_spells.append({
            "id": sid, "key": en.get("key"), "icon_file": en["image"]["full"],
            "name_fr": fr.get("name") or en.get("name"), "name_en": en.get("name"),
            "desc_fr": fr.get("description") or "", "desc_en": en.get("description") or "",
            "cooldown_fr": fr.get("cooldownBurn") or "", "cooldown_en": en.get("cooldownBurn") or "",
        })
    summoner_spells.sort(key=lambda s: s["name_en"])

    return items, items_lookup, champions, rune_trees, summoner_spells


def localize_lol_item(it: dict, lang: str) -> dict:
    return {
        "id": it["id"], "slug": it["slug"], "icon_file": it["icon_file"],
        "name": it["name_fr"] if lang == "fr" else it["name_en"],
        "plaintext": it["plaintext_fr"] if lang == "fr" else it["plaintext_en"],
        "gold": it["gold"],
    }


def lol_item_detail_view(it: dict, lang: str, lookup: dict[str, dict]) -> dict:
    def resolve(ids: list[str]) -> list[dict]:
        out = []
        for cid in ids:
            ref = lookup.get(cid)
            if not ref:
                continue
            out.append({"id": cid, "slug": ref["slug"], "icon_file": ref["icon_file"], "has_page": ref["has_page"],
                        "name": ref["name_fr"] if lang == "fr" else ref["name_en"]})
        return out

    base = localize_lol_item(it, lang)
    base.update({
        "desc": it["desc_fr"] if lang == "fr" else it["desc_en"],
        "stats": it["stats"],
        "from": resolve(it["from_ids"]),
        "into": resolve(it["into_ids"]),
    })
    return base


def localize_lol_champion(c: dict, lang: str) -> dict:
    class_labels = LOL_CLASS_LABEL["fr" if lang == "fr" else "en"]
    return {"id": c["id"], "slug": c["slug"], "icon_file": c["icon_file"],
            "name": c["name_fr"] if lang == "fr" else c["name_en"],
            "classes": [class_labels.get(tag, tag) for tag in c["tags"]], "raw_classes": c["tags"]}


def lol_champion_detail_view(c: dict, lang: str, role_stats_by_champion: dict,
                              items_by_champion: dict, items_lookup: dict[str, dict],
                              matchups_by_role: dict, champ_by_id: dict[str, dict],
                              runes_by_champion: dict, rune_by_id: dict[int, dict], tree_by_id: dict[int, dict]) -> dict:
    base = localize_lol_champion(c, lang)
    class_labels = LOL_CLASS_LABEL["fr" if lang == "fr" else "en"]
    # Real pick rate / win rate by role -- see lol_run.py. Keyed by the
    # same ddragon champion id used everywhere else (c["id"], e.g. "Ahri",
    # "MonkeyKing"), sorted by games desc so the champion's real primary
    # role (by how often it's actually played, not a guess) leads. Empty
    # until that pipeline has been run at least once, or for a champion/
    # role combo that hasn't cleared MIN_SAMPLE_PER_ROLE yet -- the
    # template falls back to the honest "en développement" badge either way.
    role_label = {"top": "Top", "jungle": "Jungle", "mid": "Mid", "adc": "ADC", "support": "Support"}
    champ_roles = (role_stats_by_champion.get(c["id"]) or {}).get("roles", {})
    role_stats = sorted(
        [{"role": role, "role_label": role_label.get(role, role), **data} for role, data in champ_roles.items()],
        key=lambda r: -r["games"],
    )

    # Real most-built items -- see lol_run.py --items-out (same collection
    # run as role_stats above). item_id is an int in the pipeline output but
    # items_lookup is keyed by Data Dragon's string ids.
    best_items = []
    for row in (items_by_champion.get(c["id"]) or []):
        ref = items_lookup.get(str(row["item_id"]))
        if not ref:
            continue
        best_items.append({
            "icon_file": ref["icon_file"], "slug": ref["slug"], "has_page": ref["has_page"],
            "name": ref["name_fr"] if lang == "fr" else ref["name_en"],
            "games": row["games"], "win_rate": row["win_rate"], "pick_rate": row["pick_rate"],
        })

    # Real lane matchups -- see lol_run.py --matchups-out. A matchup is
    # inherently role-specific (top Darius vs Garen isn't a jungle pairing),
    # so this only ever draws from the roles already surfaced in role_stats.
    matchups = []
    for r in role_stats:
        enemies = []
        for row in (matchups_by_role.get(r["role"], {}).get(c["id"]) or []):
            enemy = champ_by_id.get(row["enemy"])
            if not enemy:
                continue
            enemies.append({
                "slug": enemy["slug"], "icon_file": enemy["icon_file"],
                "name": enemy["name_fr"] if lang == "fr" else enemy["name_en"],
                "games": row["games"], "win_rate": row["win_rate"],
            })
        if enemies:
            matchups.append({"role": r["role"], "role_label": r["role_label"], "enemies": enemies})

    # A short teaser for the main champion page (avoids duplicating the same
    # full per-role breakdown as the dedicated /contres/ page below -- see
    # that page's own module comment): the single toughest and single
    # easiest real matchup, flattened across every role, sorted by games so
    # a fluke low-sample pairing can't be picked over a well-observed one.
    all_enemies = [
        {**e, "role_label": m["role_label"]}
        for m in matchups for e in m["enemies"]
    ]
    toughest_counter = min(all_enemies, key=lambda e: e["win_rate"]) if all_enemies else None
    easiest_matchup = max(all_enemies, key=lambda e: e["win_rate"]) if all_enemies else None
    matchups_preview = sorted(all_enemies, key=lambda e: -e["games"])[:3]

    # Real rune pages -- see lol_run.py --runes-out. A page's identity is
    # its keystone + secondary tree combo (e.g. "Cadence Fatale + Sorcellerie"),
    # not the keystone alone.
    rune_pages = []
    for row in (runes_by_champion.get(c["id"]) or []):
        keystone = rune_by_id.get(row["keystone_id"])
        tree = tree_by_id.get(row["secondary_tree_id"])
        if not keystone or not tree:
            continue
        rune_pages.append({
            "keystone_icon": keystone["icon_file"], "keystone_name": keystone["name_fr"] if lang == "fr" else keystone["name_en"],
            "tree_icon": tree["icon_file"], "tree_name": tree["name_fr"] if lang == "fr" else tree["name_en"],
            "games": row["games"], "win_rate": row["win_rate"], "pick_rate": row["pick_rate"],
        })

    base.update({
        "title": c["title_fr"] if lang == "fr" else c["title_en"],
        "blurb": c["blurb_fr"] if lang == "fr" else c["blurb_en"],
        "lore": c["lore_fr"] if lang == "fr" else c["lore_en"],
        "partype": c["partype_fr"] if lang == "fr" else c["partype_en"],
        # partype is localized ("None" -> "Aucune" in fr_FR), so the
        # no-resource check needs the stable English value, not the
        # display string (Warwick/Garen/... have no mana bar at all).
        "has_resource": c["partype_en"] != "None",
        "classes": [class_labels.get(tag, tag) for tag in c["tags"]],
        "passive": c["passive_fr"] if lang == "fr" else c["passive_en"],
        "spells": c["spells_fr"] if lang == "fr" else c["spells_en"],
        "info": c["info"], "stats": c["stats"],
        "role_stats": role_stats,
        "best_items": best_items,
        "matchups": matchups, "matchups_preview": matchups_preview,
        "toughest_counter": toughest_counter, "easiest_matchup": easiest_matchup,
        "rune_pages": rune_pages,
    })
    return base


def breadcrumb_schema(crumbs: list[tuple[str, str]]) -> dict:
    """crumbs: [(name, url), ...] from the homepage to the current page, in
    order -- schema.org BreadcrumbList for rich results (SEO audit,
    2026-09-16). Real hierarchy only: every url here is a real, already-
    canonicalized page on the site (canonical_for()'s own output), never a
    fabricated path."""
    return {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name, "item": url}
            for i, (name, url) in enumerate(crumbs)
        ],
    }


# Short, readable labels for the League breadcrumb levels (real pages only: there is no /league/glossaire/ page,
# so each glossary section is its own level).
LOL_CRUMB_LABEL = {
    "fr": {"items": "Glossaire des objets", "champions": "Glossaire des champions", "runes": "Glossaire des runes",
           "tier": "Tier List", "trends": "Tendances", "changes": "Changements de tier", "patch": "Patch Notes",
           "leaderboard": "Leaderboard", "compare": "Comparateur de profils", "worldstat": "World Stat"},
    "en": {"items": "Item glossary", "champions": "Champion glossary", "runes": "Rune glossary",
           "tier": "Tier list", "trends": "Trends", "changes": "Tier changes", "patch": "Patch notes",
           "leaderboard": "Leaderboard", "compare": "Profile comparison", "worldstat": "World Stat"},
}


def build_article_schema(headline: str, url: str, description: str, image: str | None = None, date_published: str | None = None, date_modified: str | None = None) -> dict:
    """schema.org Article for a real content page (champion/item sheet) --
    same shape comp.html's own article_schema dict already uses, factored
    out so champion/item detail pages (both games) can get the same rich-
    result treatment without repeating the boilerplate (SEO audit,
    2026-09-16). No dates: unlike a comp page (tied to one real data
    refresh), these pages update on every Data Dragon/patch refresh with no
    single meaningful "published" moment, so datePublished/dateModified
    are left out rather than guessed."""
    schema = {
        "@context": "https://schema.org", "@type": "Article", "headline": headline,
        "description": description,
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "author": {"@type": "Organization", "name": "BrokenMeta.gg"},
        "publisher": {"@type": "Organization", "name": "BrokenMeta.gg"},
    }
    if image:
        schema["image"] = image
    if date_published:                       # only for pages with a real, known date (the WoW tier list: simulator run date)
        schema["datePublished"] = date_published
    if date_modified:
        schema["dateModified"] = date_modified
    return schema


def build_lol_patch_icon_lookup(lol_champions: list[dict], lol_items_lookup: dict[str, dict], rune_trees: list[dict]) -> dict[str, dict]:
    """name_en.lower() -> {kind, icon_file, slug} for every champion, every
    item (including ones without their own glossary page -- a patch can
    touch a component, not just finished items), and every rune -- used to
    find a real icon for each PATCHES_LOL change entry by its name_en."""
    lookup: dict[str, dict] = {}
    for c in lol_champions:
        lookup[c["name_en"].lower()] = {"kind": "champion", "icon_file": c["icon_file"], "slug": c["slug"]}
    for it in lol_items_lookup.values():
        lookup[it["name_en"].lower()] = {"kind": "item", "icon_file": it["icon_file"], "slug": it["slug"] if it["has_page"] else None}
    for tree in rune_trees:
        for slot in tree["slots"]:
            for r in slot:
                lookup[r["name_en"].lower()] = {"kind": "rune", "icon_file": r["icon_file"], "slug": None}
    return lookup


def lol_patch_change_view(change: dict, lookup: dict[str, dict]) -> dict:
    match = lookup.get(change["name_en"].lower())
    return {
        "status": change["status"], "lines": change["lines"],
        "name": change["name_en"], "icon_kind": match["kind"] if match else None,
        "icon_file": match["icon_file"] if match else None, "slug": match["slug"] if match else None,
    }


GUIDE_TXT = {
    "fr": {"hub": "Guides de champions", "guide": "Guide {n}", "hub_name": "Guides des champions League of Legends", "article": "Guide {n} — League of Legends"},
    "en": {"hub": "Champion guides", "guide": "{n} Guide", "hub_name": "League of Legends champion guides", "article": "{n} Guide — League of Legends"},
}

LOL_TIER_BUCKETS = [("S", 0.10), ("A", 0.30), ("B", 0.65), ("C", 1.0)]

# Same role glyphs as league.js's ROLE_ICON (client-side, profile page role
# stats) -- kept identical here so a role always looks the same everywhere
# on the site, viewBox 0 0 32 32.
LOL_ROLE_ICON_SVG = {
    "top": '<path opacity="0.5" fill="#785a28" fill-rule="evenodd" d="M21,14H14v7h7V14Zm5-3V26L11.014,26l-4,4H30V7.016Z"/><polygon fill="#c8aa6e" points="4 4 4.003 28.045 9 23 9 9 23 9 28.045 4.003 4 4"/>',
    "jungle": '<path fill="#c8aa6e" fill-rule="evenodd" d="M25,3c-2.128,3.3-5.147,6.851-6.966,11.469A42.373,42.373,0,0,1,20,20a27.7,27.7,0,0,1,1-3C21,12.023,22.856,8.277,25,3ZM13,20c-1.488-4.487-4.76-6.966-9-9,3.868,3.136,4.422,7.52,5,12l3.743,3.312C14.215,27.917,16.527,30.451,17,31c4.555-9.445-3.366-20.8-8-28C11.67,9.573,13.717,13.342,13,20Zm8,5a15.271,15.271,0,0,1,0,2l4-4c0.578-4.48,1.132-8.864,5-12C24.712,13.537,22.134,18.854,21,25Z"/>',
    "mid": '<path opacity="0.5" fill="#785a28" fill-rule="evenodd" d="M30,12.968l-4.008,4L26,26H17l-4,4H30ZM16.979,8L21,4H4V20.977L8,17,8,8h8.981Z"/><polygon fill="#c8aa6e" points="25 4 4 25 4 30 9 30 30 9 30 4 25 4"/>',
    "adc": '<path opacity="0.5" fill="#785a28" fill-rule="evenodd" d="M13,20h7V13H13v7ZM4,4V26.984l3.955-4L8,8,22.986,8l4-4H4Z"/><polygon fill="#c8aa6e" points="29.997 5.955 25 11 25 25 11 25 5.955 29.997 30 30 29.997 5.955"/>',
    "support": '<path fill="#c8aa6e" fill-rule="evenodd" d="M26,13c3.535,0,8-4,8-4H23l-3,3,2,7,5-2-3-4h2ZM22,5L20.827,3H13.062L12,5l5,6Zm-5,9-1-1L13,28l4,3,4-3L18,13ZM11,9H0s4.465,4,8,4h2L7,17l5,2,2-7Z"/>',
}


LOL_TIER_LIST_MIN_GAMES = 100

# Same 3 elo brackets as lol_pipeline.py's LOL_TIER_TO_ELO_BRACKET, plus the
# real-word label/URL slug each one gets on the site. Order matters here --
# it's the order the elo-switcher row renders in on every bracket page.
LOL_ELO_BRACKETS = ["mid", "high", "apex"]
LOL_ELO_BRACKET_SLUG = {"mid": "bas-elo", "high": "milieu-elo", "apex": "haut-elo"}
LOL_ELO_BRACKET_LABEL = {
    "fr": {"mid": "Bas Elo", "high": "Milieu Elo", "apex": "Haut Elo"},
    "en": {"mid": "Low Elo", "high": "Mid Elo", "apex": "High Elo"},
}


def build_lol_tier_list(role_stats_by_champion: dict, lol_champions: list[dict], lang: str) -> dict:
    """role -> ranked list of real champions (win rate desc, S/A/B/C by
    cumulative rank -- same simple bucketing idea as tierlist.py's TFT tier
    list) for /league/tier-list/. Empty for a role with zero qualifying
    champions yet (early in the collection) rather than a fabricated list.

    Ranked strictly by win rate, but only among champion+role combos with
    at least LOL_TIER_LIST_MIN_GAMES games -- MIN_SAMPLE_PER_ROLE (20) is
    low enough that a small, lucky sample can outrank a champion with a
    real, much larger sample at a genuinely lower win rate (confirmed in
    practice: Garen was outranking Fizz on ~20-30 games each). The champion
    detail page's own role-distribution bars keep the lower bar since they
    exist to show *some* real signal, not to rank champions against
    each other."""
    by_id = {c["id"]: c for c in lol_champions}
    by_role: dict[str, list[dict]] = defaultdict(list)
    for champ_id, info in role_stats_by_champion.items():
        champ = by_id.get(champ_id)
        if not champ:
            continue  # a champion id the pipeline saw that isn't in the current ddragon roster (skin variant id, etc.)
        for role, row in info["roles"].items():
            if row["games"] < LOL_TIER_LIST_MIN_GAMES:
                continue
            by_role[role].append({
                "slug": champ["slug"], "icon_file": champ["icon_file"],
                "name": champ["name_fr"] if lang == "fr" else champ["name_en"],
                "games": row["games"], "win_rate": row["win_rate"], "pick_rate": row["pick_rate"],
            })

    result: dict[str, list[dict]] = {}
    for role, rows in by_role.items():
        rows.sort(key=lambda r: -r["win_rate"])
        n = len(rows)
        cursor = 0
        for tier_name, frac in LOL_TIER_BUCKETS:
            end = n if tier_name == "C" else min(n, round(n * frac))
            for row in rows[cursor:max(end, cursor)]:
                row["tier"] = tier_name
            cursor = max(end, cursor)
        result[role] = rows
    return result


def localize_lol_runes_page(rune_trees: list[dict], summoner_spells: list[dict], lang: str) -> tuple[list[dict], list[dict]]:
    trees = [{
        "id": t["id"], "icon_file": t["icon_file"], "name": t["name_fr"] if lang == "fr" else t["name_en"],
        "slots": [[{"id": r["id"], "icon_file": r["icon_file"],
                    "name": r["name_fr"] if lang == "fr" else r["name_en"],
                    "short_desc": r["short_desc_fr"] if lang == "fr" else r["short_desc_en"]}
                   for r in slot] for slot in t["slots"]],
    } for t in rune_trees]
    spells = [{
        "id": s["id"], "icon_file": s["icon_file"], "name": s["name_fr"] if lang == "fr" else s["name_en"],
        "desc": s["desc_fr"] if lang == "fr" else s["desc_en"], "cooldown": s["cooldown_fr"] if lang == "fr" else s["cooldown_en"],
    } for s in summoner_spells]
    return trees, spells


ADDON_DIR = PROJECT / "wow_addon" / "BrokenMetaWeights"


ADDON_CURSEFORGE_URL = "https://www.curseforge.com/wow/addons/broken-meta-hub"
# The 3 addons of the suite (2026-09-30 split): same slugs as ns.SUITE in Hub.lua. Placeholders
# until the CurseForge projects exist -- update both places once the real URLs are known.
ADDON_CURSEFORGE_URLS = {
    "dps": "https://www.curseforge.com/wow/addons/brokendps",
    "crafter": "https://www.curseforge.com/wow/addons/brokencrafter",
    "codex": "https://www.curseforge.com/wow/addons/brokencodex",
}

# The BrokenMeta addon family (2026-10-02): /wow-forever/addon/ shows one tile per addon (download on
# CurseForge + "more info" -> /wow-forever/addon/<id>/). Art: logo/wow_addon_icons/<id>.png.
ADDONS = [
    {"id": "hub", "cf": ADDON_CURSEFORGE_URL, "name": "Broken Meta : Hub",
     "tag": {"fr": "Le hub : DPS, métiers, économie et donjons dans une seule fenêtre.",
             "en": "The hub: DPS, professions, economy and dungeons in one window."}},
    {"id": "dps", "cf": "https://www.curseforge.com/wow/addons/brokendps", "name": "BrokenDPS",
     "tag": {"fr": "La valeur en DPS de chaque objet pour ta spé, tes améliorations et tes poids de stats.",
             "en": "Every item's DPS value for your spec, your upgrades and your stat weights."},
     "title": {"fr": "BrokenDPS : addon DPS pour WoW: Forever (gratuit)", "en": "BrokenDPS: free DPS addon for WoW: Forever"},
     "desc": {"fr": "BrokenDPS, addon gratuit WoW: Forever : valeur DPS de chaque objet dans l'infobulle, tes améliorations et tes poids de stats personnels.",
              "en": "BrokenDPS, free WoW: Forever addon: every item's DPS value in its tooltip, your upgrades and your personal stat weights."},
     "h1": {"fr": "BrokenDPS, l'addon DPS de WoW: Forever", "en": "BrokenDPS, the WoW: Forever DPS addon"},
     "sections": ["dps"]},
    {"id": "crafter", "cf": "https://www.curseforge.com/wow/addons/brokencrafter", "name": "BrokenCrafter",
     "tag": {"fr": "Trouve un artisan disponible, consulte ses recettes ou monte ton métier au meilleur prix.",
             "en": "Find an available crafter, browse their recipes or level a profession at the best price."},
     "title": {"fr": "BrokenCrafter : addon artisans WoW: Forever (gratuit)", "en": "BrokenCrafter: free crafters addon for WoW: Forever"},
     "desc": {"fr": "BrokenCrafter, addon gratuit WoW: Forever : annuaire des artisans disponibles avec leurs recettes, et montée de métier aux prix de l'HV.",
              "en": "BrokenCrafter, free WoW: Forever addon: directory of available crafters with their recipes, and profession leveling at auction house prices."},
     "h1": {"fr": "BrokenCrafter, l'addon artisans de WoW: Forever", "en": "BrokenCrafter, the WoW: Forever crafters addon"},
     "sections": ["prof"]},
    {"id": "codex", "cf": "https://www.curseforge.com/wow/addons/brokencodex", "name": "BrokenCodex",
     "tag": {"fr": "Prix de l'hôtel des ventes, valeur de tes sacs, bonnes affaires et butin des donjons.",
             "en": "Auction house prices, your bags' value, bargains and dungeon loot."},
     "title": {"fr": "BrokenCodex : addon économie et donjons WoW: Forever", "en": "BrokenCodex: economy and dungeons addon, WoW: Forever"},
     "desc": {"fr": "BrokenCodex, addon gratuit WoW: Forever : prix de l'HV dans l'infobulle, valeur de tes sacs, bonnes affaires et butin boss par boss.",
              "en": "BrokenCodex, free WoW: Forever addon: auction prices in tooltips, your bags' value, bargains and boss-by-boss dungeon loot."},
     "h1": {"fr": "BrokenCodex, l'addon économie et donjons de WoW: Forever", "en": "BrokenCodex, the WoW: Forever economy and dungeons addon"},
     "sections": ["eco", "dg"]},
]
ADDON_INDEX_TX = {
    "fr": {"title": "Addons BrokenMeta pour WoW: Forever (gratuits)", "h1": "Les addons BrokenMeta pour WoW: Forever",
           "desc": "Les addons gratuits BrokenMeta pour WoW: Forever : Hub, BrokenDPS, BrokenCrafter et BrokenCodex. Téléchargement sur CurseForge.",
           "intro": "Quatre addons gratuits, tous sur CurseForge : le Hub qui réunit tout, et trois addons dédiés pour ne garder que ce dont tu as besoin.",
           "download": "Télécharger", "more": "Plus d'infos", "home": "Tous les addons"},
    "en": {"title": "BrokenMeta addons for WoW: Forever (free)", "h1": "The BrokenMeta addons for WoW: Forever",
           "desc": "Free BrokenMeta addons for WoW: Forever: Hub, BrokenDPS, BrokenCrafter and BrokenCodex. Download on CurseForge.",
           "intro": "Four free addons, all on CurseForge: the Hub that brings everything together, and three dedicated addons so you only keep what you need.",
           "download": "Download", "more": "More info", "home": "All addons"},
}


def addon_version():
    """The BrokenMeta WoW addon's version, read from its .toc (None if the addon isn't there)."""
    toc = ADDON_DIR / "BrokenMetaWeights.toc"
    if not toc.exists():
        return None
    m = re.search(r"^## Version:\s*(\S+)", toc.read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else None


def localize_en_links(dist: Path) -> int:
    """Point the relative page links of every /en/ page at the /en/ twin of their target (2026-10-13 audit).
    The pages are rendered with root = "../" * depth, and for an /en/ page that depth counts the "en" segment, so root climbs to the SITE root:
    every relative page link of an English page (menu, chips, cards) led to the French page. The language switch uses absolute URLs and is not touched.
    A link is rewritten only when its target is a French page that has an /en/ twin; assets, files and pages without a twin are left alone."""
    import posixpath
    en_dir = dist / "en"
    twins = {p.parent.relative_to(en_dir).as_posix() for p in en_dir.rglob("index.html")}      # "wow-forever/tier-list"; "." is the English home
    href_re = re.compile(r'(\shref=")(?!https?:|//|mailto:|tel:|#|data:|javascript:)([^"#?]*)([^"]*)(")')
    rewritten = 0
    for f in en_dir.rglob("*.html"):
        rel_dir = f.parent.relative_to(dist).as_posix()
        text = f.read_text(encoding="utf-8")
        count = 0

        def fix(m):
            nonlocal count
            href = m.group(2)
            if not href:
                return m.group(0)
            resolved = posixpath.normpath(posixpath.join(rel_dir, href))
            if resolved == "en" or resolved.startswith("en/") or resolved.startswith(".."):
                return m.group(0)
            if resolved not in twins:
                return m.group(0)
            target = "en" if resolved == "." else "en/" + resolved
            count += 1
            return m.group(1) + posixpath.relpath(target, rel_dir) + "/" + m.group(3) + m.group(4)

        new_text = href_re.sub(fix, text)
        if count:
            f.write_text(new_text, encoding="utf-8")
            rewritten += count
    return rewritten


def main() -> None:
    combined = load("tierlist.json")
    champion_stats = load("champion_stats.json")
    leaderboard_json = load("leaderboard.json")
    matchups_json = load("matchups.json")
    comp_history = load("comp_history.json") if (OUT / "comp_history.json").exists() else {"snapshots": []}
    leaderboard_history = load("leaderboard_history.json") if (OUT / "leaderboard_history.json").exists() else {"snapshots": []}
    # Real champion pick-rate/win-rate by role for the League glossary --
    # see lol_run.py / src/tft_tracker/lol_pipeline.py. Optional: until
    # that pipeline has been run at least once, lol_champion_role_stats
    # stays {} and every champion keeps the honest "en développement"
    # badge (see lol_champion_detail_view) instead of a KeyError.
    lol_role_stats_raw = load("lol_champion_role_stats.json") if (OUT / "lol_champion_role_stats.json").exists() else {"by_champion": {}}
    lol_role_stats_by_champion: dict = lol_role_stats_raw.get("by_champion", {})
    # Same "start empty, need 2+ real snapshots" pattern as comp_history
    # above, for /league/tendances/ -- see lol_pipeline.py's
    # _append_lol_role_history. Empty until this pipeline has run on at
    # least two different days.
    lol_role_history = load("lol_role_stats_history.json") if (OUT / "lol_role_stats_history.json").exists() else {"snapshots": []}
    # Real avg-LP-per-region history for /league/leaderboard/world-stat/ --
    # see lol_pipeline.py's _append_lol_leaderboard_history. Same "start
    # empty, need 2+ snapshots for an actual line" pattern as TFT's own
    # leaderboard_history.json above.
    lol_leaderboard_history = load("lol_leaderboard_history.json") if (OUT / "lol_leaderboard_history.json").exists() else {"snapshots": []}
    # Real per-elo-bracket role stats (mid=Gold/Platinum, high=Emerald/
    # Diamond, apex=Master+) for /league/tier-list/<bracket>/ -- see
    # lol_pipeline.py's LOL_TIER_TO_ELO_BRACKET/build_elo_bracket_output.
    # Only ever produced by a LIVE collection run (a cached match carries
    # no record of which bracket it came from), so this stays {} -- every
    # bracket page honestly shows "not enough data yet" -- until that has
    # actually happened at least once.
    lol_role_stats_by_elo_raw = load("lol_role_stats_by_elo.json") if (OUT / "lol_role_stats_by_elo.json").exists() else {"by_bracket": {}}
    lol_role_stats_by_bracket: dict = lol_role_stats_by_elo_raw.get("by_bracket", {})
    # Real most-built items and real lane matchups -- see lol_run.py
    # --items-out/--matchups-out, same collection run as the role stats
    # above. Optional the same way: {} until the pipeline has produced
    # them, and lol_champion_detail_view() falls back to an honest
    # "not enough data" note per section either way.
    lol_items_stats_raw = load("lol_champion_items.json") if (OUT / "lol_champion_items.json").exists() else {"by_champion": {}}
    lol_items_by_champion: dict = lol_items_stats_raw.get("by_champion", {})
    lol_matchups_raw = load("lol_matchups.json") if (OUT / "lol_matchups.json").exists() else {"by_role": {}}
    lol_matchups_by_role: dict = lol_matchups_raw.get("by_role", {})
    lol_runes_raw = load("lol_champion_runes.json") if (OUT / "lol_champion_runes.json").exists() else {"by_champion": {}}
    lol_runes_by_champion: dict = lol_runes_raw.get("by_champion", {})
    # Precomputed by the separate compute_gameplans.py (real Monte Carlo
    # simulation, ~5-7s/comp -- far too slow to run from here, which needs
    # to stay fast for routine template/CSS iteration). {comp_key: [{"tab",
    # "title", "description"}, ...]}. Missing/empty until that script has
    # been run at least once; comps without an entry just show no gameplan
    # section rather than erroring.
    gameplans_by_key = load("gameplans.json") if (OUT / "gameplans.json").exists() else {}

    # ---- Fresh clean output dir ----
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    images = ImageCache(DIST)

    # ---- Real champion + item image URLs (same CDragon source as the Artifact) ----
    raw_image_map = build_champion_image_map(SET_MUTATOR, refresh=False)
    info_by_name = {info["name"]: info for info in raw_image_map.values()}

    # ---- French display text (champion ability, trait/family, item/augment
    # name+desc) -- Community Dragon publishes the same data per Riot locale
    # (verified live: cdragon/tft/fr_fr.json exists, real official French
    # text, not machine translation). Icons/slugs/URLs/cross-referencing
    # everywhere else in this build stay keyed off the English data above
    # (unchanged) -- these are read-only translation lookups joined back
    # onto that existing identity by apiName/clean_id, applied only where a
    # page is actually rendered for lang == "fr" (see each render loop
    # below). Fetched once here regardless of how many languages the site
    # ends up with, same caching (data/raw/_cdragon_tft_fr_fr.json) as the
    # English file.
    champ_text_fr_by_id = build_locale_champion_text_map(SET_MUTATOR, locale="fr_fr", refresh=False)
    info_by_name_fr = {info["name"]: champ_text_fr_by_id.get(cid, {}) for cid, info in raw_image_map.items()}
    _trait_api_to_en = build_locale_trait_name_map(SET_MUTATOR, locale="en_us", refresh=False)
    _trait_api_to_fr = build_locale_trait_name_map(SET_MUTATOR, locale="fr_fr", refresh=False)
    TRAIT_NAME_FR = {en: _trait_api_to_fr[api] for api, en in _trait_api_to_en.items() if api in _trait_api_to_fr}
    _family_docs_fr_by_fr_name = build_family_docs(SET_MUTATOR, locale="fr_fr")
    FAMILY_DOCS_FR = {en: _family_docs_fr_by_fr_name[fr] for api, en in _trait_api_to_en.items()
                       if (fr := _trait_api_to_fr.get(api)) and fr in _family_docs_fr_by_fr_name}
    item_text_fr_by_api = build_locale_item_text_map(locale="fr_fr", refresh=False)

    # Real item names for icon tooltips: match data only gives internal ids
    # ("Mosher_Emblem" is the Slayer Emblem, "Emblem_CHANGEME" the Prodigy
    # Emblem in Set 19). Keyed by the same clean id the comps use; the set's
    # own "DA_" record wins over older records that clean to the same id.
    from tft_tracker.comp_signature import clean_id as _clean_item_id

    def _item_names(locale: str) -> dict[str, str]:
        out: dict[str, str] = {}
        for api, rec in sorted(build_locale_item_text_map(locale=locale, refresh=False).items(),
                               key=lambda kv: kv[0].startswith("DA_")):
            if rec.get("name"):
                out[_clean_item_id(api)] = rec["name"]
        return out
    ITEM_NAME = {"fr": _item_names("fr_fr"), "en": _item_names("en_us")}

    def trait_label(name: str, lang: str) -> str:
        return TRAIT_NAME_FR.get(name, name) if lang == "fr" else name

    # Gameplan tab labels: real, hand-written per language (unlike the step
    # title/description text below them, which stays French-only -- see
    # gameplan_fr_only). Keyed by generate_gameplan()'s stable "tab" value,
    # not parsed from any generated text.
    GAMEPLAN_TAB_LABELS = {
        "fr": {"reroll": "Reroll", "level_up": "Montée de niveau", "complete_board": "Compléter le board", "end_game": "Fin de partie"},
        "en": {"reroll": "Reroll", "level_up": "Level up", "complete_board": "Complete the board", "end_game": "End of game"},
    }

    def gameplan_tab_label(tab_key: str, lang: str) -> str:
        return GAMEPLAN_TAB_LABELS.get(lang, GAMEPLAN_TAB_LABELS["fr"]).get(tab_key, tab_key)

    def localize_champion_vm(d: dict, lang: str) -> dict:
        """d (champion_vms) is built once and reused for both languages --
        this returns a shallow copy with just ability_name/ability_desc
        swapped for the French text when lang == 'fr', everything else
        (icons, slug, tier, comps, traits...) untouched."""
        if lang != "fr":
            return d
        fr = info_by_name_fr.get(d["name"])
        if not fr:
            return d
        return {**d, "ability_name": fr.get("ability_name") or d["ability_name"],
                "ability_desc": fr.get("ability_desc") or d["ability_desc"]}

    def localize_family(f: dict, lang: str) -> dict:
        if lang != "fr":
            return f
        fr = FAMILY_DOCS_FR.get(f["name"])
        if not fr:
            return f
        bp_texts = fr.get("breakpoint_text", [])
        breakpoints = [{**bp, "text": bp_texts[i]} if i < len(bp_texts) and bp_texts[i] else bp
                       for i, bp in enumerate(f["breakpoints"])]
        return {**f, "intro": fr.get("intro") or f["intro"], "breakpoints": breakpoints}

    def localize_item(it: dict, lang: str) -> dict:
        if lang != "fr":
            return it
        out = dict(it)
        fr = item_text_fr_by_api.get(it.get("api_name"))
        if fr:
            out["name"] = fr.get("name") or it["name"]
            out["desc"] = fr.get("desc") or it["desc"]
        _fr_desc = (item_text_fr_by_api.get(it.get("desc_api")) or {}).get("desc")
        if (not fr or not fr.get("desc")) and _fr_desc:
            out["desc"] = _fr_desc
        if it.get("composition"):
            out["composition"] = [
                {**c, "name": (item_text_fr_by_api.get(c.get("api_name")) or {}).get("name") or c["name"]}
                for c in it["composition"]
            ]
        return out

    def localize_augment(a: dict, lang: str) -> dict:
        if lang != "fr":
            return a
        fr = item_text_fr_by_api.get(a.get("api_name"))
        if not fr:
            return a
        return {**a, "name": fr.get("name") or a["name"], "desc": fr.get("desc") or a["desc"]}

    # ---- Team Planner copy button (ported from the Artifact) -- format
    # confirmed by extracting metatft.com's own (working) encoder out of its
    # Redux store: header "02" (not "01" -- that's only for TFTSet13/
    # TFTSet4_Act2), each of 10 slots is CDragon's `team_planner_code` field
    # zero-padded to 3 hex digits (not 2, not 4), blank = "000". See
    # build_team_planner_codes()'s docstring in champion_images.py for the
    # two earlier wrong versions this replaced, both rejected by the user's
    # live in-game test. Computed here (ahead of the Team Builder block
    # below, which also needs it per-champion) rather than at its original
    # spot further down. ----
    champ_name_map = {cid: info["name"] for cid, info in raw_image_map.items()}
    planner_codes = build_team_planner_codes(SET_MUTATOR, name_map=champ_name_map, refresh=False)
    PLANNER_HEADER = "01" if SET_MUTATOR in ("TFTSet13", "TFTSet4_Act2") else "02"

    # ---- Team Builder: full static roster + trait breakpoints. Unlike
    # every other page on the site, this doesn't depend on match data at
    # all -- raw_image_map already has every real champion in the set
    # (traits non-empty filters out neutral board hazards like Murk Wolf),
    # so a low-sample-size run still gets a complete picker. ----
    builder_champions = []
    for info in raw_image_map.values():
        if not info.get("traits"):
            continue
        slug = slugify(info["name"])
        images.champion(slug, info["icon"])
        code = planner_codes.get(info["name"])
        builder_champions.append({
            "name": info["name"], "slug": slug, "cost": info["cost"], "traits": info["traits"],
            "planner_code": f"{code:03x}" if code is not None else None,
        })
    builder_champions.sort(key=lambda c: (c["cost"] or 0, c["name"]))

    builder_traits = []
    for trait in build_trait_data(SET_MUTATOR, refresh=False):
        slug = slugify(trait["name"])
        images.trait(slug, trait["icon"])
        builder_traits.append({"name": trait["name"], "name_fr": trait_label(trait["name"], "fr"),
                                "slug": slug, "effects": trait["effects"]})
    trait_by_name = {t["name"]: t for t in builder_traits}

    # Same catalog/slugs/icons as the Glossary's item list (build_full_item_catalog
    # + item_text_fr_by_api, both already computed above) -- reused as-is so
    # the Team Builder's item picker shares icon files with the rest of the
    # site instead of a second, possibly-diverging item list.
    builder_items = []
    for it in build_full_item_catalog(SET_MUTATOR, id_prefix="DA_"):
        slug = slugify(it["clean_id"])
        if it["icon"]:
            images.item(slug, it["icon"])
        fr = item_text_fr_by_api.get(it.get("api_name")) or {}
        builder_items.append({"name": it["name"], "name_fr": fr.get("name") or it["name"], "slug": slug})
    builder_items.sort(key=lambda i: i["name"])

    def champion_trait_chips(champ_name: str) -> list[dict]:
        """[{"name","slug"}] for a champion's real traits (same icons as
        the Team Builder) -- used on the champion sheet and its hover
        tooltip, neither of which showed this before."""
        info = info_by_name.get(champ_name, {})
        return [{"name": t, "slug": trait_by_name[t]["slug"]} for t in info.get("traits", []) if t in trait_by_name]

    def compute_comp_traits(core_units: list[dict]) -> list[dict]:
        """Same active/next-threshold math as the Team Builder's client-side
        renderTraitPanel(), run once here instead: how many of this comp's
        core units share each trait, and whether that's enough to be active.
        Only traits with at least one unit are returned (a comp's incidental
        1-of-a-trait units still show, same as the Team Builder)."""
        counts: dict[str, int] = {}
        for u in core_units or []:
            for t in info_by_name.get(u["champion"], {}).get("traits", []):
                counts[t] = counts.get(t, 0) + 1
        rows = []
        for trait in builder_traits:
            count = counts.get(trait["name"], 0)
            if not count:
                continue
            effects = trait["effects"]  # ascending by min_units
            active_idx = -1
            for i, e in enumerate(effects):
                if count >= e["min_units"]:
                    active_idx = i
            next_min = effects[active_idx + 1]["min_units"] if active_idx + 1 < len(effects) else None
            rows.append({
                "name": trait["name"], "slug": trait["slug"], "count": count,
                "active": active_idx >= 0, "tier": active_idx if active_idx >= 0 else None,
                "next_min": next_min,
            })
        rows.sort(key=lambda r: (not r["active"], -r["count"]))
        return rows

    (DIST / "assets" / "data").mkdir(parents=True, exist_ok=True)
    (DIST / "assets" / "data" / "builder.json").write_text(
        json.dumps({
            "champions": builder_champions, "traits": builder_traits, "items": builder_items,
            "plannerHeader": PLANNER_HEADER, "setMutator": SET_MUTATOR,
        }, ensure_ascii=False), encoding="utf-8")

    # Same classification derive_comp() uses to pick a comp's carry (see
    # comp_signature.py) -- published below as its own data file so
    # MetaScope's worker (a live Riot-ID lookup for players we DON'T
    # already track, running comp derivation itself for an arbitrary game)
    # stays in lockstep with this exact site build, not a copy that can
    # drift out of sync.
    item_offense = classify_item_offense(SET_MUTATOR)

    def team_planner_code(core_units: list[dict]) -> str:
        if not planner_codes:
            return ""  # no Team Planner codes published for this set yet: no copy button rather than an empty code
        slots = []
        for u in (core_units or [])[:10]:
            code = planner_codes.get(u["champion"])
            slots.append(f"{code:03x}" if code is not None else "000")
        while len(slots) < 10:
            slots.append("000")
        return PLANNER_HEADER + "".join(slots) + SET_MUTATOR

    by_region = load("tierlist_by_region.json") if (OUT / "tierlist_by_region.json").exists() else {"regions": {}}
    by_rank = load("tierlist_by_rank.json") if (OUT / "tierlist_by_rank.json").exists() else {"ranks": {}}

    all_comps_raw = combined["comps"]
    comps_filtered = filter_quality(all_comps_raw)
    comps_by_key = {c["key"]: c for c in all_comps_raw}
    hors_meta_comps, comp_archive = build_hors_meta_comps(
        comps_filtered, observed_at=combined.get("observed_at")
    )
    if hors_meta_comps:
        print(f"Hors Meta: {len(hors_meta_comps)} previously-published comp(s) kept archived "
              f"(didn't clear the live quality bar this refresh): "
              + ", ".join(c["label"] for c in hors_meta_comps))

    region_raw_filtered = {r: filter_quality(payload["comps"]) for r, payload in by_region["regions"].items()}
    rank_raw_filtered = {b: filter_quality(payload["comps"]) for b, payload in by_rank["ranks"].items()}

    needed_items: set[str] = set()
    for pool in [comps_filtered, hors_meta_comps, *region_raw_filtered.values(), *rank_raw_filtered.values()]:
        for c in pool:
            for u in c.get("core_units", []):
                needed_items.update(u.get("items") or [])
            for combo in c.get("item_combo_stats", []):
                needed_items.update(combo.get("items") or [])
    for champ in champion_stats["champions"]:
        for ti in champ.get("top_items", []):
            needed_items.add(ti["item"])
        for combo in champ.get("item_combo_stats", []):
            needed_items.update(combo.get("items") or [])
    item_image_map = build_item_image_map(needed_items, id_prefix="DA_")

    def champ_slug_and_download(name: str) -> str:
        slug = slugify(name)
        info = info_by_name.get(name)
        if info and info.get("icon"):
            images.champion(slug, info["icon"])
        return slug

    def item_slug_and_download(name: str) -> str:
        slug = slugify(name)
        url = item_image_map.get(name)
        if url:
            images.item(slug, url)
        return slug

    # ---- Leaderboard: real ladder sightings index (same as the Artifact's compSightings) ----
    comp_sightings: dict[str, list[dict]] = {}
    for region, rows in leaderboard_json["regions"].items():
        for p in rows:
            for g in p.get("recentComps", []):
                comp_sightings.setdefault(g["compKey"], []).append({
                    "region": region, "rank": p["rank"], "riot_id": p["riotId"],
                    "tier": p["tier"], "lp": p["leaguePoints"], "placement": g["placement"],
                })

    matchups_by_comp: dict[str, list[dict]] = {}
    for m in matchups_json["matchups"]:
        matchups_by_comp.setdefault(m["comp_a"], []).append(
            {"opp": m["comp_b"], "opp_label": m["comp_b_label"], "encounters": m["encounters"], "ahead": m["a_ahead_rate"]})
        matchups_by_comp.setdefault(m["comp_b"], []).append(
            {"opp": m["comp_a"], "opp_label": m["comp_a_label"], "encounters": m["encounters"], "ahead": m["b_ahead_rate"]})

    history_by_key: dict[str, list[dict]] = {}
    for snap in comp_history.get("snapshots", []):
        for key, row in snap.get("comps", {}).items():
            history_by_key.setdefault(key, []).append({
                "date": snap["date"], "avgPlacement": row["avgPlacement"], "tier": row.get("tier"),
                "play_count": row.get("playCount", 0),
            })
    for rows in history_by_key.values():
        rows.sort(key=lambda r: r["date"])

    def trend_for(key: str) -> dict | None:
        hist = history_by_key.get(key, [])
        if len(hist) < 2:
            return None
        prev, latest = hist[-2], hist[-1]
        delta = prev["avgPlacement"] - latest["avgPlacement"]
        if abs(delta) < 0.3:
            return {"state": "stable", "arrow": "=", "delta": abs(delta)}
        return {"state": "up" if delta > 0 else "down", "arrow": "▲" if delta > 0 else "▼", "delta": abs(delta)}

    # ---- Per-comp derived view-model ----
    def build_core_units_display(units: list[dict], carry: str | None) -> list[dict]:
        top_set = units_worth_itemizing(units, carry)
        out = []
        for u in units:
            is_top = u["champion"] in top_set
            complete = [i for i in (u.get("items") or []) if is_complete_item(i)]
            shown = complete[:3] if is_top else [i for i in complete if is_emblem(i)]
            out.append({
                "champion": u["champion"], "slug": champ_slug_and_download(u["champion"]),
                "cost": u.get("cost"), "three_star": (u.get("threeStarRate") or 0) >= 0.5, "is_top": is_top,
                "shown_items": [{"name": ITEM_NAME["en"].get(n, n), "name_fr": ITEM_NAME["fr"].get(n),
                                 "slug": item_slug_and_download(n)} for n in shown],
            })
        return out

    def build_row_vm(c: dict) -> dict:
        """The fields a list row needs -- used directly for region/rank/tier
        list pages, and as the base build_comp_vm() extends with full fiche
        detail for the one canonical /compo/<slug>/ page per comp."""
        tier = c["tier"]
        carry = c.get("carry")
        core_display = build_core_units_display(c.get("core_units") or [], carry)
        return {
            "key": c["key"], "slug": slugify(c["key"]),
            "label": c["label"], "tier": tier, "tier_var": TIER_VAR.get(tier, "var(--gray)"),
            "playstyle_tag": c.get("playstyle_tag"), "playstyle_cat": playstyle_cat(c.get("playstyle_tag")),
            "display_label": f"{c['label']} {c['playstyle_tag']}" if c.get("playstyle_tag") else c["label"],
            "carry": carry, "carry_slug": champ_slug_and_download(carry) if carry else None,
            "core_units_display": core_display,
            # Ranked same as derive_comp() ranks them (most-activated first) --
            # traits[0] is this comp's single IDENTITY trait (same one baked
            # into `key`/`label`), used by the Glossary's family pages to find
            # "comps actually BUILT AROUND this family" rather than every comp
            # that merely has a unit or two carrying it as a minor tag.
            "traits": c.get("traits") or [],
            "avg_placement": c["avg_placement"], "top4_pct": pct(c["top4_rate"]),
            # Display order only -- see tierlist.py's build_tier_list for why
            # a small-sample comp's real avg_placement/top4_pct above must
            # never be touched (that promise is on the homepage itself), but
            # sorting BY that raw number would put the exact same outlier
            # right back at the top of its tier even after ranking_score_*
            # correctly kept it out of a higher one. Falls back to the real
            # number for rows that never went through tierlist.py's ranking
            # (Hors Meta comps carry whatever score they had when archived).
            "sort_placement": c.get("ranking_score_placement", c["avg_placement"]),
            # Sample confidence (see /methodologie/): High once a comp's own
            # sample clears 2x SHRINKAGE_PRIOR_GAMES -- at that point its own
            # data already outweighs the population prior 2:1, so shrinkage
            # barely moves it (Solar_Xayah, 5528 games, is a real example:
            # 51.8% shrunk vs 51.86% raw). Medium above MIN_PLAY_COUNT*3:
            # still gets meaningfully corrected but isn't right at the
            # publish floor. Low is everything just past the 100-game bar,
            # where shrinkage is doing real, necessary work.
            "confidence_level": ("High" if c["play_count"] >= SHRINKAGE_PRIOR_GAMES * 2
                                  else "Medium" if c["play_count"] >= MIN_PLAY_COUNT * 3
                                  else "Low"),
            "play_count": c["play_count"], "play_rate": c.get("play_rate", 0),
            "contestation_index": c.get("contestation_index", 0), "contestation_level": c.get("contestation_level", "Low"),
            "level_badge_n": (re.search(r"\d+", c["level_badge"]).group() if c.get("level_badge") else None),
            "trend": trend_for(c["key"]),
            "planner_code": team_planner_code(c.get("core_units")),
            # Matches the Artifact's matchesSearch(): comp name, carry, and
            # every champion on the board -- so searching "renekton" finds
            # every comp featuring him even when he isn't the named carry.
            "search_blob": " ".join(filter(None, [
                c["label"], carry, c.get("playstyle_tag"), *[u["champion"] for u in core_display],
            ])).lower(),
            # Hors Meta (see build_hors_meta_comps): is_hors_meta drives the
            # comp.html disclaimer banner; last_known_tier/last_seen_date_iso
            # are only meaningful when it's set. Kept as a raw ISO date (not
            # pre-formatted) because this view-model is built once and reused
            # for both languages -- comp.html formats it per-language via the
            # short_date Jinja global, same pattern as patch_notes.html's dates.
            "is_hors_meta": c.get("is_hors_meta", False),
            "last_known_tier": c.get("last_known_tier"),
            "last_seen_date_iso": c.get("_last_seen"),
        }

    def build_comp_vm(c: dict) -> dict:
        row = build_row_vm(c)
        core_display = row["core_units_display"]
        top_champs_in_order = [u["champion"] for u in core_display if u["is_top"]]

        combo_blocks = []
        for champ in top_champs_in_order:
            rows = [r for r in c.get("item_combo_stats", []) if r["champion"] == champ][:10]
            if not rows:
                continue
            combo_blocks.append({
                "champion": champ, "slug": champ_slug_and_download(champ),
                "rows": [{"item_icons": [{"name": n, "slug": item_slug_and_download(n)} for n in r["items"]],
                          "avg_placement": r["avgPlacement"]} for r in rows],
            })

        sightings = sorted(comp_sightings.get(c["key"], []), key=lambda s: s["placement"])[:20]

        mu_rows = sorted([m for m in matchups_by_comp.get(c["key"], []) if m["encounters"] >= 4],
                          key=lambda m: -m["encounters"])[:20]
        matchups = []
        for m in mu_rows:
            opp = comps_by_key.get(m["opp"])
            matchups.append({
                "side": "ahead" if m["ahead"] >= 0.5 else "behind",
                "opp_label": opp["label"] if opp else m["opp_label"],
                "opp_url_slug": slugify(m["opp"]),
                "opp_slug": champ_slug_and_download(opp["carry"]) if opp and opp.get("carry") else None,
                "encounters": m["encounters"], "pct": pct(m["ahead"]), "pct_int": round(m["ahead"] * 100),
            })

        variants_raw = c.get("board_variants") or []
        board_variants = []
        base_units = variants_raw[0]["units"] if variants_raw else []
        for v in variants_raw:
            removed = [u for u in base_units if u not in v["units"]]
            added = [u for u in v["units"] if u not in base_units]
            board_variants.append({
                "icons": [(champ_slug_and_download(u), u) for u in v["units"]],
                "removed": [(champ_slug_and_download(u), u) for u in removed],
                "added": [(champ_slug_and_download(u), u) for u in added],
                "share_pct": pct(v["share"]), "avg_placement": v["avgPlacement"],
            })

        bs = c.get("bonus_slots") or {}
        bonus_base = None
        bonus_groups = []
        if bs.get("coreSize"):
            bonus_base = {"core_size": bs["coreSize"], "avg_placement": bs.get("coreAvgPlacement"), "games": bs.get("coreGames")}
            if bs.get("plusOne"):
                bonus_groups.append({
                    "kind": "plus_one_title", "total_units": bs["coreSize"] + 1,
                    "rows": [{"icons": [(champ_slug_and_download(ch), ch) for ch in row["champions"]],
                              "names": " + ".join(row["champions"]), "avg_placement": row["avgPlacement"], "games": row["games"]}
                             for row in bs["plusOne"]],
                })
            if bs.get("plusTwo"):
                bonus_groups.append({
                    "kind": "plus_two_title", "total_units": bs["coreSize"] + 2,
                    "rows": [{"icons": [(champ_slug_and_download(ch), ch) for ch in row["champions"]],
                              "names": " + ".join(row["champions"]), "avg_placement": row["avgPlacement"], "games": row["games"]}
                             for row in bs["plusTwo"]],
                })

        similar = []
        for v in c.get("similar_variants") or []:
            similar.append({
                "label": v["label"], "carry": v.get("carry"),
                "carry_slug": champ_slug_and_download(v["carry"]) if v.get("carry") else None,
                "board_size": v["boardSize"], "play_count": v["playCount"], "avg_placement": v["avgPlacement"],
            })

        row.update({
            "item_combo_blocks": combo_blocks,
            "ladder_sightings": sightings,
            "matchups": matchups,
            "board_variants": board_variants,
            "bonus_base": bonus_base, "bonus_groups": bonus_groups,
            "similar_variants": similar,
            "comp_traits": compute_comp_traits(c.get("core_units")),
            "gameplan": gameplans_by_key.get(c["key"]) or [],
            "sparkline": build_comp_sparkline(history_by_key.get(c["key"], [])),
        })
        return row

    TIER_SORT = {"S": 0, "A": 1, "B": 2, "C": 3}

    def sorted_rows(raw_comps: list[dict]) -> list[dict]:
        rows = [build_row_vm(c) for c in raw_comps]
        rows.sort(key=lambda c: (TIER_SORT.get(c["tier"], 4), c["sort_placement"]))
        return rows

    print(f"Building {len(comps_filtered)} comp pages ({len(hors_meta_comps)} Hors Meta)..."
          if hors_meta_comps else f"Building {len(comps_filtered)} comp pages...")
    comp_vms = [build_comp_vm(c) for c in comps_filtered + hors_meta_comps]
    comp_vms.sort(key=lambda c: (TIER_SORT.get(c["tier"], 4), c["sort_placement"]))
    # Comps that passed the quality filter, plus Hors Meta ones (see
    # build_hors_meta_comps), get a real /compo/<slug>/ page -- used below to
    # decide whether a player's recent-game row links to a real fiche or
    # shows as plain (unlinked) text.
    comp_vm_by_key = {c["key"]: c for c in comp_vms}
    # A match-up opponent with no comp page of its own (too few games to be built) is shown without a link (it led to a 404).
    _built_comp_slugs = {c["slug"] for c in comp_vms}
    for _vm in comp_vms:
        for _mu in _vm.get("matchups") or []:
            if _mu.get("opp_url_slug") not in _built_comp_slugs:
                _mu["opp_url_slug"] = None

    # ---- Tendances: biggest movers since the previous data refresh, from
    # the exact same comp_history.json snapshots that already back each
    # comp row's small trend arrow (trend_for above) -- that arrow is the
    # only place this data was ever surfaced before. Compares the two most
    # recent snapshot DATES globally (not per-comp) since every comp in one
    # pipeline run gets the same snapshot date; a comp missing from either
    # snapshot (new this cycle, or no longer live) is skipped rather than
    # guessed at. Real placement swings only -- not tier changes, since a
    # comp can cross a tier boundary on a tiny move near a cutoff while a
    # comp with a much bigger real swing stays within its tier. ----
    snapshot_dates = sorted({s["date"] for s in comp_history.get("snapshots", [])})
    latest_snap_date = snapshot_dates[-1] if snapshot_dates else None
    prev_snap_date = snapshot_dates[-2] if len(snapshot_dates) >= 2 else None

    def build_trend_rows(min_delta: float = 0.05, top_n: int = 15) -> tuple[list[dict], list[dict]]:
        if not prev_snap_date:
            return [], []
        movers = []
        for key, hist in history_by_key.items():
            by_date = {h["date"]: h["avgPlacement"] for h in hist}
            if latest_snap_date not in by_date or prev_snap_date not in by_date:
                continue
            c = comp_vm_by_key.get(key)
            if not c or c.get("is_hors_meta"):
                continue
            prev_p, latest_p = by_date[prev_snap_date], by_date[latest_snap_date]
            delta = prev_p - latest_p  # positive == placement improved (lower number)
            if abs(delta) < min_delta:
                continue
            movers.append({
                "slug": c["slug"], "display_label": c["display_label"], "tier": c["tier"], "tier_var": c["tier_var"],
                "carry_slug": c.get("carry_slug"), "carry": c.get("carry"),
                # Identity trait (English name, raw -- not a slug): the social
                # content studio's build_digest.py already knows how to turn
                # this into a real trait icon slug via its own builder.json
                # read, same lookup it already does for top_comps().
                "identity_trait": c["traits"][0] if c.get("traits") else None,
                "prev_placement": round(prev_p, 2), "latest_placement": round(latest_p, 2), "delta": round(abs(delta), 2),
            })
        risers = sorted((m for m in movers if m["latest_placement"] < m["prev_placement"]), key=lambda m: -m["delta"])[:top_n]
        fallers = sorted((m for m in movers if m["latest_placement"] > m["prev_placement"]), key=lambda m: -m["delta"])[:top_n]
        return risers, fallers

    trend_risers, trend_fallers = build_trend_rows()
    print(f"Trends: {len(trend_risers)} risers, {len(trend_fallers)} fallers "
          f"({prev_snap_date} -> {latest_snap_date})." if prev_snap_date else "Trends: only one snapshot so far, skipped.")

    # Handed to social_content/build_digest.py so its own "biggest riser/
    # faller" talking point comes from this EXACT canonical list -- the same
    # one /tendances/ shows live -- instead of a second, separately-derived
    # (and slightly different: no Hors Meta exclusion, no min_delta noise
    # filter) copy of the same computation living only in that tool.
    (OUT / "trends_digest.json").write_text(json.dumps({
        "prev_date": prev_snap_date, "latest_date": latest_snap_date,
        "risers": trend_risers, "fallers": trend_fallers,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- Tier changelog (/changements/): every comp whose LETTER TIER
    # actually crossed a boundary between the last two snapshots -- a
    # different cut than /tendances/ above, which ranks by raw placement
    # delta and can miss a comp that just barely flipped from B to A (small
    # delta, but a real, visible change on every list page) while surfacing
    # a big placement swing that never crossed a tier line at all. Each
    # snapshot already carries its own tier per comp (comp_history.json),
    # so this is a straight comparison, no new data needed.
    #
    # A real trap here, caught in this session's own review: a raw
    # comparison flagged 404 tier-changed keys between two snapshots, but
    # 89% of them (360/404) had under 300 games in the PREVIOUS snapshot --
    # exactly the small-sample regime the whole tier system already applies
    # empirical-Bayes shrinkage to correct for (see MIN_PLAY_COUNT /
    # SHRINKAGE_PRIOR_GAMES above). A comp reclassifying as its own sample
    # simply grows past that noisy zone isn't a real change worth reporting
    # -- it's the estimate becoming more accurate, not the meta moving. So
    # the PREVIOUS reading must already clear the site's own "Medium"
    # confidence bar (play_count >= MIN_PLAY_COUNT * 3) before a flip counts;
    # what's left after that filter lines up with the real mid-window
    # balance patch (18.2, 2026-09-10) instead of sampling noise.
    def build_tier_changelog() -> tuple[list[dict], list[dict]]:
        if not prev_snap_date:
            return [], []
        changes = []
        for key, hist in history_by_key.items():
            by_date = {h["date"]: h for h in hist}
            prev_row, latest_row = by_date.get(prev_snap_date), by_date.get(latest_snap_date)
            if not prev_row or not latest_row:
                continue
            prev_tier, latest_tier = prev_row["tier"], latest_row["tier"]
            if not prev_tier or not latest_tier or prev_tier == latest_tier:
                continue
            if prev_tier not in TIER_SORT or latest_tier not in TIER_SORT:
                continue  # e.g. Hors Meta's "HM" -- never a real S/A/B/C move
            if prev_row["play_count"] < MIN_PLAY_COUNT * 3:
                continue  # prev reading too small-sample to trust the flip
            c = comp_vm_by_key.get(key)
            if not c or c.get("is_hors_meta"):
                continue
            changes.append({
                "slug": c["slug"], "display_label": c["display_label"],
                "carry_slug": c.get("carry_slug"), "carry": c.get("carry"),
                "prev_tier": prev_tier, "prev_tier_var": TIER_VAR.get(prev_tier, "var(--gray)"),
                "latest_tier": latest_tier, "latest_tier_var": TIER_VAR.get(latest_tier, "var(--gray)"),
                "jump": abs(TIER_SORT[latest_tier] - TIER_SORT[prev_tier]),
            })
        promotions = sorted((c for c in changes if TIER_SORT[c["latest_tier"]] < TIER_SORT[c["prev_tier"]]),
                             key=lambda c: (-c["jump"], c["display_label"]))
        demotions = sorted((c for c in changes if TIER_SORT[c["latest_tier"]] > TIER_SORT[c["prev_tier"]]),
                            key=lambda c: (-c["jump"], c["display_label"]))
        return promotions, demotions

    tier_promotions, tier_demotions = build_tier_changelog()
    print(f"Tier changelog: {len(tier_promotions)} promoted, {len(tier_demotions)} demoted "
          f"({prev_snap_date} -> {latest_snap_date})." if prev_snap_date else "Tier changelog: only one snapshot so far, skipped.")

    # ---- Counter Finder (/contres/): a searchable version of the "Counters"
    # section every comp page already shows (matchups_by_comp above), scoped
    # to the whole site instead of one comp at a time. Ships as one static
    # JSON (assets/js/counter-finder.js does the search + render client-side,
    # same pattern as rank-filter.js/comp-index.json), keyed by comp key so
    # the search box's autocomplete (comp-index.json, already shipped for
    # MetaScope's worker) can resolve straight into it with no extra lookup.
    # Only real, currently-published comps are included -- an opponent with
    # no real page (didn't clear MIN_PLAY_COUNT this cycle) still shows up
    # by name, just unlinked, exactly like comp.html's own matchups section.
    matchup_finder_data: dict[str, list[dict]] = {}
    for key, rows in matchups_by_comp.items():
        c = comp_vm_by_key.get(key)
        if not c or c.get("is_hors_meta"):
            continue
        mu_rows = sorted((m for m in rows if m["encounters"] >= 4), key=lambda m: -m["encounters"])[:40]
        entries = []
        for m in mu_rows:
            opp = comp_vm_by_key.get(m["opp"])
            entries.append({
                "oppLabel": opp["display_label"] if opp else m["opp_label"],
                "oppSlug": opp["slug"] if (opp and not opp.get("is_hors_meta")) else None,
                "oppTier": opp["tier"] if opp else None, "oppTierVar": opp["tier_var"] if opp else None,
                "encounters": m["encounters"], "aheadPct": round(m["ahead"] * 100),
            })
        if entries:
            matchup_finder_data[key] = entries
    print(f"Counter Finder: {len(matchup_finder_data)} comps with real matchup data.")

    region_rows = {r: sorted_rows(rows) for r, rows in region_raw_filtered.items()}
    rank_rows = {b: sorted_rows(rows) for b, rows in rank_raw_filtered.items()}
    # A comp that clears the bar in one region/rank but not overall has no /compo/ page: its row is shown without a link.
    for _rows in [*region_rows.values(), *rank_rows.values()]:
        for _r in _rows:
            _r["no_page"] = _r["slug"] not in _built_comp_slugs

    # ---- Champions ----
    def build_champion_vm(d: dict) -> dict:
        slug = champ_slug_and_download(d["id"])
        combos = (d.get("item_combo_stats") or [])[:10]
        rows_for_champ = [c for c in comp_vms if any(u["champion"] == d["id"] for u in c["core_units_display"])]
        order = {"S": 0, "A": 1, "B": 2, "C": 3}
        rows_for_champ.sort(key=lambda c: (order.get(c["tier"], 4), c["sort_placement"]))
        info = info_by_name.get(d["id"], {})
        return {
            "name": d["id"], "slug": slug, "tier": d.get("tier", "?"), "tier_var": TIER_VAR.get(d.get("tier"), "var(--gray)"),
            "pick_rate_pct": pct(d["pick_rate"]), "pick_rate": d["pick_rate"],
            "avg_placement": d["avg_placement"], "top4_pct": pct(d["top4_rate"]), "top4_rate": d["top4_rate"],
            "ranking_score_top4": d.get("ranking_score_top4", d["top4_rate"]),
            "avg_star_level": d["avg_star_level"],
            "top_items": [{"name": ti["item"], "slug": item_slug_and_download(ti["item"])} for ti in (d.get("top_items") or [])[:3]],
            "ability_name": info.get("ability_name", ""), "ability_desc": info.get("ability_desc", ""),
            "traits": champion_trait_chips(d["id"]),
            "combo_rows": [
                {"item_icons": [{"name": n, "slug": item_slug_and_download(n)} for n in r["items"]],
                 "games": r["games"], "top4_pct": pct(r.get("top4Rate", 0)), "winrate_pct": pct(r.get("winRate", 0))}
                for r in combos
            ],
            "comps": [{"slug": c["slug"], "display_label": c["display_label"], "tier": c["tier"], "tier_var": c["tier_var"],
                       "avg_placement": c["avg_placement"], "top4_pct": c["top4_pct"]} for c in rows_for_champ],
        }

    champion_vms = [build_champion_vm(d) for d in champion_stats["champions"] if d.get("tier") != "?"]
    champion_vms.sort(key=lambda d: ({"S": 0, "A": 1, "B": 2, "C": 3}.get(d["tier"], 4), -d["ranking_score_top4"]))
    print(f"Building {len(champion_vms)} champion pages...")

    # ---- Hover-tooltip data for every ".champ-link-icon" on the site (ported
    # from the Artifact's currentChampions lookup) -- one shared static JSON
    # file instead of embedding this per page, fetched once client-side by
    # assets/js/champ-icons.js. Language-independent (numbers + item names
    # aren't translated), keyed by slug to match data-champ-slug. ----
    champion_tooltip_data = {
        d["slug"]: {
            "name": d["name"], "pick_rate_pct": d["pick_rate_pct"],
            "avg_placement": round(d["avg_placement"], 2), "avg_star_level": round(d["avg_star_level"], 1),
            "top_items": [ti["name"] for ti in d["top_items"]],
            "traits": d["traits"],
        }
        for d in champion_vms
    }

    # ---- Sleeper Picks (/pepites-cachees/): real strong performance at a
    # low pick/play rate -- the "everyone's sleeping on this" angle, an
    # editorial cut nothing else on the site surfaces (every other list
    # sorts by performance alone). Threshold is data-driven, not a fixed
    # percentage: below the MEDIAN pick/play rate among ranked champions or
    # published comps that cycle, then the best performers within that
    # less-popular half. Comps sort by the same shrunk sort_placement used
    # everywhere else (ascending -- lower placement is better), not raw
    # avg_placement, so a thin-sample outlier can't fake its way onto this
    # list either.
    def _median(values: list[float]) -> float:
        s = sorted(values)
        return s[len(s) // 2] if s else 0.0

    champ_median_pick_rate = _median([d["pick_rate"] for d in champion_vms])
    sleeper_champions = sorted(
        (d for d in champion_vms if d["pick_rate"] <= champ_median_pick_rate),
        key=lambda d: -d["top4_rate"],
    )[:10]

    comp_pool_for_sleepers = [c for c in comp_vms if not c.get("is_hors_meta")]
    comp_median_play_rate = _median([c["play_rate"] for c in comp_pool_for_sleepers])
    sleeper_comps = sorted(
        (c for c in comp_pool_for_sleepers if c["play_rate"] <= comp_median_play_rate),
        key=lambda c: c["sort_placement"],
    )[:10]
    for c in sleeper_comps:
        c["play_rate_pct"] = pct(c["play_rate"])
    print(f"Sleeper Picks: {len(sleeper_champions)} champions, {len(sleeper_comps)} comps.")

    # ==========================================================================
    # ---- Glossaire TFT: a static reference distinct from every tier-list
    # page above -- every real champion/family/item/augment in the set, not
    # just the ones with enough sample to rank. Only "Champions" reuses an
    # existing page set as-is (see below); Familles/Augments/Objets are new.
    # ==========================================================================

    # Only real champions with an actual /champions/<slug>/ fiche (tier != "?",
    # see champion_vms above) get linked to from anywhere in the Glossaire --
    # same page set the site already exposes, nothing new generated here, so
    # every "cliquable" icon the Glossaire promises really does resolve.
    ranked_champion_names = {d["name"] for d in champion_vms}
    glossary_champions = champion_vms

    # ---- Familles: full trait roster, each with a real explanation (see
    # build_family_docs), its real member champions, and the real comps
    # actually BUILT AROUND it (comp["traits"][0] == this trait -- see
    # build_row_vm's "traits" field). ----
    family_docs = build_family_docs(SET_MUTATOR)
    glossary_families = []
    for trait in builder_traits:
        doc = family_docs.get(trait["name"], {})
        member_infos = sorted(
            (info for info in raw_image_map.values() if trait["name"] in (info.get("traits") or [])),
            key=lambda info: (info.get("cost") or 0, info["name"]),
        )
        members = []
        for info in member_infos:
            name = info["name"]
            slug = champ_slug_and_download(name)
            members.append({"name": name, "slug": slug, "has_page": name in ranked_champion_names})
        family_comps = sorted(
            (c for c in comp_vms if c["traits"] and c["traits"][0] == trait["name"]),
            key=lambda c: (TIER_SORT.get(c["tier"], 4), c["sort_placement"]),
        )
        # Riot's own <row> order always matches ascending min_units (checked
        # across every Set 18 trait) -- zipped here, once, rather than in the
        # template, since a plain Jinja2 Environment has no zip() global.
        # Falls back to just the number with no flavor text if the two ever
        # come out different lengths, rather than mis-pairing them.
        bp_texts = doc.get("breakpoint_text", [])
        breakpoints = [
            {"min_units": e["min_units"], "text": bp_texts[i] if i < len(bp_texts) else ""}
            for i, e in enumerate(trait["effects"])
        ]
        glossary_families.append({
            "name": trait["name"], "slug": trait["slug"], "icon_slug": trait["slug"],
            "intro": doc.get("intro", ""), "breakpoints": breakpoints,
            "members": members, "comps": family_comps,
        })
    glossary_families.sort(key=lambda f: f["name"])

    # ---- Augments: one static reference page, grouped Silver -> Gold ->
    # Prismatic (see build_augment_data). No usage stats: Riot's Match-V1
    # doesn't expose which augments a participant took for this set at all
    # (see the existing "augments_note" i18n string) -- a purely static
    # reference is genuinely all real data supports here. ----
    glossary_augments_flat = []
    for a in build_augment_data(SET_MUTATOR):
        a_slug = slugify(a["clean_id"])
        if a["icon"]:
            images.augment(a_slug, a["icon"])
        glossary_augments_flat.append({"name": a["name"], "api_name": a["api_name"], "icon_slug": a_slug, "desc": a["desc"], "tier": a["tier"]})
    # Pre-grouped Silver -> Gold -> Prismatic rather than a template-side
    # {% groupby %}: Jinja2's groupby re-sorts groups alphabetically by key
    # ("Gold, Prismatic, Silver"), which would silently undo this exact
    # ordering build_augment_data() already sorted for.
    glossary_augment_groups = [
        {"tier": tier, "augments": [a for a in glossary_augments_flat if a["tier"] == tier]}
        for tier in ("Silver", "Gold", "Prismatic", "Unknown")
    ]

    # ---- Objets: every FINISHED item in the set (not just ones seen in real
    # matches, unlike item_image_map above), each with its real components
    # (for the hover tooltip) and, on its own fiche, the real champions who
    # get a high win rate holding it alone (see champion_stats.
    # build_item_champion_stats -- computed once, for the WHOLE sample, not
    # per-region/rank: see compute_full_payload's want_item_stats). ----
    item_champion_stats_raw = champion_stats.get("item_champion_stats", {})
    glossary_items = []
    # clean_id -> {name, slug}, captured for the Item Tier List below: real
    # match data (item_stats, from build_global_item_stats) is keyed by the
    # same clean_id() as everywhere else in the pipeline, but carries no
    # display name/slug of its own -- and, unlike this 55-item "every
    # FINISHED item" catalog, it's NOT pre-filtered to real craftable items
    # (is_complete_item() only excludes raw components, so consumables like
    # Health/Mana/Blast Potion still show up in real match data). Intersecting
    # against this catalog is what keeps those off the Item Tier List.
    catalog_item_by_clean_id: dict[str, dict] = {}
    for it in build_full_item_catalog(SET_MUTATOR, id_prefix="DA_"):
        slug = slugify(it["clean_id"])
        catalog_item_by_clean_id[it["clean_id"]] = {"name": it["name"], "slug": slug, "api_name": it["api_name"]}
        if it["icon"]:
            images.item(slug, it["icon"])
        composition = []
        for comp in it["composition"]:
            comp_slug = slugify(comp["clean_id"])
            if comp["icon"]:
                images.item(comp_slug, comp["icon"])
            composition.append({"name": comp["name"], "api_name": comp["api_name"], "slug": comp_slug})
        champion_rows = []
        for row in item_champion_stats_raw.get(it["clean_id"], []):
            name = row["champion"]
            champion_rows.append({
                "name": name, "slug": champ_slug_and_download(name), "has_page": name in ranked_champion_names,
                "games": row["games"], "avg_placement": row["avgPlacement"],
                "top4_pct": pct(row["top4Rate"]), "winrate_pct": pct(row["winRate"]),
            })
        glossary_items.append({
            "name": it["name"], "api_name": it["api_name"], "slug": slug, "icon_slug": slug,
            "composition": composition, "desc": it["desc"], "desc_api": it.get("desc_api"), "champion_rows": champion_rows,
        })
    glossary_items.sort(key=lambda i: i["name"])

    # ---- Item Tier List: same real-data-only ranking as the Champion List
    # (assign_champion_tiers, see champion_stats.py), scoped to the 55-item
    # catalog above so a consumable never gets a "tier". ----
    def build_item_vm(row: dict) -> dict:
        meta = catalog_item_by_clean_id[row["item"]]
        best_champs = item_champion_stats_raw.get(row["item"], [])[:3]
        return {
            "name": meta["name"], "api_name": meta["api_name"], "desc": "", "slug": meta["slug"],
            "tier": row["tier"], "tier_var": TIER_VAR.get(row["tier"], "var(--gray)"),
            "pick_rate_pct": pct(row["pick_rate"]), "avg_placement": row["avg_placement"],
            "top4_pct": pct(row["top4_rate"]), "win_rate_pct": pct(row["win_rate"]),
            "ranking_score_top4": row.get("ranking_score_top4", row["top4_rate"]),
            "play_count": row["play_count"],
            "best_champions": [
                {"name": c["champion"], "slug": champ_slug_and_download(c["champion"])}
                for c in best_champs
            ],
        }

    item_vms = [build_item_vm(r) for r in champion_stats.get("item_stats", [])
                if r.get("tier") != "?" and r["item"] in catalog_item_by_clean_id]
    item_vms.sort(key=lambda d: ({"S": 0, "A": 1, "B": 2, "C": 3}.get(d["tier"], 4), -d["ranking_score_top4"]))
    print(f"Building item tier list ({len(item_vms)} items)...")

    # ---- Combo Tier List: same shape as the Item Tier List, one level up --
    # every real 3-completed-item combo, flattened across every champion
    # that built it (see build_global_combo_stats). No catalog filter needed
    # here (unlike items): a combo only exists in this data at all once
    # is_complete_item() already excluded raw components/consumables per
    # unit, upstream in champion_stats.py.
    def build_combo_vm(row: dict) -> dict:
        icons = []
        for clean in row["items"]:
            meta = catalog_item_by_clean_id.get(clean)
            icons.append({"name": meta["name"] if meta else ITEM_NAME["en"].get(clean, clean),
                           "api_name": meta["api_name"] if meta else None, "clean": clean,
                           "slug": meta["slug"] if meta else item_slug_and_download(clean)})
        return {
            "icons": icons, "tier": row["tier"], "tier_var": TIER_VAR.get(row["tier"], "var(--gray)"),
            "avg_placement": row["avg_placement"], "top4_pct": pct(row["top4_rate"]), "win_rate_pct": pct(row["win_rate"]),
            "ranking_score_top4": row.get("ranking_score_top4", row["top4_rate"]), "play_count": row["play_count"],
        }

    def localize_combo(combo: dict, lang: str) -> dict:
        if lang != "fr":
            return combo
        out = dict(combo)
        out["icons"] = [
            {**icon, "name": (item_text_fr_by_api.get(icon["api_name"]) or {}).get("name")
                             or ITEM_NAME["fr"].get(icon.get("clean")) or icon["name"]}
            for icon in combo["icons"]
        ]
        return out

    combo_vms = [build_combo_vm(r) for r in champion_stats.get("combo_stats", []) if r.get("tier") != "?"]
    combo_vms.sort(key=lambda d: ({"S": 0, "A": 1, "B": 2, "C": 3}.get(d["tier"], 4), -d["ranking_score_top4"]))
    print(f"Building combo tier list ({len(combo_vms)} combos)...")

    # Small tooltip data file for item icons across the Glossary (composition
    # on hover) -- same pattern as champions.json above, fetched once by a
    # small addition to champ-icons.js rather than inlined per page.
    glossary_item_tooltip_data = {
        i["slug"]: {"name": i["name"], "composition": i["composition"]} for i in glossary_items
    }

    # ---- Leaderboard view-model (region display name filled in per-language
    # just before rendering -- everything else here is language-independent) ----
    REGION_NAMES = {
        "fr": {"EUW": "Europe Ouest (EUW)", "NA": "Amérique du Nord (NA)", "BR": "Brésil (BR)", "KR": "Corée (KR)"},
        "en": {"EUW": "West Europe (EUW)", "NA": "North America (NA)", "BR": "Brazil (BR)", "KR": "Korea (KR)"},
    }
    lb_regions_raw = []
    player_vms_by_region: dict[str, list[dict]] = {}
    for region, rows in leaderboard_json["regions"].items():
        if not rows:
            continue
        vm_rows = []
        players = []
        for p in rows[:100]:
            slug = player_url_slug(p["rank"], p["riotId"])
            form = []
            for placement in (p.get("recentPlacements") or [])[:5]:
                win = placement <= 4
                form.append({"cls": "win" if win else "loss", "label": "W" if win else "L", "placement": placement})
            while len(form) < 5:
                form.append({"cls": "empty", "label": "–", "placement": None})
            vm_rows.append({"rank": p["rank"], "riot_id": p["riotId"], "tier": p["tier"], "lp": p["leaguePoints"],
                             "hot_streak": p.get("hotStreak", False), "form": form, "slug": slug})

            # ---- Player profile: real /player/<region>/<rank-slug>/ page,
            # opened from clicking this leaderboard row. Header repeats this
            # row's real stats plus a real winrate computed from wins/losses,
            # then the player's last 10 ranked games with the comp each one
            # was actually played -- same convention as every other comp
            # signature in the app. A recent game only links to a real comp
            # fiche when that comp passed the quality filter (has a real
            # /compo/ page); otherwise it's shown as plain text -- avoids
            # generating thin single-game stub pages for one-off comps. ----
            total = p["wins"] + p["losses"]
            wr = (p["wins"] / total) if total else 0
            all_recent = p.get("recentComps") or []
            recent_games = []
            for g in all_recent[:10]:
                cv = comp_vm_by_key.get(g["compKey"])
                carry = g.get("carry")
                match_id = g.get("matchId")
                has_analysis = bool(match_id and g.get("analysis"))
                recent_games.append({
                    "placement": g["placement"], "is_win": g["placement"] <= 4,
                    "label": cv["display_label"] if cv else g.get("compLabel", ""),
                    "carry_slug": champ_slug_and_download(carry) if carry else None,
                    "carry": carry,
                    "comp_slug": cv["slug"] if cv else None,
                    "match_id": match_id, "has_analysis": has_analysis,
                })

            # ---- MetaScope habits: real signal from this same recent-games
            # sample, no separate collection needed. "Reroll lover" needs a
            # real majority, not one lucky reroll comp; "most played" only
            # calls out a comp actually repeated (count >= 2), never pads
            # out to 2 with one-off games. ----
            placements = [g["placement"] for g in all_recent if g.get("placement")]
            avg_placement = round(sum(placements) / len(placements), 2) if placements else None
            reroll_games = sum(1 for g in all_recent if (comp_vm_by_key.get(g["compKey"]) or {}).get("playstyle_cat") == "Reroll"
                                or "Reroll" in (g.get("compLabel") or ""))
            is_reroll_lover = len(all_recent) >= 5 and reroll_games / len(all_recent) >= 0.5
            comp_counts = Counter(g["compKey"] for g in all_recent if g.get("compKey"))
            top_played = []
            for key, count in comp_counts.most_common(2):
                if count < 2:
                    break
                sample = next(g for g in all_recent if g["compKey"] == key)
                cv = comp_vm_by_key.get(key)
                top_played.append({
                    "label": cv["display_label"] if cv else sample.get("compLabel", ""),
                    "count": count, "carry_slug": champ_slug_and_download(sample["carry"]) if sample.get("carry") else None,
                    "comp_slug": cv["slug"] if cv else None,
                })

            players.append({
                "region": region, "rank": p["rank"], "riot_id": p["riotId"], "tier": p["tier"],
                "lp": p["leaguePoints"], "wins": p["wins"], "losses": p["losses"],
                "hot_streak": p.get("hotStreak", False), "winrate_pct": pct(wr),
                "initials": initials(p["riotId"]), "slug": slug, "recent_games": recent_games,
                "avg_placement": avg_placement, "is_reroll_lover": is_reroll_lover, "top_played": top_played,
                # Kept only to build each game's analysis page further down
                # (needs the raw analysis payload, not the trimmed recent_games
                # view-model above) -- never passed to a template directly.
                "_raw_recent": all_recent,
            })
        lb_regions_raw.append({"code": region, "rows": vm_rows})
        player_vms_by_region[region] = players

    # ---- MetaScope: "Analyser la partie" -- one static page per player per
    # recent game that has a real analysis payload (see pipeline.py's
    # _run_leaderboard: build_report() already ran for these at collection
    # time, same engine as the local analyze_app.py tool, so no live API
    # call happens here, just icon/slug resolution). Insight text itself is
    # French-only for now (analysis.py was written before this site went
    # bilingual) -- shown as-is on the EN page too, with a short note, rather
    # than holding the whole feature back on translating every insight
    # sentence into a parameterized i18n entry. ----
    def build_game_analysis_vm(g: dict) -> dict | None:
        analysis = g.get("analysis")
        if not g.get("matchId") or not analysis:
            return None
        cv = comp_vm_by_key.get(g["compKey"])
        lobby_vm = []
        for entry in analysis.get("lobby", []):
            opp_cv = comp_vm_by_key.get(entry["compKey"])
            lobby_vm.append({
                **entry,
                "carry_slug": champ_slug_and_download(entry["carry"]) if entry.get("carry") else None,
                "comp_slug": opp_cv["slug"] if opp_cv else None,
                "comp_label": opp_cv["display_label"] if opp_cv else entry["compLabel"],
                "is_counter": entry.get("counterRate") is not None and entry["counterRate"] >= 0.55 and entry.get("encounters", 0) >= 4,
            })
        units_vm = []
        for u in analysis.get("units", []):
            units_vm.append({
                "champion": u["champion"], "slug": champ_slug_and_download(u["champion"]),
                "cost": u.get("cost"), "star": u.get("star"),
                "items": [{"name": n, "slug": item_slug_and_download(n)} for n in (u.get("items") or [])],
            })
        return {
            "match_id": g["matchId"], "placement": g["placement"],
            "comp_label": cv["display_label"] if cv else g.get("compLabel", ""),
            "comp_slug": cv["slug"] if cv else None,
            "carry": g.get("carry"), "carry_slug": champ_slug_and_download(g["carry"]) if g.get("carry") else None,
            "level": analysis.get("level"), "gold_left": analysis.get("goldLeft"), "last_round": analysis.get("lastRound"),
            "units": units_vm, "insights": analysis.get("insights") or [], "lobby": lobby_vm,
        }

    # ---- World Stat: elo-over-time chart, top 10 by region, top comps by
    # region -- reached from a button on the Leaderboard. All three pieces
    # are derived from data already loaded (leaderboard_history.json,
    # leaderboard.json's top_comps), same as the Artifact's version. ----
    ws_snapshots = leaderboard_history.get("snapshots", [])
    ws_regions_present = [r for r in ["EUW", "NA", "BR", "KR"] if leaderboard_json["regions"].get(r)]
    latest_snapshot = ws_snapshots[-1] if ws_snapshots else None
    legend = [{"name": REGION_SHORT.get(r, r), "color": REGION_COLOR_VAR[r],
               "value": (f"{round(latest_snapshot['avgLp'][r])} LP" if latest_snapshot and latest_snapshot.get("avgLp", {}).get(r) is not None else "—")}
              for r in ws_regions_present]

    region_cols = []
    for r in (ws_regions_present or list(REGION_SHORT.keys())):
        top10 = (leaderboard_json["regions"].get(r) or [])[:10]
        players = []
        for p in top10:
            total = p["wins"] + p["losses"]
            wr = p["wins"] / total if total else 0
            players.append({"rank": p["rank"], "riot_id": p["riotId"], "tier": p["tier"], "wr_pct": pct(wr)})
        region_cols.append({"name": REGION_SHORT.get(r, r), "color": REGION_COLOR_VAR.get(r, "var(--gray)"), "players": players})

    comp_cols = []
    top_comps = leaderboard_json.get("top_comps", {})
    for r in (ws_regions_present or list(REGION_SHORT.keys())):
        rows = top_comps.get(r, [])
        comps = [{"slug": champ_slug_and_download(row["carry"]), "carry": row["carry"], "label": row["label"],
                  "count": row["count"], "avg_placement": row["avgPlacement"]} for row in rows]
        comp_cols.append({"name": REGION_SHORT.get(r, r), "color": REGION_COLOR_VAR.get(r, "var(--gray)"), "comps": comps})

    # ---- League of Legends patch notes -- same rationale as the TFT
    # PATCHES below (Riot doesn't expose patch notes through an API,
    # only as articles), but sourced from actually reading each real
    # article on leagueoflegends.com at build time, stat line by stat
    # line -- every before -> after number below is copied from the real
    # article, not invented or approximated. Scope: the main Summoner's
    # Rift CHAMPIONS/ITEMS/RUNES sections of each patch; the separate
    # "Classic Mode"/"Arena Mode" balance sub-sections are Riot's other
    # game modes and are left out to keep this focused and readable.
    # `name_en` is the stable key used to find each entry's real icon
    # (matched against the champion/item catalog above by English name,
    # case-insensitive) -- `lines` is the actual FR/EN text shown.
    PATCHES_LOL = {
        "fr": [
            {"version": "26.18", "date": "9 septembre 2026", "title": "Patch 26.18",
             "summary": "Cinq champions classiques rejoignent League Classic (Fiora, Galio, Poppy, Shyvana, Xin Zhao) et les pools d'augments d'ARAM Mayhem sont retravaillés. Détail des changements d'équilibrage ci-dessous.",
             "url": "https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-18-notes",
             "changes": [
                 {"kind": "champion", "status": "nerf", "name_en": "Bard",
                  "lines": ["Armure : 34 + 5/niveau → 32 + 4,7/niveau"]},
                 {"kind": "champion", "status": "adjust", "name_en": "Cassiopeia",
                  "lines": ["Passif — bonus de vitesse : 6–40 % → 5–36 %",
                            "Q — Dégâts : 75/110/145/180/215 → 65/100/135/170/205",
                            "Q — Ratio de PA : 65 % → 75 %",
                            "E — Coût en mana : 40 → 45",
                            "E — Ratio de PA (base) : 10 % → 20 %",
                            "E — Ratio de PA (renforcé) : 55 % → 45 %",
                            "E — Dégâts : 52–120 → 50–120",
                            "R — Dégâts : 150/250/350 → 125/225/325",
                            "R — Ratio de PA : 50 % → 75 %"]},
                 {"kind": "champion", "status": "buff", "name_en": "Ekko",
                  "lines": ["Q — Coût en mana : 50/60/70/80/90 → 40/50/60/70/80",
                            "Q — Ratio de PA (dégâts au retour) : 60 % → 70 %"]},
                 {"kind": "champion", "status": "buff", "name_en": "Kassadin",
                  "lines": ["Q — Ratio de PA : 70 % → 80 %", "R — Dégâts de base : 70/90/110 → 80/95/110"]},
                 {"kind": "champion", "status": "buff", "name_en": "Master Yi",
                  "lines": ["Croissance de l'armure : 33 + 4,5/niveau → 33 + 5/niveau",
                            "R — Vitesse de déplacement : 35/45/55 % → 40/50/60 %"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Nautilus",
                  "lines": ["Dégâts d'attaque : 61 + 3,3/niveau → 58 + 3,3/niveau",
                            "Q — Dégâts : 85/130/175/220/265 → 85/125/165/205/245"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Seraphine",
                  "lines": ["E — Temps de recharge : 11/10,5/10/9,5/9s → 11s fixe"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Syndra",
                  "lines": ["Passif — Mana des éclats : 20–255 → 20–199",
                            "W — Temps de recharge : 12/11/10/9/8s → 13/12/11/10/9s"]},
                 {"kind": "champion", "status": "buff", "name_en": "Viego",
                  "lines": ["Croissance des dégâts d'attaque : 3,5 → 4",
                            "Passif — le soin gagne des bonus supplémentaires selon les DA bonus/PA/vitesse d'attaque bonus/PV bonus"]},
                 {"kind": "champion", "status": "buff", "name_en": "Zaahen",
                  "lines": ["Q — remis en recharge immédiatement à la résurrection (nouveau)",
                            "Q2 — Dégâts : 25/50/75/100/125 → 30/60/90/120/150"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Zeri",
                  "lines": ["W — Ratio de DA bonus : 120 % → 100 %",
                            "W (dégâts contre un mur) — Ratio de DA bonus : 180 % → 150 %"]},
                 {"kind": "item", "status": "buff", "name_en": "Guinsoo's Rageblade",
                  "lines": ["Durée des stacks de Frappe Bouillonnante : 3s → 4s"]},
                 {"kind": "system", "status": "buff", "name_en": "Spin to Win (augment ARAM)",
                  "lines": ["Bonus de dégâts sur les compétences ultimes : 30 % → 50 %"]},
                 {"kind": "system", "status": "adjust", "name_en": "Ultra Hydra (augment ARAM)",
                  "lines": ["Interdiction de vendre les objets Hydra tant que l'augment est actif (nouveau)"]},
             ]},
            {"version": "26.17", "date": "25 août 2026", "title": "Patch 26.17",
             "summary": "League Classic reçoit deux pages de runes supplémentaires, plus de PI/XP par partie, l'échange de champions en sélection et un système de vote du Conseil. Détail des changements d'équilibrage ci-dessous.",
             "url": "https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-17-notes",
             "changes": [
                 {"kind": "champion", "status": "buff", "name_en": "Aurelion Sol",
                  "lines": ["Q — Coût en mana par seconde : 35/40/45/50/55 → 30/35/40/45/50",
                            "W — Temps de recharge : 22/20,5/19/17,5/16s → 22/20/18/16/14s"]},
                 {"kind": "champion", "status": "buff", "name_en": "Cho'Gath",
                  "lines": ["E — Dégâts de base (3 attaques) : 20/40/60/80/100 → 30/50/70/90/110 (+30 % PA, ratio PV max inchangé)"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Graves",
                  "lines": ["Q — Ratio de DA bonus (dégâts initiaux) : 65 % → 55 %",
                            "Q — Ratio de DA bonus (dégâts au retour) : 55/70/85/100/115 % → 45/60/75/90/105 %"]},
                 {"kind": "champion", "status": "buff", "name_en": "Irelia",
                  "lines": ["Q — Ratio de DA : 70 % → 80 %",
                            "W — Réduction de dégâts par 100 PA : 7 % → 8 %",
                            "R — Ratio de PA : 70 % → 100 %"]},
                 {"kind": "champion", "status": "buff", "name_en": "LeBlanc",
                  "lines": ["Ratio de vitesse d'attaque de base : 0,4 → 0,625",
                            "Croissance de la vitesse d'attaque : 2,35 % → 1,5 %",
                            "W — Ratio de PA : 80 % → 90 %",
                            "R+W — Ratio de PA : 80 % → 90 %"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Nasus",
                  "lines": ["Passif — Vol de vie : 12/18/24 % → 10/15/20 %"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Nocturne",
                  "lines": ["Armure de base : 38 → 36", "PV de base : 655 → 640"]},
                 {"kind": "champion", "status": "adjust", "name_en": "Qiyana",
                  "lines": ["Q — Dégâts : 70/100/130/160/190 → 80/110/140/170/200 (ratio DA bonus 85 % → 90 %)",
                            "Q — Modificateur de dégâts sur monstres : 175 % → 160 %"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Thresh",
                  "lines": ["E — Dégâts actifs : 75/120/165/210/255 → 65/110/155/200/245 (ratio PA 70 % → 60 %)"]},
                 {"kind": "champion", "status": "buff", "name_en": "Trundle",
                  "lines": ["W — Vitesse d'attaque : 30/45/60/75/90 % → 30/50/70/90/110 %"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Vayne",
                  "lines": ["PV de base : 550 + 103/niveau → 580 + 98/niveau",
                            "Régén. PV de base : 3,5 + 0,55/niveau → 4 + 0,5/niveau",
                            "Ratio de vitesse d'attaque de base : 0,658 + 3,3 %/niveau → 0,67 + 2,8 %/niveau",
                            "Q — Coût en mana : 30 → 46/42/38/34/30",
                            "W — Dégâts vrais (% PV max cible) : 6/7/8/9/10 % → 4/5,5/7/8,5/10 %",
                            "W — Dégâts minimum : 50/65/80/95/110 → 40/55/70/85/100"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Xerath",
                  "lines": ["PV de base : 596 → 575",
                            "Q — Dégâts : 75/115/155/195/235 → 70/110/150/190/230 (ratio PA 90 % inchangé)"]},
                 {"kind": "champion", "status": "buff", "name_en": "Yasuo",
                  "lines": ["Passif — Réduction des dégâts critiques subis : -10 % → -5 %"]},
                 {"kind": "champion", "status": "buff", "name_en": "Yone",
                  "lines": ["Passif — Réduction des dégâts critiques subis : -10 % → -5 %"]},
                 {"kind": "item", "status": "buff", "name_en": "Stormrazor",
                  "lines": ["Vitesse d'attaque : 20 % → 25 %"]},
                 {"kind": "item", "status": "nerf", "name_en": "Sundered Sky",
                  "lines": ["PV : 450 → 400", "Dégâts d'attaque : 45 → 40"]},
             ]},
            {"version": "26.16", "date": "11 août 2026", "title": "Patch 26.16",
             "summary": "Trois champions classiques de plus (Akali, Kennen, Shen) et plusieurs mécaniques système ajustées pour diversifier la méta bot lane. Détail des changements d'équilibrage ci-dessous.",
             "url": "https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-16-notes",
             "changes": [
                 {"kind": "champion", "status": "buff", "name_en": "Azir",
                  "lines": ["Q — Dégâts : 60/80/100/120/140 → 75/95/115/135/155 (+35–55 % PA inchangé)"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Bel'Veth",
                  "lines": ["Croissance des PV : 110 → 105",
                            "R (forme véritable) — Vitesse d'attaque : 5/15/25 % → 6/13/20 %"]},
                 {"kind": "champion", "status": "adjust", "name_en": "Camille",
                  "lines": ["Mana : 339 → 375",
                            "Passif — Bouclier : 20 % PV max → 10/15/20/25 % PV max (niveaux 1/7/13/19)",
                            "Passif — Temps de recharge : 18/14/10/6s → 14/11/8s (niveaux 1/7/13)",
                            "W — Temps de recharge : 15/14/13/12/11s → 12/11,5/11/10,5/10s",
                            "W — Dégâts du cône extérieur : 6/6,5/7/7,5/8 % → 7/7,5/8/8,5/9 % (+2,5 % par 100 DA bonus)"]},
                 {"kind": "champion", "status": "buff", "name_en": "Gwen",
                  "lines": ["Passif — Soin : 50 % (post-mitigation, plafond 10–25, +6,5 % PA) → 67 % (plafond 12–40, +7 % PA)"]},
                 {"kind": "champion", "status": "buff", "name_en": "Kennen",
                  "lines": ["R — Résistances bonus : 20/40/60 → 25/50/75",
                            "R — Dégâts : 40/75/110 (+22,5 % PA) → 40/80/120 (+25 % PA)",
                            "R — Dégâts maximum : 300/562,5/825 → 300/600/900"]},
                 {"kind": "champion", "status": "adjust", "name_en": "Nasus",
                  "lines": ["Q — Stacks par sbire/monstre : 3 (12 sur champion/gros sbire/monstre) → 4 (10 sur champion/gros sbire/monstre)"]},
                 {"kind": "champion", "status": "adjust", "name_en": "Poppy",
                  "lines": ["Dégâts d'attaque : 60 → 56", "Régén. PV : 8 → 9", "Mana : 280 + 40/niveau → 300 + 45/niveau",
                            "Q — Ratio de DA bonus : 100 % → 75 % (+7–9 % PV max selon le niveau)",
                            "Q — Plafond sur monstres : 75/105/135/165/195 → 85/120/155/190/225",
                            "Q — Ralentissement : 20/25/30/35/40 % → 20/23/26/29/32 % (+8 % par 1000 PV bonus)",
                            "W — Armure/RM totales : 12 % (doublé sous 40 % PV) → 16 % (doublé sous 40 % PV)"]},
                 {"kind": "item", "status": "buff", "name_en": "Berserker's Greaves",
                  "lines": ["Vitesse d'attaque : 25 % → 30 %", "Vitesse d'attaque (T3) : 40 % → 45 %"]},
                 {"kind": "item", "status": "buff", "name_en": "Black Cleaver",
                  "lines": ["Dégâts d'attaque : 40 → 45", "Vitesse de déplacement (Ferveur) : 20 pendant 2s → 20 (corps à corps) / 10 (distance) pendant 2s"]},
                 {"kind": "item", "status": "buff", "name_en": "Eclipse",
                  "lines": ["Dégâts : 6 % PV max (corps à corps) / 4 % (distance) → 8 % / 5 %",
                            "Bouclier : 160 + 40 % DA bonus (corps à corps) / 80 + 20 % (distance) → 150 + 40 % / 75 + 20 %"]},
                 {"kind": "item", "status": "buff", "name_en": "Runaan's Hurricane",
                  "lines": ["Vitesse de déplacement : 4 % → 5 %", "Dégâts des flèches (Furie du Vent) : 55 % DA → 65 % DA"]},
                 {"kind": "item", "status": "buff", "name_en": "Sterak's Gage",
                  "lines": ["Dégâts d'attaque bonus : 45 % DA de base → 50 % DA de base"]},
                 {"kind": "item", "status": "nerf", "name_en": "Sundered Sky",
                  "lines": ["Recette : Foreur + Bottillons de Caulfield + Cristal de rubis (400po) + 500po → Foreur + Bottillons de Caulfield + 900po",
                            "Soin : 100 % DA de base (corps à corps) / 50 % (distance) + 6 % PV manquants → 90 % / 45 % + 4 % PV manquants",
                            "PV : 400 → 450"]},
                 {"kind": "item", "status": "adjust", "name_en": "Sunfire Aegis",
                  "lines": ["Dégâts : 20 (+1 % PV bonus) → 20 (+1,5 % PV bonus)",
                            "Modificateur sbires/monstres : 160 % / 200 % → 150 % / 180 %",
                            "Coût de la recette : 600po → 700po"]},
                 {"kind": "item", "status": "buff", "name_en": "Tiamat",
                  "lines": ["Dégâts d'attaque : 20 → 25"]},
                 {"kind": "rune", "status": "buff", "name_en": "Fleet Footwork",
                  "lines": ["Soin : 10–130 → 15–160 (bonus DA/PA inchangés)"]},
                 {"kind": "rune", "status": "nerf", "name_en": "Hail of Blades",
                  "lines": ["Vitesse d'attaque : 120 % (corps à corps) / 60 % (distance) → 90 % / 60 %",
                            "Dégâts vrais bonus : 4–20 (+8 % DA bonus, +6 % PA) → 2–20 (+12 % DA bonus, +10 % PA)"]},
                 {"kind": "system", "status": "nerf", "name_en": "Quête de rôle Support",
                  "lines": ["Stacks nécessaires (champion/tourelle) : 22/20 et 24/22 selon corps à corps/distance → 18 et 21",
                            "Malus hors bot lane : -25 % jusqu'au niveau 3 → -33 % jusqu'au niveau 5"]},
             ]},
        ],
        "en": [
            {"version": "26.18", "date": "September 9, 2026", "title": "Patch 26.18",
             "summary": "Five classic champions join League Classic (Fiora, Galio, Poppy, Shyvana, Xin Zhao) and ARAM Mayhem's augment pools are reworked. Full balance changes below.",
             "url": "https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-18-notes",
             "changes": [
                 {"kind": "champion", "status": "nerf", "name_en": "Bard",
                  "lines": ["Armor: 34 + 5/level → 32 + 4.7/level"]},
                 {"kind": "champion", "status": "adjust", "name_en": "Cassiopeia",
                  "lines": ["Passive move speed bonus: 6-40% → 5-36%",
                            "Q Damage: 75/110/145/180/215 → 65/100/135/170/205",
                            "Q AP Ratio: 65% → 75%",
                            "E Mana Cost: 40 → 45",
                            "E Base AP Ratio: 10% → 20%",
                            "E Enhanced AP Ratio: 55% → 45%",
                            "E Damage: 52-120 → 50-120",
                            "R Damage: 150/250/350 → 125/225/325",
                            "R AP Ratio: 50% → 75%"]},
                 {"kind": "champion", "status": "buff", "name_en": "Ekko",
                  "lines": ["Q Mana Cost: 50/60/70/80/90 → 40/50/60/70/80",
                            "Q Return Damage AP Ratio: 60% → 70%"]},
                 {"kind": "champion", "status": "buff", "name_en": "Kassadin",
                  "lines": ["Q AP Ratio: 70% → 80%", "R Base Damage: 70/90/110 → 80/95/110"]},
                 {"kind": "champion", "status": "buff", "name_en": "Master Yi",
                  "lines": ["Armor Growth: 33 + 4.5/level → 33 + 5/level",
                            "R Move Speed: 35/45/55% → 40/50/60%"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Nautilus",
                  "lines": ["Attack Damage: 61 + 3.3/level → 58 + 3.3/level",
                            "Q Damage: 85/130/175/220/265 → 85/125/165/205/245"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Seraphine",
                  "lines": ["E Cooldown: 11/10.5/10/9.5/9s → 11s flat"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Syndra",
                  "lines": ["Passive Splinter Mana: 20-255 → 20-199",
                            "W Cooldown: 12/11/10/9/8s → 13/12/11/10/9s"]},
                 {"kind": "champion", "status": "buff", "name_en": "Viego",
                  "lines": ["Attack Damage Growth: 3.5 → 4",
                            "Passive heal now scales further with bonus AD/AP/bonus attack speed/bonus HP"]},
                 {"kind": "champion", "status": "buff", "name_en": "Zaahen",
                  "lines": ["Q now goes on cooldown immediately on resurrection (new)",
                            "Q2 Damage: 25/50/75/100/125 → 30/60/90/120/150"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Zeri",
                  "lines": ["W bonus AD ratio: 120% → 100%",
                            "W wall-impact bonus AD ratio: 180% → 150%"]},
                 {"kind": "item", "status": "buff", "name_en": "Guinsoo's Rageblade",
                  "lines": ["Seething Strike stack duration: 3s → 4s"]},
                 {"kind": "system", "status": "buff", "name_en": "Spin to Win (ARAM augment)",
                  "lines": ["Ultimate damage increase: 30% → 50%"]},
                 {"kind": "system", "status": "adjust", "name_en": "Ultra Hydra (ARAM augment)",
                  "lines": ["Can no longer sell Hydra items while this augment is active (new)"]},
             ]},
            {"version": "26.17", "date": "August 25, 2026", "title": "Patch 26.17",
             "summary": "League Classic gets two extra rune pages, more IP/XP per game, champion select swapping, and a Council voting system. Full balance changes below.",
             "url": "https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-17-notes",
             "changes": [
                 {"kind": "champion", "status": "buff", "name_en": "Aurelion Sol",
                  "lines": ["Q Mana Cost Per Second: 35/40/45/50/55 → 30/35/40/45/50",
                            "W Cooldown: 22/20.5/19/17.5/16s → 22/20/18/16/14s"]},
                 {"kind": "champion", "status": "buff", "name_en": "Cho'Gath",
                  "lines": ["E Base Damage (3 attacks): 20/40/60/80/100 → 30/50/70/90/110 (+30% AP unchanged)"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Graves",
                  "lines": ["Q initial damage bonus AD ratio: 65% → 55%",
                            "Q return damage bonus AD ratio: 55/70/85/100/115% → 45/60/75/90/105%"]},
                 {"kind": "champion", "status": "buff", "name_en": "Irelia",
                  "lines": ["Q AD ratio: 70% → 80%", "W damage reduction per 100 AP: 7% → 8%", "R AP ratio: 70% → 100%"]},
                 {"kind": "champion", "status": "buff", "name_en": "LeBlanc",
                  "lines": ["Base attack speed ratio: 0.4 → 0.625",
                            "Attack speed growth: 2.35% → 1.5%",
                            "W AP ratio: 80% → 90%", "R+W AP ratio: 80% → 90%"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Nasus",
                  "lines": ["Passive lifesteal: 12/18/24% → 10/15/20%"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Nocturne",
                  "lines": ["Base armor: 38 → 36", "Base health: 655 → 640"]},
                 {"kind": "champion", "status": "adjust", "name_en": "Qiyana",
                  "lines": ["Q damage: 70/100/130/160/190 → 80/110/140/170/200 (bonus AD ratio 85% → 90%)",
                            "Q monster damage modifier: 175% → 160%"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Thresh",
                  "lines": ["E active damage: 75/120/165/210/255 → 65/110/155/200/245 (AP ratio 70% → 60%)"]},
                 {"kind": "champion", "status": "buff", "name_en": "Trundle",
                  "lines": ["W attack speed: 30/45/60/75/90% → 30/50/70/90/110%"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Vayne",
                  "lines": ["Base health: 550 + 103/level → 580 + 98/level",
                            "Base health regen: 3.5 + 0.55/level → 4 + 0.5/level",
                            "Base attack speed ratio: 0.658 + 3.3%/level → 0.67 + 2.8%/level",
                            "Q mana cost: 30 → 46/42/38/34/30",
                            "W true damage (% target max HP): 6/7/8/9/10% → 4/5.5/7/8.5/10%",
                            "W minimum damage: 50/65/80/95/110 → 40/55/70/85/100"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Xerath",
                  "lines": ["Base health: 596 → 575",
                            "Q damage: 75/115/155/195/235 → 70/110/150/190/230 (90% AP ratio unchanged)"]},
                 {"kind": "champion", "status": "buff", "name_en": "Yasuo",
                  "lines": ["Passive crit damage taken reduction: -10% → -5%"]},
                 {"kind": "champion", "status": "buff", "name_en": "Yone",
                  "lines": ["Passive crit damage taken reduction: -10% → -5%"]},
                 {"kind": "item", "status": "buff", "name_en": "Stormrazor",
                  "lines": ["Attack speed: 20% → 25%"]},
                 {"kind": "item", "status": "nerf", "name_en": "Sundered Sky",
                  "lines": ["Health: 450 → 400", "Attack damage: 45 → 40"]},
             ]},
            {"version": "26.16", "date": "August 11, 2026", "title": "Patch 26.16",
             "summary": "Three more classic champions (Akali, Kennen, Shen) and several system mechanics adjusted to diversify the bot lane meta. Full balance changes below.",
             "url": "https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-16-notes",
             "changes": [
                 {"kind": "champion", "status": "buff", "name_en": "Azir",
                  "lines": ["Q damage: 60/80/100/120/140 → 75/95/115/135/155 (+35-55% AP unchanged)"]},
                 {"kind": "champion", "status": "nerf", "name_en": "Bel'Veth",
                  "lines": ["Health growth: 110 → 105", "R true form attack speed: 5/15/25% → 6/13/20%"]},
                 {"kind": "champion", "status": "adjust", "name_en": "Camille",
                  "lines": ["Mana: 339 → 375",
                            "Passive shield: 20% max health → 10/15/20/25% max health (levels 1/7/13/19)",
                            "Passive cooldown: 18/14/10/6s → 14/11/8s (levels 1/7/13)",
                            "W cooldown: 15/14/13/12/11s → 12/11.5/11/10.5/10s",
                            "W outer cone damage: 6/6.5/7/7.5/8% → 7/7.5/8/8.5/9% (+2.5% per 100 bonus AD)"]},
                 {"kind": "champion", "status": "buff", "name_en": "Gwen",
                  "lines": ["Passive heal: 50% post-mitigation, capped 10-25 (+6.5% AP) → 67%, capped 12-40 (+7% AP)"]},
                 {"kind": "champion", "status": "buff", "name_en": "Kennen",
                  "lines": ["R bonus resistances: 20/40/60 → 25/50/75",
                            "R damage: 40/75/110 (+22.5% AP) → 40/80/120 (+25% AP)",
                            "R maximum damage: 300/562.5/825 → 300/600/900"]},
                 {"kind": "champion", "status": "adjust", "name_en": "Nasus",
                  "lines": ["Q stacks per minion/monster: 3 (12 vs champions/large minions/monsters) → 4 (10 vs champions/large minions/monsters)"]},
                 {"kind": "champion", "status": "adjust", "name_en": "Poppy",
                  "lines": ["Attack damage: 60 → 56", "Health regen: 8 → 9", "Mana: 280 + 40/level → 300 + 45/level",
                            "Q bonus AD ratio: 100% → 75% (+7-9% max health scaling by level)",
                            "Q monster cap: 75/105/135/165/195 → 85/120/155/190/225",
                            "Q slow: 20/25/30/35/40% → 20/23/26/29/32% (+8% per 1000 bonus health)",
                            "W total armor/MR: 12% (doubled below 40% HP) → 16% (doubled below 40% HP)"]},
                 {"kind": "item", "status": "buff", "name_en": "Berserker's Greaves",
                  "lines": ["Attack speed: 25% → 30%", "Attack speed (T3): 40% → 45%"]},
                 {"kind": "item", "status": "buff", "name_en": "Black Cleaver",
                  "lines": ["Attack damage: 40 → 45", "Fervor move speed: 20 for 2s → 20 melee / 10 ranged for 2s"]},
                 {"kind": "item", "status": "buff", "name_en": "Eclipse",
                  "lines": ["Damage: 6% max health melee / 4% ranged → 8% / 5%",
                            "Shield: 160 + 40% bonus AD melee / 80 + 20% ranged → 150 + 40% / 75 + 20%"]},
                 {"kind": "item", "status": "buff", "name_en": "Runaan's Hurricane",
                  "lines": ["Move speed: 4% → 5%", "Wind's Fury bolt damage: 55% AD → 65% AD"]},
                 {"kind": "item", "status": "buff", "name_en": "Sterak's Gage",
                  "lines": ["Bonus attack damage: 45% base AD → 50% base AD"]},
                 {"kind": "item", "status": "nerf", "name_en": "Sundered Sky",
                  "lines": ["Recipe: Tunneler + Caulfield's Warhammer + Ruby Crystal (400g) + 500g → Tunneler + Caulfield's Warhammer + 900g",
                            "Healing: 100% base AD melee / 50% ranged + 6% missing health → 90% / 45% + 4% missing health",
                            "Health: 400 → 450"]},
                 {"kind": "item", "status": "adjust", "name_en": "Sunfire Aegis",
                  "lines": ["Damage: 20 (+1% bonus health) → 20 (+1.5% bonus health)",
                            "Minion/monster modifier: 160% / 200% → 150% / 180%",
                            "Recipe cost: 600g → 700g"]},
                 {"kind": "item", "status": "buff", "name_en": "Tiamat",
                  "lines": ["Attack damage: 20 → 25"]},
                 {"kind": "rune", "status": "buff", "name_en": "Fleet Footwork",
                  "lines": ["Healing: 10-130 → 15-160 (bonus AD/AP scaling unchanged)"]},
                 {"kind": "rune", "status": "nerf", "name_en": "Hail of Blades",
                  "lines": ["Attack speed: 120% melee / 60% ranged → 90% / 60%",
                            "Bonus true damage: 4-20 (+8% bonus AD, +6% AP) → 2-20 (+12% bonus AD, +10% AP)"]},
                 {"kind": "system", "status": "nerf", "name_en": "Support Role Quest",
                  "lines": ["Stacks needed (champion/turret): 22/20 and 24/22 melee/ranged → 18 and 21",
                            "Off-lane minion penalty: -25% until level 3 → -33% until level 5"]},
             ]},
        ],
    }

    # ---- Patch notes (same hand-written content as the Artifact's i18n
    # dict -- real hand-translated English, not machine-translated) ----
    PATCHES = {
        "fr": [
            {"version": "19.1", "tag": "Set 19", "date": "2 décembre 2026", "title": "Prismatic Tour arrive sur le jeu en direct",
             "summary": "Lancement du Set 19 « Prismatic Tour » : 94 champions répartis sur plus de 20 genres musicaux, et retour des champions à débloquer. Le patch ramène aussi les pings, de nouveaux écrans de fin de partie et des missions de remerciement (500 jetons Trésor pour une partie jouée, un Chibi mythique aléatoire pour 20 parties). Un premier ajustement d'équilibrage a suivi dès le 2 décembre : récompenses Collab réduites aux étapes 3 à 5, Seraphine, Ahri et Sona affaiblies, Kayle et Yone renforcés.",
             "buffs": [
                 {"champion": "Kayle", "text": "Dégâts du sort par épée : 42/63 PA → 45/68 PA"},
                 {"champion": "Yone", "text": "Frappes sur la cible principale : 50 % → 60 % · Petites frappes : 40/60 → 42/63 VA/PA · Cible principale : 185/280 → 200/300 VA/PA"},
             ],
             "nerfs": [
                 {"champion": "Seraphine", "text": "Dégâts du sort à 3 étoiles : 1240 PA → 1160 PA"},
                 {"champion": "Ahri", "text": "Dégâts de Tir de renard : 28/42 PA → 27/40"},
                 {"champion": "Sona", "text": "Régénération de mana K/DA toutes les 3 s : 30 → 22 · Mana totale : 220 → 240"},
                 {"trait": "Collab", "text": "Valeur des récompenses réduite aux étapes 3, 4 et 5 · Chance de récompense à 3 PO réduite aux étapes 3 et 4"},
             ],
             "url": "https://teamfighttactics.leagueoflegends.com/fr-fr/news/game-updates/teamfight-tactics-patch-19-1/"},
            {"version": "18.2", "tag": "Équilibrage", "date": "10 septembre 2026", "title": "Premier grand patch d'équilibrage d'Enchanted Wilds",
             "summary": "Après les correctifs mineurs de 18.1d, ce patch bouge vraiment la méta : grosse baisse du coût des Wisps de combat, de boutique et d'économie, et de l'XP nécessaire pour monter niveau 8 à 10 — pour faciliter le reroll et la montée de niveau. Rengar, Master Yi et Sentinel affaiblis ; Akali, Varus, Warwick, Yunara, Leona, Kha'Zix et Ivern renforcés. Le trait Solar est nerfé (bonus à 3 étoiles réduit), tout comme Chasseur (durée de ciblage du bonus de dégâts réduite) et Tir Rapide.",
             "buffs": [
                 {"champion": "Akali", "text": "Mana (forme AD) : 0/30 → 0/25"},
                 {"champion": "Varus", "text": "Dégâts du sort : 385/580/925/1530 → 415/625/1000/1700"},
                 {"champion": "Yunara", "text": "Dégâts du sort : 150/225/335/570 → 160/240/370/630"},
                 {"champion": "Leona", "text": "Mana : 40/100 → 30/90 · Résistances dégressives : 60/70/80/100 → 60/80/100/130"},
                 {"champion": "Warwick", "text": "Dégâts d'attaque : 40 → 45"},
                 {"champion": "Kha'Zix", "text": "Dégâts d'attaque de base : 30 → 40"},
                 {"champion": "Ivern", "text": "Hexagones de départ : 2 → 3 · Bouclier : 165/300 → 185/350"},
                 {"item": "Bloodthirster", "text": "Seuil de déclenchement : 40 % → 50 % · VA/PA : 15 % → 18 % · Bouclier : 25 % → 30 %"},
                 {"item": "HandOfJustice", "text": "VA/PA de base : 15 % → 18 % · Vol de vie de base : 12 % → 15 %"},
             ],
             "nerfs": [
                 {"champion": "Rengar", "text": "Vitesse d'attaque de base : 0,8 → 0,75"},
                 {"champion": "Master Yi", "text": "Dégâts d'attaque de base (forme AD) : 65 → 60 · Dégâts du sort (forme AP) : 140/210/335 → 125/190/285"},
                 {"champion": "Sentinel", "text": "Bouclier du sort : 400/500 → 350/450"},
                 {"item": "EdgeOfNight", "text": "Seuil de déclenchement : 60 % → 40 % · Soin (PV manquants) : 20 % → 15 %"},
                 {"item": "EmblemHunter", "text": "Dégâts d'attaque de base accordés : 30 % → 25 %"},
                 {"item": "EmblemVanguard", "text": "Armure/RM accordées : 30 → 25"},
                 {"trait": "Solar", "text": "Gain de bonus de dégâts magiques par 3 étoiles : 1,5 % → 1 % · Bonus complet à 3 étoiles (VA/armure/RM) réduit : 18 %/15 → 15 %/12"},
                 {"trait": "Hunter", "text": "Durée de ciblage du bonus de dégâts : 4s → 3s"},
                 {"trait": "Rapidfire", "text": "Vitesse d'attaque par tir : 3/5/9/15 % → 3/5/8/12 %"},
             ],
             "url": "https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-18-2/"},
            {"version": "18.1d", "tag": "Équilibrage", "date": "31 août 2026", "title": "Premier vrai passage d'équilibrage sur Enchanted Wilds",
             "summary": "Première vraie mise à jour d'équilibrage depuis le lancement du Set 18 (les 18.1a/18.1b des 27-28 août n'avaient touché que des bugs). Cassiopeia, Ahri, Cinderling, Master Yi et Morgana affaiblis ; Draven, Soraka, Amumu, Elder Dragon et Lux renforcés — Lux reçoit les deux à la fois (dégâts du sort en hausse, bonus Lunaire en baisse). Le palier Riftbeast (7) est légèrement réduit. Suivie le 1er septembre d'une série de correctifs : mauvais placement affiché en fin de partie classée pour les 1ers/2èmes, dégâts vrais de l'augment « Soul Awakening » qui ne s'appliquaient qu'aux dégâts d'attaque, un bug de matchmaking pouvant refaire tomber deux joueurs l'un contre l'autre deux manches de suite, et plusieurs autres correctifs mineurs (Adaptor, Alune, icônes Master of All Origins, dette de vie en Double Up).",
             "buffs": [
                 {"champion": "Amumu", "text": "Mana : 30/140 → 30/125 · Soin (% PV max) : 2,2 % → 2,5 %"},
                 {"champion": "Soraka", "text": "Dégâts initiaux à l'étoile : 190/285 → 225/335"},
                 {"champion": "Draven", "text": "Mana : 0/120 → 0/110 · Vitesse d'attaque de base : 0,8 → 0,85"},
                 {"champion": "Elder Dragon", "text": "Dégâts d'attaque de base : 115 → 125"},
                 {"champion": "Lux", "text": "Dégâts du sort : 330/520 → 355/550"},
             ],
             "nerfs": [
                 {"champion": "Cassiopeia", "text": "Dégâts du sort : 440/660/1050 → 400/600/950"},
                 {"champion": "Ahri", "text": "Dégâts du sort : 450/675 → 425/640"},
                 {"champion": "Cinderling", "text": "Dégâts d'attaque de base : 45 → 40 · Dégâts du sort : 340/510/765/1300 → 310/465/700/1200"},
                 {"champion": "Master Yi", "text": "Résistances : 60 → 55"},
                 {"champion": "Morgana", "text": "Mana : 0/60 → 0/65"},
                 {"champion": "Lux", "text": "Bonus de dégâts Lunaire : 10 % → 8 %"},
                 {"trait": "Riftbeast (7)", "text": "Bonus AD/AP/VA : 6 % → 5 %"},
             ],
             "url": "https://tftguide.org/en/patch-notes/18.1d"},
            {"version": "18.1", "tag": "Set 18", "date": "25 août 2026", "title": "Enchanted Wilds arrive sur le jeu en direct",
             "summary": "Lancement du Set 18 « Enchanted Wilds » (Riftbeasts, Elderwood, la nouvelle mécanique Wisps) et bascule du moteur du jeu de Hextech vers Unreal Engine. Le Set 17 « Space Gods » reste jouable en parallèle quelques patchs de plus. Plusieurs correctifs ont suivi les 27 et 28 août : fuites mémoire, temps de chargement, et une réactivation de la file Double Up après un bug l'ayant fait désactiver temporairement.",
             "url": "https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-18-1/"},
            {"version": "17.9", "tag": "Équilibrage", "date": "11 août 2026", "title": "Dernier patch dédié à Space Gods",
             "summary": "Dernier patch d'équilibrage propre au Set 17 avant l'arrivée d'Enchanted Wilds le 26 août. Refonte du trait Shepherd (mana, bouclier, dégâts d'échelle), gros changement de courbe risque/récompense sur Twisted Fate, et buffs sur Gwen et Milio.",
             "url": "https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-17-9/"},
            {"version": "17.8", "tag": "Contenu", "date": "28 juillet 2026", "title": "Choncc's Classic Treasure",
             "summary": "Le mode « Choncc's Lore & Legends » devient « Choncc's Classic Treasure » avec des éléments classiques de League (monstres PvE, tribunal de Kayle, anciens objets comme Heart of Gold). Petits ajustements d'équilibrage sur Space Gods, et Enchanted Wilds (Set 18) arrive en PBE le même jour.",
             "url": "https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-17-8/"},
        ],
        "en": [
            {"version": "19.1", "tag": "Set 19", "date": "December 2, 2026", "title": "Prismatic Tour goes live",
             "summary": "Set 19 “Prismatic Tour” launches: 94 champions across more than 20 music genres, and the Unlockable mechanic returns. The patch also brings back pings, upgraded end-of-game screens and Player Appreciation Missions (500 Treasure Tokens for one game, a random Mythic Chibi for 20 games). A first balance pass followed on December 2: Collab rewards lowered on Stages 3 to 5, Seraphine, Ahri and Sona weaker, Kayle and Yone stronger.",
             "buffs": [
                 {"champion": "Kayle", "text": "Bonus ability damage per sword: 42/63 AP → 45/68 AP"},
                 {"champion": "Yone", "text": "Strikes on primary target: 50% → 60% · Small strikes: 40/60 → 42/63 AD/AP · Primary target damage: 185/280 → 200/300 AD/AP"},
             ],
             "nerfs": [
                 {"champion": "Seraphine", "text": "3-star ability damage: 1240 AP → 1160 AP"},
                 {"champion": "Ahri", "text": "Foxfire damage: 28/42 AP → 27/40"},
                 {"champion": "Sona", "text": "K/DA mana regen per 3 s: 30 → 22 · Total mana: 220 → 240"},
                 {"trait": "Collab", "text": "Reward value lowered on Stages 3/4/5 · Lower chance of 3-cost rewards on Stages 3/4"},
             ],
             "url": "https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-19-1/"},
            {"version": "18.2", "tag": "Balance", "date": "September 10, 2026", "title": "First big Enchanted Wilds balance patch",
             "summary": "After 18.1d's minor fixes, this patch really shifts the meta: a big cut to combat, shop, and economy Wisp costs, and to the XP needed to hit level 8 through 10 -- making rerolling and leveling easier. Rengar, Master Yi, and Sentinel got weaker; Akali, Varus, Warwick, Yunara, Leona, Kha'Zix, and Ivern got stronger. The Solar trait got nerfed (lower 3-star bonus), along with Hunter (shorter damage-amp targeting window) and Rapidfire.",
             "buffs": [
                 {"champion": "Akali", "text": "Mana (AD form): 0/30 → 0/25"},
                 {"champion": "Varus", "text": "Ability damage: 385/580/925/1530 → 415/625/1000/1700"},
                 {"champion": "Yunara", "text": "Ability damage: 150/225/335/570 → 160/240/370/630"},
                 {"champion": "Leona", "text": "Mana: 40/100 → 30/90 · Decaying resists: 60/70/80/100 → 60/80/100/130"},
                 {"champion": "Warwick", "text": "AD: 40 → 45"},
                 {"champion": "Kha'Zix", "text": "Base AD: 30 → 40"},
                 {"champion": "Ivern", "text": "Starting hexes: 2 → 3 · Shield: 165/300 → 185/350"},
                 {"item": "Bloodthirster", "text": "Trigger health: 40% → 50% · AD/AP: 15% → 18% · Shield: 25% → 30%"},
                 {"item": "HandOfJustice", "text": "Base AD/AP: 15% → 18% · Base omnivamp: 12% → 15%"},
             ],
             "nerfs": [
                 {"champion": "Rengar", "text": "Base attack speed: 0.8 → 0.75"},
                 {"champion": "Master Yi", "text": "Base AD (AD form): 65 → 60 · Ability damage (AP form): 140/210/335 → 125/190/285"},
                 {"champion": "Sentinel", "text": "Ability shield: 400/500 → 350/450"},
                 {"trait": "Solar", "text": "Magic damage bonus gained per 3-star: 1.5% → 1% · Full 3-star bonus (AS/armor/MR) cut: 18%/15 → 15%/12"},
                 {"item": "EdgeOfNight", "text": "Trigger health: 60% → 40% · Missing-health heal: 20% → 15%"},
                 {"item": "EmblemHunter", "text": "Base AD granted: 30% → 25%"},
                 {"item": "EmblemVanguard", "text": "Armor/MR granted: 30 → 25"},
                 {"trait": "Hunter", "text": "Damage amp targeting duration: 4s → 3s"},
                 {"trait": "Rapidfire", "text": "Attack speed per shot: 3/5/9/15% → 3/5/8/12%"},
             ],
             "url": "https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-18-2/"},
            {"version": "18.1d", "tag": "Balance", "date": "August 31, 2026", "title": "First real balance pass on Enchanted Wilds",
             "summary": "The first real balance update since Set 18 launched (18.1a/18.1b on August 27-28 only touched bugs). Cassiopeia, Ahri, Cinderling, Master Yi and Morgana got weaker; Draven, Soraka, Amumu, Elder Dragon and Lux got stronger — Lux gets both at once (spell damage up, Lunar damage amp down). The Riftbeast (7) tier was trimmed slightly. Followed on September 1 by a round of bug fixes: the end-of-game screen showing the wrong final placement for 1st/2nd in Ranked, the “Soul Awakening” augment's true damage only applying to attack damage instead of ability damage too, a matchmaking issue that could pit the same two players against each other two rounds in a row, and several smaller fixes (Adaptor, Alune, Master of All Origins icons, Double Up life debt).",
             "buffs": [
                 {"champion": "Amumu", "text": "Mana: 30/140 → 30/125 · Heal (% max HP): 2.2% → 2.5%"},
                 {"champion": "Soraka", "text": "Initial star damage: 190/285 → 225/335"},
                 {"champion": "Draven", "text": "Mana: 0/120 → 0/110 · Base attack speed: 0.8 → 0.85"},
                 {"champion": "Elder Dragon", "text": "Base AD: 115 → 125"},
                 {"champion": "Lux", "text": "Spell damage: 330/520 → 355/550"},
             ],
             "nerfs": [
                 {"champion": "Cassiopeia", "text": "Spell damage: 440/660/1050 → 400/600/950"},
                 {"champion": "Ahri", "text": "Spell damage: 450/675 → 425/640"},
                 {"champion": "Cinderling", "text": "Base AD: 45 → 40 · Spell damage: 340/510/765/1300 → 310/465/700/1200"},
                 {"champion": "Master Yi", "text": "Resists: 60 → 55"},
                 {"champion": "Morgana", "text": "Mana: 0/60 → 0/65"},
                 {"champion": "Lux", "text": "Lunar damage amp: 10% → 8%"},
                 {"trait": "Riftbeast (7)", "text": "AD/AP/AS bonus: 6% → 5%"},
             ],
             "url": "https://tftguide.org/en/patch-notes/18.1d"},
            {"version": "18.1", "tag": "Set 18", "date": "August 25, 2026", "title": "Enchanted Wilds goes live",
             "summary": "Set 18 “Enchanted Wilds” launches (Riftbeasts, Elderwood, the new Wisps mechanic) alongside the game's engine switch from Hextech to Unreal Engine. Set 17 “Space Gods” stays playable in parallel for a few more patches. Several hotfixes followed on August 27 and 28: memory leaks, load times, and Double Up re-enabled after a bug had temporarily disabled the queue.",
             "url": "https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-18-1/"},
            {"version": "17.9", "tag": "Balance", "date": "August 11, 2026", "title": "Last patch dedicated to Space Gods",
             "summary": "Last Set-17-only balance patch before Enchanted Wilds arrives on August 26. Shepherd trait rework (mana, shield, scaling damage), a big risk/reward curve change on Twisted Fate, and buffs to Gwen and Milio.",
             "url": "https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-17-9/"},
            {"version": "17.8", "tag": "Content", "date": "July 28, 2026", "title": "Choncc's Classic Treasure",
             "summary": "The “Choncc's Lore & Legends” mode becomes “Choncc's Classic Treasure” with classic League elements (PvE monsters, Kayle's court, old items like Heart of Gold). Small balance adjustments to Space Gods, and Enchanted Wilds (Set 18) hits PBE the same day.",
             "url": "https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-17-8/"},
        ],
    }

    # ---- Hand-written editorial notes for a champion sheet: real, specific
    # claims grounded in this build's own numbers (checked against
    # data/output/*.json before writing, not guessed) for a search intent
    # the auto-generated stats/table don't answer on their own. Rendered in
    # champion.html only when a champion's name has an entry here -- every
    # other champion page is untouched. SEO fix pass, 2026-09-10.
    # Set 18's hand-written notes were removed at the Set 19 rotation (their numbers and
    # comps no longer exist). Add new entries here, checked against the current data.
    CHAMPION_NOTES = {"fr": {}, "en": {}}

    # ---- Same idea as CHAMPION_NOTES, one level down: a hand-written intro
    # paragraph for a specific comp page, keyed by comp key. `meta` overrides
    # the auto-generated meta description when both word orders of a comp's
    # name need covering naturally (e.g. "aphelios elderwood" AND "elderwood
    # aphelios" are both real search intents for the same comp) -- title/H1
    # stay as c.display_label untouched, since that's the comp's one real
    # name, not something to duplicate both ways. `intro` renders as the
    # page's first paragraph, right under the header. SEO fix pass,
    # 2026-09-10.
    # Set 18's hand-written notes were removed at the Set 19 rotation (their numbers and
    # comps no longer exist). Add new entries here, checked against the current data.
    COMP_NOTES = {"fr": {}, "en": {}}

    # ---- Resolve a champion icon for every buff/nerf line item (trait-only
    # entries like Riftbeast have no icon), and build a per-champion balance
    # history (buffs/nerfs across ALL patches, most-recent-first since
    # PATCHES itself is already ordered that way) for the champion sheet's
    # own "Balance history" section. Champion names are identical between
    # languages (real proper nouns from the game), only each entry's `text`
    # differs, so history has to stay keyed per-language even though the
    # icon/slug resolution below only needs to happen once. ----
    # Match-V1's internal item names ("EdgeOfNight", "EmblemHunter", ...)
    # aren't real display names -- unlike champion names, which already are
    # ("Kha'Zix", "Master Yi"). Only covers the items actually used in a
    # PATCHES entry so far; add to this if a future patch note cites a new
    # one. Source: site's own glossary item data (Community Dragon), 2026-09-10.
    ITEM_DISPLAY_NAMES = {
        "fr": {"Bloodthirster": "Soif-de-sang", "HandOfJustice": "Main de la justice",
               "EdgeOfNight": "Manteau de la nuit", "EmblemHunter": "Emblème de Chasseur",
               "EmblemVanguard": "Emblème d'Initiateur"},
        "en": {"Bloodthirster": "Bloodthirster", "HandOfJustice": "Hand of Justice",
               "EdgeOfNight": "Edge of Night", "EmblemHunter": "Hunter Emblem",
               "EmblemVanguard": "Vanguard Emblem"},
    }
    balance_history_by_lang: dict[str, dict[str, list[dict]]] = {lang: {} for lang in PATCHES}
    for lang, patch_list in PATCHES.items():
        for p in patch_list:
            for kind in ("buffs", "nerfs"):
                for entry in p.get(kind, []):
                    champ = entry.get("champion")
                    tft_item = entry.get("item")
                    entry["slug"] = champ_slug_and_download(champ) if champ else None
                    # Items get their own icon folder (assets/items/, not
                    # assets/champions/) -- icon_kind tells the template
                    # which one a given slug belongs to.
                    entry["item_slug"] = item_slug_and_download(tft_item) if tft_item else None
                    entry["item_name"] = ITEM_DISPLAY_NAMES[lang].get(tft_item, tft_item) if tft_item else None
                    # Older sets' patches stay listed, but their champions/items
                    # may not exist anymore: no icon rather than a broken one.
                    has_champ_icon = bool(champ and (info_by_name.get(champ) or {}).get("icon"))
                    has_item_icon = bool(tft_item and item_image_map.get(tft_item))
                    entry["icon_kind"] = "champion" if has_champ_icon else ("item" if has_item_icon else None)
                    # A champion's sheet only shows its CURRENT set's balance history:
                    # Set 19 Ahri is not Set 18 Ahri.
                    if champ and p["version"].split(".")[0] == SET_MUTATOR.removeprefix("TFTSet"):
                        balance_history_by_lang[lang].setdefault(champ, []).append({
                            "version": p["version"], "date": p["date"], "kind": kind[:-1], "text": entry["text"],
                        })

    # ---- Render: every page renders twice, once per language. French stays
    # at the URL root (default, matches the site's existing audience); English
    # gets a real /en/ prefix -- its own crawlable pages with their own
    # hreflang-linked URL, not a client-side toggle over one page. ----
    env = Environment(loader=FileSystemLoader(str(ROOT / "templates")), autoescape=True)
    env.globals["BASE_URL"] = BASE_URL
    env.filters["sl"] = spell_links
    env.globals["prof_chips"] = prof_chips
    env.globals["zone_path"] = zone_path
    env.globals["star_svg"] = STAR_SVG
    env.globals["copy_svg"] = COPY_SVG
    env.globals["t"] = translate
    env.globals["SET_LABEL"] = SET_LABEL
    # Talent calculator: pages exist only when real class data is in data/wow_talents/ (or WOW_TALENTS_FIXTURE=1 for a local test).
    wt_classes, wt_fixture = wow_talents.load()
    _races_file = Path(__file__).resolve().parent.parent / "data" / "wow_races.json"
    _races_data = json.loads(_races_file.read_text(encoding="utf-8")) if _races_file.exists() else {}
    wow_races = _races_data.get("races", [])
    wow_races_source = _races_data.get("icons_source", {"label": "", "url": ""})
    wow_guide_list = wow_guides.load_guides(wt_classes)          # classes whose 3 specializations all have a sourced role
    wow_profs = wow_guides.load_professions()
    # Auction prices shared through the BrokenMeta addon (wow-worker aggregates), 2026-09-26.
    _ah_market = wow_ah.pick_market(wow_ah.load())
    for _p in wow_profs:
        wow_ah.price_profession(_p, _ah_market)
    env.globals["wow_guides_nav"] = wow_guide_list
    # Class menu (templates/wow_class_menu.html): each spec's place in the DPS / tank ranking, same numbers in both languages
    _menu_dps, _menu_tanks = build_wow_ranking60(wt_classes, "fr") if wt_classes else ([], [])
    _menu_ws = wow_tierlist_ws.load()
    if _menu_ws and _menu_dps:
        _menu_dps = wow_tierlist_ws.apply(_menu_dps, _menu_ws)
    _menu_rank = {}
    for _rows, _unit in ((_menu_dps, "DPS"), (_menu_tanks, "TPS")):
        for _pos, _r in enumerate(_rows):
            _menu_rank.setdefault(f"{_r['class_id']}/{_r['guide_spec']}", {"pos": _pos + 1, "val": _r["tps"] if _unit == "TPS" else _r["dps"], "unit": _unit})
    env.globals["wow_spec_rank"] = _menu_rank
    env.globals["wow_profs_nav"] = wow_profs
    wow_dungeons = wow_guides.load_dungeons()
    _art_path = PROJECT / "data" / "wow_dungeons" / "art.json"
    _dungeon_art = json.loads(_art_path.read_text(encoding="utf-8"))["dungeons"] if _art_path.exists() else {}
    env.globals["wow_dungeons_nav"] = wow_dungeons["dungeons"] if wow_dungeons else []
    wow_raids = wow_guides.load_raids()
    env.globals["wow_raids_nav"] = wow_raids["raids"] if wow_raids else []
    wow_spell_classes = wow_spells.load_all()   # {class_id: parsed json} for every data/wow_spells/<id>.json present
    wow_spell_all = wow_spells.load_full_glossary()   # {class_id: every spell up to level 60} (data/wow_spells_all, wow_spell_glossary_build.py)
    _wnav = list(wow_content.NAV)
    if wt_classes:
        _wnav.insert([s for s, _, _ in _wnav].index("classes") + 1, ("talents", "Calculateur de talents", "Talent calculator"))
    if wow_spell_classes:
        _wnav.insert([s for s, _, _ in _wnav].index("talents" if wt_classes else "classes") + 1, ("glossaire", "Glossaire des sorts", "Spell glossary"))
    if wow_dungeons or wow_raids:
        _wnav.insert([s for s, _, _ in _wnav].index("faq"), ("optimisation", "Item builder", "Item builder"))
    # BrokenLogs (2026-10-11): combat log analysis in the browser.
    _wnav.insert([s for s, _, _ in _wnav].index("faq"), ("logs", "BrokenLogs", "BrokenLogs"))
    # Transmog simulator (2026-10-30): 3D try-on of every level 1-60 appearance.
    _wnav.insert([s for s, _, _ in _wnav].index("faq"), ("transmogrification", "Transmogrification", "Transmog"))
    _wnav.insert([s for s, _, _ in _wnav].index("classes"), ("tier-list", "Tier list", "Tier list"))   # 2026-10-13
    if wow_class_sets.available():
        _wnav.insert([x for x, _, _ in _wnav].index("transmogrification"), ("sets", "Sets de classe", "Class sets"))   # 2026-12-14 (user request)
    # Addon page (2026-09-27): BrokenMeta Hub, DPS + Profession sections, download button.
    _wnav.append(("simulateur-dps", "Simulateur DPS", "DPS simulator"))
    _wnav.append(("artisans", "Artisans", "Crafters"))
    # 2026-12-12 (user request): the bar CTA is now the Battle.net login, the addon page moved to the Theorycraft menu
    _wnav.append(("mon-personnage", "Mon personnage", "My character"))
    _wnav.append(("addon", "Addon BrokenMeta", "BrokenMeta addon"))
    env.globals["wow_nav"] = _wnav
    # News feed (2026-10-04): public RSS headlines (Wowhead Forever, MMO-Champion, Blizzard posts) kept as an archive in data/wow_news/news.json
    try:
        _news_data = wow_news.refresh(verbose=True)
    except Exception as _e:                                    # never fail a build over a feed
        print(f"[wow_news] refresh failed, using the stored archive: {_e}")
        _news_data = wow_news.load()
    env.globals["wow_news_on"] = bool(_news_data["items"])
    # TFT / LoL headline feeds (game_news.py), same fallback rule as the WoW feed
    _game_news = {}
    for _g in game_news.GAMES:
        try:
            _game_news[_g] = game_news.refresh(_g, verbose=True)
        except Exception as _e:
            print(f"[game_news] {_g} refresh failed, using the stored archive: {_e}")
            _game_news[_g] = game_news.load(_g)
    env.globals["wow_beta_group"] = ["", "sortie", "editions", "classes"]      # pages grouped under the "Bêta : Forever" menu, in this order
    env.globals["wow_launched"] = wow_content.launched()
    # (profession pages: the level-30 asterisks and their notes only describe the beta's cap, wow_launched drops them)      # after the launch the menu group is just "Forever" (BM_FORCE_LAUNCHED=1 previews it)
    # "Theorycraft" menu (2026-09-26, user request): talent calculator, Item builder, simulate my character.
    env.globals["wow_theorycraft_group"] = ["mon-personnage", "talents", "optimisation", "logs", "simulateur-dps", "addon"]
    env.globals["trait_label"] = trait_label
    env.globals["gameplan_tab_label"] = gameplan_tab_label
    env.globals["short_date"] = short_date
    # Cache-buster for the one stylesheet URL every page shares: without it,
    # a CSS-only change (like this session's icon-size fix) never reaches a
    # browser that already cached style.css from an earlier visit -- caught
    # live: a rule was correctly in the deployed file but getComputedStyle
    # still showed the pre-fix value because the CSSOM itself was stale.
    #
    # A hash of this file's own source, not a build timestamp: every inline
    # CSS/JS constant lives right here, so a real style/script edit always
    # changes these bytes and correctly busts the cache -- but a build with
    # NO code change (re-running the generator, or a data-only refresh)
    # now reproduces the exact same css_v instead of a fresh one every
    # time. That mattered in practice, not just in theory: since css_v is
    # embedded in every single page's asset URLs, a timestamp here made
    # every one of the ~9600 HTML files change on every rebuild regardless
    # of what actually changed, which is what made the deploy-worktree
    # sync/commit slow even for a one-file asset swap (site-audit finding,
    # 2026-09-13).
    # Per-file cache-buster for scripts that change without style_base.css/build_site.py changing
    # (css_v would stay the same): the host's CDN caches /assets/*.js for a year by exact URL, so a
    # fixed ?v= kept serving the old wow-share.js after a deploy (seen live 2026-09-26).
    env.globals["addon_version"] = addon_version()  # BrokenMeta WoW addon .toc version ("update available" notice)
    # The addon is distributed on CurseForge only (2026-09-27, user decision: players get updates
    # through the CurseForge app); the site no longer serves a zip.
    env.globals["addon_url"] = ADDON_CURSEFORGE_URL
    env.globals["addon_urls"] = ADDON_CURSEFORGE_URLS
    env.globals["js_v"] = lambda name: hashlib.sha256((ROOT / "js" / name).read_bytes()).hexdigest()[:10]
    env.globals["talent_matrix"] = wow_talent_matrix.build
    env.globals["page_css_v"] = lambda name: hashlib.sha256((ROOT / "css" / name).read_bytes()).hexdigest()[:10]   # per-page stylesheets (css/), own cache-buster
    env.globals["css_v"] = hashlib.sha256(Path(__file__).read_bytes() + (ROOT / "style_base.css").read_bytes() + (ROOT / "theme_arcane.css").read_bytes() + (ROOT / "theme_tft.css").read_bytes() + (ROOT / "vendor" / "bm-charts.js").read_bytes()).hexdigest()[:10]
    # Ads (2026-10-28): off by default. BM_ADS=1 turns the placements on, and a placement only renders when it has an AdSense ad-unit id here (create the units in AdSense, paste the ids).
    env.globals["ads_enabled"] = os.environ.get("BM_ADS") == "1"
    env.globals["ads_client"] = "ca-pub-4788078780190427"
    env.globals["ads_slots"] = {"article": "", "tierlist": "", "guide": ""}
    # **bold** in the hand-written comp guides; everything else escaped
    env.filters["guide_md"] = lambda v: Markup(re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", str(escape(v))))
    LEGAL = json.loads((Path(__file__).parent / "config" / "legal.json").read_text(encoding="utf-8"))
    LEGAL_PAGES_ON = {"contact"}
    if LEGAL.get("author_name") and LEGAL.get("about_fr") and LEGAL.get("about_en"):
        LEGAL_PAGES_ON.add("a-propos")
    if all((LEGAL.get(k) or {}).get(f) for k, f in (("publisher", "name"), ("publisher", "address"), ("host", "name"), ("host", "address"))):
        LEGAL_PAGES_ON.add("mentions-legales")
    env.globals["legal"] = LEGAL
    env.globals["legal_pages_on"] = LEGAL_PAGES_ON
    env.globals["riot_live"] = site_policy.RIOT_LIVE_FEATURES     # False: the Riot-key pages are not built, their links are hidden
    env.globals["link_ok"] = site_policy.link_ok                  # link_ok('/leaderboard/') -> False while those pages are off
    # Not a builtin on a plain jinja2.Environment (only Flask registers this)
    # -- needed to safely embed a translated string inside an inline <script>.
    # Must return Markup (safe), not a plain str: with autoescape=True a
    # plain str would get HTML-escaped a SECOND time after json.dumps already
    # quoted it, turning its `"` into `&quot;` -- which the browser leaves
    # un-decoded inside <script> text (it's not parsed as HTML there),
    # corrupting the string instead of just being redundant.
    env.filters["tojson"] = lambda v: Markup(json.dumps(v))
    env.filters["wow_money"] = lambda v, lg="fr": wow_guides.money(v, lg)
    # The attribute-context counterpart: a plain str (NOT Markup), so
    # autoescape=True DOES quote-escape it -- the opposite need from
    # tojson above, since this goes inside data-x="{{ ... }}" rather than
    # a <script> body. json.dumps's own double quotes would otherwise
    # prematurely close the HTML attribute; the browser HTML-decodes the
    # entities back before JSON.parse ever sees the string.
    env.filters["tojson_attr"] = lambda v: json.dumps(v)

    def seo_title(title):
        # Search Console (2026-09-26): many pages rank on page 1 but get almost no clicks, and
        # "BrokenMeta.gg | " in front pushed the words people actually type past Google's
        # truncation. Keyword first, brand last, brand dropped when it would not fit in 60 chars.
        # self.title() arrives as already-escaped Markup: unescape it first, or the plain str
        # returned below gets escaped a second time (Kha'Zix -> "Kha&amp;#39;Zix" in <title>).
        title = title.unescape() if isinstance(title, Markup) else str(title)
        title = " ".join(title.split())
        if title.startswith("BrokenMeta.gg | "):
            title = title[len("BrokenMeta.gg | "):]
            if len(title) + len(" | BrokenMeta.gg") <= 60:
                title += " | BrokenMeta.gg"
        return title
    env.filters["seo_title"] = seo_title

    def artfmt(text, lang="fr"):
        """Article inline markup (wow_articles.py docstring): escape first, then **bold**, {up}/{nerf}/{eq}
        badges, [up]..[/up] coloured text, {i:icon} game icons. Nothing else becomes HTML."""
        h = str(escape(text))
        h = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", h)
        for k, (fr_l, en_l) in wow_articles.KIND_LABEL.items():
            h = h.replace("{" + k + "}", f'<span class="chg chg-{k}">{fr_l if lang == "fr" else en_l}</span>')
            h = re.sub(r"\[" + k + r"\](.+?)\[/" + k + r"\]", r'<span class="t-' + k + r'">\1</span>', h)
        h = re.sub(r"\{i:([a-z0-9_]+)\}", r'<img class="art-ico" src="https://wow.zamimg.com/images/wow/icons/large/\1.jpg" alt="" width="20" height="20" loading="lazy">', h)
        return Markup(h)
    env.filters["artfmt"] = artfmt

    LANGS = ["fr", "en"]

    def lang_url(url_path: str, lang: str) -> str:
        parts = [p for p in url_path.strip("/").split("/") if p]
        if lang == "en":
            parts = ["en", *parts]
        return "/" + "/".join(parts) + "/" if parts else "/"

    def dist_path_for(url_path: str, lang: str) -> Path:
        parts = [p for p in lang_url(url_path, lang).strip("/").split("/") if p]
        return Path(DIST, *parts, "index.html") if parts else DIST / "index.html"

    def rel_prefix_for(url_path: str, lang: str) -> str:
        depth = len([p for p in lang_url(url_path, lang).strip("/").split("/") if p])
        return "../" * depth

    def canonical_for(url_path: str, lang: str) -> str:
        u = lang_url(url_path, lang)
        return BASE_URL if u == "/" else BASE_URL + u.strip("/") + "/"

    def lol_breadcrumbs(lang: str, *levels: tuple[str, str]) -> dict:
        """Home > League of Legends > (label key, path)... -- every path is a real page on the site."""
        crumbs = [(translate(lang, "breadcrumb_home"), canonical_for("/", lang)),
                  ("League of Legends", canonical_for("/league/", lang))]
        crumbs += [(LOL_CRUMB_LABEL[lang][key], canonical_for(path, lang)) for key, path in levels]
        return breadcrumb_schema(crumbs)

    _launch_manual: dict[str, list[int]] = {}          # page family -> [pages, mentions] that still say beta after the launch and need a human pass (printed at the end)

    # Date of each data collection, read from the data itself (never the build day), and its patch when known.
    DATA_STAMPS = {"tft": (combined["observed_at"][:10], site_policy.TFT.get("data_patch", ""))}
    if (OUT / "lol_champion_role_stats.json").exists():
        DATA_STAMPS["lol"] = (lol_role_stats_raw.get("generated_at", "")[:10] or None, site_policy.LOL.get("data_patch", ""))
    if (OUT / "lol_champion_guide.json").exists():      # this file carries no date of its own: its last write is the end of the guide collection
        DATA_STAMPS["lol_guide"] = (datetime.fromtimestamp((OUT / "lol_champion_guide.json").stat().st_mtime, timezone.utc).date().isoformat(),
                                    site_policy.LOL.get("guides_data_patch", ""))
    DATA_STAMPS = {k: v for k, v in DATA_STAMPS.items() if v[0]}

    # /tft/ (permanent address of the best comps, 2026-12-17): written intro + how S/A/B/C are decided.
    # The rule mirrors src/tft_tracker/tierlist.py (TIER_BUCKETS, ABSOLUTE_TIER_CEILING, SHRINKAGE_PRIOR_GAMES) and MIN_PLAY_COUNT here.
    TFT_HOME_TEXT = {
        "fr": {
            "intro": f"Cette page classe les compositions du Set {site_policy.TFT['set_number']} de Teamfight Tactics à partir de "
                     f"{combined['sample']['total_matches']:,} parties classées réelles".replace(",", " ") +
                     ", collectées sur les serveurs EUW, NA, BR et KR. Pour chaque compo, tu vois sa place moyenne, son taux de top 4 et le nombre de parties observées. "
                     "Les données sont datées et mises à jour ponctuellement, après les patchs importants. L'adresse de cette page ne change pas d'un set à l'autre.",
            "tiers_title": "Comment lire S, A, B et C",
            "tiers": [
                f"Seules les compos vues dans au moins {MIN_PLAY_COUNT} parties apparaissent dans la tier list. Elles sont triées par taux de top 4, corrigé pour les petits échantillons : une compo peu jouée est ramenée vers la moyenne de toutes les compos, pour qu'une série chanceuse ne suffise pas à la placer en haut.",
                "Les 12 % premières sont en tier S, les suivantes jusqu'à 40 % en A, jusqu'à 75 % en B, et le reste en C.",
                "Un garde-fou s'ajoute : une compo doit avoir une place moyenne corrigée de 4,30 au plus pour rester en S, 4,50 pour A et 4,80 pour B. Sinon, elle descend d'un tier. La place moyenne d'un lobby est toujours 4,50.",
            ],
        },
        "en": {
            "intro": f"This page ranks the Teamfight Tactics Set {site_policy.TFT['set_number']} comps from {combined['sample']['total_matches']:,} real ranked games, "
                     "collected on the EUW, NA, BR and KR servers. For each comp you get its average placement, its top 4 rate and the number of games observed. "
                     "The data is dated and refreshed from time to time, after major patches. This page keeps the same address from one set to the next.",
            "tiers_title": "How to read S, A, B and C",
            "tiers": [
                f"Only comps seen in at least {MIN_PLAY_COUNT} games appear in the tier list. They are sorted by top 4 rate, corrected for small samples: a rarely played comp is pulled toward the average of all comps, so a lucky streak is not enough to put it on top.",
                "The top 12% are S tier, the next ones up to 40% are A, up to 75% are B, and the rest are C.",
                "One more safeguard: a comp needs a corrected average placement of 4.30 or better to stay S, 4.50 for A and 4.80 for B. Otherwise it drops a tier. The average placement of a lobby is always 4.50.",
            ],
        },
    }

    def rank_scope_note(bracket: str, lang: str) -> list[str]:
        """2-3 sentences for /rank/<rank>/, computed from that rank's own data (tierlist_by_rank.json), so they say
        something specific about the rank and stay true after every collection."""
        raw = rank_raw_filtered.get(bracket) or []
        n_games = (by_rank["ranks"].get(bracket) or {}).get("total_matches")
        if not raw or not n_games:
            return []
        fr = lang == "fr"
        name = rank_bracket_label(bracket, lang)
        date = _news_date(combined["observed_at"][:10], lang)
        label = lambda c: f"{c['label']} {c['playstyle_tag']}" if c.get("playstyle_tag") else c["label"]
        s_comps = [c for c in raw if c.get("tier") == "S"]
        best = min(raw, key=lambda c: c["avg_placement"])
        num = (lambda x, d=2: f"{x:.{d}f}".replace(".", ",")) if fr else (lambda x, d=2: f"{x:.{d}f}")
        games = f"{n_games:,}".replace(",", " " if fr else ",")
        def lvl(rows):
            w = sum(c["play_count"] for c in rows)
            return sum(c["avg_level"] * c["play_count"] for c in rows) / w if w else 0
        out = [
            (f"En {name}, cette tier list s'appuie sur {games} parties classées collectées le {date} : {len(raw)} compos dépassent le seuil de "
             f"{MIN_PLAY_COUNT} parties, dont {len(s_comps)} en tier S.") if fr else
            (f"In {name}, this tier list is based on {games} ranked games collected on {date}: {len(raw)} comps clear the {MIN_PLAY_COUNT}-game "
             f"bar, {len(s_comps)} of them in S tier."),
            (f"La meilleure place moyenne à ce rang est celle de {label(best)} : {num(best['avg_placement'])}, avec "
             f"{num(best['top4_rate'] * 100, 1)} % de top 4 sur {best['play_count']} parties.") if fr else
            (f"The best average placement at this rank belongs to {label(best)}: {num(best['avg_placement'])}, with a "
             f"{num(best['top4_rate'] * 100, 1)}% top 4 rate over {best['play_count']} games."),
        ]
        if s_comps:
            out.append(
                (f"Les compos de tier S finissent en moyenne au niveau {num(lvl(s_comps))}, contre {num(lvl(raw))} pour l'ensemble des compos classées en {name}.") if fr else
                (f"S tier comps end the game at level {num(lvl(s_comps))} on average, against {num(lvl(raw))} for all ranked comps in {name}."))
        return out

    def comp_guide_ctx(slug: str, lang: str) -> dict:
        """Hand-written comp text (content/tft_comps/<slug>.json). Published only once marked validated;
        BM_PREVIEW_DRAFTS=1 shows the drafts locally (with their [À VALIDER] marks) for proof-reading."""
        t = site_policy.comp_text(slug)
        block = (t or {}).get(lang)
        if not block:
            return {}
        if site_policy.comp_text_validated(slug, lang):
            return {"comp_guide": block}
        if os.environ.get("BM_PREVIEW_DRAFTS") == "1":
            return {"comp_guide": block, "comp_guide_draft": True}
        return {}

    def render(template_name: str, url_path: str, lang: str, **ctx) -> None:
        # Site rules (site_policy.py): pages that need a live Riot key are not generated (404),
        # noindex pages get the robots meta (and stay out of the sitemap), ads only where allowed.
        if site_policy.removed(url_path):
            return
        ctx["robots_noindex"] = bool(ctx.get("robots_noindex")) or site_policy.noindex(url_path, lang)
        _own_noindex = bool(ctx.get("noindex"))      # some templates (WoW article drafts) print their own robots tag from "noindex"
        ctx["ads_page"] = site_policy.ads_allowed(url_path, ctx["robots_noindex"] or _own_noindex)
        _sk = site_policy.stamp_kind(url_path)
        if _sk and "data_stamp" not in ctx and DATA_STAMPS.get(_sk):
            _d, _p = DATA_STAMPS[_sk]
            ctx["data_stamp"] = ((f"Données du {_news_date(_d, lang)}" + (f", patch {_p}" if _p else "")) if lang == "fr"
                                 else (f"Data from {_news_date(_d, lang)}" + (f", patch {_p}" if _p else "")))
        tpl = env.get_template(template_name)
        other = "en" if lang == "fr" else "fr"
        page_ctx = {"canonical": canonical_for(url_path, lang), "alt_canonical": canonical_for(url_path, other), "alt_lang": other, **ctx}
        html = tpl.render(root=rel_prefix_for(url_path, lang), lang=lang,
                           generated_at=combined["generated_at"][:10], set_name=combined["set"], **page_ctx)
        if wow_content.launched() and (url_path.startswith("/wow-forever") or url_path == "/"):      # once the game is out: no more beta wording where it only says where the data comes from
            if not url_path.startswith(wow_content.LAUNCH_HISTORY_PREFIXES):      # the facts about the beta (level cap, auction house, access...) are rewritten as history by LAUNCH_FACTS; news and the beta page stay as written
                html = wow_content.launch_wording(html, lang)
                _left = wow_content.leftover_beta(html)
                if _left and url_path.startswith(wow_content.LAUNCH_REWRITE_PREFIXES):
                    print(f"[launch] {url_path} ({lang}) still mentions the beta: {_left[0]!r} (+{len(_left) - 1})")
                elif _left:      # what is left on the other pages: source titles and beta dates given as history, listed at the end of the build
                    _fam = (url_path.split("/")[2] if url_path.startswith("/wow-forever/") and url_path.count("/") > 2 else "(hub)") or "(hub)"
                    _lm = _launch_manual.setdefault(_fam, [0, 0])
                    _lm[0] += 1
                    _lm[1] += len(_left)
        out_path = dist_path_for(url_path, lang)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(html, encoding="utf-8")

    total_matches = combined["sample"]["total_matches"]

    CANON_RANK_ORDER = ["IRON", "BRONZE", "SILVER", "GOLD", "PLATINUM", "EMERALD", "DIAMOND", "MASTER", "GRANDMASTER", "CHALLENGER"]

    def rank_sort_key(key: str) -> int:
        idxs = [CANON_RANK_ORDER.index(p) for p in key.split("_") if p in CANON_RANK_ORDER]
        return min(idxs) if idxs else 999

    available_regions = [r for r in ["EUW", "NA", "BR", "KR"] if region_rows.get(r)]
    available_ranks = sorted([b for b in rank_rows if rank_rows.get(b)], key=rank_sort_key)

    # ---- Rank-bracket filter data (client-side, homepage only): a per-comp
    # numeric table for every individual bracket (Iron..Diamond, Master+),
    # so assets/js/rank-filter.js can let a visitor CHECK any combination
    # (not just click one bracket at a time like the region/rank chips
    # below) and recombine it into weighted-average stats + a live-
    # recomputed S/A/B/C tier, without a page reload or extra static pages
    # per combination. Sourced from the RAW by-rank-bracket payload (not
    # rank_rows, which already dropped comps below MIN_PLAY_COUNT *within
    # that one bracket alone* -- a comp too rare in e.g. Iron alone can
    # still clear the bar once Iron+Bronze+Silver are checked together, so
    # the client needs every bracket's real numbers to add them up itself).
    # Restricted to comp_vm_by_key: a bracket-only sample can never surface
    # a comp missing from the full combined dataset, since any one
    # bracket's play_count is always <= the combined one. Numbers only --
    # icons/labels/slugs/board art stay whatever the combined ("all ranks")
    # data already baked into the server-rendered card, unaffected by which
    # ranks are checked (see rank-filter.js for why that's a reasonable
    # simplification, not an accuracy gap for the numbers themselves).
    rank_filter_brackets = []
    rank_filter_comps: dict[str, dict[str, list]] = {}
    for b in sorted(by_rank["ranks"].keys(), key=rank_sort_key):
        payload = by_rank["ranks"][b]
        if not payload.get("total_matches"):
            continue
        rank_filter_brackets.append({
            "key": b, "label_fr": rank_bracket_label(b, "fr"), "label_en": rank_bracket_label(b, "en"),
            "total_matches": payload["total_matches"],
            "total_participants": payload.get("total_participants", 0),
        })
        for c in payload.get("comps", []):
            if c["key"] not in comp_vm_by_key or not c.get("play_count"):
                continue
            rank_filter_comps.setdefault(c["key"], {})[b] = [
                c["play_count"], round(c["avg_placement"], 3), round(c.get("top4_rate", 0), 4), round(c.get("win_rate", 0), 4),
            ]
    # Mirrors src/tft_tracker/tierlist.py's build_tier_list() exactly for the
    # two thresholds/bucketing that actually decide a comp's tier
    # (MIN_SAMPLE_FOR_TIER + TIER_BUCKETS) -- imported, not retyped, so the
    # two can't quietly drift apart. MIN_PLAY_COUNT/MAX_AVG_PLACEMENT are
    # build_site.py's own later "does it get a real page" gate (filter_
    # quality() above); the client applies the same gate to the combined
    # (selected-brackets) numbers before showing/tiering a comp.
    rank_filter_data = {
        "brackets": rank_filter_brackets,
        "comps": rank_filter_comps,
        "min_play_count": MIN_PLAY_COUNT,
        "max_avg_placement": MAX_AVG_PLACEMENT,
        "min_sample_for_tier": tft_config.MIN_SAMPLE_FOR_TIER,
        "tier_buckets": TIER_BUCKETS,
    }

    TFT_HOME = "/tft/"

    def region_root(r: str) -> str:
        return f"/region/{r.lower()}/"

    def rank_root(b: str) -> str:
        return f"/rank/{slugify(b)}/"

    def scope_root(kind: str, key: str | None) -> str:
        if kind == "region":
            return region_root(key)
        if kind == "rank":
            return rank_root(key)
        return TFT_HOME                       # the TFT overview moved from / to /tft/ (the home page is now the WoW: Forever hub)

    print("Fetching League of Legends glossary data (Data Dragon)...")
    ddragon_version = fetch_ddragon_version()
    lol_patch = patch_label(ddragon_version)        # "26.20", shown in the LoL guide and combo titles
    lol_items, lol_items_lookup, lol_champions, lol_rune_trees, lol_summoner_spells = fetch_lol_glossary_data(ddragon_version)
    print(f"League glossary: {len(lol_items)} items, {len(lol_champions)} champions, "
          f"{len(lol_rune_trees)} rune trees, {len(lol_summoner_spells)} summoner spells (Data Dragon {ddragon_version}).")
    lol_patch_icon_lookup = build_lol_patch_icon_lookup(lol_champions, lol_items_lookup, lol_rune_trees)
    lol_champ_by_id = {c["id"]: c for c in lol_champions}
    # Riot's live Match-V5 API and Data Dragon's roster disagree on the
    # exact casing of a handful of champion ids (e.g. real matches report
    # "FiddleSticks", Data Dragon's key is "Fiddlesticks") -- remap the
    # pipeline's raw keys against the real ddragon roster case-insensitively
    # so those champions aren't silently dropped from role/item/matchup
    # stats. Unknown ids (a removed/renamed champion the pipeline once saw)
    # pass through unchanged and simply won't resolve to any page.
    _lol_id_by_lower = {cid.lower(): cid for cid in lol_champ_by_id}

    def _canon_lol_id(raw_id: str) -> str:
        return _lol_id_by_lower.get(raw_id.lower(), raw_id)

    lol_role_stats_by_champion = {_canon_lol_id(k): v for k, v in lol_role_stats_by_champion.items()}
    lol_items_by_champion = {_canon_lol_id(k): v for k, v in lol_items_by_champion.items()}
    lol_runes_by_champion = {_canon_lol_id(k): v for k, v in lol_runes_by_champion.items()}
    lol_matchups_by_role = {
        role: {_canon_lol_id(champ_id): [{**row, "enemy": _canon_lol_id(row["enemy"])} for row in rows]
               for champ_id, rows in champs.items()}
        for role, champs in lol_matchups_by_role.items()
    }
    lol_rune_by_id = {r["id"]: r for t in lol_rune_trees for slot in t["slots"] for r in slot}
    lol_tree_by_id = {t["id"]: t for t in lol_rune_trees}
    lol_champ_by_slug = {c["slug"]: c for c in lol_champions}
    lol_spells_by_key = {lg: {str(sp["key"]): {"name": sp["name_" + lg], "icon_file": sp["icon_file"]} for sp in lol_summoner_spells if sp.get("key")}
                         for lg in ("fr", "en")}
    _guide_path = OUT / "lol_champion_guide.json"
    lol_guide_by_champion: dict[str, dict] = {}
    if _guide_path.exists():
        _guide_raw = json.loads(_guide_path.read_text(encoding="utf-8"))
        lol_guide_by_champion = {_canon_lol_id(k): v for k, v in _guide_raw.get("by_champion", {}).items()}
    # which guides exist per language: FR = every champion with measured data, EN = those that also have an English editorial
    lol_guide_slugs_by_lang = {
        "fr": {c["slug"] for c in lol_champions if c["id"] in lol_guide_by_champion},
        "en": {c["slug"] for c in lol_champions if c["id"] in lol_guide_by_champion and "en" in (LOL_GUIDE_EDITORIAL.get(c["id"]) or {})},
    }
    env.globals["lol_guide_slugs_by_lang"] = lol_guide_slugs_by_lang
    lol_item_usage = build_item_usage_index(lol_guide_by_champion)

    # ---- /league/tendances/: biggest real win-rate movers since the
    # previous data refresh, same "need 2+ real snapshots" pattern as TFT's
    # own /tendances/ above (see lol_pipeline.py's _append_lol_role_history).
    # Limited to champion+role combos that clear the same 100-game bar as
    # the tier list itself (LOL_TIER_LIST_MIN_GAMES) in BOTH snapshots, so a
    # small-sample fluke can't manufacture a fake "riser". ----
    _lol_role_label = {"top": "Top", "jungle": "Jungle", "mid": "Mid", "adc": "ADC", "support": "Support"}
    lol_snapshot_dates = sorted({s["date"] for s in lol_role_history.get("snapshots", [])})
    lol_latest_snap_date = lol_snapshot_dates[-1] if lol_snapshot_dates else None
    lol_prev_snap_date = lol_snapshot_dates[-2] if len(lol_snapshot_dates) >= 2 else None
    lol_history_by_key: dict[str, list[dict]] = {}
    for snap in lol_role_history.get("snapshots", []):
        for key, row in snap.get("entries", {}).items():
            lol_history_by_key.setdefault(key, []).append({"date": snap["date"], **row})
    for _rows in lol_history_by_key.values():
        _rows.sort(key=lambda r: r["date"])

    # ---- /league/leaderboard/world-stat/: avg-LP-over-time chart, same
    # build_elo_chart_svg() the TFT World Stat page above already uses --
    # only the elo curve, no top-10/top-comps columns (those come from a
    # live per-player Worker fetch for League, not a static pipeline
    # dataset, see lol_leaderboard.html). ----
    lol_ws_snapshots = lol_leaderboard_history.get("snapshots", [])
    lol_ws_regions_present = [r for r in ["EUW", "NA", "BR", "KR"]
                               if any(s.get("avgLp", {}).get(r) is not None for s in lol_ws_snapshots)]
    _lol_latest_ws_snapshot = lol_ws_snapshots[-1] if lol_ws_snapshots else None
    lol_ws_legend = [{"name": REGION_SHORT.get(r, r), "color": REGION_COLOR_VAR[r],
                       "value": (f"{round(_lol_latest_ws_snapshot['avgLp'][r])} LP"
                                 if _lol_latest_ws_snapshot and _lol_latest_ws_snapshot.get("avgLp", {}).get(r) is not None else "—")}
                      for r in lol_ws_regions_present]

    def build_lol_trend_rows(lang: str, min_delta: float = 0.02, top_n: int = 15) -> tuple[list[dict], list[dict]]:
        if not lol_prev_snap_date:
            return [], []
        movers = []
        for key, hist in lol_history_by_key.items():
            by_date = {h["date"]: h for h in hist}
            if lol_latest_snap_date not in by_date or lol_prev_snap_date not in by_date:
                continue
            prev_row, latest_row = by_date[lol_prev_snap_date], by_date[lol_latest_snap_date]
            if prev_row["games"] < LOL_TIER_LIST_MIN_GAMES or latest_row["games"] < LOL_TIER_LIST_MIN_GAMES:
                continue
            champ_id, role = key.split("|", 1)
            champ = lol_champ_by_id.get(_canon_lol_id(champ_id))
            if not champ:
                continue
            delta = latest_row["win_rate"] - prev_row["win_rate"]
            if abs(delta) < min_delta:
                continue
            movers.append({
                "slug": champ["slug"], "icon_file": champ["icon_file"],
                "name": champ["name_fr"] if lang == "fr" else champ["name_en"],
                "role": role, "role_label": _lol_role_label.get(role, role),
                "prev_win_rate": prev_row["win_rate"], "latest_win_rate": latest_row["win_rate"],
                "delta": round(abs(delta), 4),
            })
        risers = sorted((m for m in movers if m["latest_win_rate"] > m["prev_win_rate"]), key=lambda m: -m["delta"])[:top_n]
        fallers = sorted((m for m in movers if m["latest_win_rate"] < m["prev_win_rate"]), key=lambda m: -m["delta"])[:top_n]
        return risers, fallers

    # ---- /league/changements/: every champion+role whose LETTER TIER (the
    # same S/A/B/C rank-based bucketing as /league/tier-list/, LOL_TIER_BUCKETS)
    # actually crossed a boundary between the last two snapshots -- same idea
    # as the TFT tier changelog above, but League's tier isn't stored per
    # snapshot (it's a relative rank within that snapshot's champion pool, not
    # an absolute classification), so it has to be recomputed for each of the
    # two dates from the raw win-rate history instead of read back directly.
    def build_lol_tier_changelog(lang: str) -> tuple[list[dict], list[dict]]:
        if not lol_prev_snap_date:
            return [], []

        def tiers_for_date(date: str) -> dict[str, str]:
            rows_by_role: dict[str, list[tuple[str, float]]] = defaultdict(list)
            for key, hist in lol_history_by_key.items():
                row = next((h for h in hist if h["date"] == date), None)
                if not row or row["games"] < LOL_TIER_LIST_MIN_GAMES:
                    continue
                _champ_id, role = key.split("|", 1)
                rows_by_role[role].append((key, row["win_rate"]))
            tier_by_key: dict[str, str] = {}
            for _role, rows in rows_by_role.items():
                rows.sort(key=lambda r: -r[1])
                n = len(rows)
                cursor = 0
                for tier_name, frac in LOL_TIER_BUCKETS:
                    end = n if tier_name == "C" else min(n, round(n * frac))
                    for row_key, _wr in rows[cursor:max(end, cursor)]:
                        tier_by_key[row_key] = tier_name
                    cursor = max(end, cursor)
            return tier_by_key

        prev_tiers = tiers_for_date(lol_prev_snap_date)
        latest_tiers = tiers_for_date(lol_latest_snap_date)
        changes = []
        for key, latest_tier in latest_tiers.items():
            prev_tier = prev_tiers.get(key)
            if not prev_tier or prev_tier == latest_tier:
                continue
            prev_row = next(h for h in lol_history_by_key[key] if h["date"] == lol_prev_snap_date)
            if prev_row["games"] < LOL_TIER_LIST_MIN_GAMES * 3:
                continue  # prev reading too small-sample to trust the flip -- same guard as TFT's own changelog
            champ_id, role = key.split("|", 1)
            champ = lol_champ_by_id.get(_canon_lol_id(champ_id))
            if not champ:
                continue
            changes.append({
                "slug": champ["slug"], "icon_file": champ["icon_file"],
                "name": champ["name_fr"] if lang == "fr" else champ["name_en"],
                "role": role, "role_label": _lol_role_label.get(role, role),
                "prev_tier": prev_tier, "prev_tier_var": TIER_VAR.get(prev_tier, "var(--gray)"),
                "latest_tier": latest_tier, "latest_tier_var": TIER_VAR.get(latest_tier, "var(--gray)"),
                "jump": abs(TIER_SORT[latest_tier] - TIER_SORT[prev_tier]),
            })
        promotions = sorted((c for c in changes if TIER_SORT[c["latest_tier"]] < TIER_SORT[c["prev_tier"]]),
                             key=lambda c: (-c["jump"], c["name"]))
        demotions = sorted((c for c in changes if TIER_SORT[c["latest_tier"]] > TIER_SORT[c["prev_tier"]]),
                            key=lambda c: (-c["jump"], c["name"]))
        return promotions, demotions

    # Read by social_content/publish_discord_lol_digest.py (the League Discord
    # alert): same movers/tier changes the /league/tendances/ and
    # /league/changements/ pages show, French names, written once per build.
    _dg_risers, _dg_fallers = build_lol_trend_rows("fr")
    _dg_up, _dg_down = build_lol_tier_changelog("fr")
    (OUT / "lol_trends_digest.json").write_text(json.dumps({
        "prev_date": lol_prev_snap_date, "latest_date": lol_latest_snap_date,
        "risers": [{k: r[k] for k in ("name", "role_label", "prev_win_rate", "latest_win_rate", "delta")} for r in _dg_risers],
        "fallers": [{k: r[k] for k in ("name", "role_label", "prev_win_rate", "latest_win_rate", "delta")} for r in _dg_fallers],
        "promotions": [{k: r[k] for k in ("name", "role_label", "prev_tier", "latest_tier", "jump")} for r in _dg_up],
        "demotions": [{k: r[k] for k in ("name", "role_label", "prev_tier", "latest_tier", "jump")} for r in _dg_down],
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    _unmatched_patch_names = sorted({c["name_en"] for p in PATCHES_LOL["en"] for c in p["changes"]
                                      if c["name_en"].lower() not in lol_patch_icon_lookup and c["kind"] != "system"})
    if _unmatched_patch_names:
        print(f"  [warn] League patch notes: no icon match for {_unmatched_patch_names}")

    print("Building comp / champion / list pages (FR + EN)...")
    for lang in LANGS:
        render("champions_list.html", "/champions/", lang, active_nav="champions", champions=champion_vms)
        render("items_list.html", "/objets/", lang, active_nav="items",
               items=[localize_item(it, lang) for it in item_vms])
        render("trends.html", "/tendances/", lang, active_nav="trends",
               has_data=bool(prev_snap_date), prev_date=prev_snap_date, latest_date=latest_snap_date,
               risers=trend_risers, fallers=trend_fallers)
        render("tier_changelog.html", "/changements/", lang, active_nav="changelog",
               has_data=bool(prev_snap_date), prev_date=prev_snap_date, latest_date=latest_snap_date,
               promotions=tier_promotions, demotions=tier_demotions)
        render("counters.html", "/contres/", lang, active_nav="counters")
        render("sleepers.html", "/pepites-cachees/", lang, active_nav="sleepers",
               sleeper_champions=sleeper_champions, sleeper_comps=sleeper_comps)
        render("combos.html", "/combos-objets/", lang, active_nav="combos",
               combos=[localize_combo(c, lang) for c in combo_vms[:60]])

        # ---- Glossaire ----
        render("glossary_index.html", "/glossaire/", lang, active_nav="glossary", counts={
            "champions": len(glossary_champions), "families": len(glossary_families),
            "augments": len(glossary_augments_flat), "items": len(glossary_items),
        })
        render("glossary_champions.html", "/glossaire/champions/", lang, active_nav="glossary", champions=glossary_champions)
        render("glossary_families.html", "/glossaire/familles/", lang, active_nav="glossary", families=glossary_families)
        for f in glossary_families:
            render("glossary_family_detail.html", f"/glossaire/familles/{f['slug']}/", lang, active_nav="glossary",
                   f=localize_family(f, lang), robots_noindex=not f.get("comps"))   # no ranked comp: noindex (2026-12-17)
        render("glossary_augments.html", "/glossaire/augments/", lang, active_nav="glossary",
               augment_groups=[{**g, "augments": [localize_augment(a, lang) for a in g["augments"]]}
                                for g in glossary_augment_groups])
        render("glossary_items.html", "/glossaire/objets/", lang, active_nav="glossary",
               items=[localize_item(it, lang) for it in glossary_items])
        for it in glossary_items:
            _itv = localize_item(it, lang)
            _item_url = canonical_for(f"/glossaire/objets/{it['slug']}/", lang)
            render("glossary_item_detail.html", f"/glossaire/objets/{it['slug']}/", lang, active_nav="glossary",
                   it=_itv,
                   breadcrumb_schema=breadcrumb_schema([
                       (translate(lang, "breadcrumb_home"), canonical_for(TFT_HOME, lang)),
                       (translate(lang, "nav_glossary"), canonical_for("/glossaire/", lang)),
                       (translate(lang, "nav_glossary_items"), canonical_for("/glossaire/objets/", lang)),
                       (_itv["name"], _item_url),
                   ]),
                   article_schema=build_article_schema(f"{_itv['name']} — {SET_LABEL}", _item_url,
                                                  translate(lang, "item_detail_desc", _itv["name"]),
                                                  image=f"{BASE_URL}assets/items/{it['slug']}.png"))

        lb_regions = [{"code": r["code"], "name": REGION_NAMES[lang].get(r["code"], r["code"]),
                       "rows": [{**row, "form": [{**sq, "title": (translate(lang, "placement_colon", sq["placement"]) if sq["placement"] is not None else "")} for sq in row["form"]]}
                                for row in r["rows"]]}
                      for r in lb_regions_raw]
        render("leaderboard.html", "/leaderboard/", lang, active_nav="leaderboard", regions=lb_regions)
        render("world_stat.html", "/leaderboard/world-stat/", lang, active_nav="leaderboard",
               elo_chart_svg=build_elo_chart_svg(ws_snapshots, ws_regions_present, lang), legend=legend, single_point=len(ws_snapshots) == 1,
               area_chart_payload=build_area_chart_payload(ws_snapshots, ws_regions_present),
               region_cols=region_cols, comp_cols=comp_cols)
        render("patch_notes.html", "/patch-notes/", lang, active_nav="patchnotes", patches=PATCHES[lang])
        render("metascope.html", "/metascope/", lang, active_nav="metascope")
        # ---- /league/ landing: real numbers only (tier list, trend movers, most-played, latest hand-written patch)
        _home_roles = build_lol_tier_list(lol_role_stats_by_champion, lol_champions, lang)
        _home_risers, _home_fallers = build_lol_trend_rows(lang, top_n=5)
        _home_games: dict[str, int] = defaultdict(int)
        for _cid, _info in lol_role_stats_by_champion.items():
            for _row in _info["roles"].values():
                _home_games[_cid] += _row["games"]
        _home_popular = []
        for _cid in sorted(_home_games, key=lambda k: -_home_games[k])[:10]:
            _hc = lol_champ_by_id.get(_cid)
            if _hc:
                _home_popular.append({"slug": _hc["slug"], "icon_file": _hc["icon_file"], "name": _hc["name_fr"] if lang == "fr" else _hc["name_en"]})
        _home_by_role = [{"role": _r, "label": _lol_role_label[_r], "rows": _home_roles[_r][:3]} for _r in ("top", "jungle", "mid", "adc", "support") if _home_roles.get(_r)]
        _hero = lol_champ_by_id.get(next(iter(sorted(_home_games, key=lambda k: -_home_games[k])), ""), None)
        render("league_profile.html", "/league/", lang, active_nav="league", active_sub="lol-profile", league_i18n=LEAGUE_UI_I18N[lang],
               breadcrumb_schema=lol_breadcrumbs(lang),
               ddragon_version=ddragon_version, role_icons=LOL_ROLE_ICON_SVG,
               home={"by_role": _home_by_role, "risers": _home_risers, "fallers": _home_fallers, "popular": _home_popular,
                     "patch": (PATCHES_LOL[lang] or [None])[0], "hero_champion": {"id": _hero["id"]} if _hero else None,
                     "news": [dict(i, date_label=_news_date(i["date"], lang)) for i in game_news.items_for(_game_news["lol"], lang)[:5]]})

        for _g, _gpath, _gnav, _gsub in (("tft", "/tft/actualites/", "tnews", None), ("lol", "/league/actualites/", "league", "lol-news")):
            _gitems = game_news.items_for(_game_news[_g], lang)
            if not _gitems:
                continue
            _gtx = {**GAME_NEWS_TX[_g][lang], **GAME_NEWS_TX["common"][lang]}
            assert len(_gtx["title"]) <= 60 and len(_gtx["desc"]) <= 155
            _grows = [dict(i, date_label=_news_date(i["date"], lang), tag_label=game_news.TAGS[i["tag"]][0 if lang == "fr" else 1], source_label=i["source"], own_href=None) for i in _gitems]
            _gdays = []
            for _r in _grows:
                if not _gdays or _gdays[-1][0] != _r["date_label"]:
                    _gdays.append((_r["date_label"], []))
                _gdays[-1][1].append(_r)
            _gtags = [{"id": k, "label": v[0 if lang == "fr" else 1], "n": sum(1 for r in _grows if r["tag"] == k)} for k, v in game_news.TAGS.items()]
            _gurl = canonical_for(_gpath, lang)
            render("game_news.html", _gpath, lang, active_nav=_gnav, active_sub=_gsub, nw=_gtx, items=_grows, days=_gdays, tags=_gtags,
                   breadcrumb_schema=breadcrumb_schema([(translate(lang, "breadcrumb_home"), canonical_for("/", lang))]
                                                      + ([] if _g == "tft" else [("League of Legends", canonical_for("/league/", lang))]) + [(_gtx["h1"], _gurl)]),
                   news_schema={"@context": "https://schema.org", "@type": "CollectionPage", "name": _gtx["h1"], "url": _gurl, "inLanguage": lang,
                                "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": n + 1, "url": r["url"], "name": r["title"]} for n, r in enumerate(_grows[:20])]}})


        # ---- Glossaire League of Legends (objets + champions, données
        # réelles Data Dragon -- voir fetch_lol_glossary_data) ----
        render("lol_glossary_items.html", "/league/glossaire/objets/", lang, active_nav="league", active_sub="lol-glossary-items",
               breadcrumb_schema=lol_breadcrumbs(lang, ("items", "/league/glossaire/objets/")),
               ddragon_version=ddragon_version, items=[localize_lol_item(it, lang) for it in lol_items])
        for it in lol_items:
            _lit = lol_item_detail_view(it, lang, lol_items_lookup)
            # who buys this item in our ranked games (2026-10-15): data of the guides, same source as the build tables
            _lit["usage"] = item_usage_view(lol_item_usage, it["id"], _lit["name"], lol_champ_by_id, lang, lol_guide_slugs_by_lang[lang])
            _lit_url = canonical_for(f"/league/glossaire/objets/{it['slug']}/", lang)
            # 2026-10-14 (Search Console: 0 clicks in 28 days, 82 % of these pages under 80 words, copies of Riot's data, and they fill the "discovered, not indexed" backlog):
            # item pages stay reachable for the visitors but are noindex,follow and out of the sitemap.
            render("lol_glossary_item_detail.html", f"/league/glossaire/objets/{it['slug']}/", lang, robots_noindex=True,
                   active_nav="league", active_sub="lol-glossary-items",
                   ddragon_version=ddragon_version, it=_lit,
                   breadcrumb_schema=breadcrumb_schema([
                       (translate(lang, "breadcrumb_home"), canonical_for("/", lang)),
                       ("League of Legends", canonical_for("/league/", lang)),
                       (LOL_CRUMB_LABEL[lang]["items"], canonical_for("/league/glossaire/objets/", lang)),
                       (_lit["name"], _lit_url),
                   ]),
                   article_schema=build_article_schema(f"{_lit['name']} — League of Legends", _lit_url,
                                                  translate(lang, "lol_item_detail_desc", _lit["name"]),
                                                  image=f"https://ddragon.leagueoflegends.com/cdn/{ddragon_version}/img/item/{_lit['icon_file']}"))
        render("lol_glossary_champions.html", "/league/glossaire/champions/", lang, active_nav="league", active_sub="lol-glossary-champions",
               breadcrumb_schema=lol_breadcrumbs(lang, ("champions", "/league/glossaire/champions/")),
               ddragon_version=ddragon_version, champions=[localize_lol_champion(c, lang) for c in lol_champions],
               class_options=list(LOL_CLASS_LABEL["fr" if lang == "fr" else "en"].items()))
        for c in lol_champions:
            _lcv = lol_champion_detail_view(c, lang, lol_role_stats_by_champion, lol_items_by_champion,
                                             lol_items_lookup, lol_matchups_by_role, lol_champ_by_id,
                                             lol_runes_by_champion, lol_rune_by_id, lol_tree_by_id)
            _lcv_url = canonical_for(f"/league/glossaire/champions/{c['slug']}/", lang)
            render("lol_glossary_champion_detail.html", f"/league/glossaire/champions/{c['slug']}/", lang,
                   active_nav="league", active_sub="lol-glossary-champions",
                   ddragon_version=ddragon_version,
                   d=_lcv, guide_available=(c["slug"] in lol_guide_slugs_by_lang[lang]),
                   breadcrumb_schema=breadcrumb_schema([
                       (translate(lang, "breadcrumb_home"), canonical_for("/", lang)),
                       ("League of Legends", canonical_for("/league/", lang)),
                       (LOL_CRUMB_LABEL[lang]["champions"], canonical_for("/league/glossaire/champions/", lang)),
                       (_lcv["name"], _lcv_url),
                   ]),
                   article_schema=build_article_schema(f"{_lcv['name']} — League of Legends", _lcv_url,
                                                  translate(lang, "lol_champ_detail_desc", _lcv["name"], _lcv["title"]),
                                                  image=f"https://ddragon.leagueoflegends.com/cdn/{ddragon_version}/img/champion/{_lcv['icon_file']}"))
            # A dedicated /contres/ page per champion (real per-role
            # matchup breakdown, only built for a champion that actually
            # has one) -- separate from the short 3-row teaser on the main
            # fiche above so the two pages don't show the exact same table
            # twice (SEO audit, 2026-09-16: "contre [champion]"/"counters
            # [champion]" gets its own targeted URL+H1 instead of only
            # ever being a section on the champion sheet).
            if _lcv["matchups"]:
                _counters_url = canonical_for(f"/league/glossaire/champions/{c['slug']}/contres/", lang)
                _counters_faq = []
                if _lcv["toughest_counter"]:
                    tc = _lcv["toughest_counter"]
                    _counters_faq.append({
                        "q": translate(lang, "lol_counters_faq_toughest_q", _lcv["name"]),
                        "a": translate(lang, "lol_counters_faq_toughest_a", _lcv["name"], tc["name"], tc["role_label"], f"{tc['win_rate'] * 100:.1f}"),
                    })
                if _lcv["easiest_matchup"]:
                    em = _lcv["easiest_matchup"]
                    _counters_faq.append({
                        "q": translate(lang, "lol_counters_faq_easiest_q", _lcv["name"]),
                        "a": translate(lang, "lol_counters_faq_easiest_a", _lcv["name"], em["name"], em["role_label"], f"{em['win_rate'] * 100:.1f}"),
                    })
                # French counters pages: 63 impressions at position 48.9 in 28 days -> noindex,follow, out of the sitemap (the English ones stay, see the 2026-10-14 glossary review)
                render("lol_champion_counters.html", f"/league/glossaire/champions/{c['slug']}/contres/", lang, robots_noindex=(lang == "fr"),
                       active_nav="league", active_sub="lol-glossary-champions",
                       ddragon_version=ddragon_version, d=_lcv, faq=_counters_faq,
                       guide_available=(c["slug"] in lol_guide_slugs_by_lang[lang]),
                       breadcrumb_schema=breadcrumb_schema([
                           (translate(lang, "breadcrumb_home"), canonical_for("/", lang)),
                           ("League of Legends", canonical_for("/league/", lang)),
                           (LOL_CRUMB_LABEL[lang]["champions"], canonical_for("/league/glossaire/champions/", lang)),
                           (_lcv["name"], _lcv_url),
                           (translate(lang, "lol_champ_matchups_title"), _counters_url),
                       ]),
                       faq_schema={
                           "@context": "https://schema.org", "@type": "FAQPage",
                           "mainEntity": [{"@type": "Question", "name": f["q"],
                                           "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in _counters_faq],
                       } if _counters_faq else None)
        # ---- champion guides (/league/guide/<slug>/): FR for every champion with data, EN for the ones with an English editorial
        _gt = GUIDE_TXT[lang]
        _tier_lookup = {}
        for _role, _rows in build_lol_tier_list(lol_role_stats_by_champion, lol_champions, "fr").items():
            for _i, _r in enumerate(_rows):
                _tier_lookup[(_r["slug"], _role)] = {"tier": _r.get("tier"), "rank": _i + 1, "of": len(_rows)}
        _role_ctx = build_role_context(lol_guide_by_champion, lol_champ_by_id, lang)
        lol_guide_index: list[dict] = []
        lol_combo_index: list[dict] = []
        for c in lol_champions:
            if c["slug"] not in lol_guide_slugs_by_lang[lang]:
                continue
            _gd = lol_champion_detail_view(c, lang, lol_role_stats_by_champion, lol_items_by_champion,
                                            lol_items_lookup, lol_matchups_by_role, lol_champ_by_id,
                                            lol_runes_by_champion, lol_rune_by_id, lol_tree_by_id)
            _gguide = lol_guide_by_champion[c["id"]]
            _grole = max(_gguide["roles"], key=lambda r: _gguide["roles"][r]["games"])
            _gmatch = next((m["enemies"] for m in _gd["matchups"] if m["role"] == _grole), [])
            _gv = build_guide_view(lang=lang, d=_gd, champ=c, guide=_gguide, editorial=(LOL_GUIDE_EDITORIAL.get(c["id"]) or {}).get(lang),
                                   items_lookup=lol_items_lookup, spells_by_key=lol_spells_by_key[lang], champ_by_slug=lol_champ_by_slug,
                                   tier_info=_tier_lookup.get((c["slug"], _grole)), matchups_for_role=_gmatch,
                                   rune_pages=_gd["rune_pages"], rune_by_id=lol_rune_by_id, tree_by_id=lol_tree_by_id, patch=lol_patch,
                                   role_ctx=_role_ctx, guide_slugs=lol_guide_slugs_by_lang[lang])
            if not _gv:
                continue
            lol_guide_index.append({"slug": c["slug"], "name": _gv["name"], "icon_file": _gv["icon_file"], "role": _gv["main_role"],
                                    "role_label": _gv["role_label"], "win_rate": _gv["win_rate"], "games": _gv["games"],
                                    "tier": (_gv["tier"] or {}).get("tier")})
            _g_url = canonical_for(f"/league/guide/{c['slug']}/", lang)
            _g_extra = {}
            if lang == "fr" and c["slug"] not in lol_guide_slugs_by_lang["en"]:
                # no English twin yet: no hreflang, and the EN toggle falls back to the English champion sheet
                _g_extra = {"no_hreflang": True, "alt_canonical": canonical_for(f"/league/glossaire/champions/{c['slug']}/", "en")}
            render("lol_guide.html", f"/league/guide/{c['slug']}/", lang, active_nav="league", active_sub="lol-guides",
                   ddragon_version=ddragon_version, g=_gv, has_counters=bool(_gd["matchups"]), updated=combined["generated_at"][:10], **_g_extra,
                   breadcrumb_schema=breadcrumb_schema([
                       (translate(lang, "breadcrumb_home"), canonical_for("/", lang)),
                       ("League of Legends", canonical_for("/league/", lang)),
                       (_gt["hub"], canonical_for("/league/guide/", lang)),
                       (_gt["guide"].format(n=_gv["name"]), _g_url),
                   ]),
                   article_schema={**build_article_schema(_gt["article"].format(n=_gv["name"]), _g_url,
                                                        _gv["intro"], image=f"https://ddragon.leagueoflegends.com/cdn/img/champion/splash/{_gv['id']}_0.jpg"),
                                   "dateModified": combined["generated_at"][:10],
                                   "inLanguage": lang},
                   faq_schema={"@context": "https://schema.org", "@type": "FAQPage",
                               "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}}
                                              for f in _gv["faq"]]} if _gv["faq"] else None)
            # ---- combo page (/league/combos/<slug>/): see build_combo_view for why it exists
            _cv = build_combo_view(_gv, lang, patch=lol_patch)
            if _cv:
                _c_url = canonical_for(f"/league/combos/{c['slug']}/", lang)
                _c_h1 = f"Combos {_gv['name']}" if lang == "fr" else f"{_gv['name']} combos"
                lol_combo_index.append({"slug": c["slug"], "name": _gv["name"], "icon_file": _gv["icon_file"], "role": _gv["main_role"],
                                        "games": _gv["games"], "main_seq": _cv["main_seq"]})
                render("lol_combos.html", f"/league/combos/{c['slug']}/", lang, active_nav="league", active_sub="lol-combos",
                       ddragon_version=ddragon_version, g=_gv, cv=_cv, updated=combined["generated_at"][:10], **_g_extra,
                       breadcrumb_schema=breadcrumb_schema([
                           (translate(lang, "breadcrumb_home"), canonical_for("/", lang)),
                           ("League of Legends", canonical_for("/league/", lang)),
                           ("Combos", canonical_for("/league/combos/", lang)),
                           (_c_h1, _c_url),
                       ]),
                       article_schema={**build_article_schema(_c_h1, _c_url, _cv["seo_description"],
                                                            image=f"https://ddragon.leagueoflegends.com/cdn/img/champion/splash/{_gv['id']}_0.jpg"),
                                       "dateModified": combined["generated_at"][:10], "inLanguage": lang},
                       faq_schema={"@context": "https://schema.org", "@type": "FAQPage",
                                   "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}}
                                                  for f in _cv["faq"]]})
        if lol_combo_index:
            _chub_extra = {}
            if lang == "fr" and not lol_guide_slugs_by_lang["en"]:
                _chub_extra = {"no_hreflang": True, "alt_canonical": canonical_for("/league/glossaire/champions/", "en")}
            render("lol_combos_index.html", "/league/combos/", lang, active_nav="league", active_sub="lol-combos",
                   ddragon_version=ddragon_version, combos=sorted(lol_combo_index, key=lambda x: x["name"]),
                   by_role={r: sorted([x for x in lol_combo_index if x["role"] == r], key=lambda x: -x["games"])[:12]
                            for r in ("top", "jungle", "mid", "adc", "support")},
                   **_chub_extra,
                   breadcrumb_schema=breadcrumb_schema([
                       (translate(lang, "breadcrumb_home"), canonical_for("/", lang)),
                       ("League of Legends", canonical_for("/league/", lang)),
                       ("Combos", canonical_for("/league/combos/", lang)),
                   ]))
        if lol_guide_index:
            _hub_sorted = sorted(lol_guide_index, key=lambda x: x["name"])
            _hub_extra = {}
            if lang == "fr" and not lol_guide_slugs_by_lang["en"]:
                _hub_extra = {"no_hreflang": True, "alt_canonical": canonical_for("/league/glossaire/champions/", "en")}
            render("lol_guides_index.html", "/league/guide/", lang, active_nav="league", active_sub="lol-guides",
                   ddragon_version=ddragon_version, guides=_hub_sorted,
                   popular=sorted(lol_guide_index, key=lambda x: -x["games"])[:12],
                   by_role={r: sorted([x for x in lol_guide_index if x["role"] == r], key=lambda x: -x["games"])[:12]
                            for r in ("top", "jungle", "mid", "adc", "support")},
                   **_hub_extra,
                   breadcrumb_schema=breadcrumb_schema([
                       (translate(lang, "breadcrumb_home"), canonical_for("/", lang)),
                       ("League of Legends", canonical_for("/league/", lang)),
                       (_gt["hub"], canonical_for("/league/guide/", lang)),
                   ]),
                   item_list_schema={"@context": "https://schema.org", "@type": "ItemList", "name": _gt["hub_name"],
                                     "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": _gt["guide"].format(n=x["name"]),
                                                          "url": canonical_for(f"/league/guide/{x['slug']}/", lang)}
                                                         for i, x in enumerate(_hub_sorted)]})
        _lol_trees, _lol_spells = localize_lol_runes_page(lol_rune_trees, lol_summoner_spells, lang)
        render("lol_glossary_runes.html", "/league/glossaire/runes/", lang, active_nav="league", active_sub="lol-glossary-runes",
               breadcrumb_schema=lol_breadcrumbs(lang, ("runes", "/league/glossaire/runes/")),
               ddragon_version=ddragon_version, trees=_lol_trees, summoner_spells=_lol_spells)
        render("lol_patch_notes.html", "/league/patch-notes/", lang, active_nav="league", active_sub="lol-patchnotes",
               breadcrumb_schema=lol_breadcrumbs(lang, ("patch", "/league/patch-notes/")),
               ddragon_version=ddragon_version,
               patches=[{**p, "changes": [lol_patch_change_view(c, lol_patch_icon_lookup) for c in p["changes"]]}
                        for p in PATCHES_LOL[lang]])
        render("lol_leaderboard.html", "/league/leaderboard/", lang, active_nav="league", active_sub="lol-leaderboard",
               breadcrumb_schema=lol_breadcrumbs(lang, ("leaderboard", "/league/leaderboard/")))
        render("lol_compare.html", "/league/comparer/", lang, active_nav="league", active_sub="lol-compare",
               breadcrumb_schema=lol_breadcrumbs(lang, ("compare", "/league/comparer/")),
               league_i18n=LEAGUE_UI_I18N[lang])
        _lol_by_role = build_lol_tier_list(lol_role_stats_by_champion, lol_champions, lang)
        # Structured data (schema.org ItemList) for the Top role's ranking --
        # the tab shown by default -- same rationale as the TFT tier list's
        # own item_list_schema above: a clean summary for rich results/AI
        # answer engines instead of five stacked HTML tables behind tabs.
        _lol_tier_list_schema = {
            "@context": "https://schema.org", "@type": "ItemList", "name": "League of Legends Tier List — Top",
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": r["name"],
                 "url": canonical_for(f"/league/glossaire/champions/{r['slug']}/", lang)}
                for i, r in enumerate(_lol_by_role.get("top", [])[:15])
            ],
        }
        _lol_elo_bracket_links = [
            {"label": LOL_ELO_BRACKET_LABEL[lang][b], "slug": LOL_ELO_BRACKET_SLUG[b]}
            for b in LOL_ELO_BRACKETS
        ]
        render("lol_tier_list.html", "/league/tier-list/", lang, active_nav="league", active_sub="lol-tier-list",
               ddragon_version=ddragon_version, by_role=_lol_by_role,
               role_icons=LOL_ROLE_ICON_SVG, item_list_schema=_lol_tier_list_schema,
               elo_bracket_links=_lol_elo_bracket_links, current_bracket=None,
               breadcrumb_schema=breadcrumb_schema([
                   (translate(lang, "breadcrumb_home"), canonical_for("/", lang)),
                   ("League of Legends", canonical_for("/league/", lang)),
                   (LOL_CRUMB_LABEL[lang]["tier"], canonical_for("/league/tier-list/", lang)),
               ]))
        for _bracket in LOL_ELO_BRACKETS:
            _bracket_raw = (lol_role_stats_by_bracket.get(_bracket) or {}).get("by_champion", {})
            _bracket_role_stats = {_canon_lol_id(k): v for k, v in _bracket_raw.items()}
            _bracket_by_role = build_lol_tier_list(_bracket_role_stats, lol_champions, lang)
            _bracket_slug = LOL_ELO_BRACKET_SLUG[_bracket]
            _bracket_label = LOL_ELO_BRACKET_LABEL[lang][_bracket]
            _bracket_url = canonical_for(f"/league/tier-list/{_bracket_slug}/", lang)
            render("lol_tier_list.html", f"/league/tier-list/{_bracket_slug}/", lang,
                   active_nav="league", active_sub="lol-tier-list",
                   ddragon_version=ddragon_version, by_role=_bracket_by_role,
                   role_icons=LOL_ROLE_ICON_SVG,
                   item_list_schema={
                       "@context": "https://schema.org", "@type": "ItemList",
                       "name": f"League of Legends Tier List — {_bracket_label} — Top",
                       "itemListElement": [
                           {"@type": "ListItem", "position": i + 1, "name": r["name"],
                            "url": canonical_for(f"/league/glossaire/champions/{r['slug']}/", lang)}
                           for i, r in enumerate(_bracket_by_role.get("top", [])[:15])
                       ],
                   },
                   elo_bracket_links=_lol_elo_bracket_links, current_bracket=_bracket_slug,
                   page_title_override=f"{translate(lang, 'lol_tier_list_title')} — {_bracket_label}",
                   page_desc_override=translate(lang, "lol_tier_list_bracket_desc", _bracket_label),
                   breadcrumb_schema=breadcrumb_schema([
                       (translate(lang, "breadcrumb_home"), canonical_for("/", lang)),
                       ("League of Legends", canonical_for("/league/", lang)),
                       (LOL_CRUMB_LABEL[lang]["tier"], canonical_for("/league/tier-list/", lang)),
                       (_bracket_label, _bracket_url),
                   ]))
        _lol_risers, _lol_fallers = build_lol_trend_rows(lang)
        render("lol_trends.html", "/league/tendances/", lang, active_nav="league", active_sub="lol-trends",
               ddragon_version=ddragon_version, role_icons=LOL_ROLE_ICON_SVG,
               has_data=bool(lol_prev_snap_date), prev_date=lol_prev_snap_date, latest_date=lol_latest_snap_date,
               risers=_lol_risers, fallers=_lol_fallers,
               breadcrumb_schema=breadcrumb_schema([
                   (translate(lang, "breadcrumb_home"), canonical_for("/", lang)),
                   ("League of Legends", canonical_for("/league/", lang)),
                   (LOL_CRUMB_LABEL[lang]["trends"], canonical_for("/league/tendances/", lang)),
               ]))
        _lol_promotions, _lol_demotions = build_lol_tier_changelog(lang)
        render("lol_tier_changelog.html", "/league/changements/", lang, active_nav="league", active_sub="lol-changelog",
               ddragon_version=ddragon_version, role_icons=LOL_ROLE_ICON_SVG,
               has_data=bool(lol_prev_snap_date), prev_date=lol_prev_snap_date, latest_date=lol_latest_snap_date,
               promotions=_lol_promotions, demotions=_lol_demotions,
               breadcrumb_schema=breadcrumb_schema([
                   (translate(lang, "breadcrumb_home"), canonical_for("/", lang)),
                   ("League of Legends", canonical_for("/league/", lang)),
                   (LOL_CRUMB_LABEL[lang]["changes"], canonical_for("/league/changements/", lang)),
               ]))
        render("lol_world_stat.html", "/league/leaderboard/world-stat/", lang, active_nav="league", active_sub="lol-leaderboard",
               breadcrumb_schema=lol_breadcrumbs(lang, ("leaderboard", "/league/leaderboard/"), ("worldstat", "/league/leaderboard/world-stat/")),
               elo_chart_svg=build_elo_chart_svg(lol_ws_snapshots, lol_ws_regions_present, lang),
               area_chart_payload=build_area_chart_payload(lol_ws_snapshots, lol_ws_regions_present),
               legend=lol_ws_legend, single_point=len(lol_ws_snapshots) == 1)
        # ---- World of Warcraft: Forever (/wow-forever/): sourced information pages, see wow_content.py ----
        wow_content.check()
        _wow_ui = wow_content.UI[lang]
        # Cross-spec DPS ranking (data/wow_dps_sim.py's own generic engine, real spell-glossary
        # formulas): computed once per language since spec/class names are localized, sits at the
        # top of the wow-forever homepage per user request (2026-09-25), not a "/simulateur/" subpage.
        _wow_ranking, _wow_ranking_tanks = build_wow_ranking60(wt_classes, lang) if wt_classes else ([], [])
        # DPS ranking from the WoWSims Forever engine (2026-11-26): same rows, WoWSims' DPS and margin, the guide as the row's page;
        # the former simulator's rows stay in _wow_ranking_sim60 for the tier list's "what changed" block
        _wow_ranking_sim60, _ws_rank = _wow_ranking, wow_tierlist_ws.load()
        if _ws_rank and _wow_ranking:
            _wow_ranking = wow_tierlist_ws.apply(_wow_ranking, _ws_rank)
        _pre_meta = wow_launch.load_meta()          # pre-raid simulator run (data/wow_prebis60.json), for the guides' "at launch" tile
        _pre_all = (lambda a, b: a + b)(*build_wow_ranking60(wt_classes, lang, "wow_prebis60.json")) if (wt_classes and _pre_meta) else []
        if wt_classes and not _wow_ranking:          # no simulator ranking file yet: the older level-30 engine
            _wow_ranking = wow_dps_sim.build_ranking(wt_classes, lang, iterations=200, fight_len=300.0)
        # Per-slot BIS gear (data/wow_items/bis_gear_by_slot.json) keyed by our own ROTATIONS spec
        # id -- build a (class_id, wt_spec_id) -> that key lookup so each spec's own guide page can
        # show exactly the gear its DPS ranking number assumes. Healer specs (not in ROTATIONS)
        # simply have no entry, so their guide page renders without a gear section.
        _bis_gear_data = json.loads((wow_spells.ROOT / "data" / "wow_items" / "bis_gear_by_slot.json").read_text(encoding="utf-8"))
        _bis_lookup = {}
        for _bspec_id, _bprofile in wow_dps_sim.ROTATIONS.items():
            _bclass_id = _bprofile.get("glossary", _bspec_id)
            _bwt_spec_id = wow_dps_sim.SPEC_ID_MAP.get(_bspec_id)
            if _bwt_spec_id:
                _bis_lookup[(_bclass_id, _bwt_spec_id)] = _bspec_id
        # Our own engine-driven BIS optimizer (2026-09-26, "point 4": use wow_dps_sim.py's own
        # engine against real dungeon loot instead of trusting foreverchanges.pro's external item
        # picks wholesale -- see wow_bis_optimizer.py's own docstring for the full methodology and
        # its two disclosed limitations: dungeon-loot-only candidate pool, level-1 base stats).
        # bis_gear_by_slot.json's picks are kept only as the per-slot fallback for Head/Neck/
        # Trinket, which have zero real dungeon-drop candidates at req<=20 in our own data.
        _bis_optimized = {}
        for _bspec_id in wow_dps_sim.ROTATIONS:
            _bis_optimized[_bspec_id] = wow_bis_optimizer.optimize_spec(
                _bspec_id, OP_RACE_BASE_STATS, OP_CLASS_BONUS_STATS,
                _bis_gear_data["specs"].get(_bspec_id, []), wow_guides.TXT[lang]["stat_names"])
        for _wslug, _wfr, _wen in wow_content.NAV:
            _wp = wow_content.PAGES[lang][_wslug]
            if wow_content.launched():      # the FAQ markup is built from this model: rewrite it here too, not only the HTML
                _wp = wow_content.launch_text(_wp, lang)
            if wt_classes and _wslug == "":            # the calculator exists: link it from the section's home
                import copy
                _wp = copy.deepcopy(_wp)
                _card = ("talents", "Calculateur de talents", "Répartissez vos 51 points dans les arbres de chaque classe et partagez votre build.") if lang == "fr" \
                    else ("talents", "Talent calculator", "Spend your 51 points in each class's trees and share your build.")
                for _sec in _wp["sections"]:
                    for _b in _sec["blocks"]:
                        if _b["type"] == "cards":
                            _b["items"] = list(_b["items"])
                            _b["items"].insert(3, _card)
            _wpath = "/wow-forever/" + (_wslug + "/" if _wslug else "")
            _wurl = canonical_for(_wpath, lang)
            _wcrumbs = [(_wow_ui["section"], canonical_for("/", lang))]
            if _wslug:
                _wcrumbs.append((_wfr if lang == "fr" else _wen, _wurl))
            _wfaq = None
            if _wp.get("faq"):
                _wfaq = {"@context": "https://schema.org", "@type": "FAQPage",
                         "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in _wp["faq"]]}
            _wow_kw = dict(active_nav="wow", active_sub="wow-" + (_wslug or "index"),
                   page=_wp, wow_slug=_wslug, wow_ui=_wow_ui, wow_launch=wow_content.LAUNCH_UTC, wt_classes=(wt_classes if _wslug in ("", "classes") else []), wow_races=(wow_races if _wslug == "classes" else []),
                   wow_ranking=(_wow_ranking if _wslug == "" else []), wow_ranking_tanks=(_wow_ranking_tanks if _wslug == "" else []),
                   wow_featured=(build_wow_featured(_news_data["items"], wt_classes, lang) if _wslug == "" else []),
                   wow_sources=[wow_content.SOURCES[k] for k in _wp["sources"]], wow_disclaimer=wow_content.DISCLAIMER[lang],
                   breadcrumb_schema=breadcrumb_schema(_wcrumbs),
                   article_schema=build_article_schema(_wp["h1"], _wurl, _wp["description"]),
                   faq_schema=_wfaq)
            if not _wslug:
                # The site home page IS the WoW: Forever hub (2026-10-03). The canonical is the root (SEO pass 2026-10-03):
                # the home URL carries the site's links and brand searches, so / and /en/ are the indexed copies and
                # /wow-forever/ (kept so no old link breaks) points its canonical at them. Brand-first title for "brokenmeta" searches.
                _home_page = dict(_wp,
                    title="BrokenMeta.gg : guides WoW: Forever, TFT et LoL" if lang == "fr" else "BrokenMeta.gg: WoW: Forever guides, TFT and LoL",
                    description=("Guides WoW: Forever par classe, calculateur de talents, butin des donjons et simulateur DPS, plus tier list TFT et guides LoL. Données réelles."
                                 if lang == "fr" else
                                 "WoW: Forever class guides, talent calculator, dungeon loot and DPS simulator, plus a TFT tier list and LoL guides. Real data."))
                assert len(_home_page["title"]) <= 60 and len(_home_page["description"]) <= 155
                # The home no longer shows the long "everything before launch" text nor its FAQ (2026-10-10, user): no FAQPage
                # markup either, structured data must match what the page displays. Its H1 is the ranking title (wow_page.html).
                _home_h1 = "Classement des spécialisations WoW: Forever" if lang == "fr" else "WoW: Forever specialization ranking"
                render("wow_page.html", "/", lang, **{**_wow_kw, "page": _home_page, "site_schema": True, "faq_schema": None,
                                                     "article_schema": build_article_schema(_home_h1, canonical_for("/", lang), _home_page["description"])})
                render("wow_page.html", _wpath, lang, **{**_wow_kw, "canonical": canonical_for("/", lang), "faq_schema": None,
                                                         "alt_canonical": canonical_for("/", "en" if lang == "fr" else "fr")})
            else:
                render("wow_page.html", _wpath, lang, **_wow_kw)
        # The former beta page is gone (2026-11-21, user): its URL stays as a redirect stub to the release page so no old link breaks.
        _rdir = DIST / ("en" if lang == "en" else "") / "wow-forever" / "beta"
        _rdir.mkdir(parents=True, exist_ok=True)
        _rto = canonical_for("/wow-forever/sortie/", lang)
        (_rdir / "index.html").write_text(
            '<!doctype html><html lang="%s"><head><meta charset="utf-8"><title>WoW: Forever</title><meta name="robots" content="noindex">'
            '<link rel="canonical" href="%s"><meta http-equiv="refresh" content="0; url=%s"></head>'
            '<body><a href="%s">WoW: Forever</a></body></html>' % (lang, _rto, _rto, _rto), encoding="utf-8")
        if wt_classes:
            _builds60 = json.loads((PROJECT / "data" / "wow_guides" / "builds60.json").read_text(encoding="utf-8"))["builds"]
            _wt = {**wow_talents.TXT[lang], "sources": wow_talents.TXT[lang]["sources"]}
            _rules_src = wow_content.SOURCES["icy_talents"]
            _tbase = [(_wow_ui["section"], canonical_for("/", lang)),
                      ("Calculateur de talents" if lang == "fr" else "Talent calculator", canonical_for("/wow-forever/talents/", lang))]
            assert len(_wt["hub_title"]) <= 60 and len(_wt["hub_desc"]) <= 155
            render("wow_talents_hub.html", "/wow-forever/talents/", lang, active_nav="wow", active_sub="wow-talents", wt=_wt, wt_fixture=wt_fixture,
                   wt_classes=wt_classes, rules_source=_rules_src, wow_disclaimer=wow_content.DISCLAIMER[lang],
                   article_schema=build_article_schema(_wt["hub_title"], canonical_for("/wow-forever/talents/", lang), _wt["hub_desc"]),
                   breadcrumb_schema=breadcrumb_schema(_tbase))
            for _c in wt_classes:
                _cname = _c["name"][lang]
                _specs = ", ".join(s["name"][lang] for s in _c["specs"][:-1]) + (" / " if lang == "en" else " et ") + _c["specs"][-1]["name"][lang]
                _title = _wt["class_title"].format(name=_cname)
                _desc = _wt["class_desc"].format(name=_cname, specs=_specs)
                if len(_desc) > 155:  # long spec names: fall back to the version without them
                    _desc = _wt["class_desc_short"].format(name=_cname)
                assert len(_title) <= 60 and len(_desc) <= 155, (_title, len(_title), len(_desc))
                _cpath = f"/wow-forever/talents/{_c['id']}/"
                _pl = wow_talents.payload(_c, lang)
                _json = json.dumps(_pl, ensure_ascii=False).replace("</", "<\\/")
                # "Start from a ranking build": the level-60 build of each spec (data/wow_guides/builds60.json, the guides' builds) as a share link
                # of the calculator itself (#b=<rev>.<ranks of tree 1>.<tree 2>.<tree 3>, same encoding as wow-talents.js).
                _presets = []
                for _ps in _c["specs"]:
                    _pb = (_builds60.get(_c["id"]) or {}).get(_ps["id"])
                    if not _pb:
                        continue
                    _pr = {t["id"]: t["points"] for t in _pb["talents"]}
                    _hash = "#b=" + _pl["rev"] + "".join("." + "".join(str(_pr.get(t["id"], 0)) for t in sorted(sp["talents"], key=lambda t: (t["row"], t["col"]))) for sp in _pl["specs"])
                    _prow = next((r for r in (_wow_ranking + _wow_ranking_tanks) if r["class_id"] == _c["id"] and r["guide_spec"] == _ps["id"]), None)
                    if _prow:
                        _is_tank = _prow["role"] == "tank"
                        _role = _wt["role_tank"] if _is_tank else _wt["role_dps"]
                        _sub = _wt["preset_rank"].format(v=_fmt_int(_prow["dps"]) + (" TPS" if _is_tank else " DPS"))
                    else:
                        _role, _sub = _wt["role_heal"], _wt["preset_guide"]
                    _presets.append({"label": _ps["name"][lang], "role": _role, "sub": _sub, "hash": _hash, "color": _c.get("color")})
                render("wow_talents_class.html", _cpath, lang, active_nav="wow", active_sub="wow-talents", wt=_wt, wt_fixture=wt_fixture,
                       wt_class=_c, wt_classes=wt_classes, wt_presets=_presets, wt_json=_json, wt_title=_title, wt_desc=_desc, wt_h1=_wt["class_h1"].format(name=_cname),
                       wt_intro=_wt["class_intro"].format(specs=_specs), wt_n_talents=sum(len(s["talents"]) for s in _c["specs"]),
                       rules_source=_rules_src, wow_disclaimer=wow_content.DISCLAIMER[lang],
                       article_schema=build_article_schema(_title, canonical_for(_cpath, lang), _desc),
                       breadcrumb_schema=breadcrumb_schema(_tbase + [(_cname, canonical_for(_cpath, lang))]))
        if wow_spell_classes:
            _gsx = wow_spells.TXT[lang]
            _gbase = [(_wow_ui["section"], canonical_for("/", lang)),
                      ("Glossaire des sorts" if lang == "fr" else "Spell glossary", canonical_for("/wow-forever/glossaire/", lang))]
            assert len(_gsx["hub_title"]) <= 60 and len(_gsx["hub_desc"]) <= 155
            render("wow_glossary_hub.html", "/wow-forever/glossaire/", lang, active_nav="wow", active_sub="wow-glossaire", tx=_gsx,
                   wt_classes=wt_classes, glossary_ids=[c for c in wow_spell_classes if c in wow_spell_all],
                   glossary_counts={c: len(d["abilities"]) for c, d in wow_spell_all.items()}, wow_disclaimer=wow_content.DISCLAIMER[lang],
                   breadcrumb_schema=breadcrumb_schema(_gbase))
            for _gc in wt_classes:
                _gcid = _gc["id"]
                if _gcid not in wow_spell_classes or _gcid not in wow_spell_all:
                    continue
                _gdata = wow_spell_classes[_gcid]          # the simulator's sourced glossary: only its talents table is shown
                _gall = wow_spell_all[_gcid]
                _gcname = _gc["name"][lang]
                _gtitle = _gsx["class_title"].format(name=_gcname)
                _gdesc = _gsx["class_desc"].format(name=_gcname)
                _gh1 = _gsx["class_h1"].format(name=_gcname)
                assert len(_gtitle) <= 60 and len(_gdesc) <= 155, (_gtitle, len(_gtitle), len(_gdesc))
                _gpath = f"/wow-forever/glossaire/{_gcid}/"
                _gurl = canonical_for(_gpath, lang)
                _gtree_names = {s["id"]: s["name"][lang] for s in _gc["specs"]}
                # One chip per spec tree; the other skill lines of the data (pet training, poisons, mounts, ...) are grouped under "Other".
                _spec_names = [(sp["name"]["en"], sp["name"][lang]) for sp in _gc["specs"]]
                _other = _gsx["other_line"]

                def _line_label(a, _spec_names=_spec_names, _other=_other):
                    en = a["line"]["en"]
                    for sen, slang in _spec_names:
                        if sen == en or sen in en or en in sen:
                            return slang
                    return _other
                _gspells = [dict(a, line_label=_line_label(a)) for a in _gall["abilities"]]
                _glines = [sl for _, sl in _spec_names if any(a["line_label"] == sl for a in _gspells)]
                if any(a["line_label"] == _other for a in _gspells):
                    _glines.append(_other)
                _gbuilds = re.findall(r"build (1\.\d+\.\d+\.\d+)", _gall.get("_source", ""))
                render("wow_glossary_class.html", _gpath, lang, active_nav="wow", active_sub="wow-glossaire", tx=_gsx,
                       g_title=_gtitle, g_desc=_gdesc, g_h1=_gh1, g_intro=_gsx["class_intro"].format(name=_gcname),
                       spells=_gspells, spell_lines=_glines, spell_class=_gc, n_engraved=sum(1 for a in _gspells if a.get("engraved")),
                       src_builds=_gbuilds,
                       talents=wow_spells.talents_view(_gdata.get("talents", {})),
                       tree_names=_gtree_names, wow_disclaimer=wow_content.DISCLAIMER[lang],
                       breadcrumb_schema=breadcrumb_schema(_gbase + [(_gcname, _gurl)]),
                       article_schema=build_article_schema(_gh1, _gurl, _gdesc))
        if _news_data["items"]:
            _nrows = []
            for i in _news_data["items"]:
                _own = wow_articles.page_for(i["url"])
                _nrows.append(dict(i, date_label=_news_date(i["date"], lang), tag_label=wow_news.TAGS[i["tag"]][0 if lang == "fr" else 1],
                                   source_label=("BrokenMeta.gg" if _own else wow_news.SOURCES[i["source"]]),
                                   own_href=(f"wow-forever/actualites/{_own['slug']}/" if _own else None),
                                   title=(_own[lang]["title"] if _own else i["title"])))
            _ndays = []
            for _r in _nrows:
                if not _ndays or _ndays[-1][0] != _r["date_label"]:
                    _ndays.append((_r["date_label"], []))
                _ndays[-1][1].append(_r)
            _ntags = [{"id": k, "label": v[0 if lang == "fr" else 1], "n": sum(1 for r in _nrows if r["tag"] == k)} for k, v in wow_news.TAGS.items()]
            _nw = NEWS_TX[lang]
            _npath = "/wow-forever/actualites/"
            _nurl = canonical_for(_npath, lang)
            assert len(_nw["title"]) <= 60 and len(_nw["desc"]) <= 155
            # Our own articles (wow_articles.py): drafts are rendered with noindex for proof-reading, listed nowhere.
            _arts = []
            for _a in sorted(wow_articles.ARTICLES, key=lambda a: a["date"], reverse=True):
                _apath = f"/wow-forever/actualites/{_a['slug']}/"
                _aurl = canonical_for(_apath, lang)
                _acls = next((c for c in wt_classes or [] if c["id"] == _a.get("class")), None)
                _atx = _a[lang]
                # every article that touches class balance links to the tier list (automatic: new articles need nothing in their own `links`)
                if (_a.get("kind") or _a.get("tag") == "tuning") and not any(p.endswith("tier-list/") for _l, p in _atx.get("links", [])):
                    _atx = dict(_atx, links=list(_atx.get("links", [])) + [("Tier list WoW Forever : meilleures classes" if lang == "fr" else "WoW Forever tier list: best classes", "wow-forever/tier-list/")])
                # an article about a class links that class's spec guides unless it already links one of them (automatic, like the tier list above)
                if _acls and not any(f"wow-forever/guides/{_acls['id']}/" in p for _l, p in _atx.get("links", [])):
                    _atx = dict(_atx, links=list(_atx.get("links", [])) + [((f"Guide {_acls['name'][lang]} {_sp['name'][lang]}" if lang == "fr" else f"{_sp['name'][lang]} {_acls['name'][lang]} guide"),
                                                                           f"wow-forever/guides/{_acls['id']}/{_sp['id']}/") for _sp in _acls["specs"]])
                _aimg = BASE_URL + class_banner(_a.get("class")) if class_banner(_a.get("class")) else (_a["image"] if _a["image"].startswith("http") else BASE_URL + _a["image"])
                _afaq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                    {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a_}} for q, a_ in _atx.get("faq", [])]} if _atx.get("faq") else None
                render("wow_article.html", _apath, lang, active_nav="wow", active_sub="wow-news", art=_atx, draft=bool(_a.get("draft")), faq_schema=_afaq,
                       bislab=(wow_article_bis.build(lang, _wow_ranking, zone_fr, zone_path) if _a.get("bislab") else None),
                       noindex=not wow_articles.indexable(_a), fmt=_a.get("format", "article"),
                       format_label=wow_articles.FORMAT_LABEL[_a.get("format", "article")][0 if lang == "fr" else 1],
                       date=_a["date"], updated=_a["updated"], date_label=_news_date(_a["date"], lang), updated_label=_news_date(_a["updated"], lang),
                       tag=_a["tag"], tag_label=wow_news.TAGS[_a["tag"]][0 if lang == "fr" else 1], image=_a["image"], kind=_a["kind"],
                       banner=class_banner(_a.get("class")), wow_disclaimer=wow_content.DISCLAIMER[lang],
                       color=(_acls or {}).get("color"), sources=_a["sources"],
                       breadcrumb_schema=breadcrumb_schema([(_wow_ui["section"], canonical_for("/", lang)), (_nw["h1"], _nurl), (_atx["h1"], _aurl)]),
                       article_schema={"@context": "https://schema.org", "@type": "NewsArticle", "headline": _atx["title"], "description": _atx["description"],
                                       "datePublished": _a["date"], "dateModified": _a["updated"], "inLanguage": lang, "image": [_aimg],
                                       "mainEntityOfPage": {"@type": "WebPage", "@id": _aurl},
                                       "keywords": _atx.get("keywords", ""), "author": {"@type": "Organization", "name": "BrokenMeta.gg", "url": BASE_URL},
                                       "publisher": {"@type": "Organization", "name": "BrokenMeta.gg", "logo": {"@type": "ImageObject", "url": BASE_URL + "assets/img/icon-512.png"}}})
                if _a in wow_articles.published():
                    _arts.append({"title": _atx["title"], "description": _atx["description"], "href": f"wow-forever/actualites/{_a['slug']}/",
                                  "date_label": _news_date(_a["date"], lang), "image": _a["image"], "color": (_acls or {}).get("color"),
                                  "tag": _a["tag"], "tag_label": wow_news.TAGS[_a["tag"]][0 if lang == "fr" else 1], "kind": _a["kind"],
                                  "format_label": wow_articles.FORMAT_LABEL[_a.get("format", "article")][0 if lang == "fr" else 1],
                                  "banner": tile_banner(_a.get("class"))})
            render("wow_news.html", _npath, lang, active_nav="wow", active_sub="wow-news", nw=_nw, items=_nrows, days=_ndays, tags=_ntags, articles=_arts,
                   wow_disclaimer=wow_content.DISCLAIMER[lang],
                   breadcrumb_schema=breadcrumb_schema([(_wow_ui["section"], canonical_for("/", lang)), (_nw["h1"], _nurl)]),
                   news_schema={"@context": "https://schema.org", "@type": "CollectionPage", "name": _nw["h1"], "url": _nurl, "inLanguage": lang,
                                "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": n + 1, "url": r["url"], "name": r["title"]} for n, r in enumerate(_nrows[:20])]}})
        _ws_pages = set()
        for _rlist in (_wow_ranking, _wow_ranking_tanks):
            for _ri, _rr in enumerate(_rlist):
                if _rr.get("ws"):
                    if _render_rank_ws(render, canonical_for, lang, _wow_ui, _rr, _rlist, _ri):
                        _ws_pages.add(_rr["slug"])
                elif _rr.get("detail"):
                    _render_rank_spec(render, canonical_for, lang, _wow_ui, _rr, _rlist, _ri, wt_classes)
        if _ws_rank:      # former simulator's DPS pages with no WoWSims page (feral cat): their URLs redirect to the tier list
            _tl_url = canonical_for("/wow-forever/tier-list/", lang)
            for _rr in [x for x in _wow_ranking_sim60 if x["slug"] not in _ws_pages]:
                _rdir = DIST / ("en" if lang == "en" else "") / "wow-forever" / "classement" / _rr["slug"]
                _rdir.mkdir(parents=True, exist_ok=True)
                (_rdir / "index.html").write_text(
                    '<!doctype html><html lang="%s"><head><meta charset="utf-8"><title>WoW: Forever</title><meta name="robots" content="noindex">'
                    '<link rel="canonical" href="%s"><meta http-equiv="refresh" content="0; url=%s"></head><body><a href="%s">WoW: Forever</a></body></html>'
                    % (lang, _tl_url, _tl_url, _tl_url), encoding="utf-8")
        if wt_classes and (wow_guide_list or wow_profs):
            _gx = wow_guides.TXT[lang]
            _gbase = [(_wow_ui["section"], canonical_for("/", lang))]
            _pl_cache, _rp_cache = {}, {}          # per class: calculator payload (share links) and race tables, for the guides' "En bref" block
            for _g in wow_guide_list:
                _cls, _roles = _g["cls"], _g["roles"]
                _cn = _cls["name"][lang]
                # No intermediate hub / class overview pages any more (2026-10-02, user request): the
                # spec banner under the menu links straight to each spec guide; the old URLs redirect
                # (.htaccess, see below). Spec pages' breadcrumb goes home > section > class - spec.
                _ccrumb = _gbase
                for _s in _cls["specs"]:
                    _spath = f"/wow-forever/guides/{_cls['id']}/{_s['id']}/"
                    _role = _roles[_s["id"]]
                    _sn = _s["name"][lang]
                    _st = _gx["spec_title"].format(cls=_cn, spec=_sn)
                    _sd = _gx["spec_desc"].format(cls=_cn, spec=_sn, role=_role["role"][lang])
                    if len(_sd) > 155:          # long class/spec/role names: fall back to the shorter wording
                        _sd = _gx["spec_desc_short"].format(cls=_cn, spec=_sn, role=_role["role"][lang])
                    assert len(_st) <= 60 and len(_sd) <= 155, (_st, len(_st), len(_sd))
                    _sh1 = _gx["spec_h1"].format(cls=_cn, spec=_sn)
                    _si = _gx["spec_intro"].format(cls=_cn, spec=_sn, role=_role["role"][lang], build=_cls["meta"]["build"])
                    _bspec_id = _bis_lookup.get((_cls["id"], _s["id"]))
                    _rotation_steps = None
                    if _bspec_id:
                        _rprofile = wow_dps_sim.ROTATIONS.get(_bspec_id, {})
                        _rglossary = wow_spells.load_class(_rprofile.get("glossary", _bspec_id))
                        _rabilities = {a["id"]: a for a in (_rglossary or {}).get("abilities", [])}
                        _rotation_steps = []
                        for _rstep in _rprofile.get("rotation", []):
                            _ra = _rabilities.get(_rstep["ability"])
                            if not _ra:
                                continue
                            _rotation_steps.append({
                                "name": _ra["name"][lang], "wowhead_spell_id": _ra.get("wowhead_spell_id"),
                                "kind": _rstep["kind"],
                            })
                    # Hero chip "N°3 du classement · 667 DPS": first ranking entry of this spec (DPS list, else tank list).
                    _rank_info = None
                    for _rlist2, _runit in ((_wow_ranking, "DPS"), (_wow_ranking_tanks, "TPS")):
                        for _rpos, _rr2 in enumerate(_rlist2):
                            if _rank_info is None and _rr2["class_id"] == _cls["id"] and _rr2["guide_spec"] == _s["id"]:
                                _rank_info = {"pos": _rpos + 1, "val": _rr2["tps"] if _runit == "TPS" else _rr2["dps"], "unit": _runit}
                    _own_rows = [_rr for _rr in (_wow_ranking + _wow_ranking_tanks) if _rr["class_id"] == _cls["id"] and _rr["guide_spec"] == _s["id"]]
                    _own_pre = [_rr for _rr in _pre_all if _rr["class_id"] == _cls["id"] and _rr["guide_spec"] == _s["id"]]
                    _lvl60 = _guide_level60(lang, _cls["id"], _s["id"], _own_rows, _cls)
                    # the spec has a "best dungeon items" entry in the dungeons hub finder (tanks do not): same keys as the hub's spec list
                    _dg_keys = {f"wow-forever/guides/{wow_dps_sim.ROTATIONS[_x].get('glossary', _x)}/{wow_dps_sim.SPEC_ID_MAP[_x]}/" for _x in wow_dps_sim.ROTATIONS
                                if _x not in ("warrior_protection", "paladin_protection", "druid_feral_tank") and wow_dps_sim.SPEC_ID_MAP.get(_x)}
                    _dg_spec_key = _spath.strip("/") + "/" if _spath.strip("/") + "/" in _dg_keys else None
                    _launch = None
                    if _pre_meta and _g["content"].get(_s["id"]) and (_own_pre or _lvl60.get("rot")):
                        _launch = wow_launch.build(lang, _cls, _own_rows, _own_pre, _lvl60, _guide_level60(lang, _cls["id"], _s["id"], _own_pre, _cls) if _own_pre else {}, (_builds60.get(_cls["id"]) or {}).get(_s["id"]), _pre_meta)
                        _launch["date_txt"] = _news_date(_pre_meta["generated"], lang)
                        _st = wow_launch.title(lang, _cn, _sn, _launch["patch"])
                        assert len(_st) <= 60, _st
                    # Title and description of the snippet (2026-10-25, wow_guide_seo.py): the words players type, the rank and the simulated DPS / TPS of the guide's chip, patch and date
                    _rk_file = PROJECT / "data" / "wow_ranking60.json"
                    _rk_data = json.loads(_rk_file.read_text(encoding="utf-8")) if _rk_file.exists() else {}
                    _rk_generated = _rk_data.get("generated")
                    _quick = None
                    # simulator preset (?spec=) and the latest articles about the class, for the guide's links
                    _sim_page_id = next((r["spec_id"] for r in (_wow_ranking + _wow_ranking_tanks) if r["class_id"] == _cls["id"] and r["guide_spec"] == _s["id"]), None)
                    _class_news = [{"title": a[lang]["title"], "path": f"wow-forever/actualites/{a['slug']}/", "date": _news_date(a["date"], lang)}
                                   for a in sorted(wow_articles.ARTICLES, key=lambda a: a["date"], reverse=True) if a.get("class") == _cls["id"] and wow_articles.indexable(a)][:3]
                    if _pre_meta and _rk_generated:
                        _st = wow_guide_seo.title(lang, _cn, _sn)
                        _sd = wow_guide_seo.description(lang, _cn, _sn, _rank_info, wow_launch.patch_of(_pre_meta["build"]), _rk_generated)
                        # "En bref" block and FAQPage data: the questions players type, answered with the guide's own figures (wow_guide_seo.quick_answers)
                        _qlist = _wow_ranking_tanks if (_rank_info and _rank_info["unit"] == "TPS") else _wow_ranking
                        _q0 = _qlist[0] if (_rank_info and _qlist) else None
                        _leader = {"name": (f"{_q0['class_name']} {_q0['spec_name']}" if lang == "fr" else f"{_q0['spec_name']} {_q0['class_name']}"),
                                   "val": _q0["tps"] if _rank_info["unit"] == "TPS" else _q0["dps"]} if _q0 else None
                        _tal_href = None
                        _pbuild = (_builds60.get(_cls["id"]) or {}).get(_s["id"])
                        if _pbuild:       # the calculator opened on this guide's build (same share-link encoding as /wow-forever/talents/<class>/ presets)
                            _plc = _pl_cache.setdefault(_cls["id"], wow_talents.payload(_cls, lang))
                            _ppts = {t["id"]: t["points"] for t in _pbuild["talents"]}
                            _tal_href = f"wow-forever/talents/{_cls['id']}/#b=" + _plc["rev"] + "".join("." + "".join(str(_ppts.get(t["id"], 0)) for t in sorted(sp["talents"], key=lambda t: (t["row"], t["col"]))) for sp in _plc["specs"])
                        _race_best = []
                        if wow_racepick.available() and _rank_info:
                            _rpd = _rp_cache.setdefault(_cls["id"], wow_racepick.build(lang, _cls, _wow_ranking + _wow_ranking_tanks))
                            _sim_sid = next((r["spec_id"] for r in (_wow_ranking + _wow_ranking_tanks) if r["class_id"] == _cls["id"] and r["guide_spec"] == _s["id"]), None)
                            _race_best = next((x["best"] for x in _rpd["specs"] if x["id"] == _sim_sid), [])
                        _stat_names = [x[lang] for x in ((_g["content"].get(_s["id"]) or {}).get("stats") or {}).get("order", [])]
                        _quick = wow_guide_seo.quick_answers(
                            lang, _cn, _sn, _rank_info, _leader, len(_qlist), _rk_data.get("fightLen", 180), _launch, _stat_names, _race_best,
                            {"talents": _tal_href, "gear": "#gs-gear" if _g["content"].get(_s["id"]) else None, "rot": "#gs-rotation" if _lvl60.get("rot") else None,
                             "race": f"wow-forever/races/{_cls['id']}/" if _race_best else None,
                             "dung": (f"wow-forever/dungeons/?spec={_dg_spec_key}#dfd" if _dg_spec_key else "wow-forever/dungeons/")})
                        _quick = _quick + wow_guide_seo.extra(lang, _cls["id"], _s["id"])          # questions seen in Search Console (librams...)
                    # the spec's simulated build (WoWSims, 2026-11-28): the guide shows the spec page's build and links to it; its old "at launch" block (sim60) is hidden
                    _wsr = next((r for r in _own_rows if r.get("ws")), None)
                    _wsb = wow_rank_ws.guide_block(lang, _wsr, _wow_ranking, zone_path, _prof_info, zone_fr) if _wsr else None
                    _bis = wow_rank_ws.bis_view(lang, _wsr["spec_id"], _wsb["gear"], zone_fr, zone_path) if _wsb else None      # BiS ranking per slot (bis_slots.py, 2026-12-11)
                    _plan = wow_bis_plan.view(lang, _wsr["spec_id"], zone_fr, zone_path, _prof_info, _wsb["gear"]) if _wsb else None      # transition set, final BiS set, road (bis_sets.py, 2026-12-13)
                    if _wsb and _quick:
                        _quick = wow_rank_ws.guide_quick(lang, _quick, _wsb, _wsr, _leader, len(_qlist), _rk_data.get("fightLen", 180), _cn, _sn)
                        wow_bis_plan.faq(lang, _quick, _plan, _cn, _sn)
                    _tkf = PROJECT / "data" / "wow_tanks_wowsims.json"          # tanks: WoWSims' threat next to ours in the "is it a good spec" answer (run_tanks.py)
                    _tkr = [x for x in (json.loads(_tkf.read_text(encoding="utf-8"))["rows"] if _tkf.exists() else []) if any(r["spec_id"] == x["spec"] and r["role"] == "tank" for r in _own_rows)]
                    if _tkr and _quick:
                        _tkn = ", ".join(f"{x['tps']:,.0f}".replace(",", " " if lang == "fr" else ",") + f" TPS ({(x['preset'] or '').replace('Pre-BiS - ', '')})" for x in _tkr)
                        _quick[0]["a"] += (f" Avec le moteur WoWSims et ses préréglages Pre-BiS : {_tkn} (autre équipement, chiffres non comparables directement)." if lang == "fr"
                                           else f" With the WoWSims engine and its Pre-BiS presets: {_tkn} (other gear, not directly comparable).")
                    # "Which race?" box (2026-12-12): every race simulated on the guide's build; its answer also feeds the FAQ
                    _rbox = wow_racebox.guide_box(lang, _cls, _s, wow_racepick.race_table(lang, _cls), _news_date(wow_racebox.load()["generated"], lang)) if wow_racebox.available() else None
                    if _rbox and _rbox["qa"] and _quick:
                        _rq = wow_guide_seo.QA[lang]["q_race"].format(cls=_cn, spec=_sn)
                        _ri = next((i for i, x in enumerate(_quick) if x["q"] == _rq), None)
                        _ra2 = {"q": _rq, "a": _rbox["qa"], "link": {"href": "#gs-races", "label": "Le détail par race" if lang == "fr" else "Race by race"}}
                        _quick = [x for i, x in enumerate(_quick) if i != _ri]
                        _quick.insert(_ri if _ri is not None else 4, _ra2)
                    _duo_tank = next((_tank_duo(lang, r) for r in _own_rows if r["role"] == "tank" and r.get("aoe")), None)       # 1 enemy against 5 (sim60 ranking.mjs, 2026-11-28)
                    render("wow_guide_spec.html", _spath, lang, active_nav="wow", active_sub="wow-guides", tx=_gx, wow_ui=_wow_ui, cls=_cls, spec=_s, launch=_launch, lx=wow_launch.TX[lang], dg_spec_key=_dg_spec_key, sim_id=_sim_page_id, class_news=_class_news, duo_tank=_duo_tank,
                           rbox=_rbox, bis=_bis, plan=_plan, quick=_quick, quick_h2=(wow_guide_seo.QA[lang]["h2"].format(cls=_cn, spec=_sn) if _quick else None), wsb=_wsb, wstx=wow_rank_ws.TX[lang], wsr=_wsr,
                           faq_schema=({"@context": "https://schema.org", "@type": "FAQPage",
                                        "mainEntity": [{"@type": "Question", "name": x["q"], "acceptedAnswer": {"@type": "Answer", "text": x["a"]}} for x in _quick]} if _quick else None),
                           rank_info=_rank_info, rotation_steps=_rotation_steps,
                           dial_values=[round(r["tps"] if _rank_info["unit"] == "TPS" else r["dps"], 1) for r in (_wow_ranking_tanks if _rank_info["unit"] == "TPS" else _wow_ranking)] if _rank_info else None,
                           role=_role, roles=_roles, facts=wow_guides.spec_facts(_s),
                           banner=class_banner(_cls["id"]), lvl60=_lvl60,
                           rot_tx=wow_guide_rotation.TX[lang], g60=wow_guide_rotation.G60[lang],
                           rank_links=[{"path": _rr["page_path"], "label": _rr["class_name"] + " " + _rr["spec_name"]} for _rr in (_wow_ranking + _wow_ranking_tanks)
                                       if _rr["class_id"] == _cls["id"] and _rr["guide_spec"] == _s["id"] and _rr.get("detail")],
                           content=_g["content"].get(_s["id"]), tpl=(wow_guides.template_tree(_cls, _s, _g["content"][_s["id"]]["build"]) if _g["content"].get(_s["id"]) else None), g_title=_st, g_desc=_sd, g_h1=_sh1, g_intro=_si,
                           bis_gear=(_bis_optimized.get(_bspec_id, (None, None, None))[0] if _bspec_id else None),
                           bis_stats=(_bis_optimized.get(_bspec_id, (None, None, None))[1] if _bspec_id else None),
                           bis_dps=(_bis_optimized.get(_bspec_id, (None, None, None))[2] if _bspec_id else None),
                           bis_credit_url=_bis_gear_data["credit_url_by_class"].get(_cls["id"]),
                           breadcrumb_schema=breadcrumb_schema(_ccrumb + [(f"{_cn} · {_sn}", canonical_for(_spath, lang))]),
                           article_schema=build_article_schema(_sh1, canonical_for(_spath, lang), _sd, date_modified=_rk_generated))
            if wow_dungeons:
                _dcrumb = _gbase + [("Donjons" if lang == "fr" else "Dungeons", canonical_for("/wow-forever/dungeons/", lang))]
                _hub_rows = []
                # dungeons in the order of their first level (ties by name): each page links the previous and the next one
                def _dg_lv(_x):
                    return _x["levels"] or EXTRA_LEVELS.get(_x["id"], "")
                _dg_order = sorted(wow_dungeons["dungeons"], key=lambda _x: (int(str(_dg_lv(_x)).split("-")[0]) if _dg_lv(_x) else 60, _x["name"]["en"]))
                for _d in wow_dungeons["dungeons"]:
                    _dpath = f"/wow-forever/dungeons/{_d['id']}/"
                    _oi = next(i for i, _x in enumerate(_dg_order) if _x["id"] == _d["id"])
                    _dg_nb = {k: ({"name": _dg_order[_j]["name"][lang], "range": _dg_lv(_dg_order[_j]), "path": f"wow-forever/dungeons/{_dg_order[_j]['id']}/"} if 0 <= _j < len(_dg_order) else None)
                              for k, _j in (("prev", _oi - 1), ("next", _oi + 1))}
                    _dn = _d["name"][lang]
                    _dlv = _d["levels"] or EXTRA_LEVELS.get(_d["id"], "")      # Hall of Thanes / Ruins of Lordaeron: levels announced by Blizzard
                    # Search Console (2026-09-26): these pages sit around position 8-9 for
                    # "<dungeon> loot table wow forever" with ~0.3% CTR, so the snippet names
                    # the query words, the item count, the usual abbreviation and top bosses.
                    # Each key is a list of variants, longest first; the first that fits wins.
                    _bcount = Counter(b for it in _d["items"] for b in (it.get("src") or []) if it.get("kind") == "drop")
                    _abbr = DUNGEON_ABBR.get(_d["id"])
                    _dfmt = dict(name=_dn, n=len(_d["items"]), abbr=f" ({_abbr})" if _abbr else "",
                                 bosses=", ".join(b for b, _ in _bcount.most_common(3)))
                    _dt = next(v.format(**_dfmt) for v in _gx["dg_title"] if len(v.format(**_dfmt)) <= 60 or v is _gx["dg_title"][-1])
                    # Sunken Temple / Dire Maul only have quest rewards in the data: no "boss by boss" claim for them
                    _dvariants = _gx["dg_desc"] if any(it.get("kind") == "drop" for it in _d["items"]) else [dgx.TX[lang]["desc_nodrop"]]
                    _dd_ = next(v.format(**_dfmt) for v in _dvariants if len(v.format(**_dfmt)) <= 155 or v is _dvariants[-1])
                    assert len(_dt) <= 60 and len(_dd_) <= 155, (_dt, len(_dt), len(_dd_))
                    _dh1 = _gx["dg_h1"].format(name=_dn)
                    _di = _gx["dg_intro"].format(name=_dn, levels=_dlv) if _dlv else _gx["dg_intro_nolvl"].format(name=_dn)
                    _dorder = {sl: i for i, sl in enumerate(wow_dungeons["slot_order"])}
                    _ditems = sorted(_d["items"], key=lambda i: (_dorder.get(i["slot"], 99), i["name"]))
                    # Search Console (2026-10-04): position ~9 for "<dungeon> loot (table) wow forever", behind
                    # Wowhead / Icy Veins / Mobalytics guides ("Bosses, Loot & Quests", dated a few days ago).
                    # The page is now a full guide: where it is, the bosses in the game's order with their loot,
                    # the quests with their giver, the best drop for each simulated spec (wow_bis_optimizer
                    # .dungeon_picks: nobody else shows that) and a visible "updated" date. Everything comes from
                    # data/wow_dungeons (dungeons.json + art.json, the game client's own boss order and quests).
                    _art = _dungeon_art.get(_d["id"], {})
                    _boss_order = [b["name"] for b in _art.get("bosses", [])]
                    _boss_names = {b["en"] for b in _boss_order}
                    _drops: dict[str, list] = {}
                    _quests_items: dict[str, list] = {}
                    for it in _ditems:
                        for src in it.get("src") or []:
                            (_drops if it.get("kind") == "drop" else _quests_items).setdefault(src, []).append(it)
                    _bosses = [{"name": b.get(lang) or b["en"], "en": b["en"], "items": _drops.get(b["en"], []), "rare": bool(_rb.get("extra"))}
                               for _rb in _art.get("bosses", []) for b in [_rb["name"]]]
                    _bosses, _has_wings = dgx.group_by_wing(_d["id"], _bosses, lang)
                    _others = sorted(((n, its) for n, its in _drops.items() if n not in _boss_names), key=lambda kv: (-len(kv[1]), kv[0]))
                    _qart = _art.get("quests", {})
                    _quests = []
                    for qn, its in sorted(_quests_items.items(), key=lambda kv: kv[0]):
                        qa = _qart.get(qn, {})
                        g = qa.get("giver") or {}
                        _quests.append({"name": (qa.get("name") or {}).get(lang) or qn, "id": qa.get("id"), "items": its,
                                        "giver": (g.get("name") or {}).get(lang), "giver_zone": (g.get("zone") or {}).get(lang),
                                        "x": g.get("x"), "y": g.get("y")})
                    _minlvl = int(str(_dlv).split("-")[0]) if _dlv else 60
                    _maxlvl = int(str(_dlv).split("-")[-1]) if _dlv else 60
                    _picks = []
                    for _sid in wow_dps_sim.ROTATIONS:
                        if _sid in ("warrior_protection", "paladin_protection", "druid_feral_tank"):
                            continue          # the engine only simulates a tank's damage: no gear advice for tanks from it
                        _cls_id = wow_dps_sim.ROTATIONS[_sid].get("glossary", _sid)
                        _cls = next((c for c in wt_classes if c["id"] == _cls_id), None)
                        _wsid = wow_dps_sim.SPEC_ID_MAP.get(_sid)
                        if not _cls or not _wsid:
                            continue
                        _top = wow_bis_optimizer.dungeon_picks(_sid, _ditems, _minlvl, OP_RACE_BASE_STATS, OP_CLASS_BONUS_STATS)
                        if not _top:
                            continue
                        # plate (warrior, paladin) and mail (hunter, shaman) from level 40: a dungeon that straddles level 40 also shows the picks from level 40
                        _top40 = []
                        if _cls_id in dgx.HEAVY_ARMOR_CLASSES and _minlvl < 40 <= _maxlvl:
                            _top40 = [it for it, _ in wow_bis_optimizer.dungeon_picks(_sid, _ditems, 40, OP_RACE_BASE_STATS, OP_CLASS_BONUS_STATS)]
                            if [i["id"] for i in _top40] == [it["id"] for it, _ in _top]:
                                _top40 = []
                        _sname = next((x["name"][lang] for x in _cls.get("specs", []) if x["id"] == _wsid), _wsid)
                        _picks.append({"class_name": _cls["name"][lang], "class_color": _cls.get("color"), "spec_name": _sname,
                                       "icon": f"assets/img/spec/{_cls_id}-{_wsid}.png", "guide": f"wow-forever/guides/{_cls_id}/{_wsid}/",
                                       "items": [it for it, _ in _top], "items40": _top40})
                    # Best-loot picks grouped by class (consecutive specs of a class), one card per class on the page.
                    _picks_by_class = []
                    for _pk in _picks:
                        if not _picks_by_class or _picks_by_class[-1]["class_name"] != _pk["class_name"]:
                            _picks_by_class.append({"class_name": _pk["class_name"], "class_color": _pk["class_color"], "specs": []})
                        _picks_by_class[-1]["specs"].append(_pk)
                    _loc = DUNGEON_LOCATION.get(_d["id"])
                    _reqs = [it["req"] for it in _ditems if it.get("req")]
                    _updated = max(wow_dungeons.get("generated", "")[:10], WOW_DUNGEON_CONTENT_DATE, DUNGEON_ADDED.get(_d["id"], ""))
                    _ndrop = sum(1 for it in _ditems if it.get("kind") == "drop")
                    _nquest = len(_ditems) - _ndrop
                    _last = next((b for b in reversed(_bosses) if b["items"]), None)
                    _thin = _ndrop < dgx.THIN_DROPS
                    _dgtx = dgx.TX[lang]
                    _faq = []
                    if lang == "fr":
                        if _loc:
                            _faq.append((f"Où se trouve {_dn} dans WoW: Forever ?", f"Entrée de {_dn} : {_loc['fr']} ({DUNGEON_LOC_LABEL[DUNGEON_LOC_FOREVER[_d['id']]]['fr'] if _d['id'] in DUNGEON_LOC_FOREVER else 'emplacement de WoW Classic'})." + DUNGEON_SIDE_TX["fr"].get(DUNGEON_SIDE.get(_d["id"]), "")))
                        _faq.append((f"Quel butin trouve-t-on dans {_dn} sur WoW: Forever ?",
                                     f"{len(_ditems)} objets équipables : {_ndrop} lâchés par les boss et créatures, et {_nquest} récompenses de quête."
                                     + (f" {_last['name']} lâche " + ", ".join(i["name"] for i in _last["items"][:5]) + "." if _last else "")))
                        if _bosses:
                            _faq.append((f"Combien de boss y a-t-il dans {_dn} ?", f"{sum(1 for b in _bosses if not b.get('rare'))} rencontres, dans cet ordre : " + ", ".join(b["name"] for b in _bosses if not b.get("rare")) + "."
                                     + (" Boss rares possibles : " + ", ".join(b["name"] for b in _bosses if b.get("rare")) + "." if any(b.get("rare") for b in _bosses) else "")))
                        if _dlv:
                            _faq.append((f"À quel niveau faire {_dn} sur WoW: Forever ?", f"{_dn} est prévu pour les niveaux {_dlv} (fourchette de la base de données Wowhead Forever)."))
                            if _reqs and not _thin and _maxlvl < 60:      # not for the thin dungeons (a handful of items says nothing) nor the level-60 ones
                                _faq.append((f"À quel niveau est-il trop tard pour faire {_dn} ?",
                                             f"{_dn} est prévu pour les niveaux {_dlv} et son butin demande les niveaux {min(_reqs)} à {max(_reqs)} (d'après nos {len(_ditems)} objets). Au-delà du niveau {_maxlvl}, vous dépassez la fourchette du donjon : la page « Donjons par niveau » classe tous les donjons selon votre niveau."))
                        if _abbr:
                            _faq.append((f"Que veut dire {_abbr} dans WoW: Forever ?", f"{_abbr} est le nom court de {_dn}, celui qu'on tape pour chercher un groupe ou un guide."))
                    else:
                        if _loc:
                            _faq.append((f"Where is {_dn} in WoW: Forever?", f"The {_dn} entrance is in {_loc['en']} ({DUNGEON_LOC_LABEL[DUNGEON_LOC_FOREVER[_d['id']]]['en'] if _d['id'] in DUNGEON_LOC_FOREVER else 'WoW Classic location'})." + DUNGEON_SIDE_TX["en"].get(DUNGEON_SIDE.get(_d["id"]), "")))
                        _faq.append((f"What loot drops in {_dn} in WoW: Forever?",
                                     f"{len(_ditems)} equippable items: {_ndrop} dropped by bosses and creatures, and {_nquest} quest rewards."
                                     + (f" {_last['name']} drops " + ", ".join(i["name"] for i in _last["items"][:5]) + "." if _last else "")))
                        if _bosses:
                            _faq.append((f"How many bosses are in {_dn}?", f"{sum(1 for b in _bosses if not b.get('rare'))} encounters, in this order: " + ", ".join(b["name"] for b in _bosses if not b.get("rare")) + "."
                                     + (" Possible rare bosses: " + ", ".join(b["name"] for b in _bosses if b.get("rare")) + "." if any(b.get("rare") for b in _bosses) else "")))
                        if _dlv:
                            _faq.append((f"What level is {_dn} in WoW: Forever?", f"{_dn} is meant for levels {_dlv} (range from the Wowhead Forever database)."))
                            if _reqs and not _thin and _maxlvl < 60:
                                _faq.append((f"What level is too high for {_dn}?",
                                             f"{_dn} is meant for levels {_dlv} and its loot requires levels {min(_reqs)} to {max(_reqs)} (from our {len(_ditems)} items). Past level {_maxlvl} you are above the dungeon's range: the \"Dungeons by level\" page ranks every dungeon for your level."))
                        if _abbr:
                            _faq.append((f"What does {_abbr} stand for in WoW: Forever?", f"{_abbr} is the short name of {_dn}, the one players type to look for a group or a guide."))
                    if _thin:
                        _faq.append((_dgtx["thin_faq_q"].format(name=_dn), _dgtx["thin_faq_a"].format(n=_ndrop)))
                    _durl = canonical_for(_dpath, lang)
                    _hub_rows.append({"id": _d["id"], "name": _dn, "lo": _minlvl, "hi": _maxlvl, "range": _dlv, "loc": (_loc or {}).get(lang), "path": f"wow-forever/dungeons/{_d['id']}/",
                                      "n": len(_ditems), "thin": _thin,
                                      "best": {pk["guide"]: {"id": pk["items"][0]["id"], "name": pk["items"][0]["name"], "slot": wow_dungeons["slots"].get(str(pk["items"][0]["slot"]), {}).get(lang, ""), "q": pk["items"][0].get("q")} for pk in _picks if pk["items"]},
                                      "specs": [(pk["guide"], f"{pk['class_name']} {pk['spec_name']}" if lang == "fr" else f"{pk['spec_name']} {pk['class_name']}") for pk in _picks]})
                    render("wow_dungeon.html", _dpath, lang, active_nav="wow", active_sub="wow-dungeons", tx=_gx, dd=wow_dungeons,
                           items=_ditems, g_title=_dt, g_desc=_dd_, g_h1=_dh1, g_intro=_di,
                           dname=_dn, dlevels=_dlv, dloc=_loc, dloc_forever=DUNGEON_LOC_LABEL.get(DUNGEON_LOC_FOREVER.get(_d["id"])), dabbr=_abbr, dg_prev=_dg_nb["prev"], dg_next=_dg_nb["next"], thin_note=(_dgtx["thin"].format(name=_dn) if _thin else None), has_wings=_has_wings, dgx=_dgtx, bosses=_bosses, others=_others, quests=_quests, picks=_picks, picks_by_class=_picks_by_class,
                           updated=_updated, dg_faq=_faq,
                           faq_schema={"@context": "https://schema.org", "@type": "FAQPage",
                                       "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a_}} for q, a_ in _faq]},
                           breadcrumb_schema=breadcrumb_schema(_dcrumb + [(_dn, _durl)]),
                           article_schema={**build_article_schema(_dh1, _durl, _dd_), "dateModified": _updated, "inLanguage": lang})
                # Hub "Dungeons by level" (2026-10-13): level + spec finder (js/wow-dungeon-finder.js), static bands for the search engines, then the cards
                _dgtx = dgx.TX[lang]
                assert len(_dgtx["hub_title"]) <= 60 and len(_dgtx["hub_desc"]) <= 155, (len(_dgtx["hub_title"]), len(_dgtx["hub_desc"]))
                _rows_sorted = sorted(_hub_rows, key=lambda r: (r["lo"], r["hi"], r["name"]))
                _hub_specs = {}
                for _r in _rows_sorted:
                    for _k, _lab in _r["specs"]:
                        _hub_specs.setdefault(_k, _lab)
                _hub_bands = [{"lo": a, "hi": b, "rows": [r for r in _rows_sorted if dgx.band_of(r["lo"]) == i]} for i, (a, b) in enumerate(dgx.BANDS)]
                _hub_json = {"specs": [{"key": k, "label": l} for k, l in _hub_specs.items()],
                             "dungeons": [{k: r[k] for k in ("id", "name", "lo", "hi", "range", "loc", "path", "n", "thin", "best")} for r in _rows_sorted]}
                render("wow_dungeons_hub.html", "/wow-forever/dungeons/", lang, active_nav="wow", active_sub="wow-dungeons", tx=_gx, dd=wow_dungeons, dgx=_dgtx, hub=_hub_json, hub_bands=_hub_bands,
                       g_title=_dgtx["hub_title"], g_desc=_dgtx["hub_desc"], g_h1=_dgtx["hub_h1"], g_intro=_dgtx["hub_intro"],
                       wow_ui_sources_client=_gx["sources_client"].format(build=wow_dungeons["build"]),
                       article_schema=build_article_schema(_dgtx["hub_h1"], canonical_for("/wow-forever/dungeons/", lang), _dgtx["hub_desc"]),
                       breadcrumb_schema=breadcrumb_schema(_dcrumb))
                # one page with every dungeon's loot combined, same filter, plus a "which dungeon" column
                _allpath = "/wow-forever/dungeons/tous-les-objets/"
                _allitems = sorted(
                    [dict(it, dungeon={"id": _d2["id"], "name": _d2["name"]}) for _d2 in wow_dungeons["dungeons"] for it in _d2["items"]],
                    key=lambda i: (_dorder.get(i["slot"], 99), i["name"]))
                assert len(_gx["dg_all_title"]) <= 60 and len(_gx["dg_all_desc"]) <= 155
                _allh1 = _gx["dg_all_h1"]
                _alli = _gx["dg_all_intro"].format(n=len(wow_dungeons["dungeons"]))
                render("wow_dungeon.html", _allpath, lang, active_nav="wow", active_sub="wow-dungeons", tx=_gx, dd=wow_dungeons,
                       items=_allitems, all_dungeons=True, g_title=_gx["dg_all_title"], g_desc=_gx["dg_all_desc"], g_h1=_allh1, g_intro=_alli,
                       breadcrumb_schema=breadcrumb_schema(_dcrumb + [(_gx["dg_all_card"], canonical_for(_allpath, lang))]),
                       article_schema=build_article_schema(_allh1, canonical_for(_allpath, lang), _gx["dg_all_desc"]))
            if wow_raids:
                _rcrumb = _gbase + [(_gx["rd_kicker"].split(" · ")[-1], canonical_for("/wow-forever/raids/", lang))]
                render("wow_raids_hub.html", "/wow-forever/raids/", lang, active_nav="wow", active_sub="wow-raids", tx=_gx, dd=wow_raids,
                       breadcrumb_schema=breadcrumb_schema(_rcrumb))
                _rorder = {sl: i for i, sl in enumerate(wow_raids["slot_order"])}
                for _r in wow_raids["raids"]:
                    _rpath = f"/wow-forever/raids/{_r['id']}/"
                    _rn = _r["name"][lang]
                    _rt, _rd_ = _gx["rd_title"].format(name=_rn), _gx["rd_desc"].format(name=_rn)
                    assert len(_rt) <= 60 and len(_rd_) <= 155, (_rt, len(_rt), len(_rd_))
                    _rh1 = _gx["rd_h1"].format(name=_rn)
                    _ri = {   # hero lede per raid (facts from data/wow_raids/raids.json), the generic line otherwise
                        "barrow-deeps": {"fr": "Raid à 10 joueurs ouvert le 9 décembre 2026 : 8 rencontres, dont 3 derrière une porte qui ne s'ouvre qu'avec la Brooch of the Wardens. Le butin de chaque boss, ses taux de drop et le meilleur objet pour chaque spé.",
                                         "en": "10-player raid open since December 9, 2026: 8 encounters, 3 of them behind a door that only the Brooch of the Wardens opens. Each boss's loot, its drop rates and the best item for each spec."},
                        "hyjal-summit": {"fr": "Raid à 20 joueurs ouvert le 9 décembre 2026 sur le mont Hyjal : 13 rencontres et 132 objets, presque tous de niveau 65, dont 3 pièces rares de niveau 75. Le butin de chaque boss, ses taux de drop et le meilleur objet pour chaque spé.",
                                         "en": "20-player raid open since December 9, 2026 on Mount Hyjal: 13 encounters and 132 items, almost all item level 65, including 3 rare item level 75 pieces. Each boss's loot, its drop rates and the best item for each spec."},
                        "onyxias-lair": {"fr": "Raid à 40 joueurs ouvert le 9 décembre 2026 : un seul boss, Onyxia, en trois phases (au sol, en vol, puis au sol avec peur et lave). Son butin, ses taux de drop et le meilleur objet pour chaque spé.",
                                         "en": "40-player raid open since December 9, 2026: a single boss, Onyxia, in three phases (ground, air, then ground with fear and lava). Her loot, its drop rates and the best item for each spec."},
                    }.get(_r["id"], {}).get(lang) or _gx["rd_intro"].format(name=_rn)
                    _ritems = sorted(_r["items"], key=lambda i: (_rorder.get(i["slot"], 99), i["name"]))
                    _rinfo = _r.get("info") or {}
                    _rfmt = {"loc": (_rinfo.get("location") or {}).get(lang) or "",
                             "quest": (_rinfo.get("attunement") or {}).get("quest", ""), "lvl": (_rinfo.get("attunement") or {}).get("reqlevel", "")}
                    _rfaq = [(q, a.format(**_rfmt)) for q, a in (wow_content.RAID_FAQ.get(_r["id"]) or {}).get(lang, [])
                             if "{quest}" not in a or _rfmt["quest"]]
                    # Best raid loot per simulated spec: the same stat-weight picks as the dungeon pages (level 60, tanks excluded)
                    _rpicks = []
                    if (_r.get("info") or {}).get("media"):
                        for _sid in wow_dps_sim.ROTATIONS:
                            if _sid in ("warrior_protection", "paladin_protection", "druid_feral_tank"):
                                continue
                            _cls_id = wow_dps_sim.ROTATIONS[_sid].get("glossary", _sid)
                            _cls = next((c for c in wt_classes if c["id"] == _cls_id), None)
                            _wsid = wow_dps_sim.SPEC_ID_MAP.get(_sid)
                            if not _cls or not _wsid:
                                continue
                            _top = wow_bis_optimizer.dungeon_picks(_sid, _r["items"], 60, OP_RACE_BASE_STATS, OP_CLASS_BONUS_STATS)
                            if not _top:
                                continue
                            _sname = next((x["name"][lang] for x in _cls.get("specs", []) if x["id"] == _wsid), _wsid)
                            _rpicks.append({"class_name": _cls["name"][lang], "class_color": _cls.get("color"), "spec_name": _sname,
                                            "icon": f"assets/img/spec/{_cls_id}-{_wsid}.png", "guide": f"wow-forever/guides/{_cls_id}/{_wsid}/",
                                            "items": [it for it, _ in _top]})
                    _rpicks_by_class = []
                    for _pk in _rpicks:
                        if not _rpicks_by_class or _rpicks_by_class[-1]["class_name"] != _pk["class_name"]:
                            _rpicks_by_class.append({"class_name": _pk["class_name"], "class_color": _pk["class_color"], "specs": []})
                        _rpicks_by_class[-1]["specs"].append(_pk)
                    # Hero "encounter ring": one node per boss on a 300-degree arc (gap at the bottom for the label), the
                    # bosses behind a locked door on a dashed segment. Geometry computed here, the template only draws it.
                    import math as _m
                    _rb = _r["bosses"]
                    _n = len(_rb)
                    _ring = []
                    for _i, _b in enumerate(_rb):
                        _ang = _m.radians(-90 if _n == 1 else -240 + _i * 300 / (_n - 1))
                        _pcts = [it.get("pct") for it in _b["drops"] if it.get("pct")]
                        _ring.append({"x": round(300 + 228 * _m.cos(_ang), 1), "y": round(300 + 228 * _m.sin(_ang), 1), "i": _i + 1,
                                      "name": _b["name"][lang], "n": len(_b["drops"]), "locked": bool(_b.get("locked")),
                                      "top": max(_pcts) if _pcts else None, "lx": round(300 + 268 * _m.cos(_ang), 1), "ly": round(300 + 268 * _m.sin(_ang), 1)})
                    def _arc(a0, a1):
                        x0, y0 = 300 + 228 * _m.cos(_m.radians(a0)), 300 + 228 * _m.sin(_m.radians(a0))
                        x1, y1 = 300 + 228 * _m.cos(_m.radians(a1)), 300 + 228 * _m.sin(_m.radians(a1))
                        return f"M{x0:.1f} {y0:.1f} A228 228 0 {1 if a1 - a0 > 180 else 0} 1 {x1:.1f} {y1:.1f}"
                    _first_locked = next((k for k, _b in enumerate(_rb) if _b.get("locked")), None)
                    if _n > 1:
                        _step = 300 / (_n - 1)
                        _cut = -240 + ((_first_locked - 1) * _step + _step / 2 if _first_locked else 300)
                        _ring_open, _ring_locked = _arc(-240, _cut), (_arc(_cut, 60) if _first_locked else None)
                    else:
                        _ring_open, _ring_locked = None, None
                    _rphases = []
                    for _ph in (_r.get("info") or {}).get("phases") or []:      # Onyxia: the 3 health phases as arcs (100 % at the top, clockwise)
                        _a0, _a1 = -90 + (100 - _ph["from"]) * 3.6, -90 + (100 - _ph["to"]) * 3.6
                        _mid = _m.radians((_a0 + _a1) / 2)
                        _rphases.append({"d": _arc(_a0 + 4, _a1 - 4), "label": f"{_ph['from']}→{_ph['to']} %", "text": _ph[lang],
                                         "lx": round(300 + 186 * _m.cos(_mid), 1), "ly": round(300 + 186 * _m.sin(_mid), 1)})
                    _lv = sorted({it["lvl"] for it in _r["items"] if it.get("lvl")})
                    render("wow_raid.html", _rpath, lang, active_nav="wow", active_sub="wow-raids", tx=_gx, dd=wow_raids, raid=_r, items=_ritems,
                           picks_by_class=_rpicks_by_class, n_picks=len(_rpicks), ring=_ring, ring_open=_ring_open, ring_locked=_ring_locked,
                           ring_phases=_rphases, ilvls=_lv, n_chaser=sum(1 for it in _r["items"] if (it.get("lvl") or 0) >= 75),
                           g_title=_rt, g_desc=_rd_, g_h1=_rh1, g_intro=_ri, raid_faq=_rfaq,
                           faq_schema=({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in _rfaq]} if _rfaq else None),
                           breadcrumb_schema=breadcrumb_schema(_rcrumb + [(_rn, canonical_for(_rpath, lang))]),
                           article_schema=build_article_schema(_rh1, canonical_for(_rpath, lang), _rd_))
            if wow_dungeons or wow_raids:
                # Character optimizer: every dungeon + raid item merged by id (an item earning sources from several
                # places keeps them all), grouped onto a WoW-Armory-style paperdoll -- no per-class/spec ranking,
                # same plain filter as the dungeon/raid pages. The raw item "slot" codes distinguish weapon
                # sub-types (one-hand/two-hand/main hand, off hand/shield/held-in-off-hand, ranged/thrown) that a
                # real character sheet shows as a single Main Hand / Off Hand / Ranged slot, and the client
                # separately codes plain Chest vs. robe-Chest (5 vs 20) as the same equip slot -- OP_PAPERDOLL
                # collapses both down to the slots an actual paperdoll has, in armory layout order.
                OP_PAPERDOLL = [
                    ("head", "grid-head", {1}, {"en": "Head", "fr": "Tête"}),
                    ("neck", "grid-neck", {2}, {"en": "Neck", "fr": "Cou"}),
                    ("shoulders", "grid-shoulders", {3}, {"en": "Shoulders", "fr": "Épaules"}),
                    ("back", "grid-back", {16}, {"en": "Back", "fr": "Dos"}),
                    ("chest", "grid-chest", {5, 20}, {"en": "Chest", "fr": "Torse"}),
                    ("wrists", "grid-wrists", {9}, {"en": "Wrists", "fr": "Poignets"}),
                    ("hands", "grid-hands", {10}, {"en": "Hands", "fr": "Mains"}),
                    ("waist", "grid-waist", {6}, {"en": "Waist", "fr": "Taille"}),
                    ("legs", "grid-legs", {7}, {"en": "Legs", "fr": "Jambes"}),
                    ("feet", "grid-feet", {8}, {"en": "Feet", "fr": "Pieds"}),
                    # A character really has 2 ring slots and 2 trinket slots, both interchangeable -- the item data
                    # only has one raw slot code for each (11, 12), so both visual slots pull from the same real pool.
                    ("finger1", "grid-finger1", {11}, {"en": "Finger 1", "fr": "Doigt 1"}),
                    ("finger2", "grid-finger2", {11}, {"en": "Finger 2", "fr": "Doigt 2"}),
                    ("trinket1", "grid-trinket1", {12}, {"en": "Trinket 1", "fr": "Bijou 1"}),
                    ("trinket2", "grid-trinket2", {12}, {"en": "Trinket 2", "fr": "Bijou 2"}),
                    ("mainhand", "grid-mainhand", {13, 17, 21}, {"en": "Main Hand", "fr": "Main droite"}),
                    ("offhand", "grid-offhand", {14, 22, 23}, {"en": "Off Hand", "fr": "Main gauche"}),
                    ("ranged", "grid-ranged", {15, 25, 26}, {"en": "Ranged", "fr": "Distance"}),
                ]
                _op_keys_of = {}
                for _key, _, _codes, _ in OP_PAPERDOLL:
                    for _code in _codes:
                        _op_keys_of.setdefault(_code, []).append(_key)
                _op_items = {}
                if wow_dungeons:
                    for _d3 in wow_dungeons["dungeons"]:
                        for it in _d3["items"]:
                            _op_items.setdefault(it["id"], dict(it, sources=[]))["sources"].append(
                                {"kind": "dungeon", "name": _d3["name"], "dungeon_id": _d3["id"]})
                if wow_raids:
                    for _r3 in wow_raids["raids"]:
                        _boss_by_item = {_it2["id"]: _b["name"] for _b in _r3["bosses"] for _it2 in _b["drops"]}
                        for it in _r3["items"]:
                            _op_items.setdefault(it["id"], dict(it, sources=[]))["sources"].append(
                                {"kind": "raid", "name": _r3["name"], "raid_id": _r3["id"], "boss": _boss_by_item.get(it["id"])})
                _op_by_slot = {}
                for it in _op_items.values():
                    for _op_key in _op_keys_of.get(it["slot"], []):
                        _op_by_slot.setdefault(_op_key, []).append(it)
                for _slot_items in _op_by_slot.values():
                    _slot_items.sort(key=lambda i: i["name"])
                _op_slots = [{"key": key, "grid": grid, "label": label, "gear": _op_by_slot.get(key, [])}
                             for key, grid, _, label in OP_PAPERDOLL]
                # Item data for the interactive picker is shipped once as a static JSON asset (same file serves
                # both /  and /en/) and fetched client-side -- the same pattern as champions.json for the TFT
                # builder -- since the build tool now renders one item at a time into whichever slot is clicked,
                # instead of a server-rendered list per slot.
                (DIST / "assets" / "data").mkdir(parents=True, exist_ok=True)
                # OP_RACE_BASE_STATS / OP_CLASS_BONUS_STATS / OP_STATS_SOURCE are module-level now
                # (also used by wow_bis_optimizer.py's engine-driven BIS pass, computed above).
                _op_json = {
                    "slots": [{"key": s["key"], "label": s["label"], "gear": s["gear"]} for s in _op_slots],
                    "primary_stats": (wow_dungeons or wow_raids)["primary_stats"],
                    "secondary_stats": (wow_dungeons or wow_raids)["secondary_stats"],
                    "stat_names": {"en": wow_guides.TXT["en"]["stat_names"], "fr": wow_guides.TXT["fr"]["stat_names"]},
                    "races": wow_races,
                    "classes": [{"id": c["id"], "name": c["name"], "icon": c.get("icon")} for c in wt_classes],
                    "race_base_stats": OP_RACE_BASE_STATS,
                    "class_bonus_stats": OP_CLASS_BONUS_STATS,
                }
                (DIST / "assets" / "data" / "wow-optimizer.json").write_text(
                    json.dumps(_op_json, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                _oppath = "/wow-forever/optimisation/"
                _ocrumb = _gbase + [(_gx["op_kicker"].split(" · ")[-1], canonical_for(_oppath, lang))]
                assert len(_gx["op_title"]) <= 60 and len(_gx["op_desc"]) <= 155
                render("wow_optimizer.html", _oppath, lang, active_nav="wow", active_sub="wow-optimisation", tx=_gx, dd=(wow_dungeons or wow_raids),
                       op_slots=_op_slots, total_items=len(_op_items), races=wow_races, races_source=wow_races_source,
                       classes=wt_classes, stats_source=OP_STATS_SOURCE,
                       g_title=_gx["op_title"], g_desc=_gx["op_desc"], g_h1=_gx["op_h1"], g_intro=_gx["op_intro"],
                       breadcrumb_schema=breadcrumb_schema(_ocrumb),
                       article_schema=build_article_schema(_gx["op_h1"], canonical_for(_oppath, lang), _gx["op_desc"]))
            # Transmog simulator (2026-10-30): own WebGL engine, baked models/textures under assets/transmog/.
            _tmpath = "/wow-forever/transmogrification/"
            _tm = wow_transmog_texts.TXT[lang]
            assert len(_tm["title"]) <= 60 and len(_tm["desc"]) <= 155, (lang, len(_tm["title"]), len(_tm["desc"]))
            _tmcrumb = _gbase + [(_tm["h1"], canonical_for(_tmpath, lang))]
            render("wow_transmog.html", _tmpath, lang, active_nav="wow", active_sub="wow-transmogrification", tx=_tm,
                   g_title=_tm["title"], g_desc=_tm["desc"], g_h1=_tm["h1"], g_intro=_tm["intro"],
                   breadcrumb_schema=breadcrumb_schema(_tmcrumb),
                   article_schema=build_article_schema(_tm["h1"], canonical_for(_tmpath, lang), _tm["desc"]))
            # "Mon personnage" (2026-12-12): Battle.net character read by wow-worker, analysed in the browser (wow_char.py)
            _ws_engine_v = hashlib.sha256((ROOT / "wowsims_web" / "lib.wasm.gz").read_bytes()).hexdigest()[:10]
            _mc = wow_char.TX[lang]
            assert len(_mc["title"]) <= 60 and len(_mc["desc"]) <= 155, (lang, len(_mc["title"]), len(_mc["desc"]))
            _mcgear = {_r["spec_id"]: (wow_rank_ws.page(lang, _r, _i, _wow_ranking, zone_path, _prof_info, zone_fr) or {}).get("gear") for _i, _r in enumerate(_wow_ranking) if _r.get("ws")}
            _mcv = wow_char.payload(DIST / "assets" / "data" / "wow-char", lang, wt_classes, _wow_ranking, _mcgear, wow_guide_rotation.G60[lang]["stats"], zone_fr, zone_path, _prof_info)
            render("wow_character.html", wow_char.PATH, lang, active_nav="wow", active_sub="wow-mon-personnage", tx=_mc, data_v=_mcv, engine_v=_ws_engine_v, g_title=_mc["title"], g_desc=_mc["desc"],
                   breadcrumb_schema=breadcrumb_schema(_gbase + [(_mc["h1"], canonical_for(wow_char.PATH, lang))]),
                   article_schema=build_article_schema(_mc["h1"], canonical_for(wow_char.PATH, lang), _mc["desc"]))
            # DPS simulator (2026-12-18, wow_simulator.py): WoWSims in the browser on a Battle.net character or a WoWSims build; needs the files of wow_char.payload above
            _sm = wow_simulator.TX[lang]
            assert len(_sm["title"]) <= 60 and len(_sm["desc"]) <= 155, (lang, len(_sm["title"]), len(_sm["desc"]))
            render("wow_simulator.html", wow_simulator.PATH, lang, active_nav="wow", active_sub="wow-simulateur-dps", tx=_sm, door=wow_simulator.door(lang, wt_classes), races=wow_simulator.races(lang),
                   char_v=_mcv, sim_v=wow_simulator.payload(DIST / "assets" / "data" / "wow-sim", lang), engine_v=_ws_engine_v, g_title=_sm["title"], g_desc=_sm["desc"],
                   breadcrumb_schema=breadcrumb_schema(_gbase + [(_sm["h1"], canonical_for(wow_simulator.PATH, lang))]),
                   article_schema=build_article_schema(_sm["h1"], canonical_for(wow_simulator.PATH, lang), _sm["desc"]))
            # "Share my data" (2026-09-26): upload the addon's SavedVariables to wow-worker, with
            # consent + deletion code. Linked from the simulate page, the addon and /confidentialite/.
            _adroot = "/" if lang == "fr" else "/en/"
            _adx = ADDON_INDEX_TX[lang]
            _adpath = "/wow-forever/addon/"
            assert len(_adx["title"]) <= 60 and len(_adx["desc"]) <= 155
            _faq_schema = {"@context": "https://schema.org", "@type": "FAQPage",
                           "mainEntity": [{"@type": "Question", "name": q,
                                           "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", a.replace("{root}", _adroot))}}
                                          for q, a in _gx["ad_faq"]]}
            render("wow_addon.html", _adpath, lang, active_nav="wow", active_sub="wow-addon", tx=_gx, adx=_adx, addons=ADDONS,
                   g_title=_adx["title"], g_desc=_adx["desc"], g_h1=_adx["h1"], g_intro=_adx["intro"],
                   faq_schema=_faq_schema,
                   breadcrumb_schema=breadcrumb_schema(_gbase + [(_adx["h1"], canonical_for(_adpath, lang))]))
            for _ad in ADDONS:
                _dpath = f"/wow-forever/addon/{_ad['id']}/"
                if _ad["id"] == "hub":
                    _dt, _dd, _dh, _di = _gx["ad_title"], _gx["ad_desc"], _gx["ad_h1"], _gx["ad_intro"]
                else:
                    _dt, _dd, _dh = _ad["title"][lang], _ad["desc"][lang], _ad["h1"][lang]
                    _di = _ad["desc"][lang]
                assert len(_dt) <= 60 and len(_dd) <= 155, (_ad["id"], lang, len(_dt), len(_dd))
                render("wow_addon_detail.html", _dpath, lang, active_nav="wow", active_sub="wow-addon", tx=_gx, adx=_adx, ad=_ad,
                       addon_version=addon_version(),
                       g_title=_dt, g_desc=_dd, g_h1=_dh, g_intro=_di,
                       faq_schema=_faq_schema,
                       breadcrumb_schema=breadcrumb_schema(_gbase + [(_adx["h1"], canonical_for(_adpath, lang)), (_dh, canonical_for(_dpath, lang))]))
            # Public crafters directory (2026-09-27): opt-in cards from the addon, loaded from wow-worker.
            _crpath = "/wow-forever/artisans/"
            assert len(_gx["cr_title"]) <= 60 and len(_gx["cr_desc"]) <= 155
            render("wow_crafters.html", _crpath, lang, active_nav="wow", active_sub="wow-artisans", tx=_gx,
                   g_title=_gx["cr_title"], g_desc=_gx["cr_desc"], g_h1=_gx["cr_h1"], g_intro=_gx["cr_intro"],
                   breadcrumb_schema=breadcrumb_schema(_gbase + [(_gx["cr_h1"], canonical_for(_crpath, lang))]))
            _tl = wow_tierlist.build(_wow_ranking, _wow_ranking_tanks, wt_classes, lang) if _wow_ranking else None
            if _tl:
                _tx = dict(wow_tierlist.TX[lang])
                if _ws_rank:      # WoWSims engine: its date, fight, iterations and texts; "what changed" compares with the former simulator
                    _tl.update(wow_tierlist_ws.meta(_ws_rank))
                    _wtx = wow_tierlist_ws.TX[lang]
                    _tx.update({k: v for k, v in _wtx.items() if k in _tx})
                    _tx["faq"] = [_wtx["faq0"]] + list(_tx["faq"][1:])
                    _tl["ws_credit"] = wow_tierlist_ws.CREDIT[lang]
                _tl["date_txt"] = _news_date(_tl["generated"], lang)
                if _ws_rank:
                    _ws_prev = wow_tierlist_ws.load_prev()      # 2026-12-05: compare with the previous WoWSims run when there is one
                    wow_tierlist.freshness(_tl, lang, prev_rows=wow_tierlist_ws.apply(_wow_ranking_sim60, _ws_prev) if _ws_prev else _wow_ranking_sim60, reason=_wtx["chg_reason"])
                else:
                    wow_tierlist.freshness(_tl, lang)
                _tx["desc"] = _tx["desc"].format(date=_tl["date_txt"], build=_tl["build"], hotfix=_tl["hotfix_txt"])
                _tx["title"] = _tx["title"].format(short=_tl["short_txt"])
                assert len(_tx["title"]) <= 60 and len(_tx["desc"]) <= 155, (len(_tx["title"]), len(_tx["desc"]))
                _tlpath = "/wow-forever/tier-list/"
                _th = dict(wow_tierlist.THRESHOLDS)
                _tfmt = dict(S=int(_th["S"]), A=int(_th["A"]), B=int(_th["B"]), C=int(_th["C"]))
                _top = _tl["top"]
                _topv = _fmt_int(_top["value"])
                wow_tierlist.add_content(_tl, lang, _tx)
                if _ws_rank:      # 2026-12-16: second view, best gear with the raids and tier 1 (wowsims_rank/bis_sets.py)
                    _rr, _rm = wow_tierlist_ws.raid_rows(_wow_ranking)
                    if _rr:
                        _tl["raid"] = wow_tierlist._tiers(_rr, "dps")
                        _tl["raid_top"] = _tl["raid"][0]["rows"][0]
                        _tl["raid_tx"] = {k: (v.format(date=_news_date(_rm["generated"], lang), iters=_fmt_int(_rm["iters"])) if k == "p_raid" else v) for k, v in wow_tierlist_ws.RAID_TX[lang].items()}
                for _c in _tl["classes"]:
                    _c["banner"] = class_banner(_c["id"])
                _tl["meth"] = [x.format(url='<a href="' + canonical_for("/wow-forever/simulateur-dps/", lang) + '">BrokenMeta.gg</a>', build=_tl["build"], fight=_tl["fight"], iters=_tl["iters"], **_tfmt) for x in _tx["meth"]]
                _tl["faq"] = [(q, a.format(name=_top["class_name"] + " " + _top["spec_name"], dps=_topv, build=_tl["build"], n=_tl["n_dps"], **_tfmt, **_tl["fmt"])) for q, a in _tx["faq"]]
                _tfaq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in _tl["faq"]]}
                render("wow_tierlist.html", _tlpath, lang, active_nav="wow", active_sub="wow-tier-list", tx=_tx, tl=_tl, og_banner=class_banner(None),
                       g_title=_tx["title"], g_desc=_tx["desc"], g_h1=_tx["h1"], g_intro=_tx["intro"], wow_disclaimer=wow_content.DISCLAIMER[lang], faq_schema=_tfaq,
                       article_schema=build_article_schema(_tx["h1"], canonical_for(_tlpath, lang), _tx["desc"], date_published="2026-10-13", date_modified=_tl["generated"]),
                       breadcrumb_schema=breadcrumb_schema(_gbase + [(_tx["h1"], canonical_for(_tlpath, lang))]))
            if _tl:
                # Hub "tier list WoW Forever" (2026-11-14): entry point to the DPS / tanks / healers / leveling lists, see wow_tierlist.HUB_TX
                _hx = dict(wow_tierlist.HUB_TX[lang])
                if _ws_rank:      # WoWSims engine for the DPS numbers the hub quotes
                    _hx.update(wow_tierlist_ws.hub_tx(_hx, lang))
                _hb = wow_tierlist.hub_build(_tl, lang)
                _hx["desc"] = _hx["desc"].format(date=_tl["date_txt"])
                assert len(_hx["title"]) <= 60 and len(_hx["desc"]) <= 155, (lang, len(_hx["title"]), len(_hx["desc"]))
                _hb["faq"] = [(q, a.format(**_hb["fmt"])) for q, a in _hx["faq"]]
                _hb["cards"] = [
                    ("c_dps", "wow-forever/tier-list/"),
                    *([("c_tank", "wow-forever/tier-list/#tanks")] if _hb["has_tank"] else []),
                    ("c_heal", "wow-forever/classes/"),
                    ("c_race", "wow-forever/races/"), ("c_set", "wow-forever/sets/"),
                ]
                _hb["cards"] = [(k, p, _hx[k + "_p"].format(**_hb["fmt"])) for k, p in _hb["cards"]]
                _hfaq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in _hb["faq"]]}
                render("wow_tierlist_hub.html", wow_tierlist.HUB_PATH, lang, active_nav="wow", active_sub="wow-tier-list", tx=_hx, hb=_hb, tl=_tl, og_banner=class_banner(None),
                       g_title=_hx["title"], g_desc=_hx["desc"], g_h1=_hx["h1"], g_intro=_hx["intro"], wow_disclaimer=wow_content.DISCLAIMER[lang], faq_schema=_hfaq,
                       article_schema=build_article_schema(_hx["h1"], canonical_for(wow_tierlist.HUB_PATH, lang), _hx["desc"], date_published="2026-11-14", date_modified=_tl["generated"]),
                       breadcrumb_schema=breadcrumb_schema(_gbase + [(_hx["h1"], canonical_for(wow_tierlist.HUB_PATH, lang))]))
            if wow_racepick.available():
                # "Which race?": a hub and one page per class (client racials + simulator), see wow_racepick.py
                _rx = wow_racepick_tx.TX[lang]
                _rhub = []
                for _c in wt_classes:
                    _rp = wow_racepick.build(lang, _c, _wow_ranking + _wow_ranking_tanks)
                    if not _rp["races"]:
                        continue
                    _cn2 = _c["name"][lang]
                    _rpath = f"/wow-forever/races/{_c['id']}/"
                    _rt, _rd = _rx["title"].format(cls=_cn2), _rx["desc"].format(cls=_cn2, n=len(_rp["races"]))
                    assert len(_rt) <= 60 and len(_rd) <= 155, (_rt, len(_rt), len(_rd))
                    _rp["date_txt"] = _news_date(_rp["meta"]["generated"], lang)
                    _rp = wow_racepick_tx.finish(lang, _c, _rp, [{"path": r["path"], "label": r["name"]} for r in _rp["specs"]])
                    _rfaq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in _rp["faq"]]}
                    _rh1 = _rx["h1"].format(cls=_cn2)
                    render("wow_racepick.html", _rpath, lang, active_nav="wow", active_sub="wow-races", tx=_rx, cls=_c, rp=_rp, banner=class_banner(_c["id"]),
                           g_title=_rt, g_desc=_rd, g_h1=_rh1, g_intro=_rx["intro"].format(cls=_cn2, n=len(_rp["races"])), wow_disclaimer=wow_content.DISCLAIMER[lang], faq_schema=_rfaq,
                           article_schema=build_article_schema(_rh1, canonical_for(_rpath, lang), _rd),
                           breadcrumb_schema=breadcrumb_schema(_gbase + [(_rx["hub_h1"], canonical_for("/wow-forever/races/", lang)), (_cn2, canonical_for(_rpath, lang))]))
                    _rhub.append({"id": _c["id"], "name": _cn2, "color": _c.get("color"), "banner": class_banner(_c["id"]), "n": len(_rp["races"]), "path": f"wow-forever/races/{_c['id']}/",
                                  "best": [{"spec": s["name"], "races": s["best"][:3]} for s in _rp["specs"] if not s["tank"]]})
                assert len(_rx["hub_title"]) <= 60 and len(_rx["hub_desc"]) <= 155
                render("wow_racepick_hub.html", "/wow-forever/races/", lang, active_nav="wow", active_sub="wow-races", tx=_rx, classes=_rhub,
                       g_title=_rx["hub_title"], g_desc=_rx["hub_desc"], g_h1=_rx["hub_h1"], g_intro=_rx["hub_intro"], wow_disclaimer=wow_content.DISCLAIMER[lang],
                       breadcrumb_schema=breadcrumb_schema(_gbase + [(_rx["hub_h1"], canonical_for("/wow-forever/races/", lang))]))
            if wow_class_sets.available():
                # Class sets: tier 0, 0.5 and 1 (2026-12-14), a hub and one page per class, see wow_class_sets.py; the older Sanctified sets stay folded at the bottom of each class page
                _sx = wow_class_sets.TX[lang]
                _sold = {x["id"]: x for x in wow_sets.build(lang, wt_classes, [])["classes"]} if wow_sets.available() else {}
                _sdung = {d["name"]["en"]: f"wow-forever/dungeons/{d['id']}/" for d in (wow_dungeons or {}).get("dungeons", [])}
                _scls = wow_class_sets.build(lang, wt_classes, {r["spec_id"]: (r["spec_name"], r["guide_path"]) for r in _wow_ranking}, _sdung)
                for _cs in _scls:
                    _cs["path"] = f"wow-forever/sets/{_cs['id']}/"
                    _spath = "/" + _cs["path"]
                    _st, _sdsc, _sh1 = (_sx[k].format(cls=_cs["name"]) for k in ("cls_title", "cls_desc", "cls_h1"))
                    assert len(_st) <= 60 and len(_sdsc) <= 155, (_st, len(_st), len(_sdsc))
                    render("wow_class_sets_class.html", _spath, lang, active_nav="wow", active_sub="wow-sets", tx=_sx, c=_cs, old=_sold.get(_cs["id"]), sources=wow_class_sets.SOURCES,
                           g_title=_st, g_desc=_sdsc, g_h1=_sh1, g_intro=_sx["cls_intro"], wow_disclaimer=wow_content.DISCLAIMER[lang],
                           article_schema=build_article_schema(_sh1, canonical_for(_spath, lang), _sdsc),
                           breadcrumb_schema=breadcrumb_schema(_gbase + [(_sx["h1"], canonical_for("/wow-forever/sets/", lang)), (_cs["name"], canonical_for(_spath, lang))]))
                assert len(_sx["title"]) <= 60 and len(_sx["desc"]) <= 155, (len(_sx["title"]), len(_sx["desc"]))
                render("wow_class_sets_hub.html", "/wow-forever/sets/", lang, active_nav="wow", active_sub="wow-sets", tx=_sx, classes=_scls, sources=wow_class_sets.SOURCES,
                       rows=sorted((dict(r, cls=c["name"]) for c in _scls for r in c["rows"]), key=lambda r: -r["gain"]),
                       g_title=_sx["title"], g_desc=_sx["desc"], g_h1=_sx["h1"], g_intro=_sx["intro"], wow_disclaimer=wow_content.DISCLAIMER[lang],
                       breadcrumb_schema=breadcrumb_schema(_gbase + [(_sx["h1"], canonical_for("/wow-forever/sets/", lang))]))
            _lgpath = "/wow-forever/logs/"
            assert len(_gx["lg_title"]) <= 60 and len(_gx["lg_desc"]) <= 155
            render("wow_logs.html", _lgpath, lang, active_nav="wow", active_sub="wow-logs", tx=_gx,
                   g_title=_gx["lg_title"], g_desc=_gx["lg_desc"], g_h1=_gx["lg_h1"], g_intro=_gx["lg_intro"],
                   breadcrumb_schema=breadcrumb_schema(_gbase + [(_gx["lg_h1"], canonical_for(_lgpath, lang))]))
            _shpath = "/wow-forever/partager-mes-donnees/"
            assert len(_gx["sh_title"]) <= 60 and len(_gx["sh_desc"]) <= 155
            render("wow_share.html", _shpath, lang, active_nav="wow", active_sub="wow-partager-mes-donnees", tx=_gx,
                   g_title=_gx["sh_title"], g_desc=_gx["sh_desc"], g_h1=_gx["sh_h1"], g_intro=_gx["sh_intro"],
                   breadcrumb_schema=breadcrumb_schema(_gbase + [(_gx["sh_h1"], canonical_for(_shpath, lang))]))
            _pcrumb = _gbase + [(_gx["professions"], canonical_for("/wow-forever/professions/", lang))]
            render("wow_professions_hub.html", "/wow-forever/professions/", lang, active_nav="wow", active_sub="wow-professions", tx=_gx, profs=wow_profs,
                   breadcrumb_schema=breadcrumb_schema(_pcrumb))
            for _p in wow_profs:
                _ppath = f"/wow-forever/professions/{_p['id']}/"
                _pn = _p["name"][lang]
                _pt, _pd = _gx["p_title"].format(name=_pn), _gx["p_desc"].format(name=_pn)
                if len(_pt) > 60:
                    _pt = _gx["p_title_short"].format(name=_pn)
                assert len(_pt) <= 60 and len(_pd) <= 155, (_pt, len(_pt), len(_pd))
                _ph1 = _gx["p_h1"].format(name=_pn)
                _risky = _p["totals"]["yellow_points"] + _p["totals"]["green_points"]
                _pi = _gx["p_intro_ah" if _p.get("ah") else "p_intro"].format(crafts=_p["totals"]["crafts"], cap=_p["cap"],
                                            risk=(_gx["risk_some"].format(n=_risky) if _risky else _gx["risk_none"]))
                _pf_live = dict(wow_ah.live_payload(_p), i18n={
                    "units": ["po", "pa", "pc"] if lang == "fr" else ["g", "s", "c"], "date_fr": lang == "fr",
                    **{k: _gx[k] for k in ("m_none", "m_listed", "m_thin", "m_cheaper_ah", "m_crafted", "m_unknown",
                                           "s_cost_unknown", "ah_note", "factions")}})
                render("wow_profession.html", _ppath, lang, active_nav="wow", active_sub="wow-professions", tx=_gx, prof=_p, pf_live=_pf_live, g_title=_pt, g_desc=_pd,
                       g_h1=_ph1, g_intro=_pi, breadcrumb_schema=breadcrumb_schema(_pcrumb + [(_pn, canonical_for(_ppath, lang))]),
                       article_schema=build_article_schema(_ph1, canonical_for(_ppath, lang), _pd))
        render("team_builder.html", "/team-builder/", lang, active_nav="builder")
        render("confidentialite.html", "/confidentialite/", lang, active_nav=None)
        render("cgu.html", "/cgu/", lang, active_nav=None)
        # About / contact / legal notice (2026-12-17): facts from config/legal.json only; a page whose facts are missing is not built.
        render("contact.html", "/contact/", lang, active_nav=None)
        if "a-propos" in LEGAL_PAGES_ON:
            render("a_propos.html", "/a-propos/", lang, active_nav=None)
        if "mentions-legales" in LEGAL_PAGES_ON:
            render("mentions_legales.html", "/mentions-legales/", lang, active_nav=None)
        render("methodologie.html", "/methodologie/", lang, active_nav=None)
        render("favoris.html", "/favoris/", lang, active_nav="favorites")
        render("discord_notify.html", "/discord/", lang, active_nav="discord")

        for c in comp_vms:
            comp_url = canonical_for(f"/compo/{c['slug']}/", lang)
            comp_headline = f"{c['display_label']} — Tier {c['tier']} ({SET_LABEL})"
            comp_desc = translate(lang, "faq_comp_tier_a", c["display_label"], c["tier"],
                                   f"{c['avg_placement']:.2f}", c["top4_pct"], c["play_count"])
            article_schema = {
                "@context": "https://schema.org", "@type": "Article",
                "headline": comp_headline, "description": comp_desc,
                "datePublished": combined["generated_at"][:10], "dateModified": combined["generated_at"][:10],
                "mainEntityOfPage": {"@type": "WebPage", "@id": comp_url},
                "author": {"@type": "Organization", "name": "BrokenMeta.gg"},
                "publisher": {"@type": "Organization", "name": "BrokenMeta.gg"},
            }
            if c.get("carry_slug"):
                article_schema["image"] = f"{BASE_URL}assets/champions/{c['carry_slug']}.png"
            faq_schema = {
                "@context": "https://schema.org", "@type": "FAQPage",
                "mainEntity": [{
                    "@type": "Question", "name": translate(lang, "faq_comp_tier_q", c["display_label"]),
                    "acceptedAnswer": {"@type": "Answer", "text": comp_desc},
                }],
            }
            render("comp.html", f"/compo/{c['slug']}/", lang, active_nav="comps", c=c,
                   article_schema=article_schema, faq_schema=faq_schema,
                   breadcrumb_schema=breadcrumb_schema([
                       (translate(lang, "breadcrumb_home"), canonical_for(TFT_HOME, lang)),
                       (c["display_label"], comp_url),
                   ]),
                   comp_note=COMP_NOTES[lang].get(c["key"]),
                   **comp_guide_ctx(c["slug"], lang))

        # ---- Player profile pages: one per leaderboard row, opened from
        # the leaderboard table (see player.html + leaderboard.html link) ----
        for region, players in player_vms_by_region.items():
            region_name = REGION_NAMES[lang].get(region, region)
            for p in players:
                render("player.html", f"/player/{region.lower()}/{p['slug']}/", lang, active_nav="leaderboard",
                       p=p, region_name=region_name)
                for g in p["_raw_recent"]:
                    game_vm = build_game_analysis_vm(g)
                    if game_vm:
                        render("game_analysis.html", f"/player/{region.lower()}/{p['slug']}/match/{game_vm['match_id']}/",
                               lang, active_nav="leaderboard", g=game_vm, player=p, region_name=region_name)
        for d in champion_vms:
            _dv = localize_champion_vm(d, lang)
            _champ_url = canonical_for(f"/champions/{d['slug']}/", lang)
            _champ_desc = (
                f"{_dv['name']} sur TFT Set 19 : Tier {_dv['tier']}, {_dv['pick_rate_pct']} de pick rate, "
                f"{_dv['avg_placement']:.2f} placement moyen, {_dv['top4_pct']} de top 4. Meilleurs objets et compositions réelles."
                if lang == "fr" else
                f"{_dv['name']} on TFT Set 19: Tier {_dv['tier']}, {_dv['pick_rate_pct']} pick rate, "
                f"{_dv['avg_placement']:.2f} avg placement, {_dv['top4_pct']} top 4. Real best items and comps."
            )
            render("champion.html", f"/champions/{d['slug']}/", lang, active_nav="champions",
                   d=_dv,
                   balance_history=balance_history_by_lang[lang].get(d["name"], []),
                   editorial_note=CHAMPION_NOTES[lang].get(d["name"]),
                   breadcrumb_schema=breadcrumb_schema([
                       (translate(lang, "breadcrumb_home"), canonical_for(TFT_HOME, lang)),
                       (translate(lang, "nav_champions"), canonical_for("/champions/", lang)),
                       (_dv["name"], _champ_url),
                   ]),
                   article_schema=build_article_schema(f"{_dv['name']} — TFT Set 19", _champ_url, _champ_desc,
                                                  image=f"{BASE_URL}assets/champions/{d['slug']}.png"))

        # ---- Région / Rang: real pages per slice (not a JS data blob) ----
        # Region and rank are two ALTERNATE ways to slice the same dataset
        # (mirrors the Artifact: picking one is mutually exclusive with the
        # other), so a scope is (kind, key) with kind in {'all','region','rank'}.
        # Every scope gets the same shape: one light overview page (tier
        # previews, like the homepage) + one full list page per tier that
        # actually has comps.
        def scope_chip_lists(kind: str, key: str | None, tier: str | None, _lang=lang):
            def with_tier(base: str) -> str:
                return base if tier is None else base + f"tier/{tier.lower()}/"

            region_chips = [{"label": translate(_lang, "region_all"), "href": with_tier(TFT_HOME), "active": kind != "region"}]
            # A scope with no comp in this tier has no tier page: no chip to it (it led to a 404, e.g. /rank/iron/tier/b/).
            def has_tier(scope_rows) -> bool:
                return tier is None or any(c.get("tier") == tier for c in (scope_rows or []))
            for r in available_regions:
                if not has_tier(region_rows.get(r)):
                    continue
                region_chips.append({"label": REGION_SHORT.get(r, r), "href": with_tier(region_root(r)), "active": kind == "region" and key == r})

            rank_chips = [{"label": translate(_lang, "rank_all"), "href": with_tier(TFT_HOME), "active": kind != "rank"}]
            for b in available_ranks:
                if not has_tier(rank_rows.get(b)):
                    continue
                rank_chips.append({"label": rank_bracket_label(b, _lang), "href": with_tier(rank_root(b)), "active": kind == "rank" and key == b})

            return region_chips, rank_chips

        def render_scope(kind: str, key: str | None, rows: list[dict], scope_label: str, _lang=lang,
                          hors_meta_rows: list[dict] | None = None) -> None:
            root_path = scope_root(kind, key)
            HOMEPAGE_PREVIEW_PER_TIER = 15
            # The homepage ("all" scope) also ships every comp beyond the
            # 15-preview (see "full" below) so the rank-filter checkboxes
            # (assets/js/rank-filter.js) have real cards to reveal/re-tier
            # once a visitor picks a combination other than "every rank" --
            # every other scope (region root, single-rank root) keeps the
            # plain preview-only page it's always had, unaffected.
            tier_groups = []
            for tier in ["S", "A", "B", "C"]:
                tier_rows = [c for c in rows if c["tier"] == tier]
                if tier_rows:
                    tier_groups.append({"tier": tier, "total": len(tier_rows),
                                         "preview": tier_rows[:HOMEPAGE_PREVIEW_PER_TIER], "full": tier_rows})

            region_chips, rank_chips = scope_chip_lists(kind, key, None)
            suffix = f" — {scope_label}" if scope_label else ""
            title_suffix = "" if not scope_label else f" — {scope_label}"
            # Structured data (schema.org ItemList) for the tier list this page
            # actually shows -- gives Google (rich results) and AI answer
            # engines a clean, unambiguous "here are the top TFT Set 18 comps"
            # summary to lift, instead of having to parse the visual layout.
            list_name = f"{SET_LABEL} Tier List{title_suffix}"
            item_list_schema = {
                "@context": "https://schema.org", "@type": "ItemList", "name": list_name,
                "itemListElement": [
                    {"@type": "ListItem", "position": i + 1, "name": c["display_label"],
                     "url": canonical_for(f"/compo/{c['slug']}/", _lang)}
                    for i, c in enumerate(c for group in tier_groups for c in group["preview"])
                ],
            }
            # A short, real-data FAQ on the true homepage only (not every
            # region/rank scope variant, to avoid near-duplicate FAQ text
            # across dozens of pages): both a classic featured-snippet bait
            # and a clean, quotable answer for AI answer engines (GEO).
            faq = None
            if kind == "all" and rows:
                top = rows[0]
                matches_str = f"{total_matches:,}" if _lang == "en" else f"{total_matches:,}".replace(",", " ")
                faq = {
                    "q": translate(_lang, "faq_best_comp_q"),
                    "a": translate(_lang, "faq_best_comp_a", top["display_label"], top["tier"],
                                   f"{top['avg_placement']:.2f}", top["top4_pct"], matches_str),
                }

            # Hors Meta (see build_hors_meta_comps): appended as one extra
            # group AFTER schema/FAQ are computed from the true S/A/B/C
            # tier_groups above, so rich-result markup and the featured-
            # snippet FAQ answer only ever cite the live-qualifying meta --
            # never an archived comp. "all" scope only (region/rank scopes
            # don't get an archive slice -- see the call site below).
            if hors_meta_rows:
                tier_groups.append({"tier": "HM", "total": len(hors_meta_rows),
                                     "preview": hors_meta_rows[:HOMEPAGE_PREVIEW_PER_TIER], "full": hors_meta_rows})

            _setn = site_policy.TFT["set_number"]
            _is_home = kind == "all"
            scope_note = rank_scope_note(key, _lang) if kind == "rank" else None
            render("overview.html", root_path, _lang,
                   active_nav="comps",
                   tft_home=(TFT_HOME_TEXT[_lang] if _is_home else None),
                   scope_note=scope_note,
                   page_title=(f"Meilleures compos TFT (Set {_setn}) : tier list | BrokenMeta.gg" if _lang == "fr" else f"Best TFT comps (Set {_setn}): tier list | BrokenMeta.gg") if _is_home else f"BrokenMeta.gg | {SET_LABEL} Tier List{title_suffix} — {len(rows)} compositions" if _lang == "fr"
                              else f"BrokenMeta.gg | {SET_LABEL} Tier List{title_suffix} — {len(rows)} comps",
                   page_description=f"Meilleure comp TFT Set 19{title_suffix} : tier list S/A/B/C avec winrate et placement moyen. {len(rows)} compos, données Riot réelles." if _lang == "fr"
                                     else f"Best TFT Set 19 comps{title_suffix}: tier list S/A/B/C with win rate and average placement. {len(rows)} comps, real Riot data.",
                   h1=((f"Meilleures compos TFT (Set {_setn}) : tier list" if _lang == "fr" else f"Best TFT comps (Set {_setn}): tier list") if _is_home
                       else f"Tier List{title_suffix} — Teamfight Tactics Set 19"),
                   intro=translate(_lang, "home_intro", len(rows), f"{total_matches:,}" if _lang == "en" else f"{total_matches:,}".replace(",", " ")) if kind == "all"
                         else translate(_lang, "scope_intro", len(rows), suffix),
                   tier_groups=tier_groups, region_chips=region_chips, rank_chips=rank_chips,
                   tier_href=lambda t, _root=root_path: _root + f"tier/{t.lower()}/",
                   item_list_schema=item_list_schema, faq=faq,
                   hero=({"top": rows[:3], "art": (info_by_name.get(rows[0].get("carry") or "", {}) or {}).get("splash"), "n_comps": len(rows), "n_s": sum(1 for c in rows if c["tier"] == "S"),
                          "matches": f"{total_matches:,}" if _lang == "en" else f"{total_matches:,}".replace(",", " ")}
                         if kind == "all" and rows else None),
                   interactive_rank_filter=(kind == "all"),
                   rank_filter_data=(rank_filter_data if kind == "all" else None),
                   rank_filter_preview_cap=HOMEPAGE_PREVIEW_PER_TIER)

            for group in tier_groups:
                tier = group["tier"]
                # group["full"], not a fresh [c for c in rows if ...] filter:
                # Hors Meta rows aren't in `rows` at all (see the "all" scope
                # call below) -- group["full"] is the one place both a real
                # tier's and the HM group's actual row list already live.
                tier_rows = group["full"]
                is_hm = tier == "HM"
                tier_title = translate(_lang, "tier_hors_meta") if is_hm else f"Tier {tier}"
                cats = sorted({c["playstyle_cat"] for c in tier_rows if c["playstyle_cat"]},
                              key=lambda x: ["Reroll", "Fast", "Slow"].index(x) if x in ["Reroll", "Fast", "Slow"] else 9)
                # No region/rank chips on the HM page: those links would
                # point at e.g. /region/euw/tier/hm/, which never gets built
                # (hors_meta_rows is only ever passed for the "all" scope --
                # an archived comp has no per-region/per-rank breakdown to
                # honestly slice by anyway). list_page.html hides the whole
                # filter row when both lists are empty.
                region_chips_t, rank_chips_t = ([], []) if is_hm else scope_chip_lists(kind, key, tier)
                tier_url = root_path + f"tier/{tier.lower()}/"
                if is_hm:
                    page_description = (
                        f"Compositions TFT Set 19 Hors Meta{title_suffix} : anciennement fortes, plus assez jouées récemment pour être classées activement. {len(tier_rows)} compos archivées, données Riot réelles."
                        if _lang == "fr" else
                        f"Off-Meta TFT Set 19 comps{title_suffix}: previously strong, not played enough recently to stay actively ranked. {len(tier_rows)} archived comps, real Riot data.")
                    intro = translate(_lang, "hors_meta_scope_intro", len(tier_rows), suffix)
                else:
                    page_description = (
                        f"Tier {tier} TFT Set 19{title_suffix} : meilleures compositions, winrate et placement moyen. {len(tier_rows)} compos, données Riot réelles." if _lang == "fr"
                        else f"Tier {tier} TFT Set 19{title_suffix}: best comps, win rate and average placement. {len(tier_rows)} comps, real Riot data.")
                    intro = translate(_lang, "tier_scope_intro", len(tier_rows), tier, suffix)
                render("list_page.html", tier_url, _lang,
                       active_nav="comps",
                       page_title=f"BrokenMeta.gg | {tier_title}{title_suffix} — {len(tier_rows)} compositions | TFT Set 19" if _lang == "fr"
                                  else f"BrokenMeta.gg | {tier_title}{title_suffix} — {len(tier_rows)} comps | TFT Set 19",
                       page_description=page_description,
                       h1=f"{tier_title}{title_suffix} — Teamfight Tactics Set 19",
                       intro=intro,
                       comps=tier_rows, type_cats=cats,
                       region_chips=region_chips_t, rank_chips=rank_chips_t)

        render_scope("all", None, [c for c in comp_vms if not c.get("is_hors_meta")], "",
                     hors_meta_rows=[c for c in comp_vms if c.get("is_hors_meta")])
        for r in available_regions:
            render_scope("region", r, region_rows[r], REGION_SHORT.get(r, r))
        for b in available_ranks:
            render_scope("rank", b, rank_rows[b], rank_bracket_label(b, lang))

    # ---- CSS, favicon ----
    (DIST / "assets" / "css").mkdir(parents=True, exist_ok=True)
    css = (ROOT / "style_base.css").read_text(encoding="utf-8")
    css += """
  .page-h1 { font-family: 'Cal Sans', sans-serif; font-size: 26px; text-transform: uppercase; letter-spacing: 0.01em; margin: 6px 0 10px; }
  .page-intro { font-size: 13.5px; color: var(--text-dim); line-height: 1.6; max-width: 720px; margin: 0 0 22px; }
  a.comp-row, a.champ-comp-row { text-decoration: none; color: inherit; }
  /* .tier-filters never needed to wrap in the Artifact (S/A/B/C, single-word
     rank labels) -- this site's real Région/Rang chips can be two-word
     labels ("Or-Émeraude") that overflow a narrow viewport without this. */
  .tier-filters { flex-wrap: wrap; }

  /* Overlay TFT badge (Overwolf project CTA, ported from the Artifact) --
     inert on purpose, no download link exists yet. (.navbar-right itself
     lives only in style_base.css now -- this exact duplicate used to sit
     here too and silently won the cascade over that file's responsive
     @media rule, since it came later in the concatenated stylesheet and
     wasn't wrapped in a media query. Same class of bug as the .overlay-cta
     cache issue from an earlier session: two copies of one rule, only one
     kept up to date.) */
  .overlay-cta { display: flex; align-items: center; gap: 6px; background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.14); color: rgba(255,255,255,0.45); padding: 6px 8px 6px 10px; cursor: not-allowed; }
  .overlay-cta svg { width: 13px; height: 13px; stroke: rgba(255,255,255,0.45); fill: none; stroke-width: 2.2; }
  .overlay-cta .cta-label { font-family: 'Cal Sans', sans-serif; font-size: 12px; letter-spacing: 0.04em; text-transform: uppercase; }
  .overlay-cta .cta-soon { font-family: 'Space Mono', monospace; font-size: 9px; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; background: rgba(255,255,255,0.12); color: rgba(255,255,255,0.6); padding: 2px 6px; margin-left: 2px; }

  /* FR/EN toggle -- real separate pages (hreflang-linked), this just jumps
     between the current page's two language URLs. */
  .lang-toggle { display: flex; border: 1px solid var(--border-bright); flex: none; }
  .lang-btn { display: block; background: var(--row); border: none; color: var(--text-faint); font-family: 'Space Mono', monospace; font-size: 11px; font-weight: 700; letter-spacing: 0.05em; padding: 6px 10px; text-decoration: none; }
  .lang-btn + .lang-btn { border-left: 1px solid var(--border-bright); }
  .lang-btn[data-active="true"] { background: var(--cyan); color: #100b26; }
  .lang-btn:not([data-active="true"]):hover { color: var(--cream); }

  /* Balance-patch buff/nerf columns on the Patch Notes cards. */
  .patch-balance-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 12px; }
  @media (max-width: 560px) { .patch-balance-grid { grid-template-columns: 1fr; } }
  .patch-balance-label { font-family: 'Space Mono', monospace; font-size: 10.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; margin-bottom: 6px; }
  .patch-balance-col[data-kind="buff"] .patch-balance-label { color: var(--good); }
  .patch-balance-col[data-kind="nerf"] .patch-balance-label { color: var(--warn); }
  .patch-balance-col ul { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 6px; }
  .patch-balance-col li { display: flex; align-items: center; gap: 8px; color: var(--text-dim); font-size: 12.5px; line-height: 1.4; }
  .patch-balance-col li b { color: var(--cream); }
  .patch-balance-icon { width: 32px; height: 32px; border: 1px solid var(--border-bright); object-fit: cover; flex: none; }

  /* Champion sheet's "Balance history" list. */
  .balance-history-list { display: flex; flex-direction: column; gap: 8px; }
  .balance-history-row { display: flex; align-items: center; gap: 10px; padding: 8px 12px; background: var(--row); border: 1px solid var(--border); flex-wrap: wrap; }
  .balance-history-kind { flex: none; width: 16px; text-align: center; font-size: 13px; }
  .balance-history-row[data-kind="buff"] .balance-history-kind { color: var(--good); }
  .balance-history-row[data-kind="nerf"] .balance-history-kind { color: var(--warn); }
  .balance-history-patch { flex: none; font-family: 'Space Mono', monospace; font-size: 11px; color: var(--cyan); }
  .balance-history-date { flex: none; font-family: 'Space Mono', monospace; font-size: 11px; color: var(--text-faint); }
  .balance-history-text { flex: 1; min-width: 200px; color: var(--text-dim); font-size: 12.5px; }

  /* ---------- MetaScope: player profile stats/habits sidebar + game
     analysis page ---------- */
  .metascope-layout { display: flex; align-items: flex-start; gap: 20px; }
  .metascope-sidebar { flex: 0 0 240px; display: flex; flex-direction: column; gap: 14px; }
  .metascope-main { flex: 1; min-width: 0; }
  @media (max-width: 720px) { .metascope-layout { flex-direction: column; } .metascope-sidebar { flex: none; width: 100%; } }
  .metascope-box { background: var(--row); border: 1px solid var(--border); padding: 14px 16px; }
  .metascope-box-title { font-family: 'Space Mono', monospace; font-size: 10.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: var(--cyan); margin-bottom: 10px; }
  .metascope-stat-row { display: flex; justify-content: space-between; gap: 10px; padding: 3px 0; font-size: 12.5px; color: var(--text-dim); }
  .metascope-stat-row b { color: var(--cream); }
  .metascope-habit-badge { display: inline-block; background: var(--magenta-dim); border: 1px solid var(--magenta); color: var(--cream); font-size: 12px; font-weight: 600; padding: 5px 10px; margin-bottom: 10px; }
  .metascope-top-played-label { font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-faint); font-family: 'Space Mono', monospace; margin-bottom: 6px; }
  .metascope-top-played-row { display: flex; align-items: center; gap: 8px; padding: 4px 0; }
  .metascope-top-played-name { flex: 1; min-width: 0; font-size: 12.5px; color: inherit; text-decoration: none; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  a.metascope-top-played-name:hover { color: var(--cyan); }
  .metascope-top-played-count { color: var(--text-faint); font-size: 11px; }
  .metascope-hint { color: var(--text-faint); font-size: 12px; margin: -6px 0 14px; }
  .metascope-analyze-link { margin-left: auto; flex: none; color: var(--cyan); font-family: 'Space Mono', monospace; font-size: 10.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; text-decoration: none; white-space: nowrap; }
  .metascope-analyze-link:hover { color: var(--cream); }
  .profile-comp-row .profile-comp-name { text-decoration: none; color: inherit; }
  a.profile-comp-name:hover { color: var(--cyan); }

  .metascope-lang-note { padding: 10px 14px; margin-bottom: 14px; background: rgba(240,231,216,0.06); border: 1px dashed var(--border-bright); color: var(--text-faint); font-size: 12px; }
  .metascope-insight-list { display: flex; flex-direction: column; gap: 8px; }
  .metascope-insight-row { display: flex; align-items: flex-start; gap: 10px; padding: 10px 12px; background: var(--row); border: 1px solid var(--border); border-left: 3px solid var(--border); }
  .metascope-insight-row[data-type="good"] { border-left-color: var(--good); }
  .metascope-insight-row[data-type="warning"] { border-left-color: var(--warn); }
  .metascope-insight-row[data-type="info"] { border-left-color: var(--cyan); }
  .metascope-insight-icon { flex: none; width: 18px; text-align: center; font-size: 13px; }
  .metascope-insight-row[data-type="good"] .metascope-insight-icon { color: var(--good); }
  .metascope-insight-row[data-type="warning"] .metascope-insight-icon { color: var(--warn); }
  .metascope-insight-row[data-type="info"] .metascope-insight-icon { color: var(--cyan); }
  .metascope-insight-category { display: block; font-family: 'Space Mono', monospace; font-size: 9.5px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--text-faint); margin-bottom: 2px; }
  .metascope-insight-text { color: var(--text-dim); font-size: 13px; line-height: 1.5; }
  .metascope-counter-tag { flex: none; background: rgba(255,56,100,0.14); border: 1px solid var(--warn); color: var(--warn); font-family: 'Space Mono', monospace; font-size: 9.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; padding: 2px 7px; margin-left: auto; }
  .profile-comp-row[data-counter="true"] { border-color: var(--warn); }

  /* MetaScope search form + status line (leaderboard.html/list_page.html
     rows above reuse .search-input, but that one's a plain <input
     type=search> with a magnifier icon absolutely positioned via
     .search-row -- this form has a region <select> and a submit button
     alongside it, so it gets its own flex row instead). */
  .metascope-search-form { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 14px; }
  .metascope-search-form .search-input { flex: 1; min-width: 220px; padding: 10px 14px; }
  .metascope-region-select { background: var(--row); border: 1px solid var(--border); color: var(--cream); font-family: 'Space Mono', monospace; font-size: 12px; font-weight: 700; padding: 0 12px; }
  .metascope-search-button { background: var(--magenta); border: none; color: #fff; font-family: 'Space Mono', monospace; font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; padding: 0 20px; cursor: pointer; transition: background .12s ease; }
  .metascope-search-button:hover { background: var(--cyan); color: #100b26; }
  .metascope-status { padding: 10px 14px; margin-bottom: 16px; background: var(--row); border: 1px dashed var(--border-bright); color: var(--text-dim); font-size: 12.5px; }
  .metascope-status[data-error="true"] { border-color: var(--warn); color: var(--warn); }

  /* /league/comparer/ -- two .metascope-search-form-style inputs side by
     side with a VS divider, reusing .stats-compare-* (You vs rank average)
     for the actual numbers below. */
  .lol-compare-form { display: flex; align-items: flex-end; gap: 14px; flex-wrap: wrap; margin-bottom: 14px; }
  .lol-compare-form-side { display: flex; flex-direction: column; gap: 6px; flex: 1; min-width: 200px; }
  .lol-compare-form-side .search-input { padding: 10px 14px; }
  .lol-compare-form-vs { font-family: 'Space Mono', monospace; font-weight: 700; color: var(--text-faint); padding: 0 4px 10px; }
  .lol-compare-headers { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-bottom: 18px; flex-wrap: wrap; }
  .lol-compare-player-header { display: flex; align-items: center; gap: 12px; flex: 1; min-width: 180px; }
  .lol-compare-most-played { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 14px; text-align: center; background: var(--bg-2); border: 1px solid var(--border-bright); padding: 12px 16px; margin-bottom: 18px; font-size: 13px; }
  @media (max-width: 640px) { .lol-compare-headers { flex-direction: column; } .lol-compare-most-played { grid-template-columns: 1fr; text-align: left; } }

  /* /discord/ page -- reuses .metascope-search-form's layout/status
     conventions above; only its own two-button row and privacy footnote
     need new rules. */
  .discord-how-list { color: var(--text-dim); font-size: 13.5px; line-height: 1.7; padding-left: 22px; margin-bottom: 20px; }
  .discord-form { display: flex; flex-direction: column; gap: 12px; margin-bottom: 14px; max-width: 520px; }
  .discord-form .search-input { padding: 10px 14px; width: 100%; box-sizing: border-box; }
  .discord-form-actions { display: flex; gap: 10px; flex-wrap: wrap; }
  /* Not inside a row with the tall .search-input this time (see
     .metascope-search-form, which relies on flex stretch against the
     input for its own button's height) -- both buttons here need an
     explicit height instead so they match each other. */
  .discord-form-actions button { height: 36px; }
  .discord-unsubscribe-button { background: none; border: 1px solid var(--border-bright); color: var(--text-dim); font-family: 'Space Mono', monospace; font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; padding: 0 20px; cursor: pointer; transition: color .12s ease, border-color .12s ease; }
  .discord-unsubscribe-button:hover { color: var(--warn); border-color: var(--warn); }
  .discord-privacy-note { color: var(--text-faint); font-size: 12px; max-width: 520px; }

  /* Homepage/region/rank/tier list pages (overview.html) -- points visitors
     at the per-row ★ favorite buttons (easy to miss since they only show
     up once you're already looking at a comp row) and at /favoris/ itself. */
  .page-header-with-promo { display: flex; justify-content: space-between; align-items: flex-start; gap: 20px; flex-wrap: wrap; }
  .page-header-with-promo > div:first-child { flex: 1; min-width: 260px; }
  .favorites-promo { flex: none; display: flex; flex-direction: column; gap: 10px; background: var(--row); border: 1px solid var(--border-bright); padding: 14px 18px; min-width: 220px; }
  .favorites-promo-hint { display: flex; align-items: center; gap: 8px; font-size: 12.5px; color: var(--text-dim); }
  .favorites-promo-hint svg { width: 14px; height: 14px; fill: var(--gold); flex: none; }
  .favorites-promo-button { align-self: flex-start; background: var(--magenta); color: #fff; font-family: 'Space Mono', monospace; font-size: 11.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; padding: 8px 16px; transition: background .12s ease; }
  .favorites-promo-button:hover { background: var(--cyan); color: #100b26; }
  @media (max-width: 720px) { .favorites-promo { width: 100%; } }

  /* ---------- /league/ -- real Riot LoL profile lookup (lol-worker).
     This is a straight visual port of the BrokenMeta League concept
     Artifact -- same class names on purpose (checked against the rest of
     this stylesheet for collisions: none), so the real page reads as the
     SAME product as the concept, not a simplified stand-in. Only the data
     source changed: league.js fills these from real worker JSON instead
     of the Artifact's seeded mock generator. Two sections keep an "en
     développement" badge because Riot's API genuinely can't back them
     (per-game LP history, pings/chat) -- see league.js. */
  .player-avatar img { width: 100%; height: 100%; object-fit: cover; }
  .league-dev-badge { display: inline-flex; align-items: center; gap: 6px; font-family: 'Space Mono', monospace; font-size: 9.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: var(--gold); background: rgba(255,194,60,0.1); border: 1px solid rgba(255,194,60,0.4); padding: 4px 9px; margin-bottom: 10px; }
  .league-dev-badge .dot { width: 6px; height: 6px; border-radius: 50%; background: var(--gold); flex: none; }
  /* Bandeau "en partie" -- Spectator-V5, voir buildLiveGameHtml(). Même
     .scoreboard-grid/-team/-row que le détail d'une partie terminée. */
  .live-game-banner { background: var(--row); border: 1px solid var(--good); padding: 14px 16px; margin: 4px 0 12px; }
  .live-game-header { display: flex; align-items: center; gap: 8px; font-family: 'Space Mono', monospace; font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--good); margin-bottom: 12px; }
  .live-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--good); flex: none; animation: liveDotPulse 1.4s ease-in-out infinite; }
  @keyframes liveDotPulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }
  @media (prefers-reduced-motion: reduce) { .live-dot { animation: none; } }
  .live-game-bans { margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--border); display: flex; flex-direction: column; gap: 6px; }
  .live-game-bans-label { font-family: 'Space Mono', monospace; font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-faint); }
  .live-game-bans-row { display: flex; gap: 6px; flex-wrap: wrap; min-height: 26px; align-items: center; }
  .live-game-bans-row .champ-portrait { width: 26px; height: 26px; font-size: 9px; filter: grayscale(0.6); opacity: 0.85; position: relative; }
  .live-game-bans-row .champ-portrait::after { content: ""; position: absolute; inset: 0; background: linear-gradient(45deg, transparent 46%, var(--warn) 48%, var(--warn) 52%, transparent 54%); }
  .live-game-bans-empty { font-size: 11.5px; color: var(--text-faint); }
  /* Tier List champions LoL -- réutilise la forme de .lb-tier-tag (TFT)
     mais avec ses propres 4 couleurs S/A/B/C plutôt que de détourner les
     couleurs Challenger/Grandmaster/Master (sémantiquement différent). */
  .lol-tier-tag { display: inline-block; min-width: 22px; padding: 3px 7px; font-family: 'Space Mono', monospace; font-size: 11px; font-weight: 700; text-align: center; border: 1px solid; }
  .lol-tier-tag[data-tier="S"] { border-color: var(--gold); color: var(--gold); background: rgba(255,194,60,0.12); }
  .lol-tier-tag[data-tier="A"] { border-color: var(--magenta); color: var(--magenta); background: rgba(215,38,56,0.1); }
  .lol-tier-tag[data-tier="B"] { border-color: var(--cyan); color: var(--cyan); background: rgba(240,231,216,0.1); }
  .lol-tier-tag[data-tier="C"] { border-color: var(--border-bright); color: var(--text-faint); }

  /* /league/tier-list/<bracket>/ -- a real link per elo bracket (own URL,
     own page) rather than a client-side toggle, since each bracket is its
     own indexable page with its own H1/title -- plain nav-style buttons,
     not the radio-tab trick below (that's for panels on the SAME page). */
  .lol-elo-switcher { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 22px; }
  .lol-elo-btn { font-family: 'Space Mono', monospace; font-size: 11.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; padding: 8px 16px; background: var(--row); border: 1px solid var(--border); color: var(--text-dim); text-decoration: none; transition: border-color .12s ease, color .12s ease; }
  .lol-elo-btn:hover { border-color: var(--border-bright); color: var(--cream); }
  .lol-elo-btn[data-active="true"] { border-color: var(--cyan); color: var(--cyan); background: var(--row-hover); }

  /* /league/tier-list/ -- role switcher as icon-on-top buttons instead of
     stacking all five role tables one under another. Pure CSS (:has()),
     no JS: a hidden radio per role + a <label> button, panels shown via
     :has(#role-X:checked) so this still works if a viewer's JS is off. */
  .lol-role-tab-input { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0,0,0,0); white-space: nowrap; border: 0; }
  .lol-role-tab-buttons { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 26px; }
  .lol-role-tab-btn {
    display: flex; flex-direction: column; align-items: center; gap: 8px;
    flex: 1; min-width: 84px; padding: 16px 10px;
    background: var(--row); border: 1px solid var(--border);
    color: var(--text-dim); cursor: pointer;
    transition: border-color .12s ease, color .12s ease, background .12s ease;
  }
  .lol-role-tab-btn svg { width: 26px; height: 26px; flex: none; }
  .lol-role-tab-btn span { font-family: 'Space Mono', monospace; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; }
  .lol-role-tab-btn:hover { border-color: var(--border-bright); color: var(--cream); }
  .lol-role-tab-input:checked + .lol-role-tab-btn { border-color: var(--cyan); background: var(--row-hover); color: var(--cream); }
  .lol-role-tab-input:focus-visible + .lol-role-tab-btn { outline: 2px solid var(--cyan); outline-offset: 2px; }
  .lol-role-tab-panel { display: none; }
  .lol-role-tabs:has(#role-top:checked) .lol-role-tab-panel[data-role="top"],
  .lol-role-tabs:has(#role-jungle:checked) .lol-role-tab-panel[data-role="jungle"],
  .lol-role-tabs:has(#role-mid:checked) .lol-role-tab-panel[data-role="mid"],
  .lol-role-tabs:has(#role-adc:checked) .lol-role-tab-panel[data-role="adc"],
  .lol-role-tabs:has(#role-support:checked) .lol-role-tab-panel[data-role="support"] { display: block; }
  @media (max-width: 560px) {
    .lol-role-tab-buttons { gap: 6px; }
    .lol-role-tab-btn { min-width: 0; flex-basis: 0; padding: 10px 4px; }
    .lol-role-tab-btn svg { width: 22px; height: 22px; }
    .lol-role-tab-btn span { font-size: 8.5px; }
  }

  /* Glossaire LoL -- fiches objet/champion (Data Dragon, voir
     fetch_lol_glossary_data). Ce sont les mêmes gabarits/classes .fiche-*,
     .pill*, .item-fiche-*, .champ-fiche-*, .item-composition-* que le
     glossaire TFT (item_fiche_header etc.) -- seules les règles ci-dessous
     sont nouvelles (spécifiques à ce contenu). */
  .item-fiche-desc mainText, .item-fiche-desc rules { display: block; }
  .item-fiche-desc attention { color: var(--gold); font-weight: 700; font-family: 'Space Mono', monospace; }
  .item-fiche-desc passive, .item-fiche-desc active { display: inline-block; color: var(--cyan); font-weight: 700; text-transform: uppercase; font-size: 11px; letter-spacing: 0.03em; margin-top: 4px; }
  .item-fiche-desc physicaldamage { color: var(--warn); }
  .item-fiche-desc magicdamage { color: #b98bff; }
  .item-fiche-desc truedamage, .item-fiche-desc scalelevel { color: var(--text-dim); }
  .item-fiche-desc scalearmor, .item-fiche-desc scalemr, .item-fiche-desc speed, .item-fiche-desc healing, .item-fiche-desc shield { color: var(--good); }
  .lol-diff-grid { display: flex; flex-direction: column; gap: 10px; max-width: 420px; }
  .lol-diff-row { display: grid; grid-template-columns: 90px 1fr 40px; align-items: center; gap: 12px; font-size: 12.5px; color: var(--text-dim); }
  .lol-diff-bar { height: 8px; background: var(--row); border: 1px solid var(--border-bright); overflow: hidden; }
  .lol-diff-fill { height: 100%; background: var(--magenta); }
  .lol-diff-row b { text-align: right; color: var(--cream); }
  .lol-ability-list { display: flex; flex-direction: column; gap: 14px; margin-bottom: 22px; }
  .lol-ability-row { display: flex; gap: 14px; align-items: flex-start; }
  .lol-ability-icon { width: 48px; height: 48px; flex: none; border: 2px solid var(--border-bright); }
  .lol-ability-body { flex: 1; min-width: 0; }
  .lol-ability-name { display: flex; align-items: center; gap: 8px; font-weight: 600; font-size: 14px; margin-bottom: 3px; }
  .lol-ability-key { flex: none; min-width: 20px; height: 20px; padding: 0 5px; display: inline-flex; align-items: center; justify-content: center; background: var(--magenta); color: #fff; font-family: 'Space Mono', monospace; font-size: 10.5px; font-weight: 700; text-transform: uppercase; }
  .lol-ability-desc { font-size: 13px; line-height: 1.6; color: var(--text-dim); }
  .lol-ability-meta { display: flex; flex-wrap: wrap; gap: 4px 14px; margin-top: 6px; font-size: 11px; color: var(--text-faint); }
  .lol-ability-meta b { color: var(--cream); }
  /* Glossaire runes+sorts -- une seule page, sections par arbre (5) puis
     sorts d'invocateur, pas de fiche par entrée (l'effet court tient déjà
     entièrement sur la grille, inutile d'ajouter un niveau de clic). */
  .lol-rune-tree { margin-bottom: 26px; }
  .lol-rune-tree-header { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }
  .lol-rune-tree-header img { width: 32px; height: 32px; }
  .lol-rune-tree-header h3 { font-family: 'Cal Sans', sans-serif; font-size: 16px; font-weight: 400; margin: 0; }
  .lol-rune-row { display: flex; flex-wrap: wrap; gap: 14px; margin-bottom: 12px; padding-bottom: 12px; border-bottom: 1px solid var(--border); }
  .lol-rune-row:last-child { border-bottom: none; }
  .lol-rune-cell { display: flex; gap: 8px; align-items: flex-start; width: 220px; flex: none; }
  .lol-rune-cell img { width: 32px; height: 32px; border-radius: 50%; background: #100b26; flex: none; }
  .lol-rune-cell .lol-rune-name { font-weight: 600; font-size: 12.5px; margin-bottom: 2px; }
  .lol-rune-cell .lol-rune-desc { font-size: 11px; color: var(--text-faint); line-height: 1.4; }
  /* Patch notes League -- une ligne détaillée par champion/objet/rune
     touché (icône réelle + toutes les valeurs avant -> après), pas juste
     un résumé en prose. Mêmes tokens --good/--warn que .patch-balance-*
     (TFT) pour "buff"/"nerf", + un 3e état "adjust" (changement mixte). */
  .lol-patch-change-list { display: flex; flex-direction: column; gap: 4px; margin: 14px 0; border-top: 1px solid var(--border); }
  .lol-patch-change-row { display: flex; gap: 12px; padding: 12px 0; border-bottom: 1px solid var(--border); }
  .lol-patch-change-icon { width: 36px; height: 36px; flex: none; border: 1px solid var(--border-bright); object-fit: cover; }
  .lol-patch-change-icon-none { background: var(--row); }
  .lol-patch-change-body { flex: 1; min-width: 0; }
  .lol-patch-change-name-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 4px; }
  .lol-patch-change-name { font-weight: 600; font-size: 13.5px; color: var(--cream); text-decoration: none; }
  a.lol-patch-change-name:hover { color: var(--cyan); text-decoration: underline; }
  .lol-patch-status-tag { font-family: 'Space Mono', monospace; font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; padding: 2px 7px; border: 1px solid; }
  .lol-patch-status-tag[data-status="buff"] { color: var(--good); border-color: var(--good); }
  .lol-patch-status-tag[data-status="nerf"] { color: var(--warn); border-color: var(--warn); }
  .lol-patch-status-tag[data-status="adjust"] { color: var(--text-faint); border-color: var(--border-bright); }
  .lol-patch-change-lines { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 3px; }
  .lol-patch-change-lines li { font-size: 12px; line-height: 1.5; color: var(--text-dim); }
  .lol-patch-change-lines li::before { content: "· "; color: var(--text-faint); }
  /* Un composant de base (ex: Bottes de vitesse) peut se transformer en
     une dizaine d'objets différents -- .item-composition-row n'a pas
     besoin de retour à la ligne côté TFT (recette à 2-3 composants max,
     jamais assez pour déborder) mais en a besoin ici pour "Se transforme
     en" côté LoL ; sans effet quand le contenu tient déjà sur une ligne. */
  .item-composition-row { flex-wrap: wrap; row-gap: 10px; }

  /* Une seule carte, deux colonnes -- rang + historique dans le même
     panneau, comme op.gg, pas deux blocs séparés. */
  .profile-card { display: flex; background: var(--row); border: 1px solid var(--border-bright); position: relative; align-items: stretch; margin-top: 4px; }
  .profile-sidebar { width: 220px; flex: none; padding: 20px 18px; text-align: center; border-right: 1px solid var(--border); display: flex; flex-direction: column; align-items: center; }
  .profile-id { font-weight: 600; font-size: 15px; align-self: flex-start; margin-bottom: 10px; }
  .profile-id .tag { color: var(--text-faint); font-weight: 400; }
  /* Les emblèmes de rang de CommunityDragon sont des bannières 16:9 avec
     un très gros cadre transparent autour du blason (vérifié pixel par
     pixel : le blason n'occupe qu'environ 15-25% de la largeur et 16-33%
     de la hauteur du fichier selon le palier) -- avec object-fit:contain
     dans un cadre carré, le blason réel finissait minuscule (~20% de large
     x ~17% de haut) malgré un cadre de 112px, d'où le retour "image trop
     petite". object-fit:cover + un zoom recentré compense : cover
     supprime déjà le vide latéral, et scale(1.8) est calibré sous la
     marge de sécurité la plus stricte des 10 paliers testés (Challenger,
     zoom max sans rogner le blason ~2.28) pour ne jamais couper l'icône
     d'aucun rang. */
  .rank-emblem-wrap { width: 112px; height: 112px; overflow: hidden; }
  .rank-emblem { width: 100%; height: 100%; object-fit: cover; transform: scale(1.8); }
  .rank-tier-name { font-family: 'Cal Sans', sans-serif; font-size: 16px; margin-top: 4px; }
  .rank-lp { font-size: 12.5px; color: var(--gold); margin-top: 2px; }
  .rank-ring-wrap { position: relative; width: 80px; height: 80px; margin: 16px 0 6px; }
  .rank-ring { width: 100%; height: 100%; }
  .rank-ring-label { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; }
  .rank-ring-pct { font-family: 'Space Mono', monospace; font-weight: 700; font-size: 16px; }
  .rank-ring-sub { font-size: 10px; color: var(--text-faint); }
  .rank-record { font-size: 11.5px; color: var(--text-faint); }
  .sidebar-divider { width: 100%; height: 1px; background: var(--border); margin: 16px 0 12px; }
  .sidebar-subtitle { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-faint); align-self: flex-start; margin-bottom: 8px; }
  .most-played-list { display: flex; flex-direction: column; gap: 6px; width: 100%; }
  .most-played-row { display: flex; align-items: center; gap: 8px; font-size: 12px; }
  .most-played-row .champ-portrait { width: 26px; height: 26px; font-size: 9px; flex: none; }
  .most-played-name { flex: 1; min-width: 0; text-align: left; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .most-played-wr { font-family: 'Space Mono', monospace; font-weight: 700; font-size: 11.5px; flex: none; }
  .most-played-wr.good, .duo-partner-wr.good, .role-stat-wr.good { color: var(--good); }
  .most-played-wr.warn, .duo-partner-wr.warn, .role-stat-wr.warn { color: var(--warn); }
  .most-played-kda { font-size: 10px; color: var(--text-faint); flex: none; width: 52px; text-align: right; }
  .see-all-champs-btn { background: none; border: none; color: var(--cyan); font-size: 11.5px; cursor: pointer; padding: 8px 0 0; align-self: flex-start; }
  .see-all-champs-btn:hover { color: var(--cream); text-decoration: underline; }
  .duo-partner-list { display: flex; flex-direction: column; gap: 10px; width: 100%; margin-top: 4px; }
  .duo-partner-row { display: flex; align-items: flex-start; gap: 8px; }
  .duo-partner-row .champ-portrait { width: 28px; height: 28px; font-size: 9.5px; flex: none; margin-top: 1px; }
  .duo-partner-info { flex: 1; min-width: 0; text-align: left; }
  .duo-partner-name { font-weight: 600; font-size: 12.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .duo-partner-name .tag { font-weight: 400; color: var(--text-faint); font-size: 11px; }
  .duo-partner-meta { font-size: 10.5px; color: var(--text-faint); margin-top: 1px; }
  .duo-partner-stats { flex: none; text-align: right; }
  .duo-partner-wr { font-family: 'Space Mono', monospace; font-weight: 700; font-size: 12.5px; }
  .duo-partner-record { font-size: 10px; color: var(--text-faint); margin-top: 1px; white-space: nowrap; }
  .flex-rank-row { width: 100%; display: flex; flex-direction: column; align-items: flex-start; gap: 4px; }
  .flex-rank-value { font-size: 12.5px; color: var(--text-dim); }
  .flex-rank-value .mono { color: var(--gold); }
  .recent-form { font-size: 11px; color: var(--text-dim); margin-top: 4px; }

  .profile-main { flex: 1; min-width: 0; }
  .profile-main-tabs { display: flex; gap: 4px; padding: 10px 16px; border-bottom: 1px solid var(--border); }
  .profile-main-tab { background: none; border: none; color: var(--text-faint); font-family: 'Space Mono', monospace; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; padding: 6px 12px; cursor: pointer; }
  .profile-main-tab[data-active="true"] { color: var(--cream); background: var(--row-hover); }
  .queue-filter-bar { display: flex; gap: 4px; flex-wrap: wrap; padding: 10px 16px; border-bottom: 1px solid var(--border); }
  .queue-filter-btn { background: none; border: none; color: var(--text-faint); font-size: 12px; font-weight: 600; padding: 5px 10px; cursor: pointer; }
  .queue-filter-btn[data-active="true"] { color: var(--cyan); }
  .queue-filter-btn:hover:not([data-active="true"]) { color: var(--cream); }

  .champions-table-head { display: flex; align-items: center; gap: 10px; padding: 10px 16px; border-bottom: 1px solid var(--border); flex-wrap: wrap; }
  .season-badge { background: var(--row-hover); border: 1px solid var(--border-bright); color: var(--cream); font-size: 11px; font-weight: 700; padding: 4px 10px; }
  .champions-queue-tabs, .stats-queue-tabs { display: flex; gap: 4px; }
  .champions-queue-tab, .stats-queue-tab { background: none; border: none; color: var(--text-faint); font-size: 12px; font-weight: 600; padding: 5px 10px; cursor: pointer; }
  .champions-queue-tab[data-active="true"], .stats-queue-tab[data-active="true"] { color: var(--cyan); }
  .champions-queue-tab:hover:not([data-active="true"]), .stats-queue-tab:hover:not([data-active="true"]) { color: var(--cream); }
  .stats-queue-tabs { border-bottom: 1px solid var(--border); margin: -18px -16px 4px; padding: 0 12px; }
  .stats-queue-tab { padding: 10px 10px; }
  .champions-table-scroll { overflow-x: auto; }
  .champions-table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  .champions-table th { text-align: left; font-family: 'Space Mono', monospace; font-size: 10px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--text-faint); padding: 8px 16px; border-bottom: 1px solid var(--border); font-weight: 700; }
  .champions-table th.num, .champions-table td.num { text-align: right; }
  .champions-table td { padding: 8px 16px; border-bottom: 1px solid var(--border); }
  .champions-table tr:last-child td { border-bottom: none; }
  .champions-table .champ-cell { display: flex; align-items: center; gap: 8px; font-weight: 600; }
  .champions-table .champ-cell .champ-portrait { width: 26px; height: 26px; font-size: 9px; }

  /* Onglet Statistiques. */
  .stats-section { padding: 18px 16px; border-bottom: 1px solid var(--border); }
  .stats-section:last-child { border-bottom: none; }
  .stats-block-title { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-faint); margin-bottom: 16px; }
  .stats-block-title-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 18px; flex-wrap: wrap; }
  .role-stats-list { display: flex; flex-direction: column; gap: 12px; }
  .role-stat-row { display: flex; align-items: center; gap: 12px; }
  .role-stat-role { display: flex; align-items: center; gap: 7px; width: 84px; flex: none; font-size: 12.5px; font-weight: 600; }
  .role-stat-role svg { width: 15px; height: 15px; color: var(--text-faint); flex: none; }
  .role-stat-bar-track { flex: 1; height: 8px; background: var(--bg-2); border: 1px solid var(--border); overflow: hidden; }
  .role-stat-bar-fill { height: 100%; background: linear-gradient(90deg, var(--magenta), var(--cyan)); }
  .role-stat-games { width: 74px; flex: none; text-align: right; font-size: 11px; color: var(--text-faint); }
  .role-stat-wr { width: 48px; flex: none; text-align: right; font-family: 'Space Mono', monospace; font-weight: 700; font-size: 12.5px; }
  .stats-compare-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 18px; }
  .stats-compare-card { background: var(--bg-2); border: 1px solid var(--border-bright); padding: 14px 16px; }
  .stats-compare-label { font-size: 11px; color: var(--text-faint); text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 12px; }
  .stats-compare-row { display: flex; align-items: center; gap: 8px; margin-bottom: 7px; }
  .stats-compare-name { width: 40px; flex: none; font-size: 11px; color: var(--text-dim); }
  .stats-compare-track { flex: 1; height: 9px; background: var(--row); border: 1px solid var(--border); }
  .stats-compare-fill { height: 100%; }
  .stats-compare-fill.you { background: var(--cyan); }
  .stats-compare-fill.rank { background: var(--text-faint); }
  .stats-compare-value { width: 52px; flex: none; text-align: right; font-size: 11.5px; }
  .stats-compare-diff { font-size: 11px; margin-top: 4px; font-weight: 600; }
  .stats-compare-diff.good { color: var(--good); }
  .stats-compare-diff.warn { color: var(--warn); }

  .stats-top-champs { display: flex; gap: 12px; flex-wrap: wrap; }
  .stats-top-champ-card { flex: 1; min-width: 170px; display: flex; align-items: center; gap: 10px; background: var(--bg-2); border: 1px solid var(--border-bright); padding: 12px 14px; position: relative; }
  .stats-top-champ-rank { position: absolute; top: 6px; right: 8px; font-family: 'Space Mono', monospace; font-size: 10px; font-weight: 700; color: var(--text-faint); }
  .stats-top-champ-card .champ-portrait { width: 38px; height: 38px; font-size: 12px; flex: none; }
  .stats-top-champ-info { flex: 1; min-width: 0; }
  .stats-top-champ-name { font-weight: 600; font-size: 13px; }
  .stats-top-champ-sub { font-size: 10.5px; color: var(--text-faint); margin-top: 2px; }
  .stats-top-champ-sub .good { color: var(--good); }
  .stats-top-champ-sub .warn { color: var(--warn); }
  .stats-top-champ-kda { text-align: right; font-weight: 700; font-size: 15px; color: var(--gold); flex: none; }
  .stats-top-champ-kda span { display: block; font-size: 9px; font-weight: 400; color: var(--text-faint); text-transform: uppercase; letter-spacing: 0.04em; }

  .lp-chart-card { background: var(--bg-2); border: 1px solid var(--border-bright); padding: 16px; }
  .lp-chart-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin-bottom: 10px; flex-wrap: wrap; }
  .lp-chart-total { font-family: 'Space Mono', monospace; font-weight: 700; font-size: 16px; }
  .lp-chart-total.good { color: var(--good); }
  .lp-chart-total.warn { color: var(--warn); }
  .lp-chart-svg { display: block; width: 100%; height: 170px; }
  .lp-chart-zero { stroke: var(--border-bright); stroke-width: 1; stroke-dasharray: 4 4; }
  .lp-chart-area { fill: rgba(240,231,216, 0.12); stroke: none; }
  .lp-chart-line { fill: none; stroke: var(--cyan); stroke-width: 2.5; stroke-linejoin: round; stroke-linecap: round; }
  .lp-chart-dot { fill: var(--cyan); stroke: var(--bg-2); stroke-width: 2; }
  @media (prefers-reduced-motion: no-preference) {
    .lp-chart-line { stroke-dasharray: 1; stroke-dashoffset: 1; animation: bm-draw 1.4s cubic-bezier(.16,1,.3,1) forwards; }
    .lp-chart-area { opacity: 0; animation: bm-fade 1s ease-out .5s forwards; }
    .lp-chart-dot { transform-box: fill-box; transform-origin: center; opacity: 0; animation: bm-pop .5s cubic-bezier(.34,1.56,.64,1) 1.1s forwards; }
  }

  .stats-comms-grid { display: grid; grid-template-columns: 150px 1fr; gap: 24px; align-items: center; }
  .stats-comms-msg { background: var(--bg-2); border: 1px solid var(--border-bright); padding: 18px 10px; text-align: center; }
  .stats-comms-msg-value { font-size: 28px; }
  .stats-comms-msg-label { font-size: 10.5px; color: var(--text-faint); text-transform: uppercase; letter-spacing: 0.04em; margin-top: 4px; }
  .comms-ping-list { display: flex; flex-direction: column; gap: 10px; }
  .comms-ping-row { display: flex; align-items: center; gap: 12px; }
  .comms-ping-label { width: 130px; flex: none; font-size: 12px; color: var(--text-dim); }
  .comms-ping-bar-track { flex: 1; height: 8px; background: var(--row); border: 1px solid var(--border); }
  .comms-ping-bar-fill { height: 100%; background: var(--magenta); }
  .comms-ping-value { width: 70px; flex: none; text-align: right; font-size: 11px; color: var(--text-faint); }
  @media (max-width: 640px) { .stats-comms-grid { grid-template-columns: 1fr; } .comms-ping-label { width: 110px; } }

  .activity-toggle { display: flex; align-items: center; gap: 8px; font-size: 11px; color: var(--text-faint); cursor: pointer; user-select: none; }
  .activity-toggle input { display: none; }
  .activity-toggle-slider { width: 34px; height: 18px; flex: none; background: var(--row); border: 1px solid var(--border-bright); border-radius: 20px; position: relative; transition: background .15s ease, border-color .15s ease; }
  .activity-toggle-slider::after { content: ''; position: absolute; top: 1px; left: 1px; width: 14px; height: 14px; border-radius: 50%; background: var(--text-faint); transition: transform .15s ease, background .15s ease; }
  .activity-toggle input:checked + .activity-toggle-slider { background: var(--cyan); border-color: var(--cyan); }
  .activity-toggle input:checked + .activity-toggle-slider::after { transform: translateX(16px); background: #100b26; }
  .activity-subtitle { display: flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 600; color: var(--text-dim); margin-bottom: 12px; }
  .info-hint { display: inline-flex; align-items: center; justify-content: center; width: 14px; height: 14px; border-radius: 50%; border: 1px solid var(--text-faint); color: var(--text-faint); font-size: 9px; cursor: help; flex: none; }
  .weekday-chart { display: flex; align-items: flex-end; gap: 10px; height: 170px; padding-top: 6px; }
  .weekday-chart[data-bm-mounted] { display: block; height: auto; }
  .stats-radar:not([data-bm-mounted]) { display: none; }
  .lol-compare-legend { display: flex; justify-content: center; gap: 22px; font-family: 'Space Mono', monospace; font-size: 12px; margin: -6px 0 18px; }
  .lol-duel-list { display: flex; flex-direction: column; gap: 8px; }
  .lol-duel-win { color: var(--good); font-weight: 700; }
  .metascope-search-button:disabled { opacity: .55; cursor: not-allowed; }
  .kpi-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px; }
  @media (max-width: 640px) { .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } .kpi-value { font-size: 18px; } .mastery-row { grid-template-columns: 30px 1fr 52px 70px; } .mastery-bar-track { display: none; } }
  .kpi-tile { background: var(--bg-2); border: 1px solid var(--border); padding: 12px 14px; min-width: 0; }
  .kpi-label { font-family: 'Space Mono', monospace; font-size: 9.5px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-faint); }
  .kpi-value { font-size: 20px; font-weight: 700; margin-top: 6px; color: var(--cream); font-variant-numeric: tabular-nums; }
  .kpi-value.accent { color: var(--magenta); }
  .kpi-value.good { color: var(--good); }
  .kpi-value.warn { color: var(--warn); }
  .kpi-sub { font-size: 11px; color: var(--text-dim); margin-top: 3px; }
  .kpi-sub .dim { color: var(--text-faint); }
  .kpi-sub .good { color: var(--good); font-weight: 700; }
  .kpi-sub .warn { color: var(--warn); font-weight: 700; }
  .mastery-list { display: flex; flex-direction: column; gap: 8px; }
  .mastery-row { display: grid; grid-template-columns: 30px minmax(70px, 130px) 56px 1fr 92px; align-items: center; gap: 10px; }
  .mastery-name { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .mastery-level, .mastery-pts { font-size: 11px; color: var(--text-dim); }
  .mastery-pts { text-align: right; }
  .mastery-bar-track { height: 6px; background: var(--bg-2); border: 1px solid var(--border); }
  .mastery-bar-fill { height: 100%; background: linear-gradient(90deg, var(--magenta), var(--cream)); }
  .scoreboard-dpm { width: 56px; text-align: right; font-size: 10px; }
  .match-dpm { width: 58px; }
  @media (max-width: 1000px) { .match-dpm { display: none; } }
  .match-queue { display: none; }
  @media (prefers-reduced-motion: no-preference) { .mastery-bar-fill { animation: bm-reveal .9s cubic-bezier(.16,1,.3,1) both; } }
  .stats-radar { display: flex; justify-content: center; margin: 4px 0 18px; }
  .rank-ring-wrap[data-bm-mounted] { width: 112px; height: 96px; margin-left: -16px; }
  @keyframes bm-reveal { from { clip-path: inset(0 100% 0 0); } to { clip-path: inset(0 0 0 0); } }
  @keyframes bm-grow { from { transform: scaleY(0); } to { transform: scaleY(1); } }
  @media (prefers-reduced-motion: no-preference) {
    .role-stat-bar-fill, .stats-compare-fill, .comms-ping-bar-fill, .lol-diff-fill { animation: bm-reveal .9s cubic-bezier(.16,1,.3,1) both; }
    .role-stat-row:nth-child(2) .role-stat-bar-fill, .stats-compare-row:nth-child(2) .stats-compare-fill, .comms-ping-row:nth-child(2) .comms-ping-bar-fill { animation-delay: .08s; }
    .role-stat-row:nth-child(3) .role-stat-bar-fill, .stats-compare-row:nth-child(3) .stats-compare-fill, .comms-ping-row:nth-child(3) .comms-ping-bar-fill { animation-delay: .16s; }
    .role-stat-row:nth-child(4) .role-stat-bar-fill { animation-delay: .24s; }
    .role-stat-row:nth-child(5) .role-stat-bar-fill { animation-delay: .32s; }
    .weekday-bar-fill { transform-origin: bottom; animation: bm-grow .8s cubic-bezier(.16,1,.3,1) both; }
  }
  .weekday-bar-col { flex: 1; display: flex; flex-direction: column; align-items: center; height: 100%; }
  .weekday-bar-value { font-size: 11px; color: var(--text-faint); margin-bottom: 6px; }
  .weekday-bar-track { flex: 1; width: 100%; max-width: 34px; background: var(--bg-2); border: 1px solid var(--border); display: flex; align-items: flex-end; overflow: hidden; }
  .weekday-bar-fill { width: 100%; transition: height .2s ease; }
  .weekday-bar-fill.good { background: var(--cyan); }
  .weekday-bar-fill.warn { background: var(--warn); }
  .weekday-bar-label { font-size: 11px; color: var(--text-faint); margin-top: 8px; font-weight: 600; }
  .weekday-bar-label.sam { color: var(--cyan); }
  .weekday-bar-label.dim { color: var(--warn); }
  .hourly-list { max-height: 224px; overflow-y: auto; border-top: 1px solid var(--border); scrollbar-width: thin; scrollbar-color: var(--border-bright) transparent; }
  .hourly-list::-webkit-scrollbar { width: 8px; }
  .hourly-list::-webkit-scrollbar-track { background: transparent; }
  .hourly-list::-webkit-scrollbar-thumb { background: var(--border-bright); border-radius: 4px; }
  .hourly-row { display: flex; align-items: center; gap: 12px; padding: 8px 4px; border-bottom: 1px solid var(--border); }
  .hourly-row:last-child { border-bottom: none; }
  .hourly-time { width: 52px; flex: none; font-size: 12px; color: var(--text-dim); }
  .hourly-badge { flex: none; width: 64px; text-align: center; font-size: 11px; font-weight: 700; padding: 4px 6px; color: var(--cream); background: var(--gray, var(--text-faint)); }
  .hourly-badge.good { background: var(--cyan); color: #100b26; }
  .hourly-badge.warn { background: var(--warn); }
  .hourly-wr { margin-left: auto; font-size: 12px; color: var(--text-dim); width: 44px; text-align: right; }

  /* Historique -- une ligne = 68px (loadout inline), cadre limité à 20
     lignes de haut, scroll dedans pour le reste. */
  .match-history-list { display: flex; flex-direction: column; max-height: calc(68px * 20 - 1px); overflow-y: auto; scrollbar-width: thin; scrollbar-color: var(--border-bright) transparent; }
  /* league.js toggles [hidden] to switch tabs -- without this,
     .match-history-list's own `display: flex` above beats the browser's
     built-in `[hidden] { display: none }` on specificity ties (same
     0-1-0 weight, and an author rule always wins over the UA sheet), so
     the history list stayed visible under the Champions/Stats tabs. Bug
     caught in local testing before this went live. */
  .match-history-list[hidden], #championsTableWrap[hidden], #statsTabWrap[hidden] { display: none; }
  .match-history-list::-webkit-scrollbar { width: 8px; }
  .match-history-list::-webkit-scrollbar-track { background: transparent; }
  .match-history-list::-webkit-scrollbar-thumb { background: var(--border-bright); border-radius: 4px; }
  .match-row { display: flex; align-items: center; gap: 14px; min-height: 68px; border-bottom: 1px solid var(--border); border-left: 3px solid var(--gray, var(--text-faint)); padding: 10px 16px; }
  .match-history-list > .match-row-wrap:last-child .match-row { border-bottom: none; }
  .match-row.win { border-left-color: var(--good); background: rgba(45,230,196,0.04); }
  .match-row.loss { border-left-color: var(--warn); background: rgba(255,84,112,0.04); }
  .match-result { font-family: 'Space Mono', monospace; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; width: 56px; flex: none; }
  .match-row.win .match-result { color: var(--good); }
  .match-row.loss .match-result { color: var(--warn); }
  .match-champ-block { display: flex; align-items: center; gap: 10px; flex: 1; min-width: 0; }
  .match-champ-block .champ-portrait { width: 32px; height: 32px; font-size: 11px; }
  .champ-portrait-wrap { position: relative; display: inline-flex; flex: none; }
  .champ-rune-badge { position: absolute; right: -3px; bottom: -3px; width: 16px; height: 16px; border-radius: 50%; background: #100b26; border: 2px solid var(--bg-2); object-fit: cover; }
  .match-champ-name { font-weight: 600; font-size: 13px; }
  .match-queue { font-size: 10.5px; color: var(--text-faint); margin-top: 1px; }
  .match-loadout { display: flex; align-items: center; gap: 8px; flex: none; }
  .match-loadout-items { display: grid; grid-template-columns: repeat(4, 20px); grid-auto-rows: 20px; gap: 3px; }
  .match-loadout-items .item-slot { width: 20px; height: 20px; }
  @media (max-width: 900px) { .match-loadout { display: none; } }
  .match-kda { text-align: center; flex: none; width: 84px; }
  .match-kda-v { font-family: 'Space Mono', monospace; font-weight: 700; font-size: 13px; }
  .match-kda-ratio { font-size: 10.5px; color: var(--text-faint); }
  .match-cs { text-align: center; flex: none; width: 74px; font-family: 'Space Mono', monospace; font-size: 11.5px; color: var(--text-dim); }
  .match-cs-l { font-size: 9.5px; color: var(--text-faint); text-transform: uppercase; letter-spacing: 0.04em; }
  .match-meta { text-align: right; flex: none; width: 84px; font-size: 10.5px; color: var(--text-faint); line-height: 1.5; }
  .match-expand-btn { background: none; border: none; color: var(--text-faint); cursor: pointer; flex: none; padding: 4px; display: flex; }
  .match-expand-btn svg { width: 16px; height: 16px; transition: transform .15s ease; }
  .match-expand-btn[aria-expanded="true"] svg { transform: rotate(180deg); }
  .match-expand-btn:hover { color: var(--cream); }
  .match-detail { padding: 14px 16px 16px; background: var(--bg-2); border-bottom: 1px solid var(--border); }
  /* Sorts + runes -- utilisés à la fois par le loadout inline de la ligne
     repliée (.match-loadout) et par le résumé du volet déplié
     (.match-summary-strip). Oublier ces deux règles laisse les vraies
     icônes (de vraies images, pas des <span> vides comme dans le mockup)
     s'afficher à leur taille native -- bug repéré en test local avant
     mise en ligne. */
  .spell-col { display: flex; flex-direction: column; gap: 3px; }
  .spell-icon { width: 22px; height: 22px; border-radius: 3px; border: 1px solid var(--border-bright); object-fit: cover; }
  .rune-icon { width: 22px; height: 22px; border-radius: 50%; background: #100b26; object-fit: cover; }
  .rune-icon.small { width: 16px; height: 16px; margin-left: 3px; }
  .match-summary-strip { display: flex; align-items: center; gap: 20px; flex-wrap: wrap; padding-bottom: 14px; margin-bottom: 14px; border-bottom: 1px solid var(--border); }
  .summary-badges { display: flex; gap: 6px; flex-wrap: wrap; }
  .perf-badge { font-size: 10.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.03em; padding: 4px 9px; background: var(--row); border: 1px solid var(--border-bright); color: var(--text-dim); }
  .perf-badge.medal { background: var(--gold); color: #100b26; border-color: var(--gold); }
  .summary-extra { display: flex; flex-direction: column; gap: 3px; font-size: 11px; color: var(--text-faint); margin-left: auto; }
  .summary-extra strong { color: var(--cream); }
  @media (max-width: 640px) { .summary-extra { margin-left: 0; } }
  .scoreboard-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
  .scoreboard-team-label { font-family: 'Space Mono', monospace; font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: var(--text-faint); margin-bottom: 8px; }
  .scoreboard-team.ally .scoreboard-team-label { color: var(--cyan); }
  .scoreboard-team.enemy .scoreboard-team-label { color: var(--warn); }
  .scoreboard-row { display: flex; align-items: center; gap: 8px; padding: 5px 0; font-size: 12px; }
  .scoreboard-row.is-self { background: rgba(255,201,77,0.08); border-radius: 2px; padding-left: 4px; }
  .scoreboard-row .champ-portrait { width: 24px; height: 24px; font-size: 8px; flex: none; }
  .scoreboard-name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .scoreboard-kda { flex: none; width: 56px; color: var(--text-dim); font-size: 11px; }
  .scoreboard-cs { flex: none; width: 54px; color: var(--text-dim); font-size: 11px; }
  .scoreboard-gold { flex: none; width: 40px; color: var(--gold); font-size: 11px; }
  .scoreboard-items { display: flex; gap: 2px; flex: none; }
  .item-slot { width: 16px; height: 16px; background: var(--row); border: 1px solid var(--border-bright); flex: none; object-fit: cover; cursor: help; }
  @media (max-width: 640px) { .scoreboard-grid { grid-template-columns: 1fr; } .scoreboard-kda, .scoreboard-cs, .scoreboard-gold { display: none; } }

  .champ-portrait { width: 40px; height: 40px; flex: none; border-radius: 50%; background: linear-gradient(135deg, var(--row-hover), var(--bg-2)); border: 1.5px solid var(--border-bright); display: flex; align-items: center; justify-content: center; font-family: 'Cal Sans', sans-serif; font-size: 13px; color: var(--text-dim); overflow: hidden; }
  .champ-portrait img { width: 100%; height: 100%; object-fit: cover; }
  .champ-role-icon { width: 15px; height: 15px; color: var(--text-faint); flex: none; }

  @media (max-width: 720px) {
    .profile-card { flex-direction: column; }
    .profile-sidebar { width: 100%; border-right: none; border-bottom: 1px solid var(--border); flex-direction: row; flex-wrap: wrap; text-align: left; }
    .profile-id { width: 100%; }
    .most-played-list { width: auto; flex: 1; min-width: 140px; }
    .match-row { flex-wrap: wrap; }
    .match-kda, .match-cs, .match-meta { width: auto; }
  }
"""
    css += "\n" + (ROOT / "theme_arcane.css").read_text(encoding="utf-8")   # "arcane" theme, last so it wins; remove this line for the previous look
    css += "\n" + (ROOT / "theme_tft.css").read_text(encoding="utf-8")   # TFT war-table layer, after arcane; remove this line to drop it
    (DIST / "assets" / "css" / "style.css").write_text(css, encoding="utf-8")
    if (ROOT / "wowsims_web").exists():      # WoWSims Forever engine for the browser (site_build/wowsims_rank/package_web.py): lib.wasm.gz, wasm_exec.js, presets
        shutil.copytree(ROOT / "wowsims_web", DIST / "assets" / "wowsims", dirs_exist_ok=True)
    for _pcss in (ROOT / "css").glob("*.css"):         # per-page stylesheets (the transmog simulator): not part of style.css, so editing one re-versions only its page
        shutil.copy(_pcss, DIST / "assets" / "css" / _pcss.name)

    # Real brand assets (PROJECT/logo/) -- the "coupon icon" mark
    # (logo/couponicone clair|sombre carre.svg) replaced the old sword as
    # THE brand logo everywhere, each variant picked for the background it
    # actually sits on:
    # - logo-mark.svg: the CLAIR (white) variant, in the header next to the
    #   wordmark on the site's own dark top bar -- the site is always dark,
    #   never adapts to a light host theme, so no need for a switching copy
    #   here.
    # - favicon.svg: both variants merged into one file (favicon-auto.svg)
    #   with prefers-color-scheme picking sombre (navy) by default and
    #   clair (white) when the browser/OS is in dark mode -- modern
    #   browsers apply that media query inside an SVG favicon, so the tab
    #   icon adapts on its own in both directions from one file.
    # - favicon-google.png: Google Search does NOT support SVG favicons and
    #   does not re-render per visitor's own theme -- it crawls and caches
    #   one static image. Sourced from the SOMBRE (navy) variant since a
    #   SERP is normally a light background; rasterized once via
    #   rasterize_favicon.py (Cairo/rsvg isn't installed locally, so that
    #   script renders through a headless canvas instead -- see its
    #   comment) rather than at every build.
    LOGO_DIR = PROJECT / "logo"
    (DIST / "assets" / "img").mkdir(parents=True, exist_ok=True)
    shutil.copy(LOGO_DIR / "couponicone clair carre.svg", DIST / "assets" / "img" / "logo-mark.svg")
    shutil.copy(LOGO_DIR / "favicon-auto.svg", DIST / "favicon.svg")
    shutil.copy(LOGO_DIR / "favicon_google_only.png", DIST / "favicon-google.png")

    # PWA: installable "Add to Home Screen" support. icon-192/512.png reuse
    # the same circular badge as the favicon (logo_google_512.png -- see
    # above); icon-192.png is a pre-resized copy (pwa_icon_192.png) rather
    # than letting the browser downscale the 512 on the fly. manifest.webmanifest
    # and sw.js live at the DIST root (not under a lang prefix) since a
    # service worker's scope is its own directory -- putting it at root
    # covers the whole site, FR and /en/ alike, with one registration.
    shutil.copy(LOGO_DIR / "pwa_icon_192.png", DIST / "assets" / "img" / "icon-192.png")
    shutil.copy(LOGO_DIR / "logo_google_512.png", DIST / "assets" / "img" / "icon-512.png")
    # Game-switcher icons (topbar .game-toggle, 2026-09-30/10-02): all three are the user's own
    # provided art -- the official "World of Warcraft: Forever" badge (kept whole, shown a bit
    # taller than the two crests), and the TFT / LoL crests cropped to clean squares.
    shutil.copy(LOGO_DIR / "game-wow-forever-nav.png", DIST / "assets" / "img" / "game-wow-forever.png")
    shutil.copy(LOGO_DIR / "game-tft-nav.png", DIST / "assets" / "img" / "game-tft.png")
    shutil.copy(LOGO_DIR / "game-lol-nav.png", DIST / "assets" / "img" / "game-lol.png")
    # WoW: Forever specialization icons (user-provided art, normalized to 128px by a one-off script
    # into logo/wow_spec_icons/<class>-<spec>.png): they replace every class visual on the WoW pages
    # (spec banner under the menu, DPS ranking, home page spec cards, guides, talent calculator).
    _spec_icon_dst = DIST / "assets" / "img" / "spec"
    _spec_icon_dst.mkdir(parents=True, exist_ok=True)
    for _icon in sorted((LOGO_DIR / "wow_spec_icons").glob("*.png")):
        shutil.copy(_icon, _spec_icon_dst / _icon.name)
    # Class banners illustrating the WoW: Forever articles and news cards (official Blizzard class art composed
    # by wow_class_art_build.py into logo/wow_class_art/<class>.jpg, 1200x630; credited on every page that shows one).
    if wow_class_sets.IMG.is_dir():
        shutil.copytree(wow_class_sets.IMG, DIST / "assets" / "img" / "class-sets", dirs_exist_ok=True)
    _class_art_dst = DIST / "assets" / "img" / "wow-class"
    _class_art_dst.mkdir(parents=True, exist_ok=True)
    for _art in sorted((LOGO_DIR / "wow_class_art").glob("*.jpg")):
        shutil.copy(_art, _class_art_dst / _art.name)
    # Addon tiles/pages art (logo/wow_addon_icons: hub, dps, crafter, codex).
    _addon_icon_dst = DIST / "assets" / "img" / "addon"
    _addon_icon_dst.mkdir(parents=True, exist_ok=True)
    for _icon in sorted((LOGO_DIR / "wow_addon_icons").glob("*.png")):
        shutil.copy(_icon, _addon_icon_dst / _icon.name)
    manifest = {
        "name": "BrokenMeta.gg",
        "short_name": "BrokenMeta",
        "description": "Guides WoW: Forever, tier list TFT et guides League of Legends, tirés de vraies données.",
        "start_url": "/tft/?source=pwa",
        "id": "/",
        "display": "standalone",
        "background_color": "#100b26",
        "theme_color": "#100b26",
        "icons": [
            {"src": "/assets/img/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "/assets/img/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
        ],
    }
    (DIST / "manifest.webmanifest").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (DIST / "sw.js").write_text(SERVICE_WORKER_JS, encoding="utf-8")
    # Sitewide social-share image (og:image/twitter:image, see base.html) --
    # a static PNG generated by site_build/generate_og_image.py, re-run by
    # hand only when the brand or headline numbers change enough to be
    # worth a refresh (site-audit finding, 2026-09-09: no share image
    # existed at all, so links posted on Discord/Twitter/Reddit -- where
    # this community actually lives -- unfurled as bare text).
    shutil.copy(LOGO_DIR / "og-image.png", DIST / "assets" / "img" / "og-image.png")

    # ---- Custom 404 page (site-audit finding, 2026-09-09) -- a single
    # top-level dist/404.html, not run through render() (which always
    # nests under <url>/index.html): Hostinger's ErrorDocument needs one
    # real file at /404.html, served for a request at ANY depth, so its
    # links must be root-absolute ("/...") rather than the usual "../"
    # relative prefix -- root="/" here does exactly that. FR-only (no
    # real per-language pair for a page that isn't about any one URL);
    # see deploy .htaccess for the ErrorDocument wiring itself. ----
    tpl_404 = env.get_template("404.html")
    html_404 = tpl_404.render(root="/", lang="fr", canonical=BASE_URL, alt_canonical=BASE_URL + "en/", alt_lang="en",
                               generated_at=combined["generated_at"][:10], set_name=combined["set"], active_nav=None)
    (DIST / "404.html").write_text(html_404, encoding="utf-8")

    (DIST / "assets" / "js").mkdir(parents=True, exist_ok=True)
    (DIST / "assets" / "js" / "list-filters.js").write_text(LIST_FILTERS_JS, encoding="utf-8")
    if wt_classes:
        shutil.copy(ROOT / "js" / "wow-talents.js", DIST / "assets" / "js" / "wow-talents.js")
    for _js in ("consent.js", "ads.js", "bm-arcane.js", "bm-armory.js", "bm-tft.js", "bm-raid.js", "wow-talent-matrix.js", "bm-bnet.js", "wow-character.js"):
        shutil.copy(ROOT / "js" / _js, DIST / "assets" / "js" / _js)
    if (ROOT / "js" / "wow-dungeons.js").exists():
        shutil.copy(ROOT / "js" / "wow-dungeons.js", DIST / "assets" / "js" / "wow-dungeons.js")
    if (ROOT / "js" / "wow-optimizer.js").exists():
        shutil.copy(ROOT / "js" / "wow-optimizer.js", DIST / "assets" / "js" / "wow-optimizer.js")
    if (ROOT / "js" / "wow-theorycraft.js").exists():
        shutil.copy(ROOT / "js" / "wow-theorycraft.js", DIST / "assets" / "js" / "wow-theorycraft.js")
    if (ROOT / "js" / "wow-simulator.js").exists():
        shutil.copy(ROOT / "js" / "wow-simulator.js", DIST / "assets" / "js" / "wow-simulator.js")
    # wow-warrior-sim.js (the old Fury-only Monte Carlo engine) is not published. The manual-input
    # calculator page that used wow-warrior-weights.js was removed 2026-09-26 (see the redirect).
    # "Simulate my character": the page's scripts, plus the Python engine and the data it reads,
    # mirrored under assets/wowsim/ in the repo's own layout (site_build/*.py next to data/...)
    # so the modules' ROOT path logic works unchanged inside Pyodide. manifest.json lists every
    # file with a content hash, used as the cache-buster.
    for _js in ("wow-class-sets.js", "wow-share.js", "wow-crafters.js", "wow-profession-live.js", "tft-table-filter.js", "tft-page-tools.js", "wow-logs.js", "wow-logs-core.js", "wow-logs-worker.js", "wow-dungeon-finder.js", "lol-combo-seq.js", "wow-transmog.js", "wow-transmog-m2.js", "wow-transmog-viewer.js", "wow-sim-core.js", "wow-sim-bench.js", "wow-wowsims-worker.js"):
        if (ROOT / "js" / _js).exists():
            shutil.copy(ROOT / "js" / _js, DIST / "assets" / "js" / _js)
    # Transmog simulator: three.js (r128 global build) and the baked models/textures/metadata (site_build/transmog_assets, see transmog_bake/).
    if (ROOT / "vendor" / "three.min.js").exists():
        shutil.copy(ROOT / "vendor" / "three.min.js", DIST / "assets" / "js" / "three.min.js")
    if (ROOT / "transmog_assets").is_dir():
        shutil.copytree(ROOT / "transmog_assets", DIST / "assets" / "transmog", dirs_exist_ok=True)
    # The addon is no longer zipped here: it is distributed on CurseForge (ADDON_CURSEFORGE_URL), and
    # the old /assets/downloads/BrokenMeta-<version>.zip links redirect there (.htaccess below).
    (DIST / "assets" / "js" / "copy-comp.js").write_text(COPY_COMP_JS, encoding="utf-8")
    # Built by charts-ui/ (npm run build:embed) -- Bklit AreaChart island for the World Stat pages.
    if (ROOT / "vendor" / "bm-charts.js").exists():
        shutil.copy(ROOT / "vendor" / "bm-charts.js", DIST / "assets" / "js" / "bm-charts.js")
    (DIST / "assets" / "js" / "champ-icons.js").write_text(CHAMP_ICON_JS, encoding="utf-8")
    (DIST / "assets" / "js" / "glossary-items.js").write_text(GLOSSARY_ITEM_JS, encoding="utf-8")
    (DIST / "assets" / "js" / "gameplan-tabs.js").write_text(GAMEPLAN_TABS_JS, encoding="utf-8")
    (DIST / "assets" / "js" / "metascope.js").write_text(METASCOPE_JS, encoding="utf-8")
    (DIST / "assets" / "js" / "league.js").write_text(LEAGUE_JS.replace("__BM_CHARTS_V__", env.globals["css_v"]), encoding="utf-8")
    (DIST / "assets" / "js" / "lol-compare.js").write_text(LOL_COMPARE_JS.replace("__BM_CHARTS_V__", env.globals["css_v"]), encoding="utf-8")
    (DIST / "assets" / "js" / "lol-glossary-filters.js").write_text(LOL_GLOSSARY_FILTER_JS, encoding="utf-8")
    (DIST / "assets" / "js" / "lol-leaderboard.js").write_text(LOL_LEADERBOARD_JS, encoding="utf-8")
    (DIST / "assets" / "js" / "team-builder.js").write_text(TEAM_BUILDER_JS, encoding="utf-8")
    (DIST / "assets" / "js" / "rank-filter.js").write_text(RANK_FILTER_JS, encoding="utf-8")
    (DIST / "assets" / "js" / "counter-finder.js").write_text(COUNTER_FINDER_JS, encoding="utf-8")
    (DIST / "assets" / "js" / "site-search.js").write_text(SITE_SEARCH_JS, encoding="utf-8")
    (DIST / "assets" / "js" / "favorites.js").write_text(FAVORITES_JS, encoding="utf-8")
    (DIST / "assets" / "js" / "discord-notify.js").write_text(DISCORD_NOTIFY_JS, encoding="utf-8")
    (DIST / "assets" / "data").mkdir(parents=True, exist_ok=True)
    (DIST / "assets" / "data" / "champions.json").write_text(
        json.dumps(champion_tooltip_data, ensure_ascii=False), encoding="utf-8")
    (DIST / "assets" / "data" / "glossary-items.json").write_text(
        json.dumps(glossary_item_tooltip_data, ensure_ascii=False), encoding="utf-8")
    # French counterparts of the two client-side hover-tooltip data files --
    # same shape, only the trait/item-composition display text swapped (see
    # champ-icons.js / glossary-items.js, which pick the file to fetch off
    # document.documentElement.lang). Icons/slugs/numbers are unchanged
    # (language-independent), so this is a small overlay, not a rebuild.
    champion_tooltip_data_fr = {
        slug: {**d, "traits": [{**t, "name": trait_label(t["name"], "fr")} for t in d["traits"]]}
        for slug, d in champion_tooltip_data.items()
    }
    (DIST / "assets" / "data" / "champions_fr.json").write_text(
        json.dumps(champion_tooltip_data_fr, ensure_ascii=False), encoding="utf-8")
    glossary_item_tooltip_data_fr = {
        i["slug"]: {"name": localize_item(i, "fr")["name"], "composition": localize_item(i, "fr")["composition"]}
        for i in glossary_items
    }
    (DIST / "assets" / "data" / "glossary-items_fr.json").write_text(
        json.dumps(glossary_item_tooltip_data_fr, ensure_ascii=False), encoding="utf-8")

    # ---- Site-wide search index (header search box, see SITE_SEARCH_JS):
    # one flat list combining every champion (real /champions/ page), item
    # (real /glossaire/objets/ page -- the full 55-item catalog, not just
    # item_vms, so a search always resolves even for an item that hasn't
    # cleared the Item Tier List's own 100-game bar) and published comp
    # (real /compo/ page, Hors Meta excluded -- same reasoning as Trends:
    # an archived comp shouldn't be handed out as a live search result).
    # Champion/comp names are proper nouns, unchanged between FR/EN (same
    # assumption the rest of the site already makes); only item names need
    # a translated overlay, same champions.json/champions_fr.json pattern
    # as everywhere else on this page.
    item_tier_by_slug = {it["slug"]: it["tier"] for it in item_vms}
    item_api_name_by_slug = {it["slug"]: it["api_name"] for it in glossary_items}
    site_search_index = (
        [{"type": "champion", "name": d["name"], "slug": d["slug"], "tier": d["tier"], "href": f"champions/{d['slug']}/"}
         for d in champion_vms]
        + [{"type": "item", "name": it["name"], "slug": it["slug"], "tier": item_tier_by_slug.get(it["slug"], "?"),
            "href": f"glossaire/objets/{it['slug']}/"}
           for it in glossary_items]
        + [{"type": "comp", "name": c["display_label"], "slug": c["slug"], "tier": c["tier"], "href": f"compo/{c['slug']}/"}
           for c in comp_vms if not c.get("is_hors_meta")]
    )
    (DIST / "assets" / "data" / "site-search.json").write_text(
        json.dumps(site_search_index, ensure_ascii=False), encoding="utf-8")
    site_search_index_fr = [
        {**entry, "name": (item_text_fr_by_api.get(item_api_name_by_slug.get(entry["slug"])) or {}).get("name") or entry["name"]}
        if entry["type"] == "item" else entry
        for entry in site_search_index
    ]
    (DIST / "assets" / "data" / "site-search_fr.json").write_text(
        json.dumps(site_search_index_fr, ensure_ascii=False), encoding="utf-8")

    # ---- MetaScope worker data: the same real numbers this build already
    # computed, published as small standalone files so the worker (a
    # separate, tiny Cloudflare Worker -- see metascope-worker/ -- doing a
    # LIVE Riot-ID lookup for a player we don't already track) can derive a
    # comp signature and compare it to real benchmarks without duplicating
    # or drifting from this site's own numbers. Trimmed to only the fields
    # analysis.py's build_report()/derive_comp() actually read -- tierlist.
    # json itself is 8MB+, most of it (item_stats, board_variants, bonus_
    # slots, contestation fields) irrelevant to a live single-game report. ----
    worker_benchmarks = {
        c["key"]: {
            "avg_gold_left": c.get("avg_gold_left"), "avg_level": c.get("avg_level"),
            "avg_last_round": c.get("avg_last_round"), "avg_placement": c["avg_placement"],
            "top4_rate": c["top4_rate"],
            "core_units": [{"champion": u["champion"], "items": u.get("items") or []} for u in c.get("core_units", [])],
            "item_combo_stats": [{"champion": r["champion"], "items": r["items"],
                                   "avgPlacement": r["avgPlacement"], "games": r["games"]}
                                  for r in c.get("item_combo_stats", [])],
        }
        for c in combined["comps"] if c.get("has_enough_data")
    }
    worker_matchups = [
        {"comp_a": m["comp_a"], "comp_b": m["comp_b"],
         "a_ahead_rate": m["a_ahead_rate"], "b_ahead_rate": m["b_ahead_rate"], "encounters": m["encounters"]}
        for m in matchups_json["matchups"]
    ]
    worker_comp_index = {c["key"]: {"slug": c["slug"], "display_label": c["display_label"]} for c in comp_vms}
    for name, payload in [
        ("benchmarks.json", worker_benchmarks), ("matchups.json", worker_matchups),
        ("comp-index.json", worker_comp_index), ("name-map.json", champ_name_map), ("item-offense.json", item_offense),
        ("rank-filter.json", rank_filter_data), ("matchup-finder.json", matchup_finder_data),
    ]:
        (DIST / "assets" / "data" / name).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    # ---- robots.txt + sitemap.xml ----
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}sitemap.xml\n", encoding="utf-8")
    # ads.txt: authorizes Google AdSense (publisher pub-4788078780190427) to sell this site's ad space; read by ad buyers
    (DIST / "ads.txt").write_text("google.com, pub-4788078780190427, DIRECT, f08c47fec0942fa0\n", encoding="utf-8")

    # Hostinger (Apache/LiteSpeed) needs this to actually serve dist/404.html
    # on a real 404 instead of its own generic error page -- site-audit
    # finding, 2026-09-09. ErrorDocument fires however deep the missing URL
    # was, which is exactly why 404.html's own links are root-absolute.
    #
    # Cache-Control: Hostinger's own default sends every response (CSS, JS,
    # even HTML) as `private, max-age=0, no-store, no-cache, must-revalidate`
    # -- confirmed live via curl (SEO/perf audit, 2026-09-16). That forces a
    # full re-download of style.css and every JS bundle on EVERY page view,
    # despite them already being cache-busted with a real content-hash query
    # string (?v={{ css_v }}, a hash of build_site.py itself) specifically so
    # they COULD be cached hard. `mod_expires`/`mod_headers` here override
    # that default for the file types where it's safe: CSS/JS/fonts/images
    # get a real long cache (a stale one only ever serves right up until the
    # next deploy changes css_v, which busts the URL itself), while HTML
    # keeps a short cache instead of none at all -- long enough to help a
    # back button or an accidental double-click, short enough that a data
    # refresh a few times a day is never stale for more than 5 minutes.
    # 2026-10-02: the WoW guides hub and the per-class overview pages are gone (spec banner under the
    # menu links straight to every spec guide). Old URLs keep working: hub -> WoW home, class page ->
    # that class's first spec guide, FR and EN.
    _guide_redirects = "\n# WoW: Forever guides hub / class overview pages removed 2026-10-02.\n"
    for _pfx in ("", "/en"):
        _guide_redirects += f"RedirectMatch 301 ^{_pfx}/wow-forever/guides/$ {_pfx}/wow-forever/\n"
        for _gg in wow_guide_list:
            _guide_redirects += f"RedirectMatch 301 ^{_pfx}/wow-forever/guides/{_gg['cls']['id']}/$ {_pfx}/wow-forever/guides/{_gg['cls']['id']}/{_gg['cls']['specs'][0]['id']}/\n"
    # Leveling pages removed 2026-12-12 (user decision: not good enough); the old "Progression 1-60" page with them.
    for _pfx in ("", "/en"):
        _guide_redirects += f"RedirectMatch 301 ^{_pfx}/wow-forever/leveling/meilleure-classe/?$ {_pfx}/wow-forever/classes/\n"
        _guide_redirects += f"RedirectMatch 301 ^{_pfx}/wow-forever/(leveling|progression)(/.*)?$ {_pfx}/wow-forever/\n"
    # Next TFT set (config/tft.json redirect_comps_to_tft, off until then): the comps kept in the index answer 301 to /tft/.
    for _slug in site_policy.comp_redirects():
        for _pfx in ("", "/en"):
            _guide_redirects += f"RedirectMatch 301 ^{_pfx}/compo/{_slug}/?$ {_pfx}/tft/\n"
    _guide_redirects += "\n"
    (DIST / ".htaccess").write_text(
        "ErrorDocument 404 /404.html\n"
        "\n"
        "# Old manual-input DPS calculator and the level-20 \"simulate my character\" page (removed 2026-10-20) follow the level-60 simulator.\n"
        "Redirect 301 /wow-forever/simulateur/ /wow-forever/simulateur-dps/\n"
        "Redirect 301 /wow-forever/simuler-mon-personnage/ /wow-forever/simulateur-dps/\n"
        "RedirectMatch 301 ^/assets/downloads/BrokenMeta-.*\\.zip$ https://www.curseforge.com/wow/addons/broken-meta-hub\n"
        "Redirect 301 /en/wow-forever/simulateur/ /en/wow-forever/simulateur-dps/\n"
        "Redirect 301 /en/wow-forever/simuler-mon-personnage/ /en/wow-forever/simulateur-dps/\n"
        "# Ranged Survival ranking page removed 2026-10-10 (Survival is melee): its pages follow the melee one.\n"
        "Redirect 301 /wow-forever/classement/hunter-survival/ /wow-forever/classement/hunter-melee/\n"
        "Redirect 301 /en/wow-forever/classement/hunter-survival/ /en/wow-forever/classement/hunter-melee/\n"
        "# TFT overview moved from / to /tft/ on 2026-10-03: its tier pages follow.\n"
        "RedirectMatch 301 ^/tier/([a-z]+)/$ /tft/tier/$1/\n"
        "RedirectMatch 301 ^/en/tier/([a-z]+)/$ /en/tft/tier/$1/\n"
        + _guide_redirects +
        "\n"
        "<IfModule mod_expires.c>\n"
        "  ExpiresActive On\n"
        "  ExpiresByType text/css \"access plus 1 year\"\n"
        "  ExpiresByType application/javascript \"access plus 1 year\"\n"
        "  ExpiresByType text/javascript \"access plus 1 year\"\n"
        "  ExpiresByType image/png \"access plus 1 year\"\n"
        "  ExpiresByType image/jpeg \"access plus 1 year\"\n"
        "  ExpiresByType image/webp \"access plus 1 year\"\n"
        "  ExpiresByType image/svg+xml \"access plus 1 year\"\n"
        "  ExpiresByType font/woff2 \"access plus 1 year\"\n"
        "  ExpiresByType text/html \"access plus 5 minutes\"\n"
        "</IfModule>\n"
        "\n"
        "<IfModule mod_headers.c>\n"
        "  <FilesMatch \"\\.(css|js|png|jpe?g|webp|svg|woff2)$\">\n"
        "    Header set Cache-Control \"public, max-age=31536000, immutable\"\n"
        "  </FilesMatch>\n"
        "  <FilesMatch \"\\.html$\">\n"
        "    Header set Cache-Control \"public, max-age=300, must-revalidate\"\n"
        "  </FilesMatch>\n"
        "</IfModule>\n",
        encoding="utf-8",
    )

    # Riot domain-ownership verification file (production API key application)
    # -- must be served at the real site root, so copy it through if present.
    riot_txt = PROJECT / "riot.txt"
    if riot_txt.exists():
        shutil.copy(riot_txt, DIST / "riot.txt")

    # Every page that got rendered wrote a real index.html -- walk the
    # finished dist/ instead of re-tracking URLs by hand, so the sitemap
    # can never drift from what was actually built.
    def url_for_index(p: Path) -> str:
        rel = p.parent.relative_to(DIST).as_posix()
        return BASE_URL if rel == "." else f"{BASE_URL}{rel}/"

    # Every /player/ page (profile + per-match) is excluded from the
    # sitemap and carries a noindex,follow meta tag (see player.html /
    # game_analysis.html): match pages are templated and numerous enough
    # (thousands site-wide, ~83% of what the sitemap used to list) to not
    # be worth Google's crawl budget (SEO audit, 2026-09-07); profile pages
    # were added to the same exclusion once GSC showed most of them stuck
    # in "Explorée, actuellement non indexée" -- their URL bakes in the
    # player's CURRENT leaderboard rank (see player_url_slug()), which
    # shifts on every leaderboard refresh, so a given URL's content keeps
    # changing under Google and a stable index entry can never form
    # (2026-09-09). Belt-and-suspenders with the meta tag, not the only
    # signal. Still real, linkable pages -- cross-links between a lobby's
    # players, a profile's "analyze this game" link, are untouched.
    print(f"English pages: {localize_en_links(DIST)} relative links now point at their /en/ twin")
    urls = sorted(
        url_for_index(p) for p in DIST.rglob("index.html")
        # A real path-segment check, not a substring one: the FR (root-
        # language) player pages have "player" as the very FIRST segment
        # (e.g. "player/br/x/index.html", no leading "/"), so a naive
        # "/player/" substring check misses exactly those -- only the EN
        # ones ("en/player/...") happen to have a "/" before "player" from
        # the "en/" prefix. Caught via a debug print while wiring the
        # profile-page exclusion (2026-09-09): the EN half was silently
        # excluded, the FR half silently wasn't.
        if "player" not in p.relative_to(DIST).parts
        # /wow-forever/ and /en/wow-forever/ are copies of the home page (canonical = / and /en/): not listed twice
        and p.relative_to(DIST).as_posix() not in ("wow-forever/index.html", "en/wow-forever/index.html", "wow-forever/beta/index.html", "en/wow-forever/beta/index.html")
        # redirect stubs (the former ranking detail pages, 2026-11-26): never in the sitemap
        and not ("classement" in p.relative_to(DIST).parts and p.stat().st_size < 800 and 'http-equiv="refresh"' in p.read_text(encoding="utf-8", errors="ignore"))
        # article drafts (wow_articles.py) carry noindex: never in the sitemap
        and not ("actualites" in p.relative_to(DIST).parts and 'name="robots" content="noindex' in p.read_text(encoding="utf-8", errors="ignore"))
        # any page marked noindex (robots_noindex, site_policy.noindex): never in the sitemap (2026-12-17: all sections, not only the glossary)
        and 'name="robots" content="noindex' not in p.read_text(encoding="utf-8", errors="ignore")
        # redirect stubs of any section: never in the sitemap
        and 'http-equiv="refresh"' not in p.read_text(encoding="utf-8", errors="ignore")[:2000]
        # test-only talent pages (WOW_TALENTS_FIXTURE=1) never belong in a sitemap
        and not (wt_fixture and "talents" in p.relative_to(DIST).parts and "wow-forever" in p.relative_to(DIST).parts)
    )
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sitemap += [f"  <url><loc>{u}</loc></url>" for u in urls]
    sitemap.append("</urlset>")
    (DIST / "sitemap.xml").write_text("\n".join(sitemap), encoding="utf-8")

    n_files = sum(1 for _ in DIST.rglob("*") if _.is_file())
    size_mb = sum(f.stat().st_size for f in DIST.rglob("*") if f.is_file()) / 1e6
    if _launch_manual:
        print("[launch][manual] pages that still mention the beta and need a human pass with the post-launch data:")
        for _fam, (_np, _nm) in sorted(_launch_manual.items(), key=lambda kv: -kv[1][1]):
            print(f"[launch][manual]   {_fam}: {_np} pages, {_nm} mentions")
    print(f"Done: {n_files} files, {size_mb:.1f} MB total, in {DIST}")
    print(f"{len(urls)} URLs in sitemap.xml")

    # Written last, only once the build above has fully succeeded (see
    # build_hors_meta_comps): every comp that qualified this run just
    # refreshed its own archive entry with today's real data, so this is
    # always the latest-known-good snapshot of every comp ever published.
    save_comp_archive(comp_archive)

    # Opt-in only, deliberately -- this function runs on every single site
    # rebuild (every template tweak during dev, every CSS fix), and most of
    # those have no new data worth telling a Discord subscriber about.
    # --notify-discord is for the one real "I just refreshed the data"
    # rebuild in your normal routine: chains build_digest.py (needs
    # DIST/assets/data/{builder,comp-index}.json, which only exist now that
    # the build above has finished) into publish_discord_digest.py, so that
    # single flag replaces three separate manual commands.
    if "--notify-discord" in sys.argv:
        print("--notify-discord: refreshing digest + notifying subscribers...")
        social_content = PROJECT / "social_content"
        subprocess.run([sys.executable, str(social_content / "build_digest.py")], check=True)
        subprocess.run([sys.executable, str(social_content / "publish_discord_digest.py")], check=True)


if __name__ == "__main__":
    main()
