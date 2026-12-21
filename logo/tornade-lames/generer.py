"""Logo "tornade en lames" (2026-12-21): every file of this folder comes from the shapes below.
usage: py generer.py   -> SVG (name drawn as outlines, no font needed) + PNG (rendered by Edge) + apercu.html / apercu.png"""
import subprocess, sys, tempfile
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

HERE = Path(__file__).resolve().parent
FONT = HERE.parents[1] / "social_content/reels/promo-site/assets/fonts/CalSans-Regular.ttf"
EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
WHITE, CYAN, NIGHT, TEAL = "#ffffff", "#5ef2ff", "#100b26", "#0891a8"      # TEAL: the cyan on a white background, dark enough to be seen

# 1024 x 1024. The three blades share one slope and one hook angle
BLADES = ["64,84 872,243 960,352 860,500 820,412 204,291", "232,392 768,497 842,590 752,726 716,646 338,572", "368,674 694,738 560,968"]
# 16 to 24 px: no hooks, wider gaps, fills the square
SMALL = ["10,40 1014,230 915,415 140,268", "200,390 865,516 770,690 325,606", "372,722 750,794 566,1024"]


def mark(top, tip, shapes=BLADES, attr=""):
    return "".join(f'<polygon points="{p}" fill="{tip if i == 2 else top}"{attr}/>' for i, p in enumerate(shapes))


def svg(body, w=1024, h=1024, label="BrokenMeta"):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{label}">{body}</svg>\n'


_f = TTFont(FONT)
_g, _c, _u = _f.getGlyphSet(), _f.getBestCmap(), _f["head"].unitsPerEm


def text(s, x, y, size, color, track=-.012):
    k, d = size / _u, []
    for ch in s:
        pen = SVGPathPen(_g, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        _g[_c[ord(ch)]].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        d.append(pen.getCommands())
        x += _g[_c[ord(ch)]].width * k + track * size
    return f'<path fill="{color}" d="{"".join(d)}"/>', x


def lockup(ink, tip, gg):
    m = f'<g transform="translate(20 20) scale(.4297)">{mark(ink, tip)}</g>'
    a, x = text("BrokenMeta", 520, 335, 300, ink)
    b, x = text(".gg", x + 4, 335, 300, gg)
    return a, b, m, round(x + 24)


def write(name, s):
    (HERE / name).write_text(s, encoding="utf-8")


def png(src, out, w, h, clear=True):
    """Edge draws the SVG file at its exact size."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        page = Path(t) / "p.html"
        page.write_text(f'<style>html,body{{margin:0;overflow:hidden}}img{{display:block;width:{w}px;height:{h}px}}</style><img src="{(HERE / src).as_uri()}">', encoding="utf-8")
        big = Path(t) / "o.png"
        subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files", f"--user-data-dir={t}/u", "--force-device-scale-factor=1",
                        *(["--default-background-color=00000000"] if clear else []), f"--window-size={max(w, 600)},{max(h, 600)}", f"--screenshot={big}", page.as_uri()], check=True, capture_output=True, timeout=60)
        from PIL import Image
        Image.open(big).crop((0, 0, w, h)).save(HERE / out, optimize=True)


def main():
    write("symbole-fond-sombre.svg", svg(mark(WHITE, CYAN)))
    write("symbole-fond-clair.svg", svg(mark(NIGHT, TEAL)))
    write("symbole-blanc.svg", svg(mark(WHITE, WHITE)))
    write("symbole-noir.svg", svg(mark("#000000", "#000000")))
    for name, ink, tip, gg in (("logo-nom-fond-sombre", WHITE, CYAN, "#8d84b8"), ("logo-nom-fond-clair", NIGHT, TEAL, "#6b6394")):
        a, b, m, w = lockup(ink, tip, gg)
        write(name + ".svg", svg(m + a + b, w, 480, "BrokenMeta.gg"))
    css = f"<style>.a{{fill:{NIGHT}}}.b{{fill:{TEAL}}}@media (prefers-color-scheme:dark){{.a{{fill:{WHITE}}}.b{{fill:{CYAN}}}}}</style>"
    write("icone-onglet.svg", svg(css + "".join(f'<polygon class="{"b" if i == 2 else "a"}" points="{p}"/>' for i, p in enumerate(SMALL))))
    square = lambda k, sh=BLADES: f'<rect width="1024" height="1024" fill="{NIGHT}"/><g transform="translate({512 - 512 * k:.1f} {522 - 526 * k:.1f}) scale({k})">{mark(WHITE, CYAN, sh)}</g>'
    write("icone-application.svg", svg(square(.68)))
    write("photo-profil.svg", svg(square(.56)))
    write("_petit.svg", svg(square(.86, SMALL)))
    write("_google.svg", svg(square(.64, SMALL)))      # Google crops it in a circle
    anim = """<style>
polygon{animation:in .55s cubic-bezier(.16,1,.3,1) both}
polygon:nth-of-type(1){--x:-250px;--y:-49px}
polygon:nth-of-type(2){--x:250px;--y:49px;animation-delay:.18s}
polygon:nth-of-type(3){animation:tip .45s .5s cubic-bezier(.16,1,.3,1) both,lit .9s .95s ease-out both}
@keyframes in{from{transform:translate(var(--x),var(--y));opacity:0}}
@keyframes tip{from{transform:translateY(-260px);opacity:0}}
@keyframes lit{0%{fill:#fff}30%{fill:#fff}100%{fill:#5ef2ff}}
@media (prefers-reduced-motion:reduce){polygon{animation:none!important}}
</style>"""
    write("symbole-anime.svg", svg(anim + mark(WHITE, CYAN)).replace('viewBox="0 0 1024 1024"', 'viewBox="-250 -160 1524 1524"'))
    jobs = [("symbole-fond-sombre.svg", "symbole-fond-sombre-1024.png", 1024, 1024), ("symbole-fond-clair.svg", "symbole-fond-clair-1024.png", 1024, 1024),
            ("icone-application.svg", "icone-512.png", 512, 512), ("icone-application.svg", "icone-192.png", 192, 192), ("icone-application.svg", "icone-apple-180.png", 180, 180),
            ("_google.svg", "icone-google-512.png", 512, 512), ("photo-profil.svg", "photo-profil-instagram-1080.png", 1080, 1080), ("_petit.svg", "icone-onglet-48.png", 48, 48), ("_petit.svg", "icone-onglet-32.png", 32, 32), ("_petit.svg", "icone-onglet-16.png", 16, 16)]
    w = lockup(WHITE, CYAN, WHITE)[3]
    jobs += [(f"logo-nom-{x}.svg", f"logo-nom-{x}.png", w, 480) for x in ("fond-sombre", "fond-clair")]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as p:
        list(p.map(lambda j: png(*j), jobs))
    (HERE / "_petit.svg").unlink(); (HERE / "_google.svg").unlink()
    print(len(jobs), "png,", len(list(HERE.glob("*.svg"))), "svg, lockup", w, "x 480")


main()
