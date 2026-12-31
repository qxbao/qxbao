"""Cut a drawn figure into parts at its joints and pose it.

All coordinates are pixels of the drawing as it was cut out of its sheet, so they can be read off the picture.
A part is a polygon of the drawing plus discs round its joints, so that neighbours overlap when they turn. A stub is
plain ink that carries a limb on to its hidden joint, behind whatever covers it.
"""
import base64
import io
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw
from scipy import ndimage
from scipy.interpolate import PchipInterpolator

INK = (22, 16, 44)
SS = 4


def n(x):
    s = f"{x:.1f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


class Figure:
    def __init__(self, name, height, rim=True):
        """height: of the drawing the coordinates belong to"""
        self.im = Image.open(Path(__file__).parent / "sprites" / f"{name}.webp").convert("RGBA")
        self.pad = 3 if rim else 0
        self.k = (self.im.height - 2 * self.pad) / height

    def _mask(self, polys, discs=()):
        m = Image.new("L", (self.im.width * SS, self.im.height * SS))
        d = ImageDraw.Draw(m)
        t = lambda x, y: ((x * self.k + self.pad) * SS, (y * self.k + self.pad) * SS)
        for p in polys:
            d.polygon([t(*q) for q in p], fill=255)
        for x, y, r in discs:
            (a, b), q = t(x, y), r * self.k * SS
            d.ellipse([a - q, b - q, a + q, b + q], fill=255)
        return m.resize(self.im.size, Image.BOX)

    def points(self, poly):
        """Every solid pixel of the drawing inside a polygon."""
        a = np.asarray(ImageChops.multiply(self.im.getchannel("A"), self._mask([poly])))
        y, x = np.where(a > 128)
        return np.stack([(x + .5 - self.pad) / self.k, (y + .5 - self.pad) / self.k], 1)

    def part(self, poly=None, discs=(), stub=None, less=(), patch=None):
        """An <image> of one part. less: polygons taken away. patch: ink laid over the hole that another part leaves."""
        out = Image.new("RGBA", self.im.size)
        if stub:
            out.paste(Image.new("RGBA", self.im.size, INK), (0, 0), self._mask([stub]))
        if poly or discs:
            cut = self.im.copy()
            a = self._mask([poly] if poly else [], discs)
            if less:
                a = ImageChops.multiply(a, ImageChops.invert(self._mask(less)))
            a = ImageChops.multiply(cut.getchannel("A"), a)
            if less:
                a = self._tidy(a, less)
            cut.putalpha(a)
            out = Image.alpha_composite(out, cut)
        if patch:
            over = Image.new("RGBA", self.im.size, INK)
            over.putalpha(self._mask([patch]))
            out = Image.alpha_composite(out, over)
        return self.image(out)

    def _tidy(self, a, less):
        """Drop the threads of outline that stay behind along a cut."""
        v = np.asarray(a)
        solid = v > 90
        y, x = np.mgrid[-3:4, -3:4]
        disc = x * x + y * y <= 9.5
        thick = ndimage.binary_dilation(ndimage.binary_opening(solid, disc), np.ones((3, 3)), iterations=1)
        near = ndimage.binary_dilation(np.asarray(self._mask(less)) > 20, iterations=6)
        return Image.fromarray(np.where(near & ~thick, 0, v).astype("uint8"))

    def image(self, out):
        # crumbs of the neighbours along a cut
        a = np.asarray(out.getchannel("A"))
        lab, count = ndimage.label(a > 24, np.ones((3, 3)))
        if count > 1:
            size = ndimage.sum(a > 24, lab, range(1, count + 1))
            keep = ndimage.binary_dilation(np.isin(lab, 1 + np.where(size > .06 * size.max())[0]), iterations=1)
            out.putalpha(Image.fromarray(np.where(keep, a, 0).astype("uint8")))
        x0, y0, x1, y1 = out.getchannel("A").getbbox()
        b = io.BytesIO()
        out.crop((x0, y0, x1, y1)).save(b, "WEBP", quality=84, method=6, alpha_quality=90)
        k, p = self.k, self.pad
        return (f'<image href="data:image/webp;base64,{base64.b64encode(b.getvalue()).decode()}" x="{n((x0 - p) / k)}" y="{n((y0 - p) / k)}" '
                f'width="{n((x1 - x0) / k)}" height="{n((y1 - y0) / k)}"/>')

    @property
    def all(self):
        return [(-20, -20), (self.im.width / self.k + 20, -20), (self.im.width / self.k + 20, self.im.height / self.k + 20), (-20, self.im.height / self.k + 20)]


def turn(angles, at, dur, inner, times=None, begin=0):
    """inner turned about a joint, through the given angles (degrees), for ever."""
    if max(angles) - min(angles) < .05 and abs(angles[0]) < .05:
        return inner
    k = f' keyTimes="{";".join(n4(t) for t in times)}"' if times else ""
    b = f' begin="{begin:.2f}s"' if begin else ""
    return (f'<g transform="translate({n(at[0])} {n(at[1])})"><g><animateTransform attributeName="transform" type="rotate" values="{";".join(n(a) for a in angles)}"{k} dur="{dur:.2f}s"{b} repeatCount="indefinite"/>'
            f'<g transform="translate({n(-at[0])} {n(-at[1])})">{inner}</g></g></g>')


def slide(points, dur, inner):
    return f'<g><animateTransform attributeName="transform" type="translate" values="{";".join(f"{n(x)} {n(y)}" for x, y in points)}" dur="{dur:.2f}s" repeatCount="indefinite"/>{inner}</g>'


def n4(t):
    return f"{t:.4f}".rstrip("0").rstrip(".") or "0"


def ang(a, b):
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def wrap(a):
    return (a + 180) % 360 - 180


def reach(root, mid, end, target, side, at=None):
    """Turn a two-bone limb so that its end is at the target. Gives the two turns, both measured from the drawing."""
    at = at or root
    l1, l2 = math.dist(root, mid), math.dist(mid, end)
    d = min(max(math.dist(at, target), abs(l1 - l2) + 1), l1 + l2 - .5)
    a = math.degrees(math.acos((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)))
    first = ang(at, target) + side * a
    knee = (at[0] + l1 * math.cos(math.radians(first)), at[1] + l1 * math.sin(math.radians(first)))
    return wrap(first - ang(root, mid)), wrap(ang(knee, target) - ang(mid, end))


def about(p, c, a):
    r = math.radians(a)
    x, y = p[0] - c[0], p[1] - c[1]
    return c[0] + x * math.cos(r) - y * math.sin(r), c[1] + x * math.sin(r) + y * math.cos(r)


DUTY = .6           # the share of a cycle a foot is on the ground: for a moment both are


def glide(a, b, va, vb, t):
    """From a to b in unit time, leaving with speed va and arriving with vb."""
    return (2 * t ** 3 - 3 * t * t + 1) * a + (t ** 3 - 2 * t * t + t) * va + (3 * t * t - 2 * t ** 3) * b + (t ** 3 - t * t) * vb


def ramp(t):
    t = min(max(t, 0), 1)
    return t * t * (3 - 2 * t)


def step(p, half, foot, push=34, strike=16, clear=14):
    """The ankle (forward, up from the ground) and the pitch of the foot at phase p of a walk.

    The heel lands first and the sole rolls down on it; the foot stays where it is while the body passes over it;
    the heel comes up while the ball of the foot still holds; then the leg swings through."""
    heel, ball, high = foot

    def rolled(x, a):
        """The foot turned by a about the part that is on the ground: the ball when the heel is up, else the heel."""
        c, q = (ball if a > 0 else heel), math.radians(a)
        return x + c + (-c) * math.cos(q) + high * math.sin(q), high * math.cos(q) + c * math.sin(q)
    p %= 1
    if p < DUTY:
        x = half * (1 - 2 * p / DUTY)
        a = -strike * (1 - ramp(p / .1)) + push * ramp((p - .34) / (DUTY - .34)) ** 1.3
        return (*rolled(x, a), a)
    q, v = (p - DUTY) / (1 - DUTY), -2 * half / DUTY * (1 - DUTY)
    (x0, y0), (x1, y1) = rolled(-half, push), rolled(half, -strike)
    a = push * (1 + .5 * math.sin(math.pi * min(q / .5, 1))) * (1 - ramp(q / .7)) - strike * ramp((q - .35) / .65)
    x, y = glide(x0, x1, v, v, q), y0 + (y1 - y0) * ramp(q) + clear * math.sin(math.pi * q) ** 2
    # nothing scrapes along the ground
    e = math.radians(a)
    low = min(y - high * math.cos(e) - c * math.sin(e) for c in (heel, ball * 1.06))
    return x, y + max(0, 3 * math.sin(math.pi * q) - low), a


class Leg:
    def __init__(self, fig, hip, knee, ankle, flat, thigh, shin, foot, r=(0, 0), stub=None, shin_stub=None):
        """flat: the turn that lays the sole of the drawing on the ground; r: radius of the knee and the ankle"""
        self.hip, self.knee, self.ankle, self.flat = hip, knee, ankle, flat
        self.thigh = fig.part(thigh, [(*knee, r[0])] if thigh and r[0] else (), stub) if thigh or stub else ""
        self.shin = fig.part(shin, [(*knee, r[0]), (*ankle, r[1])] if r[0] else (), shin_stub)
        self.foot = fig.part(foot, [(*ankle, r[1])] if r[1] else ())
        self.long = math.dist(hip, knee) + math.dist(knee, ankle)
        # the sole, measured from the drawing: the turn that lays it flat, heel and ball against the ankle, height of the ankle
        px = fig.points(foot) - np.array(ankle)
        best = None
        for t in np.arange(flat - 9, flat + 9.1, .5):
            c, q = math.cos(math.radians(t)), math.sin(math.radians(t))
            x, y = px[:, 0] * c - px[:, 1] * q, px[:, 0] * q + px[:, 1] * c
            on = x[y > y.max() - 7]
            if best is None or on.max() - on.min() > best[0]:
                best = (on.max() - on.min(), t, on.min(), on.max(), y.max())
        wide, self.flat, heel, toe, high = best
        self.sole = (heel, heel + .93 * wide, high)

    def pose(self, target, pitch, dy=0):
        a, b = reach(self.hip, self.knee, self.ankle, target, -1, (self.hip[0], self.hip[1] + dy))
        return a, b, self.flat + pitch

    def draw(self, poses, dur):
        poses = [p for p in poses]
        foot = turn([wrap(c - b) for _, b, c in poses], self.ankle, dur, self.foot)
        shin = turn([wrap(b - a) for a, b, _ in poses], self.knee, dur, foot + self.shin)
        return turn([a for a, _, _ in poses], self.hip, dur, shin + self.thigh)


def ride(legs, half, ground, p, mid, reach_=.985, **how):
    """Where both ankles are, and how much the hips rise: as high as the leg that carries them allows."""
    at, top = [], []
    for i, leg in enumerate(legs):
        x, up, pitch = step(p + i / 2, half, leg.sole, **how)
        at.append((mid + x, ground - up, pitch))
        q = (p + i / 2) % 1
        if q < DUTY:
            # the weight moves from one leg to the other while both are down
            free = 40 * (1 - ramp(min(q, DUTY - q) / (DUTY - .5)))
            top.append(at[-1][1] - math.sqrt(max((leg.long * reach_) ** 2 - (mid + x - leg.hip[0]) ** 2, 1)) - leg.hip[1] - free * .12)
    return at, max(top)


def walk(legs, half, ground, dur, frames=36, mid=0, bend=.985, **how):
    """(legs drawn, the rise and fall of the body, the way one cycle goes). ground: height of the soles."""
    all_ = [ride(legs, half, ground, k / frames, mid, bend, **how) for k in range(frames)]
    raw = [d for _, d in all_]
    rise = [sum(raw[(k + o) % frames] * w for o, w in zip(range(-3, 4), (1, 3, 5, 6, 5, 3, 1))) / 24 for k in range(frames)]
    out = []
    for i, leg in enumerate(legs):
        poses = [leg.pose(at[i][:2], at[i][2], d) for (at, _), d in zip(all_, rise)]
        out.append(slide([(0, d) for d in rise + rise[:1]], dur, leg.draw(poses + poses[:1], dur)))
    return out, rise + rise[:1], 2 * half / DUTY


# ---------- the figures ----------
def swing(a, dur, frames=36, off=0.0, mean=0.0, f=1):
    return [mean + a * math.cos(2 * math.pi * f * (k / frames + off)) for k in range(frames + 1)]


def adult(dur, half=148):
    g = Figure("adult", 992)
    far_leg = Leg(g, (455, 560), (375, 738), (270, 890), -17, [(372, 600), (480, 595), (472, 652), (430, 742), (385, 775), (300, 745), (340, 690)],
                  [(300, 720), (440, 730), (395, 770), (384, 790), (364, 842), (310, 900), (300, 905), (235, 870), (250, 850), (268, 775)],
                  [(236, 862), (310, 880), (308, 930), (352, 962), (354, 988), (265, 988), (198, 915)], (46, 36), [(410, 540), (510, 540), (480, 640), (400, 700), (372, 610)])
    near_leg = Leg(g, (490, 560), (582, 745), (628, 898), 18, [(472, 652), (480, 590), (578, 570), (586, 576), (618, 690), (630, 750), (600, 775), (535, 770), (520, 700)],
                   [(533, 745), (632, 740), (654, 810), (642, 832), (664, 895), (660, 905), (600, 930), (598, 900), (543, 842), (536, 790)],
                   [(600, 890), (665, 890), (750, 888), (772, 915), (700, 965), (622, 995), (608, 950)], (46, 34), [(440, 540), (560, 540), (565, 600), (500, 670), (450, 620)])
    legs, rise, far = walk((near_leg, far_leg), half, 984, dur, mid=476)
    cape_p = [(-10, 612), (30, 525), (110, 465), (240, 425), (350, 275), (362, 268), (392, 350), (356, 430), (345, 560), (372, 608), (340, 698), (300, 705), (170, 758), (80, 650), (50, 575)]
    arm_p = [(385, 352), (440, 345), (452, 400), (428, 440), (430, 540), (452, 590), (436, 616), (378, 592), (384, 540), (356, 440)]
    staff_p = [(553, 360), (612, 382), (700, 375), (825, 300), (842, 335), (690, 435), (645, 470), (575, 492), (562, 478), (566, 440), (553, 432)]
    lamp_p = [(786, 351), (806, 347), (818, 380), (862, 440), (860, 560), (840, 575), (742, 575), (734, 440), (772, 385)]
    leg_ps = [[(372, 604), (480, 597), (578, 573), (640, 640), (800, 900), (800, 1010), (180, 1010), (250, 760), (340, 700)]]
    cape = turn(swing(3.2, dur, off=.1, mean=1, f=2), (400, 250), dur, g.part(cape_p, stub=[(362, 262), (480, 280), (470, 590), (380, 604), (345, 555)]))
    lamp = turn(swing(9, dur, off=.12), (796, 340), dur, g.part(lamp_p))
    staff = turn(swing(3, dur, off=.05), (520, 350), dur, lamp + g.part(staff_p, less=[lamp_p], stub=[(500, 350), (560, 366), (560, 432), (500, 420)]))
    body = g.part(g.all, less=[cape_p, staff_p, lamp_p] + leg_ps, patch=[(392, 352), (445, 352), (452, 440), (440, 592), (374, 592), (362, 440)])
    low = [(355, 415), (430, 415), (430, 540), (452, 590), (436, 616), (378, 592), (384, 540), (356, 440)]
    lower = turn([min(0, v) for v in swing(-14, dur, off=.05, mean=-8)], (398, 420), dur, g.part(low, [(398, 420, 34)]))
    arm = turn(swing(17, dur, mean=-2), (432, 290), dur, lower + g.part(arm_p, [(398, 420, 34)], stub=[(405, 290), (465, 290), (446, 380), (385, 380)], less=[[(340, 425), (470, 425), (470, 630), (340, 630)]]))
    cloak = g.part([(345, 200), (560, 180), (562, 236), (500, 300), (390, 354), (362, 330), (362, 262)])
    top = slide([(0, d) for d in rise], dur, body + arm + cloak)
    back = lambda s: slide([(0, d) for d in rise], dur, s)
    return back(staff) + back(cape) + legs[1] + legs[0] + top, far


def child(dur, half=70):
    g = Figure("child", 688)
    far_leg = Leg(g, (175, 440), (122, 532), (76, 588), -30, [(104, 499), (166, 513), (146, 541), (100, 522)], [(98, 520), (148, 541), (92, 592), (58, 566)],
                  [(50, 548), (104, 592), (74, 640), (104, 665), (100, 684), (45, 684), (-4, 615)], (27, 22), [(140, 430), (215, 430), (172, 512), (108, 498)])
    near_leg = Leg(g, (212, 440), (266, 525), (290, 600), 22, [(240, 503), (292, 484), (295, 524), (243, 530)], [(242, 528), (296, 520), (312, 588), (272, 610)],
                   [(262, 608), (322, 570), (332, 600), (400, 606), (410, 628), (310, 692), (288, 645)], (27, 24), [(172, 430), (252, 430), (288, 486), (238, 505)])
    legs, rise, way = walk((near_leg, far_leg), half, 678, dur, mid=194)
    arm_p = [(178, 178), (194, 235), (132, 287), (100, 362), (88, 396), (52, 414), (16, 385), (42, 340), (22, 315), (78, 243), (148, 188)]
    far_p = [(260, 212), (272, 225), (302, 278), (356, 310), (404, 340), (382, 384), (312, 380), (264, 344)]
    far = turn(swing(-24, dur, mean=16), (248, 222), dur, g.part(far_p, stub=[(225, 215), (264, 222), (266, 342), (235, 330)]))
    arm = turn(swing(-26, dur, mean=-22), (178, 214), dur, g.part(arm_p, [(180, 214, 24)]))
    leg_ps = [[(104, 499), (180, 516), (236, 504), (302, 480), (420, 600), (420, 700), (-10, 700), (-10, 540)]]
    body = g.part(g.all, less=[far_p, [(150, 188), (188, 300), (128, 296), (100, 365), (52, 420), (0, 385), (0, 300), (78, 240)]] + leg_ps, patch=[(180, 186), (190, 232), (192, 304), (164, 306), (132, 306), (146, 250), (160, 200)])
    return slide([(0, d) for d in rise], dur, far) + legs[1] + legs[0] + slide([(0, d) for d in rise], dur, body + arm), way


def old(dur, half=52):
    g = Figure("old", 858)
    far_leg = Leg(g, (225, 440), (205, 610), (118, 738), -30, None, [(112, 686), (168, 728), (160, 752), (132, 768), (98, 704)],
                  [(95, 695), (122, 705), (162, 752), (150, 780), (178, 822), (176, 848), (108, 848), (38, 775)], (24, 24), None, [(165, 600), (235, 610), (166, 738), (112, 692)])
    near_leg = Leg(g, (270, 440), (306, 610), (326, 762), 0, None, [(300, 720), (352, 716), (354, 756), (300, 756)],
                   [(282, 744), (368, 744), (362, 790), (438, 828), (438, 852), (282, 855)], (24, 24), None, [(275, 600), (340, 600), (352, 740), (300, 746)])
    legs, rise, way = walk((near_leg, far_leg), half, 850, dur, mid=250, bend=.96, push=20, strike=8, clear=8)
    arm_p = [(372, 288), (420, 308), (478, 324), (560, 334), (580, 375), (566, 408), (530, 418), (500, 406), (478, 436), (464, 412), (470, 388), (452, 422), (410, 410), (340, 377), (333, 312)]
    cane_p = [(500, 402), (565, 402), (560, 485), (534, 540), (534, 640), (504, 862), (470, 862), (492, 700), (502, 530), (525, 485)]
    leg_ps = [[(90, 690), (120, 686), (165, 726), (300, 742), (350, 716), (372, 730), (460, 820), (460, 870), (20, 870), (20, 740)]]
    fr = 36
    # the stick is planted with the far foot and keeps its place on the ground
    lean, lift = [], []
    for k in range(fr + 1):
        x, up, _ = step(k / fr + .5, half, (-20, 60, 88), 20, 8, 8)
        up = max(0, up - 88)
        lean.append(-math.degrees(math.asin((x + 6) / 470)))
        lift.append(up)
    cane = turn(lean, (545, 385), dur, g.part(cane_p, [(545, 392, 14)]))
    arm = turn([-l * .22 for l in lift], (345, 300), dur, cane + g.part(arm_p))
    body = g.part(g.all, less=[arm_p, cane_p] + leg_ps, patch=[(330, 306), (412, 306), (404, 420), (340, 382)])
    nod = turn(swing(1.2, dur, f=2), (270, 640), dur, body + arm)
    return legs[1] + legs[0] + slide([(0, d) for d in rise], dur, nod), way


def pusher(pos, dur, stride, centre, radius, top):
    """Sisyphus, as (what is behind the stone, what is in front of it).

    pos: how far up he is at each frame, in pixels of the drawing. Everything follows from it, so nothing slides: a foot
    stays on the ground it stands on, and a hand stays on the piece of stone it holds while the stone rolls past him.
    centre, radius: the stone, in the drawing. top: the frame after which it runs back down."""
    g = Figure("man", 1018)
    front = Leg(g, (490, 490), (645, 690), (556, 922), 0, [(588, 558), (638, 562), (702, 660), (694, 722), (598, 735), (505, 652), (560, 602)],
                [(590, 690), (697, 690), (692, 742), (592, 925), (524, 930), (532, 780)], [(518, 900), (592, 900), (684, 968), (684, 1004), (488, 1004), (488, 940)],
                (48, 36), [(430, 480), (555, 490), (600, 565), (600, 690), (505, 648)])
    back = Leg(g, (410, 490), (265, 725), (58, 912), 0, [(250, 614), (325, 600), (352, 640), (400, 648), (345, 718), (310, 748), (232, 748), (212, 700), (245, 670)],
               [(222, 688), (305, 762), (210, 820), (98, 920), (0, 895), (14, 878), (98, 800), (142, 732)], [(-4, 890), (102, 900), (148, 980), (148, 1022), (36, 1022)],
               (44, 42), [(350, 480), (470, 490), (400, 646), (262, 612), (300, 560)])
    near_p = [(655, 206), (745, 236), (830, 238), (915, 233), (932, 182), (1000, 140), (1044, 150), (1044, 240), (960, 295), (830, 334), (735, 336), (645, 308), (655, 260)]
    far_p = [(712, 160), (780, 148), (900, 110), (920, -5), (1020, -5), (1020, 110), (1000, 138), (930, 172), (912, 222), (850, 226), (745, 233), (705, 214)]
    leg_ps = [[(588, 556), (640, 560), (720, 660), (700, 1030), (480, 1030), (520, 700), (505, 654), (560, 602)],
              [(236, 618), (325, 602), (352, 642), (402, 650), (345, 730), (150, 1030), (-10, 1030), (-10, 870), (140, 730), (230, 690)]]
    body = g.part(g.all, less=[near_p, far_p] + leg_ps)
    hip, S1, E1, W1, S2, E2, W2 = (450, 480), (600, 225), (742, 286), (925, 256), (650, 200), (788, 190), (922, 140)
    PALM1, UP1, PALM2, UP2 = (978, 252), -40, (968, 98), -64             # the palm, and the way the fingers point
    LOW, HIGH, HOLD = 9, 29, .62                        # a hand takes hold low, rides up with the stone, lets go and comes back
    cycle = math.radians(HIGH - LOW) * radius / HOLD
    half = stride * DUTY
    DROP = 6
    # far too fast for his hands to follow on the way down: they slide on the stone to the hold they start from
    last, held = round(pos[top] / cycle) * cycle, []
    for q, p in enumerate(pos):
        held.append(p if q <= top else last + (pos[top] - last) * (p / pos[top]))
    fr, bodyturn, arms, farms, slack = [], [], [], [], 0
    for p, grip in zip(pos, held):
        ph = p / (2 * stride)
        at, _ = ride((front, back), half, 1006, ph, 285, push=36, strike=4, clear=26)
        fr.append([leg.pose(a[:2], a[2], DROP) for leg, a in zip((front, back), at)])
        lean = 20 - 2.6 * (.5 + .5 * math.cos(4 * math.pi * (ph - .08)))
        bodyturn.append(lean)
        for S, E, W, palm, up, off, side, out in ((S1, E1, W1, PALM1, UP1, 0, 0, arms), (S2, E2, W2, PALM2, UP2, .5, 0, farms)):
            q = (grip / cycle + off) % 1
            if q < HOLD:
                a, away = LOW + (HIGH - LOW) * q / HOLD, 0
            else:
                t = (q - HOLD) / (1 - HOLD)
                v = (HIGH - LOW) / HOLD * (1 - HOLD)
                a, away = glide(HIGH, LOW, v, v, t), 46 * math.sin(math.pi * t) ** 1.2
            e = math.radians(a)
            touch = (centre[0] - (radius + away) * math.cos(e), centre[1] - (radius + away) * math.sin(e))
            hand = -(90 - a) - up + (10 * away / 46)
            w = about((touch[0] + W[0] - palm[0], touch[1] + W[1] - palm[1]), touch, hand)
            root = about(S, hip, lean)
            root = (root[0], root[1] + DROP)
            slack = max(slack, math.dist(root, w) - math.dist(S, E) - math.dist(E, W))
            one, two = reach(S, E, W, w, 1, root)
            out.append((one - lean, two - lean, hand - lean))
    if slack > -2:
        print("Sisyphus cannot reach the stone by", round(slack))

    def limb(v, S, E, W, up, fore, hand):
        hand = turn([wrap(c - b) for _, b, c in v], W, dur, hand)
        return turn([a for a, _, _ in v], S, dur, turn([wrap(b - a) for a, b, _ in v], E, dur, hand + fore) + up)
    far = limb(farms, S2, E2, W2, g.part([(708, 160), (788, 146), (788, 234), (708, 240)], [(*E2, 36)], [(630, 170), (715, 172), (715, 235), (640, 245)]),
               g.part([(788, 146), (900, 108), (922, 112), (936, 168), (912, 222), (850, 226), (788, 236)], [(*E2, 36)]),
               g.part([(900, 112), (905, 60), (920, -5), (1020, -5), (1020, 110), (1000, 138), (940, 170), (915, 172)]))
    near = limb(arms, S1, E1, W1, g.part([(600, 165), (655, 206), (742, 236), (742, 336), (645, 308), (600, 290)], [(*E1, 42), (606, 228, 60)]),
                g.part([(742, 236), (830, 238), (915, 233), (930, 238), (932, 300), (830, 334), (742, 336)], [(*E1, 42)]),
                g.part([(908, 236), (918, 222), (932, 182), (940, 170), (1000, 130), (1050, 140), (1050, 250), (960, 300), (912, 304)]))
    low = lambda x: f'<g transform="translate(0 {DROP})">{x}</g>'
    return low(turn(bodyturn, hip, dur, far)) + back.draw([f[1] for f in fr], dur) + front.draw([f[0] for f in fr], dur) + low(turn(bodyturn, hip, dur, body)), low(turn(bodyturn, hip, dur, near))


def moments(keys):
    """The moments at which a smooth curve through the keys is sampled."""
    t = [k[0] for k in keys]
    return [a + (b - a) * q / 6 for a, b, x, y in zip(t, t[1:], keys, keys[1:]) for q in range(6 if max(abs(u - v) for u, v in zip(x[1:], y[1:])) > .05 else 1)] + [t[-1]]


def keyed(keys, at, dur, inner, i):
    """inner turned through angle i of every (time, angles...) key, on one smooth curve through all the keys: easing in
    and out of each of them would stop the limb there."""
    fine = moments([(k[0], k[1 + i]) for k in keys])
    curve = PchipInterpolator([k[0] for k in keys], [k[1 + i] for k in keys])
    return turn([float(curve(x)) for x in fine], at, dur, inner, fine)


def thrower(dur, hit, back, rock):
    """The child throws at `hit` minus the flight, and catches the stone again at `back`.

    rock: draws the stone round a point, the same one that flies. Gives the drawing and where the hand is when the stone leaves it and when it comes home."""
    g = Figure("thrower", 1053)
    go = hit - .06
    # time, body, head, upper arm, forearm, other arm. The angles of the arm are measured from where it hangs.
    # Back over the shoulder with the weight on the back foot; the body goes first, then the upper arm, and the forearm
    # whips after it; the arm swings through, a little too far, and hangs. The elbow only ever bends forwards.
    ready = (0, 0, -84, -52, 0)
    let_go, caught = (go, 4, 2, -66, -40, -14), (back, 0, -3, -80, -44, 0)
    keys = [(0, *ready), (go - .125, *ready), (go - .055, -7, -3, -104, -78, 20), (go - .034, -8, -3, -108, -84, 24), (go - .013, 1, 0, -90, -84, 4), let_go,
            (go + .016, 7, 4, -40, -22, -22), (go + .034, 8, 5, -10, -12, -20), (go + .052, 7, 5, 8, -12, -12), (go + .09, 2, 2, 3, -3, -4), (go + .13, 0, 0, -2, -2, 0), (go + .17, 0, 0, 0, -4, 0),
            (back - .1, 0, -2, 0, -4, 0), (back - .06, -1, -4, -30, -40, 5), (back - .025, -1, -4, -78, -46, 4), caught, (back + .022, -4, -4, -92, -62, 12), (back + .07, *ready), (1, *ready)]
    P, N, S, L = (270, 830), (250, 325), (380, 352), (118, 480)
    # The forearm and the hand that grips the stone are the drawn ones. The sleeve is drawn here, as cloth: it stays sewn to
    # the shoulder and under the arm while its mouth goes with the arm, so nothing can come apart at any angle.
    E, W, hang = (474, 284), (532, 70), 146.5
    shown = [(0, 1), (go - .001, 1), (go, 0), (back - .001, 0), (back, 1), (1, 1)]
    stone = (f'<g><animate attributeName="opacity" values="{";".join(str(v) for _, v in shown)}" keyTimes="{";".join(n4(t) for t, _ in shown)}" dur="{dur}s" repeatCount="indefinite"/>{rock(*W)}</g>')
    fingers = [(488, 134), (490, 110), (494, 92), (497, 74), (502, 57), (508, 50), (517, 53), (517, 64), (513, 92), (518, 86), (530, 59), (538, 52), (547, 57), (545, 68), (536, 96),
               (546, 84), (553, 71), (560, 66), (568, 72), (563, 88), (554, 104), (566, 96), (574, 94), (578, 102), (566, 116), (558, 130), (546, 142), (516, 128)]
    palm = [(466, 96), (474, 92), (484, 106), (494, 116), (520, 118), (560, 128), (556, 146), (540, 180), (534, 230), (524, 280), (500, 312), (470, 322), (440, 306), (440, 256), (468, 190), (482, 160), (466, 124)]
    grip = [(0, 1), (go, 1), (go + .06, .8), (back - .07, .8), (back - .03, 1.06), (back, 1), (1, 1)]
    curl = (f'<g transform="translate(520 128)"><g><animateTransform attributeName="transform" type="scale" values="{";".join(f"{1 - (1 - v) * .3:.2f} {v}" for _, v in grip)}" keyTimes="{";".join(n4(t) for t, _ in grip)}" dur="{dur}s" repeatCount="indefinite"/>'
            f'<g transform="translate(-520 -128)">{g.part(fingers)}</g></g></g>')
    fine = moments([(k[0], k[3], k[4]) for k in keys])
    upper, lower = ([float(v) for v in PchipInterpolator([k[0] for k in keys], [k[q] for k in keys])(fine)] for q in (3, 4))

    def elbow(a, out=80):
        q = math.radians(a + 52)
        return S[0] + out * math.cos(q), S[1] + out * math.sin(q)

    def cloth(a):
        """The sleeve at one angle of the arm: its outline, the seam, the shade, a fold and the light along the top."""
        q = math.radians(a + 52)
        d, up = (math.cos(q), math.sin(q)), (math.sin(q), -math.cos(q))
        at = lambda along, high: (S[0] + d[0] * along + up[0] * high, S[1] + d[1] * along + up[1] * high)
        top, low, A, B = (344, 306), (384, 426), at(106, 47), at(98, -47)
        o = lambda *p: " ".join(f"{n(x)} {n(y)}" for x, y in p)
        seam = o((352, 390), (340, 345), top)
        over = lambda k: o((top[0] + 42, top[1] - 12 + k), at(50, 50 - k), at(106 - k * .3, 47 - k))
        under = o(at(60, -48), (low[0] + 10, low[1] - 26), low)
        lip = o(at(116, 20), at(112, -22), B)
        return (f"M{o(top)}C{over(0)}C{lip}C{under}C{seam}Z", f"M{o(top)}C{over(0)}C{lip}C{under}", f"M{o(low)}C{seam}",
                f"M{o(B)}C{under}C{o((low[0] - 6, low[1] - 40), at(44, -30), at(103, -20))}Z", f"M{o(at(104, 24))}L{o(at(44, 22))}L{o(at(100, 4))}Z",
                f"M{o((top[0] + 16, top[1] + 7))}C{over(13)}")

    def sheet(i, style):
        v = [cloth(a)[i] for a in upper]
        return f'<path {style} d="{v[0]}"><animate attributeName="d" values="{";".join(v)}" keyTimes="{";".join(n4(t) for t in fine)}" dur="{dur}s" repeatCount="indefinite"/></path>'
    ink = 'fill="none" stroke="#17112e" stroke-linejoin="round" stroke-linecap="round"'
    sleeve = (sheet(0, 'fill="#30265f"') + sheet(3, 'fill="#1d163f"') + sheet(4, 'fill="#7a35d6"') + sheet(5, 'fill="none" stroke="#2fd9cf" stroke-width="9" stroke-linecap="round"')
              + sheet(2, ink + ' stroke-width="4"') + sheet(1, ink + ' stroke-width="10"'))
    limb = stone + g.part(palm, [(*E, 34)]) + curl
    spots = ";".join("{} {}".format(*map(n, elbow(a))) for a in upper)
    times = ";".join(n4(t) for t in fine)
    arm = (f'<g><animateTransform attributeName="transform" type="translate" values="{spots}" keyTimes="{times}" dur="{dur}s" repeatCount="indefinite"/><g><animateTransform attributeName="transform" type="rotate" '
           f'values="{";".join(n(a + b + hang) for a, b in zip(upper, lower))}" keyTimes="{times}" dur="{dur}s" repeatCount="indefinite"/><g transform="translate({-E[0]} {-E[1]})">{limb}</g></g></g>{sleeve}')
    left = keyed(keys, L, dur, g.part([(84, 480), (138, 520), (76, 610), (84, 668), (45, 694), (-2, 662), (28, 600), (68, 490)], stub=[(90, 465), (145, 470), (134, 526), (84, 500)]), 4)
    head_p = [(20, 50), (352, 50), (350, 292), (312, 305), (296, 322), (268, 332), (205, 342), (150, 325), (20, 325)]
    head = keyed(keys, N, dur, g.part(head_p), 1)
    legs_p = [(138, 822), (152, 820), (250, 845), (310, 835), (392, 811), (412, 806), (460, 1070), (90, 1070), (100, 860)]
    legs = g.part(legs_p, stub=[(160, 770), (228, 780), (226, 850), (152, 830)]) + g.part(None, stub=[(312, 770), (388, 780), (386, 815), (310, 836)])
    body = g.part(g.all, less=[[(366, 280), (424, 250), (470, 250), (620, 250), (620, 400), (396, 424), (384, 404), (366, 380)], [(400, -20), (620, -20), (620, 345), (400, 345)], [(455, -20), (620, -20), (620, 150), (480, 150)], [(80, 482), (140, 522), (90, 620), (90, 700), (-20, 700), (-20, 600), (60, 490)], legs_p,
                                [(20, 50), (352, 50), (352, 290), (300, 296), (205, 312), (150, 330), (20, 330)]])
    out = legs + keyed(keys, P, dur, left + body + head + arm, 0)

    def where(k):
        (x, y), (ex, ey) = about(W, E, k[3] + k[4] + hang), elbow(k[3])
        return about((x + ex - E[0], y + ey - E[1]), P, k[1])
    return out, where(let_go), where(caught), go


def gazer(dur, nod, breath=3.75):
    """The man at the edge. nod: (time, angle of the head) keys; he breathes all the while."""
    g = Figure("gazer", 1166)
    neck = (1610, 215)
    # the neck stays whole on the body, and the head lies over it with a neck of its own
    head_p = [(1650, 60), (1720, -20), (2200, -20), (2200, 480), (1745, 480), (1712, 330), (1640, 300), (1600, 215)]
    head = keyed([(t, a) for t, a in nod], neck, dur, g.part(head_p, [(1650, 205, 66)]), 0)
    body = g.part(g.all, less=[[(1735, -20), (2200, -20), (2200, 480), (1760, 480), (1752, 330), (1720, 250), (1700, 120)]])
    lift = [3 * math.sin(2 * math.pi * k / 16) for k in range(17)]
    return body + slide([(0, v) for v in lift], breath, head)


def ship(sea):
    """The ship under way. sea: seconds of one stroke of the oars."""
    hull, oar, sail = (Figure(x, 1282, rim) for x, rim in (("hull", 1), ("oar", 1), ("sail", 0)))
    fr = 24
    blade = oar.part(oar.all)
    oars = f'<defs><g id="oar">{blade}</g></defs>'
    for i, (x, y) in enumerate([(582, 925), (732, 932), (884, 934), (1036, 934), (1190, 933), (1342, 930), (1495, 925)]):
        a = [-3 + 15 * math.cos(2 * math.pi * (k / fr - i * .025)) + 3 * math.sin(4 * math.pi * (k / fr - i * .025)) for k in range(fr + 1)]
        oars += f'<g transform="translate({x - 1495} {y - 925})">' + turn(a, (1493, 928), sea, '<use href="#oar"/>') + "</g>"
    # the sail fills and slackens; the ropes at its corners go with it
    T, sk, sx = 5.2, [], []
    for k in range(fr + 1):
        t = 2 * math.pi * k / fr
        sk.append(-2.2 * math.cos(t) - .7 * math.cos(2 * t))
        sx.append(1 + .028 * math.sin(t))
    kinds = lambda kind, v: f'<animateTransform attributeName="transform" type="{kind}" values="{v}" dur="{T}s" repeatCount="indefinite"/>'
    cloth = (f'<g transform="translate(1070 180)"><g>{kinds("skewX", ";".join(f"{v:.2f}" for v in sk))}<g>{kinds("scale", ";".join(f"{v:.3f} 1" for v in sx))}'
             f'<g transform="translate(-1070 -180)">{sail.part(sail.all)}</g></g></g></g>')
    ropes = ""
    for (cx, cy), (ex, ey), (mx, my) in (((718, 790), (566, 866), (650, 838)), ((1352, 780), (1160, 870), (1290, 842))):
        d = []
        for s, z in zip(sk, sx):
            x = 1070 + (cx - 1070) * z + math.tan(math.radians(s)) * (cy - 180)
            d.append(f"M{n(x)} {cy}Q{n(mx + (x - cx) * .5)} {my} {ex} {ey}")
        ropes += f'<path d="{d[0]}" fill="none" stroke="#17112e" stroke-width="8"><animate attributeName="d" values="{";".join(d)}" dur="{T}s" repeatCount="indefinite"/></path>'
    stay = '<path d="M1083 72L1455 389L1808 706" fill="none" stroke="#8b74e8" stroke-width="12"/><path d="M1083 72L1455 389L1808 706" fill="none" stroke="#17112e" stroke-width="8"/>'
    return hull.part(hull.all) + ropes + cloth + stay + oars


def hand():
    g, T = Figure("hand", 1236), 4.8
    fingers = [([(262, 55), (390, 55), (420, 440), (436, 492), (400, 535), (304, 535), (284, 470)], (356, 530), 52), ([(452, 484), (470, -5), (608, -5), (590, 470), (582, 502), (520, 510), (458, 502)], (520, 505), 60),
               ([(594, 500), (600, 480), (655, 78), (784, 78), (750, 330), (712, 520), (700, 556), (640, 545)], (655, 540), 52), ([(706, 572), (742, 540), (805, 370), (850, 262), (935, 262), (930, 360), (838, 600), (800, 660), (745, 640)], (770, 620), 44),
               ([(-10, 455), (110, 455), (195, 600), (252, 712), (262, 760), (215, 850), (140, 850), (60, 690), (-10, 520)], (205, 790), 58)]
    parts = "".join(turn([4.5 * a * math.sin(2 * math.pi * (k / 24 - i * .09)) for k in range(25)], at, T, g.part(p, [(*at, r)])) for i, ((p, at, r), a) in enumerate(zip(fingers, (1, .7, 1, 1.4, 1.5))))
    return g.part(g.all, less=[p for p, _, _ in fingers]) + parts
