"""Render images/window.svg: the last year of contributions as the rose window of the church on qxbao.github.io.

A pane is a day: the weeks go round, the weekdays go outwards, and a busier day has a deeper colour.
Usage: python window.py <username> <output.svg>
"""
import datetime as dt
import math
import sys

from common import INK, appear, esc, glass, gql, page, write

USER, OUT = sys.argv[1], sys.argv[2]

# ---------- data ----------
years = gql("""query($login:String!){user(login:$login){contributionsCollection{contributionYears}}}""",
            login=USER)["user"]["contributionsCollection"]["contributionYears"]
CAL = "contributionCalendar{totalContributions weeks{contributionDays{date weekday contributionCount}}}"
counts = {}
for year in years:
    cal = gql("""query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){
      contributionsCollection(from:$from,to:$to){%s}}}""" % CAL,
              login=USER, **{"from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"})
    for w in cal["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]:
        for d in w["contributionDays"]:
            counts[dt.date.fromisoformat(d["date"])] = d["contributionCount"]
cal = gql("query($login:String!){user(login:$login){contributionsCollection{%s}}}" % CAL,
          login=USER)["user"]["contributionsCollection"]["contributionCalendar"]
weeks = [w["contributionDays"] for w in cal["weeks"]]

today = dt.date.today()
longest, start, best = 0, None, None
for d in sorted(d for d in counts if d <= today):
    if counts[d] > 0:
        start = start or d
        if (d - start).days + 1 > longest:
            longest, best = (d - start).days + 1, (start, d)
    else:
        start = None
# today may still be empty without breaking the streak
d = today if counts.get(today, 0) > 0 else today - dt.timedelta(days=1)
current = 0
while counts.get(d, 0) > 0:
    current, d = current + 1, d - dt.timedelta(days=1)

# ---------- drawing ----------
W, H, CX, CY, R0, R1 = 1200, 640, 330, 320, 78, 290
STEP = (R1 - R0) / 7
busy = sorted(c["contributionCount"] for w in weeks for c in w if c["contributionCount"]) or [1]
full = busy[int(len(busy) * .95)]          # one extreme day should not leave the others in the dark


def at(r, a):
    return f"{CX + r * math.sin(a):.1f} {CY - r * math.cos(a):.1f}"


def pane(r0, r1, a0, a1):
    g0, g1 = 1.3 / r0, 1.3 / r1            # the lead between two panes
    return (f"M{at(r0, a0 + g0)}L{at(r1, a0 + g1)}A{r1:.1f} {r1:.1f} 0 0 1 {at(r1, a1 - g1)}"
            f"L{at(r0, a1 - g0)}A{r0:.1f} {r0:.1f} 0 0 0 {at(r0, a0 + g0)}Z")


clear = []
turn, body = 2 * math.pi / len(weeks), ['<g id="lead"/>']
for i, week in enumerate(weeks):
    dark, lit = [], []
    for day in week:
        n, k = day["contributionCount"], day["weekday"]
        path = pane(R0 + k * STEP, R0 + (k + 1) * STEP - 2.4, i * turn, (i + 1) * turn)
        clear.append(path)
        if not n:
            dark.append(path)
            continue
        v = min(1, n / full) ** .55
        lit.append(f'<path d="{path}" fill="{glass(i / len(weeks))}" fill-opacity="{.42 + .58 * v:.2f}"/>')
    body.append(f'<path d="{"".join(dark)}" fill="#8a7bb0" fill-opacity=".17"/>' if dark else "")
    if lit:
        # the glass is lit week by week, then a cloud keeps passing in front of the sun
        body.append(f'<g>{appear(.3 + i * .045, .7)}<g><animate attributeName="opacity" values="1;1;.5;1;1" keyTimes="0;.3;.45;.6;1" '
                    f'dur="9s" begin="{4 + i * 9 / len(weeks):.2f}s" repeatCount="indefinite"/>{"".join(lit)}</g></g>')

# the eye of the window: six lobes round a light
lobes = "".join(f'<circle cx="{CX + 38 * math.sin(k * math.pi / 3):.1f}" cy="{CY - 38 * math.cos(k * math.pi / 3):.1f}" r="19" '
                f'fill="{glass(k / 6)}" stroke="{INK}" stroke-width="5"/>' for k in range(6))
body.append(f'{lobes}'
            f'<circle cx="{CX}" cy="{CY}" r="17" fill="#fff0b8" stroke="{INK}" stroke-width="5">'
            f'<animate attributeName="opacity" values=".6;1;.6" dur="5s" repeatCount="indefinite"/></circle>'
            f'<circle cx="{CX}" cy="{CY}" r="{R1 + 7}" fill="none" stroke="{INK}" stroke-width="13"/><circle cx="{CX}" cy="{CY}" r="{R1 + 7}" fill="none" stroke="#ffc04a" stroke-width="4"/>')

X = 712
body.append(f'<text x="{X}" y="226" class="h l" font-size="124" letter-spacing="-2">{cal["totalContributions"]:,}</text>'
            f'<text x="{X}" y="272" font-size="31">contributions in the last year</text>')


def days(n):
    return f"{n} day" + ("" if n == 1 else "s")


when = f"{best[0]:%b} {best[0].day}, {best[0].year} – {best[1]:%b} {best[1].day}, {best[1].year}" if best else ""
body.append(f'<text x="{X}" y="372" class="h" font-size="40">{days(current)}</text><text x="{X}" y="404" class="s" font-size="25">current streak</text>'
            f'<text x="{X + 214}" y="372" class="h" font-size="40">{days(longest)}</text><text x="{X + 214}" y="404" class="s" font-size="25">longest streak</text>'
            f'<text x="{X}" y="496" class="s" font-size="25">Each pane is a day. The weeks go round,</text>'
            f'<text x="{X}" y="528" class="s" font-size="25">and a busier day has a deeper colour.</text>')

write(OUT, page(W, H, f"{cal['totalContributions']:,} contributions in the last year, drawn as a rose window", "".join(body)),
      # on a white page the lead between the panes has to be drawn, and the panes have daylight behind them
      on_white=[('<g id="lead"/>', f'<circle cx="{CX}" cy="{CY}" r="{R1 + 7}" fill="{INK}"/><path d="{"".join(clear)}" fill="#ece5f8"/>')])
print(f"total={cal['totalContributions']} current={current} longest={longest} {esc(when)}")
