"""Checks a finished dist/ (2026-12-17, AdSense clean-up). Usage: py tests/check_dist.py [dist_dir]

- internal links that lead nowhere (404) or to a folder without index.html (403 on the host)
- sitemap: no noindex page, no redirect stub, no missing page
- AdSense tag / ad script only on the pages site_policy.ads_allowed() accepts
- the 29 kept comps exist in FR and EN; which ones are indexable
- FR/EN pairs get the same robots rule; hreflang points at pages that exist
Prints a summary and exits 1 when a check fails.
"""
from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit, unquote

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import site_policy  # noqa: E402

DIST = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "dist"
BASE = "https://brokenmeta.gg/"
HREF = re.compile(r'<a\b[^>]*?\shref="([^"#?]*)[^"]*"', re.I)
ALT = re.compile(r'<link rel="alternate" hreflang="([a-z-]+)" href="([^"]+)"')
NOINDEX = 'name="robots" content="noindex'
ADS = ('google-adsense-account', 'assets/js/ads.js')

pages = {p: p.read_text(encoding="utf-8", errors="ignore") for p in DIST.rglob("index.html")}
redirect_rules = (DIST / ".htaccess").read_text(encoding="utf-8") if (DIST / ".htaccess").exists() else ""
redirected = [re.compile(m) for m in re.findall(r"RedirectMatch 301 (\S+)", redirect_rules)]
redirected_exact = set(re.findall(r"^Redirect 301 (\S+)", redirect_rules, re.M))


def url_path(p: Path) -> str:
    rel = p.parent.relative_to(DIST).as_posix()
    return "/" if rel == "." else f"/{rel}/"


def resolve(page: Path, href: str) -> str | None:
    if not href or href.startswith(("mailto:", "javascript:", "tel:", "data:")):
        return None
    if href.startswith(("http://", "https://", "//")):
        u = urlsplit(href if not href.startswith("//") else "https:" + href)
        if u.netloc not in ("brokenmeta.gg", "www.brokenmeta.gg"):
            return None
        return unquote(u.path) or "/"
    base = url_path(page)
    parts = (base + href).split("/") if not href.startswith("/") else href.split("/")
    out = []
    for x in parts:
        if x == "..":
            out and out.pop()
        elif x not in ("", "."):
            out.append(x)
    tail = "/" if href.endswith("/") or href in ("", ".", "./") else ""
    return "/" + "/".join(out) + (tail if out else "")


def exists(path: str) -> str:
    """'ok', '404', '403' (folder without index) or 'redirect'."""
    if path in redirected_exact or any(r.match(path) for r in redirected):
        return "redirect"
    f = DIST / path.lstrip("/")
    if path.endswith("/") or f.is_dir():
        if (f / "index.html").exists():
            return "ok"
        return "403" if f.is_dir() else "404"
    return "ok" if f.exists() else "404"


fails = []
broken = defaultdict(set)
for p, html in pages.items():
    for href in set(HREF.findall(html)):
        t = resolve(p, href)
        if t is None:
            continue
        st = exists(t)
        if st in ("404", "403"):
            broken[(st, t)].add(url_path(p))
for (st, t), src in sorted(broken.items()):
    fails.append(f"link {st}: {t}  (from {len(src)} pages, e.g. {sorted(src)[0]})")

# sitemap
sm = (DIST / "sitemap.xml").read_text(encoding="utf-8")
locs = re.findall(r"<loc>([^<]+)</loc>", sm)
for loc in locs:
    path = "/" + loc[len(BASE):] if loc.startswith(BASE) else loc
    f = DIST / path.lstrip("/") / "index.html"
    if not f.exists():
        fails.append(f"sitemap: missing page {path}")
    elif NOINDEX in pages[f]:
        fails.append(f"sitemap: noindex page {path}")
    elif 'http-equiv="refresh"' in pages[f][:2000] or exists(path) == "redirect":
        fails.append(f"sitemap: redirected page {path}")

# ads
ads_pages = Counter()
for p, html in pages.items():
    up = url_path(p)
    lang = "en" if up.startswith("/en/") or up == "/en/" else "fr"
    sp = up[3:] if lang == "en" else up
    has = any(a in html for a in ADS)
    allowed = site_policy.ads_allowed(sp, NOINDEX in html)
    if has and not allowed:
        fails.append(f"ads on a page that must not have them: {up}")
    if has:
        ads_pages[sp.split("/")[1] or "home"] += 1

# comps
comp_state = {}
for slug in sorted(site_policy.INDEXABLE_COMPS):
    for lang, pre in (("fr", ""), ("en", "en/")):
        f = DIST / pre / "compo" / slug / "index.html"
        if not f.exists():
            fails.append(f"comp missing: {lang} {slug}")
            continue
        comp_state[(slug, lang)] = "noindex" if NOINDEX in pages[f] else "index"

# no draft mark may reach a page
for p, html in pages.items():
    if "[À VALIDER]" in html or "[TO CHECK]" in html or "[&#192; VALIDER]" in html:
        fails.append(f"draft mark in page: {url_path(p)}")

# FR/EN parity + hreflang
for p, html in pages.items():
    up = url_path(p)
    if up.startswith("/en/") or up == "/en/":
        continue
    twin = DIST / "en" / p.relative_to(DIST)
    if twin.exists() and (NOINDEX in html) != (NOINDEX in pages[twin]):
        if not up.startswith("/league/glossaire/champions/"):      # FR-only noindex on the LoL counters pages (decided 2026-10-14)
            fails.append(f"robots differ FR/EN: {up}")
    for lang, href in ALT.findall(html):
        if href.startswith(BASE):
            st = exists("/" + href[len(BASE):])
            if st != "ok":
                fails.append(f"hreflang {lang} -> {st}: {up}")

idx = sum(1 for h in pages.values() if NOINDEX not in h)
print(f"pages: {len(pages)}, indexable: {idx}, sitemap: {len(locs)}")
print(f"ads tag on: {dict(ads_pages)}")
print(f"kept comps: {sum(1 for v in comp_state.values() if v == 'index')} indexable / {len(comp_state)} (FR+EN)")
print(f"problems: {len(fails)}")
for f in fails[:200]:
    print("  " + f)
sys.exit(1 if fails else 0)
