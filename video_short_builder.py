from io import BytesIO
import math
from pathlib import Path
import tempfile
from typing import Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

try:
    import imageio.v2 as imageio

    HAS_IMAGEIO = True
except Exception:
    imageio = None
    HAS_IMAGEIO = False


def _make_circle_portrait(raw_bytes: bytes, diameter: int) -> Image.Image:
    """Crops a portrait with upper-face focus and applies a clean circular alpha mask."""
    with Image.open(BytesIO(raw_bytes)) as im:
        fitted = ImageOps.fit(
            im.convert("RGB"),
            (diameter, diameter),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.22),
        )
    mask = Image.new("L", (diameter, diameter), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, diameter - 1, diameter - 1), fill=255)

    out = Image.new("RGBA", (diameter, diameter), (0, 0, 0, 0))
    out.paste(fitted, (0, 0), mask)

    ring_draw = ImageDraw.Draw(out)
    ring_draw.ellipse((2, 2, diameter - 3, diameter - 3), outline=(255, 255, 255, 220), width=4)
    return out


def _make_logo_badge(raw_bytes: bytes, size: int) -> Image.Image:
    with Image.open(BytesIO(raw_bytes)) as im:
        fitted = ImageOps.contain(im.convert("RGBA"), (size, size), method=Image.Resampling.LANCZOS)
    badge = Image.new("RGBA", (size, size), (255, 255, 255, 235))
    ox = (size - fitted.width) // 2
    oy = (size - fitted.height) // 2
    alpha = fitted.split()[-1] if "A" in fitted.mode else None
    badge.paste(fitted, (ox, oy), mask=alpha)
    return badge


def _ease_out_back(t: float) -> float:
    """Overshoot pop-in curve for t in [0, 1]."""
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def _base_split_canvas(width: int, height: int, side_label: str, logo_img: Image.Image | None) -> Image.Image:
    """Creates a clean 9:16 split-screen background with left/right halves and top emblem."""
    canvas = Image.new("RGB", (width, height), (15, 23, 42))
    half_w = width // 2

    left_col = Image.new("RGB", (half_w, height), (185, 28, 28))
    right_col = Image.new("RGB", (width - half_w, height), (29, 78, 216))

    # Subtle vertical gradient sheen
    for y in range(0, height, 4):
        shade = int(18 * math.sin((y / height) * math.pi))
        r_l = max(0, min(255, 185 + shade))
        b_r = max(0, min(255, 216 + shade))
        ImageDraw.Draw(left_col).rectangle((0, y, half_w, y + 3), fill=(r_l, 26, 32))
        ImageDraw.Draw(right_col).rectangle((0, y, width - half_w, y + 3), fill=(24, 68, b_r))

    canvas.paste(left_col, (0, 0))
    canvas.paste(right_col, (half_w, 0))

    draw = ImageDraw.Draw(canvas)
    draw.rectangle((half_w - 3, 0, half_w + 3, height), fill=(255, 255, 255))

    if logo_img is not None:
        lx = (half_w - logo_img.width) // 2 if side_label.lower() == "left" else half_w + ((width - half_w - logo_img.width) // 2)
        ly = 84
        shadow = Image.new("RGBA", (logo_img.width + 16, logo_img.height + 16), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle((8, 8, logo_img.width + 8, logo_img.height + 8), radius=24, fill=(0, 0, 0, 110))
        shadow = shadow.filter(ImageFilter.GaussianBlur(6))
        canvas_rgba = canvas.convert("RGBA")
        canvas_rgba.paste(shadow, (lx - 8, ly - 8), shadow)
        canvas_rgba.paste(logo_img, (lx, ly), logo_img)
        canvas = canvas_rgba.convert("RGB")

    return canvas


def build_split_screen_short_mp4(
    previews: list[tuple[str, bytes]],
    side_label: str = "Left",
    duration_sec: int = 24,
    fps: int = 24,
    progress_callback: Callable[[float, str], None] | None = None,
) -> tuple[bytes | None, str]:
    """
    Renders a 9:16 (1080x1920) Split-Screen MP4 video from the downloaded logo and player portraits
    with sequential circular pop-in animation.
    """
    if not HAS_IMAGEIO or imageio is None:
        return None, "imageio / imageio-ffmpeg is not installed in the environment."

    width, height = 1080, 1920
    total_frames = max(int(duration_sec * fps), fps * 4)

    logo_bytes: bytes | None = None
    portrait_list: list[tuple[str, bytes]] = []

    for fname, img_bytes in previews:
        if fname.lower().endswith(".png") and logo_bytes is None:
            logo_bytes = img_bytes
        else:
            portrait_list.append((fname, img_bytes))

    if not portrait_list:
        return None, "No player portraits available to build the 9:16 Short video."

    logo_badge = _make_logo_badge(logo_bytes, 164) if logo_bytes else None
    base_bg = _base_split_canvas(width, height, side_label, logo_badge)

    # Arrange circular portraits in two columns (left & right of the split line)
    circle_size = 220
    circles = [_make_circle_portrait(b, circle_size) for _, b in portrait_list]

    slots: list[tuple[int, int]] = []
    half_w = width // 2
    start_y = 310
    step_y = 255
    max_per_col = max(1, (height - start_y - 120) // step_y)

    for idx in range(len(circles)):
        col_idx = (idx // max_per_col) % 2
        row_idx = idx % max_per_col
        cx = ((half_w - circle_size) // 2) if col_idx == 0 else (half_w + ((width - half_w - circle_size) // 2))
        cy = start_y + row_idx * step_y
        slots.append((cx, cy))

    # Each portrait pops in across its time window and stays visible
    pop_frames = max(int(0.45 * fps), 6)
    usable_span = max(total_frames - pop_frames - int(0.6 * fps), len(circles))
    interval = max(usable_span / max(len(circles), 1), 1.0)
    appear_at = [int(i * interval) for i in range(len(circles))]

    with tempfile.TemporaryDirectory() as tmp_dir:
        out_path = Path(tmp_dir) / "split_screen_short_9x16.mp4"
        writer = imageio.get_writer(
            str(out_path),
            fps=fps,
            codec="libx264",
            quality=7,
            macro_block_size=None,
        )
        try:
            for f_idx in range(total_frames):
                frame = base_bg.copy().convert("RGBA")

                for p_idx, (c_img, (tx, ty)) in enumerate(zip(circles, slots)):
                    start_f = appear_at[p_idx]
                    if f_idx < start_f:
                        continue

                    elapsed = f_idx - start_f
                    if elapsed < pop_frames:
                        scale = max(0.08, _ease_out_back(elapsed / pop_frames))
                    else:
                        # Subtle idle micro-pulse
                        idle_t = (f_idx - (start_f + pop_frames)) / max(fps, 1)
                        scale = 1.0 + 0.02 * math.sin(idle_t * 2.4 + p_idx)

                    new_w = max(16, int(circle_size * scale))
                    new_h = max(16, int(circle_size * scale))
                    scaled = c_img.resize((new_w, new_h), Image.Resampling.BICUBIC)

                    center_x = tx + circle_size // 2
                    center_y = ty + circle_size // 2
                    px = center_x - new_w // 2
                    py = center_y - new_h // 2

                    frame.paste(scaled, (px, py), scaled)

                writer.append_data(np.asarray(frame.convert("RGB")))

                if progress_callback and f_idx % max(fps // 2, 1) == 0:
                    progress_callback(min(0.96, (f_idx + 1) / total_frames), f"Rendering 9:16 MP4 ({int(((f_idx + 1) / total_frames) * 100)}%)...")
        finally:
            writer.close()

        mp4_bytes = out_path.read_bytes()

    if progress_callback:
        progress_callback(1.0, "9:16 MP4 Short ready")

    return mp4_bytes, "OK"