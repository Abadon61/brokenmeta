"""Data of the article "best BiS items per spec" (2026-12-11): every spec's upgrades over its WoWSims build, read from
data/wow_bis_slots.json through wow_rank_ws.bis_view (same merge of Alliance / Horde reputation twins as the guides).
Nothing is typed by hand: the article's visual blocks (radar, leaderboard, sources, per-spec cards) are built from here."""
import json
from pathlib import Path

import wow_rank_ws

ROOT = Path(__file__).resolve().parent
BIS = ROOT.parent / "data" / "wow_bis_slots.json"
KIND = {"fr": {"raid": "Raid", "dungeon": "Donjon", "craft": "Artisanat", "rep": "Réputation"},
        "en": {"raid": "Raid", "dungeon": "Dungeon", "craft": "Crafted", "rep": "Reputation"}}
KIND_ORDER = ["raid", "rep", "craft", "dungeon"]


def build(lang, ranking, zone_fr, zone_path):
    data = json.loads(BIS.read_text(encoding="utf-8"))
    rows = {r["spec_id"]: r for r in ranking}
    specs = []
    for sid, s in data["specs"].items():
        r = rows.get(sid)
        if not r:
            continue
        v = wow_rank_ws.bis_view(lang, sid, [], zone_fr, zone_path)
        ups = []
        for sl in v["slots"]:
            for it in sl["items"]:
                if not it["ref"] and it["delta"] >= 0.5:
                    ups.append(dict(it, slot=sl["label"]))
        ups.sort(key=lambda u: -u["delta"])
        specs.append({"id": sid, "cls": r["class_id"], "class_name": r["class_name"], "spec_name": r["spec_name"], "color": r.get("class_color") or "#8a6cff",
                      "guide": f"wow-forever/guides/{r['class_id']}/{r['guide_spec']}/" if r.get("guide_spec") else None,
                      "base": s["base_dps"], "base_txt": wow_rank_ws.num(s["base_dps"], lang), "ups": ups, "best": ups[0] if ups else None})
    specs.sort(key=lambda x: -(x["best"]["delta"] if x["best"] else 0))
    top = max((x["best"]["delta"] for x in specs if x["best"]), default=1)
    counts = {k: 0 for k in KIND_ORDER}
    for x in specs:
        for u in x["ups"]:
            counts[u.get("kind") or "dungeon"] = counts.get(u.get("kind") or "dungeon", 0) + 1
    total = sum(counts.values())
    for x in specs:
        x["pct"] = round(100 * x["best"]["delta"] / top, 1) if x["best"] else 0
        x["best_txt"] = ("+" + wow_rank_ws.num(x["best"]["delta"], lang)) if x["best"] else "0"
        x["best_rel"] = wow_rank_ws.pct(100 * x["best"]["delta"] / x["base"], lang, 1) if x["best"] else ""
        for u in x["ups"]:
            u["kind_label"] = KIND[lang].get(u.get("kind") or "dungeon")
    fr = lang == "fr"
    hero = [{"spec": f"{x['class_name']} {x['spec_name']}", "color": x["color"], "guide": ("/" if fr else "/en/") + (x["guide"] or ""),
             "item": x["best"]["name"] if x["best"] else ("Aucun objet ne bat le build" if fr else "No item beats the build"),
             "src": f"{x['best']['slot']} · {x['best']['src']}" + (f" — {x['best']['extra']}" if x["best"].get("extra") else "") if x["best"] else ("Le build simulé reste le meilleur" if fr else "The simulated build stays the best"),
             "icon": wow_rank_ws.ICON.format(x["best"]["icon_name"]) if x["best"] else "",
             "gain": x["best_txt"], "rel": (f"+{x['best_rel']} " + ("sur" if fr else "on") + f" {x['base_txt']} DPS " + ("du build" if fr else "build")) if x["best"] else f"{x['base_txt']} DPS"}
            for x in specs]
    return {"specs": specs, "hero_json": json.dumps(hero, ensure_ascii=False).replace("</", "<\\/"), "top": top, "total": total, "n_specs": len(specs),
            "sources": [{"k": k, "label": KIND[lang][k], "n": counts[k], "pct": round(100 * counts[k] / total, 1) if total else 0} for k in KIND_ORDER],
            "iterations": wow_rank_ws.num(data["iterations"], lang, 0), "commit": data["engine_commit"]}
