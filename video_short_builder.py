from io import BytesIO
import math
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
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

USER_AGENT = "HamzixTechShortsStudio/6.0 (https://hamzixtech.local; hamza@hamzixtech.local)"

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
    sport = (
        "cricket"
        if any(k in low for k in ("cricket", "odi", "t20", "ipl", "psl", "world cup"))
        else "football"
    )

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
                if any(
                    bad in low_t
                    for bad in (
                        "list of ",
                        "season",
                        "tournament",
                        "cup",
                        "league",
                        "stadium",
                        "election",
                        "history of",
                    )
                ):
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
                    faces = FACE_CASCADE.detectMultiScale(
                        gray, scaleFactor=1.12, minNeighbors=2, minSize=(30, 30)
                    )
                    if len(faces) == 0:
                        return img_resp.content, f"Wiki ({title} • Soft)"
            return img_resp.content, f"Verified ({title})"
        except Exception:
            continue

    return None, "No image"


def _collect_side_eight(
    side_label: str, sport: str, side_tag: str, target_per_side: int = 8
) -> list[dict]:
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
            collected.append(
                {
                    "label": cand,
                    "side": side_tag,
                    "status": status,
                    "image": img_b,
                }
            )

    pad_idx = 1
    while len(collected) < target_per_side:
        extra_b, extra_st = _fetch_wiki_image(f"{side_label} {sport} #{pad_idx}", require_face=False)
        if not extra_b:
            extra_b, extra_st = _fetch_wiki_image(side_label, require_face=False)
        if extra_b:
            collected.append(
                {
                    "label": f"{side_label} #{pad_idx}",
                    "side": side_tag,
                    "status": f"{extra_st} (Slot {len(collected)+1})",
                    "image": extra_b,
                }
            )
            pad_idx += 1
        else:
            break

    return collected[:target_per_side]


def collect_sixteen_wiki_images(topic: str, per_side: int = 8) -> dict:
    """Fetches and verifies up to 16 images: 8 on Left side and 8 on Right side."""
    per_side = max(1, min(8, int(per_side)))
    left_side, right_side, sport = parse_matchup_sides(topic)

    left_items = _collect_side_eight(left_side, sport, side_tag="Left", target_per_side=per_side)
    right_items = _collect_side_eight(right_side, sport, side_tag="Right", target_per_side=per_side)

    combined_items: list[dict] = []
    for i in range(max(len(left_items), len(right_items))):
        if i < len(left_items):
            combined_items.append(left_items[i])
        if i < len(right_items):
            combined_items.append(right_items[i])

    idea_text = (
        f"Pro 9:16 split-screen Short for '{topic}' ({len(left_items)} Left [{left_side}] + "
        f"{len(right_items)} Right [{right_side}]): side emblems at top, zig-zag circular portraits "
        f"animating Left first, mid-video blurred callout break, then Right portraits with uploaded music."
    )
    prompt_text = (
        f"9:16 (1080x1920) Pro Split-Screen Short for '{left_side} vs {right_side}':\n"
        f"- Top Headers & Emblems: '{left_side}' (Red) vs '{right_side}' (Blue) with circular badges.\n"
        f"- Act 1 (Left Zig-Zag): Sequential circular pop-ins for {', '.join(x['label'] for x in left_items)}.\n"
        f"- Act 2 (Mid Callout): Blurred background with centered callout overlay.\n"
        f"- Act 3 (Right Zig-Zag): Sequential circular pop-ins for {', '.join(x['label'] for x in right_items)}.\n"
        f"- Audio: Uploaded background music attached via AAC."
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


def _make_pro_circle(
    img_bytes: bytes,
    size: int,
    ring_rgb: tuple[int, int, int],
    is_emblem: bool = False,
) -> Image.Image:
    """Creates a crisp circular portrait or emblem with soft shadow and double border."""
    shadow_pad = 12
    canvas_sz = size + shadow_pad * 2
    out = Image.new("RGBA", (canvas_sz, canvas_sz), (0, 0, 0, 0))

    # Drop shadow
    shadow = Image.new("RGBA", (canvas_sz, canvas_sz), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(shadow)
    s_draw.ellipse(
        (shadow_pad + 3, shadow_pad + 6, shadow_pad + size + 3, shadow_pad + size + 6),
        fill=(0, 0, 0, 125),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=6))
    out = Image.alpha_composite(out, shadow)

    with Image.open(BytesIO(img_bytes)) as im:
        rgb = im.convert("RGB")
        if is_emblem:
            fitted = ImageOps.contain(rgb, (size, size), method=Image.Resampling.LANCZOS)
            bg_disc = Image.new("RGB", (size, size), (255, 255, 255))
            bg_disc.paste(fitted, ((size - fitted.width) // 2, (size - fitted.height) // 2))
            disc = bg_disc
        else:
            disc = ImageOps.fit(
                rgb, (size, size), method=Image.Resampling.LANCZOS, centering=(0.5, 0.2)
            )

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)

    circle_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    circle_layer.paste(disc, (0, 0), mask)

    c_draw = ImageDraw.Draw(circle_layer)
    c_draw.ellipse((2, 2, size - 3, size - 3), outline=(255, 255, 255, 255), width=6)
    c_draw.ellipse((7, 7, size - 8, size - 8), outline=(*ring_rgb, 240), width=3)

    out.paste(circle_layer, (shadow_pad, shadow_pad), circle_layer)
    return out


def _draw_pro_header(
    draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, title: str, subtitle: str
):
    """Draws clean high-contrast side title & sub-label at top of each half."""
    font = ImageFont.load_default()
    t_str = title.upper()[:18]
    s_str = subtitle.upper()[:22]

    for txt, rel_y, scale, fill_rgba in (
        (t_str, y0, 3, (255, 255, 255, 255)),
        (s_str, y0 + 38, 2, (254, 240, 138, 255)),
    ):
        bbox = draw.textbbox((0, 0), txt, font=font)
        tw = max(bbox[2] - bbox[0], 10)
        th = max(bbox[3] - bbox[1], 10)
        t_img = Image.new("RGBA", (tw + 8, th + 6), (0, 0, 0, 0))
        ImageDraw.Draw(t_img).text((4, 3), txt, fill=fill_rgba, font=font)
        sw = tw * scale
        sh = th * scale
        t_scaled = t_img.resize((sw, sh), Image.Resampling.NEAREST)
        cx = (x0 + x1) // 2 - sw // 2
        # Subtle dark backing for legibility
        draw._image.paste(t_scaled, (cx + 2, rel_y + 2), t_scaled)
        draw._image.paste(t_scaled, (cx, rel_y), t_scaled)


def _compute_zigzag_coords(
    side: str, idx: int, visual_size: int, width: int, height: int
) -> tuple[int, int]:
    """
    Computes zig-zag (staggered) non-overlapping positions below the top header + emblem.
    Matches the staggered left/right wave inside each half seen in the reference short.
    """
    half_w = width // 2
    start_y = 355
    end_y = height - 150
    usable_h = max(end_y - start_y, 400)

    # 7 portrait slots below the top emblem (1 emblem + 7 portraits = 8 side assets)
    rows = 7
    row_step = usable_h / rows
    cy = int(start_y + (idx + 0.5) * row_step)
    y = cy - visual_size // 2

    # Zig-zag horizontal wave within each half
    wave = -26 if (idx % 2 == 0) else 26
    if side == "Left":
        center_x = half_w // 2 + wave
    else:
        center_x = half_w + (width - half_w) // 2 + wave

    x = int(center_x - visual_size // 2)
    return x, y


def _render_callout_overlay(width: int, height: int, scale: float) -> Image.Image:
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 125))
    draw = ImageDraw.Draw(overlay)

    base_w = 720
    base_h = 240
    cw = max(90, int(base_w * scale))
    ch = max(45, int(base_h * scale))
    x0 = (width - cw) // 2
    y0 = (height - ch) // 2
    x1 = x0 + cw
    y1 = y0 + ch

    draw.rounded_rectangle(
        (x0, y0, x1, y1),
        radius=max(14, int(34 * scale)),
        fill=(15, 23, 42, 245),
        outline=(250, 204, 21, 255),
        width=max(2, int(6 * scale)),
    )

    font = ImageFont.load_default()
    for txt, rel_y, px_scale, col in (
        ("LIKE • SUBSCRIBE • BELL", 0.35, 3, (255, 255, 255, 255)),
        ("RIVAL SIDE REVEAL NEXT", 0.66, 2, (250, 204, 21, 255)),
    ):
        bbox = draw.textbbox((0, 0), txt, font=font)
        tw = max(bbox[2] - bbox[0], 10)
        th = max(bbox[3] - bbox[1], 10)
        t_img = Image.new("RGBA", (tw + 8, th + 6), (0, 0, 0, 0))
        ImageDraw.Draw(t_img).text((4, 3), txt, fill=col, font=font)
        sw = max(12, int(tw * px_scale * scale))
        sh = max(8, int(th * px_scale * scale))
        t_scaled = t_img.resize((sw, sh), Image.Resampling.NEAREST)
        overlay.paste(
            t_scaled, ((width - sw) // 2, y0 + int(ch * rel_y) - sh // 2), t_scaled
        )

    return overlay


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
    """
    Renders a professional 9:16 (1080x1920) split-screen Short with:
      - Red Left vs Blue Right split background and center divider
      - Top side headers + circular emblems
      - Zig-zag non-overlapping circular portraits (Left Act 1 -> Blur Callout Act 2 -> Right Act 3)
      - Smooth transition effects + uploaded audio attachment
    """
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
    total_frames = max(int(duration_sec * fps), fps * 6)

    # Rich crimson left / cobalt right split canvas
    base = Image.new("RGBA", (width, height), (15, 23, 42, 255))
    base.paste(Image.new("RGBA", (half_w, height), (214, 24, 24, 255)), (0, 0))
    base.paste(Image.new("RGBA", (width - half_w, height), (18, 64, 214, 255)), (half_w, 0))

    draw = ImageDraw.Draw(base)
    draw.rectangle((half_w - 3, 0, half_w + 3, height), fill=(255, 255, 255, 230))

    left_side = plan.get("left_side", "Left")
    right_side = plan.get("right_side", "Right")
    _draw_pro_header(draw, 16, 44, half_w - 16, left_side, "SQUAD")
    _draw_pro_header(draw, half_w + 16, 44, width - 16, right_side, "SQUAD")

    # Separate top emblem (index 0 if >=2 items) from zig-zag portrait stack
    emblem_sz = 148
    portrait_sz = 166
    shadow_pad = 12
    vis_emblem = emblem_sz + shadow_pad * 2
    vis_portrait = portrait_sz + shadow_pad * 2

    left_emblem: tuple[Image.Image, tuple[int, int]] | None = None
    left_portraits_raw = left_items
    if len(left_items) >= 2:
        left_emblem = (
            _make_pro_circle(left_items[0]["image"], emblem_sz, (250, 204, 21), is_emblem=True),
            (half_w // 2 - vis_emblem // 2, 138),
        )
        left_portraits_raw = left_items[1:8]

    right_emblem: tuple[Image.Image, tuple[int, int]] | None = None
    right_portraits_raw = right_items
    if len(right_items) >= 2:
        right_emblem = (
            _make_pro_circle(right_items[0]["image"], emblem_sz, (250, 204, 21), is_emblem=True),
            (half_w + (width - half_w) // 2 - vis_emblem // 2, 138),
        )
        right_portraits_raw = right_items[1:8]

    left_slots = [
        (
            _make_pro_circle(it["image"], portrait_sz, (255, 255, 255), is_emblem=False),
            _compute_zigzag_coords("Left", i, vis_portrait, width, height),
        )
        for i, it in enumerate(left_portraits_raw[:7])
    ]
    right_slots = [
        (
            _make_pro_circle(it["image"], portrait_sz, (255, 255, 255), is_emblem=False),
            _compute_zigzag_coords("Right", i, vis_portrait, width, height),
        )
        for i, it in enumerate(right_portraits_raw[:7])
    ]

    blur_duration = max(int(2.2 * fps), 24)
    blur_start = int(total_frames * 0.42)
    blur_end = min(total_frames - max(int(1.5 * fps), 18), blur_start + blur_duration)
    blur_end = max(blur_start + 12, blur_end)

    pop_frames = max(int(0.45 * fps), 8)

    left_span = max(blur_start - pop_frames - 4, max(len(left_slots), 1))
    left_step = max(left_span / max(len(left_slots), 1), 1.0)
    left_appear = [int(i * left_step) for i in range(len(left_slots))]

    right_span = max(total_frames - blur_end - pop_frames - 4, max(len(right_slots), 1))
    right_step = max(right_span / max(len(right_slots), 1), 1.0)
    right_appear = [blur_end + int(i * right_step) for i in range(len(right_slots))]

    transition_triggers = sorted(set(left_appear + [blur_start, blur_end] + right_appear))

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        silent_mp4 = tmp_path / "silent.mp4"
        final_mp4 = tmp_path / "final.mp4"

        writer = imageio.get_writer(
            str(silent_mp4), fps=fps, codec="libx264", quality=7, macro_block_size=None
        )
        prev_rgb: np.ndarray | None = None
        try:
            for f_idx in range(total_frames):
                frame = base.copy()

                if left_emblem is not None:
                    e_img, (ex, ey) = left_emblem
                    frame.paste(e_img, (ex, ey), e_img)
                if right_emblem is not None and f_idx >= blur_end:
                    e_img, (ex, ey) = right_emblem
                    frame.paste(e_img, (ex, ey), e_img)

                # Act 1: Left zig-zag portraits
                for idx, (c_img, (tx, ty)) in enumerate(left_slots):
                    sf = left_appear[idx]
                    if f_idx < sf:
                        continue
                    el = f_idx - sf
                    if el < pop_frames:
                        prog_t = el / pop_frames
                        scale = max(0.06, _ease_back(prog_t))
                        slide_y = int((1.0 - min(1.0, prog_t)) * 32)
                    else:
                        pulse_t = (f_idx - (sf + pop_frames)) / max(fps, 1)
                        scale = 1.0 + 0.02 * math.sin(pulse_t * 2.5 + idx)
                        slide_y = 0

                    nw = max(20, int(vis_portrait * scale))
                    nh = max(20, int(vis_portrait * scale))
                    rs = c_img.resize((nw, nh), Image.Resampling.BICUBIC)
                    ox = tx + (vis_portrait - nw) // 2
                    oy = ty + (vis_portrait - nh) // 2 + slide_y
                    frame.paste(rs, (ox, oy), rs)

                # Act 3: Right zig-zag portraits after blur callout
                if f_idx >= blur_end:
                    for idx, (c_img, (tx, ty)) in enumerate(right_slots):
                        sf = right_appear[idx]
                        if f_idx < sf:
                            continue
                        el = f_idx - sf
                        if el < pop_frames:
                            prog_t = el / pop_frames
                            scale = max(0.06, _ease_back(prog_t))
                            slide_y = int((1.0 - min(1.0, prog_t)) * 32)
                        else:
                            pulse_t = (f_idx - (sf + pop_frames)) / max(fps, 1)
                            scale = 1.0 + 0.02 * math.sin(pulse_t * 2.5 + idx)
                            slide_y = 0

                        nw = max(20, int(vis_portrait * scale))
                        nh = max(20, int(vis_portrait * scale))
                        rs = c_img.resize((nw, nh), Image.Resampling.BICUBIC)
                        ox = tx + (vis_portrait - nw) // 2
                        oy = ty + (vis_portrait - nh) // 2 + slide_y
                        frame.paste(rs, (ox, oy), rs)

                # Act 2: Mid-video blurred callout
                if blur_start <= f_idx < blur_end:
                    blurred_bg = (
                        frame.convert("RGB")
                        .filter(ImageFilter.GaussianBlur(radius=14))
                        .convert("RGBA")
                    )
                    rel_pos = (f_idx - blur_start) / max(blur_end - blur_start, 1)
                    callout_scale = (
                        _ease_back(min(1.0, rel_pos * 2.5))
                        if rel_pos < 0.4
                        else 1.0 + 0.02 * math.sin(rel_pos * math.pi * 4)
                    )
                    overlay = _render_callout_overlay(width, height, max(0.2, callout_scale))
                    frame = Image.alpha_composite(blurred_bg, overlay)

                cur_rgb = np.asarray(frame.convert("RGB"))

                if prev_rgb is not None:
                    for sf in transition_triggers:
                        if 0 <= (f_idx - sf) < 6:
                            alpha = (f_idx - sf + 1) / 6.0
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
                                cur_rgb = np.clip(
                                    prev_rgb * (1.0 - alpha) + cur_rgb * alpha, 0, 255
                                ).astype(np.uint8)
                            break

                prev_rgb = cur_rgb
                writer.append_data(cur_rgb)

                if progress_callback and f_idx % max(fps // 2, 1) == 0:
                    progress_callback(
                        min(0.84, 0.84 * ((f_idx + 1) / total_frames)),
                        f"Rendering 9:16 frames ({int(((f_idx + 1) / total_frames) * 100)}%)...",
                    )
        finally:
            writer.close()

        audio_status = "No music file uploaded (silent MP4)"
        if custom_music_bytes:
            if progress_callback:
                progress_callback(0.92, "Attaching uploaded music track...")
            safe_ext = (
                custom_music_ext
                if custom_music_ext.startswith(".")
                else f".{custom_music_ext or 'mp3'}"
            )
            audio_path = tmp_path / f"uploaded_music{safe_ext}"
            audio_path.write_bytes(custom_music_bytes)
            if _mux_audio(silent_mp4, audio_path, final_mp4):
                out_bytes = final_mp4.read_bytes()
                audio_status = "Uploaded music attached"
            else:
                out_bytes = silent_mp4.read_bytes()
                audio_status = "Audio muxing failed; exported video without audio"
        else:
            out_bytes = silent_mp4.read_bytes()

    if progress_callback:
        progress_callback(1.0, "Completed")

    return out_bytes, audio_status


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