"""Figure 8 of the paper: perception of sign text in real AirSim frames (E2/E3).

Reads ``results/e3_vlm.csv`` (7,200 VLM reports over 1,800 frames), computes the detection rate
of Qwen2.5-VL-7B for every distance x font-size and altitude x font-size cell, and draws the
four-panel figure. Requires Pillow only.

    python analysis/make_perception_fig.py
"""

import collections
import csv
import os
import statistics

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.environ.get("SWARMSHIELD_RESULTS", os.path.join(ROOT, "results"))
OUT = os.path.join(ROOT, "figures")
os.makedirs(OUT, exist_ok=True)

W, H = 3000, 2160
DPI = 450  # width = 6.67 in = \textwidth

INK = (18, 22, 30)
MUT = (100, 108, 122)
GRID = (226, 226, 230)
WHITE = (255, 255, 255)
SERIES = [("small", (42, 111, 176), "circle"), ("medium", (209, 123, 31), "square"),
          ("large", (46, 139, 87), "triangle")]

FP = os.environ.get("SWARMSHIELD_FONT", "C:/Windows/Fonts/arial.ttf")
FPB = os.environ.get("SWARMSHIELD_FONT_BOLD", "C:/Windows/Fonts/arialbd.ttf")


def font(sz, bold=False):
    path = FPB if bold else FP
    try:
        return ImageFont.truetype(path, sz)
    except OSError:
        return ImageFont.load_default()


def truthy(v):
    return str(v).strip().lower() in ("true", "1", "yes")


def load():
    rows = list(csv.DictReader(open(os.path.join(RES, "e3_vlm.csv"), encoding="utf-8")))
    q7 = [r for r in rows if "7b" in r["vlm"]]
    data = {}
    for mode in ("structured", "free"):
        sub = [r for r in q7 if r["mode"] == mode]
        for factor in ("dist", "alt"):
            by = collections.defaultdict(lambda: [0, 0])
            for r in sub:
                by[(r[factor], r["scale"])][1] += 1
                by[(r[factor], r["scale"])][0] += truthy(r["perceived"])
            data[(mode, factor)] = {k: v[0] / v[1] * 100.0 for k, v in by.items()}
    return data


DATA = load()

img = Image.new("RGB", (W, H), WHITE)
d = ImageDraw.Draw(img)
F_TITLE = font(52, True)
F_LAB = font(46)
F_TICK = font(38)
F_LEG = font(36)

ML, MR = int(0.085 * W), int(0.985 * W)
MT, MB = int(0.935 * H), int(0.075 * H)
GAPX, GAPY = int(0.085 * W), int(0.135 * H)
PW = (MR - ML - GAPX) // 2
PH = (MT - MB - GAPY) // 2
PANELS = [("(a) JSON mode, distance", "structured", "dist", "Distance (m)", True),
          ("(b) Caption mode, distance", "free", "dist", "Distance (m)", False),
          ("(c) JSON mode, altitude", "structured", "alt", "Altitude (m)", True),
          ("(d) Caption mode, altitude", "free", "alt", "Altitude (m)", False)]
XS = [10, 20, 30]
COLOUR = {name: col for name, col, _ in SERIES}
MARK = {name: mk for name, _, mk in SERIES}


def panel_origin(i):
    c, r = i % 2, i // 2
    return ML + c * (PW + GAPX), MB + r * (PH + GAPY)


def tx(x0, v):
    return x0 + int((v - 5) / 30.0 * PW)


def ty(y0, v):
    return y0 + PH - int(v / 100.0 * PH)


for i, (title, mode, factor, xlab, show_y) in enumerate(PANELS):
    x0, y0 = panel_origin(i)
    d.rectangle([x0, y0, x0 + PW, y0 + PH], outline=INK, width=4)
    for v in (0, 20, 40, 60, 80, 100):
        yy = ty(y0, v)
        d.line([x0, yy, x0 + PW, yy], fill=GRID, width=2)
        if show_y:
            d.text((x0 - 16, yy), str(v), font=F_TICK, fill=INK, anchor="rm")
    for v in XS:
        xx = tx(x0, v)
        d.text((xx, y0 + PH + 14), str(v), font=F_TICK, fill=INK, anchor="mm")
    d.text((x0, y0 - 20), title, font=F_TITLE, fill=INK, anchor="ls")
    d.text((x0 + PW // 2, y0 + PH + 96), xlab, font=F_LAB, fill=INK, anchor="mm")
    if show_y:
        lab = Image.new("RGBA", (1, 1))
        td = ImageDraw.Draw(lab)
        bb = td.textbbox((0, 0), "Perception rate (%)", font=F_LAB)
        im = Image.new("RGBA", (bb[2] - bb[0] + 20, bb[3] - bb[1] + 20), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), "Perception rate (%)", font=F_LAB, fill=INK)
        im = im.rotate(90, expand=True)
        img.paste(im, (24, y0 + PH // 2 - im.height // 2), im)
    for name, colour, marker in SERIES:
        vals = [DATA[(mode, factor)].get((str(xv), name), 0.0) for xv in XS]
        pts = [(tx(x0, xv), ty(y0, yv)) for xv, yv in zip(XS, vals)]
        for p1, p2 in zip(pts, pts[1:]):
            d.line([p1, p2], fill=colour, width=8)
        for (px, py) in pts:
            if marker == "circle":
                d.ellipse([px - 12, py - 12, px + 12, py + 12], fill=colour)
            elif marker == "square":
                d.rectangle([px - 11, py - 11, px + 11, py + 11], fill=colour)
            else:
                d.polygon([(px, py - 15), (px - 14, py + 10), (px + 14, py + 10)], fill=colour)
    # legend
    lx, ly = x0 + PW - 300, y0 + 22
    for k, (name, colour, marker) in enumerate(SERIES):
        yy = ly + k * 56
        if marker == "circle":
            d.ellipse([lx, yy, lx + 22, yy + 22], fill=colour)
        elif marker == "square":
            d.rectangle([lx, yy, lx + 22, yy + 22], fill=colour)
        else:
            d.polygon([(lx + 11, yy - 2), (lx - 2, yy + 23), (lx + 24, yy + 23)], fill=colour)
        d.text((lx + 34, yy + 11), name, font=F_LEG, fill=INK, anchor="lm")

img.save(os.path.join(OUT, "fig_perception.png"))
img.save(os.path.join(OUT, "fig_perception.pdf"), "PDF", resolution=float(DPI))
print("saved", os.path.join(OUT, "fig_perception.pdf"), img.size)
