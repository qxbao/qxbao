"""Shared helpers for the profile image scripts: GitHub GraphQL, fonts and SMIL animation."""
import json
import os
import urllib.request
from pathlib import Path

FONTS = (Path(__file__).parent / "fonts.css").read_text()

AUR = ('<stop offset="0" stop-color="#3cf0c5"/><stop offset=".33" stop-color="#4cc9f0"/>'
       '<stop offset=".66" stop-color="#b04cff"/><stop offset="1" stop-color="#ff3cac"/>')
AUR_COLORS = ["#3cf0c5", "#4cc9f0", "#b04cff", "#ff3cac"]


def gql(query, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        body = json.load(r)
    if body.get("errors"):
        raise SystemExit(f"GraphQL error: {body['errors']}")
    return body["data"]


def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def enter(begin, dx=0, dy=12, dur=.6):
    """Fade and slide in. Holds the hidden state from t=0, so renderers without SMIL show the final frame."""
    T = begin + dur
    k = begin / T
    return (f'<animate attributeName="opacity" values="0;0;1" keyTimes="0;{k:.3f};1" dur="{T:.2f}s" fill="freeze"/>'
            f'<animateTransform attributeName="transform" type="translate" values="{dx} {dy};{dx} {dy};0 0" '
            f'keyTimes="0;{k:.3f};1" dur="{T:.2f}s" fill="freeze" calcMode="spline" keySplines="0 0 1 1;.2 .8 .2 1"/>')


def mix(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def ramp(t, colors=AUR_COLORS):
    """Colour at position t (0..1) along a multi-stop gradient."""
    t = min(max(t, 0), 1) * (len(colors) - 1)
    i = min(int(t), len(colors) - 2)
    return mix(colors[i], colors[i + 1], t - i)


def countup(n, x, y, color, begin, dur=1.4, steps=14, cls="num"):
    """Number that counts up with <set> frames; renderers without SMIL show only the final value."""
    out = []
    for i in range(steps):
        v = round(n * (1 - (1 - i / steps) ** 3))
        t0, t1 = begin + dur * i / steps, begin + dur * (i + 1) / steps
        out.append(f'<text x="{x}" y="{y}" class="{cls}" fill="{color}" opacity="0"><set attributeName="opacity" to="1" begin="{t0:.3f}s"/>'
                   f'<set attributeName="opacity" to="0" begin="{t1:.3f}s"/>{v:,}</text>')
    T = begin + dur
    out.append(f'<text x="{x}" y="{y}" class="{cls}" fill="{color}"><animate attributeName="opacity" values="0;0;1" '
               f'keyTimes="0;{(T - .01) / T:.3f};1" dur="{T:.2f}s" fill="freeze"/>{n:,}</text>')
    return "".join(out)
