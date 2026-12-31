"""Bring the cut-outs to the size they are used at (sprites/*.webp), with a thin light rim round the dark ones
so that their outline still reads on GitHub's dark theme.

Usage: python size.py <folder with the cut-out PNGs>
"""
import sys
from pathlib import Path

from PIL import Image, ImageFilter

# height, and whether it needs the rim
SIZES = {"man": (400, 1), "boulder": (420, 1), "hull": (491, 1), "oar": (491, 1), "sail": (491, 0), "child": (230, 1), "adult": (340, 1), "old": (290, 1), "thrower": (420, 1), "voyager": (560, 1),
         "hand": (560, 1), "apollo": (620, 0), "dionysus": (622, 0), "gear": (420, 0), "coin": (270, 0), "idol": (640, 0), "hammer": (560, 0),
         "cliff": (760, 1), "cliff2": (640, 1), "gazer": (330, 1), "iris": (520, 0)}
RIM = (139, 116, 232)

for name, (h, rim) in SIZES.items():
    if not (Path(sys.argv[1]) / f"{name}.png").exists():
        continue                                        # only some of the figures were cut again
    im = Image.open(Path(sys.argv[1]) / f"{name}.png").convert("RGBA")
    if rim:
        pad = 3
        im = im.resize((round(im.width * h / im.height) - 2 * pad, h - 2 * pad), Image.LANCZOS)
        full = Image.new("RGBA", (im.width + 2 * pad, h))
        full.paste(im, (pad, pad))
        edge = Image.new("RGBA", full.size, RIM)
        edge.putalpha(full.getchannel("A").filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(.7)).point(lambda v: min(255, int(v * 1.25))))
        im = Image.alpha_composite(edge, full)
    else:
        im = im.resize((round(im.width * h / im.height), h), Image.LANCZOS)
    im.save(Path(__file__).parent / "sprites" / f"{name}.webp", quality=86, method=6, alpha_quality=95)

# the candles of stats.py: one scale, on canvases of one size, with the tip of the wick in the middle of the top edge
if (Path(sys.argv[1]) / "candle1.png").exists():
    CW, CH, WIDE = 80, 480, 210                         # canvas, and how much of the sheet its width covers
    for k in range(1, 5):
        im = Image.open(Path(sys.argv[1]) / f"candle{k}.png").convert("RGBA")
        im = im.crop(im.getbbox())
        a = im.getchannel("A").crop((0, 0, im.width, 14)).point(lambda v: 255 * (v > 128)).getbbox()
        sheet = Image.new("RGBA", (WIDE, WIDE * CH // CW))
        sheet.paste(im, (WIDE // 2 - (a[0] + a[2]) // 2, 0))
        sheet.resize((CW, CH), Image.LANCZOS).save(Path(__file__).parent / "sprites" / f"candle{k}.webp", quality=86, method=6, alpha_quality=95)
    im = Image.open(Path(sys.argv[1]) / "stump.png").convert("RGBA")
    im = im.crop(im.getbbox())
    im.resize((90, round(90 * im.height / im.width)), Image.LANCZOS).save(Path(__file__).parent / "sprites" / "stump.webp", quality=86, method=6, alpha_quality=95)
    print("candles", [Image.open(Path(sys.argv[1]) / f"candle{k}.png").size for k in range(1, 5)], "stump", im.size)
