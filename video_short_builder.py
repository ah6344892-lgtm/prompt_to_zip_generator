from io import BytesIO
import math
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Callable
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
import requests

try:
    import cv2

    if hasattr(cv2, "CascadeClassifier") and hasattr(cv2, "data"):
        _cpath = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        FACE_CASCADE = cv2.CascadeClassifier(str(_cpath)) if _cpath.exists() else None
        HAS_CV2 = FACE_CASCADE is not None and not FACE_CASCADE.empty()
    else:
        FACE_CASCADE = None
        HAS_CV2 = False
except Exception:
    FACE_CASCADE = None
    HAS_CV2 = False

try:
    import imageio.v2 as imageio
    import imageio_ffmpeg

    HAS_IMAGEIO = True
except Exception:
    imageio = None
    imageio_ffmpeg = None
    HAS_IMAGEIO = False

USER_AGENT = "HamzixTechShortsStudio/3.0 (https://hamzixtech.local; hamza@hamzixtech.local)"

KNOWN_ROSTERS: dict[str, dict[str, list[str]]] = {
    "pak": {
        "aliases": ["pak", "pakistan", "pakistani"],
        "football": [
            "Kaleemullah Khan",
            "Hassan Bashir",
            "Yousaf Butt",
            "Mohammad Riaz",
            "Otis Khan",
            "Easah Suliman",
            "Adnan Yaqoob",
            "Bilal Wali",
        ],
        "cricket": [
            "Babar Azam",
            "Shaheen Afridi",
            "Mohammad Rizwan",
            "Fakhar Zaman",
            "Naseem Shah",
            "Shadab Khan",
            "Haris Rauf",
            "Imam-ul-Haq",
        ],
    },
    "ind": {
        "aliases": ["ind", "india", "indian"],
        "football": [
            "Sunil Chhetri",
            "Gurpreet Singh Sandhu",
            "Sandesh Jhingan",
            "Anirudh Thapa",
            "Lallianzuala Chhangte",
            "Sahal Abdul Samad",
            "Brandon Fernandes",
            "Udanta Singh",
        ],
        "cricket": [
            "Virat Kohli",
            "Rohit Sharma",
            "Jasprit Bumrah",
            "Hardik Pandya",
            "Ravindra Jadeja",
            "KL Rahul",
            "Shubman Gill",
            "Mohammed Shami",
        ],
    },
}


def _http_get(url: str, params: dict | None = None, timeout: int = 12):
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json,image/*,*/*;q=0.8"}
    try:
        r = requests.get(url, params=params, headers=headers, timeout=timeout)
        if r.status_code == 200:
            return r
    except Exception:
        pass
    return None


def parse_matchup_sides(topic: str) -> tuple[str, str, str]:
    clean = " ".join(topic.strip().split())
    low = clean.lower()
    sport = "cricket" if any(k in low for k in ("cricket", "odi", "t20", "ipl", "psl", "world cup")) else "football"

    parts = re.split(r"\s+(?:vs\.?|versus)\s+", clean, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip(), sport

    tokens = [t for t in re.split(r"[\s,/|-]+", clean) if t]
    if len(tokens) >= 2:
        return tokens[0].strip(), tokens[1].strip(), sport
    return clean or "Side A", "Side B", sport


def _match_side_key(side_label: str) -> str | None:
    s = side_label.strip().lower()
    for key, info in KNOWN_ROSTERS.items():
        if s == key or any(a in s.split() or s == a for a in info["aliases"]):
            return key
    return None


def _search_side_candidates(side_label: str, sport: str, limit: int = 8) -> list[str]:
    key = _match_side_key(side_label)
    candidates: list[str] = []

    if key and key in KNOWN_ROSTERS:
        candidates.extend(KNOWN_ROSTERS[key].get(sport, KNOWN_ROSTERS[key]["football"]))

    search_queries = [
        f"{side_label} {sport} players",
        f"{side_label} national {sport} team",
        f"{side_label} {sport}",
        side_label,
    ]
    for q in search_queries:
        if len(candidates) >= limit + 6:
            break
        resp = _http_get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": q,
                "srlimit": 12,
                "format": "json",
            },
        )
        if resp is None:
            continue
        try:
            for hit in resp.json().get("query", {}).get("search", []):
                title = hit.get("title", "").strip()
                if not title:
                    continue
                low_t = title.lower()
                if any(bad in low_t for bad in ("list of ", "season", "tournament", "cup", "league", "stadium", "election", "history of")):
                    continue
                if title not in candidates:
                    candidates.append(title)
        except Exception:
            continue

    return candidates


def _fetch_wiki_thumbnail_bytes(query_text: str, require_face: bool = False) -> tuple[bytes | None, str]:
    resp = _http_get(
        "https://en.wikipedia.org/w/api.php",
        params={
            "action": "query",
            "generator": "search",
            "gsrsearch": query_text,
            "gsrlimit": 5,
            "prop": "pageimages",
            "piprop": "thumbnail",
            "pithumbsize": 700,
            "format": "json",
        },
    )
    if resp is None:
        return None, "Network lookup failed"

    try:
        pages = resp.json().get("query", {}).get("pages", {})
    except Exception:
        return None, "Invalid response"

    for page in pages.values():
        title = page.get("title", "")
        thumb = page.get("thumbnail")
        if not isinstance(thumb, dict) or not thumb.get("source"):
            continue
        src = thumb["source"]
        if src.lower().endswith(".svg"):
            continue

        img_resp = _http_get(src, timeout=14)
        if img_resp is None or len(img_resp.content) < 2000:
            continue

        try:
            with Image.open(BytesIO(img_resp.content)) as im:
                im.load()
                if im.width < 120 or im.height < 120:
                    continue
                if require_face and HAS_CV2 and FACE_CASCADE is not None:
                    prev = im.convert("RGB")
                    prev.thumbnail((500, 500))
                    gray = cv2.cvtColor(np.array(prev), cv2.COLOR_RGB2GRAY)
                    faces = FACE_CASCADE.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=2, minSize=(32, 32))
                    if len(faces) == 0:
                        # Soft fallback: still keep valid portrait if face detector misses angle
                        return img_resp.content, f"Wiki Image ({title} • Soft Check)"
            return img_resp.content, f"Verified ({title})"
        except Exception:
            continue

    return None, "No thumbnail found on Wikipedia"


def collect_wiki_images_for_topic(topic: str, target_count: int = 8) -> dict:
    """Collects 7-8 Wikipedia images (emblem/topic + side items) and verifies them."""
    left_side, right_side, sport = parse_matchup_sides(topic)
    target_count = max(7, min(10, int(target_count)))

    # 1. Topic / Emblem image
    logo_bytes, logo_status = _fetch_wiki_thumbnail_bytes(f"{topic} {sport} emblem logo", require_face=False)
    if not logo_bytes:
        logo_bytes, logo_status = _fetch_wiki_thumbnail_bytes(f"{left_side} {sport}", require_face=False)

    # 2. Gather candidates for Left & Right sides
    left_candidates = _search_side_candidates(left_side, sport, limit=8)
    right_candidates = _search_side_candidates(right_side, sport, limit=8)

    items: list[dict] = []
    if logo_bytes:
        items.append({
            "label": f"{topic} Emblem",
            "side": "Center / Emblem",
            "status": logo_status,
            "image": logo_bytes,
        })

    # Alternate Left and Right until we have target_count images (7 or 8)
    l_idx = 0
    r_idx = 0
    tried: set[str] = set()
    max_attempts = 30
    attempts = 0

    while len(items) < target_count and attempts < max_attempts:
        attempts += 1
        pick_left = (len(items) % 2 == 1)

        if pick_left and l_idx < len(left_candidates):
            cand = left_candidates[l_idx]
            l_idx += 1
            side_name = left_side
        elif (not pick_left) and r_idx < len(right_candidates):
            cand = right_candidates[r_idx]
            r_idx += 1
            side_name = right_side
        elif l_idx < len(left_candidates):
            cand = left_candidates[l_idx]
            l_idx += 1
            side_name = left_side
        elif r_idx < len(right_candidates):
            cand = right_candidates[r_idx]
            r_idx += 1
            side_name = right_side
        else:
            break

        key = f"{side_name}:{cand}".lower()
        if key in tried:
            continue
        tried.add(key)

        img_b, st_msg = _fetch_wiki_thumbnail_bytes(f"{cand} {side_name}", require_face=True)
        if not img_b:
            img_b, st_msg = _fetch_wiki_thumbnail_bytes(cand, require_face=False)

        if img_b:
            items.append({
                "label": cand,
                "side": side_name,
                "status": st_msg,
                "image": img_b,
            })

    left_items = [x for x in items if x["side"] == left_side]
    right_items = [x for x in items if x["side"] == right_side]

    idea_text = (
        f"Collected and verified {len(items)} Wikipedia images for '{topic}' ({left_side} vs {right_side}). "
        f"First animate the circular pop-ins in a 9:16 split-screen layout with smooth transitions and background music."
    )
    prompt_text = (
        f"9:16 (1080x1920) Split-Screen Short for '{left_side} vs {right_side}' using {len(items)} verified Wikipedia images:\n"
        f"- Left ({left_side}): {', '.join(x['label'] for x in left_items) or 'Matched items'}\n"
        f"- Right ({right_side}): {', '.join(x['label'] for x in right_items) or 'Matched items'}\n"
        f"- Style: Circular pop-in reveals, smooth transitions, and synced background music."
    )

    return {
        "topic": topic,
        "left_side": left_side,
        "right_side": right_side,
        "sport": sport,
        "idea": idea_text,
        "prompt": prompt_text,
        "items": items,
        "left_items": left_items,
        "right_items": right_items,
    }


def _make_circle(img_bytes: bytes, size: int, border_rgb: tuple[int, int, int]) -> Image.Image:
    with Image.open(BytesIO(img_bytes)) as im:
        fitted = ImageOps.fit(im.convert("RGB"), (size, size), method=Image.Resampling.LANCZOS, centering=(0.5, 0.2))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(fitted, (0, 0), mask)
    ImageDraw.Draw(out).ellipse((2, 2, size - 3, size - 3), outline=(*border_rgb, 245), width=5)
    return out


def _draw_banner(draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, text: str, bg_rgb: tuple[int, int, int]):
    draw.rounded_rectangle((x0, y0, x1, y0 + 76), radius=18, fill=bg_rgb, outline=(255, 255, 255), width=3)
    font = ImageFont.load_default()
    label = text[:20]
    bbox = draw.textbbox((0, 0), label, font=font)
    tw = max(bbox[2] - bbox[0], 10)
    th = max(bbox[3] - bbox[1], 10)
    t_img = Image.new("RGBA", (tw + 8, th + 6), (0, 0, 0, 0))
    ImageDraw.Draw(t_img).text((4, 3), label, fill=(255, 255, 255, 255), font=font)
    t_scaled = t_img.resize((t_img.width * 2, t_img.height * 2), Image.Resampling.NEAREST)
    draw._image.paste(t_scaled, ((x0 + x1) // 2 - t_scaled.width // 2, y0 + 38 - t_scaled.height // 2), t_scaled)


def _generate_music_wav(dst_wav: Path, duration_sec: int, sample_rate: int = 44100):
    total = int(duration_sec * sample_rate)
    t = np.arange(total, dtype=np.float64) / sample_rate
    pulse = 0.5 + 0.5 * np.sin(2.0 * np.pi * 2.0 * t)
    bass = 0.14 * np.sin(2.0 * np.pi * 110.0 * t) * (pulse ** 1.4)
    ch1 = 0.06 * np.sin(2.0 * np.pi * 220.0 * t)
    ch2 = 0.05 * np.sin(2.0 * np.pi * 277.18 * t)
    ch3 = 0.05 * np.sin(2.0 * np.pi * 329.63 * t)
    fade = min(sample_rate, total // 4)
    env = np.ones(total, dtype=np.float64)
    if fade > 0:
        env[:fade] = np.linspace(0.0, 1.0, fade)
        env[-fade:] = np.linspace(1.0, 0.0, fade)
    pcm = (np.clip((bass + ch1 + ch2 + ch3) * env, -0.85, 0.85) * 32767.0).astype(np.int16)
    with wave.open(str(dst_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def _mux_audio(silent_mp4: Path, audio_file: Path, out_mp4: Path) -> bool:
    if not HAS_IMAGEIO or imageio_ffmpeg is None:
        return False
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        exe,
        "-y",
        "-i",
        str(silent_mp4),
        "-i",
        str(audio_file),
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


def _ease_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def render_verified_matchup_video(
    plan: dict,
    transition_style: str = "Smooth Wipe",
    duration_sec: int = 24,
    fps: int = 24,
    custom_music_bytes: bytes | None = None,
    custom_music_ext: str = ".mp3",
    progress_callback: Callable[[float, str], None] | None = None,
) -> tuple[bytes | None, str]:
    if not HAS_IMAGEIO or imageio is None:
        return None, "Install `imageio` and `imageio-ffmpeg` to render MP4."

    all_items = [x for x in plan.get("items", []) if x.get("image")]
    if not all_items:
        all_items = [x for x in (plan.get("left_items", []) + plan.get("right_items", [])) if x.get("image")]

    if not all_items:
        return None, "No verified Wikipedia images available to render the video."

    width, height = 1080, 1920
    half_w = width // 2
    total_frames = max(int(duration_sec * fps), fps * 4)

    base = Image.new("RGB", (width, height), (15, 23, 42))
    base.paste(Image.new("RGB", (half_w, height), (185, 28, 28)), (0, 0))
    base.paste(Image.new("RGB", (width - half_w, height), (29, 78, 216)), (half_w, 0))
    draw = ImageDraw.Draw(base)
    draw.rectangle((half_w - 4, 0, half_w + 4, height), fill=(255, 255, 255))
    _draw_banner(draw, 32, 74, half_w - 32, plan.get("left_side", "Left"), (153, 27, 27))
    _draw_banner(draw, half_w + 32, 74, width - 32, plan.get("right_side", "Right"), (30, 64, 175))

    ordered_slots: list[tuple[Image.Image, tuple[int, int]]] = []
    c_size = 205
    start_y = 210
    step_y = 265
    max_rows = max(1, (height - start_y - 100) // step_y)

    l_count = 0
    r_count = 0
    for idx, item in enumerate(all_items):
        side = item.get("side", "")
        if side == plan.get("right_side"):
            row = r_count % max_rows
            col_off = (r_count // max_rows) % 2
            x = (half_w + 42) if col_off == 0 else (width - c_size - 52)
            y = start_y + row * step_y
            border = (191, 219, 254)
            r_count += 1
        elif side == plan.get("left_side"):
            row = l_count % max_rows
            col_off = (l_count // max_rows) % 2
            x = 52 if col_off == 0 else (half_w - c_size - 42)
            y = start_y + row * step_y
            border = (254, 202, 202)
            l_count += 1
        else:
            x = (width - c_size) // 2
            y = start_y + ((idx % max_rows) * step_y)
            border = (255, 255, 255)

        ordered_slots.append((_make_circle(item["image"], c_size, border), (x, y)))

    pop_frames = max(int(0.42 * fps), 6)
    span = max(total_frames - pop_frames - int(0.5 * fps), len(ordered_slots))
    step_f = max(span / max(len(ordered_slots), 1), 1.0)
    appear_frames = [int(idx * step_f) for idx in range(len(ordered_slots))]

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        silent_mp4 = tmp_path / "silent.mp4"
        final_mp4 = tmp_path / "final.mp4"

        writer = imageio.get_writer(str(silent_mp4), fps=fps, codec="libx264", quality=7, macro_block_size=None)
        prev_rgb: np.ndarray | None = None
        try:
            for f_idx in range(total_frames):
                frame = base.copy().convert("RGBA")
                for idx, (c_img, (tx, ty)) in enumerate(ordered_slots):
                    sf = appear_frames[idx]
                    if f_idx < sf:
                        continue
                    el = f_idx - sf
                    if el < pop_frames:
                        scale = max(0.08, _ease_back(el / pop_frames))
                    else:
                        pulse_t = (f_idx - (sf + pop_frames)) / max(fps, 1)
                        scale = 1.0 + 0.02 * math.sin(pulse_t * 2.4 + idx)

                    nw = max(16, int(c_size * scale))
                    nh = max(16, int(c_size * scale))
                    rs = c_img.resize((nw, nh), Image.Resampling.BICUBIC)
                    ox = tx + (c_size - nw) // 2
                    oy = ty + (c_size - nh) // 2
                    frame.paste(rs, (ox, oy), rs)

                cur_rgb = np.asarray(frame.convert("RGB"))

                if prev_rgb is not None:
                    for sf in appear_frames:
                        if 0 <= (f_idx - sf) < 6:
                            alpha = (f_idx - sf + 1) / 6.0
                            if transition_style == "Smooth Wipe":
                                split_x = int(width * alpha)
                                blended = prev_rgb.copy()
                                blended[:, :split_x] = cur_rgb[:, :split_x]
                                cur_rgb = blended
                            else:
                                cur_rgb = np.clip(prev_rgb * (1.0 - alpha) + cur_rgb * alpha, 0, 255).astype(np.uint8)
                            break

                prev_rgb = cur_rgb
                writer.append_data(cur_rgb)

                if progress_callback and f_idx % max(fps // 2, 1) == 0:
                    progress_callback(min(0.82, 0.82 * ((f_idx + 1) / total_frames)), f"Rendering video ({int(((f_idx + 1) / total_frames) * 100)}%)...")
        finally:
            writer.close()

        if progress_callback:
            progress_callback(0.90, "Adding background music...")

        if custom_music_bytes:
            audio_path = tmp_path / f"custom_audio{custom_music_ext or '.mp3'}"
            audio_path.write_bytes(custom_music_bytes)
        else:
            audio_path = tmp_path / "bg_music.wav"
            _generate_music_wav(audio_path, duration_sec=duration_sec)

        muxed = _mux_audio(silent_mp4, audio_path, final_mp4)
        out_bytes = final_mp4.read_bytes() if muxed else silent_mp4.read_bytes()

    if progress_callback:
        progress_callback(1.0, "Completed")

    return out_bytes, "OK"


def build_split_screen_short_mp4(
    previews: list[tuple[str, bytes]],
    side_label: str = "Left",
    duration_sec: int = 20,
    fps: int = 24,
    progress_callback: Callable[[float, str], None] | None = None,
) -> tuple[bytes | None, str]:
    left_side, right_side, sport = parse_matchup_sides(side_label)
    items = [
        {"label": fname, "side": left_side, "status": "Packaged", "image": img_b}
        for fname, img_b in previews
        if img_b
    ]
    plan = {
        "topic": side_label,
        "left_side": left_side,
        "right_side": right_side,
        "sport": sport,
        "idea": f"9:16 split-screen short for {side_label}",
        "prompt": side_label,
        "items": items,
        "left_items": items,
        "right_items": [],
    }
    return render_verified_matchup_video(
        plan=plan,
        transition_style="Crossfade",
        duration_sec=duration_sec,
        fps=fps,
        progress_callback=progress_callback,
    )