"""Render images/city.svg: the last year of contributions as an isometric night city.

Usage: python city.py <username> <output.svg>
"""
import datetime as dt
import math
import random
import sys
from pathlib import Path

from common import FONTS, enter, esc, gql, mix, ramp

USER, OUT = sys.argv[1], sys.argv[2]

cal = gql("""query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
  totalContributions weeks{contributionDays{date weekday contributionCount}}}}}}""",
          login=USER)["user"]["contributionsCollection"]["contributionCalendar"]
weeks = cal["weeks"]
cells = [(w, d["weekday"], d["contributionCount"], d["date"]) for w, wk in enumerate(weeks) for d in wk["contributionDays"]]
NW = len(weeks)
mx = max([c[2] for c in cells] + [1])

# ---------- geometry ----------
W, H = 1200, 540
U = (17.0, -3.0)   # one week to the right, slightly up
V = (12.5, 7.4)    # one weekday toward the viewer
MAXH = 150
OX = (W - (NW * U[0] + 7 * V[0])) / 2
# centre vertically: the city spans from the top of the farthest tall block to the month labels
top, bottom = NW * U[1] - MAXH, 8 * V[1] + 18
OY = 92 + (H - 92 - 28 - (bottom - top)) / 2 - top

def pt(w, d):
    return OX + w * U[0] + d * V[0], OY + w * U[1] + d * V[1]

def poly(points):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in points)

def height(n):
    return 3 if n == 0 else 8 + math.sqrt(n / mx) * MAXH

parts = []
# draw far to near: later weeks are farther (up), higher weekdays are nearer
for w, d, n, date in sorted(cells, key=lambda c: (-c[0], c[1])):
    h = height(n)
    p0, p1, p2, p3 = pt(w, d), pt(w + 1, d), pt(w + 1, d + 1), pt(w, d + 1)
    g = 1.2  # gap so buildings read as separate blocks
    p0, p1, p2, p3 = [(x + (cx - x) * g / 10, y + (cy - y) * g / 10)
                      for (x, y), (cx, cy) in zip((p0, p1, p2, p3), (p2, p3, p0, p1))]
    up = lambda p: (p[0], p[1] - h)
    if n == 0:
        top, left, front = "#1b2233", "#141a28", "#10151f"
    else:
        base = ramp(w / max(NW - 1, 1))
        lit = .5 + .5 * math.sqrt(n / mx)
        top = mix("#1b2233", mix(base, "#ffffff", .18), lit)
        left = mix("#0e1220", base, lit * .62)
        front = mix("#0e1220", base, lit * .42)
    faces = (f'<polygon points="{poly([p0, p3, up(p3), up(p0)])}" fill="{left}"/>'
             f'<polygon points="{poly([p3, p2, up(p2), up(p3)])}" fill="{front}"/>'
             f'<polygon points="{poly([up(p0), up(p1), up(p2), up(p3)])}" fill="{top}"/>')
    # rise from the ground: scale y about the building's lowest point, staggered as a wave through the year
    bx, by = p2 if p2[1] > p3[1] else p3
    begin = .3 + w * .035 + d * .02
    T = begin + .7
    k = begin / T
    # then breathe up and down like an equaliser; the phase runs along the year so it reads as a travelling wave
    bob = "" if n == 0 else (
        f'<animateTransform attributeName="transform" type="scale" values="1 1;1 1.12;1 .93;1 1" keyTimes="0;.35;.7;1" '
        f'dur="2.8s" begin="{3.2 + w * .07 + d * .04:.2f}s" repeatCount="indefinite" calcMode="spline" '
        f'keySplines=".45 0 .55 1;.45 0 .55 1;.45 0 .55 1"/>')
    parts.append(f'<g transform="translate({bx:.1f} {by:.1f})"><g>'
                 f'<animateTransform attributeName="transform" type="scale" values="1 0;1 0;1 1.06;1 1" '
                 f'keyTimes="0;{k:.3f};{(begin + .5) / T:.3f};1" dur="{T:.2f}s" fill="freeze"/>'
                 f'<g>{bob}<g transform="translate({-bx:.1f} {-by:.1f})">{faces}</g></g></g></g>')

# month labels along the near edge, laid on the ground
# text x-axis runs along the weeks (U), text "down" runs toward the viewer (V): the label lies flat on the ground
nu, nv = math.hypot(*U), math.hypot(*V)
ground = f"{U[0] / nu:.4f} {U[1] / nu:.4f} {V[0] / nv:.4f} {V[1] / nv:.4f}"
seen, labels = set(), []
for w, d, n, date in cells:
    day = dt.date.fromisoformat(date)
    if day.day <= 7 and (day.year, day.month) not in seen and d == 0:
        seen.add((day.year, day.month))
        x, y = pt(w + .1, 8.85)
        labels.append(f'<g>{enter(.4 + w * .035, 0, 6, .5)}<text transform="matrix({ground} {x:.1f} {y:.1f})" '
                      f'class="m">{day.strftime("%b")}</text></g>')

# stars in the sky
random.seed(7)
stars = "".join(
    f'<circle cx="{random.uniform(20, W - 20):.0f}" cy="{random.uniform(14, 150):.0f}" r="{random.choice([1, 1.3, 1.7])}" fill="#fff">'
    f'<animate attributeName="opacity" values=".15;.9;.15" dur="{random.uniform(2, 5):.1f}s" begin="{random.uniform(0, 3):.1f}s" repeatCount="indefinite"/></circle>'
    for _ in range(46))

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<defs><style>{FONTS}
.m{{font:17px JB5,monospace;fill:#8b949e}}.t{{font:17px JB5,monospace;fill:#c9d1d9}}.n{{font:17px JB8,monospace;fill:#3cf0c5}}</style>
<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#090b18"/><stop offset=".6" stop-color="#121029"/><stop offset="1" stop-color="#0e121b"/></linearGradient>
<linearGradient id="bd" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{W}" y2="0" spreadMethod="reflect">
<stop offset="0" stop-color="#3cf0c5"/><stop offset=".33" stop-color="#4cc9f0"/><stop offset=".66" stop-color="#b04cff"/><stop offset="1" stop-color="#ff3cac"/>
<animateTransform attributeName="gradientTransform" type="translate" values="0 0;{W * 2} 0" dur="7s" repeatCount="indefinite"/></linearGradient>
<clipPath id="c"><rect width="{W}" height="{H}" rx="22"/></clipPath></defs>
<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="url(#sky)"/>{stars}
{"".join(parts)}
{"".join(labels)}
<g>{enter(.2, 0, 8)}<text x="48" y="58" class="n">{cal["totalContributions"]:,}</text>
<text x="{48 + len(f"{cal['totalContributions']:,}") * 10.5 + 10:.0f}" y="58" class="t">{esc("contributions in the last year")}</text></g>
</g>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="21" fill="none" stroke="url(#bd)" stroke-width="2" opacity=".85"/>
</svg>'''
Path(OUT).write_text(svg, encoding="utf-8")
print(f"weeks={NW} max={mx} total={cal['totalContributions']} months={len(labels)}")
