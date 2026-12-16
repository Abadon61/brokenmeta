"""Pictures of the class sets for /wow-forever/sets/, drawn by our own 3D viewer (js/wow-transmog-*.js + transmog_assets) in headless Edge and saved as assets_src/class_sets/<class>-<tier>[-role].webp.
One picture per different look (the four tier 0.5 sets of a druid look alike). usage: py -3.11 class_sets_render.py [--only shaman-t1-dps]   (after class_sets_fetch.py and the transmog bake)"""
import argparse, base64, io, json, subprocess, sys, tempfile, threading, time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image
import wow_class_sets as W

ROOT = Path(__file__).resolve().parent
ap = argparse.ArgumentParser(); ap.add_argument("--only", default=""); a = ap.parse_args()
jobs, n_done, over = [], [0], threading.Event()
for cls, tiers in W.variants().items():
    for t, vs in tiers.items():
        seen = set()
        for v in vs:
            look = tuple(i["display"] for i in v["items"])
            if look in seen:
                continue
            seen.add(look)
            k = W.image_key(cls, t, v)
            if not a.only or a.only in k:
                jobs.append({"key": k, "model": W.MODEL[cls][0], "equips": [[W.inv(i), i["display"]] for i in v["items"]]})
W.IMG.mkdir(parents=True, exist_ok=True)
PAGE = """<!doctype html><meta charset=utf-8><style>html,body{margin:0;background:#0000}#v{width:900px;height:1150px}</style><div id=v></div>
<script src="/vendor/three.min.js"></script><script src="/js/wow-transmog-m2.js"></script><script src="/js/wow-transmog-viewer.js"></script><script>
const JOBS=__JOBS__, wait=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{ const v=new TM.Viewer(document.getElementById('v'),'/transmog_assets/');
 for(const j of JOBS){ let err='';
  try{ const ch=await v.setCharacter(j.model); await ch.setEquips(j.equips); v.yaw=.42; v.pitch=.04; v.dist*=1.45; v.target.y*=1.12; await wait(1800); v.frame(); }catch(e){ err=String(e); }
  v.frame(); const png=v.r.domElement.toDataURL('image/png');
  await fetch('/save?k='+j.key+'&e='+encodeURIComponent(err),{method:'POST',body:png}); }
 await fetch('/done',{method:'POST',body:''}); })();
</script>"""


class H(SimpleHTTPRequestHandler):
    def __init__(self, *x, **k):
        super().__init__(*x, directory=str(ROOT), **k)

    def log_message(self, f, *x):
        if len(x) > 1 and str(x[1]).startswith("4"):
            print("missing", self.path, flush=True)

    def do_GET(self):
        if self.path == "/render":
            b = PAGE.replace("__JOBS__", json.dumps(jobs)).encode()
            self.send_response(200); self.send_header("Content-Type", "text/html"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        else:
            super().do_GET()

    def do_POST(self):
        b = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.path == "/done":
            self.ok(); over.set(); return
        q = dict(x.split("=", 1) for x in self.path.split("?")[1].split("&"))
        im = Image.open(io.BytesIO(base64.b64decode(b.split(b",")[1]))).convert("RGBA")
        box = im.getchannel("A").point(lambda x: 255 if x > 8 else 0).getbbox()
        if box:                                            # same margins for everyone: feet at the bottom, centred
            im = im.crop(box); f = min(440 / im.width, 620 / im.height); im = im.resize((round(im.width * f), round(im.height * f)), Image.LANCZOS)
            c = Image.new("RGBA", (460, 640), (0, 0, 0, 0)); c.paste(im, ((460 - im.width) // 2, 632 - im.height)); c.save(W.IMG / f"{q['k']}.webp", quality=84, method=6)
        n_done[0] += 1
        print(n_done[0], "/", len(jobs), q["k"], "ERROR " + q["e"] if q["e"] else "", "" if box else "EMPTY", flush=True)
        self.ok()                                          # only now: the page ends (and the program with it) once the last picture is written

    def ok(self):
        self.send_response(200); self.send_header("Content-Length", "0"); self.end_headers()


srv = ThreadingHTTPServer(("127.0.0.1", 8961), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
edge = next(p for p in ("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe") if Path(p).exists())
pr = subprocess.Popen([edge, "--headless=new", f"--user-data-dir={tempfile.mkdtemp()}", "--window-size=960,1250", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--no-first-run", "http://127.0.0.1:8961/render"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
over.wait(60 + 40 * len(jobs))
pr.terminate()
print("done" if over.is_set() else "TIMEOUT", n_done[0], "of", len(jobs))
