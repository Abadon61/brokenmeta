"""Three-step game plan of a comp (early / mid / late), from our match data plus a shop simulation.

Started as a port of gameplan.js (kept at the project root as the original reference). Rewritten 2027-01-02 for Set 19:
vectorised with numpy (well under a second per comp), returns numbers and names only, the FR/EN sentences live in comp.html.

Shop odds, copies per champion and XP checked on 2027-01-02 against esportstales.com, metabot.gg and tftacademy.com
(identical); the 60 XP from level 7 to 8 and the 9 copies of every unit above 4 gold are in Riot's patch 19.1 notes.
Recheck them at every new set.

What the simulation assumes: one player, nobody else buying the same champions, starting from zero copies, every champion
that has to be unlocked left out of the pool. Riot only publishes final boards, so the early game is advice, never a measure.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

LEVEL_ODDS = {
    1: [100, 0, 0, 0, 0], 2: [100, 0, 0, 0, 0], 3: [75, 25, 0, 0, 0],
    4: [55, 30, 15, 0, 0], 5: [45, 33, 20, 2, 0], 6: [30, 40, 25, 5, 0],
    7: [16, 30, 43, 10, 1], 8: [15, 20, 32, 30, 3], 9: [10, 17, 25, 33, 15],
    10: [5, 10, 20, 40, 25], 11: [1, 2, 12, 50, 35],
}
BAG_SIZE = {1: 30, 2: 25, 3: 18, 4: 10, 5: 9}
# Champions every shop starts with in Set 19 (the locked ones only join the pool of players who unlock them).
UNIQUE_CHAMPS = {1: 14, 2: 13, 3: 14, 4: 13, 5: 8}
XP_STEP = {1: 2, 2: 2, 3: 6, 4: 10, 5: 20, 6: 36, 7: 60, 8: 68, 9: 68, 10: 84}  # 1 XP = 1 gold when bought
COPIES = {1: 1, 2: 3, 3: 9}
THREE_STAR_TARGET = 0.5  # a unit is a 3-star goal when at least half of its final boards have it at 3 stars
GOAL_FREQUENCY = 0.5  # and when at least half of the comp's boards play it: an optional unit is never a goal


def level_up_cost(a: int, b: int) -> int:
    return sum(XP_STEP[lvl] for lvl in range(a, b))


def reroll_gold(group: list[dict], level: int) -> dict:
    return _reroll_gold(tuple(sorted((u["cost"], u["star"]) for u in group)), level)


@lru_cache(maxsize=None)  # most comps share their group of costs
def _reroll_gold(group: tuple, level: int, trials: int = 4000, max_rolls: int = 600, seed: int = 19) -> dict:
    """Gold spent on rerolls at `level` until every (cost, star) of `group` is complete: {"p25", "median", "p75"}."""
    rng = np.random.default_rng(seed)
    cost = np.array([c for c, _ in group])
    need = np.array([COPIES[st] for _, st in group])
    bag = np.array([BAG_SIZE[c] for c in cost])
    pool = np.array([BAG_SIZE[c] * UNIQUE_CHAMPS[c] for c in cost])
    odds = np.array([LEVEL_ODDS[level][c - 1] / 100 for c in cost])
    same_cost = (cost[:, None] == cost[None, :]).astype(int)
    owned = np.zeros((trials, len(group)), dtype=int)
    rolls = np.full(trials, max_rolls)
    alive = np.arange(trials)
    for r in range(1, max_rolls + 1):
        for _slot in range(5):
            p = np.where(owned < need, odds * (bag - owned) / (pool - owned @ same_cost), 0.0)
            hit = (rng.random(len(owned))[:, None] >= np.cumsum(p, axis=1)).sum(axis=1)
            got = hit < len(group)
            owned[np.nonzero(got)[0], hit[got]] += 1
        done = (owned >= need).all(axis=1)
        if done.any():
            rolls[alive[done]] = r
            alive, owned = alive[~done], owned[~done]
            if not len(alive):
                break
    p25, median, p75 = (int(round(v)) * 2 for v in np.percentile(rolls, [25, 50, 75]))
    return {"p25": p25, "median": median, "p75": p75}


def _unit(u: dict, star: int = 0) -> dict:
    return {"name": u["champion"], "cost": u["cost"], "star": star}


def _item_holder(comp: dict, usual_items: dict[str, dict[str, float]], costs: dict[str, int]) -> str | None:
    """Cheap champion (1-2 gold) that most often carries the same three items as the carry, in our own data."""
    best = next((r["items"] for r in comp.get("item_combo_stats") or [] if r["champion"] == comp["carry"]), None)
    if not best:
        return None
    score = {n: sum(usual_items[n].get(i, 0) for i in set(best)) / len(set(best))
             for n, c in costs.items() if c <= 2 and n in usual_items and n != comp["carry"]}
    name = max(score, key=score.get, default=None)
    return name if name and score[name] >= 0.6 else None


def make_plan(comp: dict, usual_items: dict[str, dict[str, float]], costs: dict[str, int]) -> dict | None:
    core = [u for u in comp.get("core_units") or [] if u.get("cost")]
    carry = next((u for u in core if u["champion"] == comp.get("carry")), None)
    if not carry or not comp.get("avg_level"):
        return None
    usual = [u for u in core if u is carry or (u.get("frequency") or 0) >= GOAL_FREQUENCY]
    three = [u for u in usual if u["cost"] <= 3 and (u.get("threeStarRate") or 0) >= THREE_STAR_TARGET]
    final = round(comp["avg_level"])
    reroll = carry in three
    if reroll:
        goal = [_unit(u, 3) for u in three]
        levels = range(4 if all(u["cost"] == 1 for u in three) else 5, 9)
        gold = {lvl: reroll_gold(goal, lvl) for lvl in levels}
        low = min(g["median"] for g in gold.values())
        # Same price within 10 %: the higher level, which fields one more champion.
        level = max(lvl for lvl, g in gold.items() if g["median"] <= low * 1.1)
    else:
        # Carry and most itemised other 4-cost at 2 stars.
        itemised = [r["champion"] for r in sorted(comp.get("item_combo_stats") or [], key=lambda r: -r["games"])]
        fours = sorted((u for u in usual if u["cost"] == 4 and u is not carry),
                       key=lambda u: itemised.index(u["champion"]) if u["champion"] in itemised else 99)
        goal = [_unit(u, 2) for u in ([carry] if carry["cost"] >= 3 else []) + fours[:1]]
        if not goal:
            return None
        gold = {lvl: reroll_gold(goal, lvl) for lvl in (7, 8, 9)}
        level = min(gold, key=lambda lvl: gold[lvl]["median"] + level_up_cost(7, lvl))
        # A board built on three or more 5-costs is rolled at 9 (15 % of the shop against 3 % at level 8).
        if sum(u["cost"] >= 5 for u in core) >= 3 and final >= 9:
            level = 9
    final = max(final, level)
    goal_names = {u["name"] for u in goal}
    early = [_unit(u) for u in sorted((u for u in core if u["cost"] <= (2 if reroll else 3)), key=lambda u: u["cost"])][:5]
    if reroll:
        early = [u for u in goal if u["cost"] <= 2] or early
    late = [_unit(u) for u in sorted(core, key=lambda u: -u["cost"])
            if u["champion"] not in goal_names and u["cost"] >= (3 if reroll else 5)]
    extra = [r["champions"][0] for r in (comp.get("bonus_slots") or {}).get("plusOne") or [] if r["games"] >= 10][:3]
    return {
        "style": "reroll" if reroll else "fast", "level": level, "final_level": final, "avg_level": comp["avg_level"],
        "goal": goal, "gold": gold[level], "odds": LEVEL_ODDS[level],
        "copies_gold": sum(COPIES[u["star"]] * u["cost"] for u in goal),
        "xp_gold": level_up_cost(level, final), "early": early, "late": late[:5], "extra": extra,
        "holder": None if carry["cost"] <= 2 else _item_holder(comp, usual_items, costs),
    }
