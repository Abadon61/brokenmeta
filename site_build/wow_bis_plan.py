"""Gear section of the DPS spec guides: the finished character (BiS set, every source open today), the pieces to wear until then, and the road from one to the other. 2026-12-13.

Data: data/wow_bis_sets.json (wowsims_rank/bis_sets.py then bis_sources.py). Every figure is a whole fight with the whole set, so hit caps, set bonuses and procs are in it. wow_char.py reads the same
file for the road of "Mon personnage". The sentences under each step are built from measured facts only (hit before and after, the same piece worn too early, set bonuses won or lost)."""
import json
import re
from pathlib import Path

import wow_rank_texts
import wow_rank_ws
import wow_stat_bench

DATA = Path(__file__).resolve().parent.parent / "data" / "wow_bis_sets.json"
KEYS = ["head", "neck", "shoulder", "back", "chest", "wrist", "hands", "waist", "legs", "feet", "ring1", "ring2", "trinket1", "trinket2", "mh", "oh", "rng"]
NOISE = 1.0
REP = {4: ("Neutral", "Neutre"), 5: ("Friendly", "Amical"), 6: ("Honored", "Honoré"), 7: ("Revered", "Révéré"), 8: ("Exalted", "Exalté")}
FACTION_FR = {"The League of Arathor": "Ligue d'Arathor", "The Defilers": "Les Profanateurs"}
TX = {
    "fr": {
        "h2": "Meilleur équipement actuel : des donjons au BiS",
        "p": "Trois sets complets, chacun optimisé d'un bloc avec le moteur WoWSims parmi {n} objets disponibles aujourd'hui : raids, donjons, quêtes, artisanat, réputation, marchands et JcJ. Le BiS est le DPS maximum que nous trouvons, quelle que soit la provenance des pièces : c'est aussi le build du classement. Le set de départ ne demande que des donjons et des quêtes, le deuxième ajoute tout ce qui s'obtient sans raid. Les pièces qui ne sont pas dans le BiS sont des intermédiaires : elles tiennent la place, le temps que les autres apportent le toucher et les bonus d'ensemble voulus.",
        "together": "Garde-les dans ton sac et équipe les {n} le même jour : une par une, tu descendrais jusqu'à {v} DPS.", "a_lab": "Départ : donjons et quêtes", "t_lab": "Sans raid", "ph1": "1. Sans mettre un pied en raid", "ph1_p": "Artisanat, réputation, marchands et derniers donjons, en partant du set de départ.", "ph2": "2. Jusqu'au BiS", "ph2_p": "Les pièces de raid, plus celles de JcJ classé ou de métier quand elles gagnent du DPS. Les autres butins ne valent pas le changement.", "until": "Pièce intermédiaire, à garder jusqu'à {y}.", "until0": "intermédiaire", "eqs": "on garde la même", "f_lab": "BiS final", "hit_lab": "Toucher", "cap": "plafond {v}", "gain": "+{v} DPS ({p})", "same": "Déjà le BiS : garde-la", "c_slot": "Emplacement", "c_t": "Transition", "c_f": "BiS final", "c_g": "Pièce seule",
        "road": "La route vers le BiS", "road_p": "Dans cet ordre, chaque pièce est celle qui rapporte le plus au moment où tu l'équipes. Si le butin tombe dans un autre ordre, regarde la remarque : certaines pièces font perdre du DPS quand elles arrivent trop tôt.",
        "step": "{slot} : {a} remplace {b}", "step0": "{slot} : {a}", "early": "Pas avant les étapes précédentes : seule dès maintenant, elle ferait {v} DPS.",
        "flat": "Écart dans la marge du calcul : ne change de pièce que si elle tombe.",
        "hit_up": "Monte le toucher de {a} à {b}.", "hit_dn": "Descend le toucher de {a} à {b}.", "hit_ok": "Les techniques ne ratent plus (8 %).", "hit_under": "Tu repasses sous les 8 % des techniques : les pièces suivantes doivent le compenser.", "hit_free": "Le toucher reste au plafond de {v}.",
        "set_up": "Active {s}.", "set_dn": "Désactive {s}.", "set_n": "« {s} » ({n} pièces)", "partial": "Son effet spécial n'est pas simulé par le moteur : sa vraie valeur est un peu plus haute.",
        "keep": "Pièces intermédiaires à ne pas lâcher trop tôt", "keep_hit": "{x} apporte {v} de toucher. Garde-la jusqu'à {y}.", "keep_set": "Ces pièces forment le bonus « {s} » : ne les enlève pas une par une, change-les ensemble comme la route l'indique.", "keep_std": "{x} tient la place jusqu'à {y}.",
        "pvp": "Et le JcJ épique ?", "pvp_p": "Les pièces JcJ épiques demandent un rang (8 pour les brassards et la ceinture, 9 les bottes, 10 les gants, 12 les jambes et les épaules, 13 le torse et la tête, 14 les armes), avec un plafond de progression par semaine. Celles-ci font mieux que la pièce du BiS :",
        "pvp_none": "Les pièces JcJ épiques (rang 8 à 14) sont dans le calcul. Celles qui gagnent du DPS sont déjà dans le BiS, avec le rang demandé ; aucune autre ne fait mieux.", "rank": "rang {n}",
        "method": "{n} combats de 180 s par mesure finale contre un boss de niveau 63 sans type particulier, même graine aléatoire partout, préréglage WoWSims de la spécialisation pour la rotation et les améliorations de raid, consommables du classement. Pour le BiS, l'optimiseur cherche ensemble les pièces, les enchantements, les talents et la race, et garde ce qui monte. Les trois sets sont mesurés avec ces talents et cette race ; les deux premiers avaient été choisis avec les talents du préréglage. Les écarts de moins de {noise} DPS ne sont pas significatifs. Hors du calcul : les objets à suffixe aléatoire, ceux d'une seule faction sans équivalent et ceux dont la source n'est pas connue, sauf Thaloruun, Crown of the Wild King, signalée « source non confirmée » quand elle est portée. Les pièces de métier demandent ce métier.",
        "m_t": "Méthode", "bis": "BiS", "trans": "intermédiaire", "slots_h2": "Toutes les options par emplacement", "slots_p": "Tu n'as pas la pièce du BiS ? Voici ce que perd chaque autre objet à sa place, mesuré dans le set final complet. Avant d'avoir ce set, l'ordre peut changer : ta page Mon personnage fait le même calcul avec ton équipement.", "slots_sum": "Écart de DPS avec la pièce du BiS", "slot_n": "autres options", "me": "Calculer ma route avec mon personnage",
        "src": {"craft": "Artisanat : {x}", "quest": "Quête", "vendor": "Marchand", "rep": "Réputation : {x}", "pvp": "Marchand JcJ (Honneur)", "": "Source non confirmée"}, "lock": "métier obligatoire pour la porter", "rank_need": "rang {n} demandé", "or": "ou", "side": {1: "Alliance", 2: "Horde"}, "more": "et {n} autre donjon", "mores": "et {n} autres donjons", "view": "Voir le set", "list": "Les deux sets pièce par pièce", "tot": "Pièces du BiS venant des raids : {n} sur {m}. {k} sont déjà définitives avant d'y entrer."},
    "en": {
        "h2": "Best gear right now: from dungeons to BiS",
        "p": "Three complete sets, each optimised as a whole with the WoWSims engine among {n} items available today: raids, dungeons, quests, crafting, reputation, vendors and PvP. The BiS is the highest DPS we can find, wherever the pieces come from: it is also the ranking's build. The starting set only needs dungeons and quests, the second one adds everything you can get without raiding. Pieces that are not in the BiS are stepping stones: they hold the slot until the others bring the hit and the set bonuses you need.",
        "together": "Keep them in your bags and equip all {n} the same day: one by one, you would go as low as {v} DPS.", "a_lab": "Start: dungeons and quests", "t_lab": "Without raiding", "ph1": "1. Without setting foot in a raid", "ph1_p": "Crafting, reputation, vendors and the last dungeons, starting from the first set.", "ph2": "2. All the way to BiS", "ph2_p": "Raid pieces, plus ranked PvP or profession pieces when they gain DPS. The other drops are not worth the swap.", "until": "Stepping stone, keep it until {y}.", "until0": "stepping stone", "eqs": "keep the same", "f_lab": "Final BiS", "hit_lab": "Hit", "cap": "cap {v}", "gain": "+{v} DPS ({p})", "same": "Already the BiS: keep it", "c_slot": "Slot", "c_t": "Transition", "c_f": "Final BiS", "c_g": "Piece alone",
        "road": "The road to BiS", "road_p": "In this order, each piece is the one that brings the most at the moment you equip it. If loot drops in another order, read the remark: some pieces cost DPS when they come too early.",
        "step": "{slot}: {a} replaces {b}", "step0": "{slot}: {a}", "early": "Not before the steps above: worn alone today, it would do {v} DPS.",
        "flat": "Gap within the margin of the maths: only swap if it drops.",
        "hit_up": "Raises hit from {a} to {b}.", "hit_dn": "Lowers hit from {a} to {b}.", "hit_ok": "Abilities stop missing (8%).", "hit_under": "You fall back under the 8% of abilities: the next pieces have to make up for it.", "hit_free": "Hit stays at the {v} cap.",
        "set_up": "Turns on {s}.", "set_dn": "Turns off {s}.", "set_n": "\"{s}\" ({n} pieces)", "partial": "Its special effect is not simulated by the engine: its real value is a little higher.",
        "keep": "Stepping stones not to drop too early", "keep_hit": "{x} brings {v} hit. Keep it until {y}.", "keep_set": "These pieces make the \"{s}\" bonus: do not drop them one by one, swap them together as the road shows.", "keep_std": "{x} holds the slot until {y}.",
        "pvp": "What about epic PvP gear?", "pvp_p": "Epic PvP pieces need a rank (8 for bracers and belt, 9 boots, 10 gloves, 12 legs and shoulders, 13 chest and helm, 14 weapons), with a weekly cap on progress. These beat the BiS piece:",
        "pvp_none": "Epic PvP pieces (rank 8 to 14) are part of the search. Those that gain DPS are already in the BiS, with the rank they need; no other one does better.", "rank": "rank {n}",
        "method": "{n} fights of 180 s per final measure against a level 63 boss of no particular type, same random seed everywhere, the spec's WoWSims preset for rotation and raid buffs, the ranking's consumables. For the BiS, the optimiser searches pieces, enchants, talents and race together, and keeps what goes up. All three sets are measured with those talents and that race; the first two had been picked with the preset's talents. Gaps under {noise} DPS are not significant. Left out: random-suffix items, items of a single faction without an equivalent and items whose source is not known, except Thaloruun, Crown of the Wild King, marked 'source not confirmed' when it is worn. Profession pieces need that profession.",
        "m_t": "Method", "bis": "BiS", "trans": "stepping stone", "slots_h2": "Every option per slot", "slots_p": "Missing the BiS piece? Here is what every other item loses in its place, measured in the complete final set. Before you own that set the order can change: your My character page does the same maths with your gear.", "slots_sum": "DPS gap with the BiS piece", "slot_n": "other options", "me": "Work out my road with my character",
        "src": {"craft": "Crafted: {x}", "quest": "Quest", "vendor": "Vendor", "rep": "Reputation: {x}", "pvp": "PvP vendor (Honor)", "": "Source not confirmed"}, "lock": "you need the profession to wear it", "rank_need": "needs rank {n}", "or": "or", "side": {1: "Alliance", 2: "Horde"}, "more": "and {n} other dungeon", "mores": "and {n} other dungeons", "view": "Show the set", "list": "Both sets piece by piece", "tot": "BiS pieces from raids: {n} of {m}. {k} are already final before you set foot in one."},
}
PVP_RANK = {5: 8, 7: 8, 9: 9, 6: 10, 8: 12, 2: 12, 4: 13, 0: 13, 14: 14, 15: 14}
_C = {}


def data():
    if "d" not in _C:
        d = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else {}
        _C["d"] = d if d.get("items") else {"specs": {}, "items": {}}
    return _C["d"]


def _n(v, lang, d=1):
    return wow_rank_ws.num(v, lang, d)


def _sg(v, lang, d=1):
    return ("+" if v > 0 else "−" if v < 0 else "") + _n(abs(v), lang, d)


def _p(v, lang, d=1):
    s = _n(v, lang, d)
    s = s.rstrip("0").rstrip(",.") if "," in s or "." in s else s
    return s + (" %" if lang == "fr" else "%")


def school(spec):
    cls = spec.split("_")[0]
    return "spell" if cls in wow_stat_bench.CASTERS or spec in ("shaman_elemental", "druid_balance") else "ranged" if cls == "hunter" and spec != "hunter_melee" else "melee"


def hit_of(sheet, spec):
    return sheet["pseudo"][{"spell": 13, "ranged": 24, "melee": 12}[school(spec)]]


def source(lang, it, zone_fr, zone_path, prof_info):
    """{src, path, extra, kind} of an item of the data file, as the guides write it."""
    t, f = TX[lang], it["from"]
    side = t["side"].get(it.get("side"))
    if f in ("raid", "drop"):
        more = it.get("more") or 0
        out = {"src": zone_fr(it["zone"], lang), "path": zone_path(it["zone"]), "extra": it["src"] + ((", " if it["src"] else "") + t["more" if more == 1 else "mores"].format(n=more) if more else ""), "kind": "raid" if f == "raid" else "dungeon"}
    elif f == "t05":
        out = {"src": "Suite de quêtes T0.5" if lang == "fr" else "T0.5 quest chain", "path": "wow-forever/sets/", "extra": it["src"], "kind": "quest"}
    elif f == "token":                                     # raid tier 1: token of a boss, traded to Loren Ravenlock; hands and legs have no known source yet (2026-12-14)
        ok = bool(it["zone"])
        out = {"src": zone_fr(it["zone"], lang) if ok else ("Raid, source encore inconnue" if lang == "fr" else "Raid, source still unknown"), "path": zone_path(it["zone"]) if ok else None,
               "extra": (f"jeton de {it['src']}" if lang == "fr" else f"token from {it['src']}") if ok else ("jeton T1" if lang == "fr" else "T1 token"), "kind": "raid"}
    elif f == "craft":
        p = prof_info(it["zone"])
        out = {"src": t["src"]["craft"].format(x=p["name"][lang] if p else it["zone"]), "path": p["path"] if p else None, "extra": t["lock"] if it.get("bop") else "", "kind": "craft"}
    elif f == "rep":
        lv = REP.get(it.get("lvl"), ("", ""))[lang == "fr"]
        out = {"src": t["src"]["rep"].format(x=(FACTION_FR.get(it["zone"], it["zone"]) if lang == "fr" else it["zone"])) + (", " + lv if lv else ""), "path": None, "extra": "", "kind": "rep"}
    else:
        by = it.get("by") or {}
        ex = f" {t['or']} ".join(dict.fromkeys(v + (f" [{t['side'][int(k)]}]" if k != "0" and len(by) > 1 else "") for k, v in by.items())) if by else it["src"]
        if f == "pvp" and it.get("rank"):
            ex = t["rank_need"].format(n=it["rank"])
        out = {"src": t["src"].get(f, ""), "path": None, "extra": ex, "kind": f}
    if side:
        tw = it.get("twin")
        out["src"] += f" ({side})"
        if tw:
            o = source(lang, tw, zone_fr, zone_path, prof_info)
            out["extra"] += (" " if out["extra"] else "") + f"{t['or']} {tw['name']}, {o['src']} ({t['side'][3 - it['side']]})"
    return out


def view(lang, spec, zone_fr, zone_path, prof_info, gear=()):
    d = data()
    s = d["specs"].get(spec)
    if not s or not s.get("sheets", {}).get("final"):
        return None
    t, fr_names, labels = TX[lang], wow_rank_ws._fr_items() if lang == "fr" else {}, wow_rank_texts.SLOTS[lang]
    bench = wow_stat_bench.view(lang, spec, __import__("collections").defaultdict(str), ("", ""), "", "")
    cap = next(x for x in bench["bench"]["series"] if x["stat"] == "hitrtng")["cap"] or 0
    phys = school(spec) != "spell"
    goal = 8 if phys else cap
    name = lambda x: fr_names.get(x) or d["items"][str(x)]["name"]
    def item(x, **kw):
        it = d["items"][str(x)]
        return dict({"id": x, "name": name(x), "q": it["q"], "icon": wow_rank_ws.ICON.format(it["icon"]) if it.get("icon") else None, "icon_name": it.get("icon"), "ilvl": it["ilvl"]}, **source(lang, it, zone_fr, zone_path, prof_info), **kw)
    T, F = [x and x["id"] for x in s["trans"]["items"]], [x and x["id"] for x in s["final"]["items"]]
    A = [x and x["id"] for x in s["start"]["items"]] if s.get("start") else T
    inf = {x["id"]: x for l in (s["trans"]["items"], s["final"]["items"], (s.get("start") or {"items": []})["items"]) for x in l if x}
    lab = lambda i: labels.get("th" if i == 14 and not F[15] else KEYS[i], KEYS[i])
    order = range(17)
    ench = {{"th": 14, "shield": 15, "held": 15}.get(g["slot_key"]) or KEYS.index(g["slot_key"]): g["ench"] for g in gear if g.get("ench")}
    rows = [{"slot": lab(i), "ench": ench.get(i), "cells": [item(x[i], end=x[i] == F[i]) if x[i] and (n == 0 or x[i] != (A, T)[n - 1][i]) else ("=" if x[i] else None) for n, x in enumerate((A, T, F))]} for i in order if A[i] or T[i] or F[i]]
    hits = {k: hit_of(v, spec) for k, v in s["sheets"].items()}

    def bonus(sheet):                             # {(set, pieces)} of the active set bonuses, as the engine reports them: "The Five Thunders (6pc)"
        return {(m[1], int(m[2])) for m in (re.match(r"(.+) \((\d+)pc\)", x) for x in (sheet or {}).get("sets", [])) if m}

    def walk(path, key, first, n0):
        """One half of the road. Pieces that lose DPS on their own are bundled with the ones that pay them back: one step, worn the same day."""
        groups, g, acc = [], [], 0
        for n, p in enumerate(path):
            g.append((n, p)); acc += p["gain"]
            if acc >= -NOISE and not (n + 1 < len(path) and path[n + 1]["gain"] < -NOISE and len(g) > 1 and acc < NOISE):
                groups.append((g, acc)); g, acc = [], 0
        if g:                                      # what is left never pays back by itself: it belongs to the step before
            if groups:
                groups[-1] = (groups[-1][0] + g, groups[-1][1] + acc)
            else:
                groups.append((g, acc))
        out, hp, on = [], hits[first], bonus(s["sheets"][first])
        for k0, (g, acc) in enumerate(groups):
            last, why = g[-1][0], []
            nh, act = hits.get(f"{key}{last}", hp), bonus(s["sheets"].get(f"{key}{last}"))
            if len(g) > 1:
                worst = min(sum(p["gain"] for _, p in g[:m]) for m in range(1, len(g)))
                why.append(t["together"].format(n=len(g), v=_sg(worst, lang)))
            elif abs(acc) <= NOISE:
                why.append(t["flat"])
            elif g[0][1]["now"] < -NOISE:
                why.append(t["early"].format(v=_sg(g[0][1]["now"], lang)))
            if abs(nh - hp) > 0.05:
                why.append(t["hit_up" if nh > hp else "hit_dn"].format(a=_p(hp, lang), b=_p(nh, lang)))
                if phys and hp < 7.95 <= nh:
                    why.append(t["hit_ok"])
                elif phys and nh < 7.95 <= hp:
                    why.append(t["hit_under"])
            for k in sorted({k for k, _ in act ^ on}):
                a0, a1 = max([v for x, v in on if x == k], default=0), max([v for x, v in act if x == k], default=0)
                if a1 != a0:
                    why.append(t["set_up" if a1 > a0 else "set_dn"].format(s=t["set_n"].format(s=k, n=max(a0, a1))))
            its = [{"slot": lab(p["slot"]), "in": item(p["in"], end=p["in"] == F[p["slot"]]), "out": name(p["out"]) if p["out"] else "", "until": t["until"].format(y=name(F[p["slot"]])) if p["in"] != F[p["slot"]] and F[p["slot"]] else "", "partial": t["partial"] if inf[p["in"]].get("partial") else ""} for _, p in g]
            out.append({"n": n0 + k0 + 1, "its": its, "mid": not any(x["in"]["end"] for x in its), "gain": _sg(acc, lang), "cls": "up" if acc > NOISE else "down" if acc < -NOISE else "eq", "dps": _n(g[-1][1]["dps"], lang, 0), "why": why})
            hp, on = nh, act
        return out
    p0 = s.get("path0") or []
    w0 = walk(p0, "p", "start", 0) if p0 else []
    phases = [x for x in ({"h": t["ph1"], "p": t["ph1_p"], "steps": w0}, {"h": t["ph2"], "p": t["ph2_p"], "steps": walk(s["path"], "s", "trans", len(w0)) if s["path"] else []}) if x["steps"]]
    # pieces worn on the way that bring more hit (or a set bonus) than what replaces them: the ones not to drop too early
    keep, seen_set, on_a = [], set(), {k for x in ("start", "trans") for k, _ in bonus(s["sheets"].get(x))}
    for seq in (p0, s["path"]):
        for p in seq:
            x, y = p["out"], p["in"]
            if not x or x in F:
                continue
            a1 = dict(x=name(x), y=name(y))
            if inf[x]["hit"] > inf[y]["hit"]:
                keep.append({"it": item(x), "why": t["keep_hit"].format(v=_p(inf[x]["hit"] / 10, lang), **a1), "hit": True})
            elif inf[x].get("set") in on_a and inf[x]["set"] not in seen_set:
                seen_set.add(inf[x]["set"])
                keep.append({"it": item(x), "why": t["keep_set"].format(s=inf[x]["set"], **a1), "hit": False})
    slots = []
    for k, l in s["slots"].items():
        i = int(k)
        ref = [item(x, ref=True, trans=False, delta_txt=t["bis"], cls="ref") for x in ([F[i], F[i + 1]] if i in (10, 12) else [F[i]]) if x]
        oth = [item(x["id"], ref=False, trans=x["id"] in T or x["id"] in A, delta=x["delta"], delta_txt=_sg(x["delta"], lang), cls="eq" if abs(x["delta"]) <= NOISE else "up" if x["delta"] > 0 else "down") for x in l]
        show = oth[:5] + [x for x in oth[5:] if x["trans"]]
        slots.append({"label": ("Anneaux" if lang == "fr" else "Rings") if i == 10 else ("Bijoux" if lang == "fr" else "Trinkets") if i == 12 else lab(i), "items": ref + show, "n": len(oth), "key": i})
    pvp = [dict(item(x["id"]), slot=lab(x["slot"]), rank=t["rank"].format(n=PVP_RANK[x["slot"]]) if x["slot"] in PVP_RANK else "", delta=_sg(x["delta"], lang)) for x in s["pvp"] if x["q"] == 4]
    dt, df = s["trans"]["dps"], s["final"]["dps"]
    nraid = sum(1 for x in F if x and d["items"][str(x)]["from"] in ("raid", "token"))
    mx = max(goal, *hits.values()) or 1
    stages = [{"lab": l, "dps": _n(s[k]["dps"], lang, 0), "hit": _p(hits[k], lang), "w": round(100 * hits[k] / mx), "cls": c} for l, k, c in ((t["a_lab"], "start", "is-a"), (t["t_lab"], "trans", "is-t"), (t["f_lab"], "final", "is-f")) if s.get(k)]
    d0 = s["start"]["dps"] if s.get("start") else dt
    return {"t": t, "h2": t["h2"], "p": t["p"].format(n=_n(d.get("pool", {}).get(spec) or s.get("pool") or 0, lang, 0)), "dps_t": _n(dt, lang, 0), "dps_f": _n(df, lang, 0), "gain": t["gain"].format(v=_n(df - d0, lang, 0), p="+" + _p(100 * (df / d0 - 1), lang)),
            "hit_t": _p(hits["trans"], lang), "hit_f": _p(hits["final"], lang), "cap": t["cap"].format(v=_p(goal, lang)), "w_t": round(100 * hits["trans"] / mx), "w_f": round(100 * hits["final"] / mx), "w_c": round(100 * goal / mx), "w_dt": round(100 * dt / df, 1),
            "rows": rows, "phases": phases, "stages": stages, "keep": keep, "slots": slots, "pvp": pvp, "pvp_p": t["pvp_p"] if pvp else t["pvp_none"], "tot": t["tot"].format(n=nraid, m=sum(1 for x in F if x), k=sum(1 for a, b in zip(T, F) if b and a == b)),
            "method": t["method"].format(n=_n(d["iterations"], lang, 0), noise=_n(NOISE, lang, 0)), "final_items": [dict(item(x), slot_i=i, slot=lab(i)) for i, x in enumerate(F) if x]}


def road(lang, spec, zone_fr, zone_path, prof_info):
    """What "Mon personnage" needs: the two sets as item ids, the order of the final pieces, and the rows of every item to test, {slot index: [[id, name, quality, source, detail, page, kind, side], ...]}.
    An item with one version per faction gives one row per faction, and `twin` tells the page which id the other faction wears."""
    d = data()
    s = d["specs"].get(spec)
    if not s:
        return None
    fr_names = wow_rank_ws._fr_items() if lang == "fr" else {}
    twin, cand = {}, {}
    def rows(x):
        it = d["items"][str(x)]
        out = []
        for y, r, sd in [(x, it, it.get("side", 0))] + ([(it["twin"]["id"], dict(it["twin"], q=it["q"]), 3 - it["side"])] if it.get("twin") else []):
            o = source(lang, {k: v for k, v in r.items() if k not in ("side", "twin")}, zone_fr, zone_path, prof_info)
            by = r.get("by") or {}
            ex = [by["1"], by["2"]] if len(by) == 2 and "1" in by and "2" in by else o["extra"]
            out.append([y, fr_names.get(y) or r["name"], r["q"], o["src"], ex, o["path"] or "", o["kind"], sd])
        if len(out) == 2:
            twin[str(out[0][0])] = out[1][0]; twin[str(out[1][0])] = out[0][0]
        return out
    T, F = ([x and x["id"] for x in s[k]["items"]] for k in ("trans", "final"))
    A = [x and x["id"] for x in s["start"]["items"]] if s.get("start") else T
    for i in range(17):
        k = {11: 10, 13: 12}.get(i, i)
        for x in (F[i], T[i], A[i]):
            if x and x not in [r[0] for r in cand.get(k, [])]:
                cand.setdefault(k, []).extend(rows(x))
    for k, l in s["slots"].items():
        for x in l[:6]:
            if x["id"] not in [r[0] for r in cand.get(int(k), [])]:
                cand.setdefault(int(k), []).extend(rows(x["id"]))
    return {"t": [x or 0 for x in T], "f": [x or 0 for x in F], "order": [p["slot"] for p in s["path"]], "order0": [p["slot"] for p in s.get("path0") or []], "twin": twin, "cand": cand, "dps": s["final"]["dps"]}


def faq(lang, quick, plan, cls, spec):
    """The FAQ answer about gear says what the section says: the final pieces that need a raid, and what to wear until then."""
    import wow_guide_seo
    if not plan:
        return
    q = wow_guide_seo.QA[lang]["q_gear"].format(cls=cls, spec=spec)
    raid = [x["in"]["name"] for ph in plan["phases"] if ph["h"] == TX[lang]["ph2"] for s in ph["steps"] for x in s["its"] if x["in"]["kind"] == "raid"][:3]
    a = ("Sans raid, le meilleur set fait {t} DPS ; le BiS final en fait {f}. {r}Le tableau donne les deux, avec le set de départ en donjons et l'ordre dans lequel changer chaque pièce." if lang == "fr" else
         "Without raiding, the best set does {t} DPS; the final BiS does {f}. {r}The table gives both, with the dungeon starting set and the order to swap each piece.")
    r = (("Les pièces de raid à viser d'abord : " if lang == "fr" else "Raid pieces to aim for first: ") + ", ".join(raid) + ". ") if raid else ""
    for x in quick:
        if x["q"] == q:
            x["a"], x["link"] = a.format(t=plan["dps_t"], f=plan["dps_f"], r=r), {"href": "#gs-gear", "label": plan["h2"]}
