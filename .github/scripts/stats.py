"""Render images/stats.svg: totals, languages, and a candle for each of the last 30 days.

Runs in the daily workflow with GITHUB_TOKEN. Only public repositories are read.
Usage: python stats.py <username> <output.svg>
"""
import base64
import datetime as dt
import sys
from pathlib import Path

from common import INK, appear, esc, glass, gql, page, write

USER, OUT = sys.argv[1], sys.argv[2]

# ---------- data ----------
repos, cursor = [], None
while True:
    d = gql("""query($login:String!,$after:String){user(login:$login){
      repositories(first:100,after:$after,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){
        pageInfo{hasNextPage endCursor}
        nodes{stargazerCount languages(first:20,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}}}""",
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
        langs[n] = langs.get(n, 0) + e["size"]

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
W, H, PAD = 1200, 640, 56
body = []
CANDLE, STUMP = (36, 216), (38, 27.6)                                    # drawn sizes; the wick is in the middle

# totals; a zero says nothing, so it is left out
totals = [(n, one if n == 1 else many) for n, one, many in (
    (commits, "commit", "commits"), (prs, "pull request", "pull requests"), (issues, "issue", "issues"), (stars, "star", "stars"),
    (u["repositoriesContributedTo"]["totalCount"], "repository contributed to", "repositories contributed to")) if n]
x = PAD
for n, label in totals:
    num = f"{n:,}"
    body.append(f'<text x="{x}" y="104" class="h l" font-size="58">{num}</text><text x="{x}" y="138" class="s" font-size="24">{label}</text>')
    x += max(len(num) * 33, len(label) * 11.5) + 46

# languages: one strip of leaded glass
total = sum(langs.values()) or 1
shown = sorted(langs.items(), key=lambda kv: -kv[1])[:7]
rest = total - sum(v for _, v in shown)
if rest > 0:
    shown.append(("Other", rest))
COL = ["#3b6df0", "#8a3fe0", "#e03fb4", "#ffb52e", "#ffd76a", "#2fd9cf", "#8fb0ff", "#8a7bb0"]
x, lx, ly = PAD, PAD, 238
for i, (name, size) in enumerate(shown):
    w = (W - 2 * PAD) * size / total
    body.append(f'<rect x="{x:.1f}" y="180" width="{max(w - 2.5, 1):.1f}" height="20" fill="{COL[i]}">{appear(.3 + i * .15)}</rect>')
    x += w
    label = f"{name} {100 * size / total:.1f}%"
    if lx + 22 + len(label) * 11.4 > W - PAD:
        lx, ly = PAD, ly + 36
    body.append(f'<rect x="{lx}" y="{ly - 13}" width="13" height="13" fill="{COL[i]}"/><text x="{lx + 21}" y="{ly}" font-size="23">{esc(name)} <tspan class="s">{100 * size / total:.1f}%</tspan></text>')
    lx += 46 + len(label) * 11.4

# the last 30 days: every day a candle, as tall as the day was busy. A traveller lights them with a lantern as he
# walks past; when he is gone a draught puts them out and he comes back
FLOOR, TALL = H - 84, 208
ART = Path(__file__).parent.parent / "art/sprites"
far, walker = (Path(__file__).parent / "walker.svg.txt").read_text(encoding="utf-8").split("\n", 1)      # drawn by ../art/build.py
SIZE = 128 / 992
WALK = round((W - 2 * PAD + 60) / (float(far) * SIZE)) * 1.2            # whole steps, so that his feet stay where he puts them
LOOP = WALK + 6
GO, OUT_AT = WALK / LOOP, 1 - 1.6 / LOOP
BEGIN = -.42 * LOOP                                                    # a visitor arrives when he is well on his way
step = (W - 2 * PAD) / max(len(days), 1)
top = max([d["contributionCount"] for d in days] + [1])
CW, CH = CANDLE                                                        # size of the drawn candles here


def uri(name):
    return "data:image/webp;base64," + base64.b64encode((ART / f"{name}.webp").read_bytes()).decode()


def at_times(attr, pairs):
    """An animation of the whole loop from (time, value) pairs."""
    return (f'<animate attributeName="{attr}" values="{";".join(str(v) for _, v in pairs)}" keyTimes="{";".join(f"{t:.4f}" for t, _ in pairs)}" '
            f'dur="{LOOP:.1f}s" begin="{BEGIN:.2f}s" repeatCount="indefinite"/>')


FLAME = ("M0 0C-7 -1 -9 -8 -7 -15C-5 -22 0 -26 1 -36C6 -28 9 -21 8 -13C8 -6 6 -1 0 0Z", "M0 0C-7 -1 -9 -7 -8 -14C-7 -20 -5 -25 -5 -33C2 -27 7 -20 7 -13C8 -6 6 -1 0 0Z", "M0 0C-6 -1 -8 -8 -6 -14C-3 -20 3 -25 6 -32C8 -25 10 -19 8 -12C8 -6 6 -1 0 0Z")
CORE = ("M0 -2C-4 -3 -4 -8 -3 -11C-2 -15 0 -17 1 -21C4 -16 5 -12 4 -8C4 -5 3 -3 0 -2Z", "M0 -2C-4 -3 -5 -7 -4 -10C-3 -14 -2 -16 -2 -19C2 -16 4 -12 4 -8C4 -5 3 -3 0 -2Z", "M0 -2C-3 -3 -4 -7 -3 -10C-1 -14 1 -16 3 -19C5 -15 5 -11 4 -8C4 -5 3 -3 0 -2Z")
flicker = lambda shapes, dur: f'<animate attributeName="d" values="{";".join(shapes[k] for k in (0, 1, 0, 2, 0))}" dur="{dur}s" repeatCount="indefinite"/>'
defs = '<radialGradient id="glow"><stop offset="0" stop-color="#ffc04a" stop-opacity=".5"/><stop offset=".45" stop-color="#ffb52e" stop-opacity=".16"/><stop offset="1" stop-color="#ffb52e" stop-opacity="0"/></radialGradient>'
for k in range(4):
    defs += f'<image id="c{k}" href="{uri(f"candle{k + 1}")}" width="{CW}" height="{CH}"/>'
defs += f'<image id="stub" href="{uri("stump")}" width="{STUMP[0]}" height="{STUMP[1]}"/><clipPath id="floor"><rect width="{W}" height="{FLOOR}"/></clipPath>'
for k, dur in enumerate((.9, 1.1, 1.3)):
    defs += (f'<g id="f{k}"><path d="{FLAME[0]}" fill="#ff9d2e" stroke="{INK}" stroke-width="3" stroke-linejoin="round">{flicker(FLAME, dur)}</path>'
             f'<path d="{CORE[0]}" fill="#fff3b8">{flicker(CORE, dur)}</path></g>')

# a ledge of rock like the mountain of Sisyphus
edge = [(PAD - 34, FLOOR + 3), (PAD + 250, FLOOR - 1), (PAD + 560, FLOOR + 2), (PAD + 850, FLOOR - 1), (W - PAD + 34, FLOOR + 2)]
low = [(W - PAD - 10, FLOOR + 20), (W - PAD - 120, FLOOR + 26), (900, FLOOR + 40), (790, FLOOR + 24), (640, FLOOR + 36), (520, FLOOR + 25), (380, FLOOR + 42), (250, FLOOR + 24), (130, FLOOR + 31)]
pts = lambda p: " ".join(f"{x:.0f},{y:.0f}" for x, y in p)
ledge = (f'<polygon points="{pts(edge + low)}" fill="#2a2250" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>'
         + "".join(f'<polygon points="{pts(p)}" fill="{c}"/>' for p, c in (
             ([(300, FLOOR + 4), (470, FLOOR + 4), (380, FLOOR + 38)], "#43307f"), ([(820, FLOOR + 4), (960, FLOOR + 4), (900, FLOOR + 36)], "#43307f"), ([(560, FLOOR + 4), (650, FLOOR + 4), (640, FLOOR + 32)], "#352a66"),
             ([(470, FLOOR + 4), (520, FLOOR + 22), (428, FLOOR + 27)], "#7b3ff2"), ([(1010, FLOOR + 4), (1080, FLOOR + 4), (1026, FLOOR + 22)], "#e84fc0"), ([(180, FLOOR + 4), (236, FLOOR + 4), (200, FLOOR + 24)], "#1f8f96")))
         + f'<polyline points="{pts(edge)}" fill="none" stroke="#2fd9cf" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"/>')

candles = flames = ""
for i, d in enumerate(days):
    n, cx = d["contributionCount"], PAD + (i + .5) * step
    if not n:
        candles += f'<use href="#stub" x="{cx - STUMP[0] / 2:.1f}" y="{FLOOR - STUMP[1] + 3:.1f}"/>'
        continue
    h = 46 + (TALL - 46) * (n / top) ** .75
    k = (i * 7 + n) % 4
    candles += f'<use href="#c{k}" x="{cx - CW / 2:.1f}" y="{FLOOR - h:.1f}"/>'
    # his lantern hangs well in front of him
    lit = min(max((cx - PAD + 6) / (W - 2 * PAD + 60) * GO, .004), OUT_AT - .02)
    gone = OUT_AT + .3 * (1 - OUT_AT) * i / len(days)
    wick = cx
    on = [(0, 0), (lit, 0), (lit + .004, 1), (gone, 1), (gone + .003, 0), (1, 0)]
    flames += (f'<g transform="translate({wick:.1f} {FLOOR - h + 5:.1f})"><g>{at_times("opacity", on)}<circle cy="-14" r="44" fill="url(#glow)"/><use href="#f{i % 3}"/></g>'
               f'<path d="M0 -4C-7 -14 7 -20 0 -32C-5 -40 3 -46 1 -54" fill="none" stroke="#8a7bb0" stroke-width="3.5" stroke-linecap="round" opacity="0">'
               f'{at_times("opacity", [(0, 0), (gone, 0), (gone + .006, .8), (min(gone + .045, .999), 0), (1, 0)])}</path></g>')
body.append(f'{ledge}<g clip-path="url(#floor)">{candles}</g>{flames}'
            f'<g transform="translate({PAD - 116} {FLOOR - 126})"><g><animateTransform attributeName="transform" type="translate" values="0 0;{W - 2 * PAD + 60} 0;{W - 2 * PAD + 60} 0" keyTimes="0;{GO:.4f};1" dur="{LOOP:.1f}s" begin="{BEGIN:.2f}s" repeatCount="indefinite"/>'
            f'{at_times("opacity", [(0, 0), (.02, 1), (GO - .02, 1), (GO, 0), (1, 0)])}<g transform="scale({SIZE})">{walker}</g></g></g>')
if days:
    peak = max(days, key=lambda d: d["contributionCount"])
    day = dt.date.fromisoformat(peak["date"])
    body.append(f'<text x="{PAD}" y="{H - 12}" class="s" font-size="24">The last 30 days, a candle for each. The tallest is {day:%B} {day.day}, with {peak["contributionCount"]} contributions.</text>')

write(OUT, page(W, H, "GitHub totals, languages and the last 30 days", "".join(body), defs=defs),
      # standing still, the traveller is all in the picture
      (f'<g transform="translate({PAD - 116} {FLOOR - 126})">', f'<g transform="translate({PAD - 40} {FLOOR - 126})">'),
      # a flame on white is seen by a deeper colour round it
      on_white=[('stop-color="#ffc04a" stop-opacity=".5"', 'stop-color="#ff9a1f" stop-opacity=".72"'), ('stop-color="#ffb52e" stop-opacity=".16"', 'stop-color="#ffa52e" stop-opacity=".3"')])
print(f"stars={stars} commits={commits} prs={prs} issues={issues} langs={len(langs)} days={len(days)}")
