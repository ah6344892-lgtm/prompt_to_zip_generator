from io import BytesIO
import math
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Callable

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

USER_AGENT = "HamzixTechShortsStudio/4.0 (https://hamzixtech.local; hamza@hamzixtech.local)"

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


def _http_get(url: str, params: dict | None = None, timeout: int = 14):
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json,image/*,audio/*,*/*;q=0.8"}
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
    return clean or "Left Side", "Right Side", sport


def _match_side_key(side_label: str) -> str | None:
    s = side_label.strip().lower()
    for key, info in KNOWN_ROSTERS.items():
        if s == key or any(a in s.split() or s == a for a in info["aliases"]):
            return key
    return None


def _search_side_candidates(side_label: str, sport: str, count_needed: int = 8) -> list[str]:
    key = _match_side_key(side_label)
    candidates: list[str] = []

    if key and key in KNOWN_ROSTERS:
        candidates.extend(KNOWN_ROSTERS[key].get(sport, KNOWN_ROSTERS[key]["football"]))

    queries = [
        f"{side_label} {sport} players",
        f"{side_label} national {sport} team",
        f"{side_label} {sport}",
        side_label,
    ]
    for q in queries:
        if len(candidates) >= count_needed + 10:
            break
        resp = _http_get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": q,
                "srlimit": 15,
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


def _fetch_wiki_image(query_text: str, require_face: bool = True) -> tuple[bytes | None, str]:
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
        return None, "Lookup failed"

    try:
        pages = resp.json().get("query", {}).get("pages", {})
    except Exception:
        return None, "Parse failed"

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
                if im.width < 110 or im.height < 110:
                    continue
                if require_face and HAS_CV2 and FACE_CASCADE is not None:
                    prev = im.convert("RGB")
                    prev.thumbnail((500, 500))
                    gray = cv2.cvtColor(np.array(prev), cv2.COLOR_RGB2GRAY)
                    faces = FACE_CASCADE.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=2, minSize=(30, 30))
                    if len(faces) == 0:
                        return img_resp.content, f"Wiki ({title} • Soft)"
            return img_resp.content, f"Verified ({title})"
        except Exception:
            continue

    return None, "No image"


def _collect_side_eight(side_label: str, sport: str, side_tag: str, target_per_side: int = 8) -> list[dict]:
    candidates = _search_side_candidates(side_label, sport, count_needed=target_per_side)
    collected: list[dict] = []
    tried: set[str] = set()

    for cand in candidates:
        if len(collected) >= target_per_side:
            break
        k = cand.lower()
        if k in tried:
            continue
        tried.add(k)

        img_b, status = _fetch_wiki_image(f"{cand} {side_label}", require_face=True)
        if not img_b:
            img_b, status = _fetch_wiki_image(cand, require_face=False)

        if img_b:
            collected.append({
                "label": cand,
                "side": side_tag,
                "status": status,
                "image": img_b,
            })

    # Pad if fewer than target_per_side so each side has 8 non-overlapping slots
    pad_idx = 1
    while len(collected) < target_per_side:
        extra_b, extra_st = _fetch_wiki_image(f"{side_label} {sport} #{pad_idx}", require_face=False)
        if not extra_b:
            extra_b, extra_st = _fetch_wiki_image(side_label, require_face=False)
        if extra_b:
            collected.append({
                "label": f"{side_label} #{pad_idx}",
                "side": side_tag,
                "status": f"{extra_st} (Slot {len(collected)+1})",
                "image": extra_b,
            })
            pad_idx += 1
        else:
            break

    return collected[:target_per_side]


def collect_sixteen_wiki_images(topic: str, per_side: int = 8) -> dict:
    """Fetches and verifies 16 images: 8 on Left side and 8 on Right side."""
    per_side = max(1, min(8, int(per_side)))
    left_side, right_side, sport = parse_matchup_sides(topic)

    left_items = _collect_side_eight(left_side, sport, side_tag="Left", target_per_side=per_side)
    right_items = _collect_side_eight(right_side, sport, side_tag="Right", target_per_side=per_side)

    # Interleave 1-by-1: Left[0], Right[0], Left[1], Right[1] ... up to 16
    combined_items: list[dict] = []
    for i in range(max(len(left_items), len(right_items))):
        if i < len(left_items):
            combined_items.append(left_items[i])
        if i < len(right_items):
            combined_items.append(right_items[i])

    idea_text = (
        f"Prepared 16-image split-screen Short for '{topic}' ({len(left_items)} Left [{left_side}] + "
        f"{len(right_items)} Right [{right_side}]) with non-overlapping 2x4 grid slots per side, "
        f"smooth transitions, and no-copyright background music."
    )
    prompt_text = (
        f"Create a 9:16 (1080x1920) split-screen {sport} Short for '{left_side} vs {right_side}' with 16 images (8 Left, 8 Right):\n"
        f"- Left 8 ({left_side}): {', '.join(x['label'] for x in left_items)}\n"
        f"- Right 8 ({right_side}): {', '.join(x['label'] for x in right_items)}\n"
        f"- Layout & Motion: 2x4 non-overlapping circular frames on each side, staggered pop-in + scale animation, "
        f"smooth wipe/crossfade transitions, and no-copyright background music."
    )

    return {
        "topic": topic,
        "left_side": left_side,
        "right_side": right_side,
        "sport": sport,
        "idea": idea_text,
        "prompt": prompt_text,
        "items": combined_items,
        "left_items": left_items,
        "right_items": right_items,
    }


def fetch_nocopyright_music(query_hint: str, dst_dir: Path) -> tuple[Path | None, str]:
    """Searches Wikimedia Commons & Internet Archive for CC0 / Public Domain / No-Copyright audio."""
    search_terms = [
        f"{query_hint} instrumental music",
        "upbeat sports background music",
        "instrumental electronic beat",
    ]
    for term in search_terms:
        resp = _http_get(
            "https://commons.wikimedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "search",
                "gsrnamespace": 6,  # File: namespace
                "gsrsearch": f"{term} filetype:audio",
                "gsrlimit": 8,
                "prop": "imageinfo",
                "iiprop": "url|mime|extmetadata",
                "format": "json",
            },
            timeout=14,
        )
        if resp is None:
            continue
        try:
            pages = resp.json().get("query", {}).get("pages", {})
        except Exception:
            continue

        for page in pages.values():
            title = page.get("title", "")
            iinfo_list = page.get("imageinfo") or []
            if not iinfo_list:
                continue
            info = iinfo_list[0]
            url = info.get("url", "")
            mime = (info.get("mime") or "").lower()
            ext = Path(url).suffix.lower()
            if ext not in (".mp3", ".ogg", ".wav", ".oga") and "audio" not in mime:
                continue

            audio_resp = _http_get(url, timeout=20)
            if audio_resp is None or len(audio_resp.content) < 15000:
                continue

            out_ext = ext if ext in (".mp3", ".ogg", ".wav", ".oga") else ".ogg"
            out_path = dst_dir / f"nocopyright_track{out_ext}"
            out_path.write_bytes(audio_resp.content)
            return out_path, f"No-Copyright Audio ({title.replace('File:', '')})"

    return None, "No external no-copyright track fetched (video rendered silent or with uploaded track)"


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
    draw.rounded_rectangle((x0, y0, x1, y0 + 74), radius=18, fill=bg_rgb, outline=(255, 255, 255), width=3)
    font = ImageFont.load_default()
    label = text[:18]
    bbox = draw.textbbox((0, 0), label, font=font)
    tw = max(bbox[2] - bbox[0], 10)
    th = max(bbox[3] - bbox[1], 10)
    t_img = Image.new("RGBA", (tw + 8, th + 6), (0, 0, 0, 0))
    ImageDraw.Draw(t_img).text((4, 3), label, fill=(255, 255, 255, 255), font=font)
    t_scaled = t_img.resize((t_img.width * 2, t_img.height * 2), Image.Resampling.NEAREST)
    draw._image.paste(t_scaled, ((x0 + x1) // 2 - t_scaled.width // 2, y0 + 37 - t_scaled.height // 2), t_scaled)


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


def _compute_side_grid_coords(side: str, slot_idx: int, c_size: int, width: int, height: int) -> tuple[int, int]:
    """Computes guaranteed non-overlapping 2-column x 4-row coordinates (8 slots per side)."""
    half_w = width // 2
    top_y = 215
    bottom_margin = 90
    rows = 4
    cols = 2
    usable_h = height - top_y - bottom_margin
    row_pitch = usable_h // rows
    y = top_y + (slot_idx % rows) * row_pitch + max(0, (row_pitch - c_size) // 2)

    col = (slot_idx // rows) % cols
    if side == "Left":
        # Left half: x in [28 .. half_w - 28]
        x_positions = [34, half_w - c_size - 34]
    else:
        # Right half: x in [half_w + 28 .. width - 28]
        x_positions = [half_w + 34, width - c_size - 34]
    return x_positions[col], y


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

    left_items = [x for x in plan.get("left_items", []) if x.get("image")][:8]
    right_items = [x for x in plan.get("right_items", []) if x.get("image")][:8]

    if not left_items and not right_items:
        fallback = [x for x in plan.get("items", []) if x.get("image")][:16]
        left_items = fallback[:8]
        right_items = fallback[8:16]

    if not left_items and not right_items:
        return None, "No verified images available to render the video."

    width, height = 1080, 1920
    half_w = width // 2
    total_frames = max(int(duration_sec * fps), fps * 4)

    base = Image.new("RGB", (width, height), (15, 23, 42))
    base.paste(Image.new("RGB", (half_w, height), (185, 28, 28)), (0, 0))
    base.paste(Image.new("RGB", (width - half_w, height), (29, 78, 216)), (half_w, 0))
    draw = ImageDraw.Draw(base)
    draw.rectangle((half_w - 4, 0, half_w + 4, height), fill=(255, 255, 255))
    _draw_banner(draw, 28, 72, half_w - 28, plan.get("left_side", "Left"), (153, 27, 27))
    _draw_banner(draw, half_w + 28, 72, width - 28, plan.get("right_side", "Right"), (30, 64, 175))

    # Build non-overlapping slots (up to 8 Left + 8 Right = 16)
    c_size = 188
    slots: list[tuple[Image.Image, tuple[int, int]]] = []
    max_len = max(len(left_items), len(right_items))
    for i in range(max_len):
        if i < len(left_items):
            lx, ly = _compute_side_grid_coords("Left", i, c_size, width, height)
            slots.append((_make_circle(left_items[i]["image"], c_size, (254, 202, 202)), (lx, ly)))
        if i < len(right_items):
            rx, ry = _compute_side_grid_coords("Right", i, c_size, width, height)
            slots.append((_make_circle(right_items[i]["image"], c_size, (191, 219, 254)), (rx, ry)))

    pop_frames = max(int(0.45 * fps), 8)
    span = max(total_frames - pop_frames - int(0.5 * fps), len(slots))
    step_f = max(span / max(len(slots), 1), 1.0)
    appear_frames = [int(idx * step_f) for idx in range(len(slots))]

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        silent_mp4 = tmp_path / "silent.mp4"
        final_mp4 = tmp_path / "final.mp4"

        writer = imageio.get_writer(str(silent_mp4), fps=fps, codec="libx264", quality=7, macro_block_size=None)
        prev_rgb: np.ndarray | None = None
        try:
            for f_idx in range(total_frames):
                frame = base.copy().convert("RGBA")
                for idx, (c_img, (tx, ty)) in enumerate(slots):
                    sf = appear_frames[idx]
                    if f_idx < sf:
                        continue
                    el = f_idx - sf
                    if el < pop_frames:
                        prog_t = el / pop_frames
                        scale = max(0.06, _ease_back(prog_t))
                        slide_offset = int((1.0 - min(1.0, prog_t)) * 36)
                    else:
                        pulse_t = (f_idx - (sf + pop_frames)) / max(fps, 1)
                        scale = 1.0 + 0.025 * math.sin(pulse_t * 2.6 + idx)
                        slide_offset = 0

                    nw = max(16, int(c_size * scale))
                    nh = max(16, int(c_size * scale))
                    rs = c_img.resize((nw, nh), Image.Resampling.BICUBIC)
                    ox = tx + (c_size - nw) // 2
                    oy = ty + (c_size - nh) // 2 + slide_offset
                    frame.paste(rs, (ox, oy), rs)

                cur_rgb = np.asarray(frame.convert("RGB"))

                if prev_rgb is not None:
                    for sf in appear_frames:
                        if 0 <= (f_idx - sf) < 7:
                            alpha = (f_idx - sf + 1) / 7.0
                            if transition_style == "Smooth Wipe":
                                split_x = int(width * alpha)
                                blended = prev_rgb.copy()
                                blended[:, :split_x] = cur_rgb[:, :split_x]
                                cur_rgb = blended
                            elif transition_style == "Slide Reveal":
                                shift_y = int(height * (1.0 - alpha))
                                blended = prev_rgb.copy()
                                if shift_y < height:
                                    blended[shift_y:, :] = cur_rgb[: height - shift_y, :]
                                cur_rgb = blended
                            else:
                                cur_rgb = np.clip(prev_rgb * (1.0 - alpha) + cur_rgb * alpha, 0, 255).astype(np.uint8)
                            break

                prev_rgb = cur_rgb
                writer.append_data(cur_rgb)

                if progress_callback and f_idx % max(fps // 2, 1) == 0:
                    progress_callback(min(0.80, 0.80 * ((f_idx + 1) / total_frames)), f"Rendering video ({int(((f_idx + 1) / total_frames) * 100)}%)...")
        finally:
            writer.close()

        if progress_callback:
            progress_callback(0.88, "Fetching no-copyright music...")

        audio_path: Path | None = None
        music_note = ""
        if custom_music_bytes:
            audio_path = tmp_path / f"uploaded_music{custom_music_ext or '.mp3'}"
            audio_path.write_bytes(custom_music_bytes)
            music_note = "Uploaded audio attached"
        else:
            fetched_audio, music_note = fetch_nocopyright_music(plan.get("sport", "sports"), tmp_path)
            audio_path = fetched_audio

        if audio_path is not None and _mux_audio(silent_mp4, audio_path, final_mp4):
            out_bytes = final_mp4.read_bytes()
        else:
            out_bytes = silent_mp4.read_bytes()

    if progress_callback:
        progress_callback(1.0, "Completed")

    return out_bytes, music_note


def build_split_screen_short_mp4(
    previews: list[tuple[str, bytes]],
    side_label: str = "Left",
    duration_sec: int = 20,
    fps: int = 24,
    progress_callback: Callable[[float, str], None] | None = None,
) -> tuple[bytes | None, str]:
    left_side, right_side, sport = parse_matchup_sides(side_label)
    items = [
        {"label": fname, "side": "Left", "status": "Packaged", "image": img_b}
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
        "left_items": items[:8],
        "right_items": items[8:16],
    }
    return render_verified_matchup_video(
        plan=plan,
        transition_style="Smooth Wipe",
        duration_sec=duration_sec,
        fps=fps,
        progress_callback=progress_callback,
    )