"""Render the images that do not depend on GitHub data: images/stack.svg, and the links and logos under the header.

Run by hand after the site changes: python static.py ../../images
"""
import math
import sys
from pathlib import Path

from flow import flow
from common import FONTS, GLASS, INK, LIT, TEXT, esc, glass, page, still, write

OUT = Path(sys.argv[1])

# ---------- the stack: USED in js/demos.js of the site ----------
ID, ERP, BRAND, FLOW, ADS = "IDaaS platform", "ERP on Odoo", "Brand protection", "AI workflow platform", "AI marketing platform"
USED = {
    "Go": ["bgraph", "bint", "C’est la vie", "qxprob", "qxbao.dev", ID, BRAND],
    "TypeScript": ["C’est la vie", "InstaSnap", "qldt-hanu-mcp", "VirtualX", "qxbao.dev"],
    "Python": ["MMA AI", BRAND],
    "Rust": ["babayaga", FLOW, ADS],
    "React": ["C’est la vie", "VirtualX", "GA-Webapp", "qxbao.dev", FLOW, ADS],
    "Next.js": ["qxbao.dev", "VirtualX", BRAND],
    "Angular": [ID],
    "Vue": ["InstaSnap"],
    "FastAPI": [BRAND],
    "Odoo": [ERP],
    "Flutter": [ERP],
    "PostgreSQL": ["C’est la vie", "qxbao.dev", ID, ERP, FLOW],
    "MySQL": ["VirtualX"],
    "SQLite": ["bint"],
    "Redis": ["qxbao.dev"],
    "Kafka": [ID],
    "Docker": ["C’est la vie", "qxbao.dev", ID],
    "GitHub Actions": ["bgraph", "bint", "C’est la vie", "qxbao.dev"],
    "Playwright": [ID],
    "MCP": ["bgraph", "bint", "qldt-hanu-mcp"],
    "LangChain": [BRAND],
    "OAuth 2.0": [ID, "qxbao.dev"],
}
W, ROW, CX, R = 1200, 84, 600, 118
LEFT, RIGHT = list(USED.items())[::2], list(USED.items())[1::2]
H = ROW * max(len(LEFT), len(RIGHT)) + 40
PERIOD, BAND, SPIN, RUNGS = 336, 62, 14, 12          # a full turn of the strand, its width, seconds for a turn, rungs in a turn


def at(y, off):
    """x and depth of a strand. Moving the drawing up by one PERIOD looks just like one full turn."""
    a = 2 * math.pi * y / PERIOD + off
    return CX + R * math.cos(a), math.sin(a)


def ribbon(y0, y1, off, k0=-.5, k1=.5, steps=14):
    """A piece of the strand between two heights; k0 and k1 choose a stripe of its width."""
    ys = [y0 + (y1 - y0) * k / steps for k in range(steps + 1)]
    up = [f"{at(y, off)[0]:.1f} {y + BAND * k0:.1f}" for y in ys]
    down = [f"{at(y, off)[0]:.1f} {y + BAND * k1:.1f}" for y in reversed(ys)]
    return "M" + "L".join(up + down) + "Z"


def outlined(shape, fill):
    return f'<path d="{shape}" fill="{fill}" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>'


# front of each strand from edge to edge, then its back
STRANDS = [(0, ["#2fd9cf", "#24a9d8", "#3b6df0"], "#22306e", "#b9fff6"), (math.pi, ["#ffb52e", "#ff6fa8", "#c93fd6"], "#5a1f63", "#fff0b8")]
behind, rungs, before = [], [], []
half = PERIOD / 2
for off, cols, dark, shine in STRANDS:
    for n in range(-2, math.ceil(H / half) + 5):
        y0 = n * half - off / (2 * math.pi) * PERIOD
        y1 = y0 + half
        if at((y0 + y1) / 2, off)[1] < 0:
            behind.append(outlined(ribbon(y0, y1, off), dark) + f'<path d="{ribbon(y0 + half * .2, y1 - half * .3, off, -.5, -.3)}" fill="#fff" fill-opacity=".13"/>')
            continue
        # three facets, a lit stripe that breaks off and a shaded lower edge, as in the figures
        a, b = y0 + half * .36, y0 + half * .7
        before.append(outlined(ribbon(y0, y1, off), cols[1]) + f'<path d="{ribbon(y0, a, off)}" fill="{cols[0]}"/><path d="{ribbon(b, y1, off)}" fill="{cols[2]}"/>'
                      f'<path d="{ribbon(y0 + half * .1, y1 - half * .1, off, .24, .5)}" fill="{INK}" fill-opacity=".3"/>'
                      f'<path d="{ribbon(y0 + half * .16, y0 + half * .52, off, -.38, -.2)}" fill="{shine}"/><path d="{ribbon(y0 + half * .57, y0 + half * .66, off, -.38, -.2)}" fill="{shine}"/>'
                      f'<path d="{ribbon(y0, y1, off)}" fill="none" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>')
gap = PERIOD / RUNGS
for n in range(-6, int((H + PERIOD) / gap) + 6):
    y = (n + .5) * gap
    x0, x1 = at(y, 0)[0], at(y, math.pi)[0]
    if abs(x1 - x0) < 70:
        continue                                      # edge on, the strands hide it
    s, c0, c1 = (1 if x1 > x0 else -1), glass(n % RUNGS / RUNGS), glass(n % RUNGS / RUNGS + .42)
    rungs.append(outlined(f"M{x0:.1f} {y - 7:.1f}H{CX - 5 * s}L{CX + 5 * s} {y + 7:.1f}H{x0:.1f}Z", c0) + outlined(f"M{x1:.1f} {y - 7:.1f}H{CX - 5 * s}L{CX + 5 * s} {y + 7:.1f}H{x1:.1f}Z", c1)
                 + f'<path d="M{min(x0, x1) + 26:.1f} {y - 3:.1f}H{max(x0, x1) - 26:.1f}" stroke="#fff" stroke-opacity=".4" stroke-width="2.5"/>')
helix = (f'<g mask="url(#ends)"><g><animateTransform attributeName="transform" type="translate" values="0 0;0 {-PERIOD}" dur="{SPIN}s" repeatCount="indefinite"/>'
         f'{"".join(behind)}{"".join(rungs)}{"".join(before)}</g></g>')


def lines(uses, room=46):
    out = [""]
    for i, u in enumerate(uses):
        u += "," if i < len(uses) - 1 else ""
        if len(out[-1]) + len(u) > room:
            out.append("")
        out[-1] = f"{out[-1]} {u}".strip()
    return out


# the words stand still on both sides; a spark goes from the strand to each of them in turn
words, LOOP = [], 11
for side, column in ((-1, LEFT), (1, RIGHT)):
    for i, (name, uses) in enumerate(column):
        y, x, c = 20 + i * ROW + (0 if side < 0 else ROW * .25), CX + side * 212, glass((i * 2 + (side > 0)) / len(USED))
        anchor = ' text-anchor="end"' if side < 0 else ""
        x0, x1 = CX + side * (R + 22), CX + side * 194
        words.append(f'<text x="{x}" y="{y + 30:.0f}" class="h" font-size="31"{anchor}>{esc(name)}</text>'
                     + "".join(f'<text x="{x}" y="{y + 53 + k * 21:.0f}" class="s" font-size="19.5"{anchor}>{esc(t)}</text>' for k, t in enumerate(lines(uses)))
                     + f'<path d="M{x0} {y + 20:.0f}H{x1}" stroke="{c}" stroke-width="4" stroke-linecap="round" stroke-opacity=".45"/>'
                     f'<circle r="7.5" cx="{x1}" cy="{y + 20:.0f}" fill="{c}" stroke="{INK}" stroke-width="3"><animate attributeName="r" values="7.5;7.5;12;7.5;7.5" keyTimes="0;.06;.09;.16;1" dur="{LOOP}s" begin="{(i * 2 + (side > 0)) * LOOP / len(USED) - LOOP:.2f}s" repeatCount="indefinite"/></circle>')
defs = (f'<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000"/><stop offset=".09" stop-color="#fff"/><stop offset=".91" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>'
        f'<mask id="ends" maskUnits="userSpaceOnUse" x="{CX - 200}" y="0" width="400" height="{H}"><rect x="{CX - 200}" width="400" height="{H}" fill="url(#fade)"/></mask>')
write(OUT / "stack.svg", page(W, H, "What I use, and where: " + ", ".join(USED), helix + "".join(words), defs=defs))

def put(path, svg):
    """A link; the ones that are the same on both themes get a file of their own for the water on white."""
    name = path.stem.removesuffix("-dark").removesuffix("-light")
    if path.stem == name:
        path.with_name(name + "-light.svg").write_text(flow(svg, name, True), encoding="utf-8", newline="\n")
    path.with_name(path.stem + "-still.svg").write_text(still(svg), encoding="utf-8", newline="\n")
    path.write_text(flow(svg, name, path.stem.endswith("-light")), encoding="utf-8", newline="\n")


# ---------- links: words on a thread of light, as on the site ----------
LINKS = [("site", "Break the window", True, 25), ("dev", "qxbao.dev", False, 21)]
FACE = {main: next(l for l in FONTS.splitlines() if f"font-family:{'Head' if main else 'Text'};" in l) for main in (True, False)}
for slug, label, main, size in LINKS:
    w = round(len(label) * size * (.56 if main else .5)) + 26
    for mode, ink in (("dark", LIT if main else TEXT), ("light", "#8a4b00" if main else "#2a1a2e")):
        # a spark runs along the thread now and then
        thread = f'<path d="M8 41H{w - 8}" stroke="url(#t)" stroke-width="1.6"/>' if main else f'<path d="M8 38H{w - 8}" stroke="{ink}" stroke-opacity=".5"/>'
        y = 41 if main else 38
        spark = (f'<path d="M8 {y}H{w - 8}" stroke="{ink}" stroke-width="2.4" stroke-linecap="round" pathLength="100" stroke-dasharray="14 200" stroke-dashoffset="16">'
                 f'<animate attributeName="stroke-dashoffset" values="16;-102;-102" keyTimes="0;.35;1" dur="5s" begin="{LINKS.index((slug, label, main, size)) * .35:.2f}s" repeatCount="indefinite"/></path>')
        put(OUT / f"link-{slug}-{mode}.svg",
              f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 48" width="{w}" height="48"><title>{label}</title><defs><style>{FACE[main]}</style>'
              f'<linearGradient id="t" gradientUnits="userSpaceOnUse" x1="8" y1="0" x2="{w - 8}" y2="0"><stop stop-color="{ink}"/><stop offset="1" stop-color="{ink}" stop-opacity="0"/></linearGradient></defs>'
              f'<text x="{w / 2}" y="30" text-anchor="middle" font-family="{"Head" if main else "Text"},Georgia,serif" font-size="{size}" fill="{ink}">{label}</text>{thread}{spark}</svg>\n')

# ---------- logos: cut from coloured glass like the window of the header; one file does for both themes ----------
IVORY, RIM = "#f6efe6", "#8b74e8"


def moving(attr, values, times, dur, spline=True):
    ease = f' calcMode="spline" keySplines="{";".join([".4 0 .4 1"] * (len(values) - 1))}"' if spline else ""
    return f'<animate attributeName="{attr}" values="{";".join(map(str, values))}" keyTimes="{";".join(map(str, times))}"{ease} dur="{dur}s" repeatCount="indefinite"/>'


def logo(slug, title, outline, facets, art, begin):
    """outline: the silhouette; facets: (points, colour) of the glass inside it; art: what is drawn on top."""
    glassy = "".join(f'<polygon points="{p}" fill="{c}"/>' for p, c in facets)
    gleam = (f'<g transform="skewX(-22)"><rect x="-30" y="-4" width="11" height="80" fill="#fff" fill-opacity=".5">'
             f'<animate attributeName="x" values="-30;110;110" keyTimes="0;.16;1" dur="6s" begin="{begin}s" repeatCount="indefinite"/></rect></g>')
    put(OUT / f"link-{slug}.svg",
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 72 72" width="72" height="72" role="img"><title>{title}</title><defs><clipPath id="o"><path d="{outline}"/></clipPath></defs>'
        f'<path d="{outline}" fill="{INK}" stroke="{RIM}" stroke-width="9" stroke-linejoin="round"/><path d="{outline}" fill="{INK}" stroke="{INK}" stroke-width="7" stroke-linejoin="round"/>'
        f'<g clip-path="url(#o)">{glassy}{gleam}</g>{art}</svg>\n')


# Instagram: the shutter closes for a moment
logo("instagram", "Instagram", "M21 7H51Q65 7 65 21V51Q65 65 51 65H21Q7 65 7 51V21Q7 7 21 7Z",
     [("0,0 72,0 72,72 0,72", "#e84fc0"), ("0,72 0,34 24,48 34,72", "#ffb52e"), ("0,34 24,48 20,22 0,14", "#ff7f5c"), ("34,72 24,48 48,50 60,72", "#ff5f8f"), ("0,0 40,0 20,22 0,14", "#c93fd6"),
      ("40,0 72,0 72,24 50,22", "#5b4df0"), ("20,22 40,0 50,22", "#8a3fe0"), ("72,24 50,22 48,50 72,46", "#a33fe0")],
     f'<rect x="17" y="17" width="38" height="38" rx="11" fill="none" stroke="{INK}" stroke-width="10"/><circle cx="36" cy="36" r="9.5" fill="{INK}" stroke="{INK}" stroke-width="10"/>'
     f'<rect x="17" y="17" width="38" height="38" rx="11" fill="none" stroke="{IVORY}" stroke-width="4.6"/>'
     f'<circle cx="36" cy="36" r="9.5" fill="none" stroke="{IVORY}" stroke-width="4.6">{moving("r", [9.5, 9.5, 3, 9.5, 9.5], [0, .5, .53, .57, 1], 5)}</circle>'
     f'<circle cx="47.5" cy="24.5" r="3" fill="#ffd76a">{moving("r", [3, 3, 5.5, 3, 3], [0, .5, .53, .6, 1], 5)}</circle>', 1.2)

# Facebook
logo("facebook", "Facebook", "M36 6L52 10L63 21L66 36L63 51L52 62L36 66L20 62L9 51L6 36L9 21L20 10Z",
     [("0,0 72,0 72,72 0,72", "#3b6df0"), ("0,0 36,0 26,24 0,30", "#5fb4ff"), ("0,30 26,24 18,50 0,60", "#3f86f5"), ("36,0 72,0 72,26 52,22", "#4d7dff"), ("72,26 52,22 54,50 72,60", "#3a4fd8"),
      ("54,50 72,60 60,72 30,72", "#5b35c8"), ("0,60 18,50 30,72 0,72", "#2f4fc4")],
     f'<path transform="translate(8.2 11.5) scale(2.55)" d="M15.12 12.75L15.65 9.28H12.32V7.03C12.32 6.08 12.79 5.16 14.28 5.16H15.79V2.2S14.42 1.97 13.11 1.97C10.37 1.97 8.58 3.63 8.58 6.63V9.28H5.53V12.75H8.58V21.3H12.32V12.75Z" fill="{IVORY}" stroke="{INK}" stroke-width="2.6" stroke-linejoin="round" paint-order="stroke"/>', 2.4)

# Email: the flap opens, a letter looks out, and it is sealed again
T, K = 7, [0, .42, .48, .54, .8, .86, .92, 1]
env = "M7 24H65V62H7Z"
flap = lambda tip: f"7,24 65,24 36,{tip}"
put(OUT / "link-email.svg",
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 72 72" width="72" height="72" role="img"><title>Email</title><g transform="translate(0 -4)" stroke="{INK}" stroke-width="5" stroke-linejoin="round">'
    f'<path d="{env}" fill="{INK}" stroke="{RIM}" stroke-width="9"/>'
    f'<polygon points="{flap(24)}" fill="#8a3fe0">{moving("points", [flap(24), flap(24), flap(24), flap(9), flap(9), flap(24), flap(24), flap(24)], K, T)}</polygon><path d="{env}" fill="#43307f"/>'
    f'<g>{moving("opacity", [0, 0, 1, 1, 1, 1, 0, 0], K, T)}<g><animateTransform attributeName="transform" type="translate" values="0 13;0 13;0 13;0 0;0 0;0 13;0 13;0 13" keyTimes="{";".join(map(str, K))}" dur="{T}s" repeatCount="indefinite"/>'
    f'<path d="M15 15H57V48H15Z" fill="{IVORY}" stroke-width="4"/><path d="M22 23H50M22 30H43" stroke="{GLASS[3]}" stroke-width="3" stroke-linecap="round"/></g></g>'
    f'<path d="M7 24L36 47L65 24V62H7Z" fill="{IVORY}"/><path d="M9.5 59.5L29 42L36 47.5L43 42L62.5 59.5Z" fill="#d9c9ee" stroke="none"/><path d="M62.5 29L43 42L62.5 59.5Z" fill="#2fd9cf" stroke="none"/><path d="M9.5 29L29 42L9.5 59.5Z" fill="#fff" stroke="none"/>'
    f'<path d="M7 62L29 42M65 62L43 42" fill="none" stroke-width="3"/>'
    f'<polygon points="{flap(48)}" fill="#e9dcf5">{moving("opacity", [1, 1, 0, 0, 0, 0, 1, 1], [0, .478, .48, .54, .8, .86, .862, 1], T, False)}{moving("points", [flap(48), flap(48), flap(24), flap(24), flap(24), flap(24), flap(48), flap(48)], K, T)}</polygon>'
    f'<g>{moving("opacity", [1, 1, 0, 0, 0, 0, 1, 1], K, T)}<path d="M36 34L44 38L46 46L40 53L31 53L26 46L28 38Z" fill="#e84fc0" stroke-width="4"/><path d="M36 38L41 41L36 44L31 41Z" fill="#ffd76a" stroke="none"/></g></g></svg>\n')
