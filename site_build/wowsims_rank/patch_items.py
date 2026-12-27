"""Item changes the pinned WoWSims clone does not have yet, written into its database (assets/database/db.json and db.bin), then bmbatch and the browser engine are rebuilt by hand (see the end).
data/wow_items/raid_patch_2026-12-14.json: the 375 items Blizzard changed on 2026-12-14 (Wowhead's list, "old > new", every old value checked against the database), and the raid drop sources WoWSims added after our pinned commit.
Tier 1: the pieces come from tokens, so the database gives them no source; TIER1 below (Wowhead's tier set guide) does. Idempotent: always starts from the committed files.
usage: py patch_items.py [--restore]"""
import json, os, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
CLONE = Path(os.environ.get("WOWSIMS_DIR", PROJECT.parent / "wowsims-forever"))
F = CLONE / "assets" / "database"
P = json.loads((PROJECT / "data" / "wow_items" / "raid_patch_2026-12-14.json").read_text(encoding="utf-8"))
LATER = [json.loads((PROJECT / "data" / "wow_items" / f).read_text(encoding="utf-8"))["changes"] for f in ("raid_patch_2026-12-15.json",)]   # later hotfix lists (Wowhead), applied in order after P
NEW = json.loads((PROJECT / "data" / "wow_items" / "wowsims_items_new.json").read_text(encoding="utf-8"))   # items and sources of a newer WoWSims (upstream_items.py)
STAT = {"Strength": [0], "Agility": [1], "Stamina": [2], "Intellect": [3], "Spellpower": [4, 5], "Healingspell": [4], "Damagespell": [5], "Arcanespell": [6], "Firespell": [7], "Frostspell": [8], "Holyspell": [9], "Naturespell": [10],
        "Shadowspell": [11], "Spellpenetration": [12], "Spirit": [13], "Attackpower": [14, 15], "Rangedattackpower": [15], "Hitrating": [17], "Criticalstrikerating": [18], "Hasterating": [19], "Expertiserating": [21], "Defenserating": [22],
        "Shieldblockrating": [23], "Dodgerating": [25], "Parryrating": [26], "Armor": [27], "Manaregeneration": [31], "Arcaneresistance": [32], "Fireresistance": [33], "Frostresistance": [34], "Natureresistance": [35],
        "Shadowresistance": [36], "Healthregeneration": [39]}
# raid tier 1 (item level 65 before the buff): slot type -> where the token drops (gloves: Wowhead, 2026-12-18); legs: nobody knows yet
TIER1_SETS = {"Battlegear of Glory", "Battleplate of Glory", "Demonheart Raiment", "Grimstitch Armor", "Grovekeeper Eclipse", "Grovekeeper Ferocity", "Grovekeeper Rage", "Grovekeeper Raiment", "Justice Armor", "Justice Battlegear",
              "Justice Battleplate", "Manaflare Regalia", "Raiments of Conviction", "The Spiritcaller", "The Spiritcaller's Rage", "The Spiritcaller's Storm", "Vestments of Conviction", "Wildstalker Armor"}
TIER1 = {1: ("onyxias-lair", "Onyxia"), 3: ("hyjal-summit", "Kathris"), 5: ("hyjal-summit", "The Wild King"), 10: ("hyjal-summit", "Tracker Stillwind"), 7: ("barrow-deeps", "Ravus"), 9: ("", "")}


def is_tier1(i):
    """A token piece: in one of the sets, and not the crafted version (which has a recipe)."""
    return i.get("setName") in TIER1_SETS and not i.get("sources") and i.get("type") in TIER1


def patch(db):
    have = {i["id"] for i in db["items"]}
    db["items"] += [i for i in NEW["items"] if i["id"] not in have]
    db["npcs"] += [x for x in NEW["npcs"] if x["id"] not in {y["id"] for y in db["npcs"]}]
    by = {i["id"]: i for i in db["items"]}
    num = lambda s: float(s or 0)
    n = 0
    for k, ch in ((k, ch) for changes in [P["changes"]] + LATER for k, ch in changes.items()):
        i = by.get(int(k))
        if not i:
            continue                                       # the 18 tokens
        o = i["scalingOptions"]["0"]
        st = o.setdefault("stats", {})
        for f, (a, b) in ch.items():
            if f == "Item Level":
                o["ilvl"] = int(b)
            elif f == "Damages":
                o["weaponDamageMin"], o["weaponDamageMax"] = (int(x) for x in b.split(" - "))
            elif f == "DPS":
                o["unroundedDps"] = num(b)
            elif f == "Weapon Speed":
                i["weaponSpeed"] = num(b)
            else:
                for s in STAT[f]:
                    v = st.get(str(s), 0) + num(b) - num(a)
                    if v:
                        st[str(s)] = int(v) if v == int(v) else v
                    else:
                        st.pop(str(s), None)
        n += 1
    for k, s in P["sources"].items():
        by[int(k)]["sources"] = s
    for k, p in P["phase"].items():
        by[int(k)]["phase"] = p
    for k, o in NEW["fixed"].items():                      # last: the newest stats win, our bonus armour stays
        mine = by[int(k)]["scalingOptions"]["0"]
        mine.update(o, stats=o.get("stats", {}) | {s: v for s, v in mine.get("stats", {}).items() if s in ("24", "27", "28")})
    for e in db["enchants"]:
        if e["effectId"] == 2543:                          # Arcanum of Rapidity: 1 % spell haste too since the hotfix of 2026-12-22 (Wowhead 384328); index 22 = PseudoStatSpellHastePercent
            e["pseudoStats"][22] = 1
    for k, x in NEW["sources"].items():
        by[int(k)].setdefault("sources", x)
    return n


GO = r'''package main

import (
	"os"

	"github.com/wowsims/forever/sim/core/proto"
	"google.golang.org/protobuf/encoding/protojson"
	googleProto "google.golang.org/protobuf/proto"
)

func main() {
	b, _ := os.ReadFile(os.Args[1])
	db := &proto.UIDatabase{}
	if err := protojson.Unmarshal(b, db); err != nil {
		panic(err)
	}
	if len(os.Args) > 3 { // check: same content as an existing binary?
		old := &proto.UIDatabase{}
		c, _ := os.ReadFile(os.Args[3])
		if err := googleProto.Unmarshal(c, old); err != nil {
			panic(err)
		}
		println("equal", googleProto.Equal(db, old))
	}
	out, err := googleProto.Marshal(db)
	if err != nil {
		panic(err)
	}
	if err := os.WriteFile(os.Args[2], out, 0666); err != nil {
		panic(err)
	}
}
'''

if __name__ == "__main__":
    subprocess.run(["git", "checkout", "--", "assets/database/db.json", "assets/database/db.bin"], cwd=CLONE, check=True)
    if "--restore" in sys.argv:
        raise SystemExit("restored")
    (CLONE / "cmd" / "dbpack").mkdir(exist_ok=True)
    (CLONE / "cmd" / "dbpack" / "main.go").write_text(GO, encoding="utf-8")
    go = os.environ.get("GO", "go")
    pack = lambda *x: subprocess.run([go, "run", "./cmd/dbpack", "assets/database/db.json", *x], cwd=CLONE, check=True)
    pack("assets/database/db.tmp.bin", "assets/database/db.bin")                  # the converter is right if it gives back the committed binary
    (F / "db.tmp.bin").unlink()
    db = json.loads((F / "db.json").read_text(encoding="utf-8"))
    n = patch(db)
    (F / "db.json").write_text(json.dumps(db, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    pack("assets/database/db.bin")
    print(n, "items changed,", len(P["sources"]), "sources,", sum(1 for i in db["items"] if is_tier1(i)), "tier 1 token pieces")
    print("now rebuild: go build -o bin/bmbatch.exe --tags=with_db ./cmd/bmbatch ; GOOS=js GOARCH=wasm go build --tags=with_db -ldflags '-w -s' -o dist_bm/lib_db.wasm ./sim/wasm/ ; py package_web.py")
