"""The talent trees of a build as a "holo matrix" (2026-12-12, user request: a futuristic talent section). Used by the macro wow_talent_macros.matrix on the spec
guides and the ranking's spec pages; css/wow-talent-matrix.css and js/wow-talent-matrix.js do the look and the reading head.

build() only places things: every talent is a node at its real tier and column, the ring around it is cut in as many segments as the talent has ranks, the conduits
between nodes are the game's prerequisites, the rail on the left is the points a tier asks for. Nothing on the panel suggests an order of spending: we do not measure one."""
CW, RH, RAIL, TOP = 58, 62, 38, 34          # column pitch, tier pitch, rail width, centre of the first tier (SVG units; the CSS works in % of the panel)
TX = {
    "fr": {"points": "points", "point": "point", "tier": "Palier", "need": "{n} points requis dans l'arbre", "need0": "sans prérequis de points", "rank": "rang", "ranks": "rangs", "taken": "pris", "max": "rang max",
           "not": "non pris", "opt": "au choix", "reco": "recommandé", "read": "Lecture", "at": "Effet au rang {n}", "wh": "Fiche Wowhead", "empty": "Aucun point", "pre": "demande {t}",
           "hint": "Touche ou survole un talent pour lire son effet.", "gap": "chiffres incomplets dans les données du client de jeu pour ce talent.", "src": "Textes du client de jeu ; la fiche Wowhead fait foi après un correctif.", "dist": "Répartition des points", "on": "pris par le build", "off": "non pris"},
    "en": {"points": "points", "point": "point", "tier": "Tier", "need": "{n} points needed in the tree", "need0": "no points needed", "rank": "rank", "ranks": "ranks", "taken": "taken", "max": "max rank",
           "not": "not taken", "opt": "optional", "reco": "recommended", "read": "Readout", "at": "Effect at rank {n}", "wh": "Wowhead page", "empty": "No points", "pre": "needs {t}",
           "hint": "Tap or hover a talent to read its effect.", "gap": "the game client data is missing numbers for this talent.", "src": "Text from the game client; after a hotfix the Wowhead page is the reference.", "dist": "Where the points go", "on": "taken by the build", "off": "not taken"},
}


def _ids(v):
    v = v if isinstance(v, list) else ([v] if v else [])
    return [x["id"] if isinstance(x, dict) else x for x in v]


def _ring(n, mx):
    """stroke-dasharray of the lit part of a ring of `mx` segments (the circle has pathLength = mx)."""
    if mx <= 1:
        return "1 0" if n else "0 1"
    return " ".join([".84 .16"] * n) + f" 0 {mx}" if n else f"0 {mx}"


def build(trees, lang):
    """trees = [{spec: {name}, cells: [{t, mark, points}], ...}] (wow_rank_ws.talent_view or wow_guides.template_tree) -> the view of the macro."""
    t = TX[lang]
    out, best = [], None
    for tr in trees:
        rows = max(c["t"]["row"] for c in tr["cells"])
        w, h = RAIL + 4 * CW, 2 * TOP + (rows - 1) * RH
        pos = {c["t"]["id"]: (RAIL + CW / 2 + (c["t"]["col"] - 1) * CW, TOP + (c["t"]["row"] - 1) * RH) for c in tr["cells"]}
        by = {c["t"]["id"]: c for c in tr["cells"]}
        nodes, links, tiers = [], [], []
        for c in tr["cells"]:
            x = c["t"]
            on, mx = bool(c["mark"]), x["max_rank"]
            pts = c["points"] or 0
            need = max([g.get("points") or 0 for g in (x.get("gates") or [])] or [0])
            pre = [p for p in _ids(x.get("requires")) if p in pos]
            for p in pre:
                (x1, y1), (x2, y2) = pos[p], pos[x["id"]]
                d = f"M{x1:g} {y1:g}H{x2:g}" if y1 == y2 else (f"M{x1:g} {y1:g}V{y2:g}" if x1 == x2 else f"M{x1:g} {y1:g}V{y2 - RH / 2:g}H{x2:g}V{y2:g}")
                links.append({"d": d, "hot": on and bool(by[p]["mark"])})
            if on:
                rank = f"{pts}/{mx}" if pts else (f"{mx} {t['rank'] if mx == 1 else t['ranks']}")
            else:
                rank = f"0/{mx}"
            at = pts or mx                                    # a talent the build does not take is described at its highest rank
            desc = (x.get("desc") or {}).get(lang) or []
            meta = f"{t['tier']} {x['row']} · " + (t["need"].format(n=need) if need else t["need0"])
            if pre:
                meta += " · " + t["pre"].format(t=by[pre[0]]["t"]["name"][lang])
            state = (t["opt"] if c["mark"] == "option" else (t["taken"] if pts else t["reco"])) if on else t["not"]
            n = {"x": round(100 * pos[x["id"]][0] / w, 2), "y": round(100 * pos[x["id"]][1] / h, 2), "name": x["name"][lang], "icon": x.get("icon"), "max": mx, "pts": pts, "on": on,
                 "opt": c["mark"] == "option", "ring": _ring((pts or mx) if on else 0, mx), "base": _ring(mx, mx), "rank": rank, "row": x["row"], "state": state, "meta": meta,
                 "at": t["at"].format(n=f"{at}/{mx}") if desc else "", "desc": desc[min(at, len(desc)) - 1] if desc else "", "sid": x.get("sid"), "tree": tr["spec"]["name"][lang], "cap": on and mx == 1}
            if "…" in n["desc"]:          # a value the client tables could not resolve: never print a sentence with holes
                n["at"], n["desc"] = ("Effet" if lang == "fr" else "Effect"), t["gap"]
            nodes.append(n)
            if on and (best is None or (x["row"], mx == 1) > best[0]):
                best = ((x["row"], mx == 1), n)
        total = tr["pts"] if tr.get("pts") is not None else sum(c["points"] or 0 for c in tr["cells"] if c["mark"])
        for r in range(1, rows + 1):
            here = [c for c in tr["cells"] if c["t"]["row"] == r]
            lit = [c for c in here if c["mark"]]
            gate = max([g.get("points") or 0 for c in here for g in (c["t"].get("gates") or [])] or [0])
            tiers.append({"y": TOP + (r - 1) * RH, "gate": gate, "lit": bool(lit), "x": max(pos[c["t"]["id"]][0] for c in lit) if lit else 0, "row": r})
        deep = max([x["y"] for x in tiers if x["lit"]] or [0])
        out.append({"name": tr["spec"]["name"][lang], "pts": total, "used": any(c["mark"] for c in tr["cells"]), "w": w, "h": h, "rows": rows, "rail": RAIL - 10, "top": TOP, "deep": deep,
                    "nodes": nodes, "links": sorted(links, key=lambda x: x["hot"]), "tiers": tiers})
    total = sum(x["pts"] for x in out)
    first = best[1] if best else None
    return {"trees": out, "total": total, "tx": t, "first": first, "src": any(n["desc"] for x in out for n in x["nodes"]), "opt": any(n["opt"] for x in out for n in x["nodes"])}
