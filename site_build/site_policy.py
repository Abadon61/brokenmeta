"""Site-wide page rules, in one place (2026-12-17, AdSense clean-up).

- RIOT_LIVE_FEATURES: the pages that need a live Riot key or a daily refresh. False = they are not generated
  (so they answer 404) and every link to them is hidden. Their code and data stay in the project: set it back to
  True once Riot approves a production key.
- noindex(): pages kept online for visitors but marked noindex,follow and left out of the sitemap.
- ads_allowed(): the only pages that may load the AdSense tag and ad slots.
- TFT settings (set number, the comps allowed in the index, the next-set redirect switch): config/tft.json.
- Comp guides (hand-written text, separate from the stats): content/tft_comps/<slug>.json.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RIOT_LIVE_FEATURES = False

TFT = json.loads((ROOT / "config" / "tft.json").read_text(encoding="utf-8"))
INDEXABLE_COMPS = set(TFT["indexable_comps"])

# Pages that need a live Riot key or a daily refresh (exact paths, and prefixes ending with "*").
RIOT_LIVE_PATHS = (
    "/metascope/", "/tendances/", "/changements/", "/leaderboard/", "/leaderboard/world-stat/",
    "/league/comparer/", "/league/leaderboard/", "/league/leaderboard/world-stat/",
    "/league/tendances/", "/league/changements/",
    "/player/*",
)


def _match(url_path: str, patterns) -> bool:
    for p in patterns:
        if p.endswith("*") and url_path.startswith(p[:-1]):
            return True
        if url_path == p:
            return True
    return False


def removed(url_path: str) -> bool:
    """True when the page must not be generated at all (404, or the 301 of comp_redirects())."""
    if url_path.startswith("/compo/") and url_path.split("/")[2] in comp_redirects():
        return True
    return not RIOT_LIVE_FEATURES and _match(url_path, RIOT_LIVE_PATHS)


def link_ok(href_path: str) -> bool:
    """For templates: False when a link would lead to a removed page."""
    return not removed(href_path)


# ---- comp guides ----
_COMP_TEXT_CACHE: dict = {}


def comp_text(slug: str) -> dict | None:
    if slug not in _COMP_TEXT_CACHE:
        f = ROOT / "content" / "tft_comps" / f"{slug}.json"
        _COMP_TEXT_CACHE[slug] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    return _COMP_TEXT_CACHE[slug]


DRAFT_MARKS = ("[À VALIDER]", "[TO CHECK]")


def comp_text_validated(slug: str, lang: str) -> bool:
    """True only for a text marked validated that no longer carries any draft mark: an unproved piece of advice never goes online."""
    t = comp_text(slug)
    block = (t or {}).get(lang) or {}
    if block.get("status") != "validated":
        return False
    text = " ".join(p for _, ps in block.get("sections", []) for p in ps)
    return not any(m in text for m in DRAFT_MARKS)


def comp_indexable(slug: str, lang: str) -> bool:
    return slug in INDEXABLE_COMPS and comp_text_validated(slug, lang)


# ---- noindex ----
NOINDEX_PATHS = (
    "/champions/", "/champions/*",
    "/region/*",
    "/glossaire/objets/*",          # the item sheets (the list /glossaire/objets/ itself stays indexable)
    "/contres/", "/favoris/", "/team-builder/",
    "/league/actualites/", "/tft/actualites/",
    "/league/glossaire/champions/*",   # 507 sheets, 39 clicks in 3 months (2026-12-31, AdSense "low value content"); the guides and combos stay
)
_RANK_LOW_TIER = re.compile(r"^/rank/[^/]+/tier/[abc]/$")


def noindex(url_path: str, lang: str) -> bool:
    if url_path.startswith("/compo/"):
        slug = url_path.split("/")[2]
        return not comp_indexable(slug, lang)
    if url_path in ("/glossaire/objets/", "/league/glossaire/champions/"):
        return False
    if _RANK_LOW_TIER.match(url_path):
        return True
    return _match(url_path, NOINDEX_PATHS)


# ---- advertising ----
# WoW pages that are tools with little or no text: no ads there.
WOW_TOOLS_NO_ADS = (
    "/wow-forever/simulateur-dps/*", "/wow-forever/optimisation/*", "/wow-forever/mon-personnage/*",
    "/wow-forever/partager-mes-donnees/*",
)
LEGAL_PAGES = ("/cgu/", "/confidentialite/", "/mentions-legales/", "/a-propos/", "/contact/", "/methodologie/")


def ads_allowed(url_path: str, is_noindex: bool) -> bool:
    """AdSense only on the home page and the indexable WoW: Forever content pages."""
    if is_noindex or url_path in LEGAL_PAGES:
        return False
    if url_path == "/":
        return True
    return url_path.startswith("/wow-forever/") and not _match(url_path, WOW_TOOLS_NO_ADS)


# ---- next set: comp URLs -> /tft/ (prepared, off) ----
def comp_redirects() -> list[str]:
    """Comp URLs to answer with a 301 to /tft/ once config/tft.json redirect_comps_to_tft is true."""
    return sorted(INDEXABLE_COMPS) if TFT.get("redirect_comps_to_tft") else []


# ---- data stamp ("Données du <date>, patch <X>") ----
# Pages that show Riot statistics get a line with the date of the data collection (read from the data files,
# never the build day) and the patch when it is known (config/tft.json data_patch, config/lol.json data_patch).
LOL = json.loads((ROOT / "config" / "lol.json").read_text(encoding="utf-8"))
NO_STAMP = (
    "/patch-notes/", "/tft/actualites/", "/glossaire/", "/glossaire/augments/", "/discord/", "/favoris/",
    "/team-builder/", "/league/actualites/", "/league/patch-notes/", "/league/glossaire/objets/*",
    "/league/glossaire/runes/*", "/glossaire/objets/*",
) + LEGAL_PAGES


def stamp_kind(url_path: str) -> str | None:
    """'tft', 'lol', 'lol_guide' or None (no stamp)."""
    if url_path == "/" or url_path.startswith("/wow-forever/") or _match(url_path, NO_STAMP):
        return None
    if url_path.startswith(("/league/guide/", "/league/combos/")):
        return "lol_guide"
    if url_path.startswith("/league/"):
        return "lol"
    if url_path.startswith(("/compo/", "/tft/", "/rank/", "/region/", "/champions/", "/objets/", "/combos-objets/",
                            "/contres/", "/pepites-cachees/", "/glossaire/familles/", "/glossaire/champions/")):
        return "tft"
    return None
