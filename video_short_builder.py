from io import BytesIO
import math
from pathlib import Path
import subprocess
import tempfile
import urllib.parse
import wave
from typing import Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
import requests

try:
    import imageio.v2 as imageio
    import imageio_ffmpeg

    HAS_IMAGEIO = True
except Exception:
    imageio = None
    imageio_ffmpeg = None
    HAS_IMAGEIO = False


def _parse_topic_sides(topic: str) -> tuple[str, str]:
    cleaned = " ".join(topic.strip().split())
    if not cleaned:
        return "Side A", "Side B"
    for sep in (" vs ", " VS ", " vs. ", " versus "):
        if sep in cleaned:
            left_part, right_part = cleaned.split(sep, 1)
            return left_part.strip() or "Side A", right_part.strip() or "Side B"
    return cleaned, "Rivals"


def _fetch_topic_portraits(topic: str, count: int = 8) -> list[tuple[str, bytes]]:
    """Fetches real portraits from Wikipedia search results matching the topic."""
    queries = [
        f"{topic} football players",
        f"{topic} footballers",
        topic,
    ]
    found: list[tuple[str, bytes]] = []
    seen_titles: set[str] = set()
    headers = {"User-Agent": "HamzixTechVideoStudio/1.0 (hamza@hamzixtech.local)"}

    for q in queries:
        if len(found) >= count:
            break
        try:
            resp = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": q,
                    "gsrlimit": count + 4,
                    "prop": "pageimages",
                    "piprop": "thumbnail",
                    "pithumbsize": 600,
                    "format": "json",
                },
                headers=headers,
                timeout=12,
            )
            if resp.status_code != 200:
                continue
            pages = resp.json().get("query", {}).get("pages", {})
            for page in pages.values():
                if len(found) >= count:
                    break
                title = page.get("title", "")
                if not title or title in seen_titles:
                    continue
                low_t = title.lower()
                if any(bad in low_t for bad in ("list of", "season", "tournament", "cup", "league", "stadium")):
                    continue
                thumb = page.get("thumbnail")
                if not isinstance(thumb, dict) or not thumb.get("source"):
                    continue
                src = thumb["source"]
                if src.lower().endswith(".svg"):
                    continue
                img_resp = requests.get(src, headers=headers, timeout=12)
                if img_resp.status_code == 200 and len(img_resp.content) > 2000:
                    seen_titles.add(title)
                    found.append((title, img_resp.content))
        except Exception:
            continue

    return found


def _make_circle_portrait(raw_bytes: bytes, diameter: int, ring_rgb: tuple[int, int, int]) -> Image.Image:
    with Image.open(BytesIO(raw_bytes)) as im:
        fitted = ImageOps.fit(
            im.convert("RGB"),
            (diameter, diameter),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.20),
        )
    mask = Image.new("L", (diameter, diameter), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, diameter - 1, diameter - 1), fill=255)

    out = Image.new("RGBA", (diameter, diameter), (0, 0, 0, 0))
    out.paste(fitted, (0, 0), mask)

    ring_draw = ImageDraw.Draw(out)
    ring_draw.ellipse((2, 2, diameter - 3, diameter - 3), outline=(*ring_rgb, 240), width=5)
    return out


def _generate_background_music_wav(dst_wav: Path, duration_sec: int, sample_rate: int = 44100):
    """Generates a clean upbeat pulsing synth-bass & pad track when no custom music is uploaded."""
    total_samples = int(duration_sec * sample_rate)
    t = np.arange(total_samples, dtype=np.float64) / sample_rate

    # Subtle rhythmic pulse (120 BPM = 2 beats/sec) + warm chord pad
    beat_env = 0.5 + 0.5 * np.sin(2.0 * np.pi * 2.0 * t)
    bass = 0.14 * np.sin(2.0 * np.pi * 110.0 * t) * (beat_env ** 1.5)
    pad1 = 0.06 * np.sin(2.0 * np.pi * 220.0 * t)
    pad2 = 0.05 * np.sin(2.0 * np.pi * 277.18 * t)
    pad3 = 0.05 * np.sin(2.0 * np.pi * 329.63 * t)

    # Smooth fade-in and fade-out
    fade_len = min(sample_rate, total_samples // 4)
    env = np.ones(total_samples, dtype=np.float64)
    if fade_len > 0:
        env[:fade_len] = np.linspace(0.0, 1.0, fade_len)
        env[-fade_len:] = np.linspace(1.0, 0.0, fade_len)

    mix = np.clip((bass + pad1 + pad2 + pad3) * env, -0.85, 0.85)
    pcm = (mix * 32767.0).astype(np.int16)

    with wave.open(str(dst_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def _mux_video_and_audio(silent_mp4: Path, audio_path: Path, out_mp4: Path) -> bool:
    if not HAS_IMAGEIO or imageio_ffmpeg is None:
        return False
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg_exe,
        "-y",
        "-i",
        str(silent_mp4),
        "-i",
        str(audio_path),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-shortest",
        str(out_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    return res.returncode == 0 and out_mp4.exists() and out_mp4.stat().st_size > 0


def _ease_out_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def _draw_header_banner(draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, label: str, fill_rgb: tuple[int, int, int]):
    draw.rounded_rectangle((x0, y0, x1, y0 + 78), radius=18, fill=fill_rgb, outline=(255, 255, 255), width=3)
    font = ImageFont.load_default()
    text = label[:22]
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    scale = 2
    txt_img = Image.new("RGBA", (max(tw + 8, 16), max(th + 6, 12)), (0, 0, 0, 0))
    ImageDraw.Draw(txt_img).text((4, 3), text, fill=(255, 255, 255, 255), font=font)
    txt_big = txt_img.resize((txt_img.width * scale, txt_img.height * scale), Image.Resampling.NEAREST)
    cx = (x0 + x1) // 2 - txt_big.width // 2
    cy = y0 + 39 - txt_big.height // 2
    draw._image.paste(txt_big, (cx, cy), txt_big)


def build_topic_split_short_mp4(
    topic: str,
    uploaded_portraits: list[tuple[str, bytes]] | None = None,
    custom_music_bytes: bytes | None = None,
    custom_music_ext: str = ".mp3",
    duration_sec: int = 24,
    fps: int = 24,
    progress_callback: Callable[[float, str], None] | None = None,
) -> tuple[bytes | None, str]:
    """Builds a 9:16 (1080x1920) Split-Screen MP4 Short from a topic with circular pop-in & music."""
    if not HAS_IMAGEIO or imageio is None:
        return None, "Please install `imageio` and `imageio-ffmpeg` first."

    left_title, right_title = _parse_topic_sides(topic)
    portraits = uploaded_portraits if uploaded_portraits else _fetch_topic_portraits(topic, count=8)

    if not portraits:
        return None, "Could not find portraits for this topic. Try another topic or upload player photos."

    width, height = 1080, 1920
    half_w = width // 2
    total_frames = max(int(duration_sec * fps), fps * 4)

    # Base 9:16 split-screen background (Red Left / Blue Right)
    base_bg = Image.new("RGB", (width, height), (15, 23, 42))
    base_bg.paste(Image.new("RGB", (half_w, height), (185, 28, 28)), (0, 0))
    base_bg.paste(Image.new("RGB", (width - half_w, height), (29, 78, 216)), (half_w, 0))

    draw_bg = ImageDraw.Draw(base_bg)
    draw_bg.rectangle((half_w - 4, 0, half_w + 4, height), fill=(255, 255, 255))
    _draw_header_banner(draw_bg, 36, 76, half_w - 36, left_title, (153, 27, 27))
    _draw_header_banner(draw_bg, half_w + 36, 76, width - 36, right_title, (30, 64, 175))

    circle_size = 210
    circles: list[tuple[Image.Image, tuple[int, int]]] = []

    start_y = 220
    step_y = 265
    rows_per_side = max(1, (height - start_y - 100) // step_y)

    for idx, (_, img_b) in enumerate(portraits):
        side_is_left = (idx % 2) == 0
        side_slot_idx = idx // 2
        row_idx = side_slot_idx % rows_per_side
        col_shift = (side_slot_idx // rows_per_side) % 2

        ring_col = (254, 202, 202) if side_is_left else (191, 219, 254)
        c_img = _make_circle_portrait(img_b, circle_size, ring_col)

        if side_is_left:
            cx = 55 if col_shift == 0 else (half_w - circle_size - 45)
        else:
            cx = (half_w + 45) if col_shift == 0 else (width - circle_size - 55)
        cy = start_y + row_idx * step_y
        circles.append((c_img, (cx, cy)))

    pop_frames = max(int(0.42 * fps), 6)
    usable_span = max(total_frames - pop_frames - int(0.5 * fps), len(circles))
    interval = max(usable_span / max(len(circles), 1), 1.0)
    appear_at = [int(i * interval) for i in range(len(circles))]

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        silent_mp4 = tmp_path / "silent_short.mp4"
        final_mp4 = tmp_path / "final_short.mp4"

        writer = imageio.get_writer(
            str(silent_mp4),
            fps=fps,
            codec="libx264",
            quality=7,
            macro_block_size=None,
        )
        try:
            for f_idx in range(total_frames):
                frame = base_bg.copy().convert("RGBA")
                for p_idx, (c_img, (px, py)) in enumerate(circles):
                    start_f = appear_at[p_idx]
                    if f_idx < start_f:
                        continue
                    elapsed = f_idx - start_f
                    if elapsed < pop_frames:
                        scale = max(0.08, _ease_out_back(elapsed / pop_frames))
                    else:
                        t_idle = (f_idx - (start_f + pop_frames)) / max(fps, 1)
                        scale = 1.0 + 0.02 * math.sin(t_idle * 2.5 + p_idx)

                    nw = max(16, int(circle_size * scale))
                    nh = max(16, int(circle_size * scale))
                    resized = c_img.resize((nw, nh), Image.Resampling.BICUBIC)
                    ox = px + (circle_size - nw) // 2
                    oy = py + (circle_size - nh) // 2
                    frame.paste(resized, (ox, oy), resized)

                writer.append_data(np.asarray(frame.convert("RGB")))

                if progress_callback and f_idx % max(fps // 2, 1) == 0:
                    pct = 0.80 * ((f_idx + 1) / total_frames)
                    progress_callback(min(pct, 0.80), f"Rendering frames ({int(((f_idx + 1) / total_frames) * 100)}%)...")
        finally:
            writer.close()

        if progress_callback:
            progress_callback(0.88, "Attaching background music...")

        if custom_music_bytes:
            audio_file = tmp_path / f"music{custom_music_ext or '.mp3'}"
            audio_file.write_bytes(custom_music_bytes)
        else:
            audio_file = tmp_path / "auto_music.wav"
            _generate_background_music_wav(audio_file, duration_sec=duration_sec)

        muxed = _mux_video_and_audio(silent_mp4, audio_file, final_mp4)
        out_bytes = final_mp4.read_bytes() if muxed else silent_mp4.read_bytes()

    if progress_callback:
        progress_callback(1.0, "Done")

    return out_bytes, "OK"