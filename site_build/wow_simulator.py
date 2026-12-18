"""/wow-forever/simulateur-dps/ (2026-12-18): the WoWSims engine in the browser, on a character read from Battle.net or on one of the WoWSims builds.

payload() writes assets/data/wow-sim/<class>.<lang>.json (items the class can search and wear) and names.<lang>.json (spells and items of the damage
table), from data/wow_sim_items.json (wowsims_rank/sim_items.py). Builds, tested items, enchants and talent trees come from wow_char.payload().
The page itself: templates/wow_simulator.html, css/wow-simulator.css, js/wow-sim-core.js + js/wow-sim-bench.js; login: js/bm-bnet.js."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).parent
PROJECT = ROOT.parent
PATH = "/wow-forever/simulateur-dps/"
ORDER = ["warrior", "rogue", "hunter", "shaman", "paladin", "druid", "mage", "warlock", "priest"]
CLASS_NO = {"warrior": 1, "paladin": 2, "hunter": 3, "rogue": 4, "priest": 5, "shaman": 7, "mage": 8, "warlock": 9, "druid": 11}
# what each class can wear: armour types 1 cloth 2 leather 3 mail 4 plate; weapons as the engine numbers them (1 axe 2 dagger 3 fist 4 mace 5 held 6 polearm 7 shield 8 staff 9 sword);
# T: two-handers among them (data/wow_items/proficiency.json); ranged: 1 bow 2 crossbow 3 gun 4 thrown 5 wand 6 idol 7 libram 8 totem
WEAR = {
    "warrior": {"a": 4, "w": {1, 2, 3, 4, 6, 7, 8, 9}, "two": {1, 4, 6, 8, 9}, "r": {1, 2, 3, 4}, "dual": True},
    "paladin": {"a": 4, "w": {1, 4, 5, 6, 7, 9}, "two": {1, 4, 6, 9}, "r": {7}, "dual": False},
    "hunter": {"a": 3, "w": {1, 2, 3, 5, 6, 8, 9}, "two": {1, 6, 8, 9}, "r": {1, 2, 3, 4}, "dual": True},
    "rogue": {"a": 2, "w": {1, 2, 3, 4, 5, 9}, "two": set(), "r": {1, 2, 3, 4}, "dual": True},
    "priest": {"a": 1, "w": {2, 4, 5, 8}, "two": {8}, "r": {5}, "dual": False},
    "shaman": {"a": 3, "w": {1, 2, 3, 4, 5, 7, 8}, "two": {1, 4, 8}, "r": {8}, "dual": True},
    "mage": {"a": 1, "w": {2, 5, 8, 9}, "two": {8}, "r": {5}, "dual": False},
    "warlock": {"a": 1, "w": {2, 5, 8, 9}, "two": {8}, "r": {5}, "dual": False},
    "druid": {"a": 2, "w": {2, 3, 4, 5, 6, 8}, "two": {4, 6, 8}, "r": {6}, "dual": False},
}

TX = {
    "fr": {
        "title": "Simulateur DPS WoW: Forever : simuler mon personnage",
        "desc": "Simulateur DPS WoW Forever : cherche ton personnage ou connecte Battle.net, change objets et talents, et lance des milliers de combats avec WoWSims.",
        "h1": "Simulateur DPS",
        "lede": "Écris le nom de ton personnage : son équipement et ses talents arrivent de Battle.net. Change ce que tu veux, le moteur WoWSims te dit ce que tu gagnes.",
        "region": "Région", "name": "Prénom et nom du personnage", "ph": "ex. Judgement Judy", "go": "Charger",
        "noserver": "Pas de serveur à indiquer : dans WoW Forever, un personnage se trouve avec son prénom, son nom et sa région.",
        "login": "Se connecter avec Battle.net", "login_p": "Tu choisis ensuite l'un de tes personnages. Nous ne voyons ni ton mot de passe ni ton adresse e-mail.",
        "b_h": "Ou pars d'un build", "b_p": "Sans personnage : l'équipement et les talents des builds WoWSims, à modifier comme tu veux. Le nombre est leur DPS dans notre classement.",
        "how_h": "Comment ça marche",
        "how": [["Un vrai moteur", "WoWSims Forever, libre et utilisé par les théoriciens du jeu, tourne dans ton navigateur. C'est lui qui calcule aussi notre tier list."],
                ["Des combats complets", "Boss de niveau 63, rotation du build, phase d'exécution sur les derniers 20 %. Tu règles la durée, le nombre de cibles, les buffs et les consommables."],
                ["Des écarts fiables", "Deux essais utilisent les mêmes tirages au sort. Un écart vient donc de ton changement ; la marge d'erreur reste affichée."]],
        "lim_h": "Ce qu'il faut savoir",
        "lim": ["Les calculs sont au niveau 60. Un personnage plus bas peut consulter son équipement, puis partir d'un build.", "Les soins et la menace ne sont pas simulés : un soigneur ou un tank peut tester un build DPS de sa classe.",
                "La rotation est celle du build de référence choisi. Elle ne s'adapte pas au nombre de cibles.", "Blizzard met ton équipement à jour quand tu te déconnectes du jeu."],
        "full": "Pour un plan complet, avec chaque objet testé et ta route vers le BiS :", "full_a": "Mon personnage",
        "src": "Données : API officielle de Blizzard. Calculs : {a}, licence MIT.", "noscript": "Le simulateur a besoin de JavaScript."},
    "en": {
        "title": "WoW: Forever DPS simulator: simulate your character",
        "desc": "WoW Forever DPS simulator: look up your character or connect Battle.net, change items and talents, and run thousands of fights with WoWSims.",
        "h1": "DPS simulator",
        "lede": "Type your character's name: its gear and talents come from Battle.net. Change anything you like, and the WoWSims engine tells you what you gain.",
        "region": "Region", "name": "Character's first and last name", "ph": "e.g. Judgement Judy", "go": "Load",
        "noserver": "No realm to enter: in WoW Forever, a character is found by first name, last name and region.",
        "login": "Log in with Battle.net", "login_p": "You then pick one of your characters. We see neither your password nor your e-mail address.",
        "b_h": "Or start from a build", "b_p": "No character needed: the gear and talents of the WoWSims builds, yours to change. The number is their DPS in our ranking.",
        "how_h": "How it works",
        "how": [["A real engine", "WoWSims Forever, open source and used by the game's theorycrafters, runs in your browser. It also computes our tier list."],
                ["Full fights", "A level 63 boss, the build's rotation, an execute phase over the last 20%. You set the length, the number of targets, the buffs and the consumables."],
                ["Gaps you can trust", "Two runs use the same random draws, so a gap comes from what you changed; the margin of error is always shown."]],
        "lim_h": "Good to know",
        "lim": ["The maths are done at level 60. A lower character can view its gear, then start from a build.", "Healing and threat are not simulated: a healer or a tank can try a DPS build of their class.",
                "The rotation is the one of the chosen reference build. It does not adapt to the number of targets.", "Blizzard updates your gear when you log out of the game."],
        "full": "For a complete plan, with every item tested and your road to BiS:", "full_a": "My character",
        "src": "Data: Blizzard's official API. Maths: {a}, MIT license.", "noscript": "The simulator needs JavaScript."},
}


def door(lang, classes):
    """The builds of the start screen: [{id, name, icon, color, builds: [[build id, spec, preset, dps or None]]}], one row per class."""
    pre = json.loads((ROOT / "wowsims_web" / "presets.json").read_text(encoding="utf-8"))
    dps = {r["label"]: r["dps"] for r in json.loads((PROJECT / "data" / "wow_ranking_wowsims_by_spec.json").read_text(encoding="utf-8"))["specs"]}
    info = {c["id"]: c for c in classes}
    out = []
    for cls in ORDER:
        rows = []
        for p in pre["presets"]:
            if p["spec"].split("_")[0] != cls or "feralbear" in p["id"]:
                continue
            c = info[cls]["name"][lang]
            spec = p[lang].removeprefix(c + " ").removesuffix(" " + c)
            rows.append({"id": p["id"], "sid": p["spec"], "spec": spec, "preset": p["preset"] if p.get("preset") not in (None, "", "Default") else "", "dps": dps.get(p["id"])})
        n = {}
        for r in rows:
            n[r["spec"]] = n.get(r["spec"], 0) + 1
        for r in rows:                              # the preset name only helps when the spec has several
            r["preset"] = r["preset"] if n[r["spec"]] > 1 else ""
        rows.sort(key=lambda r: -(r["dps"] or 0))
        out.append({"id": cls, "name": info[cls]["name"][lang], "color": info[cls].get("color") or "#8a6cff", "builds": rows})
    return out


RACE_ENUM = {"human": "Human", "orc": "Orc", "dwarf": "Dwarf", "nightelf": "NightElf", "undead": "Undead", "tauren": "Tauren", "gnome": "Gnome", "troll": "Troll",
             "skyborne-alliance": "HighOrderSkyborne", "skyborne-horde": "WindshaperSkyborne"}


def races(lang):
    """[[engine race, name, classes, side: 1 Alliance, 2 Horde]] for the race list of the bench."""
    who = json.loads((PROJECT / "data" / "wow_racials.json").read_text(encoding="utf-8"))["races"]
    out = []
    for r in json.loads((PROJECT / "data" / "wow_races.json").read_text(encoding="utf-8"))["races"]:
        k = "skyborne-" + r["faction"] if r["key"] == "skyborne" else r["key"]
        if k in who:
            out.append([RACE_ENUM[k], r["name"][lang], who[k]["classes"], 2 if r["faction"] == "horde" else 1])
    return out


# engine stat index -> short name on an enchant (several enchants share a name and differ by their stat)
STATS = {0: ("Force", "Strength"), 1: ("Agilité", "Agility"), 2: ("Endurance", "Stamina"), 3: ("Intelligence", "Intellect"), 4: ("soins", "healing"), 5: ("puissance des sorts", "spell power"), 6: ("dégâts Arcanes", "Arcane damage"), 7: ("dégâts Feu", "Fire damage"), 8: ("dégâts Givre", "Frost damage"), 9: ("dégâts Sacré", "Holy damage"), 10: ("dégâts Nature", "Nature damage"), 11: ("dégâts Ombre", "Shadow damage"),
         12: ("pénétration des sorts", "spell penetration"), 13: ("Esprit", "Spirit"), 14: ("puissance d'attaque", "attack power"), 15: ("PA à distance", "ranged attack power"), 17: ("toucher", "hit"), 18: ("critique", "crit"), 19: ("hâte", "haste"), 21: ("expertise", "expertise"), 22: ("défense", "defense"), 23: ("blocage", "block"), 24: ("valeur de blocage", "block value"), 25: ("esquive", "dodge"), 26: ("parade", "parry"), 27: ("armure", "armor"), 28: ("armure", "armor"), 38: ("armure", "armor"),
         29: ("vie", "health"), 30: ("mana", "mana"), 31: ("mana / 5 s", "mana / 5 s"), 32: ("rés. Arcanes", "Arcane res."), 33: ("rés. Feu", "Fire res."), 34: ("rés. Givre", "Frost res."), 35: ("rés. Nature", "Nature res."), 36: ("rés. Ombre", "Shadow res."), 37: ("dégâts d'arme", "weapon damage")}


def payload(out_dir, lang):
    out_dir.mkdir(parents=True, exist_ok=True)
    db = json.loads((PROJECT / "data" / "wow_sim_items.json").read_text(encoding="utf-8"))
    side = json.loads((PROJECT / "data" / "wow_char_items.json").read_text(encoding="utf-8"))["side"]
    def bonus(l):
        base = {i: v for i, v in l if i in (0, 1, 2, 3, 13)}
        every = len(base) == 5 and len(set(base.values())) == 1
        out = [f"{l[0][1]:+g} " + ("toutes caractéristiques" if lang == "fr" else "all stats")] if every else []
        return ", ".join(out + [f"{v:+g} {STATS[i][lang == 'en']}" for i, v in l if i in STATS and not (every and i in base) and not (i == 15 and [14, v] in l) and not (i == 4 and [5, v] in l)])

    h = hashlib.sha256()

    def write(name, data):
        raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        (out_dir / name).write_bytes(raw)
        h.update(raw)

    tr = lambda v: [(v[1] or v[0]) if lang == "fr" else v[0], v[2]]
    write(f"names.{lang}.json", {"s": {k: tr(v) for k, v in db["spells"].items()}, "i": {k: tr(v) for k, v in db["others"].items()}})
    for cls, w in WEAR.items():
        rows = []
        for iid, en, fr, typ, q, arm, weap, hand, rng, only in db["items"]:
            if only and CLASS_NO[cls] not in only:
                continue
            if typ in (1, 3, 5, 6, 7, 8, 9, 10) and arm > w["a"]:
                continue
            spot = 0                                 # weapons: 1 main hand, 2 off hand, 3 both
            if typ == 13:
                if weap not in w["w"] or hand == 4 and weap not in w["two"]:
                    continue
                held = weap in (5, 7)
                spot = 2 if held or hand == 3 else 1 if hand in (1, 4) or not w["dual"] else 3
                if spot == 2 and not held and not w["dual"]:
                    continue
            if typ == 14 and rng not in w["r"]:
                continue
            name = (fr or en) if lang == "fr" else en
            rows.append([iid, name, typ, q, spot, side.get(str(iid), 0)] + ([en] if name != en else []))
        write(f"{cls}.{lang}.json", {"items": rows, "ench": {k: [v[0], bonus(v[2])] for k, v in db["ench"].items() if not v[1] or CLASS_NO[cls] in v[1]}})
    return h.hexdigest()[:10]
