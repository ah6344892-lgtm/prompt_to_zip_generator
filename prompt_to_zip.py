from collections.abc import Callable
import hashlib
import re
import ssl
import tempfile
import time
import urllib.parse
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any

import requests
from PIL import Image, ImageOps
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

try:
    from curl_cffi import requests as cffi_requests

    HAS_CFFI = True
except Exception:
    cffi_requests = None
    HAS_CFFI = False

try:
    import cv2
    import numpy as np

    if hasattr(cv2, "CascadeClassifier") and hasattr(cv2, "data"):
        _cascade_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        if _cascade_path.exists():
            FACE_CASCADE = cv2.CascadeClassifier(str(_cascade_path))
            HAS_CV2 = not FACE_CASCADE.empty()
        else:
            FACE_CASCADE = None
            HAS_CV2 = False
    else:
        FACE_CASCADE = None
        HAS_CV2 = False
except Exception:
    HAS_CV2 = False
    FACE_CASCADE = None

BASE_FOLDER = Path(__file__).resolve().parent
MANUAL_DIR = BASE_FOLDER / "manual_images"
DEFAULT_OUTPUT_DIR = Path(tempfile.gettempdir()) / "shorts_ready_zips"

WIKI_USER_AGENT = "HamzixTechShortsBot/4.6 (https://hamzixtech.local; hamza@hamzixtech.local) Python-requests"

SIZE_PRESETS: dict[str, tuple[int, int] | None] = {
    "Original (No Resize)": None,
    "1080x1080 (1:1 Square)": (1080, 1080),
    "1024x1024 (1:1 Square)": (1024, 1024),
    "1200x1200 (1:1 Square)": (1200, 1200),
    "800x800 (1:1 Square)": (800, 800),
    "1080x1350 (4:5 Portrait)": (1080, 1350),
    "1080x1920 (9:16 Vertical)": (1080, 1920),
}

BAD_KEYWORDS = (
    "collage",
    "montage",
    "lineup",
    "squad",
    "trophy",
    "medal",
    "stadium",
    "map",
    "flag",
    "kit",
    "jersey",
    "signature",
    "autograph",
)

NON_PLAYER_PHRASES = (
    "official",
    "emblem",
    "logo",
    "crest",
    "football",
    "soccer",
    "comparison",
    "pack",
    "real front-facing",
    "close-up",
    "bust portrait",
    "portrait",
    "downloadable",
    "archive",
    "working directory",
    "double-check",
    "confirm",
    "identity",
    "duplicate",
    "watermark",
    "ai-generated",
    "europe all-stars",
    "south america all-stars",
    "all-stars",
    "stars",
    "left side",
    "right side",
    "red side",
    "blue side",
    "authentic front-facing",
)

# ہر کھلاڑی کے لیے پچھلی بار استعمال ہونے والی تصویر کا rotation counter
PLAYER_ROTATION_INDEX: dict[str, int] = {}


class TLSAdapter(HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        ctx = ssl.create_default_context()
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        kwargs["ssl_context"] = ctx
        return super().init_poolmanager(*args, **kwargs)


def create_shared_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=1,
        connect=1,
        read=1,
        backoff_factor=0.3,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
        raise_on_status=False,
    )
    adapter = TLSAdapter(max_retries=retry, pool_connections=10, pool_maxsize=10)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update(
        {
            "User-Agent": WIKI_USER_AGENT,
            "Accept": "application/json,image/*,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
    )
    return session


SHARED_SESSION = create_shared_session()


def safe_get(url: str, params: dict | None = None, timeout: int = 12):
    if HAS_CFFI and cffi_requests is not None:
        try:
            resp = cffi_requests.get(
                url,
                params=params,
                headers={"User-Agent": WIKI_USER_AGENT},
                impersonate="chrome",
                timeout=timeout,
            )
            if resp.status_code == 200:
                return resp
        except Exception:
            pass

    for attempt in range(2):
        try:
            resp = SHARED_SESSION.get(url, params=params, timeout=timeout)
            if resp.status_code == 200:
                return resp
        except Exception:
            if attempt == 0:
                time.sleep(0.4)
    return None


def _clean_player_name(raw: str) -> str:
    name = re.sub(r"\([^)]*\)", " ", raw)
    name = re.sub(r"`[^`]*`", " ", name)
    name = re.sub(r"^[\-\*•\d\.\)\s]+", "", name)
    name = re.split(r"\s+—\s+|\s+\-\s+|\s+:\s+|\s+vs\.?\s+", name, maxsplit=1)[0]
    name = re.sub(r"\s+", " ", name).strip(" .,:;")
    return name


def _looks_like_person_name(candidate: str) -> bool:
    if not candidate or len(candidate) < 3 or len(candidate) > 50:
        return False
    low = candidate.lower()
    if any(p in low for p in NON_PLAYER_PHRASES):
        return False
    if re.search(r"\.(png|jpg|jpeg|webp|zip)\b", low):
        return False
    words = candidate.split()
    if not (1 <= len(words) <= 5):
        return False
    return True


def parse_master_prompt(prompt_text: str) -> dict:
    adjustments: list[str] = []

    zip_match = re.search(r"`([^`]+\.zip)`|(\S+\.zip)", prompt_text, re.IGNORECASE)
    if zip_match:
        zip_name = (zip_match.group(1) or zip_match.group(2)).strip()
    else:
        side_guess = "Right" if re.search(r"\bright\b|\bblue\b|\brght\b", prompt_text, re.I) else "Left"
        zip_name = f"{side_guess}_Football_Pack.zip"
        adjustments.append(f"ZIP name not explicitly found; auto-set to `{zip_name}`.")

    has_right = bool(re.search(r"\brght(?:\.png|\s*\()|\bright\s+side\b|\bblue\s+side\b|\bright_", prompt_text, re.I))
    has_left = bool(re.search(r"\blft(?:\.png|\s*\()|\bleft\s+side\b|\bred\s+side\b|\bleft_", prompt_text, re.I))
    if has_right and not has_left:
        prefix, side_label = "rght", "Right"
    elif has_left:
        prefix, side_label = "lft", "Left"
    else:
        prefix, side_label = ("rght", "Right") if zip_name.lower().startswith("right") else ("lft", "Left")
        adjustments.append(f"Side prefix inferred as `{prefix}` ({side_label}).")

    logo_match = re.search(r"`(?:lft|rght)\.png`\s*[—\-:]+\s*(.+)", prompt_text, re.I)
    if logo_match:
        raw_logo = re.sub(r"\.\s*$", "", logo_match.group(1).strip())
        logo_query = re.split(r"\s+on\s+a\s+", raw_logo, maxsplit=1, flags=re.IGNORECASE)[0].strip()
    else:
        topic_match = re.search(
            r"(?:for the|for)\s+([A-Za-z0-9\s\-]+?)\s+(?:football|soccer|comparison|pack)",
            prompt_text,
            re.I,
        )
        if topic_match:
            logo_query = f"{topic_match.group(1).strip()} football logo"
        else:
            logo_query = f"{side_label} football team logo"
        adjustments.append(f"Logo description adjusted to search query: `{logo_query}`.")

    players: list[str] = []
    seen_low: set[str] = set()

    def add_player(raw_name: str):
        cleaned = _clean_player_name(raw_name)
        if _looks_like_person_name(cleaned):
            k = cleaned.lower()
            if k not in seen_low:
                seen_low.add(k)
                players.append(cleaned)

    for line in prompt_text.splitlines():
        clean_line = line.strip()
        if not clean_line:
            continue

        m1 = re.search(r"portrait of\s+([^\.\n]+)", clean_line, re.IGNORECASE)
        if m1:
            add_player(m1.group(1))
            continue

        m2 = re.search(r"`(?:lft|rght)\s*\(\d+\)\.jpg`\s*[—\-:]+\s*([^\n]+)", clean_line, re.IGNORECASE)
        if m2:
            add_player(m2.group(1))
            continue

        if re.match(r"^[\-\*•]?\s*\d+[\.\)]\s+", clean_line):
            add_player(clean_line)

    if not players:
        after_colon = prompt_text.split(":", 1)[1] if ":" in prompt_text else prompt_text
        for chunk in re.split(r"[,\n;/|]+", after_colon):
            add_player(chunk)
        if players:
            adjustments.append(f"Extracted {len(players)} player names from flexible prompt style.")

    return {
        "zip_name": zip_name,
        "prefix": prefix,
        "side_label": side_label,
        "logo_query": logo_query,
        "players": players,
        "total_expected": 1 + len(players),
        "adjustments": adjustments,
    }


def apply_size_option(
    img: Image.Image,
    size_option: str,
    fit_mode: str = "Smart Cover Crop",
    is_logo: bool = False,
) -> Image.Image:
    target_size = SIZE_PRESETS.get(size_option)
    if not target_size:
        return img

    tw, th = target_size
    if fit_mode == "Contain / Pad":
        bg_color = (255, 255, 255, 0) if (is_logo and "RGBA" in img.mode) else (255, 255, 255)
        mode = "RGBA" if (is_logo and "RGBA" in img.mode) else "RGB"
        src = img.convert(mode)
        fitted = ImageOps.contain(src, (tw, th), method=Image.Resampling.LANCZOS)
        canvas = Image.new(mode, (tw, th), bg_color)
        offset_x = (tw - fitted.width) // 2
        offset_y = (th - fitted.height) // 2
        if mode == "RGBA":
            canvas.paste(fitted, (offset_x, offset_y), fitted)
        else:
            canvas.paste(fitted, (offset_x, offset_y))
        return canvas

    src = img.convert("RGB")
    centering = (0.5, 0.25) if not is_logo else (0.5, 0.5)
    return ImageOps.fit(src, (tw, th), method=Image.Resampling.LANCZOS, centering=centering)


def _resolve_wiki_page_title(player_query: str) -> str | None:
    """کھلاڑی کے درست Wikipedia پیج کا ٹائٹل تلاش کرتا ہے تاکہ اسی کے پیج کی تصاویر لی جا سکیں۔"""
    url = "https://en.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "list": "search",
        "srsearch": f"{player_query} football",
        "srlimit": 1,
        "format": "json",
    }
    resp = safe_get(url, params=params, timeout=10)
    if resp is None:
        return None
    try:
        hits = resp.json().get("query", {}).get("search", [])
        if hits:
            return hits[0].get("title")
    except Exception:
        pass
    return None


def search_wikipedia_page_gallery(page_title: str) -> list[tuple[float, str, str]]:
    """اسی کھلاڑی کے Wikipedia پیج پر موجود مختلف تصاویر (images) نکالتا ہے۔"""
    if not page_title:
        return []

    url = "https://en.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "titles": page_title,
        "prop": "images",
        "imlimit": 20,
        "format": "json",
    }
    resp = safe_get(url, params=params, timeout=12)
    if resp is None:
        return []

    try:
        pages = resp.json().get("query", {}).get("pages", {})
    except Exception:
        return []

    file_titles: list[str] = []
    for page in pages.values():
        for im in page.get("images", []):
            ftitle = im.get("title", "")
            low = ftitle.lower()
            if not ftitle.startswith("File:"):
                continue
            if low.endswith((".svg", ".ogg", ".ogv", ".webm", ".pdf")):
                continue
            if any(bad in low for bad in BAD_KEYWORDS):
                continue
            file_titles.append(ftitle)

    if not file_titles:
        return []

    # ہر فائل کا اصل URL اور ڈائمینشنز حاصل کریں
    info_params = {
        "action": "query",
        "titles": "|".join(file_titles[:12]),
        "prop": "imageinfo",
        "iiprop": "url|size",
        "iiurlwidth": 900,
        "format": "json",
    }
    info_resp = safe_get(url, params=info_params, timeout=12)
    if info_resp is None:
        return []

    try:
        info_pages = info_resp.json().get("query", {}).get("pages", {})
    except Exception:
        return []

    results: list[tuple[float, str, str]] = []
    seen_urls: set[str] = set()
    for idx, ipage in enumerate(info_pages.values()):
        title = ipage.get("title", "Image")
        for ii in ipage.get("imageinfo", []):
            w = ii.get("width", 0)
            h = ii.get("height", 0)
            if w < 180 or h < 180:
                continue
            src = ii.get("thumburl") or ii.get("url") or ""
            if not src or src in seen_urls:
                continue
            seen_urls.add(src)
            score = 50.0 - (idx * 2.0)
            results.append((score, src, f"WikiGallery:{page_title} -> {title}"))

    return results


def search_wikipedia_summary_image(title_guess: str) -> list[tuple[float, str, str]]:
    slug = urllib.parse.quote(title_guess.strip().replace(" ", "_"))
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}"
    resp = safe_get(url, timeout=12)
    if resp is None:
        return []

    try:
        data = resp.json()
    except Exception:
        return []

    results = []
    for key, base_score in (("thumbnail", 55.0), ("originalimage", 45.0)):
        obj = data.get(key)
        if isinstance(obj, dict) and obj.get("source"):
            src = obj["source"]
            if src.lower().endswith(".svg"):
                continue
            w = obj.get("width", 400)
            h = obj.get("height", 400)
            if w < 180 or h < 180:
                continue
            results.append((base_score, src, f"WikiSummary:{title_guess} ({key})"))
    return results


def search_wikipedia_pageimages(query: str, is_logo: bool = False) -> list[tuple[float, str, str]]:
    url = "https://en.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": query,
        "gsrlimit": 5,
        "prop": "pageimages",
        "piprop": "thumbnail|original",
        "pithumbsize": 900,
        "format": "json",
    }
    resp = safe_get(url, params=params, timeout=12)
    if resp is None:
        return []

    try:
        data = resp.json()
    except Exception:
        return []

    pages = data.get("query", {}).get("pages", {})
    ranked = []
    for page in pages.values():
        title = page.get("title", "")
        idx_rank = page.get("index", 10)
        low_title = title.lower()
        if any(bad in low_title for bad in BAD_KEYWORDS):
            continue

        for key, bonus in (("thumbnail", 35.0), ("original", 25.0)):
            img_info = page.get(key)
            if not isinstance(img_info, dict):
                continue
            src = img_info.get("source", "")
            if not src or src.lower().endswith(".svg"):
                continue
            w = img_info.get("width", 400)
            h = img_info.get("height", 400)
            if w < 180 or h < 180:
                continue

            score = bonus - (idx_rank * 4.0)
            if is_logo and any(k in low_title for k in ("conmebol", "uefa", "america", "football", "logo", "emblem")):
                score += 20.0
            ranked.append((score, src, f"WikiPage:{title} ({key})"))

    ranked.sort(key=lambda x: x[0], reverse=True)
    return ranked


def _rotate_candidates_for_subject(
    subject_key: str,
    candidates: list[tuple[float, str, str]],
) -> tuple[list[tuple[float, str, str]], int]:
    """اسی subject کی دستیاب تصاویر کو rotation index کے مطابق آگے پیچھے کرتا ہے تاکہ ہر بار مختلف تصویر ملے۔"""
    if len(candidates) <= 1:
        return candidates, 0

    key = subject_key.strip().lower()
    offset = PLAYER_ROTATION_INDEX.get(key, 0) % len(candidates)
    PLAYER_ROTATION_INDEX[key] = (offset + 1) % len(candidates)

    rotated = candidates[offset:] + candidates[:offset]
    return rotated, offset


def has_detected_face(pil_img: Image.Image) -> bool:
    if not HAS_CV2 or FACE_CASCADE is None:
        return True
    try:
        preview = pil_img.convert("RGB")
        preview.thumbnail((600, 600))
        rgb = np.array(preview)
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        faces = FACE_CASCADE.detectMultiScale(
            gray, scaleFactor=1.15, minNeighbors=3, minSize=(45, 45)
        )
        return len(faces) >= 1
    except Exception:
        return True


def _compute_image_fingerprint(img: Image.Image) -> str:
    small = img.convert("RGB").resize((16, 16), Image.Resampling.BILINEAR)
    return hashlib.sha256(small.tobytes()).hexdigest()


def download_image(url: str) -> Image.Image:
    resp = safe_get(url, timeout=15)
    if resp is None:
        raise RuntimeError(f"Failed to fetch image URL: {url}")
    img = Image.open(BytesIO(resp.content))
    img.load()
    if img.width < 140 or img.height < 140:
        raise RuntimeError(f"Image resolution too low ({img.width}x{img.height})")
    return img


def save_as_png(img: Image.Image, dst_path: Path):
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGBA")
    img.save(dst_path, format="PNG", optimize=False)


def save_as_jpg(img: Image.Image, dst_path: Path):
    if img.mode in ("RGBA", "LA", "P"):
        bg = Image.new("RGB", img.size, (255, 255, 255))
        if img.mode == "P":
            img = img.convert("RGBA")
        alpha = img.split()[-1] if "A" in img.mode else None
        bg.paste(img, mask=alpha)
        img = bg
    elif img.mode != "RGB":
        img = img.convert("RGB")
    img.save(dst_path, format="JPEG", quality=92, optimize=False)


def check_manual_override(target_stem: str) -> Path | None:
    if not MANUAL_DIR.exists():
        return None
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        p = MANUAL_DIR / f"{target_stem}{ext}"
        if p.exists():
            return p
    return None


def gather_player_candidates(player: str) -> list[tuple[float, str, str]]:
    """اسی کھلاڑی کی متعدد تصاویر اکٹھی کرتا ہے: summary + page gallery + pageimages"""
    combined: list[tuple[float, str, str]] = []
    seen_urls: set[str] = set()

    def _add_list(items: list[tuple[float, str, str]]):
        for sc, u, lbl in items:
            if u not in seen_urls:
                seen_urls.add(u)
                combined.append((sc, u, lbl))

    _add_list(search_wikipedia_summary_image(player))

    resolved_title = _resolve_wiki_page_title(player) or player
    _add_list(search_wikipedia_page_gallery(resolved_title))
    _add_list(search_wikipedia_pageimages(f"{player} footballer", is_logo=False))

    rotated, _ = _rotate_candidates_for_subject(f"player:{player}", combined)
    return rotated


def gather_logo_candidates(logo_query: str) -> list[tuple[float, str, str]]:
    combined: list[tuple[float, str, str]] = []
    seen_urls: set[str] = set()

    def _add_list(items: list[tuple[float, str, str]]):
        for sc, u, lbl in items:
            if u not in seen_urls:
                seen_urls.add(u)
                combined.append((sc, u, lbl))

    _add_list(search_wikipedia_pageimages(logo_query, is_logo=True))
    if "conmebol" in logo_query.lower() or "south america" in logo_query.lower():
        _add_list(search_wikipedia_summary_image("CONMEBOL"))
        _add_list(search_wikipedia_page_gallery("CONMEBOL"))
    else:
        _add_list(search_wikipedia_summary_image("UEFA European Championship"))

    rotated, _ = _rotate_candidates_for_subject(f"logo:{logo_query}", combined)
    return rotated


def build_zip_bytes(
    prompt_text: str,
    size_option: str = "Original (No Resize)",
    fit_mode: str = "Smart Cover Crop",
    progress_callback: Callable[[float, str], None] | None = None,
) -> dict[str, Any]:
    parsed = parse_master_prompt(prompt_text)
    prefix = parsed["prefix"]
    total_expected = parsed["total_expected"]
    logs: list[str] = [
        f"Detected {len(parsed['players'])} players -> Total expected files: {total_expected}",
        f"Size Option: {size_option} ({fit_mode})",
    ]
    logs.extend(f"Adjusted: {adj}" for adj in parsed["adjustments"])
    warnings: list[str] = []
    previews: list[tuple[str, bytes]] = []
    asset_records: list[dict[str, Any]] = []
    seen_hashes: set[str] = set()

    def _notify(step_idx: int, label: str):
        if progress_callback is not None and total_expected > 0:
            ratio = min(max(step_idx / total_expected, 0.0), 0.98)
            progress_callback(ratio, label)

    zip_buf = BytesIO()
    current_step = 0

    with tempfile.TemporaryDirectory() as tmp_str:
        temp_dir = Path(tmp_str)
        generated: list[Path] = []

        # 1. Logo
        _notify(current_step, f"Searching emblem for {parsed['logo_query']}...")
        logs.append(f"Logo Search: {parsed['logo_query']}")
        logo_file = temp_dir / f"{prefix}.png"
        manual_logo = check_manual_override(prefix)
        logo_saved = False

        if manual_logo:
            with Image.open(manual_logo) as m_img:
                sized_logo = apply_size_option(m_img, size_option, fit_mode=fit_mode, is_logo=True)
                save_as_png(sized_logo, logo_file)
                seen_hashes.add(_compute_image_fingerprint(sized_logo))
            generated.append(logo_file)
            logo_saved = True
            asset_records.append(
                {
                    "filename": logo_file.name,
                    "subject": parsed["logo_query"],
                    "role": "Emblem",
                    "source": "manual_images",
                    "status": "Verified",
                    "dimensions": f"{sized_logo.width}x{sized_logo.height}",
                }
            )
            logs.append(f"Saved {logo_file.name} (manual_images)")
        else:
            for _, logo_url, title in gather_logo_candidates(parsed["logo_query"]):
                try:
                    logo_img = download_image(logo_url)
                    sized_logo = apply_size_option(logo_img, size_option, fit_mode=fit_mode, is_logo=True)
                    fp = _compute_image_fingerprint(sized_logo)
                    if fp in seen_hashes:
                        continue
                    save_as_png(sized_logo, logo_file)
                    seen_hashes.add(fp)
                    generated.append(logo_file)
                    logo_saved = True
                    asset_records.append(
                        {
                            "filename": logo_file.name,
                            "subject": parsed["logo_query"],
                            "role": "Emblem",
                            "source": title,
                            "status": "Verified",
                            "dimensions": f"{sized_logo.width}x{sized_logo.height}",
                        }
                    )
                    logs.append(f"Saved {logo_file.name} ({title})")
                    break
                except Exception:
                    continue

        if not logo_saved:
            warnings.append(f"{prefix}.png (Logo)")
            asset_records.append(
                {
                    "filename": logo_file.name,
                    "subject": parsed["logo_query"],
                    "role": "Emblem",
                    "source": "None",
                    "status": "Missing",
                    "dimensions": "-",
                }
            )
            logs.append(f"Could not download {prefix}.png")

        current_step += 1
        _notify(current_step, f"Completed emblem ({prefix}.png)")

        # 2. All Players (dynamic count + rotating candidate pool per player)
        for idx, player in enumerate(parsed["players"], start=1):
            _notify(current_step, f"Sourcing rotated portrait {idx}/{len(parsed['players'])}: {player}")
            out_file = temp_dir / f"{prefix} ({idx}).jpg"
            manual_player = check_manual_override(f"{prefix} ({idx})")

            if manual_player:
                with Image.open(manual_player) as p_img:
                    sized_p = apply_size_option(p_img, size_option, fit_mode=fit_mode, is_logo=False)
                    save_as_jpg(sized_p, out_file)
                    seen_hashes.add(_compute_image_fingerprint(sized_p))
                generated.append(out_file)
                asset_records.append(
                    {
                        "filename": out_file.name,
                        "subject": player,
                        "role": "Player Portrait",
                        "source": "manual_images",
                        "status": "Verified",
                        "dimensions": f"{sized_p.width}x{sized_p.height}",
                    }
                )
                logs.append(f"Saved {out_file.name} - {player} (manual_images)")
                current_step += 1
                continue

            candidates = gather_player_candidates(player)
            saved_player = False
            fallback_candidate = None

            for _, img_url, title in candidates:
                try:
                    img = download_image(img_url)
                    sized_img = apply_size_option(img, size_option, fit_mode=fit_mode, is_logo=False)
                    fp = _compute_image_fingerprint(sized_img)
                    if fp in seen_hashes:
                        continue
                    if fallback_candidate is None:
                        fallback_candidate = (sized_img, fp, title)
                    if has_detected_face(img):
                        save_as_jpg(sized_img, out_file)
                        seen_hashes.add(fp)
                        generated.append(out_file)
                        saved_player = True
                        asset_records.append(
                            {
                                "filename": out_file.name,
                                "subject": player,
                                "role": "Player Portrait",
                                "source": title,
                                "status": "Face Verified (Rotated)",
                                "dimensions": f"{sized_img.width}x{sized_img.height}",
                            }
                        )
                        logs.append(f"Saved {out_file.name} - {player} [{title}]")
                        break
                except Exception:
                    continue

            if not saved_player and fallback_candidate is not None:
                sized_img, fp, title = fallback_candidate
                save_as_jpg(sized_img, out_file)
                seen_hashes.add(fp)
                generated.append(out_file)
                asset_records.append(
                    {
                        "filename": out_file.name,
                        "subject": player,
                        "role": "Player Portrait",
                        "source": title,
                        "status": "Fallback (Rotated)",
                        "dimensions": f"{sized_img.width}x{sized_img.height}",
                    }
                )
                warnings.append(f"{prefix} ({idx}).jpg - {player} (fallback without face box)")
                logs.append(f"Saved fallback {out_file.name} - {player} [{title}]")
            elif not saved_player:
                asset_records.append(
                    {
                        "filename": out_file.name,
                        "subject": player,
                        "role": "Player Portrait",
                        "source": "None",
                        "status": "Missing",
                        "dimensions": "-",
                    }
                )
                warnings.append(f"{prefix} ({idx}).jpg - {player} (missing)")
                logs.append(f"No image found for {player}")

            current_step += 1

        _notify(total_expected, "Compressing ZIP archive...")
        with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for file_path in generated:
                zf.write(file_path, arcname=file_path.name)
                previews.append((file_path.name, file_path.read_bytes()))

    if progress_callback is not None:
        progress_callback(1.0, "Completed")

    return {
        "zip_name": parsed["zip_name"],
        "zip_bytes": zip_buf.getvalue(),
        "file_count": len(previews),
        "total_expected": total_expected,
        "logs": logs,
        "warnings": warnings,
        "previews": previews,
        "assets": asset_records,
        "adjustments": parsed["adjustments"],
    }


def main():
    txt_file = BASE_FOLDER / "prompt.txt"
    if txt_file.exists():
        prompt_text = txt_file.read_text(encoding="utf-8").strip()
    else:
        print("Paste Master Prompt and type END on a new line:")
        lines = []
        while True:
            try:
                line = input()
            except EOFError:
                break
            if line.strip() == "END":
                break
            lines.append(line)
        prompt_text = "\n".join(lines).strip()

    if not prompt_text:
        print("[ERROR] Prompt is empty.")
        return

    print("=" * 64)
    print("  HAMZIXTECH ASSET PIPELINE • CLI RUNNER")
    print("=" * 64)
    DEFAULT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    result = build_zip_bytes(
        prompt_text,
        progress_callback=lambda p, msg: print(f"  [{int(p * 100):3d}%] {msg}"),
    )
    out_zip = DEFAULT_OUTPUT_DIR / result["zip_name"]
    out_zip.write_bytes(result["zip_bytes"])
    print("-" * 64)
    print(f"[DONE] Saved: {out_zip}")
    print(f"[FILES] {result['file_count']} / {result['total_expected']} bundled")
    if result["warnings"]:
        print(f"[WARNINGS] {len(result['warnings'])} item(s) need review:")
        for w in result["warnings"]:
            print(f"  - {w}")
    print("=" * 64)


if __name__ == "__main__":
    main()