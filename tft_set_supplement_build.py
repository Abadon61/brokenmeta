#!/usr/bin/env python
"""Builds a Community-Dragon-shaped data supplement for a TFT set that
Community Dragon has not extracted yet (Set 19 "Prismatic Tour", December
2026: cdragon/tft/*.json, both "latest" and "pbe", still stop at Set 18).

    py tft_set_supplement_build.py                 # Set 19, from Data Dragon + cached matches
    py tft_set_supplement_build.py --report        # also prints the per-champion trait table

Sources, and what each one is trusted for:
- Riot's own Data Dragon (ddragon.leagueoflegends.com, tft-champion /
  tft-trait / tft-item / tft-augments, en_US + fr_FR): names, costs, images,
  augment text. Official, but it carries NO champion->trait membership, NO
  trait breakpoints and NO ability/trait text.
- Real ranked matches already cached in data/raw/ by run.py: champion->trait
  membership and trait breakpoints are INFERRED from them (see
  infer_champion_traits / infer_breakpoints). Nothing is typed by hand.
- Left empty on purpose (never invented): ability name/text, trait text,
  emblem recipes, augment rarity when Data Dragon doesn't say it.

Output: data/tft_supplement/<mutator>_<locale>.json, merged into the
Community Dragon data by champion_images._load_cdragon_data() so every
existing consumer (pipeline + site build) works unchanged. Delete the file
once Community Dragon publishes the set, and the real data takes over.
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))
from tft_tracker.comp_signature import clean_id  # noqa: E402

DDRAGON = "https://ddragon.leagueoflegends.com"
OUT_DIR = ROOT / "data" / "tft_supplement"
LOCALES = {"en_us": "en_US", "fr_fr": "fr_FR"}

# Riot's match-v1 trait `style` (1 bronze, 2 silver, 3 gold, 4 prismatic,
# 5 unique top tier) -> Community Dragon's effects[].style numbering. Read
# off Set 18, where both sources exist for the same breakpoints (e.g.
# Elderwood 3/5/7/9/11: match styles 1/2/4/4/5, CDragon 1/3/5/5/6; unique
# traits: match 3, CDragon 4).
MATCH_STYLE_TO_CDRAGON = {1: 1, 2: 3, 3: 4, 4: 5, 5: 6}

# Two different champions share the display name "Akali" in Data Dragon
# (the K/DA one and the True Damage one, separate units with separate
# traits). Every page and URL here is keyed by display name, so they need
# distinct names -- the band each one plays in, as players call them.
NAME_OVERRIDES = {
    "DA_AkaliKDA19": {"en_us": "K/DA Akali", "fr_fr": "Akali K/DA"},
    "DA_Akali_TrueDamage19": {"en_us": "True Damage Akali", "fr_fr": "Akali True Damage"},
}

_EMBLEM_RE = re.compile(r"^(DA_\w+?)(\d+)_Emblem$")


def ddragon_version(set_number: int) -> str:
    versions = requests.get(f"{DDRAGON}/api/versions.json", timeout=30).json()
    for v in versions[:6]:
        r = requests.get(f"{DDRAGON}/cdn/{v}/data/en_US/tft-champion.json", timeout=60)
        if r.ok and any(k.endswith(str(set_number)) or f"_{set_number}_" in k for k in r.json()["data"]):
            return v
    raise SystemExit(f"No Data Dragon version carries Set {set_number} yet.")


def ddragon(version: str, name: str, locale: str) -> dict:
    r = requests.get(f"{DDRAGON}/cdn/{version}/data/{LOCALES[locale]}/{name}.json", timeout=60)
    r.raise_for_status()
    return r.json()["data"]


def img(version: str, group: str, filename: str) -> str:
    return f"{DDRAGON}/cdn/{version}/img/{group}/{filename}" if filename else ""


def is_set_id(api: str, set_number: int) -> bool:
    return str(set_number) in re.findall(r"\d+", api)


def load_set_matches(set_number: int, since: datetime) -> list[dict]:
    """Every cached match of this set. Only files written after `since` are
    opened (data/raw/ holds ~85k matches from older sets)."""
    cutoff = since.timestamp()
    out = []
    for f in glob.glob(str(ROOT / "data" / "raw" / "*_*.json")):
        name = os.path.basename(f)
        if name.startswith("_") or os.path.getmtime(f) < cutoff:
            continue
        try:
            m = json.loads(Path(f).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        info = m.get("info") or {}
        if info.get("tft_set_number") == set_number and info.get("participants"):
            out.append(m)
    return out


def boards(matches: list[dict]):
    """(units, traits{api: num_units}, emblem_traits, raw_traits) per board."""
    for m in matches:
        for p in m["info"]["participants"]:
            units = {u["character_id"] for u in p.get("units") or []}
            emblems = set()
            for u in p.get("units") or []:
                for it in u.get("itemNames") or []:
                    em = _EMBLEM_RE.match(it)
                    if em:
                        emblems.add(em.group(1) + em.group(2))
            traits = {t["name"]: t.get("num_units", 0) for t in p.get("traits") or [] if t.get("num_units", 0) > 0}
            yield units, traits, emblems, p.get("traits") or []


def infer_champion_traits(matches: list[dict], champ_ids: set[str]) -> tuple[dict[str, set[str]], dict]:
    """Champion -> traits from real boards, in two passes.

    1. Elimination: a trait a champion really has is listed on EVERY board
       that champion is on (Riot lists a trait as soon as one unit has it,
       active or not). So the near-intersection (97 %) of the trait lists of its
       boards is a superset of its real traits. Emblems only ever ADD a
       trait, so they can't break this.
    2. Isolation, on boards without emblems: for champion C and candidate
       trait T, keep only C's boards where NO other candidate holder of T
       is present. There T can only come from C, so it is listed on ~all
       of them if C really has T and on ~none if T only tagged along
       because C always plays next to its owners. With no such board the
       pair falls back to a counting test (see below)."""
    # Near-intersection: with ~10k games a handful of odd boards (a trait
    # missing from Riot's list for one unit) would wipe a strict
    # intersection, so a trait only needs to be on 97 % of the boards.
    seen = collections.Counter()
    with_trait: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    data = list(boards(matches))
    for units, traits, _em, _raw in data:
        for u in units:
            seen[u] += 1
            with_trait[u].update(set(traits))
    cand: dict[str, set[str]] = {
        u: {t for t, n in with_trait[u].items() if n >= 0.97 * seen[u]} for u in seen}

    clean_boards = [(units, traits) for units, traits, em, _ in data if not em]
    holders: dict[str, set[str]] = collections.defaultdict(set)
    for u, ts in cand.items():
        for t in ts:
            holders[t].add(u)
    final: dict[str, set[str]] = {}
    undecided: set[tuple[str, str]] = set()
    for c, ts in cand.items():
        keep = set()
        for t in ts:
            others = holders[t] - {c}
            alone = listed = 0
            for units, traits in clean_boards:
                if c in units and not (units & others):
                    alone += 1
                    listed += t in traits
            if alone >= 5:
                if listed / alone >= 0.5:
                    keep.add(t)
            else:
                undecided.add((c, t))
                keep.add(t)
        final[c] = keep
    cand = final

    # Pairs that never show up apart (the Hyperpop core always plays
    # together) fall back to counting: num_units(T) minus the other units
    # credited with T must be >= 1 on most boards when C really has T.
    for _ in range(10):
        changed = False
        for c, t in sorted(undecided):
            if t not in cand[c]:
                continue
            ok = total = 0
            for units, traits in clean_boards:
                if c not in units or t not in traits:
                    continue
                others = sum(1 for u in units if u != c and t in cand.get(u, ()))
                total += 1
                ok += (traits[t] - others) >= 1
            if total >= 5 and ok / total < 0.5:
                cand[c].discard(t)
                changed = True
        if not changed:
            break

    # Consistency check: share of emblem-free boards whose every trait count
    # is exactly reproduced by the inferred membership.
    exact = 0
    for units, traits in clean_boards:
        pred = collections.Counter(t for u in units for t in cand.get(u, ()))
        exact += all(pred.get(t, 0) == n for t, n in traits.items())
    stats = {"boards": len(data), "clean_boards": len(clean_boards),
             "exact_share": round(exact / max(1, len(clean_boards)), 4),
             "games_per_champion": dict(seen)}
    return {c: cand.get(c, set()) for c in champ_ids}, stats


def infer_breakpoints(matches: list[dict]) -> dict[str, dict]:
    """Trait -> {tier: (min_units, cdragon_style)} from real boards: the
    smallest num_units ever seen at tier k IS the k-th breakpoint (a trait
    reaches tier k exactly at its threshold, extra units or emblems only
    push num_units up). Tiers never reached in the sample stay unknown and
    are reported, not guessed."""
    tiers: dict[str, dict[int, list]] = collections.defaultdict(lambda: collections.defaultdict(list))
    totals: dict[str, int] = {}
    for _u, _t, _e, raw in boards(matches):
        for t in raw:
            k = t.get("tier_current", 0)
            totals[t["name"]] = max(totals.get(t["name"], 0), t.get("tier_total", 0))
            if k > 0:
                tiers[t["name"]][k].append((t.get("num_units", 0), t.get("style", 0)))
    out = {}
    for name, by_tier in tiers.items():
        effects = {}
        for k, obs in by_tier.items():
            min_units = min(n for n, _ in obs)
            style = collections.Counter(s for n, s in obs if n == min_units).most_common(1)[0][0]
            effects[k] = (min_units, MATCH_STYLE_TO_CDRAGON.get(style, style))
        # A higher tier can never need fewer units than a lower one: a tier
        # that breaks the order (True Damage counts non-unit things) is not
        # a real breakpoint, so drop it rather than show a wrong threshold.
        clean, floor = {}, 0
        for k in sorted(effects):
            if effects[k][0] >= floor:
                clean[k] = effects[k]
                floor = effects[k][0]
        effects = clean
        out[name] = {"effects": effects, "tier_total": totals.get(name, 0)}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", type=int, default=19)
    ap.add_argument("--since", default="2026-12-01", help="only cached matches written after this UTC date")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args(argv)
    set_no, mutator = args.set, f"TFTSet{args.set}"

    ver = ddragon_version(set_no)
    print(f"Data Dragon {ver}")
    dd = {loc: {n: ddragon(ver, n, loc) for n in ("tft-champion", "tft-trait", "tft-item", "tft-augments")}
          for loc in LOCALES}
    champs_en = {k: v for k, v in dd["en_us"]["tft-champion"].items() if is_set_id(k, set_no)}
    traits_en = {k: v for k, v in dd["en_us"]["tft-trait"].items() if is_set_id(k, set_no)}

    since = datetime.fromisoformat(args.since).replace(tzinfo=timezone.utc)
    matches = load_set_matches(set_no, since)
    print(f"{len(matches)} cached Set {set_no} matches")
    if not matches:
        raise SystemExit("No cached match of this set -- run run.py first.")

    membership, stats = infer_champion_traits(matches, set(champs_en))
    # A champion whose identity trait changes as it evolves (Seraphine:
    # Indie -> Rising Star -> Superstar) matches no fixed trait by
    # elimination; its own form traits share its api-name stem.
    for c in champs_en:
        stem = re.match(r"(DA_[A-Za-z]+\d+)_", c)
        if stem and not membership.get(c):
            membership[c] = {t for t in traits_en if t.startswith(stem.group(1) + "_")}
    bps = infer_breakpoints(matches)
    print(f"trait membership reproduces {stats['exact_share']:.1%} of {stats['clean_boards']} emblem-free boards exactly")

    unseen = sorted(c for c in champs_en if stats["games_per_champion"].get(c, 0) == 0)
    incomplete = sorted(t for t, b in bps.items() if b["tier_total"] and len(b["effects"]) < b["tier_total"])
    if args.report:
        for c in sorted(champs_en, key=lambda c: (champs_en[c]["cost"], c)):
            tr = sorted(traits_en.get(t, {}).get("name", t) for t in membership.get(c, ()))
            print(f"  {champs_en[c]['cost']}  {champs_en[c]['name']:<22} {stats['games_per_champion'].get(c, 0):>6} boards  {tr}")
        for t in sorted(bps):
            print(f"  {traits_en.get(t, {}).get('name', t):<22} {sorted(bps[t]['effects'].items())} / {bps[t]['tier_total']} tiers")

    current_items = sorted(k for k in dd["en_us"]["tft-item"])
    generated = datetime.now(timezone.utc).isoformat(timespec="seconds")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for loc in LOCALES:
        ch_loc, tr_loc = dd[loc]["tft-champion"], dd[loc]["tft-trait"]
        trait_name = {t: (tr_loc.get(t) or traits_en[t])["name"] for t in traits_en}
        champions = []
        for c, ce in champs_en.items():
            cl = ch_loc.get(c) or ce
            name = NAME_OVERRIDES.get(c, {}).get(loc) or cl["name"]
            champions.append({
                "apiName": c, "characterName": c, "name": name, "cost": ce["cost"],
                "traits": sorted(trait_name[t] for t in membership.get(c, ()) if t in trait_name),
                "icon": img(ver, "tft-champion", ce["image"].get("full")),
                "tileIcon": img(ver, "tft-champion", ce["image"].get("icon") or ce["image"].get("full")),
                "squareIcon": img(ver, "tft-champion", ce["image"].get("icon") or ce["image"].get("full")),
                "ability": {"name": "", "desc": ""}, "stats": {},
            })
        traits = []
        for t, te in traits_en.items():
            eff = bps.get(t, {}).get("effects", {})
            effects, seen_units = [], set()
            for _k, (n, st) in sorted(eff.items()):
                if n in seen_units:
                    continue  # a trait with two tier tracks (True Damage) -- keep the first per threshold
                seen_units.add(n)
                effects.append({"minUnits": n, "maxUnits": None, "style": st, "variables": {}})
            effects.sort(key=lambda e: e["minUnits"])
            traits.append({"apiName": t, "name": trait_name[t], "desc": "", "effects": effects,
                           "icon": img(ver, "tft-trait", te["image"].get("full"))})
        items = []
        for k, it in dd[loc]["tft-item"].items():
            items.append({"apiName": k, "name": it["name"], "desc": "", "composition": [], "effects": {},
                          "icon": img(ver, "tft-item", it["image"].get("full")), "isAugment": False, "tags": []})
        aug_ids = []
        for k, a in dd[loc]["tft-augments"].items():
            aug_ids.append(k)
            items.append({"apiName": k, "name": a.get("name"), "desc": a.get("description") or "",
                          "composition": [], "effects": {}, "isAugment": True, "tags": [],
                          "icon": img(ver, "tft-augment", a["image"].get("full"))})
        payload = {
            "_source": {"generated": generated, "ddragon_version": ver, "matches": len(matches),
                        "exact_share": stats["exact_share"], "unseen_champions": unseen,
                        "incomplete_traits": incomplete,
                        "note": "Supplement for a set Community Dragon has not extracted yet. Names/costs/images/augment "
                                "text: Riot Data Dragon. Champion traits and breakpoints: inferred from real ranked "
                                "matches. Ability and trait text: not available, left empty."},
            "setData": [{"mutator": mutator, "number": set_no, "champions": champions, "traits": traits,
                         "augments": aug_ids, "currentItems": current_items}],
            "items": items,
        }
        out = OUT_DIR / f"{mutator}_{loc}.json"
        out.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        print(f"wrote {out.relative_to(ROOT)} ({len(champions)} champions, {len(traits)} traits, {len(items)} items)")
    if unseen:
        print(f"champions never seen in a cached match (no traits yet): {unseen}")
    if incomplete:
        print(f"traits with tiers never reached in the sample: {incomplete}")


if __name__ == "__main__":
    main()
