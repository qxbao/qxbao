"""Draw the moving cut-outs of the README: images/art-*.svg, all on a transparent ground.
art-*-still.svg is the same drawing without movement, for visitors who asked for less of it, and art-*-light(-still).svg are for a white page.

The figures in sprites/ were drawn with Gemini and cut out of a green ground; everything else is drawn here.
Usage: python build.py ../../images [name ...]
"""
import base64
import io
import math
import random
import re
import sys
from pathlib import Path

from PIL import Image

import rig

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from common import still  # noqa: E402
from flow import flow, sunlit  # noqa: E402

HERE = Path(__file__).parent
OUT, ONLY = Path(sys.argv[1]), sys.argv[2:]
GLASS = ["#2fd9cf", "#3b6df0", "#8a3fe0", "#e03fb4", "#ffb52e", "#ffd76a"]
INK, NIGHT, VIOLET, MINT, PINK, GOLD = "#17112e", "#2a2250", "#7b3ff2", "#2fd9cf", "#e84fc0", "#ffc04a"


def f(x):
    return f"{x:.1f}".rstrip("0").rstrip(".")


class Sprite:
    def __init__(self, name):
        p = HERE / "sprites" / f"{name}.webp"
        self.name, (self.w, self.h) = name, Image.open(io.BytesIO(p.read_bytes())).size
        self.uri = "data:image/webp;base64," + base64.b64encode(p.read_bytes()).decode()

    def at(self, x, y, h=None, extra=""):
        h = h or self.h
        return f'<image href="{self.uri}" x="{f(x)}" y="{f(y)}" width="{f(self.w * h / self.h)}" height="{f(h)}" {extra}/>'


def anim(kind, values, dur, times=None, ease=None, begin="0s", add=False):
    """An animateTransform that never ends. ease: one spline for every step, or a list of them."""
    n = len(values) - 1
    k = f' keyTimes="{";".join(f"{t:.4f}".rstrip("0").rstrip(".") for t in times)}"' if times else ""
    s = f' calcMode="spline" keySplines="{";".join(ease if isinstance(ease, list) else [ease] * n)}"' if ease else ""
    a = ' additive="sum"' if add else ""
    return f'<animateTransform attributeName="transform" type="{kind}" values="{";".join(values)}"{k}{s} dur="{dur}s" begin="{begin}" repeatCount="indefinite"{a}/>'


def fade(values, dur, times, begin="0s"):
    return f'<animate attributeName="opacity" values="{";".join(map(str, values))}" keyTimes="{";".join(map(str, times))}" dur="{dur}s" begin="{begin}" repeatCount="indefinite"/>'


def ease(spline, t):
    """The value of a keySpline at t."""
    x1, y1, x2, y2 = map(float, spline.split())
    lo, hi = 0.0, 1.0
    for _ in range(30):
        m = (lo + hi) / 2
        if 3 * (1 - m) ** 2 * m * x1 + 3 * (1 - m) * m * m * x2 + m ** 3 < t:
            lo = m
        else:
            hi = m
    return 3 * (1 - m) ** 2 * m * y1 + 3 * (1 - m) * m * m * y2 + m ** 3


INOUT, OUTQ, INQ = ".45 0 .55 1", ".1 .7 .3 1", ".6 0 .9 .4"


def poly(pts):
    return "M" + "L".join(f"{f(x)} {f(y)}" for x, y in pts) + "Z"


def clip(pts, a, b):
    """The part of a convex polygon that is nearer to a than to b."""
    mx, my, nx, ny = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, b[0] - a[0], b[1] - a[1]
    side = [(x - mx) * nx + (y - my) * ny for x, y in pts]
    out = []
    for i, p in enumerate(pts):
        q, s, t = pts[i - 1], side[i - 1], side[i]
        if (s <= 0) != (t <= 0):
            k = s / (s - t)
            out.append((q[0] + (p[0] - q[0]) * k, q[1] + (p[1] - q[1]) * k))
        if t <= 0:
            out.append(p)
    return out


def shatter(shape, seeds):
    cells = []
    for a in seeds:
        c = shape
        for b in seeds:
            if b is not a and c:
                c = clip(c, a, b)
        if len(c) > 2:
            cells.append(c)
    return cells


def middle(p):
    return sum(x for x, _ in p) / len(p), sum(y for _, y in p) / len(p)


def save(name, w, h, body, title, defs=""):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img"><title>{title}</title>'
           f'<defs>{defs}</defs>{body}</svg>\n')
    for one, light in ((svg, ""), (sunlit(svg, f"art-{name}"), "-light")):
        quiet = still(one) if name == "header" else re.sub(r"<animate(Transform)?\b[^>]*/>", "", one)
        for end, text in (("", flow(one, f"art-{name}", bool(light))), ("-still", quiet)):
            (OUT / f"art-{name}{light}{end}.svg").write_text(text, encoding="utf-8", newline="\n")
    print(name, len(svg) // 1024, "KB")


# ---------- the name, and the church window that gets broken ----------
def letters(text, size):
    """The name as outlines: an image cannot use the fonts of the page."""
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.ttLib import TTFont
    fonts = [TTFont(HERE / "sprites" / n) for n in ("name.ttf",)]
    x, out = 0, []
    for ch in text:
        for t in fonts:
            g = t.getBestCmap().get(ord(ch))
            if g:
                break
        k, gs = size / t["head"].unitsPerEm, t.getGlyphSet()
        pen = SVGPathPen(gs, ntos=f)
        gs[g].draw(TransformPen(pen, (k, 0, 0, -k, x, 0)))
        out.append(pen.getCommands())
        x += gs[g].width * k
    return "".join(out), x


def header():
    rnd, W, H = random.Random(11), 1200, 560
    LOOP, HIT, GONE, BACK, WHOLE = 11, .27, .42, .66, .80
    cx, top, half, spring, foot = 965, 22, 165, 215, 520
    arch = [(cx - half, foot), (cx - half, spring)]
    arch += [(cx + half - 2 * half * math.cos(t), spring - (spring - top) / math.sin(math.pi / 3) * math.sin(t)) for t in [k * math.pi / 3 / 9 for k in range(1, 10)]]
    arch += [(2 * cx - x, y) for x, y in reversed(arch[:-1])]
    rose = (cx, 205)
    seeds = [rose] + [(rose[0] + r * math.sin(a), rose[1] - r * math.cos(a)) for r, n, o in ((50, 6, 0), (103, 12, .26), (150, 14, 0)) for a in [2 * math.pi * k / n + o for k in range(n)]]
    seeds += [(cx - 128 + 64 * i + (32 if j % 2 else 0) - 8, 382 + 52 * j) for j in range(3) for i in range(5)]
    at = (cx - 20, 262)                                     # where the stone goes through
    shards = []
    for c in shatter(arch, seeds):
        mx, my = middle(c)
        ang, r = math.atan2(my - rose[1], mx - rose[0]), math.dist((mx, my), rose)
        col = GLASS[0] if r < 20 else GLASS[int((ang / (2 * math.pi) * 12 + r / 52) % 6)]
        d = max(math.dist((mx, my), at), 14)
        far = rnd.uniform(60, 300)
        far *= max(.35, 1 - d / 420)
        dx, dy = (mx - at[0]) / d * far * 1.3 + rnd.uniform(-70, 40), (my - at[1]) / d * far * .8 + rnd.uniform(-60, 60)
        room = [(lo - v if q < 0 else hi - v) / q for v, q, lo, hi in ((mx, dx, 40, W - 34), (my, dy, 34, H - 34)) if abs(q) > 1]
        if min(room + [1]) < 1:
            k = min(room) * rnd.uniform(.3, 1)
            dx, dy = dx * k, dy * k
        small = rnd.uniform(.3, .75)
        spin = rnd.uniform(-240, 240)
        rel = [(x - mx, y - my) for x, y in c]
        shine = [(x * .8, y * .8) for x, y in rel][: len(rel) // 2 + 1]
        shards.append(
            f'<g transform="translate({f(mx)} {f(my)})"><g>'
            + anim("translate", ["0 0", "0 0", f"{f(dx)} {f(dy)}", f"{f(dx * 1.06)} {f(dy * 1.06 + 12)}", "0 0", "0 0"], LOOP, [0, HIT, GONE, BACK, WHOLE, 1], ["0 0 1 1", OUTQ, "0 0 1 1", INOUT, "0 0 1 1"])
            + "<g>" + anim("rotate", ["0", "0", f(spin), f(spin * 1.12), "0", "0"], LOOP, [0, HIT, GONE, BACK, WHOLE, 1], ["0 0 1 1", OUTQ, "0 0 1 1", INOUT, "0 0 1 1"])
            + "<g>" + anim("scale", ["1", "1", f"{small:.2f}", f"{small:.2f}", "1", "1"], LOOP, [0, HIT, GONE, BACK, WHOLE, 1], ["0 0 1 1", OUTQ, "0 0 1 1", INOUT, "0 0 1 1"])
            + f'<path d="{poly(rel)}" fill="{col}" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>'
            + (f'<path d="{poly(shine)}" fill="#fff" fill-opacity=".22"/>' if len(shine) > 2 else "") + "</g></g></g></g>")
    frame = f'<path d="{poly(arch)}" fill="none" stroke="{INK}" stroke-width="19" stroke-linejoin="round"/><path d="{poly(arch)}" fill="none" stroke="{GOLD}" stroke-width="5" stroke-linejoin="round"/>'
    rock, kx, ky, kh, CATCH = Sprite("boulder"), 588, 214, 330, .82
    k = kh / 1053
    figure, out, home, go = rig.thrower(LOOP, HIT, CATCH, lambda x, y: rock.at(x - 21 / k, y - 21 / k, 42 / k))
    out, home = ((kx + x * k, ky + y * k) for x, y in (out, home))
    child = f'<g transform="translate({kx} {ky}) scale({k:.4f})">{figure}</g>'
    # out through the window, and back into the hand when the glass has closed again
    path = [out, out, ((out[0] + at[0]) / 2, min(out[1], at[1]) - 34), at, (at[0] + 60, at[1] + 40), (at[0] + 60, at[1] - 20), ((home[0] + at[0]) / 2, min(home[1], at[1]) - 60), home, home]
    tt = [0, go, (go + HIT) / 2, HIT, HIT + .03, CATCH - .08, CATCH - .035, CATCH, 1]
    seen = [(0, 0), (go - .001, 0), (go, 1), (HIT + .01, 1), (HIT + .03, 0), (CATCH - .08, 0), (CATCH - .06, 1), (CATCH - .001, 1), (CATCH, 0), (1, 0)]
    stone = (f'<g opacity="0">{fade([v for _, v in seen], LOOP, [round(t, 4) for t, _ in seen])}{anim("translate", [f"{f(x)} {f(y)}" for x, y in path], LOOP, tt)}'
             f'<g>{anim("rotate", ["0", "720"], 1.4)}{rock.at(-21, -21, 42)}</g></g>')
    _, wide = letters("qxbao", 100)
    word, _ = letters("qxbao", 100 * 545 / wide)
    name = f'<path transform="translate(20 372)" d="{word}" fill="url(#n)" stroke="{INK}" stroke-width="10" stroke-linejoin="round" paint-order="stroke"/>'
    defs = (f'<linearGradient id="n" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="1150" y2="0" spreadMethod="reflect"><stop offset="0" stop-color="{MINT}"/><stop offset=".25" stop-color="#8f6bff"/>'
            f'<stop offset=".5" stop-color="#ff5fc4"/><stop offset=".75" stop-color="{GOLD}"/><stop offset="1" stop-color="{MINT}"/>'
            + '<animateTransform attributeName="gradientTransform" type="translate" values="0 0;2300 0" dur="16s" repeatCount="indefinite"/></linearGradient>')
    save("header", W, H, frame + name + "".join(shards) + child + stone, "qxbao. A child throws a stone through a church window; the glass flies apart and comes back together.", defs)


# ---------- Sisyphus ----------
def stone():
    W, H, A, T = 840, 700, 22, 10
    man, rock = Sprite("man"), Sprite("boulder")
    L, r, mh, go = 760, 128, 262, 238
    x0, y0 = 58, 560
    ca, sa = math.cos(math.radians(A)), math.sin(math.radians(A))
    P = lambda u, v=0: (x0 + u * ca + v * sa, y0 - u * sa + v * ca)
    # a mountain that hangs in the air, so that nothing ends in a straight line
    ridge = [P(-30, 8), P(60, 0), P(210, 5), P(380, -1), P(560, 5), P(L - 6, 0)]
    under = [(742, 470), (700, 455), (640, 575), (590, 548), (520, 668), (452, 604), (388, 676), (318, 612), (240, 655), (176, 600), (96, 622)]
    rockface = f'<path d="{poly(ridge + under)}" fill="{INK}" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>'
    facets = [([P(60, 6), P(210, 11), (300, 560), (176, 592)], NIGHT), ([P(210, 11), P(380, 5), (452, 520), (388, 660), (300, 560)], "#352a66"),
              ([P(380, 5), P(560, 11), (590, 440), (520, 650), (452, 520)], NIGHT), ([P(560, 11), P(L - 14, 8), (734, 456), (640, 560), (590, 440)], "#43307f"),
              ([(300, 560), (388, 660), (318, 604)], VIOLET), ([(590, 440), (640, 560), (596, 536)], PINK), ([(452, 520), (468, 598), (500, 560)], "#1f8f96")]
    rockface += "".join(f'<path d="{poly(p)}" fill="{c}"/>' for p, c in facets)
    rockface += f'<path d="M{"L".join(f"{f(x)} {f(y)}" for x, y in ridge)}" fill="none" stroke="{MINT}" stroke-width="7" stroke-linejoin="round" stroke-linecap="round"/>'
    # up in heaves, a moment at the top, then everything runs back down
    steps, times, vals = 5, [0], [0]
    for k in range(steps):
        times += [.72 * (k + .72) / steps, .72 * (k + 1) / steps]
        vals += [go * (k + 1) / steps, go * (k + 1) / steps - (7 if k < steps - 1 else 0)]
    times += [.79, .94, 1]
    vals += [go, 0, 0]
    E = [INOUT, INOUT] * steps + [INOUT, INQ, INOUT]
    # he walks as far as the stone rolls, so everything is sampled from the one movement
    N, k = 260, mh / 1018
    pos = []
    for q in range(N + 1):
        t = q / N
        i = max(m for m in range(len(times) - 1) if times[m] <= t + 1e-9)
        pos.append(vals[i] + (vals[i + 1] - vals[i]) * ease(E[i], min(1, (t - times[i]) / (times[i + 1] - times[i]))))
    # running back down he only brakes the stone: his palms slide on it, and end where they began
    top = max(q for q in range(N + 1) if pos[q] > go - .01)
    hands = man.w * mh / man.h
    bx = hands + 10 + math.sqrt(max(r * r - (mh * .8 - r) ** 2, 0))
    move = anim("translate", [f"{f(v)} 0" for v in pos], T)
    roll = anim("rotate", [f(math.degrees(v / r)) for v in pos], T)
    him, arm = (f'<g transform="translate(0 {-mh + 6}) scale({k:.4f})">{x}</g>' for x in rig.pusher([v / k for v in pos], T, go / steps / k, (bx / k, (mh - 3 - r) / k), r / k, top))
    body = (f'{rockface}<g transform="translate({x0} {y0}) rotate(-{A})"><g>{move}{him}'
            f'<g transform="translate({f(bx)} {-r + 3})"><g>{roll}{rock.at(-r * rock.w / rock.h, -r, 2 * r)}</g></g>{arm}</g></g>')
    save("stone", W, H, body, "Sisyphus pushes a boulder up a mountain, and it rolls back down")


# ---------- the ship whose planks are replaced ----------
def ship():
    W, H, rnd = 840, 640, random.Random(4)

    def wave(y, amp, n, col, edge, dur, back):
        step = 1680 / n
        d = f"M-840 {y}" + "".join(f"q{f(step * .3)} {-amp} {f(step * .62)} {-amp * .9:.1f}q{f(-step * .16)} {amp * .5:.1f} {f(step * .38)} {amp * .9:.1f}" for _ in range(n * 2))
        shift = [f"{-840 if back else 0} 0", f"{0 if back else -840} 0"]
        return f'<g transform="translate(840 0)"><g>{anim("translate", shift, dur)}<path d="{d}V{y + 62}H-840Z" fill="{col}"/><path d="{d}" fill="none" stroke="{edge}" stroke-width="5" stroke-linejoin="round"/></g></g>'

    planks = []
    for k in range(6):
        new = k % 2
        x, y, b, T = 170 + k * 88, 412 + (k % 3) * 9, -k * 1.5, 9
        ex, ey, spin = x + rnd.uniform(-170, 170), rnd.uniform(30, 150), rnd.choice((-1, 1)) * rnd.uniform(160, 330)
        path = [f"{f(ex)} {f(ey)}", f"{f((x + ex) / 2 + 50)} {f((y + ey) / 2 - 60)}", f"{x} {y}"]
        turn = [f(spin), f(spin * .4), "3"]
        if not new:
            path, turn = path[::-1], turn[::-1]
        col, hi = ((GOLD, "#fff0b8") if k % 4 == 1 else (MINT, "#c9fff6")) if new else ("#4a3b86", PINK)
        planks.append(f'<g opacity="0">{fade([0, 1, 1, 0], T, [0, .12, .85, 1], f"{b}s")}{anim("translate", path, T, [0, .5, 1], INOUT, f"{b}s")}<g>{anim("rotate", turn, T, [0, .5, 1], INOUT, f"{b}s")}'
                      f'<path d="M-46 -8L44 -10L48 7L-44 9Z" fill="{col}" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/><path d="M-36 -4L36 -6" stroke="{hi}" stroke-width="3" stroke-linecap="round"/></g></g>')
    hull = f'<g>{anim("translate", ["0 0", "0 -13", "0 0"], 5.2, ease=INOUT)}<g>{anim("rotate", ["-2.4 420 460", "2.2 420 460", "-2.4 420 460"], 7.4, ease=INOUT)}<g transform="translate(10 76) scale({820 / 2140:.4f})">{rig.ship(2.6)}</g></g></g>'
    sea = lambda *a: f'<g mask="url(#m)">{"".join(a)}</g>'
    body = sea(wave(520, 22, 12, "#43307f", VIOLET, 15, True)) + hull + "".join(planks) + sea(wave(546, 24, 10, "#1b6f86", MINT, 11, False), wave(578, 20, 12, "#24408a", "#6f8cff", 8, True))
    defs = ('<linearGradient id="g"><stop offset=".02" stop-color="#000"/><stop offset=".2" stop-color="#fff"/><stop offset=".8" stop-color="#fff"/><stop offset=".98" stop-color="#000"/></linearGradient>'
            '<linearGradient id="v" x1="0" y1="0" x2="0" y2="1"><stop offset=".91" stop-color="#000" stop-opacity="0"/><stop offset=".97" stop-color="#000"/></linearGradient>'
            f'<mask id="m" maskUnits="userSpaceOnUse" x="0" y="440" width="{W}" height="200"><rect y="440" width="{W}" height="200" fill="url(#g)"/><rect y="0" width="{W}" height="{H}" fill="url(#v)"/></mask>')
    save("ship", W, H, body, "An old ship at sea: planks fly off it and new ones take their place", defs)


# ---------- gears and a coin that always falls the same way ----------
def gears():
    W, H, T, g, c = 840, 640, 12, Sprite("gear"), Sprite("coin")
    R, rim = 172, 322
    A, B = (264, 446), (264 + rim * math.cos(math.radians(-14)), 446 + rim * math.sin(math.radians(-14)))
    turn, t = 150, [0, .44, .5, .94, 1]

    def gear(p, r, a0, way):
        v = [f(a0), f(a0 + way), f(a0 + way), f(a0), f(a0)]
        return f'<g transform="translate({f(p[0])} {f(p[1])})"><g>{anim("rotate", v, T, t, INOUT)}{g.at(-r, -r, 2 * r)}</g></g>'

    # teeth of one wheel meet the gaps of the other along the line between the hubs
    line = -14
    body = gear(A, R, line, turn) + gear(B, R, line + 180 + 15, -turn)
    up = ["0 0", "0 -205", "0 0", "0 0", "0 -205", "0 0", "0 0"]
    tt = [0, .22, .44, .5, .72, .94, 1]
    E = [".2 .6 .4 1", ".6 0 .8 .4", "0 0 1 1", ".2 .6 .4 1", ".6 0 .8 .4", "0 0 1 1"]
    flips = ["1 1"] + [("1 .04", "1 1")[k % 2] for k in range(10)]
    half = [0] + [.044 * (k + 1) for k in range(10)]
    fl, ft = flips + flips, half + [.5 + x for x in half]
    fl, ft = fl + ["1 1"], ft + [1]
    r = 112
    coin = f'<g transform="translate(346 {f(B[1] - 88)})"><g>{anim("translate", up, T, tt, E)}<g>{anim("scale", fl, T, ft)}{c.at(-r * c.w / c.h, -r, 2 * r)}</g></g></g>'
    save("gears", W, H, body + coin, "Two gears turn forwards and back; a coin goes up and always comes down on the same side")


# ---------- one god becomes the other ----------
def gods():
    W, H, N, T = 840, 660, 11, 10
    a, d = Sprite("apollo"), Sprite("dionysus")

    def hub(s):
        """The middle of the foot of the bust: the two are laid over each other there."""
        al = Image.open(HERE / "sprites" / f"{s.name}.webp").convert("RGBA").getchannel("A").crop((0, s.h - 60, s.w, s.h - 10)).getbbox()
        return (al[0] + al[2]) / 2

    y0, defs, body = 20, f'<g id="a">{a.at(420 - hub(a), 20)}</g><g id="d">{d.at(420 - hub(d), 18)}</g>', ""
    for k in range(N):
        h = 624 / N
        defs += f'<clipPath id="c{k}"><rect x="0" y="{f(y0 + k * h - 2)}" width="{W}" height="{f(h + 3)}"/></clipPath>'
        way, s = (1 if k % 2 else -1), k * .016
        t = [0, .24 + s, .33 + s, .66 + s, .75 + s, 1]
        out = ["0 0", "0 0", f"{way * 215} 0", f"{way * 215} 0", "0 0", "0 0"]
        inn = [f"{-way * 215} 0", f"{-way * 215} 0", "0 0", "0 0", f"{-way * 215} 0", f"{-way * 215} 0"]
        o = [round(x, 4) for x in t]
        body += (f'<g>{fade([1, 1, 0, 0, 1, 1], T, o)}{anim("translate", out, T, t, INOUT)}<use href="#a" clip-path="url(#c{k})"/></g>'
                 f'<g opacity="0">{fade([0, 0, 1, 1, 0, 0], T, o)}{anim("translate", inn, T, t, INOUT)}<use href="#d" clip-path="url(#c{k})"/></g>')
    save("gods", W, H, body, "A bust of Apollo slides apart in slices and becomes Dionysus", defs)


# ---------- the same life again ----------
def wheel():
    W, H, cx, cy, R, T = 840, 820, 420, 410, 150, 48
    kids = [("child", 158), ("adult", 246), ("old", 216)]
    spiral = []
    for off, col, w in ((0, GOLD, 9), (2.1, PINK, 7), (4.2, MINT, 7)):
        pts = []
        for k in range(90):
            u = k / 89
            a, r = off + u * 7.6, 12 + (R - 22) * u ** .9 + (5 if k % 2 else -4) * u
            pts.append((r * math.cos(a), r * math.sin(a)))
        d = "M" + "L".join(f"{f(x)} {f(y)}" for x, y in pts)
        spiral.append(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="{w + 7}" stroke-linejoin="round" stroke-linecap="round"/><path d="{d}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>')
    rim = [((R + (5 if k % 2 else -5)) * math.cos(k * math.pi / 24), (R + (5 if k % 2 else -5)) * math.sin(k * math.pi / 24)) for k in range(48)]
    ring = f'<path d="{poly(rim)}" fill="none" stroke="{INK}" stroke-width="22" stroke-linejoin="round"/><path d="{poly(rim)}" fill="none" stroke="{VIOLET}" stroke-width="10" stroke-linejoin="round"/>'
    # they walk clockwise and the wheel rolls away under their feet: both speeds together are the speed of a step
    folk, pace = "", 40
    for k, ((n, h), size, half) in enumerate(zip(kids, ((406, 688), (851, 992), (574, 858)), (70, 148, 52))):
        z = h / size[1]
        figure, _ = getattr(rig, n)(2 * half / rig.DUTY * z / pace, half)
        folk += f'<g transform="rotate({-60 + 120 * k}) translate({f(-size[0] * z / 2)} {f(-R - h + 1)}) scale({z:.4f})">{figure}</g>'
    under = 360 / (math.degrees(pace / R) - 360 / T)
    body = f'<g transform="translate({cx} {cy})"><g>{anim("rotate", ["0", "-360"], f(under))}{"".join(spiral)}{ring}</g><g>{anim("rotate", ["0", "360"], T)}{folk}</g></g>'
    save("wheel", W, H, body, "A child, a grown traveller and an old person walk round a wheel for ever")


# ---------- strike the idol ----------
def idol():
    rnd, W, H, T = random.Random(5), 960, 700, 8
    s, m = Sprite("idol"), Sprite("hammer")
    x0, y0 = 96, 44
    box = [(x0 - 6, y0 - 6), (x0 + s.w + 6, y0 - 6), (x0 + s.w + 6, y0 + s.h + 6), (x0 - 6, y0 + s.h + 6)]
    seeds = [(x0 + s.w * (i + .5 + rnd.uniform(-.34, .34)) / 4, y0 + s.h * (j + .5 + rnd.uniform(-.34, .34)) / 6) for j in range(6) for i in range(4)]
    at, HIT, GONE, BACK, WHOLE = (x0 + s.w - 20, y0 + 150), .30, .44, .66, .82
    t, E = [0, HIT, GONE, BACK, WHOLE, 1], ["0 0 1 1", OUTQ, "0 0 1 1", INOUT, "0 0 1 1"]
    defs, body = f'<g id="i">{s.at(x0, y0)}</g>', ""
    for k, c in enumerate(shatter(box, seeds)):
        mx, my = middle(c)
        d = max(math.dist((mx, my), at), 40)
        far = 150 * min(1.5, 190 / d) * rnd.uniform(.8, 1.2)
        dx, dy = (mx - at[0]) / d * far - 14, (my - at[1]) / d * far * .8 + rnd.uniform(-26, 26)
        if my > y0 + s.h * .84:
            dx, dy = dx * .12, 0                            # the foot stays where it stands
        dx, dy = max(dx, 62 - mx), min(max(dy, 96 - my), H - 80 - my)
        spin = rnd.uniform(-75, 75) if dy else rnd.uniform(-3, 3)
        defs += f'<clipPath id="k{k}"><path d="{poly(c)}"/></clipPath>'
        body += (f'<g>{anim("translate", ["0 0", "0 0", f"{f(dx)} {f(dy)}", f"{f(dx * 1.05)} {f(dy * 1.05 + 8)}", "0 0", "0 0"], T, t, E)}'
                 f'<g>{anim("rotate", [f"{f(v)} {f(mx)} {f(my)}" for v in (0, 0, spin, spin * 1.1, 0, 0)], T, t, E)}<use href="#i" clip-path="url(#k{k})"/></g></g>')
    hh, px, py = 470, 700, 640
    w = m.w * hh / m.h
    swing = anim("rotate", [f"{a} {px} {py}" for a in (13, 13, 19, -31, -25, 13, 13)], T, [0, .14, .24, HIT, HIT + .05, .60, 1], [INOUT, INOUT, INQ, OUTQ, INOUT, INOUT])
    hammer = f'<g>{swing}{m.at(px - w * .5, py - hh, hh)}</g>'
    star = [((18 if k % 2 else 74) * math.cos(k * math.pi / 8), (18 if k % 2 else 74) * math.sin(k * math.pi / 8)) for k in range(16)]
    spark = f'<g transform="translate({at[0]} {at[1]})"><g opacity="0">{fade([0, 0, 1, 0, 0], T, [0, HIT - .004, HIT, HIT + .05, 1])}<path d="{poly(star)}" fill="{GOLD}" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/></g></g>'
    save("idol", W, H, body + hammer + spark, "A hammer breaks a marble head; the pieces fly apart and come back together", defs)


# ---------- the two long pages of the site ----------
def life():
    rnd, W, H = random.Random(3), 640, 640
    cells = ""
    for k in range(16):
        x, y, r, T = rnd.uniform(120, 520), rnd.uniform(110, 330), rnd.uniform(11, 26), rnd.uniform(5, 8)
        n = rnd.choice((5, 6, 7))
        p = [(r * rnd.uniform(.85, 1.1) * math.cos(2 * math.pi * i / n), r * rnd.uniform(.85, 1.1) * math.sin(2 * math.pi * i / n)) for i in range(n)]
        c = GLASS[k % 5]
        path = [f"{f(x)} {f(y)}", f"{f(x + rnd.uniform(-60, 60))} {f(y * .5 + 20)}", f"{f(x + rnd.uniform(-90, 90))} 34"]
        b = -k * .55
        cells += (f'<g opacity="0">{fade([0, 1, 1, 0], f(T), [0, .2, .7, 1], f"{b:.2f}s")}{anim("translate", path, f(T), begin=f"{b:.2f}s")}<g>{anim("rotate", ["0", f(rnd.choice((-1, 1)) * 200)], f(T))}'
                  f'<path d="{poly(p)}" fill="{c}" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/><path d="{poly([(a * .36, b2 * .36) for a, b2 in p])}" fill="{INK}"/></g></g>')
    hand = f'<g>{anim("rotate", ["-3 320 620", "3 320 620", "-3 320 620"], 9.6, ease=INOUT)}<g transform="translate(110 66) scale({560 / 1236:.4f})">{rig.hand()}</g></g>'
    # a pulse goes through the palm
    ring = "".join(f'<g transform="translate(330 420)"><g opacity="0">{fade([0, .95, 0, 0], 3, [0, .08, .6, 1], f"{b}s")}{anim("scale", [".1", "1", "1"], 3, [0, .6, 1], [OUTQ, OUTQ], f"{b}s")}'
                   f'<path d="{poly([((116 if i % 2 else 100) * math.cos(i * math.pi / 12), (116 if i % 2 else 100) * math.sin(i * math.pi / 12)) for i in range(24)])}" fill="none" stroke="{c}" stroke-width="8" stroke-linejoin="round"/></g></g>'
                   for b, c in ((-3, PINK), (-2.6, GOLD)))
    save("life", W, H, cells + hand + ring, "An open hand with a pulse in its palm; living cells rise from it")


def traces():
    rnd, W, H, s = random.Random(8), 640, 640, Sprite("voyager")
    stars = ""
    for k in range(18):
        y, r, T = rnd.uniform(30, 610), rnd.uniform(5, 15), rnd.uniform(7, 15)
        p = [((r if i % 2 else r * .34) * math.cos(i * math.pi / 4), (r if i % 2 else r * .34) * math.sin(i * math.pi / 4)) for i in range(8)]
        b = -rnd.uniform(0, 15)
        stars += (f'<g opacity="0">{fade([0, 1, 1, 0], f(T), [0, .12, .85, 1], f"{b:.1f}s")}{anim("translate", [f"20 {f(y)}", f"620 {f(y + 60)}"], f(T), begin=f"{b:.1f}s")}'
                  f'<path d="{poly(p)}" fill="{GLASS[k % 6]}" stroke="{INK}" stroke-width="3" stroke-linejoin="round"/></g>')
    call = ""
    for k in range(3):
        d = "M-34 -48A59 59 0 0 0 -34 48"
        call += (f'<g transform="translate(214 262) rotate(8)"><g opacity="0">{fade([0, 1, 0], 4.2, [0, .2, 1], f"{-1.4 * k:.1f}s")}{anim("scale", [".4", "2.6"], 4.2, begin=f"{-1.4 * k:.1f}s")}'
                 f'<path d="{d}" fill="none" stroke="{GOLD}" stroke-width="6" stroke-linecap="round"/></g></g>')
    ship = f'<g>{anim("translate", ["0 0", "-10 -16", "0 0"], 9, ease=INOUT)}<g>{anim("rotate", ["-3 370 320", "4 370 320", "-3 370 320"], 13, ease=INOUT)}{s.at(610 - s.w, 44)}</g></g>'
    save("traces", W, H, stars + call + ship, "Voyager drifts among the stars and keeps calling home")


# ---------- the bottom of the page ----------
def abyss():
    """Look long enough into the abyss, and it looks back."""
    rnd, W, H, T = random.Random(5), 1200, 1180, 15        # T divides the round of flow.py
    left, right, iris = Sprite("cliff"), Sprite("cliff2"), Sprite("iris")
    cx, cy, rx = 600, 830, 372
    # the dark: broken rings of rock that get darker towards the bottom
    def ring(k, n, seed, rough):
        r = random.Random(seed)
        out = []
        for i in range(n):
            a = 2 * math.pi * i / n + r.uniform(-.08, .08)
            q = k * r.uniform(1 - rough, 1 + rough)
            out.append((min(max(cx + 640 * q * math.cos(a), 6), W - 6), min(max(cy - 40 + 470 * q * math.sin(a), 250), H - 8)))
        return out
    dark = "".join(f'<path d="{poly(ring(k, n, s, .07))}" fill="{c}" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>'
                   for k, n, s, c in ((1.0, 26, 1, "#3a2c6e"), (.86, 22, 2, NIGHT), (.73, 20, 3, "#1f1840"), (.6, 18, 4, INK)))
    # open: how far the lids are apart, over one round
    K = [(0, 0), (.05, 0), (.13, .55), (.17, .45), (.24, 1), (.5, 1), (.512, .02), (.53, 1), (.56, 1.12), (.8, 1.06), (.812, .02), (.83, 1), (.9, .9), (.965, 0), (1, 0)]
    times = [t for t, _ in K]
    def lids(o):
        u, d = 262 * o - 74 * (1 - o), 214 * o + 78 * (1 - o)
        return f"M{cx - rx} {cy + 14}C{cx - 190} {f(cy + 14 - u)} {cx + 170} {f(cy - 6 - u)} {cx + rx} {cy - 8}C{cx + 200} {f(cy + d)} {cx - 210} {f(cy + d + 14)} {cx - rx} {cy + 14}Z"
    def fold(o, up):
        u = (262 * o - 74 * (1 - o)) * .86 + 96 if up else -(214 * o + 78 * (1 - o)) * .9 - 74
        return f"M{cx - rx + 26} {cy + (-34 if up else 50)}C{cx - 190} {f(cy + 8 - u)} {cx + 170} {f(cy - 8 - u)} {cx + rx - 24} {cy + (-52 if up else 34)}"
    ease_ = ";".join([".4 0 .4 1"] * (len(K) - 1))
    lid = lambda draw: f'd="{draw(1)}"><animate attributeName="d" values="{";".join(draw(o) for _, o in K)}" keyTimes="{";".join(f(t * 1000) + "e-3" for t in times)}" calcMode="spline" keySplines="{ease_}" dur="{T}s" repeatCount="indefinite"/></path>'
    # it wakes, searches, finds him, and does not let go
    G = [(0, 0, 20), (.2, 0, 20), (.27, 110, 6), (.33, 118, 10), (.4, -96, 24), (.46, -104, 20), (.515, -62, -66), (.86, -58, -72), (.93, 0, 20), (1, 0, 20)]
    look = lambda q: anim("translate", [f"{f(cx + x * q)} {f(cy + y * q)}" for _, x, y in G], T, [t for t, _, _ in G], INOUT)
    D = [(0, 1), (.52, 1), (.57, 1.42), (.63, 1.24), (.7, 1.36), (.86, 1.3), (.93, 1), (1, 1)]
    R = 158
    ball = (f'<path d="M0 0H{W}V{H}H0Z" fill="#cfc2ee"/><path d="{poly([(200, 560), (1000, 560), (1000, 770), (820, 742), (690, 760), (560, 738), (420, 764), (200, 830)])}" fill="#8f7cc9"/>'
            f'<path d="{poly([(200, 900), (330, 800), (300, 1100), (200, 1100)])}" fill="#a694db"/><path d="{poly([(1000, 900), (880, 800), (900, 1100), (1000, 1100)])}" fill="#a694db"/>')
    veins = "".join(f'<path d="M{x0} {y0}L{x1} {y1}L{x2} {y2}" fill="none" stroke="#c43fb0" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"/>'
                    for x0, y0, x1, y1, x2, y2 in ((250, 846, 330, 838, 372, 858), (300, 842, 336, 812, 366, 812), (950, 824, 872, 834, 838, 818), (900, 830, 868, 860, 834, 862)))
    eye = (f'<g clip-path="url(#lids)">{ball}{veins}<g transform="translate({cx - 62} {cy - 66})">{look(1)}<g>{iris.at(-R, -R, 2 * R)}</g>'
           f'<g>{anim("scale", [f"{v}" for _, v in D], T, [t for t, _ in D], INOUT)}<circle r="{f(R * .3)}" fill="{INK}"/></g><path d="M-58 -78L-30 -92L-16 -66L-46 -50Z" fill="#fff"/><path d="M40 44L54 38L58 54L46 58Z" fill="#fff" fill-opacity=".8"/></g></g>'
           f'<path fill="none" stroke="{INK}" stroke-width="30" stroke-linejoin="round" {lid(lids)}<path fill="none" stroke="{MINT}" stroke-width="6" stroke-linejoin="round" {lid(lids)}'
           f'<path fill="none" stroke="{VIOLET}" stroke-width="9" stroke-linecap="round" {lid(lambda o: fold(o, 1))}<path fill="none" stroke="#5b35c8" stroke-width="7" stroke-linecap="round" {lid(lambda o: fold(o, 0))}')
    # smaller ones open round it when it has found him
    small = ""
    for i, (x, y, r) in enumerate([(196, 1010, 40), (330, 1096, 26), (1010, 1030, 44), (884, 1108, 24), (1090, 890, 28), (112, 868, 24), (600, 1118, 20)]):
        a = .55 + .022 * i
        o = lambda q, r=r, x=x, y=y: f"M{x - r} {y}Q{x} {f(y - 1.25 * r * q)} {x + r} {y}Q{x} {f(y + 1.05 * r * q)} {x - r} {y}Z"
        ts = [0, a, a + .02, .72 + .01 * i, .727 + .01 * i, .735 + .01 * i, .86 + .008 * i, .885 + .008 * i, 1]
        va = [0, 0, 1, 1, .05, 1, 1, 0, 0]
        an = f'<animate attributeName="d" values="{";".join(o(v) for v in va)}" keyTimes="{";".join(f"{t:.3f}" for t in ts)}" dur="{T}s" repeatCount="indefinite"/>'
        c = GLASS[(i * 2 + 1) % 6]
        dx, dy = 545 - x, 200 - y
        q = r * .3 / math.hypot(dx, dy)
        lit = fade([1 if v > .04 else 0 for v in va], T, [round(t, 3) for t in ts])
        small += (f'<g>{lit}<clipPath id="s{i}"><path d="{o(1)}">{an}</path></clipPath><g clip-path="url(#s{i})"><path d="{o(1)}" fill="#cfc2ee"/><circle cx="{f(x + dx * q)}" cy="{f(y + dy * q)}" r="{f(r * .46)}" fill="{c}" stroke="{INK}" stroke-width="3"/>'
                  f'<circle cx="{f(x + dx * q)}" cy="{f(y + dy * q)}" r="{f(r * .2)}" fill="{INK}"/></g><path d="{o(1)}" fill="none" stroke="{c}" stroke-width="4" stroke-linejoin="round">{an}</path></g>')
    # its light climbs to him
    beam = "".join(f'<path d="{poly(p)}" fill="{c}" fill-opacity=".{o}"/>' for p, c, o in (([(470, 700), (690, 700), (640, 160), (520, 170)], 'url(#beam)', 30), ([(520, 700), (640, 700), (606, 120), (548, 130)], 'url(#beam)', 40)))
    beam = f'<g opacity=".9">{fade([0, 0, .5, .3, 1, .1, 1, 1, .1, .9, 0, 0], T, [0, .1, .24, .4, .5, .512, .53, .8, .812, .83, .95, 1])}{beam}</g>'
    # pebbles go over the edge and never land
    stones = ""
    for x, r, c, b in ((548, 9, "#5b4a8c", 0), (560, 6, "#8a6fb8", .6), (536, 7, "#43307f", 7.9)):
        p = [(r * rnd.uniform(.8, 1.2) * math.cos(i * 1.257), r * rnd.uniform(.8, 1.2) * math.sin(i * 1.257)) for i in range(5)]
        at = [b / T + .03, b / T + .03 + .11]
        fall = [f"{x + 26 * q:.0f} {268 + 560 * q * q:.0f}" for q in (0, .25, .5, .75, 1)]
        ts = [0] + [at[0] + (at[1] - at[0]) * q for q in (0, .25, .5, .75, 1)] + [1]
        stones += (f'<g opacity="0">{fade([0, 0, 1, 1, 0, 0], T, [round(v, 4) for v in (0, at[0] - .001, at[0], at[1] - .02, at[1], 1)])}{anim("translate", fall[:1] + fall + fall[-1:], T, ts)}'
                   f'<path d="{poly(p)}" fill="{c}" stroke="{INK}" stroke-width="4" stroke-linejoin="round"/></g>')
    # he leans in, starts when it finds him, and leans in again
    nod = [(0, 0), (.1, 2), (.24, 5), (.5, 5), (.53, -8), (.58, -6), (.7, -5), (.82, 3), (.95, 2), (1, 0)]
    hl, hr, ty = 640, 520, 208
    man = f'<g transform="translate(182 56) scale({200 / 1166:.4f})">{rig.gazer(T, nod)}</g>'
    body = (dark + small + beam + eye + stones + right.at(W - right.w * hr / right.h + 3, ty + 42, hr) + left.at(-3, ty, hl) + man)
    save("abyss", W, H, body, "A man on the edge of a chasm looks down into the dark. A giant eye opens at the bottom and looks back at him.",
         f'<clipPath id="lids"><path {lid(lids)}</clipPath><linearGradient id="beam" gradientUnits="userSpaceOnUse" x1="0" y1="640" x2="0" y2="150"><stop stop-color="{MINT}"/><stop offset="1" stop-color="#d8fff8" stop-opacity="0"/></linearGradient>')


def walker():
    """The traveller for stats.py, which runs where there is no Pillow. First line: how far one turn of the walk goes."""
    figure, far = rig.adult(1.2)
    (HERE.parent / "scripts" / "walker.svg.txt").write_text(f"{far}\n{figure}\n", encoding="utf-8", newline="\n")


for name, draw in dict(walker=walker, header=header, stone=stone, ship=ship, gears=gears, gods=gods, wheel=wheel, idol=idol, life=life, traces=traces, abyss=abyss).items():
    if not ONLY or name in ONLY:
        draw()
