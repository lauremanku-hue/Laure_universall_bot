import random
import uuid
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from flask import current_app

BACKGROUNDS = [
    (41, 128, 185),
    (39, 174, 96),
    (142, 68, 173),
    (211, 84, 0),
    (44, 62, 80),
]

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]


def _load_font(size: int):
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def create_text_sticker(text: str) -> Path:
    text = (text or "Laure").strip()[:120]
    size = (512, 512)
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    bg = random.choice(BACKGROUNDS)
    draw.rounded_rectangle([16, 16, 496, 496], radius=60, fill=(*bg, 255))

    font = _load_font(56)
    lines = _wrap(draw, text, font, 440)
    line_height = 68
    start_y = 256 - (len(lines) * line_height) // 2
    for i, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=font)
        x = 256 - (bbox[2] - bbox[0]) // 2
        draw.text((x, start_y + i * line_height), line, font=font, fill=(255, 255, 255, 255))

    out_dir = Path(current_app.config["STICKER_UPLOAD_DIR"])
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"sticker_{uuid.uuid4().hex[:10]}.png"
    image.save(out_path, "PNG")
    return out_path


def _wrap(draw, text: str, font, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or ["Laure"]
