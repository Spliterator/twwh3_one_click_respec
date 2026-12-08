"""Draw the launcher thumbnail (256x256 PNG) to assets/one_click_respec.png.

usage: make_thumbnail.py
"""

import math
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "assets", "one_click_respec.png")
S = 4  # supersample
W = 256 * S
GOLD = (222, 178, 92)
GOLD_DARK = (110, 76, 30)


def font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("georgiab.ttf", "timesbd.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def arrow_arc(
    d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, start: float, end: float
) -> None:
    d.arc((cx - r, cy - r, cx + r, cy + r), start, end, fill=GOLD, width=14 * S)
    a = math.radians(end)
    tip = (cx + r * math.cos(a), cy + r * math.sin(a))
    tangent = a + math.pi / 2
    normal = a
    size = 26 * S
    p1 = (tip[0] + size * math.cos(tangent), tip[1] + size * math.sin(tangent))
    p2 = (tip[0] - size * 0.7 * math.cos(normal), tip[1] - size * 0.7 * math.sin(normal))
    p3 = (tip[0] + size * 0.7 * math.cos(normal), tip[1] + size * 0.7 * math.sin(normal))
    d.polygon([p1, p2, p3], fill=GOLD)


def main() -> None:
    img = Image.new("RGB", (W, W), (24, 12, 10))
    d = ImageDraw.Draw(img)
    for i in range(60, 0, -1):
        r = W * 0.75 * i / 60
        c = int(70 * (1 - i / 60))
        d.ellipse(
            (W / 2 - r, W * 0.42 - r, W / 2 + r, W * 0.42 + r),
            fill=(24 + c, 12 + c // 4, 10 + c // 5),
        )
    d.rounded_rectangle(
        (6 * S, 6 * S, W - 6 * S, W - 6 * S), radius=24 * S, outline=GOLD_DARK, width=6 * S
    )
    cx, cy, r = W / 2, W * 0.40, 62 * S
    arrow_arc(d, cx, cy, r, 200, 340)
    arrow_arc(d, cx, cy, r, 20, 160)
    f = font(64 * S)
    d.text((cx, cy), "1", font=f, fill=GOLD, anchor="mm")
    f2 = font(30 * S)
    d.text((cx, W * 0.80), "RESPEC", font=f2, fill=GOLD, anchor="mm")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    img.resize((256, 256), Image.Resampling.LANCZOS).save(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
