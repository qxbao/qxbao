"""One sheet of water that runs down the whole README, through every image of it.

First water runs down and takes the colour with it; half a round later another water runs down and brings it back. The
images are separate files, so they share nothing but the time they were loaded and the page they lie on. Where the
water is at any moment was worked out once for the whole page (../art/water.py), and the water was drawn there too; every
image carries its piece of both, and its filter only compares the map with the clock. The filter is kept short on purpose:
every step of it is a picture of its own on the graphics card, and too many of them at once bring the page to a crawl.

When the README changes: ../art/layout.mjs, ../art/water.py, then draw every image again.
"""
import base64
import json
import re
from pathlib import Path

HERE = Path(__file__).parent
PAGE = json.loads((HERE / "page.json").read_text())
TIMES = json.loads((HERE / "water" / "water.json").read_text()) if (HERE / "water" / "water.json").exists() else {}
ROUND, START = 120, 3           # seconds: one water in each half, and when the first drop comes
STAYS, DRAINS = 2, 3.4        # how long the water stands in a place, and how long it takes to run off
AROUND = 10                     # as in water.py
EDGE = .16                       # seconds in which the edge passes: its softness
WIDE = 846
GLASS = ["#2fd9cf", "#3b6df0", "#8a3fe0", "#e03fb4", "#ffb52e", "#ffd76a"]


def _n(x, d=2):
    return f"{x:.{d}f}".rstrip("0").rstrip(".") if d else str(round(x))


def _keys(attr, steps, smooth=False):
    """steps: (second, value)"""
    mode = "" if smooth else ' calcMode="discrete"'
    return (f'<animate attributeName="{attr}"{mode} values="{";".join(v for _, v in steps)}" keyTimes="{";".join(_n(t / ROUND, 5) for t, _ in steps)}" '
            f'dur="{ROUND}s" repeatCount="indefinite"/>')


def sunlit(svg, name):
    """svg for a white page: with the light of the church window lying softly behind the drawing. On a dark page the
    drawings glow by themselves; on a white one they need something to stand in."""
    if name not in PAGE or name.startswith("link"):
        return svg
    vw, vh = map(float, re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg).groups())
    first = round(PAGE[name][1] / 420)                          # the colours change on the way down the page
    pools, shapes = "", ""
    for i, (px, py, r) in enumerate(((.34, .4, .34), (.66, .46, .34), (.5, .67, .33))):
        c = GLASS[(first + 2 * i) % 6]
        pools += (f'<radialGradient id="sun{i}"><stop stop-color="{c}" stop-opacity=".24"/><stop offset=".45" stop-color="{c}" stop-opacity=".14"/>'
                  f'<stop offset=".75" stop-color="{c}" stop-opacity=".04"/><stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient>')
        shapes += f'<ellipse cx="{_n(px * vw)}" cy="{_n(py * vh)}" rx="{_n(r * vw)}" ry="{_n(r * vh)}" fill="url(#sun{i})"/>'
    return re.sub(r"</defs>", lambda m: pools + '</defs><g id="sun">' + shapes + "</g>", svg, count=1)


def flow(svg, name, light=False):
    """svg with the water running over it, if the README shows it. light: for a white page."""
    if name not in PAGE or name not in TIMES:
        return svg
    x, y, wide = PAGE[name]
    head, inner = re.match(r"\s*(<svg[^>]*>)(.*)</svg>\s*$", svg, re.S).groups()
    vw, vh = map(float, re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', head).groups())
    k = vw / wide                                               # one pixel of the page, in this drawing
    title = re.search(r"<title>.*?</title>", inner, re.S)
    inner = inner.replace(title[0], "", 1)
    defs = re.match(r"\s*<defs>(.*?)</defs>", inner, re.S)
    if defs:
        inner = inner[defs.end():]
    # for each water: when it comes and has gone
    waves = [(START + half * ROUND / 2, *TIMES[name][2 * half:2 * half + 2]) for half in (0, 1)]
    on = [(max(o + a - .1, .01), o + b + STAYS + DRAINS + .1) for o, a, b in waves]
    if on[0][1] > on[1][0] or on[1][1] > ROUND:
        raise SystemExit(f"{name}: the water is not gone when the next one comes; make ROUND longer")

    m = AROUND * k
    box = f'x="{_n(-m)}" y="{_n(-m)}" width="{_n(vw + 2 * m)}" height="{_n(vh + 2 * m)}"'
    link = name.startswith("link")
    grey = " ".join([".2126 .7152 .0722 0 0"] * 3) + " 0 0 0 1 0"
    region = f'{box} filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB"'

    def picture(part, out):
        data = base64.b64encode((HERE / "water" / f"{name}-{part}.webp").read_bytes()).decode()
        return f'<feImage href="data:image/webp;base64,{data}" {box} preserveAspectRatio="none" result="{out}"/>'

    def water(half):
        (o, a, b), (s, e) = waves[half], on[half]

        def clock(t):
            """Red: the water has come. Green: it has run off again. Blue: its edge has gone by, or there is little of it."""
            row = lambda late, soft, blue=0, more=0: f"{_n((a - b) / soft)} 0 {blue} 0 {_n((t - o - a - late) / soft + more, 3)}"
            return f"{row(0, EDGE)} {row(STAYS, DRAINS)} {row(.03, .3, -1, 1)} 0 0 0 0 1"
        steps = [(0, clock(s)), (s, clock(s)), (e, clock(e)), (ROUND, clock(e))]
        come, dry = ("in", "out") if not half else ("out", "in")
        return (
            f'<filter id="fl-water{half + 1}" {region}>{picture(half + 1, "map")}'
            f'<feColorMatrix in="map" type="matrix" values="{steps[0][1]}" result="now">{_keys("values", steps, True)}</feColorMatrix>'
            # what is seen through the water is bent; where there is none the lean is brought to nothing
            f'<feColorMatrix in="now" type="matrix" values="1 -1 0 0 0 1 -1 0 0 0 1 -1 0 0 0 0 0 0 0 1" result="wet"/>{picture("lean", "lean")}'
            '<feComposite in="lean" in2="wet" operator="arithmetic" k1="1" k3="-.5" k4=".5" result="bend"/>'
            f'<feDisplacementMap in="SourceGraphic" in2="bend" scale="{_n((6 if link else 26) * k)}" xChannelSelector="R" yChannelSelector="G" result="seen"/>'
            # and turns grey where the water has come, or back into colour
            '<feColorMatrix in="now" type="matrix" values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 1 0 0 0 0" result="come"/>'
            f'<feColorMatrix in="seen" type="matrix" values="{grey}"/><feComposite in2="come" operator="{come}" result="grey"/>'
            f'<feComposite in="seen" in2="come" operator="{dry}"/><feComposite in2="grey" operator="arithmetic" k2="1" k3="1" result="page"/>'
            # the water, and its edge: dark in front, bright behind
            f'<feColorMatrix in="now" type="matrix" values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 1 -1 0 0 0" result="here"/>{picture(f"{half + 1}-" + ("light" if light else "dark"), "skin")}'
            '<feComposite in="skin" in2="here" operator="in" result="water"/>'
            f'<feColorMatrix in="now" type="matrix" values="{"0 0 1.6 0 .05 0 0 1.4 0 .24 0 0 1 0 .45 .75 0 -.75 0 0" if light else "0 0 1.7 0 .02 0 0 1.7 0 .02 0 0 1.6 0 .08 .7 0 -.7 0 0"}" result="edge"/>'
            + (f'<feMorphology in="SourceAlpha" operator="dilate" radius="{_n(1.5 * k)}"/><feGaussianBlur stdDeviation="{_n(1.2 * k)}" result="near"/>' if link else "")
            + '<feMerge><feMergeNode in="page"/><feMergeNode in="water"/><feMergeNode in="edge"/></feMerge>'
            # over a word or a logo it only wets what is drawn: a whole sheet would show the box of so small an image
            + ('<feComposite in2="near" operator="in"/>' if link else "") + "</filter>")

    # the pools of light go out while the first water passes, as they would be nothing but smudges in grey
    (gone, back), (first, last) = [(o + a, o + b + STAYS) for o, a, b in waves]
    inner = inner.replace('<g id="sun">', '<g id="sun">' + _keys("opacity", [(0, "1"), (gone, "1"), (back, "0"), (first, "0"), (last, "1"), (ROUND, "1")], True), 1)
    more = f'<filter id="fl-bw" {region}><feColorMatrix type="matrix" values="{grey}"/></filter>' + water(0) + water(1)
    # the drawing is there once; only what it is seen through changes, and a still sheet is seen through nothing
    look = _keys("filter", [(0, "none"), (on[0][0], "url(#fl-water1)"), (on[0][1], "url(#fl-bw)"), (on[1][0], "url(#fl-water2)"), (on[1][1], "none")])
    return f'{head}{title[0]}<defs>{defs[1] if defs else ""}{more}</defs><g>{look}<path d="M0 0H{_n(vw)}V{_n(vh)}H0Z" fill="none"/>{inner}</g></svg>\n'
