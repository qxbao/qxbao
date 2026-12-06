"""Render images/stats.svg from the GitHub GraphQL API.

Runs in the daily workflow with GITHUB_TOKEN. Only public repositories are read.
Usage: python stats.py <username> <output.svg>
"""
import datetime as dt
import math
import sys
from pathlib import Path

from common import AUR, FONTS, enter, esc, gql

USER, OUT = sys.argv[1], sys.argv[2]


# ---------- data ----------
repos, cursor = [], None
while True:
    d = gql("""query($login:String!,$after:String){user(login:$login){
      repositories(first:100,after:$after,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){
        pageInfo{hasNextPage endCursor}
        nodes{stargazerCount languages(first:20,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}}}""",
            login=USER, after=cursor)["user"]["repositories"]
    repos += d["nodes"]
    if not d["pageInfo"]["hasNextPage"]:
        break
    cursor = d["pageInfo"]["endCursor"]

stars = sum(r["stargazerCount"] for r in repos)
langs = {}
for r in repos:
    for e in r["languages"]["edges"]:
        n = e["node"]["name"]
        langs.setdefault(n, [0, e["node"]["color"] or "#8b949e"])[0] += e["size"]

u = gql("""query($login:String!){user(login:$login){
  repositoriesContributedTo(contributionTypes:[COMMIT,PULL_REQUEST,ISSUE,REPOSITORY]){totalCount}
  contributionsCollection{contributionYears contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}""",
        login=USER)["user"]
commits = prs = issues = 0
for year in u["contributionsCollection"]["contributionYears"]:
    c = gql("""query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){
      contributionsCollection(from:$from,to:$to){totalCommitContributions totalPullRequestContributions totalIssueContributions}}}""",
            login=USER, **{"from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"})["user"]["contributionsCollection"]
    commits += c["totalCommitContributions"]
    prs += c["totalPullRequestContributions"]
    issues += c["totalIssueContributions"]
days = [d for w in u["contributionsCollection"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
days = [d for d in days if d["date"] <= dt.date.today().isoformat()][-30:]

# ---------- drawing ----------
def countup(n, x, y, color, begin, dur=1.4, steps=14):
    out = []
    for i in range(steps):
        v = round(n * (1 - (1 - i / steps) ** 3))
        t0, t1 = begin + dur * i / steps, begin + dur * (i + 1) / steps
        out.append(f'<text x="{x}" y="{y}" class="num" fill="{color}" opacity="0"><set attributeName="opacity" to="1" begin="{t0:.3f}s"/>'
                   f'<set attributeName="opacity" to="0" begin="{t1:.3f}s"/>{v:,}</text>')
    T = begin + dur
    out.append(f'<text x="{x}" y="{y}" class="num" fill="{color}"><animate attributeName="opacity" values="0;0;1" '
               f'keyTimes="0;{(T - .01) / T:.3f};1" dur="{T:.2f}s" fill="freeze"/>{n:,}</text>')
    return "".join(out)

W, H, PAD = 1200, 580, 48
parts = []

# numbers
tiles = [(stars, "stars earned", "#3cf0c5"), (commits, "commits", "#4cc9f0"), (prs, "pull requests", "#b04cff"),
         (issues, "issues", "#ff3cac"), (u["repositoriesContributedTo"]["totalCount"], "repos contributed to", "#ffffff")]
tw = (W - 2 * PAD) / len(tiles)
for i, (n, lab, col) in enumerate(tiles):
    x = PAD + i * tw
    parts.append(countup(n, x, 96, col, .3 + i * .12))
    parts.append(f'<g>{enter(.5 + i * .12, 0, 6)}<text x="{x}" y="126" class="lab">{esc(lab)}</text></g>')

# languages
top = sorted(langs.items(), key=lambda kv: -kv[1][0])
total = sum(v[0] for _, v in top) or 1
shown = top[:7]
rest = total - sum(v[0] for _, v in shown)
if rest > 0:
    shown.append(("Other", [rest, "#3b4252"]))
parts.append(f'<g>{enter(.9, -16, 0)}<text x="{PAD}" y="194" class="head">languages</text></g>')
bx, bw, by = PAD, W - 2 * PAD, 212
segs, legend, x = [], [], bx
for i, (name, (size, color)) in enumerate(shown):
    w = bw * size / total
    if w < 1:
        continue
    b = 1.0 + i * .08
    T = b + .7
    segs.append(f'<rect x="{x:.1f}" y="{by}" width="{w:.1f}" height="14" fill="{color}">'
                f'<animate attributeName="width" values="0;0;{w:.1f}" keyTimes="0;{b / T:.3f};1" dur="{T:.2f}s" fill="freeze" '
                f'calcMode="spline" keySplines="0 0 1 1;.2 .8 .2 1"/></rect>')
    x += w
lx, ly = PAD, 262
for i, (name, (size, color)) in enumerate(shown):
    label = f"{name} {100 * size / total:.1f}%"
    wlab = 22 + len(label) * 9.2
    if lx + wlab > W - PAD:
        lx, ly = PAD, ly + 30
    parts.append(f'<g>{enter(1.4 + i * .06, 0, 6, .4)}<circle cx="{lx + 6}" cy="{ly - 5}" r="6" fill="{color}"/>'
                 f'<text x="{lx + 20}" y="{ly}" class="leg">{esc(label)}</text></g>')
    lx += wlab + 18
parts.append(f'<clipPath id="bar"><rect x="{bx}" y="{by}" width="{bw}" height="14" rx="7"/></clipPath>'
             f'<g clip-path="url(#bar)"><rect x="{bx}" y="{by}" width="{bw}" height="14" fill="#1b2130"/>{"".join(segs)}</g>')

# activity (last 30 days)
gy0, gy1 = ly + 56, H - 40
parts.append(f'<g>{enter(1.6, -16, 0)}<text x="{PAD}" y="{gy0}" class="head">last 30 days</text></g>')
top_y, bot_y = gy0 + 50, gy1
mx = max([d["contributionCount"] for d in days] + [1])
pts = [(PAD + i * (W - 2 * PAD) / max(len(days) - 1, 1), bot_y - (d["contributionCount"] / mx) * (bot_y - top_y)) for i, d in enumerate(days)]
def smooth(points):
    """Catmull-Rom through the points as cubic Bezier segments, control points clamped so the curve never dips below the axis."""
    segs = []
    for i in range(len(points) - 1):
        p0, p1, p2 = points[max(i - 1, 0)], points[i], points[i + 1]
        p3 = points[min(i + 2, len(points) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, min(p1[1] + (p2[1] - p0[1]) / 6, bot_y))
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, min(p2[1] - (p3[1] - p1[1]) / 6, bot_y))
        segs.append((p1, c1, c2, p2))
    return segs


def bez(seg, t):
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = seg
    m = 1 - t
    return (m ** 3 * x0 + 3 * m * m * t * x1 + 3 * m * t * t * x2 + t ** 3 * x3,
            m ** 3 * y0 + 3 * m * m * t * y1 + 3 * m * t * t * y2 + t ** 3 * y3)


def seg_len(seg):
    q = [bez(seg, k / 24) for k in range(25)]
    return sum(math.dist(q[k], q[k + 1]) for k in range(24))


def path_d(segs, dx=0, dy=0, move=True):
    out = f"M{segs[0][0][0] - dx:.1f} {segs[0][0][1] - dy:.1f}" if move else ""
    for _, c1, c2, p in segs:
        out += f"C{c1[0] - dx:.1f} {c1[1] - dy:.1f} {c2[0] - dx:.1f} {c2[1] - dy:.1f} {p[0] - dx:.1f} {p[1] - dy:.1f}"
    return out


segs = smooth(pts)
curve = path_d(segs)
length = sum(seg_len(g) for g in segs)
for k in range(4):
    gy = top_y + k * (bot_y - top_y) / 3
    parts.append(f'<line x1="{PAD}" x2="{W - PAD}" y1="{gy:.1f}" y2="{gy:.1f}" stroke="#ffffff" stroke-opacity=".06"/>')
parts.append(f'<path d="{curve}L{W - PAD} {bot_y}L{PAD} {bot_y}Z" fill="url(#area)">'
             f'<animate attributeName="opacity" values="0;0;1" keyTimes="0;.6;1" dur="3.2s" fill="freeze"/></path>')
parts.append(f'<path d="{curve}" fill="none" stroke="url(#ln)" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" '
             f'stroke-dasharray="{length:.0f} {length:.0f}"><animate attributeName="stroke-dashoffset" values="{length:.0f};{length:.0f};0" '
             f'keyTimes="0;.55;1" dur="3.6s" fill="freeze" calcMode="spline" keySplines="0 0 1 1;.4 0 .2 1"/></path>')

# a penguin waits on the language bar, hops down onto the first downhill of the chart and skates to the end
land = next((i for i in range(len(pts) - 1) if pts[i + 1][1] > pts[i][1] + 4), 0)
lx0, ly0 = pts[land]
hx, hy = max(PAD + 150, lx0 + 40), by          # standing spot on top of the bar, clear of the heading
ride = segs[land:]
ride_len = sum(seg_len(g) for g in ride)
skate_dur = max(3.0, ride_len / 170)
PENGUIN = (
    '<g transform="translate(0 -1.5)"><g><animateTransform attributeName="transform" type="rotate" values="-5 0 0;5 0 0;-5 0 0" '
    'dur=".7s" repeatCount="indefinite"/>'
    '<line x1="-8" y1="0" x2="10" y2="0" stroke="#c9d1d9" stroke-width="1.6" stroke-linecap="round"/>'
    '<ellipse cx="-2" cy="-1.6" rx="3.6" ry="1.6" fill="#ffb347"/><ellipse cx="4" cy="-1.6" rx="3.6" ry="1.6" fill="#ffb347"/>'
    '<ellipse cx="0" cy="-14" rx="9.5" ry="13" fill="#1c2540" stroke="#4cc9f0" stroke-width="1.4"/>'
    '<ellipse cx="3" cy="-11.5" rx="5.6" ry="9" fill="#eef4ff"/>'
    '<ellipse cx="-3.5" cy="-12" rx="2.8" ry="7" fill="#121a2e" transform="rotate(18 -3.5 -12)"/>'
    '<circle cx="4.2" cy="-21" r="2.1" fill="#fff"/><circle cx="4.9" cy="-21" r="1.1" fill="#0b0f19"/>'
    '<polygon points="8.4,-19.6 14.5,-18 8.4,-16.2" fill="#ffb347"/>'
    '<path d="M-8.6 -16.5Q0 -13.4 8.8 -16.5L8.6 -13.6Q0 -10.6 -8.4 -13.6Z" fill="#ff3cac"/>'
    '<polygon points="-7.5,-15.6 -17,-13.5 -15.5,-10.5 -7.5,-13" fill="#ff3cac">'
    '<animateTransform attributeName="transform" type="rotate" values="0 -7.5 -14;-14 -7.5 -14;0 -7.5 -14" dur=".35s" repeatCount="indefinite"/></polygon>'
    '</g></g>')
first = 4.2
parts.append(
    f'<g transform="translate({hx:.1f} {hy:.1f})"><g>'
    f'<animateMotion id="hop" begin="{first}s;skate.end+2s" dur=".85s" calcMode="spline" keyTimes="0;1" keySplines=".45 0 .9 .6" '
    f'path="M0 0Q{(lx0 - hx) * .5:.1f} -60 {lx0 - hx:.1f} {ly0 - hy:.1f}"/>'
    f'<animateMotion id="skate" begin="hop.end" dur="{skate_dur:.2f}s" rotate="auto" calcMode="spline" keyTimes="0;1" keySplines=".5 0 .7 1" '
    f'path="{path_d(ride, hx, hy)}"/>'
    f'<animate attributeName="opacity" values="1;1;0" keyTimes="0;.92;1" begin="skate.begin" dur="{skate_dur:.2f}s"/>'
    f'<animate attributeName="opacity" values="0;1" begin="skate.end" dur=".6s"/>'
    f'<g transform="scale(-1 1)"><animateTransform attributeName="transform" type="scale" values="1 1" begin="skate.begin" dur="{skate_dur:.2f}s"/>'
    f'{PENGUIN}</g></g></g>')
peak = max(range(len(days)), key=lambda i: days[i]["contributionCount"]) if days else 0
if days:
    px, py = pts[peak]
    parts.append(f'<g>{enter(3.4, 0, 0, .4)}<circle cx="{px:.1f}" cy="{py:.1f}" r="6" fill="#0e121b" stroke="#3cf0c5" stroke-width="3"/>'
                 f'<text x="{min(max(px, PAD + 60), W - PAD - 60):.1f}" y="{py - 16:.1f}" text-anchor="middle" class="leg">'
                 f'{days[peak]["contributionCount"]} on {dt.date.fromisoformat(days[peak]["date"]).strftime("%b %d")}</text></g>')

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<defs><style>{FONTS}
.num{{font:40px JB8,monospace}}.lab{{font:15px MS4,Segoe UI,sans-serif;fill:#8b949e}}
.head{{font:17px JB5,monospace;fill:#c9d1d9}}.leg{{font:15px JB5,monospace;fill:#c9d1d9}}</style>
<linearGradient id="bd" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{W}" y2="0" spreadMethod="reflect">{AUR}
<animateTransform attributeName="gradientTransform" type="translate" values="0 0;{W * 2} 0" dur="7s" repeatCount="indefinite"/></linearGradient>
<linearGradient id="ln" x1="0" x2="1">{AUR}</linearGradient>
<linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#b04cff" stop-opacity=".35"/><stop offset="1" stop-color="#b04cff" stop-opacity="0"/></linearGradient>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0e121b"/><stop offset="1" stop-color="#140f24"/></linearGradient></defs>
<rect width="{W}" height="{H}" rx="22" fill="url(#bg)"/>
{"".join(parts)}
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="21" fill="none" stroke="url(#bd)" stroke-width="2" opacity=".85"/>
</svg>'''
Path(OUT).write_text(svg, encoding="utf-8")
print(f"stars={stars} commits={commits} prs={prs} issues={issues} langs={len(langs)} days={len(days)}")
