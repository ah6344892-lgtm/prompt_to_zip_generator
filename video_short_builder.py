from io import BytesIO
import hashlib
import math
from pathlib import Path
import random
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

USER_AGENT = "HamzixTechShortsStudio/15.0 (https://hamzixtech.local; hamza@hamzixtech.local)"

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
            "Saddam Hussain",
            "Zesh Rehman",
            "Mahmood Khan",
            "Atif Bashir",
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
            "Saim Ayub",
            "Abrar Ahmed",
            "Iftikhar Ahmed",
            "Salman Agha",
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
            "Subhasish Bose",
            "Rahul Bheke",
            "Manvir Singh",
            "Liston Colaco",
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
            "Rishabh Pant",
            "Suryakumar Yadav",
            "Kuldeep Yadav",
            "Axar Patel",
        ],
    },
}

ACCENT_PALETTES: dict[str, tuple[int, int, int]] = {
    "Gold": (250, 204, 21),
    "Crimson": (248, 113, 113),
    "Cobalt": (96, 165, 250),
    "Emerald": (52, 211, 153),
}

FONT_CANDIDATES: list[str] = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/seguibld.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]


def _load_ttf(size: int) -> ImageFont.ImageFont:
    for path in FONT_CANDIDATES:
        try:
            p = Path(path)
            if p.exists():
                return ImageFont.truetype(str(p), size=size)
        except Exception:
            continue
    return ImageFont.load_default()


def _http_get(url: str, params: dict | None = None, timeout: int = 15):
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json,audio/*,image/*,*/*;q=0.8"}
    try:
        r = requests.get(url, params=params, headers=headers, timeout=timeout)
        if r.status_code == 200:
            return r
    except Exception:
        pass
    return None


def _image_signature(img_bytes: bytes) -> str:
    try:
        with Image.open(BytesIO(img_bytes)) as im:
            small = im.convert("RGB").resize((24, 24), Image.Resampling.BILINEAR)
            arr = np.asarray(small, dtype=np.uint8).tobytes()
            return hashlib.sha256(arr).hexdigest()
    except Exception:
        return hashlib.sha256(img_bytes).hexdigest()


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


def build_shorts_metadata(plan: dict) -> dict:
    left_s = plan.get("left_side", "Left")
    right_s = plan.get("right_side", "Right")
    sport = plan.get("sport", "football")
    left_names = [x.get("label", "") for x in plan.get("left_items", []) if x.get("selected", True)][:7]
    right_names = [x.get("label", "") for x in plan.get("right_items", []) if x.get("selected", True)][:7]

    clean_l = re.sub(r"[^A-Za-z0-9]", "", left_s) or "SideA"
    clean_r = re.sub(r"[^A-Za-z0-9]", "", right_s) or "SideB"
    clean_sp = "Cricket" if sport == "cricket" else "Football"

    title = f"{left_s} vs {right_s} | Ultimate {clean_sp} Showdown #Shorts"
    desc = (
        f"🔥 {left_s} vs {right_s} — Who takes the crown?\n\n"
        f"🔴 {left_s}: {', '.join(left_names) if left_names else 'Lineup'}\n"
        f"🔵 {right_s}: {', '.join(right_names) if right_names else 'Lineup'}\n\n"
        f"👇 Drop your pick in the comments and subscribe for more 9:16 matchups!"
    )
    tags = f"#{clean_l}Vs{clean_r} #{clean_l} #{clean_r} #{clean_sp}Shorts #Shorts #Comparison"
    return {"title": title, "description": desc, "hashtags": tags}


def search_external_music_tracks(query: str, limit: int = 8) -> list[dict]:
    """Fetches real music/audio tracks from Wikimedia Commons and Internet Archive."""
    clean_q = " ".join(query.strip().split()) or "instrumental beat"
    tracks: list[dict] = []
    seen_urls: set[str] = set()

    # 1. Wikimedia Commons audio files
    w_resp = _http_get(
        "https://commons.wikimedia.org/w/api.php",
        params={
            "action": "query",
            "generator": "search",
            "gsrnamespace": 6,
            "gsrsearch": f"{clean_q} filetype:audio",
            "gsrlimit": limit + 6,
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "format": "json",
        },
        timeout=15,
    )
    if w_resp is not None:
        try:
            pages = list(w_resp.json().get("query", {}).get("pages", {}).values())
            for page in pages:
                title = page.get("title", "").replace("File:", "").strip()
                ii_list = page.get("imageinfo") or []
                if not ii_list:
                    continue
                ii = ii_list[0]
                url = ii.get("url", "")
                size_b = int(ii.get("size") or 0)
                if not url or url in seen_urls:
                    continue
                if size_b < 25000 or size_b > 28_000_000:
                    continue
                low_u = url.lower()
                ext = ".mp3"
                for cand_ext in (".mp3", ".ogg", ".oga", ".wav", ".opus", ".m4a"):
                    if low_u.endswith(cand_ext):
                        ext = ".ogg" if cand_ext == ".oga" else cand_ext
                        break
                seen_urls.add(url)
                tracks.append(
                    {
                        "title": title[:68] or "Wikimedia Track",
                        "source": "Wikimedia Commons",
                        "url": url,
                        "ext": ext,
                        "size_mb": round(size_b / (1024 * 1024), 2),
                    }
                )
                if len(tracks) >= limit:
                    return tracks
        except Exception:
            pass

    # 2. Internet Archive audio items
    ia_resp = _http_get(
        "https://archive.org/advancedsearch.php",
        params={
            "q": f"({clean_q}) AND mediatype:(audio)",
            "fl[]": ["identifier", "title"],
            "rows": 8,
            "page": 1,
            "output": "json",
        },
        timeout=15,
    )
    if ia_resp is not None:
        try:
            docs = ia_resp.json().get("response", {}).get("docs", [])
            for doc in docs:
                if len(tracks) >= limit:
                    break
                ident = doc.get("identifier")
                if not ident:
                    continue
                meta_resp = _http_get(f"https://archive.org/metadata/{ident}/files", timeout=12)
                if meta_resp is None:
                    continue
                files = meta_resp.json().get("result", [])
                for f_info in files:
                    fname = f_info.get("name", "")
                    low_f = fname.lower()
                    if not any(low_f.endswith(e) for e in (".mp3", ".ogg", ".wav", ".m4a")):
                        continue
                    try:
                        f_size = int(f_info.get("size") or 0)
                    except Exception:
                        f_size = 0
                    if f_size < 25000 or f_size > 25_000_000:
                        continue
                    dl_url = f"https://archive.org/download/{ident}/{requests.utils.quote(fname)}"
                    if dl_url in seen_urls:
                        continue
                    seen_urls.add(dl_url)
                    ext = Path(fname).suffix.lower() or ".mp3"
                    nice_title = str(doc.get("title") or fname)[:68]
                    tracks.append(
                        {
                            "title": nice_title,
                            "source": "Internet Archive",
                            "url": dl_url,
                            "ext": ext,
                            "size_mb": round(f_size / (1024 * 1024), 2) if f_size else 0.0,
                        }
                    )
                    break
        except Exception:
            pass

    return tracks[:limit]


def download_external_track(track_url: str) -> tuple[bytes | None, str]:
    resp = _http_get(track_url, timeout=25)
    if resp is None or len(resp.content) < 10000:
        return None, "Could not download external music track."
    return resp.content, "Downloaded external track"


def _match_side_key(side_label: str) -> str | None:
    s = side_label.strip().lower()
    for key, info in KNOWN_ROSTERS.items():
        if s == key or any(a in s.split() or s == a for a in info["aliases"]):
            return key
    return None


def _search_side_candidates(
    side_label: str, sport: str, count_needed: int = 8, rng: random.Random | None = None
) -> list[str]:
    rng = rng or random.Random()
    key = _match_side_key(side_label)
    roster_list: list[str] = []
    if key and key in KNOWN_ROSTERS:
        roster_list = list(KNOWN_ROSTERS[key].get(sport, KNOWN_ROSTERS[key]["football"]))
        rng.shuffle(roster_list)

    queries = [
        f"{side_label} {sport} players",
        f"{side_label} {sport} squad",
        f"{side_label} national {sport} team",
        f"{side_label} athletes",
        f"{side_label} {sport}",
    ]
    rng.shuffle(queries)

    wiki_hits: list[str] = []
    for q in queries:
        if len(wiki_hits) >= count_needed + 18:
            break
        offset = rng.choice([0, 5, 10, 15])
        resp = _http_get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": q,
                "srlimit": 15,
                "sroffset": offset,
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
                        "flag of",
                        "coat of arms",
                    )
                ):
                    continue
                if title not in wiki_hits and title not in roster_list:
                    wiki_hits.append(title)
        except Exception:
            continue

    rng.shuffle(wiki_hits)
    return roster_list + wiki_hits


def _fetch_unique_wiki_image(
    query_text: str,
    seen_signatures: set[str],
    rng: random.Random,
    require_face: bool = True,
) -> tuple[bytes | None, str, str | None]:
    resp = _http_get(
        "https://en.wikipedia.org/w/api.php",
        params={
            "action": "query",
            "generator": "search",
            "gsrsearch": query_text,
            "gsrlimit": 8,
            "prop": "pageimages",
            "piprop": "thumbnail",
            "pithumbsize": 760,
            "format": "json",
        },
    )
    if resp is None:
        return None, "Lookup failed", None

    try:
        pages = list(resp.json().get("query", {}).get("pages", {}).values())
    except Exception:
        return None, "Parse failed", None

    rng.shuffle(pages)
    for page in pages:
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

        sig = _image_signature(img_resp.content)
        if sig in seen_signatures:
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
                        return img_resp.content, f"Unique Wiki ({title} • Soft)", sig
            return img_resp.content, f"Unique Verified ({title})", sig
        except Exception:
            continue

    return None, "No unique image", None


def _collect_side_unique(
    side_label: str,
    sport: str,
    side_tag: str,
    seen_signatures: set[str],
    used_labels: set[str],
    rng: random.Random,
    target_per_side: int = 7,
) -> list[dict]:
    candidates = _search_side_candidates(side_label, sport, count_needed=target_per_side, rng=rng)
    collected: list[dict] = []

    for cand in candidates:
        if len(collected) >= target_per_side:
            break
        lbl_key = f"{side_tag}:{cand}".lower()
        if lbl_key in used_labels:
            continue

        img_b, status, sig = _fetch_unique_wiki_image(
            f"{cand} {side_label}", seen_signatures=seen_signatures, rng=rng, require_face=True
        )
        if not img_b:
            img_b, status, sig = _fetch_unique_wiki_image(
                cand, seen_signatures=seen_signatures, rng=rng, require_face=False
            )

        if img_b and sig:
            seen_signatures.add(sig)
            used_labels.add(lbl_key)
            collected.append(
                {
                    "label": cand,
                    "side": side_tag,
                    "status": status,
                    "image": img_b,
                    "sig": sig,
                    "selected": True,
                }
            )

    extra_queries = [
        f"{side_label} {sport} biography",
        f"{side_label} {sport} club",
        f"{side_label} sports personality",
        f"{side_label} champion",
        f"{side_label} team",
        f"{sport} player",
    ]
    rng.shuffle(extra_queries)
    q_idx = 0
    while len(collected) < target_per_side and q_idx < len(extra_queries) * 2:
        q = extra_queries[q_idx % len(extra_queries)]
        q_idx += 1
        img_b, status, sig = _fetch_unique_wiki_image(
            q, seen_signatures=seen_signatures, rng=rng, require_face=False
        )
        if img_b and sig:
            seen_signatures.add(sig)
            slot_lbl = f"{side_label} Pick #{len(collected) + 1}"
            collected.append(
                {
                    "label": slot_lbl,
                    "side": side_tag,
                    "status": f"{status} (Unique)",
                    "image": img_b,
                    "sig": sig,
                    "selected": True,
                }
            )

    return collected[:target_per_side]


def collect_sixteen_wiki_images(topic: str, per_side: int = 7) -> dict:
    per_side = max(1, min(8, int(per_side)))
    left_side, right_side, sport = parse_matchup_sides(topic)
    rng = random.Random()
    seen_signatures: set[str] = set()
    used_labels: set[str] = set()

    left_items = _collect_side_unique(
        left_side,
        sport,
        side_tag="Left",
        seen_signatures=seen_signatures,
        used_labels=used_labels,
        rng=rng,
        target_per_side=per_side,
    )
    right_items = _collect_side_unique(
        right_side,
        sport,
        side_tag="Right",
        seen_signatures=seen_signatures,
        used_labels=used_labels,
        rng=rng,
        target_per_side=per_side,
    )

    combined_items: list[dict] = []
    for i in range(max(len(left_items), len(right_items))):
        if i < len(left_items):
            combined_items.append(left_items[i])
        if i < len(right_items):
            combined_items.append(right_items[i])

    idea_text = (
        f"Studio 9:16 split-screen Short for '{topic}' ({len(left_items)} Left [{left_side}] + "
        f"{len(right_items)} Right [{right_side}]): unique images per run, face-centered circles, "
        f"zig-zag stack with rank pills, intro hook, blur callout, finale card, and external/custom audio."
    )
    prompt_text = (
        f"9:16 (1080x1920) Studio Split-Screen Short for '{left_side} vs {right_side}':\n"
        f"- Left ({left_side}): {', '.join(x['label'] for x in left_items)}\n"
        f"- Right ({right_side}): {', '.join(x['label'] for x in right_items)}\n"
        f"- Production: Unique slots, smart face centering, intro hook, blur callout, finale card, external audio mix."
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


def _detect_face_centering(rgb_img: Image.Image) -> tuple[float, float]:
    if not HAS_CV2 or FACE_CASCADE is None:
        return (0.5, 0.22)
    try:
        prev = rgb_img.copy()
        prev.thumbnail((420, 420))
        gray = cv2.cvtColor(np.array(prev), cv2.COLOR_RGB2GRAY)
        faces = FACE_CASCADE.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=2, minSize=(24, 24))
        if len(faces) > 0:
            x, y, w, h = max(faces, key=lambda r: r[2] * r[3])
            cx = min(0.85, max(0.15, float((x + w * 0.5) / max(prev.width, 1))))
            cy = min(0.75, max(0.12, float((y + h * 0.42) / max(prev.height, 1))))
            return (cx, cy)
    except Exception:
        pass
    return (0.5, 0.22)


def _apply_visual_filter(img: Image.Image, filter_name: str) -> Image.Image:
    if filter_name == "Vibrant Punch":
        arr = np.asarray(img.convert("RGB"), dtype=np.float32)
        mean = arr.mean(axis=(0, 1), keepdims=True)
        arr = np.clip((arr - mean) * 1.18 + mean + 6.0, 0, 255).astype(np.uint8)
        return Image.fromarray(arr, mode="RGB")
    if filter_name == "Crisp Contrast":
        arr = np.asarray(img.convert("RGB"), dtype=np.float32)
        arr = np.clip((arr - 128.0) * 1.24 + 128.0, 0, 255).astype(np.uint8)
        return Image.fromarray(arr, mode="RGB")
    if filter_name == "Noir Studio":
        gray = img.convert("L")
        arr = np.asarray(gray, dtype=np.float32)
        arr = np.clip((arr - 128.0) * 1.22 + 128.0, 0, 255).astype(np.uint8)
        return Image.fromarray(arr, mode="L").convert("RGB")
    return img.convert("RGB")


def _make_pro_card(
    img_bytes: bytes,
    size: int,
    ring_rgb: tuple[int, int, int],
    caption_text: str,
    rank_num: int | None = None,
    show_label: bool = True,
    filter_name: str = "Vibrant Punch",
    is_emblem: bool = False,
) -> Image.Image:
    shadow_pad = 12
    pill_h = 34 if (show_label and not is_emblem) else 0
    canvas_w = size + shadow_pad * 2 + 28
    canvas_h = size + shadow_pad * 2 + pill_h
    out = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

    cx0 = (canvas_w - size) // 2
    cy0 = shadow_pad

    shadow = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse(
        (cx0 + 3, cy0 + 6, cx0 + size + 3, cy0 + size + 6),
        fill=(0, 0, 0, 135),
    )
    out = Image.alpha_composite(out, shadow.filter(ImageFilter.GaussianBlur(radius=6)))

    with Image.open(BytesIO(img_bytes)) as im:
        filtered = _apply_visual_filter(im, filter_name)
        if is_emblem:
            fitted = ImageOps.contain(filtered, (size, size), method=Image.Resampling.LANCZOS)
            disc = Image.new("RGB", (size, size), (255, 255, 255))
            disc.paste(fitted, ((size - fitted.width) // 2, (size - fitted.height) // 2))
        else:
            focus = _detect_face_centering(filtered)
            disc = ImageOps.fit(
                filtered, (size, size), method=Image.Resampling.LANCZOS, centering=focus
            )

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)

    circle_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    circle_layer.paste(disc, (0, 0), mask)
    c_draw = ImageDraw.Draw(circle_layer)
    c_draw.ellipse((2, 2, size - 3, size - 3), outline=(255, 255, 255, 255), width=6)
    c_draw.ellipse((7, 7, size - 8, size - 8), outline=(*ring_rgb, 245), width=3)

    out.paste(circle_layer, (cx0, cy0), circle_layer)

    if rank_num is not None and not is_emblem:
        r_txt = f"#{rank_num}"
        r_font = _load_ttf(14)
        r_draw = ImageDraw.Draw(out)
        rb = r_draw.textbbox((0, 0), r_txt, font=r_font)
        rw, rh = rb[2] - rb[0], rb[3] - rb[1]
        badge_d = max(rw + 12, rh + 10, 26)
        bx0 = cx0 + size - badge_d + 4
        by0 = cy0 - 2
        r_draw.ellipse(
            (bx0, by0, bx0 + badge_d, by0 + badge_d),
            fill=(15, 23, 42, 245),
            outline=(*ring_rgb, 255),
            width=2,
        )
        r_draw.text(
            (bx0 + (badge_d - rw) // 2, by0 + (badge_d - rh) // 2 - 1),
            r_txt,
            fill=(255, 255, 255, 255),
            font=r_font,
        )

    if show_label and not is_emblem and caption_text:
        short_lbl = caption_text[:18]
        font = _load_ttf(17)
        p_draw = ImageDraw.Draw(out)
        bbox = p_draw.textbbox((0, 0), short_lbl, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        pw = min(canvas_w - 8, tw + 22)
        ph = max(26, th + 10)
        px0 = (canvas_w - pw) // 2
        py0 = cy0 + size - 6
        p_draw.rounded_rectangle(
            (px0, py0, px0 + pw, py0 + ph),
            radius=ph // 2,
            fill=(10, 15, 29, 235),
            outline=(255, 255, 255, 220),
            width=2,
        )
        p_draw.text(
            ((canvas_w - tw) // 2, py0 + (ph - th) // 2 - 1),
            short_lbl,
            fill=(255, 255, 255, 255),
            font=font,
        )

    return out


def _build_split_arena_canvas(
    width: int, height: int, left_side: str, right_side: str, accent_rgb: tuple[int, int, int]
) -> Image.Image:
    y_grad = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    left_top = np.array([220.0, 26.0, 26.0], dtype=np.float32)
    left_bot = np.array([115.0, 10.0, 18.0], dtype=np.float32)
    right_top = np.array([24.0, 78.0, 224.0], dtype=np.float32)
    right_bot = np.array([10.0, 28.0, 118.0], dtype=np.float32)

    half_w = width // 2
    left_col = np.clip(left_top * (1.0 - y_grad) + left_bot * y_grad, 0, 255).astype(np.uint8)
    right_col = np.clip(right_top * (1.0 - y_grad) + right_bot * y_grad, 0, 255).astype(np.uint8)

    left_arr = np.broadcast_to(left_col, (height, half_w, 3)).copy()
    right_arr = np.broadcast_to(right_col, (height, width - half_w, 3)).copy()
    canvas_rgb = np.concatenate([left_arr, right_arr], axis=1)
    canvas = Image.fromarray(canvas_rgb, mode="RGB").convert("RGBA")

    draw = ImageDraw.Draw(canvas)
    for gy in range(360, height - 100, 180):
        draw.line((24, gy, half_w - 24, gy), fill=(255, 255, 255, 24), width=1)
        draw.line((half_w + 24, gy, width - 24, gy), fill=(255, 255, 255, 24), width=1)

    draw.rectangle((half_w - 3, 0, half_w + 3, height), fill=(255, 255, 255, 240))

    vs_font = _load_ttf(26)
    vs_txt = "VS"
    vb = draw.textbbox((0, 0), vs_txt, font=vs_font)
    vw, vh = vb[2] - vb[0], vb[3] - vb[1]
    vy = height // 2
    draw.ellipse(
        (half_w - 40, vy - 40, half_w + 40, vy + 40),
        fill=(15, 23, 42, 248),
        outline=(*accent_rgb, 255),
        width=4,
    )
    draw.text((half_w - vw // 2, vy - vh // 2 - 2), vs_txt, fill=(*accent_rgb, 255), font=vs_font)

    h_font = _load_ttf(34)
    s_font = _load_ttf(19)
    for x0, x1, title, sub in (
        (16, half_w - 16, left_side.upper()[:16], "SIDE A"),
        (half_w + 16, width - 16, right_side.upper()[:16], "SIDE B"),
    ):
        tb = draw.textbbox((0, 0), title, font=h_font)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        cx = (x0 + x1) // 2
        draw.text((cx - tw // 2 + 2, 42), title, fill=(0, 0, 0, 165), font=h_font)
        draw.text((cx - tw // 2, 40), title, fill=(255, 255, 255, 255), font=h_font)

        sb = draw.textbbox((0, 0), sub, font=s_font)
        sw = sb[2] - sb[0]
        draw.text((cx - sw // 2, 82), sub, fill=(*accent_rgb, 255), font=s_font)

    return canvas


def _compute_zigzag_coords(
    side: str, idx: int, slot_count: int, card_w: int, card_h: int, width: int, height: int
) -> tuple[int, int]:
    half_w = width // 2
    start_y = 355
    end_y = height - 115
    usable_h = max(end_y - start_y, 400)

    rows = max(slot_count, 1)
    row_step = usable_h / rows
    cy = int(start_y + (idx + 0.5) * row_step)
    y = cy - card_h // 2

    wave = -24 if (idx % 2 == 0) else 24
    if side == "Left":
        center_x = half_w // 2 + wave
    else:
        center_x = half_w + (width - half_w) // 2 + wave

    x = int(center_x - card_w // 2)
    return x, y


def _render_intro_hook_overlay(
    width: int, height: int, left_side: str, right_side: str, scale: float, accent_rgb: tuple[int, int, int]
) -> Image.Image:
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 120))
    draw = ImageDraw.Draw(overlay)

    bw = max(140, int(820 * scale))
    bh = max(70, int(240 * scale))
    x0 = (width - bw) // 2
    y0 = (height - bh) // 2
    x1 = x0 + bw
    y1 = y0 + bh

    draw.rounded_rectangle(
        (x0, y0, x1, y1),
        radius=max(16, int(34 * scale)),
        fill=(10, 15, 29, 245),
        outline=(*accent_rgb, 255),
        width=max(2, int(5 * scale)),
    )
    f1 = _load_ttf(max(14, int(32 * scale)))
    f2 = _load_ttf(max(11, int(21 * scale)))
    t1 = f"{left_side.upper()[:14]}  VS  {right_side.upper()[:14]}"
    b1 = draw.textbbox((0, 0), t1, font=f1)
    w1, h1 = b1[2] - b1[0], b1[3] - b1[1]
    draw.text(((width - w1) // 2, y0 + int(bh * 0.34) - h1 // 2), t1, fill=(255, 255, 255, 255), font=f1)

    t2 = "ULTIMATE 9:16 SHOWDOWN"
    b2 = draw.textbbox((0, 0), t2, font=f2)
    w2, h2 = b2[2] - b2[0], b2[3] - b2[1]
    draw.text(((width - w2) // 2, y0 + int(bh * 0.67) - h2 // 2), t2, fill=(*accent_rgb, 255), font=f2)
    return overlay


def _render_callout_overlay(
    width: int, height: int, scale: float, accent_rgb: tuple[int, int, int]
) -> Image.Image:
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 130))
    draw = ImageDraw.Draw(overlay)

    base_w = 740
    base_h = 230
    cw = max(100, int(base_w * scale))
    ch = max(50, int(base_h * scale))
    x0 = (width - cw) // 2
    y0 = (height - ch) // 2
    x1 = x0 + cw
    y1 = y0 + ch

    draw.rounded_rectangle(
        (x0, y0, x1, y1),
        radius=max(14, int(32 * scale)),
        fill=(15, 23, 42, 245),
        outline=(*accent_rgb, 255),
        width=max(2, int(5 * scale)),
    )

    main_font = _load_ttf(max(14, int(34 * scale)))
    sub_font = _load_ttf(max(11, int(22 * scale)))

    t1 = "LIKE • SUBSCRIBE • BELL"
    b1 = draw.textbbox((0, 0), t1, font=main_font)
    w1, h1 = b1[2] - b1[0], b1[3] - b1[1]
    draw.text(((width - w1) // 2, y0 + int(ch * 0.34) - h1 // 2), t1, fill=(255, 255, 255, 255), font=main_font)

    t2 = "RIVAL SIDE REVEAL NEXT"
    b2 = draw.textbbox((0, 0), t2, font=sub_font)
    w2, h2 = b2[2] - b2[0], b2[3] - b2[1]
    draw.text(((width - w2) // 2, y0 + int(ch * 0.67) - h2 // 2), t2, fill=(*accent_rgb, 255), font=sub_font)

    return overlay


def _render_finale_banner(
    width: int, height: int, left_side: str, right_side: str, accent_rgb: tuple[int, int, int]
) -> Image.Image:
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 95))
    draw = ImageDraw.Draw(overlay)
    bw, bh = 860, 150
    x0 = (width - bw) // 2
    y0 = height - bh - 76
    x1 = x0 + bw
    y1 = y0 + bh
    draw.rounded_rectangle(
        (x0, y0, x1, y1),
        radius=26,
        fill=(10, 15, 29, 240),
        outline=(*accent_rgb, 255),
        width=4,
    )
    f_main = _load_ttf(30)
    f_sub = _load_ttf(20)
    txt1 = f"{left_side.upper()}  VS  {right_side.upper()}"
    b1 = draw.textbbox((0, 0), txt1, font=f_main)
    w1 = b1[2] - b1[0]
    draw.text(((width - w1) // 2, y0 + 28), txt1, fill=(255, 255, 255, 255), font=f_main)

    txt2 = "WHO TAKES THE CROWN? COMMENT BELOW"
    b2 = draw.textbbox((0, 0), txt2, font=f_sub)
    w2 = b2[2] - b2[0]
    draw.text(((width - w2) // 2, y0 + 84), txt2, fill=(*accent_rgb, 255), font=f_sub)
    return overlay


def _draw_timeline_bar(frame_rgb: np.ndarray, progress_frac: float, accent_rgb: tuple[int, int, int]) -> np.ndarray:
    out = frame_rgb.copy()
    h, w, _ = out.shape
    bar_h = 8
    y0 = h - bar_h
    out[y0:h, 0:w] = np.array([15, 23, 42], dtype=np.uint8)
    fill_w = max(0, min(w, int(w * progress_frac)))
    if fill_w > 0:
        out[y0:h, 0:fill_w] = np.array(accent_rgb, dtype=np.uint8)
    return out


def _mux_audio(
    silent_mp4: Path,
    audio_file: Path,
    out_mp4: Path,
    duration_sec: float,
    volume: float = 0.85,
    fade_sec: float = 1.2,
    loop_audio: bool = True,
) -> bool:
    if not HAS_IMAGEIO or imageio_ffmpeg is None:
        return False
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    fade_out_start = max(0.0, duration_sec - fade_sec)
    af_expr = (
        f"volume={max(0.1, min(1.5, volume))},"
        f"afade=t=in:st=0:d={fade_sec},"
        f"afade=t=out:st={fade_out_start:.2f}:d={fade_sec}"
    )
    cmd = [exe, "-y", "-i", str(silent_mp4)]
    if loop_audio:
        cmd.extend(["-stream_loop", "-1"])
    cmd.extend([
        "-i",
        str(audio_file),
        "-t",
        f"{duration_sec:.2f}",
        "-af",
        af_expr,
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        str(out_mp4),
    ])
    res = subprocess.run(cmd, capture_output=True, text=True)
    return res.returncode == 0 and out_mp4.exists() and out_mp4.stat().st_size > 0


def _ease_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def _select_unique_items(items: list[dict], limit: int) -> list[dict]:
    selected_only: list[dict] = []
    seen_sigs: set[str] = set()
    for it in items:
        if not it.get("selected", True):
            continue
        img_b = it.get("image")
        if not img_b:
            continue
        sig = it.get("sig") or _image_signature(img_b)
        if sig in seen_sigs:
            continue
        seen_sigs.add(sig)
        selected_only.append(it)
        if len(selected_only) >= limit:
            break
    return selected_only


def render_verified_matchup_video(
    plan: dict,
    transition_style: str = "Smooth Wipe",
    visual_filter: str = "Vibrant Punch",
    accent_color: str = "Gold",
    show_labels: bool = True,
    show_ranks: bool = True,
    show_intro_hook: bool = True,
    images_per_side: int = 7,
    music_volume: float = 0.85,
    loop_music: bool = True,
    duration_sec: int = 24,
    fps: int = 24,
    selected_music_bytes: bytes | None = None,
    selected_music_ext: str = ".mp3",
    selected_music_label: str = "",
    progress_callback: Callable[[float, str], None] | None = None,
) -> tuple[bytes | None, str]:
    if not HAS_IMAGEIO or imageio is None:
        return None, "Install `imageio` and `imageio-ffmpeg` to render MP4."

    cap_side = max(1, min(8, int(images_per_side)))
    left_items = _select_unique_items(plan.get("left_items", []), limit=cap_side)
    right_items = _select_unique_items(plan.get("right_items", []), limit=cap_side)

    if not left_items and not right_items:
        fallback = _select_unique_items(plan.get("items", []), limit=cap_side * 2)
        left_items = fallback[:cap_side]
        right_items = fallback[cap_side : cap_side * 2]

    if not left_items and not right_items:
        return None, "No selected unique images available to render the video."

    accent_rgb = ACCENT_PALETTES.get(accent_color, (250, 204, 21))
    width, height = 1080, 1920
    half_w = width // 2
    total_frames = max(int(duration_sec * fps), fps * 6)

    left_side = plan.get("left_side", "Left")
    right_side = plan.get("right_side", "Right")
    base = _build_split_arena_canvas(width, height, left_side, right_side, accent_rgb)
    finale_overlay = _render_finale_banner(width, height, left_side, right_side, accent_rgb)

    emblem_sz = 136
    portrait_sz = 152 if cap_side >= 7 else 160

    left_emblem: tuple[Image.Image, tuple[int, int]] | None = None
    left_portraits_raw = left_items
    if len(left_items) >= 2:
        e_card = _make_pro_card(
            left_items[0]["image"],
            emblem_sz,
            accent_rgb,
            left_items[0].get("label", ""),
            show_label=False,
            filter_name=visual_filter,
            is_emblem=True,
        )
        left_emblem = (e_card, (half_w // 2 - e_card.width // 2, 126))
        left_portraits_raw = left_items[1:]

    right_emblem: tuple[Image.Image, tuple[int, int]] | None = None
    right_portraits_raw = right_items
    if len(right_items) >= 2:
        e_card = _make_pro_card(
            right_items[0]["image"],
            emblem_sz,
            accent_rgb,
            right_items[0].get("label", ""),
            show_label=False,
            filter_name=visual_filter,
            is_emblem=True,
        )
        right_emblem = (e_card, (half_w + (width - half_w) // 2 - e_card.width // 2, 126))
        right_portraits_raw = right_items[1:]

    left_slots: list[tuple[Image.Image, tuple[int, int]]] = []
    l_count = max(len(left_portraits_raw), 1)
    for i, it in enumerate(left_portraits_raw):
        card = _make_pro_card(
            it["image"],
            portrait_sz,
            (254, 202, 202),
            it.get("label", ""),
            rank_num=(i + 1) if show_ranks else None,
            show_label=show_labels,
            filter_name=visual_filter,
            is_emblem=False,
        )
        left_slots.append(
            (card, _compute_zigzag_coords("Left", i, l_count, card.width, card.height, width, height))
        )

    right_slots: list[tuple[Image.Image, tuple[int, int]]] = []
    r_count = max(len(right_portraits_raw), 1)
    for i, it in enumerate(right_portraits_raw):
        card = _make_pro_card(
            it["image"],
            portrait_sz,
            (191, 219, 254),
            it.get("label", ""),
            rank_num=(i + 1) if show_ranks else None,
            show_label=show_labels,
            filter_name=visual_filter,
            is_emblem=False,
        )
        right_slots.append(
            (card, _compute_zigzag_coords("Right", i, r_count, card.width, card.height, width, height))
        )

    intro_end = max(int(1.6 * fps), 16) if show_intro_hook else 0
    blur_duration = max(int(2.2 * fps), 24)
    blur_start = max(intro_end + int(2.0 * fps), int(total_frames * 0.44))
    blur_end = min(total_frames - max(int(1.8 * fps), 20), blur_start + blur_duration)
    blur_end = max(blur_start + 12, blur_end)
    finale_start = max(blur_end + int(0.8 * fps), int(total_frames * 0.86))

    pop_frames = max(int(0.45 * fps), 8)

    left_start_f = intro_end
    left_span = max(blur_start - left_start_f - pop_frames - 4, max(len(left_slots), 1))
    left_step = max(left_span / max(len(left_slots), 1), 1.0)
    left_appear = [left_start_f + int(i * left_step) for i in range(len(left_slots))]

    right_span = max(finale_start - blur_end - pop_frames - 4, max(len(right_slots), 1))
    right_step = max(right_span / max(len(right_slots), 1), 1.0)
    right_appear = [blur_end + int(i * right_step) for i in range(len(right_slots))]

    transition_triggers = sorted(
        set(([intro_end] if show_intro_hook else []) + left_appear + [blur_start, blur_end, finale_start] + right_appear)
    )

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        silent_mp4 = tmp_path / "silent.mp4"
        final_mp4 = tmp_path / "final.mp4"

        writer = imageio.get_writer(
            str(silent_mp4),
            fps=fps,
            codec="libx264",
            quality=7,
            pixelformat="yuv420p",
            macro_block_size=None,
        )
        prev_rgb: np.ndarray | None = None
        try:
            for f_idx in range(total_frames):
                frame = base.copy()

                if left_emblem is not None and f_idx >= intro_end:
                    e_img, (ex, ey) = left_emblem
                    frame.paste(e_img, (ex, ey), e_img)
                if right_emblem is not None and f_idx >= blur_end:
                    e_img, (ex, ey) = right_emblem
                    frame.paste(e_img, (ex, ey), e_img)

                if f_idx >= intro_end:
                    for idx, (c_img, (tx, ty)) in enumerate(left_slots):
                        sf = left_appear[idx]
                        if f_idx < sf:
                            continue
                        el = f_idx - sf
                        if el < pop_frames:
                            prog_t = el / pop_frames
                            scale = max(0.06, _ease_back(prog_t))
                            slide_y = int((1.0 - min(1.0, prog_t)) * 30)
                        else:
                            pulse_t = (f_idx - (sf + pop_frames)) / max(fps, 1)
                            scale = 1.0 + 0.02 * math.sin(pulse_t * 2.5 + idx)
                            slide_y = 0

                        nw = max(24, int(c_img.width * scale))
                        nh = max(24, int(c_img.height * scale))
                        rs = c_img.resize((nw, nh), Image.Resampling.BICUBIC)
                        ox = tx + (c_img.width - nw) // 2
                        oy = ty + (c_img.height - nh) // 2 + slide_y
                        frame.paste(rs, (ox, oy), rs)

                if f_idx >= blur_end:
                    for idx, (c_img, (tx, ty)) in enumerate(right_slots):
                        sf = right_appear[idx]
                        if f_idx < sf:
                            continue
                        el = f_idx - sf
                        if el < pop_frames:
                            prog_t = el / pop_frames
                            scale = max(0.06, _ease_back(prog_t))
                            slide_y = int((1.0 - min(1.0, prog_t)) * 30)
                        else:
                            pulse_t = (f_idx - (sf + pop_frames)) / max(fps, 1)
                            scale = 1.0 + 0.02 * math.sin(pulse_t * 2.5 + idx)
                            slide_y = 0

                        nw = max(24, int(c_img.width * scale))
                        nh = max(24, int(c_img.height * scale))
                        rs = c_img.resize((nw, nh), Image.Resampling.BICUBIC)
                        ox = tx + (c_img.width - nw) // 2
                        oy = ty + (c_img.height - nh) // 2 + slide_y
                        frame.paste(rs, (ox, oy), rs)

                if show_intro_hook and f_idx < intro_end:
                    blurred_intro = (
                        frame.convert("RGB")
                        .filter(ImageFilter.GaussianBlur(radius=10))
                        .convert("RGBA")
                    )
                    rel_i = f_idx / max(intro_end, 1)
                    i_scale = _ease_back(min(1.0, rel_i * 2.4))
                    hook_ov = _render_intro_hook_overlay(
                        width, height, left_side, right_side, max(0.2, i_scale), accent_rgb
                    )
                    frame = Image.alpha_composite(blurred_intro, hook_ov)
                elif blur_start <= f_idx < blur_end:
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
                    overlay = _render_callout_overlay(width, height, max(0.2, callout_scale), accent_rgb)
                    frame = Image.alpha_composite(blurred_bg, overlay)
                elif f_idx >= finale_start:
                    frame = Image.alpha_composite(frame, finale_overlay)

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

                cur_rgb = _draw_timeline_bar(cur_rgb, (f_idx + 1) / max(total_frames, 1), accent_rgb)
                prev_rgb = cur_rgb
                writer.append_data(cur_rgb)

                if progress_callback and f_idx % max(fps // 2, 1) == 0:
                    progress_callback(
                        min(0.84, 0.84 * ((f_idx + 1) / total_frames)),
                        f"Rendering 9:16 frames ({int(((f_idx + 1) / total_frames) * 100)}%)...",
                    )
        finally:
            writer.close()

        used_count = len(left_items) + len(right_items)
        actual_dur = float(total_frames / fps)
        audio_status = f"Silent MP4 ({used_count} selected unique images)"

        if selected_music_bytes:
            if progress_callback:
                progress_callback(0.92, "Attaching & shaping external/uploaded music track...")
            safe_ext = (
                selected_music_ext
                if selected_music_ext.startswith(".")
                else f".{selected_music_ext or 'mp3'}"
            )
            audio_path = tmp_path / f"music_track{safe_ext}"
            audio_path.write_bytes(selected_music_bytes)
            if _mux_audio(
                silent_mp4,
                audio_path,
                final_mp4,
                duration_sec=actual_dur,
                volume=music_volume,
                loop_audio=loop_music,
            ):
                out_bytes = final_mp4.read_bytes()
                loop_lbl = "looped" if loop_music else "trimmed"
                src_lbl = selected_music_label or f"External/Custom ({safe_ext})"
                audio_status = f"{src_lbl} ({loop_lbl}, vol {music_volume:.2f}x) • {used_count} images"
            else:
                out_bytes = silent_mp4.read_bytes()
                audio_status = f"Audio muxing fallback; exported silent ({used_count} images)"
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
        {
            "label": fname,
            "side": "Left",
            "status": "Packaged",
            "image": img_b,
            "sig": _image_signature(img_b),
            "selected": True,
        }
        for fname, img_b in previews
        if img_b
    ]
    unique_items = _select_unique_items(items, limit=14)
    plan = {
        "topic": side_label,
        "left_side": left_side,
        "right_side": right_side,
        "sport": sport,
        "idea": f"9:16 split-screen short for {side_label}",
        "prompt": side_label,
        "items": unique_items,
        "left_items": unique_items[:7],
        "right_items": unique_items[7:14],
    }
    return render_verified_matchup_video(
        plan=plan,
        transition_style="Smooth Wipe",
        duration_sec=duration_sec,
        fps=fps,
        progress_callback=progress_callback,
    )