"""/wow-forever/mon-personnage/ (2026-12-12): a player's character read from Battle.net and measured in the browser with the WoWSims engine.

payload() writes one file per class and language (assets/data/wow-char/<class>.<lang>.json): talent trees, WoWSims builds of the class, tested items per slot
(data/wow_bis_slots.json, same names and sources as the guides), hit cap and stat list (wow_stat_bench). items.json holds the icon / item level of every item.
The page itself: templates/wow_character.html, css/wow-character.css, js/wow-character.js; login: js/bm-bnet.js and wow-worker/src/bnet.ts."""
import hashlib
import json
from pathlib import Path

import wow_bis_plan
import wow_rank_ws
import wow_stat_bench

ROOT = Path(__file__).parent
PROJECT = ROOT.parent
PATH = "/wow-forever/mon-personnage/"
API = "https://wow-worker.brokenmeta.workers.dev"
CLASS_ID = {1: "warrior", 2: "paladin", 3: "hunter", 4: "rogue", 5: "priest", 7: "shaman", 8: "mage", 9: "warlock", 11: "druid"}
SLOT = {"head": 0, "neck": 1, "shoulder": 2, "back": 3, "chest": 4, "wrist": 5, "hands": 6, "waist": 7, "legs": 8, "feet": 9, "finger1": 10, "trinket1": 12, "main_hand": 14, "off_hand": 15, "ranged": 16}
STAT_IDX = {"hitrtng": [17], "critstrkrtng": [18], "hastertng": [19], "atkpwr": [14, 15], "splpwr": [5], "str": [0], "agi": [1], "int": [3], "spi": [13]}
# tree index -> guide spec id, role (the trees the engine does not measure as DPS have no simulation)
TREES = {"warrior": [("arms", "dps"), ("fury", "dps"), ("protection", "tank")], "paladin": [("holy", "heal"), ("protection", "tank"), ("retribution", "dps")],
         "hunter": [("beast-mastery", "dps"), ("marksmanship", "dps"), ("survival", "dps")], "rogue": [("assassination", "dps"), ("combat", "dps"), ("subtlety", "dps")],
         "priest": [("discipline", "heal"), ("holy", "heal"), ("shadow", "dps")], "shaman": [("elemental", "dps"), ("enhancement", "dps"), ("restoration", "heal")],
         "mage": [("arcane", "dps"), ("fire", "dps"), ("frost", "dps")], "warlock": [("affliction", "dps"), ("demonology", "dps"), ("destruction", "dps")],
         "druid": [("balance", "dps"), ("feral-combat", "dps"), ("restoration", "heal")]}

TX = {
    "fr": {
        "title": "Mon personnage WoW Forever : analyse, DPS et stuff", "desc": "Connecte Battle.net ou cherche ton personnage WoW Forever : DPS simulé, objets à viser, enchantements, plafond de toucher et talents.",
        "h1": "Mon personnage", "lede": "Ton équipement, tes talents et ta fiche, lus sur Battle.net puis simulés. Tu vois ce qui te ferait gagner le plus de DPS, dans l'ordre.",
        "login": "Se connecter avec Battle.net", "login_p": "Tu choisis ensuite l'un de tes personnages. Nous ne voyons ni ton mot de passe ni ton adresse e-mail.", "or": "ou cherche un personnage",
        "region": "Région", "name": "Prénom et nom du personnage", "ph": "ex. Judgement Judy", "go": "Analyser", "how_h": "Ce que tu obtiens",
        "how": [["Ton DPS simulé", "Des milliers de combats contre un boss niveau 63, avec ton équipement et tes talents, comparés au build de référence."],
                ["Les objets qui comptent", "Chaque objet de donjon, de raid, d'artisanat ou de réputation testé sur ton personnage, avec le DPS gagné et où le trouver."],
                ["Enchantements et talents", "Les enchantements qui manquent et les points de talent qui s'écartent du build de référence."],
                ["Stats et plafonds", "Ce que vaut chaque stat pour toi, et combien de toucher il te manque avant le plafond."]],
        "need_h": "Avant de chercher", "need": ["Le personnage doit être au moins niveau 10 et s'être déconnecté du jeu une fois.", "Blizzard met les données à jour à la déconnexion : après un nouvel objet, déconnecte-toi puis relance l'analyse.",
                 "Si ton personnage reste introuvable, active « Sites et applications de la communauté » dans la confidentialité de ton compte Battle.net."],
        "src": "Données : API officielle de Blizzard. Calculs : moteur open source WoWSims Forever, dans ton navigateur."},
    "en": {
        "title": "My WoW Forever character: analysis, DPS and gear", "desc": "Connect Battle.net or look up your WoW Forever character: simulated DPS, items to aim for, enchants, hit cap and talents.",
        "h1": "My character", "lede": "Your gear, talents and character sheet, read from Battle.net and simulated. You see what would gain you the most DPS, in order.",
        "login": "Log in with Battle.net", "login_p": "You then pick one of your characters. We see neither your password nor your e-mail address.", "or": "or look up a character",
        "region": "Region", "name": "Character's first and last name", "ph": "e.g. Judgement Judy", "go": "Analyse", "how_h": "What you get",
        "how": [["Your simulated DPS", "Thousands of fights against a level 63 boss, with your gear and talents, next to the reference build."],
                ["The items that matter", "Every dungeon, raid, crafted or reputation item tested on your character, with the DPS gained and where to get it."],
                ["Enchants and talents", "The enchants you are missing and the talent points that differ from the reference build."],
                ["Stats and caps", "What each stat is worth for you, and how much hit you still need before the cap."]],
        "need_h": "Before you search", "need": ["The character must be level 10 or more and have logged out of the game once.", "Blizzard updates the data at logout: after a new item, log out, then run the analysis again.",
                 "If your character stays missing, turn on \"Community Sites and Apps\" in your Battle.net account's privacy settings."],
        "src": "Data: Blizzard's official API. Maths: the open source WoWSims Forever engine, in your browser."},
}


def payload(out_dir, lang, classes, rows, gears, stat_names, zone_fr, zone_path, prof_info):
    """Writes the class files of one language. classes: wt_classes; rows: ranking rows; gears: {ws spec id: gear of wow_rank_ws.page}."""
    out_dir.mkdir(parents=True, exist_ok=True)
    det, _ = wow_rank_ws.load()
    store = json.loads((PROJECT / "data" / "wow_char_items.json").read_text(encoding="utf-8"))
    (out_dir / "items.json").write_text(json.dumps({"i": store["items"], "sfx": store["suffixes"]}, separators=(",", ":")), encoding="utf-8")
    pre = json.loads((ROOT / "wowsims_web" / "presets.json").read_text(encoding="utf-8"))
    info = {c["id"]: c for c in classes}
    rank = {r["spec_id"]: (i + 1, r) for i, r in enumerate(rows)}
    ench = {k: [v[lang], v["spell"], v["item"], v["icon"]] for k, v in store["enchants"].items()}

    def row(y, kind):
        """[id, name, quality, source, detail or [Alliance, Horde], page, kind, side: 1 Alliance only, 2 Horde only]"""
        k = (kind.get(y["id"]) if y["ref"] else y.get("kind")) or ""
        k = ("raid" if "/raids/" in (y.get("path") or "") else "dungeon") if k == "drop" else k
        sid = str(y["id"])
        return [y["id"], y["name"], y["q"], y["src"] or "", store["by_side"].get(sid) if k in ("vendor", "quest") and sid in store["by_side"] else y.get("extra") or "", y.get("path") or "", k, store["side"].get(sid, 0)]

    for cls, trees in TREES.items():
        view = next(d for d in det.values() if d["class"] == cls)["talents"]
        tr = [{"name": t["name"][lang], "guide": f"wow-forever/guides/{cls}/{g}/", "role": role,
               "cells": [[c["name"]["en"].lower(), c["name"][lang], c["row"], c["col"], c["max"], c["icon"], c["sid"],
                          next((i for i, x in enumerate(t["cells"]) if c.get("pre") and (x["row"], x["col"]) == tuple(c["pre"])), -1)] for c in t["cells"]]}
              for t, (g, role) in zip(view, trees)]
        builds, specs = [], {}
        for p in pre["presets"]:
            if p["spec"].split("_")[0] != cls or "feralbear" in p["id"]:
                continue
            pl = p["request"]["raid"]["parties"][0]["players"][0]
            eq = pl["equipment"]["items"] + [{}] * 17
            builds.append({"id": p["id"], "spec": p["spec"], "name": p[lang], "preset": p.get("preset") or "", "best": pre["best"].get(p["spec"]) == p["id"], "talents": pl["talentsString"],
                           "two": not eq[15].get("id"), "req": p["request"]})
        for spec in sorted({b["spec"] for b in builds}):
            kind = {it["id"]: it["from"] for it in det[spec]["items"]}
            bis = wow_rank_ws.bis_view(lang, spec, gears.get(spec) or [], zone_fr, zone_path, top=99, merge=False)
            cand = {SLOT[s["key"]]: [row(y, kind) for y in s["items"]][:16]
                    for s in (bis or {}).get("slots", [])}
            road = wow_bis_plan.road(lang, spec, zone_fr, zone_path, prof_info)
            if road:                              # the sets of the guide come first among the tested items, then the options of its ranking, then the older list
                for k, l in road.pop("cand").items():
                    seen = {x[0] for x in l}
                    cand[k] = (l + [x for x in cand.get(k, []) if x[0] not in seen])[:18]
            bench = wow_stat_bench.view(lang, spec, stat_names, ("", ""), "", "")
            hit = next(k for k in bench["bench"]["series"] if k["stat"] == "hitrtng")
            n, r = rank.get(spec, (None, {}))
            specs[spec] = {"bis": cand, "road": road, "cap": hit["cap"], "school": wow_bis_plan.school(spec), "rank": n, "of": len(rows), "guide": f"wow-forever/guides/{cls}/{r['guide_spec']}/" if r.get("guide_spec") else "",
                           "stats": [[x["stat"], x["label"], STAT_IDX[x["stat"]], x["color"]] for x in bench["rows"]]}
        data = {"cls": cls, "name": info[cls]["name"][lang], "color": info[cls].get("color") or "#8a6cff", "trees": tr, "builds": builds, "specs": specs, "ench": ench}
        (out_dir / f"{cls}.{lang}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    h = hashlib.sha256()                      # cache-buster of these files: their own content, not the stylesheet's
    for f in [out_dir / "items.json", *sorted(out_dir.glob(f"*.{lang}.json"))]:
        h.update(f.read_bytes())
    return h.hexdigest()[:10]
