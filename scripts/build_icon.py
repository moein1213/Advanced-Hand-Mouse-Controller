"""Generate multi-resolution Windows ICO and PNG icons for Advanced Hand Mouse Controller."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
DOCS_IMAGES_DIR = ROOT / "docs" / "images"


def _rounded_mask(size: int, margin: int, radius: int) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((margin, margin, size - margin, size - margin), radius=radius, fill=255)
    return mask


def _draw_background(size: int) -> Image.Image:
    base = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gradient = Image.new("RGBA", (size, size), (15, 110, 101, 255))
    draw = ImageDraw.Draw(gradient)
    top_rgb = (18, 128, 117)
    bottom_rgb = (9, 72, 68)
    for y in range(size):
        ratio = y / max(1, size - 1)
        red = int(top_rgb[0] + (bottom_rgb[0] - top_rgb[0]) * ratio)
        green = int(top_rgb[1] + (bottom_rgb[1] - top_rgb[1]) * ratio)
        blue = int(top_rgb[2] + (bottom_rgb[2] - top_rgb[2]) * ratio)
        draw.line([(0, y), (size, y)], fill=(red, green, blue, 255))
    margin = int(size * 0.04)
    mask = _rounded_mask(size, margin, int(size * 0.22))
    base.paste(gradient, (0, 0), mask)
    return base


def _draw_hand_skeleton(draw: ImageDraw.ImageDraw, size: int) -> None:
    wrist = (size * 0.36, size * 0.72)
    knuckles = [
        (size * 0.22, size * 0.56),
        (size * 0.31, size * 0.44),
        (size * 0.39, size * 0.41),
        (size * 0.47, size * 0.45),
        (size * 0.55, size * 0.52),
    ]
    tips = [
        (size * 0.16, size * 0.46),
        (size * 0.29, size * 0.23),
        (size * 0.41, size * 0.19),
        (size * 0.52, size * 0.26),
        (size * 0.62, size * 0.37),
    ]
    stroke = max(4, int(size * 0.022))
    bone_color = (153, 246, 228, 225)
    for knuckle, tip in zip(knuckles, tips):
        draw.line([wrist, knuckle, tip], fill=bone_color, width=stroke, joint="curve")
    draw.line([knuckles[1], knuckles[2], knuckles[3], knuckles[4]], fill=bone_color, width=max(3, stroke - 4))
    for cx, cy in (wrist, *knuckles):
        r = size * 0.022
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(204, 251, 241, 255))
    for idx, (cx, cy) in enumerate(tips):
        r = size * (0.036 if idx == 1 else 0.028)
        fill = (255, 255, 255, 255) if idx == 1 else (204, 251, 241, 255)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill)


def _draw_cursor(draw: ImageDraw.ImageDraw, size: int) -> None:
    cursor_poly = [
        (size * 0.53, size * 0.44),
        (size * 0.53, size * 0.80),
        (size * 0.63, size * 0.70),
        (size * 0.71, size * 0.85),
        (size * 0.79, size * 0.81),
        (size * 0.71, size * 0.66),
        (size * 0.84, size * 0.66),
    ]
    offset = size * 0.012
    shadow_poly = [(x + offset, y + offset * 1.4) for x, y in cursor_poly]
    draw.polygon(shadow_poly, fill=(5, 38, 35, 165))
    draw.polygon(cursor_poly, fill=(255, 255, 255, 255))


def build_icons() -> tuple[Path, Path]:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    master = _draw_background(1024)
    draw = ImageDraw.Draw(master)
    _draw_hand_skeleton(draw, 1024)
    _draw_cursor(draw, 1024)
    png_path = DOCS_IMAGES_DIR / "app_icon.png"
    ico_path = ASSETS_DIR / "app.ico"
    master.resize((256, 256), Image.Resampling.LANCZOS).save(png_path, format="PNG")
    master.save(
        ico_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    return ico_path, png_path


if __name__ == "__main__":
    ico, png = build_icons()
    print(f"Generated {ico} and {png}")
