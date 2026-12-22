"""Sitewide social-share image (og:image / twitter:image of base.html), French and English, 1200 x 630.
New logo "tornade en lames" (2026-12-21). Not part of the build: run it by hand when the brand or the headline changes.
Drawn as an HTML page with the site's own fonts and colors, captured by Edge in headless mode.

Run: py site_build/generate_og_image.py   -> logo/og-image.png, logo/og-image-en.png
"""
import subprocess, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOGO = ROOT.parent / "logo"
FONTS = ROOT / "assets_src" / "fonts"
EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"

TX = {
    "fr": {"eyebrow": "World of Warcraft: Forever · niveau 60", "h": "Tier list, guides et<br>simulateur DPS", "accent": "Calculé, pas deviné.",
           "chips": ["Moteur WoWSims", "20 spés DPS simulées", "Raids et T1 inclus"]},
    "en": {"eyebrow": "World of Warcraft: Forever · level 60", "h": "Tier list, guides and<br>DPS simulator", "accent": "Computed, not guessed.",
           "chips": ["WoWSims engine", "20 DPS specs simulated", "Raids and tier 1 included"]},
}


def page(t):
    mark = (LOGO / "tornade-lames" / "symbole-fond-sombre.svg").read_text(encoding="utf-8")
    big = mark.replace("<svg ", '<svg class="big" ', 1)
    small = mark.replace("<svg ", '<svg class="sm" ', 1)
    chips = "".join(f"<li>{c}</li>" for c in t["chips"])
    return f"""<!doctype html><meta charset="utf-8"><style>
@font-face{{font-family:Cal;src:url("{(FONTS / 'CalSans-Regular.ttf').as_uri()}")}}
@font-face{{font-family:Mono;src:url("{(FONTS / 'SpaceMono-Regular.ttf').as_uri()}")}}
html,body{{margin:0}}
.c{{position:relative;width:1200px;height:630px;overflow:hidden;background:#100b26;color:#f3f0ff;font-family:Cal,sans-serif}}
.c:before{{content:"";position:absolute;inset:0;background:radial-gradient(620px 420px at 930px 330px,rgba(94,242,255,.13),transparent 70%),radial-gradient(500px 300px at 120px 640px,rgba(141,132,184,.16),transparent 70%)}}
.grid{{position:absolute;inset:0;background-image:radial-gradient(rgba(255,255,255,.09) 1px,transparent 1.4px);background-size:26px 26px}}
.big{{position:absolute;right:58px;top:96px;width:430px;height:430px}}
.ring{{position:absolute;right:20px;top:58px;width:506px;height:506px;border-radius:50%;border:1px dashed rgba(94,242,255,.25)}}
.brand{{position:absolute;left:72px;top:64px;display:flex;align-items:center;gap:14px;font-size:34px;letter-spacing:-.01em}}
.brand .sm{{width:44px;height:44px}}.brand i{{font-style:normal;color:#8d84b8}}
.eb{{position:absolute;left:72px;top:196px;font:20px Mono,monospace;letter-spacing:.08em;text-transform:uppercase;color:#5ef2ff}}
h1{{position:absolute;left:68px;top:226px;margin:0;font-weight:400;font-size:70px;line-height:1.04;letter-spacing:-.02em}}
.ac{{position:absolute;left:72px;top:394px;font-size:34px;color:#a8f8ff}}
ul{{position:absolute;left:72px;bottom:62px;margin:0;padding:0;list-style:none;display:flex;gap:12px;font:19px Mono,monospace;color:#cfc8ea}}
li{{border:1px solid rgba(94,242,255,.35);border-radius:6px;padding:9px 14px;background:rgba(16,11,38,.7)}}
.k{{position:absolute;width:34px;height:34px;border-color:#5ef2ff;border-style:solid;border-width:0}}
</style><div class="c"><div class="grid"></div><div class="ring"></div>{big}
<div class="brand">{small}<span>BrokenMeta<i>.gg</i></span></div>
<div class="eb">{t['eyebrow']}</div><h1>{t['h']}</h1><div class="ac">{t['accent']}</div><ul>{chips}</ul>
<span class="k" style="left:24px;top:24px;border-left-width:3px;border-top-width:3px"></span><span class="k" style="right:24px;top:24px;border-right-width:3px;border-top-width:3px"></span>
<span class="k" style="left:24px;bottom:24px;border-left-width:3px;border-bottom-width:3px"></span><span class="k" style="right:24px;bottom:24px;border-right-width:3px;border-bottom-width:3px"></span>
</div>"""


def main():
    for lang, t in TX.items():
        out = LOGO / ("og-image.png" if lang == "fr" else "og-image-en.png")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            f = Path(d) / "og.html"
            f.write_text(page(t), encoding="utf-8")
            subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files", f"--user-data-dir={d}/u", "--force-device-scale-factor=1",
                            "--window-size=1200,630", "--virtual-time-budget=3000", f"--screenshot={out}", f.as_uri()], check=True, capture_output=True, timeout=60)
        print(out, out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
