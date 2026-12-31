"""One sheet of water that runs down the whole README, through every image of it.

First water runs down and takes the colour with it; half a round later another water runs down and brings it back. The
images are separate files, so they share nothing but the time they were loaded and the page they lie on. Where the
water is at any moment was worked out once for the whole page (../art/water.py); every image carries the piece of that
map that lies under it, and compares it with the clock. From the depth of the water its filter makes the light on the
surface, the shadow at the edge, and the bend in what is seen through it.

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

    def reached(out, late, soft):
        """Opaque where the water came more than `late` seconds ago: a matrix that moves with the clock."""
        steps = []
        for half, ((o, a, b), (s, e)) in enumerate(zip(waves, on)):
            g = (b - a) / soft
            row = lambda t: f"0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 {_n(-g) if not half else 0} {_n(-g) if half else 0} 0 0 {_n((t - o - a - late) / soft, 3)}"
            steps += ([(0, row(s))] if not half else []) + [(s, row(s)), (e, row(e))]
        steps.append((ROUND, steps[-1][1]))
        return f'<feColorMatrix in="map" type="matrix" values="{steps[0][1]}" result="{out}">{_keys("values", steps, True)}</feColorMatrix>'

    turn = on[1][0] - .05
    swap = lambda one, two, attr="values": _keys(attr, [(0, one), (turn, two)])
    data = base64.b64encode((HERE / "water" / f"{name}.webp").read_bytes()).decode()
    m = AROUND * k
    leans = base64.b64encode((HERE / "water" / f"{name}-light.webp").read_bytes()).decode()
    box = f'x="{_n(-m)}" y="{_n(-m)}" width="{_n(vw + 2 * m)}" height="{_n(vh + 2 * m)}"'
    hues = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{_n(x - AROUND)} 0 {_n(wide + 2 * AROUND)} 100" preserveAspectRatio="none" width="100" height="100"><linearGradient id="g" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{WIDE}" y2="60">'
            + "".join(f'<stop offset="{i / 6:.3f}" stop-color="{g}"/>' for i, g in enumerate(GLASS + GLASS[:1])) + f'</linearGradient><path d="M-9 0H{WIDE + 9}V100H-9Z" fill="url(#g)"/></svg>')
    hues = base64.b64encode(hues.encode()).decode()
    row = " .2126 .7152 .0722 0 0"
    grey, full = f"{row * 3} 0 0 0 1 0".strip(), "1 0 0 0 0 0 1 0 0 0 0 0 1 0 0 0 0 0 1 0"
    # water on white is seen by its blue and not by its dark
    clear = "0 0 0 0 .5 0 0 0 0 .76 0 0 0 0 .92 0 0 0 .5 0" if light else "0 0 0 0 .72 0 0 0 0 .84 0 0 0 0 .93 0 0 0 .2 0"
    shade = "0 0 0 0 .12 0 0 0 0 .3 0 0 0 0 .5 0 0 0 .26 0" if light else "0 0 0 0 .03 0 0 0 0 .02 0 0 0 0 .08 0 0 0 .55 0"
    side = "0 0 0 0 .06 0 0 0 0 .26 0 0 0 0 .5 -1.3 0 0 0 .62" if light else "0 0 0 0 .04 0 0 0 0 .03 0 0 0 0 .12 -1.5 0 0 0 .7"
    # the pools of light go out while the first water passes, as they would be nothing but smudges in grey
    (gone, back), (first, last) = [(o + a, o + b + STAYS) for o, a, b in waves]
    inner = inner.replace('<g id="sun">', '<g id="sun">' + _keys("opacity", [(0, "1"), (gone, "1"), (back, "0"), (first, "0"), (last, "1"), (ROUND, "1")], True), 1)
    # over a word or a logo it only wets what is drawn: a whole sheet would show the box of so small an image
    wet = "" if not name.startswith("link") else '<feComposite in2="near" operator="in"/>'
    near = "" if not wet else (f'<feMorphology in="SourceAlpha" operator="dilate" radius="{_n(1.5 * k)}"/><feGaussianBlur stdDeviation="{_n(1.2 * k)}" result="near"/>')
    more = (
        f'<filter id="fl-bw" {box} filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB"><feColorMatrix type="matrix" values="{grey}"/></filter>'
        f'<filter id="fl-water" {box} filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB">'
        f'<feImage href="data:image/webp;base64,{data}" {box} preserveAspectRatio="none" result="map"/>'
        + reached("in", 0, EDGE) + reached("passed", .1, .5) + reached("out", STAYS, DRAINS)
        # how deep it stands: where it has come and not yet run off, more of it in the streams than between them
        + '<feColorMatrix in="map" type="matrix" values="0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 1 0 0" result="streams"/>'
        '<feComposite in="in" in2="out" operator="out" result="here"/><feComposite in="here" in2="streams" operator="in" result="base"/>'
        # and a ridge where it is just arriving
        '<feComposite in="in" in2="passed" operator="out"/><feComposite in2="streams" operator="in" result="ridge"/><feComposite in="base" in2="ridge" operator="arithmetic" k2="1" k3=".6"/>'
        f'<feGaussianBlur stdDeviation="{_n(2 * k)}" result="deep"/>'
        # what has been reached turns grey, or back into colour; where the water stands it is seen through it, bent
        f'<feColorMatrix in="SourceGraphic" type="matrix" values="{full}">{swap(full, grey)}</feColorMatrix><feComposite in2="in" operator="out" result="dry"/>'
        f'<feColorMatrix in="SourceGraphic" type="matrix" values="{grey}">{swap(grey, full)}</feColorMatrix><feComposite in2="in" operator="in" result="wet"/>'
        f'<feImage href="data:image/webp;base64,{leans}" {box} preserveAspectRatio="none" result="light"/>'
        f'<feDisplacementMap in="SourceGraphic" in2="light" scale="{_n((26 if not wet else 6) * k)}" xChannelSelector="R" yChannelSelector="G"/><feColorMatrix type="matrix" values="{grey}">{swap(grey, full)}</feColorMatrix><feComposite in2="here" operator="in" result="bent"/>'
        '<feComposite in="wet" in2="here" operator="out"/><feComposite in2="bent" operator="arithmetic" k2="1" k3="1"/><feComposite in2="dry" operator="arithmetic" k2="1" k3="1" result="seen"/>'
        # its shadow on the page, its own body, the side turned from the light, and the light on it
        f'<feOffset in="deep" dx="{_n(1.5 * k)}" dy="{_n(3 * k)}"/><feColorMatrix type="matrix" values="{shade}" result="shadow"/>'
        f'<feImage href="data:image/svg+xml;base64,{hues}" {box} preserveAspectRatio="none"/>'
        f'<feColorMatrix type="matrix" values="{clear}">{swap(clear, "1 0 0 0 0 0 1 0 0 0 0 0 1 0 0 0 0 0 .62 0")}</feColorMatrix><feComposite in2="deep" operator="in" result="body"/>'
        # the edge that is just moving is lit here
        f'<feDiffuseLighting in="deep" surfaceScale="{_n(9 * k)}" diffuseConstant=".7071" lighting-color="#fff" result="slope"><feDistantLight azimuth="235" elevation="45"/></feDiffuseLighting>'
        f'<feColorMatrix type="matrix" values="{side}"/><feComposite in2="deep" operator="in" result="dark"/>'
        '<feColorMatrix in="light" type="matrix" values="0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 1 0 0"/><feComposite in2="here" operator="in" result="shine"/>'
        + near + '<feMerge><feMergeNode in="shadow"/><feMergeNode in="seen"/><feMergeNode in="body"/><feMergeNode in="dark"/><feMergeNode in="shine"/></feMerge>' + wet + "</filter>")
    # the drawing is there once; only what it is seen through changes, and a still sheet is seen through nothing
    look = _keys("filter", [(0, "none"), (on[0][0], "url(#fl-water)"), (on[0][1], "url(#fl-bw)"), (on[1][0], "url(#fl-water)"), (on[1][1], "none")])
    return f'{head}{title[0]}<defs>{defs[1] if defs else ""}{more}</defs><g>{look}<path d="M0 0H{_n(vw)}V{_n(vh)}H0Z" fill="none"/>{inner}</g></svg>\n'
