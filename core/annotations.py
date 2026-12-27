"""
Non-destructive annotation rendering for slides.
All coordinates are normalized (0.0 .. 1.0) relative to slide width/height
so annotations stay aligned across thumbnail, editor, preview, and PDF export.
"""
import math
import os
from typing import Dict, Any, List, Tuple
from PIL import Image, ImageDraw, ImageFont, ImageOps


def _load_font(size_px: int) -> ImageFont.ImageFont:
    size_px = max(8, int(size_px))
    for font_name in ("segoeui.ttf", "segoeuib.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(font_name, size_px)
        except OSError:
            continue
    return ImageFont.load_default()


def _hex_to_rgba(color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    c = (color or "#2563EB").lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    try:
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha)
    except Exception:
        return (37, 99, 235, alpha)


def render_slide_with_annotations(img: Image.Image, annotations: List[Dict[str, Any]]) -> Image.Image:
    """Returns a new RGB PIL Image with all annotations composited onto it."""
    if not annotations:
        return img

    base = img.convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    w, h = base.size

    for ann in annotations:
        kind = ann.get("type", "text")
        x1 = float(ann.get("x", 0.1)) * w
        y1 = float(ann.get("y", 0.1)) * h
        x2 = float(ann.get("x2", ann.get("x", 0.1) + ann.get("w", 0.25))) * w
        y2 = float(ann.get("y2", ann.get("y", 0.1) + ann.get("h", 0.12))) * h
        color = ann.get("color", "#2563EB")

        if kind == "highlight":
            rx1, rx2 = sorted((x1, x2))
            ry1, ry2 = sorted((y1, y2))
            fill = _hex_to_rgba(color, int(ann.get("alpha", 95)))
            draw.rounded_rectangle([rx1, ry1, rx2, ry2], radius=max(4, int(min(w, h) * 0.008)), fill=fill)

        elif kind == "rect":
            rx1, rx2 = sorted((x1, x2))
            ry1, ry2 = sorted((y1, y2))
            stroke_w = max(2, int(round(ann.get("stroke", 3) * (min(w, h) / 720.0))))
            draw.rounded_rectangle(
                [rx1, ry1, rx2, ry2],
                radius=max(4, int(min(w, h) * 0.008)),
                outline=_hex_to_rgba(color, 255),
                width=stroke_w,
            )

        elif kind == "arrow":
            stroke_w = max(2, int(round(ann.get("stroke", 4) * (min(w, h) / 720.0))))
            rgba = _hex_to_rgba(color, 255)
            draw.line([(x1, y1), (x2, y2)], fill=rgba, width=stroke_w)
            angle = math.atan2(y2 - y1, x2 - x1)
            head_len = max(12.0, stroke_w * 4.5)
            left_x = x2 - head_len * math.cos(angle - math.pi / 6)
            left_y = y2 - head_len * math.sin(angle - math.pi / 6)
            right_x = x2 - head_len * math.cos(angle + math.pi / 6)
            right_y = y2 - head_len * math.sin(angle + math.pi / 6)
            draw.polygon([(x2, y2), (left_x, left_y), (right_x, right_y)], fill=rgba)

        elif kind == "image":
            img_path = ann.get("path", "")
            if img_path and os.path.isfile(img_path):
                try:
                    rx1, rx2 = sorted((x1, x2))
                    ry1, ry2 = sorted((y1, y2))
                    tw = max(4, int(rx2 - rx1))
                    th = max(4, int(ry2 - ry1))
                    with Image.open(img_path) as raw_sticker:
                        sticker = ImageOps.exif_transpose(raw_sticker).convert("RGBA")
                    sticker.thumbnail((tw, th), Image.Resampling.LANCZOS)
                    px = int(rx1 + (tw - sticker.width) // 2)
                    py = int(ry1 + (th - sticker.height) // 2)
                    overlay.alpha_composite(sticker, (max(0, px), max(0, py)))
                except Exception:
                    pass

        elif kind == "text":
            text = str(ann.get("text", "")).strip()
            if not text:
                continue
            rel_size = float(ann.get("font_size", 28))
            font_px = max(10, int(round(rel_size * (h / 720.0))))
            font = _load_font(font_px)
            try:
                bbox = draw.multiline_textbbox((x1, y1), text, font=font, spacing=4)
            except AttributeError:
                bbox = (x1, y1, x1 + font_px * len(text) * 0.6, y1 + font_px * 1.4)

            if ann.get("bg_fill", True):
                pad = max(4, int(font_px * 0.28))
                bg_color = ann.get("bg_color", "#FFFFFF")
                bg_alpha = int(ann.get("bg_alpha", 225))
                draw.rounded_rectangle(
                    [bbox[0] - pad, bbox[1] - pad, bbox[2] + pad, bbox[3] + pad],
                    radius=max(4, pad),
                    fill=_hex_to_rgba(bg_color, bg_alpha),
                    outline=_hex_to_rgba(color, 180),
                    width=max(1, int(font_px * 0.06)),
                )
            draw.multiline_text((x1, y1), text, fill=_hex_to_rgba(color, 255), font=font, spacing=4)

    return Image.alpha_composite(base, overlay).convert("RGB")
