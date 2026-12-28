"""Build the WoW: Forever raid loot pages data (data/wow_raids/raids.json).

Input (nothing is invented):
  - data/wow_wowhead_raw/raid_<zone>.json      loot (drops + quest rewards) and the NPC list of a raid, read from the Wowhead
                                                 Forever zone page, with the items' real Forever stats and icons
  - data/wow_wowhead_raw/raid_<zone>_fr.json   the same NPCs' French names, read from fr.wowhead.com's copy of the same page
  - data/wow_talents_raw/<build>/...           beta client tables: item type labels (SkillLine)

Bosses: a raid boss is an NPC with classification == 3 ("world boss" tier in Wowhead's own data) -- unlike dungeons, where every
named creature (boss or not) is tagged the same as trash, so this signal only exists for raids. A handful of classification-3
entries are not real encounters (a phase-2 "image" add, a zone-wide placeholder) and are excluded by name below since the data
gives no other way to tell them apart; every exclusion is listed so it can be checked against Wowhead directly.

Per-boss loot: an item is attributed to a boss only when that boss's exact name appears in the item's own `sourcemore` data on
Wowhead. Most Molten Core items have no such attribution yet in Wowhead's Forever database -- presumably because the raid, being
level-60 content, has not really been cleared during this low-level beta. Unattributed items are still listed, just without a
named source, rather than guessed at.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

P = Path(__file__).resolve().parent
BUILD = "1.60.1.69913"
RAW = P / "data" / "wow_talents_raw" / BUILD
WH = P / "data" / "wow_wowhead_raw"
OUT = P / "data" / "wow_raids"

RAIDS = {16871: ("barrow-deeps", "The Barrow Deeps"), 16597: ("hyjal-summit", "Hyjal Summit"), 2159: ("onyxias-lair", "Onyxia's Lair"),
         2717: ("molten-core", "Molten Core")}                      # zone id -> (slug, Wowhead's English zone title, for reference)

# Raids opened on 9 Dec 2026: Wowhead's zone pages carry no drop list yet, so the loot comes from Wowhead's own per-boss loot
# guides, captured with each item's Forever tooltip (item level, class/subclass) and stats -> data/wow_wowhead_raw/raidguide_<zone>.json
GUIDE_RAIDS = {
    16871: "https://www.wowhead.com/forever/guide/raids/barrow-deeps/rewards-loot-item-levels",
    16597: "https://www.wowhead.com/forever/guide/raids/hyjal-summit/rewards-loot-item-levels",
    2159: "https://www.wowhead.com/forever/guide/raids/onyxias-lair-overview",
}
# Images: Wowhead screenshot uploads used by Wowhead's own raid guides (read 10 Dec 2026). The boss shots are model renders;
# Wowhead still shows one shared placeholder (1300023 / 1300026) for the bosses it has no picture of: those get no portrait.
RAID_MEDIA = {
    16871: {"hero": "1311499.png", "art": "1312456.png", "maps": ["1312452.jpg"], "shots": {}},
    16597: {"hero": "1300026.jpg", "art": "1312449.png", "maps": ["1312455.jpg", "1312454.jpg"],
            "shots": {"Bandalar": "1312451.jpg", "Old Gloomlurker": "1312459.jpg", "Kathris the Haunted": "1312461.png",
                      "Elder Minderel": "1312462.jpg", "Ancient of Decay": "1312463.jpg", "Sylvestris Dusksong": "1312464.png",
                      "Gharalis the Abyssal": "1312466.png", "Anara Chillwind": "1312450.png", "Tracker Stillwind": "1312467.png",
                      "Nythus the Dreambound": "1312460.png", "The Wild King": "1312448.jpg"}},
    2159: {"hero": "79191.jpg", "art": None, "maps": [], "shots": {"Onyxia": "79191.jpg"}},
}
# Bosses behind the Barrow Deeps door (Brooch of the Wardens + The Watchers reputation), per Wowhead's overview guide
LOCKED = {16871: ["Ravus and Darlissa", "Del'lynar Songwood", "Sonya Darkhallow", "Umbrinoth"]}
# Weekly reset, the same for every raid of a region (Blizzard, 4 Dec 2026, relayed by Wowhead's guides)
RESETS = [("EU", {"fr": "mercredi 04:00 GMT", "en": "Wednesday 04:00 GMT"}), ("NA", {"fr": "mardi 07:00 PST", "en": "Tuesday 07:00 PST"}),
          ("KR", {"fr": "jeudi 08:00 KST", "en": "Thursday 08:00 KST"}), ("TW", {"fr": "jeudi 07:00 CST", "en": "Thursday 07:00 CST"})]

GUIDE_NOTE = {
    "note": {"fr": "Raid ouvert le 9 décembre 2026. Le butin par boss vient de Wowhead, complété au fil des découvertes des joueurs : un boss sans objet listé n'a simplement pas encore été documenté. Les objets vont du niveau 65 au niveau 72 selon le boss, quelques pièces rares sont de niveau 75.",
             "en": "Raid opened on December 9, 2026. Loot per boss comes from Wowhead, filled in as players discover items: a boss with no item listed simply has not been documented yet. Items range from item level 65 to 72 depending on the boss, a few rare ones are item level 75."},
    "method": {"fr": ["Liste et ordre des boss : guide du raid sur Wowhead, qui précise que l'ordre réel n'est pas encore confirmé.",
                      "Butin : tableaux « loot by boss » du guide Wowhead. Pour chaque objet, les stats, le niveau d'objet et le taux de drop viennent de sa fiche Forever sur Wowhead, lue le 10 décembre 2026, puis complétée le 18 décembre avec les listes de butin des pages de zone et les fiches des objets, et le 28 décembre pour les trois derniers boss de Barrow Deeps.",
                      "Les jetons de set (tête sur Onyxia ; épaules, torse et bottes à Hyjal Summit ; gants et jambes à Barrow Deeps) et les objets sans emplacement d'équipement ne sont pas dans le tableau : un jeton devient une pièce de set via une quête dans un donjon.",
                      "Les noms des boss et des objets sont en anglais : Wowhead n'a pas encore leur traduction française."],
               "en": ["Boss list and order: Wowhead's raid guide, which says the real order is not confirmed yet.",
                      "Loot: the \"loot by boss\" tables of Wowhead's guide. Each item's stats, item level and drop rate come from its Forever page on Wowhead, read on December 10, 2026, then completed on December 18 with the loot lists of the zone pages and the item pages, and on December 28 for the last three Barrow Deeps bosses.",
                      "Tier tokens (helm from Onyxia; shoulders, chest and boots in Hyjal Summit; gloves and legs in Barrow Deeps) and items with no equipment slot are not in the table: a token turns into a set piece through a quest in a dungeon.",
                      "Boss and item names are in English, as on Wowhead."]},
}
EXTRA_NOTE = {2159: {"fr": "Wowhead prévient que sa table de butin d'Onyxia peut encore contenir des données de WoW Classic.",
                     "en": "Wowhead warns that its Onyxia loot table may still include some WoW Classic data."}}

# "Equip:" lines that only restate a stat already shown from the item's stats (crit, hit, plain attack power, spell
# damage, mp5, defense, dodge/parry, block): dropped so that only real special effects (procs, "Use:", bonuses vs a
# creature type, resistance piercing...) are listed
import re as _re
PLAIN_EFFECT = _re.compile(r"^Equip: (Improves your chance to (get a critical strike|hit)( with spells)? by [\d.]+%\.|\+\d+ Attack Power\.|"
                           r"Increases damage and healing done by magical spells and effects by up to \d+\.|Increases healing done by spells and effects by up to \d+\.|"
                           r"Restores \d+ mana per 5 sec\.|Increased Defense \+\d+\.|Increases your chance to (dodge|parry|block) an attack by [\d.]+%\.|"
                           r"Increases the block value of your shield by \d+\.)$|^(Equip: )?Restores \+?\d+ mana per 5 sec\.$")


def tooltip_effects(html):
    """Green lines of a Wowhead tooltip ("Equip:", "Use:", "Chance on hit:"), tags stripped, in tooltip order."""
    out = []
    for m in _re.finditer(r'<span[^>]*class="q2"[^>]*>(.*?)</span>(?!</a>)', html or "", _re.S):
        t = _re.sub(r"<[^>]+>", "", m.group(1)).replace(" ", " ").strip()
        if t and not t.startswith("&lt;") and t not in out:
            out.append(t)
    return out


FX_FR = {}      # item id -> French green lines, same order as the English ones (data/wow_wowhead_raw/raidfx_fr.json)

# armor items whose tooltip has no subclass (rings, necks, trinkets, cloaks, held in off-hand): the codes the dungeon data uses
MISC_SC = {2: -2, 11: -2, 12: -2, 16: 1, 23: 0}

# classification-3 NPCs that are not a real encounter (checked by hand against each raid's real boss roster)
NOT_A_BOSS = {"Image of Shazzrah", "The Molten Core"}

# Zone-level facts, read by hand from Wowhead's own zone quick-facts box (Forever zone page for level/players/patch/attunement,
# classic zone page for the fixed real-world location, since Forever's own quick-facts box omits it) -- nothing invented.
RAID_INFO = {
    # Facts from Wowhead's raid overview guides (Barrow Deeps / Hyjal Summit / Onyxia's Lair, read 10 Dec 2026)
    16871: {
        "level": 60, "players": "10", "territory": {"en": "Contested", "fr": "Contesté"}, "patch": "1.60.1", "opened": "2026-12-09",
        "location": {"en": "Inside Mount Hyjal: entrances in Mount Hyjal (70.0, 62.0), Winterspring (52.8, 40.4) and through Blackmaw Hold",
                     "fr": "Sous le mont Hyjal : entrées au mont Hyjal (70.0, 62.0), au Berceau-de-l'Hiver (52.8, 40.4) et par Blackmaw Hold"},
        "attunement_text": {"en": "None, but the last 4 bosses sit behind a door opened with the Brooch of the Wardens (5 boss shards + Honored with The Watchers)",
                            "fr": "Aucune, mais les 4 derniers boss sont derrière une porte qui s'ouvre avec la Brooch of the Wardens (5 fragments lâchés par les boss + rang Honoré auprès de The Watchers)"},
        "screenshots": [],
    },
    16597: {
        "level": 60, "players": "20", "territory": {"en": "Contested", "fr": "Contesté"}, "patch": "1.60.1", "opened": "2026-12-09",
        "location": {"en": "Summit of Mount Hyjal, near Nordrassil (89.0, 32.0); nearest flight point Fayran Elthas (68.6, 44.0)",
                     "fr": "Sommet du mont Hyjal, près de Nordrassil (89.0, 32.0) ; point de vol le plus proche : Fayran Elthas (68.6, 44.0)"},
        "screenshots": [],
    },
    2159: {
        "level": 60, "players": "40", "territory": {"en": "Contested", "fr": "Contesté"}, "patch": "1.60.1", "opened": "2026-12-09",
        "location": {"en": "Wyrmbog, south of Dustwallow Marsh (56, 71)", "fr": "Dans le Wyrmbog, au sud du marécage d'Âprefange (56, 71)"},
        "phases": [{"from": 100, "to": 65, "en": "Ground: turn her, DPS carefully", "fr": "Au sol : la tourner, DPS prudent"},
                   {"from": 65, "to": 40, "en": "Air: spread out, dodge Deep Breath", "fr": "En vol : s'écarter, éviter le Souffle profond"},
                   {"from": 40, "to": 0, "en": "Ground: fear and lava eruptions", "fr": "Au sol : peur et éruptions de lave"}],
        "attunement_text": {"en": "Drakefire Amulet, in your bags, for every player (faction quest chain ending on General Drakkisath in Upper Blackrock Spire)",
                            "fr": "Drakefire Amulet dans les sacs de chaque joueur (chaîne de quêtes de faction qui finit sur le général Drakkisath au sommet du pic Rochenoire)"},
        "screenshots": [],
    },
    2717: {
        "level": 60, "players": "20/40", "territory": {"en": "Contested", "fr": "Contesté"}, "patch": "1.60.1",
        "location": {"en": "Blackrock Mountain, beneath Blackrock Depths", "fr": "Mont Rochenoire, sous les Profondeurs de Rochenoire"},
        "attunement": {"quest": "Attunement to the Core", "reqlevel": 55, "questid": 7487},
        "screenshots": [5993, 5995, 81144],
    },
}

# Real, canonical encounter order for each raid, read from Wowhead's own zone page boss list -- Forever's classification-3 signal
# does not preserve encounter order, so this fills that gap from the (identical, decades-old) real raid's own documented order.
BOSS_ORDER = {
    # Wowhead's guide order; Wowhead says the real order is not confirmed yet (Hyjal Summit has several paths after the first boss)
    16871: ["Chillhowl", "Khalith the Dreadspinner", "Amethrax", "Elder Tangleclaw", "Well of Sorrow", "Ravus and Darlissa",
            "Del'lynar Songwood", "Sonya Darkhallow", "Umbrinoth"],
    16597: ["Bandalar", "Time-Lost Battalion", "Old Gloomlurker", "Kathris the Haunted", "Elder Minderel", "Council of Thorns",
            "Ancient of Decay", "Sylvestris Dusksong", "Gharalis the Abyssal", "Anara Chillwind", "Tracker Stillwind",
            "Nythus the Dreambound", "The Wild King"],
    2159: ["Onyxia"],
    2717: ["Lucifron", "Magmadar", "Gehennas", "Garr", "Baron Geddon", "Shazzrah", "Golemagg the Incinerator",
           "Sulfuron Harbinger", "Majordomo Executus", "Ragnaros"],
}

# Per-boss creature type and known abilities, read by hand from each boss's own Wowhead NPC page (Quick Facts "Type:" field and
# the "Abilities" tab, both pulled from the game's own creature data) -- real spell names/ids, not invented mechanics or strategy.
BOSS_INFO = {
    # NPC ids from the Wowhead Forever zone pages' NPC lists (10 Dec 2026); None = not in Wowhead's list yet, or a multi-NPC encounter
    "Chillhowl": {"npc": 259867, "type": "", "abilities": []}, "Khalith the Dreadspinner": {"npc": 259902, "type": "", "abilities": []},
    "Amethrax": {"npc": 259907, "type": "", "abilities": []}, "Elder Tangleclaw": {"npc": 259904, "type": "", "abilities": []},
    "Well of Sorrow": {"npc": 259866, "type": "", "abilities": []}, "Del'lynar Songwood": {"npc": 259911, "type": "", "abilities": []},
    "Sonya Darkhallow": {"npc": 278397, "type": "", "abilities": []}, "Umbrinoth": {"npc": 259913, "type": "", "abilities": []},
    "Bandalar": {"npc": 249790, "type": "", "abilities": []}, "Old Gloomlurker": {"npc": 250070, "type": "", "abilities": []},
    "Kathris the Haunted": {"npc": 250077, "type": "", "abilities": []}, "Elder Minderel": {"npc": 253861, "type": "", "abilities": []},
    "Ancient of Decay": {"npc": 250076, "type": "", "abilities": []}, "Sylvestris Dusksong": {"npc": 257638, "type": "", "abilities": []},
    "Anara Chillwind": {"npc": 249787, "type": "", "abilities": []}, "Tracker Stillwind": {"npc": 250074, "type": "", "abilities": []},
    "Onyxia": {"npc": 10184, "type": "Dragonkin", "abilities": []},
    "Lucifron": {"npc": 12118, "type": "Humanoid",
                 "abilities": [(19460, "Shadow Shock"), (19702, "Impending Doom"), (19703, "Lucifron's Curse"), (20604, "Dominate Mind")]},
    "Magmadar": {"npc": 11982, "type": "Beast",
                 "abilities": [(19408, "Panic"), (19411, "Lava Bomb"), (19428, "Conflagration"), (19450, "Magma Spit"), (19451, "Frenzy")]},
    "Gehennas": {"npc": 12259, "type": "Humanoid",
                 "abilities": [(19716, "Gehennas' Curse"), (19717, "Rain of Fire"), (19728, "Shadow Bolt"), (20277, "Fist of Ragnaros")]},
    "Garr": {"npc": 12057, "type": "Elemental",
             "abilities": [(15732, "Immolate"), (19492, "Antimagic Pulse"), (19496, "Magma Shackles"), (19516, "Enrage")]},
    "Baron Geddon": {"npc": 12056, "type": "Elemental",
                     "abilities": [(19659, "Ignite Mana"), (19695, "Inferno"), (20475, "Living Bomb"), (20478, "Armageddon")]},
    "Shazzrah": {"npc": 12264, "type": "Humanoid",
                 "abilities": [(19712, "Arcane Explosion"), (19713, "Shazzrah's Curse"), (19714, "Deaden Magic"), (23138, "Gate of Shazzrah")]},
    "Golemagg the Incinerator": {"npc": 11988, "type": "Giant",
                                  "abilities": [(13880, "Magma Splash"), (19798, "Earthquake"), (20228, "Pyroblast"), (20553, "Golemagg's Trust")]},
    "Sulfuron Harbinger": {"npc": 12098, "type": "Humanoid",
                           "abilities": [(19775, "Dark Mending"), (19776, "Shadow Word: Pain"), (19778, "Demoralizing Shout"),
                                         (19779, "Inspire"), (19780, "Hand of Ragnaros"), (20294, "Immolate")]},
    "Majordomo Executus": {"npc": 12018, "type": "Humanoid",
                           "abilities": [(20534, "Teleport"), (20619, "Magic Reflection"), (20620, "Aegis of Ragnaros"), (21075, "Damage Shield")]},
    "Ragnaros": {"npc": 11502, "type": "Elemental",
                 "abilities": [(19773, "Elemental Fire"), (20565, "Magma Blast"), (19774, "Summon Ragnaros"), (20566, "Wrath of Ragnaros")]},
}

# Official Blizzard localization of the fixed, small set of WoW creature-type labels (not per-raid data).
CREATURE_TYPE_FR = {"Humanoid": "Humanoïde", "Beast": "Bête", "Elemental": "Élémentaire", "Giant": "Géant",
                     "Undead": "Mort-vivant", "Dragonkin": "Dragon", "Demon": "Démon", "Mechanical": "Mécanique", "Critter": "Créature"}

ARMOR_SKILL = {1: 415, 2: 414, 3: 413, 4: 293, 6: 433}
WEAPON_SKILL = {0: 44, 1: 172, 2: 45, 3: 46, 4: 54, 5: 160, 6: 229, 7: 43, 8: 55, 10: 136, 13: 473, 15: 173, 16: 176, 18: 226, 19: 228}
SLOTS = {1: ("Head", "Tête"), 2: ("Neck", "Cou"), 3: ("Shoulders", "Épaules"), 5: ("Chest", "Torse"), 6: ("Waist", "Taille"), 7: ("Legs", "Jambes"),
         8: ("Feet", "Pieds"), 9: ("Wrists", "Poignets"), 10: ("Hands", "Mains"), 11: ("Finger", "Doigt"), 12: ("Trinket", "Bijou"),
         13: ("One-hand", "Une main"), 14: ("Shield", "Bouclier"),
         15: ("Ranged", "Distance"), 16: ("Back", "Dos"), 17: ("Two-hand", "Deux mains"), 20: ("Chest", "Torse"), 21: ("Main hand", "Main droite"),
         22: ("Off hand", "Main gauche"), 23: ("Held in off-hand", "Tenu en main gauche"), 25: ("Thrown", "Armes de jet"), 26: ("Ranged", "Distance"), 28: ("Relic", "Relique")}
SLOT_ORDER = [1, 2, 3, 16, 5, 20, 9, 10, 6, 7, 8, 11, 12, 17, 13, 21, 22, 14, 23, 15, 26, 25, 28]
KEEP_STATS = ["str", "agi", "int", "spi", "sta", "splpwr", "spldmg", "atkpwr", "manargn", "critstrkrtng", "hastertng", "hitrtng", "defrtng", "armor", "dps", "speed",
              "firres", "frores", "natres", "arcres", "shares", "rgddps"]
PRIMARY_STATS = ["str", "agi", "int"]
SECONDARY_STATS = ["sta", "spi", "armor", "critstrkrtng", "hastertng", "hitrtng", "defrtng", "manargn", "atkpwr", "splpwr", "spldmg"]


def read_csv(name):
    with open(RAW / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main():
    ffx = WH / "raidfx_fr.json"
    if ffx.exists():
        FX_FR.update(json.loads(ffx.read_text(encoding="utf-8")))
    skills_en = {r["ID"]: r["DisplayName_lang"] for r in read_csv("SkillLine.csv")}
    fr_file = RAW / "SkillLine.frFR.csv"
    skills_fr = {r["ID"]: r["DisplayName_lang"] for r in csv.DictReader(open(fr_file, encoding="utf-8"))} if fr_file.exists() else skills_en

    def type_label(it):
        sk = WEAPON_SKILL.get(it["sc"]) if it["c"] == 2 else ARMOR_SKILL.get(it["sc"]) if it["c"] == 4 else None
        if sk:
            return {"en": skills_en.get(str(sk), ""), "fr": skills_fr.get(str(sk), "")}
        if it["c"] == 4 and it["sc"] in (7, 8, 9):                # relics have no skill line
            return {7: {"en": "Libram", "fr": "Libram"}, 8: {"en": "Idol", "fr": "Idole"}, 9: {"en": "Totem", "fr": "Totem"}}[it["sc"]]
        return {"en": "", "fr": ""}

    raids = []
    for zone, (slug, zonename) in RAIDS.items():
        if zone in GUIDE_RAIDS:
            g = WH / f"raidguide_{zone}.json"
            if not g.exists():
                continue
            gd = json.loads(g.read_text(encoding="utf-8"))
            items_raw, seen = [], {}
            for it in gd["items"]:
                st = it.get("st") or {}
                slot = st.get("slotbak")
                if not slot:
                    continue                      # tier tokens, books, relics with no slot
                c = it["c"] if it["c"] is not None else 4
                sc = it["sc"] if it["sc"] is not None else MISC_SC.get(slot, 0)
                if it["id"] in seen:
                    seen[it["id"]]["src"].append(it["boss"])
                    continue
                row = {"id": it["id"], "name": it["name"], "q": it["q"], "slot": slot, "c": c, "sc": sc, "lvl": it["lvl"], "req": it["req"],
                       "icon": it["icon"] if it["icon"] and it["icon"] != "inv_misc_questionmark" else (st.get("appearances", {}).get("0", [0, ""])[1] or "inv_misc_questionmark"),
                       "st": st, "src": [it["boss"]] if it["boss"] and it["boss"] != "Trash Drops" else [],
                       "kind": "trash" if it["boss"] == "Trash Drops" else "drop", "pct": it.get("drop_pct")}
                en_fx = tooltip_effects(it.get("tooltip"))
                keep = [not PLAIN_EFFECT.match(e.rstrip(".") + ".") for e in en_fx]
                row["effects"] = [e for e, k in zip(en_fx, keep) if k]
                fr_fx = FX_FR.get(str(it["id"]))
                if fr_fx and len(fr_fx) == len(en_fx):
                    row["effects_fr"] = [e for e, k in zip(fr_fx, keep) if k]
                seen[it["id"]] = row
                items_raw.append(row)
            d = {"items": items_raw, "npcs": [{"id": BOSS_INFO.get(b, {}).get("npc"), "name": b, "classification": 3} for b in BOSS_ORDER[zone]]}
        else:
            f = WH / f"raid_{zone}.json"
            if not f.exists():
                continue
            d = json.loads(f.read_text(encoding="utf-8"))
        fr_names = {}
        ffr = WH / f"raid_{zone}_fr.json"
        if ffr.exists():
            fr_names = {i: n for i, n in json.loads(ffr.read_text(encoding="utf-8"))}

        # ---- bosses: classification-3 NPCs, deduplicated by name (Forever reuses some names on a second, newer NPC id),
        # ordered by the raid's real, documented encounter order when known
        boss_names = []
        for n in d["npcs"]:
            if n["classification"] == 3 and n["name"] not in NOT_A_BOSS and n["name"] not in boss_names:
                boss_names.append(n["name"])
        order = BOSS_ORDER.get(zone)
        if order:
            boss_names.sort(key=lambda bn: order.index(bn) if bn in order else 999)
        bosses = []
        for bn in boss_names:
            info = BOSS_INFO.get(bn, {"npc": None, "type": "", "abilities": []})
            bosses.append({
                "name": {"en": bn, "fr": fr_names.get(next((n["id"] for n in d["npcs"] if n["name"] == bn), None), bn)},
                "npc": info["npc"], "type": {"en": info["type"], "fr": CREATURE_TYPE_FR.get(info["type"], info["type"])},
                "abilities": [{"id": sid, "name": sname} for sid, sname in info["abilities"]],
                "drops": [],
            })

        # ---- items
        items = []
        for it in d["items"]:
            if it["slot"] not in SLOTS or it["c"] not in (2, 4) or it["q"] < 2:
                continue
            st = {k: v for k, v in it["st"].items() if k in KEEP_STATS}
            if not st and it["slot"] != 12 and not it.get("effects"):      # trinkets often carry an on-use effect instead of flat stats -- still real gear, just not filterable by stat
                continue
            row = {"id": it["id"], "name": it["name"], "q": it["q"], "slot": it["slot"], "type": type_label(it), "req": it["req"], "lvl": it["lvl"],
                   "icon": it["icon"], "st": st, "src": it["src"][:3], "kind": it["kind"]}
            if it.get("effects"):
                row["effects"] = {"en": it["effects"], "fr": it.get("effects_fr") or it["effects"]}
            if it.get("pct") is not None and zone in GUIDE_RAIDS:
                row["pct"] = it["pct"]
            items.append(row)
            for b in bosses:
                if b["name"]["en"] in it["src"]:
                    b["drops"].append(row)
        info = dict(RAID_INFO.get(zone, {}))
        if zone in GUIDE_RAIDS:
            info.update(GUIDE_NOTE)
            if zone in EXTRA_NOTE:
                info["extra_note"] = EXTRA_NOTE[zone]
            info["media"] = {k: v for k, v in RAID_MEDIA.get(zone, {}).items() if k != "shots"}
            if RAID_INFO.get(zone, {}).get("phases"):
                info["phases"] = RAID_INFO[zone]["phases"]
            info["resets"] = [{"region": r, "when": w} for r, w in RESETS]
            shots = RAID_MEDIA.get(zone, {}).get("shots", {})
            for b in bosses:
                b["shot"] = shots.get(b["name"]["en"])
                b["locked"] = b["name"]["en"] in LOCKED.get(zone, [])
        for b in bosses:      # rare item level 75 first, then by drop rate
            b["drops"].sort(key=lambda r: (-(r.get("lvl") or 0), -(r.get("pct") or 0)))
        raids.append({"id": slug, "zone": zone, "name": {"en": zonename, "fr": zonename}, "info": info,
                      "bosses": bosses, "items": items,
                      "source": {"label": "Wowhead", "url": GUIDE_RAIDS[zone]} if zone in GUIDE_RAIDS else None})

    # French zone display name, from the client's own Map table when available
    maps_en = {r["ID"]: r["MapName_lang"] for r in read_csv("Map.csv")}
    maps_fr = {r["ID"]: r["MapName_lang"] for r in read_csv("Map.frFR.csv")}
    map_id = {v: k for k, v in maps_en.items()}
    for r in raids:
        if r["name"]["en"] in map_id:
            r["name"]["fr"] = maps_fr[map_id[r["name"]["en"]]]

    OUT.mkdir(parents=True, exist_ok=True)
    data = {"build": BUILD, "generated": "2026-12-10", "slots": {str(k): {"en": v[0], "fr": v[1]} for k, v in SLOTS.items()}, "slot_order": SLOT_ORDER,
            "primary_stats": PRIMARY_STATS, "secondary_stats": SECONDARY_STATS, "raids": raids,
            "source": {"label": "Wowhead — Forever zone pages (drops, quest rewards and NPCs)", "url": "https://www.wowhead.com/forever/zones/dungeons"}}
    (OUT / "raids.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(len(raids), "raids")
    for r in raids:
        attributed = sum(len(b["drops"]) for b in r["bosses"])
        print(f"  {r['name']['fr']:<20} {len(r['items']):>3} items, {len(r['bosses'])} bosses, {attributed} items with a confirmed boss")
        for b in r["bosses"]:
            print(f"    {b['name']['fr']:<28} {len(b['drops'])} confirmed drop(s)")


if __name__ == "__main__":
    main()
