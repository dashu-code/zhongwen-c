# -*- coding: utf-8 -*-
"""生成应用图标：陶土色圆角方块 + 米色 C。"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIZE = 256
CREAM = (247, 244, 237, 255)
ACCENT = (217, 119, 87, 255)


def _font(size: int) -> ImageFont.FreeTypeFont:
    for name in ("georgiab.ttf", "georgia.ttf", "timesbd.ttf", "arialbd.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
draw = ImageDraw.Draw(image)
draw.rounded_rectangle([6, 6, SIZE - 6, SIZE - 6], radius=56, fill=ACCENT)

font = _font(172)
bbox = draw.textbbox((0, 0), "C", font=font)
width = bbox[2] - bbox[0]
height = bbox[3] - bbox[1]
draw.text(
    ((SIZE - width) / 2 - bbox[0], (SIZE - height) / 2 - bbox[1] - 4),
    "C",
    font=font,
    fill=CREAM,
)

assets = Path(__file__).resolve().parents[1] / "assets"
assets.mkdir(exist_ok=True)
image.save(assets / "icon.png")
image.save(
    assets / "icon.ico",
    sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
)
print("已生成", assets / "icon.ico")
