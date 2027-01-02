#!/usr/bin/env python3.11
"""Precomputes the "Plan de jeu" tab of every comp page (src/tft_tracker/gameplan.py), about a minute in all.

Kept apart from site_build/build_site.py, which only reads data/output/gameplans.json. Rerun it after every match-data
refresh: the build leaves the tab out when the file was made from another tierlist.json.

Usage:
    py -3.11 compute_gameplans.py [--tierlist data/output/tierlist.json] [--out data/output/gameplans.json]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
sys.path[:0] = [str(PROJECT / "src"), str(PROJECT / "site_build")]

from tft_tracker.gameplan import make_plan  # noqa: E402

# Reuse build_site.py's own filter_quality(): must match exactly which comps get a page.
_spec = importlib.util.spec_from_file_location("build_site", PROJECT / "site_build" / "build_site.py")
_build_site = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_build_site)


def usual_items(comps: list[dict]) -> tuple[dict, dict]:
    """{champion: {item: share of its games, over all comps, where the item is among its six most frequent}}, {champion: cost}"""
    games, held, costs = defaultdict(float), defaultdict(lambda: defaultdict(float)), {}
    for c in comps:
        for u in c.get("core_units") or []:
            costs[u["champion"]] = u["cost"]
            games[u["champion"]] += c["play_count"]
            for item in u["items"]:
                held[u["champion"]][item] += c["play_count"]
    return {n: {i: v / games[n] for i, v in d.items()} for n, d in held.items()}, costs


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tierlist", default="data/output/tierlist.json")
    p.add_argument("--out", default="data/output/gameplans.json")
    args = p.parse_args()

    tierlist = json.loads(Path(args.tierlist).read_text(encoding="utf-8"))
    comps = _build_site.filter_quality(tierlist["comps"])
    items, costs = usual_items(tierlist["comps"])
    started = time.monotonic()
    plans = {c["key"]: plan for c in comps if (plan := make_plan(c, items, costs))}
    Path(args.out).write_text(json.dumps({"tierlist": tierlist["generated_at"], "plans": plans}, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(plans)} game plans for {len(comps)} comps to {args.out} in {time.monotonic() - started:.0f}s.")


if __name__ == "__main__":
    main()
