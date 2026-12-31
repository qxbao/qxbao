"""Shared by the profile image scripts: GitHub GraphQL, the look of qxbao.github.io and SMIL animation."""
import json
import os
import re
import urllib.request
from pathlib import Path

from flow import flow, sunlit

FONTS = (Path(__file__).parent / "fonts.css").read_text(encoding="utf-8")

# the site, and the palette of the cut-outs in ../art
TEXT, SOFT, LIT, INK = "#f7eff3", "#c9bcd0", "#ffc85c", "#17112e"
# nothing has a background, so on GitHub's light theme the words have to turn dark
LIGHT = {TEXT: "#1d1233", SOFT: "#5c4d70", LIT: "#a8540a"}
GLASS = ["#2fd9cf", "#3b6df0", "#8a3fe0", "#e03fb4", "#ffb52e", "#ffd76a"]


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


def mix(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def glass(t):
    """Colour of the church window at t (0..1, and round again)."""
    t = t % 1 * len(GLASS)
    i = int(t)
    return mix(GLASS[i], GLASS[(i + 1) % len(GLASS)], t - i)


def appear(begin, dur=.8):
    """Fade in once. Without SMIL the element is simply there."""
    end = begin + dur
    return f'<animate attributeName="opacity" values="0;0;1" keyTimes="0;{begin / end:.3f};1" dur="{end:.2f}s" fill="freeze"/>'


def still(svg):
    """The drawing without movement and without the water, for visitors who asked for less of it. What moves on a plain
    <g> is left where it starts: a figure is put together by its movements, and would fall apart without them."""
    svg = re.sub(r'<g><animateTransform attributeName="transform" type="(\w+)" values="([^;"]*)[^>]*/>', r'<g transform="\1(\2)">', svg)
    return re.sub(r"<animate(Transform)?\b[^>]*/>", "", svg)


def page(w, h, title, body, style="", defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
            f'<title>{esc(title)}</title><defs><style>{FONTS}'
            f'text{{font-family:Text,Georgia,serif;fill:{TEXT};font-variant-numeric:lining-nums}}.h{{font-family:Head,Georgia,serif}}.s{{fill:{SOFT}}}.l{{fill:{LIT}}}{style}</style>{defs}</defs>'
            f'{body}</svg>\n')


def write(path, svg, rest=("", ""), on_white=()):
    """Write <name>.svg for the dark theme and <name>-light.svg for the light one, and both of them standing still.

    rest: a text of the still drawing and what to put there instead. on_white: more such pairs, for the light theme."""
    path = Path(path)
    white = svg
    for dark, light in {**LIGHT, **dict(on_white)}.items():
        white = white.replace(dark, light)
    for one, light in ((svg, ""), (sunlit(white, path.stem), "-light")):
        for end, moving in (("", flow(one, path.stem, bool(light))), ("-still", still(one).replace(*rest) if rest[0] else still(one))):
            path.with_name(f"{path.stem}{light}{end}.svg").write_text(moving, encoding="utf-8", newline="\n")


def still(svg):
    """The drawing without movement and without the water, for visitors who asked for less of it. What moves on a plain
    <g> is left where it starts: a figure is put together by its movements, and would fall apart without them."""
    svg = re.sub(r'<g><animateTransform attributeName="transform" type="(\w+)" values="([^;"]*)[^>]*/>', r'<g transform="\1(\2)">', svg)
    return re.sub(r"<animate(Transform)?\b[^>]*/>", "", svg)


def page(w, h, title, body, style="", defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
            f'<title>{esc(title)}</title><defs><style>{FONTS}'
            f'text{{font-family:Text,Georgia,serif;fill:{TEXT};font-variant-numeric:lining-nums}}.h{{font-family:Head,Georgia,serif}}.s{{fill:{SOFT}}}.l{{fill:{LIT}}}{style}</style>{defs}</defs>'
            f'{body}</svg>\n')


