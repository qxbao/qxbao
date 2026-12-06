"""Render images/streak.svg: total contributions, current streak and longest streak.

Runs in the daily workflow with GITHUB_TOKEN.
Usage: python streak.py <username> <output.svg>
"""
import datetime as dt
import math
import sys
from pathlib import Path

from common import AUR, FONTS, countup, enter, esc, gql

USER, OUT = sys.argv[1], sys.argv[2]

# ---------- data ----------
years = gql("""query($login:String!){user(login:$login){contributionsCollection{contributionYears}}}""",
            login=USER)["user"]["contributionsCollection"]["contributionYears"]
counts = {}
for year in years:
    cal = gql("""query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){
      contributionsCollection(from:$from,to:$to){contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}""",
              login=USER, **{"from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"})
    for w in cal["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]:
        for d in w["contributionDays"]:
            counts[dt.date.fromisoformat(d["date"])] = d["contributionCount"]

today = dt.date.today()
days = sorted(d for d in counts if d <= today)
total = sum(counts[d] for d in days)
first = next((d for d in days if counts[d] > 0), today)

# longest run of consecutive days with at least one contribution
longest, run_start, best = 0, None, (today, today)
for d in days:
    if counts[d] > 0:
        run_start = run_start or d
        if (d - run_start).days + 1 > longest:
            longest, best = (d - run_start).days + 1, (run_start, d)
    else:
        run_start = None

# current streak: today may still be empty without breaking it
end = today if counts.get(today, 0) > 0 else today - dt.timedelta(days=1)
cur, d = 0, end
while counts.get(d, 0) > 0:
    cur, d = cur + 1, d - dt.timedelta(days=1)
cur_range = (end - dt.timedelta(days=cur - 1), end)


def span(a, b, year=False):
    f = (lambda x: f"{x:%b} {x.day}, {x.year}") if year else (lambda x: f"{x:%b} {x.day}")
    return f(a) if a == b else f"{f(a)} – {f(b)}"


# ---------- drawing ----------
W, H = 1200, 300
col = W / 3
cx, cy, R = W / 2, 128, 74
C = 2 * math.pi * R
parts = []

# side columns
for i, (n, label, sub, color, begin) in enumerate([
        (total, "total contributions", f"since {first.strftime('%b %Y')}", "#4cc9f0", .3),
        (longest, "longest streak", span(*best, year=True) if longest else "–", "#ff3cac", .5)]):
    x = col / 2 if i == 0 else W - col / 2
    parts.append(f'<g text-anchor="middle">{countup(n, x, 140, color, begin, cls="num")}</g>')
    parts.append(f'<g text-anchor="middle">{enter(begin + .3, 0, 6)}<text x="{x}" y="178" class="lab">{esc(label)}</text>'
                 f'<text x="{x}" y="206" class="sub">{esc(sub)}</text></g>')
for x in (col, 2 * col):
    parts.append(f'<line x1="{x:.0f}" x2="{x:.0f}" y1="56" y2="{H - 56}" stroke="#ffffff" stroke-opacity=".08"/>')

# centre: ring drawn around the current streak, broken at the top where the flame sits
parts.append(
    f'<mask id="gap"><rect width="{W}" height="{H}" fill="#fff"/><circle cx="{cx}" cy="{cy - R}" r="20" fill="#000"/></mask>'
    f'<g mask="url(#gap)"><circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="#ffffff" stroke-opacity=".06" stroke-width="8"/>'
    f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="url(#ring)" stroke-width="8" stroke-linecap="round" '
    f'transform="rotate(-90 {cx} {cy})" stroke-dasharray="{C:.1f} {C:.1f}">'
    f'<animate attributeName="stroke-dashoffset" values="{C:.1f};{C:.1f};0" keyTimes="0;.25;1" dur="1.6s" fill="freeze" '
    f'calcMode="spline" keySplines="0 0 1 1;.3 0 .2 1"/></circle></g>')
parts.append(f'<g text-anchor="middle">{countup(cur, cx, cy + 18, "#3cf0c5", .5, cls="big")}</g>')
parts.append(f'<g text-anchor="middle">{enter(1.2, 0, 6)}<text x="{cx}" y="{cy + R + 40}" class="lab" fill="#3cf0c5" style="fill:#3cf0c5">current streak</text>'
             f'<text x="{cx}" y="{cy + R + 66}" class="sub">{esc(span(*cur_range) if cur else "start one today")}</text></g>')
# flame: two layered tongues that flicker on different rhythms
fx, fy = cx, cy - R + 10
parts.append(
    f'<g transform="translate({fx} {fy})"><g>'
    f'<animateTransform attributeName="transform" type="scale" values="0 0;0 0;1.15 1.15;1 1" keyTimes="0;.6;.85;1" dur="2s" fill="freeze"/>'
    f'<path d="M0 -36C6 -24 17 -16 17 -2C17 10 9 16 0 16C-9 16 -17 10 -17 -2C-17 -11 -10 -15 -9 -24C-5 -18 -3 -16 -1 -15C-3 -24 -2 -30 0 -36Z" fill="url(#fl1)">'
    f'<animateTransform attributeName="transform" type="scale" values="1 1;.94 1.08;1.03 .95;1 1" dur="1.3s" repeatCount="indefinite"/></path>'
    f'<path d="M0 -12C4 -6 9 -2 9 4C9 10 5 13 0 13C-5 13 -9 10 -9 4C-9 -1 -5 -3 -4 -8C-2 -5 -1 -5 0 -12Z" fill="url(#fl2)">'
    f'<animateTransform attributeName="transform" type="scale" values="1 1;1.06 .9;.95 1.1;1 1" dur=".9s" repeatCount="indefinite"/></path>'
    f'</g></g>')

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<defs><style>{FONTS}
.num{{font:44px JB8,monospace}}.big{{font:56px JB8,monospace}}
.lab{{font:17px JB5,monospace;fill:#c9d1d9}}.sub{{font:14px MS4,Segoe UI,sans-serif;fill:#8b949e}}</style>
<linearGradient id="bd" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{W}" y2="0" spreadMethod="reflect">{AUR}
<animateTransform attributeName="gradientTransform" type="translate" values="0 0;{W * 2} 0" dur="7s" repeatCount="indefinite"/></linearGradient>
<linearGradient id="ring" x1="0" y1="0" x2="1" y2="1">{AUR}</linearGradient>
<linearGradient id="fl1" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#ff3cac"/><stop offset="1" stop-color="#b04cff"/></linearGradient>
<linearGradient id="fl2" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#ffd1ea"/><stop offset="1" stop-color="#ff6fc4"/></linearGradient>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0e121b"/><stop offset="1" stop-color="#140f24"/></linearGradient></defs>
<rect width="{W}" height="{H}" rx="22" fill="url(#bg)"/>
{"".join(parts)}
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="21" fill="none" stroke="url(#bd)" stroke-width="2" opacity=".85"/>
</svg>'''
Path(OUT).write_text(svg, encoding="utf-8")
print(f"total={total} current={cur} longest={longest} best={best[0]}..{best[1]} since={first}")
