"""Menu pictures, bounding boxes and swatch colours for every plate and finish. python3 thumbs.py out thumbs"""
import json, glob, os, io, sys
from PIL import Image
import numpy as np
from playwright.sync_api import sync_playwright
out, th = sys.argv[1:3]; os.makedirs(th, exist_ok=True); boxes, sw = {}, {}; names = [os.path.basename(p)[:-4] for p in sorted(glob.glob(out + "/*.svg"))] + ["finishes/" + os.path.basename(p)[:-4] for p in sorted(glob.glob(out + "/finishes/*.svg"))]
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"), args=["--no-sandbox"]); pg = b.new_page(viewport={"width": 800, "height": 320}, device_scale_factor=2)
    for n in names:
        i = os.path.basename(n); base = i.split(".")[0]; pg.goto("file://" + os.path.abspath(f"{out}/{n}.svg")); im = Image.open(io.BytesIO(pg.screenshot(omit_background=True))).convert("RGBA"); A = np.asarray(im).astype(int); a, rgb = A[..., 3], A[..., :3]
        m = (a > 200) & (rgb.sum(-1) > 60) if a.min() < 250 else rgb.sum(-1) < 740
        if "/" not in n: ys, xs = np.where(m.sum(1) > 6)[0], np.where(m.sum(0) > 6)[0]; boxes[base] = [round(float(v) / 2, 1) for v in (xs[0], ys[0], xs[-1] - xs[0], ys[-1] - ys[0])]
        x, y, w, h = [2 * v for v in boxes[base]]; W = max(w + 28, (h + 28) * 2.5); H = W / 2.5; cx, cy = x + w / 2, y + h / 2; im.crop((int(cx - W / 2), int(cy - H / 2), int(cx + W / 2), int(cy + H / 2))).resize((400, 160), Image.LANCZOS).save(f"{th}/{i}.webp", quality=84, method=6)
        q = rgb[m]; l = q.max(1); c = q.max(1) - q.min(1); k = (l > np.percentile(l, 45)) & (l < np.percentile(l, 88)); q, c = q[k], c[k]; q = q[c >= np.percentile(c, 50)] if c.mean() > 26 else q; sw[i] = "#%02x%02x%02x" % tuple(int(v) for v in np.median(q, 0))
    b.close()
json.dump(dict(boxes=boxes, swatches=sw), open(out + "/meta.json", "w"))
