"""Builder Craft, /wow-forever/optimisation/ (2026-12-18, replaces the old "Item builder"): build a level 60 character from nothing or from a WoWSims build
(items, enchants, talents), read its character sheet and fight it with the WoWSims engine, save builds and compare them.

Same engine, same page script as the DPS simulator (js/wow-sim-bench.js, its "craft" mode) and same data files (wow_char.payload, wow_simulator.payload).
payload() adds assets/data/wow-sim/craft.<lang>.json: stats, weapon, source, level and set of each item (data/wow_craft_items.json, wowsims_rank/craft_items.py)."""
import hashlib
import json
from pathlib import Path

import wow_simulator

ROOT = Path(__file__).parent
PROJECT = ROOT.parent
PATH = "/wow-forever/optimisation/"
# the specs of a class, in the order of its talent trees: id (also ?s=<class>-<id>), WoWSims spec or None, character sheet, name
SPECS = {
    "warrior": [("arms", "warrior_arms", "melee", "Armes", "Arms"), ("fury", "warrior_fury", "melee", "Fureur", "Fury"), ("protection", None, "tank", "Protection", "Protection")],
    "rogue": [("assassination", "rogue_assassination", "melee", "Assassinat", "Assassination"), ("combat", "rogue_combat", "melee", "Combat", "Combat"), ("subtlety", "rogue_subtlety", "melee", "Finesse", "Subtlety")],
    "hunter": [("beast-mastery", "hunter_beastmastery", "ranged", "Maîtrise des bêtes", "Beast Mastery"), ("marksmanship", "hunter_marksmanship", "ranged", "Précision", "Marksmanship"), ("survival", "hunter_melee", "melee", "Survie", "Survival")],
    "shaman": [("elemental", "shaman_elemental", "spell", "Élémentaire", "Elemental"), ("enhancement", "shaman_enhancement", "melee", "Amélioration", "Enhancement"), ("restoration", None, "heal", "Restauration", "Restoration")],
    "paladin": [("holy", None, "heal", "Sacré", "Holy"), ("protection", None, "tank", "Protection", "Protection"), ("retribution", "paladin_retribution", "melee", "Vindicte", "Retribution")],
    "druid": [("balance", "druid_balance", "spell", "Équilibre", "Balance"), ("feral-combat", "druid_feral", "melee", "Farouche", "Feral"), ("restoration", None, "heal", "Restauration", "Restoration")],
    "mage": [("arcane", "mage_arcane", "spell", "Arcanes", "Arcane"), ("fire", "mage_fire", "spell", "Feu", "Fire"), ("frost", "mage_frost", "spell", "Givre", "Frost")],
    "warlock": [("affliction", "warlock_affliction", "spell", "Affliction", "Affliction"), ("demonology", "warlock_demonology", "spell", "Démonologie", "Demonology"), ("destruction", "warlock_destruction", "spell", "Destruction", "Destruction")],
    "priest": [("discipline", None, "heal", "Discipline", "Discipline"), ("holy", None, "heal", "Sacré", "Holy"), ("shadow", "priest_shadow", "spell", "Ombre", "Shadow")],
}
PROF = {1: ("alchemy", "Alchimie", "Alchemy"), 2: ("blacksmithing", "Forge", "Blacksmithing"), 3: ("enchanting", "Enchantement", "Enchanting"), 4: ("engineering", "Ingénierie", "Engineering"), 5: ("herbalism", "Herboristerie", "Herbalism"),
        8: ("leatherworking", "Travail du cuir", "Leatherworking"), 9: ("mining", "Minage", "Mining"), 10: ("skinning", "Dépeçage", "Skinning"), 11: ("tailoring", "Couture", "Tailoring")}
KIND = {"r": ("Raid", "Raid"), "d": ("Donjon", "Dungeon"), "c": ("Artisanat", "Crafted"), "p": ("Réputation", "Reputation"), "q": ("Quête", "Quest"), "v": ("Vendeur", "Vendor"), "j": ("JcJ", "PvP"), "w": ("Butin du monde", "World drop")}

TX = {
    "fr": {
        "title": "Builder Craft WoW Forever : crée et simule ton build", "name": "Builder Craft",
        "desc": "Builder Craft WoW Forever : choisis ta spé, équipe chaque emplacement, place tes talents, lis tes stats et simule ton build avec le moteur WoWSims.",
        "h1": "Builder Craft",
        "lede": "Choisis ta spé, équipe chaque emplacement, place tes 51 points de talent, puis lance le combat. Tu vois ce que ton build vaut vraiment.",
        "pick": "Choisis ta spécialisation", "from": "Commencer avec", "ref": "Un build de référence", "zero": "Rien du tout", "tag": {"tank": "fiche seule", "heal": "fiche seule"},
        "from_p": "Le build de référence arrive équipé, avec ses talents. Les tanks et les soigneurs commencent sans équipement : leur fiche de stats est calculée, pas leur menace ni leurs soins.",
        "mine_h": "Mes builds", "char_h": "Ou pars de ton personnage", "region": "Région", "pname": "Prénom et nom du personnage", "ph": "ex. Judgement Judy", "go": "Charger", "login": "Se connecter avec Battle.net", "noscript": "Builder Craft a besoin de JavaScript.",
        "how_h": "Comment ça marche",
        "how": [["Plus de 4 800 objets", "Raids, donjons, artisanat, réputations, quêtes et JcJ. Filtre par provenance et par stat, ou pars des objets déjà testés pour ta spé."],
                ["Une vraie fiche", "Le moteur WoWSims calcule ta puissance, ton toucher, ton critique et tes bonus de set, talents, race et buffs compris."],
                ["Des essais comparables", "Chaque simulation s'ajoute à la liste. Enregistre tes builds, puis compare-les tous dans les mêmes conditions de combat."]],
        "lim_h": "Ce qu'il faut savoir",
        "lim": ["Tout est calculé au niveau 60, contre un boss de niveau 63.", "La rotation vient du build de référence choisi dans l'onglet Simulation. Un build très différent peut mériter une autre rotation.",
                "Les objets du contenu pas encore ouvert sont cachés. Une case permet de les afficher.", "Les objets à suffixe aléatoire (« du tigre », « de l'ours ») ne sont pas proposés.", "Tu peux garder 10 builds : dans ton navigateur, ou sur ton compte si tu te connectes avec Battle.net. Le lien de partage contient le build entier."],
        "sim": "Pour analyser ton personnage actuel :", "sim_a": "Simulateur DPS", "src": "Objets et calculs : {a}, licence MIT."},
    "en": {
        "title": "WoW Forever Builder Craft: make and simulate your build", "name": "Builder Craft",
        "desc": "WoW Forever Builder Craft: pick your spec, gear every slot, spend your talents, read your stats and simulate your build with the WoWSims engine.",
        "h1": "Builder Craft",
        "lede": "Pick your spec, gear every slot, spend your 51 talent points, then start the fight. You see what your build is really worth.",
        "pick": "Pick your specialization", "from": "Start with", "ref": "A reference build", "zero": "Nothing at all", "tag": {"tank": "sheet only", "heal": "sheet only"},
        "from_p": "The reference build comes geared, with its talents. Tanks and healers start without gear: their character sheet is worked out, not their threat or healing.",
        "mine_h": "My builds", "char_h": "Or start from your character", "region": "Region", "pname": "Character's first and last name", "ph": "e.g. Judgement Judy", "go": "Load", "login": "Log in with Battle.net", "noscript": "Builder Craft needs JavaScript.",
        "how_h": "How it works",
        "how": [["More than 4,800 items", "Raids, dungeons, crafting, reputations, quests and PvP. Filter by source and by stat, or start from the items already tested for your spec."],
                ["A real character sheet", "The WoWSims engine works out your power, hit, crit and set bonuses, with talents, race and buffs included."],
                ["Runs you can compare", "Every simulation joins the list. Save your builds, then compare them all under the same fight conditions."]],
        "lim_h": "Good to know",
        "lim": ["Everything is worked out at level 60, against a level 63 boss.", "The rotation comes from the reference build chosen in the Simulation tab. A very different build may deserve another rotation.",
                "Items from content that is not open yet are hidden. A checkbox shows them.", "Items with a random suffix (\"of the Tiger\", \"of the Bear\") are not offered.", "You can keep 10 builds: in your browser, or on your account if you log in with Battle.net. The share link holds the whole build."],
        "sim": "To analyse your current character:", "sim_a": "DPS simulator", "src": "Items and maths: {a}, MIT license."},
}


def door(lang, classes):
    """The start screen: [{id, name, color, specs: [(slug, name, sheet, dps or None)]}]"""
    best = {}
    for c in wow_simulator.door(lang, classes):
        for b in c["builds"]:
            best[b["sid"]] = max(best.get(b["sid"], 0), b["dps"] or 0)
    info = {c["id"]: c for c in classes}
    return [{"id": c, "name": info[c]["name"][lang], "color": info[c].get("color") or "#8a6cff",
             "specs": [{"slug": s, "name": n if lang == "fr" else e, "sheet": k, "dps": best.get(ws)} for s, ws, k, n, e in SPECS[c]]} for c in wow_simulator.ORDER]


def max_button(lang, spec):
    """[[label, talents, race]]: the ranking's best build (data/wow_max_dps.json); the button sets the race too, the best talents depend on it."""
    import wow_rank_ws
    f = PROJECT / "data" / "wow_max_dps.json"
    m = json.loads(f.read_text(encoding="utf-8"))["specs"].get(spec) if f.exists() else None
    return [["DPS max, " + wow_rank_ws.RACES.get(m["race"], (m["race"],) * 2)[lang == "en"], m["talents"], m["race"]]] if m else []


def specs(lang):
    """For the script: {class: [[slug, WoWSims spec or "", sheet, name, [[tank build name, talents]]]]}"""
    tanks = {}
    for r in json.loads((PROJECT / "data" / "wow_tanks_wowsims.json").read_text(encoding="utf-8"))["rows"]:
        c = r["spec"].split("_")[0]
        if c != "druid":                              # the feral tree has its DPS builds
            tanks.setdefault(c, []).append([r["preset"].split(" - ")[-1], r["talents"]])
    fr = {"Offensive": "Offensif", "Balanced": "Équilibré", "Default": "WoWSims"} if lang == "fr" else {"Default": "WoWSims"}
    return {c: [[s, ws or "", k, n if lang == "fr" else e, [[fr.get(x, x), t] for x, t in tanks.get(c, [])] if k == "tank" else max_button(lang, ws) if ws else []] for s, ws, k, n, e in l] for c, l in SPECS.items()}


def payload(out_dir, lang, zone_fr):
    en = lang == "en"
    db = json.loads((PROJECT / "data" / "wow_craft_items.json").read_text(encoding="utf-8"))
    cs = json.loads((PROJECT / "data" / "wow_items" / "class_sets.json").read_text(encoding="utf-8"))["sets"]
    items = {}
    for iid, (st, wpn, kinds, src, req, sid, fl) in db["items"].items():
        if not kinds:
            txt = ("Provenance inconnue", "Unknown source")[en]
        elif kinds[0] == "c":
            txt = KIND["c"][en] + (" : " if not en else ": ") + PROF[src[0]][1 + en]
        elif kinds[0] in "rdw":
            txt = ", ".join(x for x in (zone_fr(src[0], lang), src[1]) if x) or KIND[kinds[0]][en]
        else:
            txt = ", ".join([KIND[kinds[0]][en], *[x for x in src if x]]) if src[0] != KIND[kinds[0]][en] else src[0]
        items[iid] = [st, wpn, kinds, txt, req, sid, fl]
    sets = {}
    for sid, name in db["sets"].items():
        s = cs.get(sid)
        sets[sid] = [((s.get("name_fr") if not en else "") or s["name"]) if s else name, s["bonus"][lang] if s and s.get("bonus") else []]
    stats = {k: v[en][0].upper() + v[en][1:] for k, v in wow_simulator.STATS.items() if k != 28}
    raw = json.dumps({"i": items, "sets": sets, "st": stats, "src": {k: v[en] for k, v in KIND.items()}}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    (out_dir / f"craft.{lang}.json").write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()[:10]
