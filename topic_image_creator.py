from io import BytesIO
import hashlib
import math
import os
from typing import Callable

from PIL import Image, ImageDraw, ImageFont
import requests


def _parse_aspect_size(aspect_ratio: str) -> tuple[int, int]:
    mapping = {
        "9:16": (1080, 1920),
        "1:1": (1080, 1080),
        "4:5": (1080, 1350),
        "16:9": (1920, 1080),
    }
    return mapping.get(aspect_ratio, (1080, 1920))


def _generate_via_gemini_api(prompt: str, api_key: str) -> bytes | None:
    """Calls Gemini image generation endpoint if an API key is provided."""
    if not api_key.strip():
        return None

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash-image:generateContent?key={api_key.strip()}"
    )
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt}
                ]
            }
        ],
        "generationConfig": {
            "responseModalities": ["IMAGE"]
        },
    }
    try:
        resp = requests.post(url, json=payload, timeout=45)
        if resp.status_code != 200:
            return None
        data = resp.json()
        for cand in data.get("candidates", []):
            for part in cand.get("content", {}).get("parts", []):
                inline = part.get("inlineData") or part.get("inline_data")
                if isinstance(inline, dict) and inline.get("data"):
                    import base64

                    return base64.b64decode(inline["data"])
    except Exception:
        return None
    return None


def _render_topic_visual_card(topic: str, style_label: str, aspect_ratio: str) -> bytes:
    """Fallback visual renderer when no external image API key is configured."""
    width, height = _parse_aspect_size(aspect_ratio)
    digest = hashlib.sha256(f"{topic}|{style_label}".encode("utf-8")).digest()

    c1 = (20 + digest[0] % 90, 25 + digest[1] % 90, 55 + digest[2] % 120)
    c2 = (120 + digest[3] % 110, 35 + digest[4] % 95, 70 + digest[5] % 130)

    img = Image.new("RGB", (width, height), c1)
    draw = ImageDraw.Draw(img)

    # Diagonal gradient bands
    steps = 36
    for i in range(steps):
        t = i / max(steps - 1, 1)
        r = int(c1[0] * (1 - t) + c2[0] * t)
        g = int(c1[1] * (1 - t) + c2[1] * t)
        b = int(c1[2] * (1 - t) + c2[2] * t)
        y0 = int((height / steps) * i)
        y1 = int((height / steps) * (i + 1)) + 1
        draw.rectangle((0, y0, width, y1), fill=(r, g, b))

    # Decorative geometric rings
    cx, cy = width // 2, int(height * 0.44)
    for idx, rad in enumerate([min(width, height) // 3, min(width, height) // 4, min(width, height) // 6]):
        ring_col = (
            min(255, c2[0] + idx * 20),
            min(255, c2[1] + idx * 25),
            min(255, c2[2] + idx * 20),
        )
        draw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), outline=ring_col, width=5)

    # Center badge + topic text
    box_w = int(width * 0.80)
    box_h = 220
    bx0 = (width - box_w) // 2
    by0 = int(height * 0.66)
    draw.rounded_rectangle((bx0, by0, bx0 + box_w, by0 + box_h), radius=28, fill=(15, 23, 42), outline=(255, 255, 255), width=3)

    font = ImageFont.load_default()
    title_txt = topic.strip()[:36] or "Topic Visual"
    sub_txt = f"Style: {style_label}"

    for txt, y_pos, scale in ((title_txt, by0 + 48, 3), (sub_txt, by0 + 135, 2)):
        bbox = draw.textbbox((0, 0), txt, font=font)
        tw = max(bbox[2] - bbox[0], 10)
        th = max(bbox[3] - bbox[1], 10)
        t_layer = Image.new("RGBA", (tw + 8, th + 6), (0, 0, 0, 0))
        ImageDraw.Draw(t_layer).text((4, 3), txt, fill=(255, 255, 255, 255), font=font)
        scaled = t_layer.resize((tw * scale, th * scale), Image.Resampling.NEAREST)
        img.paste(scaled, ((width - scaled.width) // 2, y_pos), scaled)

    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def create_image_for_topic(
    topic: str,
    style_label: str = "Cinematic Visual",
    aspect_ratio: str = "9:16",
    api_key: str | None = None,
    progress_callback: Callable[[float, str], None] | None = None,
) -> tuple[bytes, str]:
    """Creates an image for any topic using Gemini API if available, else local visual card."""
    if progress_callback:
        progress_callback(0.2, "Preparing topic image prompt...")

    clean_topic = " ".join(topic.strip().split())
    prompt = f"{style_label} image for topic: {clean_topic}. High detail, clean composition, aspect ratio {aspect_ratio}."
    effective_key = (api_key or os.getenv("GEMINI_API_KEY") or "").strip()

    if progress_callback:
        progress_callback(0.55, "Generating image...")

    ai_bytes = _generate_via_gemini_api(prompt, effective_key)
    if ai_bytes:
        if progress_callback:
            progress_callback(1.0, "Generated via Gemini Image API")
        return ai_bytes, "Generated via Gemini Image API"

    fallback_bytes = _render_topic_visual_card(clean_topic, style_label, aspect_ratio)
    if progress_callback:
        progress_callback(1.0, "Generated local visual card (no API key / API unavailable)")
    return fallback_bytes, "Generated local visual card (add GEMINI_API_KEY for AI image generation)"