"""Take the ship apart: ship.png -> hull.png, oar.png, sail.png on the same canvas.

What the oars and the sail used to cover is painted in: the planking from the planks beside each oar, the mast and the ropes by hand.
Usage: python ship.py <folder with the cut-out PNGs>   (then size.py)
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

DIR = Path(sys.argv[1])
im = Image.open(DIR / "ship.png").convert("RGBA")
W, H = im.size
src = np.asarray(im).copy()
INK, WOOD, GOLD = (23, 20, 48, 255), (62, 54, 98, 255), (196, 142, 76, 255)
OARS = [(582, 925), (732, 932), (884, 934), (1036, 934), (1190, 933), (1342, 930), (1495, 925)]


def area(poly):
    m = Image.new("L", (W * 2, H * 2))
    ImageDraw.Draw(m).polygon([(x * 2, y * 2) for x, y in poly], fill=255)
    return np.asarray(m.resize((W, H), Image.BOX)).astype(float) / 255


def cut(poly_list):
    a = np.clip(sum(area(p) for p in poly_list), 0, 1)
    out = src.copy()
    out[..., 3] = (out[..., 3] * a).round()
    return out


oar = cut([[(1478, 928), (1486, 920), (1500, 920), (1506, 928), (1352, 1146), (1354, 1190), (1298, 1274), (1276, 1284), (1236, 1258), (1234, 1242), (1260, 1200), (1296, 1152), (1318, 1148)]])
Image.fromarray(oar).save(DIR / "oar.png")

# the sail, without the rope that runs in front of it
SAIL = [(700, 149), (900, 166), (1090, 184), (1250, 199), (1400, 211), (1452, 290), (1484, 380), (1502, 470), (1494, 560), (1454, 662), (1402, 742), (1366, 786), (1340, 790), (1338, 768),
        (1364, 748), (1352, 728), (1310, 705), (1230, 696), (1150, 698), (1060, 708), (960, 721), (860, 751), (738, 790), (716, 800), (704, 786), (756, 720), (796, 600), (816, 500), (814, 400), (796, 300), (754, 220)]
sail = cut([SAIL])
stay = np.array([(1083, 72), (1455, 389), (1800, 700)], float)
for x in range(1180, 1500):
    a, b = (stay[0], stay[1]) if x < 1455 else (stay[1], stay[2])
    y = int(a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]))
    for v in range(y - 13, y + 14):
        if sail[v, x, 3] > 250 and sail[v + 28, x, 3] > 250:
            sail[v, x, :3] = src[v + 28, x, :3]
Image.fromarray(sail).save(DIR / "sail.png")

# the hull: planks where the oars were
hull = src.copy()
curve = lambda x: -3.5e-5 * (x - 950) ** 2
yy, xx = np.mgrid[0:H, 0:W]
for rx, ry in OARS:
    u = xx + .711 * (yy - ry) - rx
    band = (u > -25) & (u < 58) & (yy > ry + 34) & (yy < 1152)
    ys, xs = np.where(band)
    sx = np.round(xs + 60 + (u[ys, xs] + 25) * 64 / 83 - u[ys, xs]).astype(int)
    sy = np.clip(np.round(ys + curve(sx) - curve(xs)).astype(int), 0, H - 1)
    hull[ys, xs] = src[sy, sx]
    # the ring round the hole, from its other half
    ring = (u > -25) & (u < 16) & (yy > ry - 8) & (yy <= ry + 34)
    ys, xs = np.where(ring)
    hull[ys, xs] = src[2 * ry - ys, np.clip(2 * rx - xs, 0, W - 1)]
xs = np.arange(W)
bottom = np.interp(xs, [250, 300, 400, 500, 600, 700, 1620], [1076, 1097, 1130, 1147, 1152, 1154, 1154])
hull[(yy > bottom[None, :]) & (xx > 255) & (xx < 1400)] = 0
gone = np.clip(area(SAIL) + area([(728, 780), (716, 802), (590, 866), (562, 864), (640, 824), (700, 784)]) + area([(1336, 770), (1368, 784), (1300, 838), (1190, 872), (1150, 868), (1262, 838)]), 0, 1)
hull[..., 3] = (hull[..., 3] * (1 - gone)).round()

S = 3
under = Image.new("RGBA", (W * S, H * S))
d = ImageDraw.Draw(under)
q = lambda *p: [(x * S, y * S) for x, y in p]
for p in (((822, 432), (1064, 214)), ((938, 740), (1062, 170)), ((1000, 730), (1072, 170))):
    d.line(q(*p), fill=INK, width=8 * S)
d.polygon(q((1054, 150), (1086, 150), (1094, 730), (1048, 730)), fill=INK)
d.polygon(q((1062, 150), (1079, 150), (1086, 730), (1056, 730)), fill=WOOD)
d.polygon(q((1071, 150), (1078, 150), (1083, 730), (1073, 730)), fill=GOLD)
under = under.resize((W, H), Image.LANCZOS)
under.alpha_composite(Image.fromarray(hull))
under.save(DIR / "hull.png")
