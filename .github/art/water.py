"""Let water run down the whole README once, and write down when it reaches every point and how deep it stands there.

The water is a crowd of rivulets on a rough wall. A heavy one runs fast and a light one creeps; each sticks where the
wall holds it until enough has gathered behind it, then breaks loose; it bends with the wall, loses water to its trail,
runs faster where it is wet already, and grows when it runs into another. What is left between them closes slowly.

Everything that does not change with time is drawn here, so that the browser has little left to do. In ../scripts/water,
for the piece of the page under one image and the first and the second water (1, 2):
  <image>-1.webp        when the water gets there (red, between the times in water.json) and how much of it stays (blue)
  <image>-1-dark.webp   the water itself with its light and shade, for a dark page; -light for a white one
  <image>-lean.webp     how the surface leans, across in red and down in green: that bends what is seen through it
Usage: python water.py      after layout.mjs, and before every other script
"""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

HERE = Path(__file__).parent.parent / "scripts"
PAGE = json.loads((HERE / "page.json").read_text())
WIDE, CELL = 846, 2.0
AROUND = 10                     # every piece is a little larger than its image, so that the water has no edge there
SPEED, DT = 125, .04


def noise(rng, shape, size):
    """Smooth noise of about unit height, with hills of the given size in cells (down, across)."""
    a = nd.gaussian_filter(rng.standard_normal(shape), size, mode="reflect")
    return a / a.std()


def run(seed, high):
    rng = np.random.default_rng(seed)
    pad = 30
    gw, gh = int(WIDE / CELL) + 2 * pad, int(high / CELL) + 60
    bend = noise(rng, (gh, gw), (34, 14)) * .20 + noise(rng, (gh, gw), (8, 5)) * .17
    hold = noise(rng, (gh, gw), (5, 4)) * .6 + noise(rng, (gh, gw), (1.6, 1.6)) * .5
    when = np.full((gh, gw), np.inf)
    deep = np.zeros((gh, gw))
    X, Y, M, V, S = (np.zeros(0) for _ in range(5))            # place, water carried, speed, and how long it has been stuck
    yy, xx = np.mgrid[-16:17, -16:17]
    far2 = xx ** 2 + yy ** 2
    # the pouring comes in surges
    n = int(120 / DT)
    surge = 1 + .42 * noise(rng, (n,), 1.1 / DT) + .2 * noise(rng, (n,), .35 / DT)
    lead = np.cumsum(np.clip(surge, .25, 2.4)) * SPEED * DT
    for q in range(n):
        t, front = q * DT, lead[q]
        if front > high + 700:
            break
        born = rng.poisson((9 if t > .8 else 40) * DT * WIDE / 200)
        if born:
            X = np.append(X, rng.uniform(0, gw, born))
            Y = np.append(Y, np.maximum(rng.uniform(-420, -120, born) + front, -20) / CELL)
            M = np.append(M, np.minimum(rng.lognormal(1.5, .5, born), 13))
            V, S = np.append(V, np.full(born, SPEED * .8)), np.append(S, np.zeros(born))
        i, j = np.clip(Y.astype(int), 0, gh - 1), np.clip(X.astype(int), 0, gw - 1)
        below = np.clip(i + (M * .8).astype(int) + 2, 0, gh - 1)
        wet = when[below, j] < t
        ahead = Y * CELL - front
        want = SPEED * (M / 5.2) ** 1.25 * np.where(wet, 1.7, 1) * np.clip(1 - ahead / 620, .3, 1.7)
        stuck = ~wet & (hold[below, j] > .55 + M * .07) & (S < .25 + .9 * rng.random(len(X)))
        loose = ~wet & (S > .3) & ~stuck
        S = np.where(stuck, S + DT, np.where(loose, S - DT * 1.5, 0))
        want = np.where(stuck, want * .05, np.where(loose, want * 1.9, want))
        V += (want - V) * np.where(stuck, .5, .16)
        step = V * DT / CELL
        # downhill, bent by the wall, and drawn towards a neighbouring stream
        side = bend[i, j]
        l, r = (when[np.clip(i + 4, 0, gh - 1), np.clip(j + s * (M * 1.5 + 3).astype(int), 0, gw - 1)] < t for s in (-1, 1))
        side = side + .5 * (r & ~l) - .5 * (l & ~r)
        Y0, X0 = Y.copy(), X.copy()
        Y = Y + step
        X = X + step * np.clip(side, -.9, .9)
        M = np.where(wet, M + .0045 * step, M - .0052 * step * M ** .7)
        M = np.minimum(M, 14)
        # stamp the round head along the way it went
        for a in range(len(X)):
            m = max(M[a], 1.4)
            for u in np.arange(0, max(step[a], .01), max(m * .25, .7)):
                w = u / max(step[a], .01)
                cy, cx = int(round(Y0[a] + (Y[a] - Y0[a]) * w)), int(round(X0[a] + (X[a] - X0[a]) * w))
                if not (16 <= cy < gh - 17 and 16 <= cx < gw - 17):
                    cy, cx = min(max(cy, 16), gh - 18), min(max(cx, 16), gw - 18)
                    if Y0[a] < -4 or Y0[a] > gh:
                        continue
                box = (slice(cy - 16, cy + 17), slice(cx - 16, cx + 17))
                inside = far2 <= m * m
                part = when[box]
                part[inside & (part > t + w * DT)] = t + w * DT
                d = deep[box]
                np.maximum(d, np.where(inside, np.sqrt(np.maximum(m * m - far2, 0)), 0), out=d)
        # two that meet are one
        order = np.lexsort((X, (Y / 7).astype(int)))
        dead = np.zeros(len(X), bool)
        for a, b in zip(order, order[1:]):
            if not dead[a] and abs(X[a] - X[b]) < (M[a] + M[b]) * .55 and abs(Y[a] - Y[b]) < 9:
                big, small = (a, b) if M[a] > M[b] else (b, a)
                M[big] = min((M[big] ** 3 + M[small] ** 3) ** (1 / 3), 14)
                dead[small] = True
        keep = ~dead & (M > 1.3) & (Y < gh + 10)
        X, Y, M, V, S = X[keep], Y[keep], M[keep], V[keep], S[keep]
    # what stayed dry closes from the sides, faster where the wall is smooth
    late = np.interp(np.arange(gh) * CELL + 520, lead, np.arange(n) * DT)[:, None] + .5 * noise(rng, (gh, gw), (14, 9))
    when = np.minimum(when, late)
    pace = 17 / CELL * np.exp(-.35 * hold)                      # cells a second
    ids = np.arange(gh * gw).reshape(gh, gw)
    src, dst, cost = [], [], []
    for dy, dx, f in ((0, 1, 1), (0, -1, 1), (1, 0, 2.6), (-1, 0, .35), (1, 1, 1.5), (1, -1, 1.5), (-1, 1, .5), (-1, -1, .5)):
        a = ids[max(-dy, 0):gh - max(dy, 0), max(-dx, 0):gw - max(dx, 0)].ravel()
        b = ids[max(dy, 0):gh + min(dy, 0) or None, max(dx, 0):gw + min(dx, 0) or None].ravel()
        src.append(a), dst.append(b), cost.append(math.hypot(dy, dx) / (f * pace.ravel()[b]))
    # one extra node from which every point is reached at the moment a rivulet gets there
    src.append(np.full(gh * gw, gh * gw)), dst.append(ids.ravel()), cost.append(when.ravel() + 1)
    g = coo_matrix((np.concatenate(cost), (np.concatenate(src), np.concatenate(dst))), shape=(gh * gw + 1,) * 2).tocsr()
    when = dijkstra(g, indices=gh * gw)[:-1].reshape(gh, gw) - 1
    when = nd.gaussian_filter(nd.median_filter(when, 3), .6)
    deep = nd.gaussian_filter(deep, 1.8) / 15 + .035 * noise(rng, (gh, gw), (10, 3)) + .025 * noise(rng, (gh, gw), (4, 2))
    return when[:, pad:gw - pad], np.clip(deep, 0, 1)[:, pad:gw - pad]


def shine(deep):
    """The lean of the surface and the light on it."""
    h = nd.gaussian_filter(deep, 1.3) * 11
    gy, gx = np.gradient(h)
    k = 1 / np.sqrt(gx ** 2 + gy ** 2 + 1)
    light = np.zeros_like(h)
    # a window high on the left, a paler one on the right, both mirrored in the water
    for (x, y, z), sharp, much in (((-.42, -.62, 1.35), 46, 1.15), ((.62, -.2, 1.1), 30, .38)):
        q = math.sqrt(x * x + y * y + z * z)
        light += much * np.clip((-gx * x - gy * y + z) * k / q, 0, 1) ** sharp
    flat = 1.15 * (1.35 / math.sqrt(.42 ** 2 + .62 ** 2 + 1.35 ** 2)) ** 46 + .38 * (1.1 / math.sqrt(.62 ** 2 + .2 ** 2 + 1.1 ** 2)) ** 30
    return np.clip(.5 + gx * .42, 0, 1), np.clip(.5 + gy * .42, 0, 1), np.clip((light - flat * 1.25) * 1.7, 0, 1)


GLASS = np.array([[int(c[k:k + 2], 16) / 255 for k in (0, 2, 4)] for c in ("2fd9cf", "3b6df0", "8a3fe0", "e03fb4", "ffb52e", "ffd76a", "2fd9cf")])


def skin(h, light, across, second, white):
    """The water as a picture with alpha. h: how deep, light: what it throws back, across: 0..1 over the page."""
    h = nd.gaussian_filter(h, .8)
    gy, gx = np.gradient(h * 9 / CELL)
    lit = .7071 * (.4056 * gx + .579 * gy + .7071) / np.sqrt(gx ** 2 + gy ** 2 + 1)
    if second:
        body, much = np.dstack([np.interp(across, np.linspace(0, 1, 7), GLASS[:, c]) for c in range(3)]), .62
    else:
        body, much = np.array((.5, .76, .92) if white else (.72, .84, .93)), .5 if white else .2
    shadow = nd.shift(h, (1.5, .75), order=1)
    layers = [((.12, .3, .5) if white else (.03, .02, .08), shadow * (.26 if white else .55)), (body, h * much),
              ((.06, .26, .5) if white else (.04, .03, .12), np.clip(.62 - 1.3 * lit if white else .7 - 1.5 * lit, 0, 1) * h), ((1, 1, 1), light)]
    rgb, alpha = np.zeros((*h.shape, 3)), np.zeros(h.shape)
    for colour, a in layers:
        rgb, alpha = np.asarray(colour) * a[..., None] + rgb * (1 - a[..., None]), a + alpha * (1 - a)
    return np.dstack([rgb / np.maximum(alpha, 1e-3)[..., None], alpha])


def picture(a, path, **how):
    Image.fromarray((np.clip(a, 0, 1) * 255).round().astype("uint8")).save(path, method=6, **how)


def main():
    high = max(y + w * 1.02 for _, y, w in PAGE.values()) + 40
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(2) as pool:
        (one, deep), (two, deep2) = pool.map(run, (4, 19), (high, high))
    out = HERE / "water"
    out.mkdir(exist_ok=True)
    for old in out.glob("*.webp"):
        old.unlink()
    both = np.maximum(deep, deep2 * .6)
    leans = shine(both)
    info, rng = {}, np.random.default_rng(1)
    sizes = json.loads((HERE / "sizes.json").read_text())
    for name, (x, y, w) in PAGE.items():
        h = w * sizes[name][1] / sizes[name][0]
        x, y, w, h = x - AROUND, y - AROUND, w + 2 * AROUND, h + 2 * AROUND
        nx, ny = max(round(w / CELL), 40), max(round(h / CELL), 20)
        at = np.meshgrid((y + (np.arange(ny) + .5) * h / ny) / CELL - .5, (x + (np.arange(nx) + .5) * w / nx) / CELL - .5, indexing="ij")
        cut = [nd.map_coordinates(a, at, order=1, mode="nearest") for a in (one, two, both)]
        side = [nd.map_coordinates(a, at, order=1, mode="nearest") for a in leans]
        # the water thins out towards the edges of the image, so that they do not show; not where the next image goes on
        px, py = at[1] * CELL + CELL / 2 - x - AROUND, at[0] * CELL + CELL / 2 - y - AROUND
        iw, ih = w - 2 * AROUND, h - 2 * AROUND
        soft = lambda d, room: (lambda q: q * q * (3 - 2 * q))(np.clip(d / min(room, .16 * min(iw, ih)), 0, 1))
        beside = [n for n, (a, b, c) in PAGE.items() if n != name and abs(b - y - AROUND) < 5 and iw > 200]
        left = any(PAGE[n][0] < x for n in beside)
        right = any(PAGE[n][0] > x + AROUND for n in beside)
        fade = soft(py, 34) * soft(ih - py, 34) * (1 if left else soft(px, 60)) * (1 if right else soft(iw - px, 60))
        cut[2] = (.12 + .88 * cut[2]) * fade
        spans = [(float(c.min()) - .05, float(c.max()) + .05) for c in cut[:2]]
        across = (at[1] + .5) * CELL / WIDE
        for n, (c, (a, b)) in enumerate(zip(cut, spans), 1):
            when = (c - a) / (b - a) + rng.uniform(-.5, .5, c.shape) / 255
            # how much stays need not be exact, and few steps of it pack far better
            picture(np.dstack([when, when * 0, np.round(cut[2] * 24) / 24]), out / f"{name}-{n}.webp", lossless=True)
            for page in ("dark", "light"):
                picture(skin(cut[2], side[2] * fade, across, n == 2, page == "light"), out / f"{name}-{n}-{page}.webp", quality=60, alpha_quality=55)
        lean = [.5 + (v - .5) * fade for v in side[:2]]
        picture(np.dstack([*lean, lean[0] * 0]), out / f"{name}-lean.webp", quality=80)
        info[name] = [round(v, 3) for s in spans for v in s]
    (out / "water.json").write_text("{\n" + ",\n".join(f'  "{k}": {json.dumps(v)}' for k, v in info.items()) + "\n}\n")
    print("the first water needs", round(float(one.max()), 1), "s, the second", round(float(two.max()), 1), "s;", sum(p.stat().st_size for p in out.glob("*.webp")) // 1024, "KB")



if __name__ == "__main__":
    main()

