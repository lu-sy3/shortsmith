"""Procedural, dependency-light visuals: backgrounds and thumbnails.

No stock footage and no image API are required.  Each background is a seeded
gradient + glow + grain composition, so renders are reproducible.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .models import Script

FONT_CANDIDATES_BOLD = (
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/NotoSansSC-VF.ttf",
    "C:/Windows/Fonts/simhei.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)
FONT_CANDIDATES_REGULAR = (
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/NotoSansSC-VF.ttf",
    "C:/Windows/Fonts/simhei.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def find_font(bold: bool = True) -> str:
    env = os.environ.get("SHORTSMITH_FONT")
    if env and Path(env).exists():
        return env
    for candidate in FONT_CANDIDATES_BOLD if bold else FONT_CANDIDATES_REGULAR:
        if Path(candidate).exists():
            return candidate
    raise FileNotFoundError(
        "No usable font found. Set SHORTSMITH_FONT to a .ttf/.ttc path."
    )


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(find_font(bold=bold), size=size)


def _gradient(width: int, height: int, accent: tuple[int, int, int], seed: int) -> Image.Image:
    rng = np.random.default_rng(seed)
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    x = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :, None]
    top = np.array([18, 24, 45], dtype=np.float32)
    bottom = np.array([4, 6, 12], dtype=np.float32)
    base = top * (1.0 - y) + bottom * y
    base = np.broadcast_to(base, (height, width, 3)).copy()

    # Two soft accent glows, positioned differently per scene.
    ax = 0.78 if seed % 2 == 0 else 0.22
    ay = 0.22 if seed % 3 else 0.65
    gx = (x - ax) ** 2
    gy = (y - ay) ** 2
    glow = np.exp(-((gx + gy) / 0.055)).astype(np.float32)
    base += glow * np.array(accent, dtype=np.float32) * 0.16

    # Fine directional light streak.
    streak = np.exp(-(((x - 0.5) * 2.4) ** 2)) * np.exp(-((y - 0.1) ** 2) / 0.3)
    base += streak.astype(np.float32) * np.array(accent, dtype=np.float32) * 0.05

    # Film grain and vignette.
    noise = rng.normal(0.0, 2.4, size=(height, width, 1)).astype(np.float32)
    base += noise
    cx = (x - 0.5) ** 2
    cy = (y - 0.5) ** 2
    vignette = np.clip(1.25 - 1.8 * (cx + cy), 0.55, 1.0).astype(np.float32)
    base *= vignette
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), mode="RGB")


def _bottom_scrim(width: int, height: int) -> Image.Image:
    start = int(height * 0.46)
    arr = np.zeros((height, width, 4), dtype=np.uint8)
    y = np.arange(start, height, dtype=np.float32)
    t = (y - start) / max(1, height - start)
    alpha = np.clip(235 * (t ** 1.35), 0, 255).astype(np.uint8)
    arr[start:, :, 0] = 2
    arr[start:, :, 1] = 4
    arr[start:, :, 2] = 9
    arr[start:, :, 3] = alpha[:, None]
    return Image.fromarray(arr, mode="RGBA")


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    is_cjk = any("\u3400" <= ch <= "\u9fff" for ch in text)
    words = list(text) if is_cjk else text.split()
    joiner = "" if is_cjk else " "
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current}{joiner}{word}" if current else word
        if draw.textlength(candidate, font=font) <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def make_background(
    scene,
    index: int,
    total: int,
    title: str,
    out_path: str | Path,
    width: int = 1080,
    height: int = 1920,
    seed: int = 7,
) -> Path:
    out_path = Path(out_path)
    accent = hex_to_rgb(scene.accent)
    image = _gradient(width, height, accent, seed + index * 17)
    image = image.convert("RGBA")

    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    # Giant scene number, used as a graphic anchor rather than information.
    number_font = _font(int(height * 0.34), bold=True)
    number = f"{index + 1:02d}"
    draw.text(
        (width - 70, int(height * 0.10)),
        number,
        font=number_font,
        fill=(*accent, 30),
        anchor="ra",
        stroke_width=1,
        stroke_fill=(*accent, 46),
    )

    # Top rule. The scene label lives in the ASS layer, so the background does
    # not duplicate it (which used to collide on shorter frames).
    draw.line([(72, 124), (width - 72, 124)], fill=(*accent, 65), width=2)

    # Thin concentric rings for depth.
    ring_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ring_draw = ImageDraw.Draw(ring_layer)
    rscale = min(width / 1080, height / 1920)
    cx, cy = int(width * 0.83), int(height * 0.30)
    for radius, alpha in ((310, 26), (250, 35), (190, 24)):
        radius = int(radius * rscale)
        ring_draw.ellipse(
            [(cx - radius, cy - radius), (cx + radius, cy + radius)],
            outline=(*accent, alpha),
            width=max(1, int(2 * rscale)),
        )
    layer = Image.alpha_composite(layer, ring_layer)

    # Small registration marks.
    draw = ImageDraw.Draw(layer)
    for mx, my in ((72, 250), (width - 72, 250), (72, height - 300), (width - 72, height - 300)):
        draw.line([(mx - 10, my), (mx + 10, my)], fill=(255, 255, 255, 38), width=1)
        draw.line([(mx, my - 10), (mx, my + 10)], fill=(255, 255, 255, 38), width=1)

    # Vertical wordmark (rotated so it reads bottom-to-top on the left edge).
    rscale = min(width / 1080, height / 1920)
    mark_w, mark_h = max(200, int(430 * rscale)), max(20, int(44 * rscale))
    mark = Image.new("RGBA", (mark_w, mark_h), (0, 0, 0, 0))
    mark_draw = ImageDraw.Draw(mark)
    mark_draw.text(
        (0, 0),
        "SHORTSMITH / ORIGINAL",
        font=_font(max(10, int(27 * rscale)), bold=True),
        fill=(255, 255, 255, 55),
    )
    mark = mark.rotate(90, expand=True)
    layer.alpha_composite(mark, (max(12, int(34 * rscale)), int(height * 0.52)))

    # Optional large watermark title, very low contrast.
    if title:
        scale = height / 1920
        watermark_font = _font(max(16, int(50 * scale)), bold=True)
        wrapped = _wrap(draw, title[:36], watermark_font, width - 240)
        ty = int(height * 0.63)
        for line in wrapped[:2]:
            draw.text((72, ty), line, font=watermark_font, fill=(255, 255, 255, 34))
            ty += max(22, int(66 * scale))

    image = Image.alpha_composite(image, layer)
    image = Image.alpha_composite(image, _bottom_scrim(width, height))

    # Subtle blur on the scrim edge keeps the lower third clean.
    image = image.convert("RGB")
    image.save(out_path, quality=94, subsampling=1)
    return out_path


def make_thumbnail(
    script: Script,
    out_path: str | Path,
    width: int = 1080,
    height: int = 1920,
    hook_score: int | None = None,
    seed: int = 7,
) -> Path:
    out_path = Path(out_path)
    accent = hex_to_rgb(script.scenes[0].accent if script.scenes else "#FFD166")
    image = _gradient(width, height, accent, seed + 99).convert("RGBA")
    image = Image.alpha_composite(image, _bottom_scrim(width, height))
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Top badge. Dark fill + accent text stays readable after RGB conversion.
    badge_font = _font(30, bold=True)
    badge = "SHORTSMITH  /  FREE + OFFLINE"
    badge_w = int(draw.textlength(badge, font=badge_font)) + 44
    draw.rounded_rectangle(
        [(64, 88), (64 + badge_w, 148)],
        radius=30,
        fill=(9, 13, 24, 225),
        outline=(*accent, 150),
        width=2,
    )
    draw.text((86, 118), badge, font=badge_font, fill=(*accent, 245), anchor="lm")

    # Big scene number / visual anchor.
    draw.text(
        (width - 56, 210),
        "01",
        font=_font(int(height * 0.31), bold=True),
        fill=(*accent, 42),
        anchor="ra",
        stroke_width=1,
        stroke_fill=(*accent, 60),
    )

    title_font = _font(104, bold=True)
    title_lines = _wrap(draw, script.title, title_font, width - 130)
    y = 500
    for line in title_lines[:4]:
        draw.text((64, y), line, font=title_font, fill=(255, 255, 255, 255))
        y += 124

    # Accent bar.
    draw.rounded_rectangle([(64, y + 24), (64 + 172, y + 38)], radius=7, fill=(*accent, 255))
    y += 86

    hook_font = _font(48, bold=False)
    hook_lines = _wrap(draw, script.hook or script.scenes[0].text, hook_font, width - 140)
    for line in hook_lines[:5]:
        draw.text((64, y), line, font=hook_font, fill=(230, 236, 248, 240))
        y += 66

    if hook_score is not None:
        score_font = _font(34, bold=True)
        score_text = f"HOOK {hook_score}/100"
        score_w = int(draw.textlength(score_text, font=score_font)) + 42
        draw.rounded_rectangle(
            [(64, height - 260), (64 + score_w, height - 198)],
            radius=31,
            fill=(10, 14, 26, 220),
            outline=(*accent, 180),
            width=2,
        )
        draw.text((85, height - 229), score_text, font=score_font, fill=(*accent, 255), anchor="lm")

    draw.text(
        (width - 64, height - 96),
        "A SHORT BY SHORTSMITH",
        font=_font(26, bold=True),
        fill=(255, 255, 255, 130),
        anchor="ra",
    )

    # Composite the drawing layer before RGB conversion, otherwise PIL drops
    # alpha and every translucent element becomes opaque.
    image = Image.alpha_composite(image, overlay)

    # Soft top glow for separation from busy feed backgrounds.
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([(width - 500, -340), (width + 240, 420)], fill=(*accent, 28))
    glow = glow.filter(ImageFilter.GaussianBlur(90))
    image = Image.alpha_composite(image, glow)

    image.convert("RGB").save(out_path, quality=92, subsampling=1)
    return out_path
