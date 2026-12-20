"""Names, icons, effect texts (French and English) and sources of the consumables and trinkets of extras.py. Texts: Wowhead's Forever tooltips, 1.5 s per request, resumable, stops at the first refusal.
usage: py extras_names.py -> data/wow_extras_items.json   (raw answers cached in wh_extras_raw.json, not committed)"""
import html, json, re, sys, time, types, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.argv = sys.argv[:1]
src = (HERE / "extras.py").read_text(encoding="utf-8")
X = types.ModuleType("extras_rules"); X.__dict__["__file__"] = str(HERE / "extras.py")
exec(compile(src[:src.index("\nif __name__ ==")], "extras.py", "exec"), X.__dict__)
S, C = X.S, X.C
bs = (HERE / "bis_sources.py").read_text(encoding="utf-8")
B = {"__file__": str(HERE / "bis_sources.py")}
exec(compile(bs[:bs.index("\nids = ")], "bis_sources.py", "exec"), B)

RAW, OUT = HERE / "wh_extras_raw.json", X.DATA / "wow_extras_items.json"
raw = json.loads(RAW.read_text(encoding="utf-8")) if RAW.exists() else {}
worn = {m[0] for s in X.M.load()["specs"].values() for m in s["gear"][12:14]} | {x.get("id") for p in X.TANKS.values() for x in X.player(X.M.presets()[p])["equipment"]["items"][12:14]}
used = {i for k, q in list(X.M.requests().items()) + [(p, X.M.presets()[p]) for p in X.TANKS.values()] for i in X.ids_of(X.player(q)["consumables"])}
cons = {c["id"] for cls in S.CLASS for c in X.candidates(cls, used)}
trink = {i["id"] for i in S.D.values() if i.get("type") == 12 and (i["id"] in worn or S.kind(i) and i["id"] not in S.CLOSED and (i.get("phase") or 1) == 1 and S.level(i) >= 48 and (i.get("quality") or 0) >= 2)}
print(len(cons), "consumables,", len(trink), "trinkets", flush=True)
stop = False
for n, x in enumerate(sorted(cons | trink)):
    for lang, loc in (("en", ""), ("fr", "?locale=2")):
        k = f"{lang}{x}"
        if k in raw or stop:
            continue
        try:
            rq = urllib.request.Request(f"https://nether.wowhead.com/forever/tooltip/item/{x}{loc}", headers={"User-Agent": "Mozilla/5.0"})
            raw[k] = json.loads(urllib.request.urlopen(rq, timeout=30).read())
        except Exception as e:
            print("no tooltip", k, e, flush=True)
            if "403" in str(e) or "429" in str(e):
                stop = True
            elif "404" in str(e):
                raw[k] = None
        time.sleep(1.5)
    if n % 20 == 0:
        RAW.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
RAW.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")


def text(t):
    t = re.sub(r"<!--.*?-->", "", re.sub(r"<br\s*/?>", "\n", t))
    return re.sub(r"[ \t\u00a0]+", " ", html.unescape(re.sub(r"<[^>]+>", "", t))).strip()


def effects(t):
    """The green lines (Use / Equip / Chance on hit) and the plain stats of a tooltip."""
    out = []
    for m in re.finditer(r'<span[^>]*class="q2"[^>]*>(.*?)</span>(?=<|$|\s*<)', t, re.S):
        v = text(m[1])
        if v and v not in out:
            out.append(v)
    stats = [text(m) for m in re.findall(r"<span><!--stat\d+-->(.*?)</span>", t)]
    return [s for s in stats if s] + out


items = {}
for x in sorted(cons | trink):
    en, fr = raw.get(f"en{x}"), raw.get(f"fr{x}")
    d = {"en": (en or {}).get("name"), "fr": (fr or {}).get("name"), "icon": (en or {}).get("icon"), "q": (en or {}).get("quality"),
         "fx": {"en": effects((en or {}).get("tooltip") or ""), "fr": effects((fr or {}).get("tooltip") or "")}}
    if x in trink:
        i = S.D[x]; d["en"] = d["en"] or i["name"]; d["icon"] = d["icon"] or i.get("icon"); d["ilvl"] = S.so(i).get("ilvl"); d["kind"] = S.kind(i); d["req"] = S.level(i); d["st"] = S.so(i).get("stats") or {}; d.update(B["source"](i))
        d["prof"] = X.M and (i.get("requiredProfession") or None); d["cls"] = i.get("classAllowlist"); d["side"] = i.get("factionRestriction")
    else:
        c = C[x]; d["en"] = d["en"] or c["name"]; d["cat"] = X.cat(c); d["lvl"] = c.get("lvl"); d["prof"] = c.get("requiredProfession"); d["cls"] = c.get("classAllowlist"); d["group"] = c.get("groupKey")
        d["st"] = {str(k): v for k, v in enumerate(c.get("stats") or []) if v}; d["mob"] = bool(c.get("mobTypeStats"))
    items[str(x)] = d
OUT.write_text(json.dumps({"read": time.strftime("%Y-%m-%d"), "items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
print("written", len(items), "missing names", [k for k, v in items.items() if not v["fr"]], flush=True)
