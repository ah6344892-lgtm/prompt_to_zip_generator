import re
import ssl
import tempfile
import time
import urllib.parse
import zipfile
from io import BytesIO
from pathlib import Path

import requests
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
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

WIKI_USER_AGENT = "HamzixTechShortsBot/4.2 (https://hamzixtech.local; hamza@hamzixtech.local) Python-requests"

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
    "all-stars",
    "stars",
    "left side",
    "right side",
    "red side",
    "blue side",
)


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
    adapter = TLSAdapter(max_retries=retry, pool_connections=8, pool_maxsize=8)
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
    if not candidate or len(candidate) < 3 or len(candidate) > 45:
        return False
    low = candidate.lower()
    if any(p in low for p in NON_PLAYER_PHRASES):
        return False
    if re.search(r"\.(png|jpg|jpeg|webp|zip)\b", low):
        return False
    words = candidate.split()
    if not (1 <= len(words) <= 4):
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
        topic_match = re.search(r"(?:for the|for)\s+([A-Za-z0-9\s\-]+?)\s+(?:football|soccer|comparison|pack)", prompt_text, re.I)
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
            if k not in seen_low and len(players) < 6:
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

    if len(players) < 6:
        after_colon = prompt_text.split(":", 1)[1] if ":" in prompt_text else prompt_text
        for chunk in re.split(r"[,\n;/|]+", after_colon):
            if len(players) >= 6:
                break
            add_player(chunk)

    if len(players) < 6:
        adjustments.append(f"Extracted {len(players)}/6 player names from flexible prompt style.")

    return {
        "zip_name": zip_name,
        "prefix": prefix,
        "side_label": side_label,
        "logo_query": logo_query,
        "players": players[:6],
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


def enhance_single_image_hd(img: Image.Image, is_logo: bool = False, upscale_small: bool = True) -> Image.Image:
    """تصویر کو صاف، تیز (HD Sharpness)، متوازن Contrast اور کم شور (Denoise) بناتا ہے"""
    has_alpha = is_logo and ("A" in img.mode)
    alpha_channel = img.split()[-1] if has_alpha else None
    rgb_img = img.convert("RGB")

    # 1. اگر تصویر چھوٹی ہو (مثلاً < 1000px) تو 2x Lanczos Upscale کریں
    if upscale_small and max(rgb_img.size) < 1000:
        new_size = (rgb_img.width * 2, rgb_img.height * 2)
        rgb_img = rgb_img.resize(new_size, resample=Image.Resampling.LANCZOS)
        if alpha_channel is not None:
            alpha_channel = alpha_channel.resize(new_size, resample=Image.Resampling.LANCZOS)

    # 2. ہلکا Noise Reduction (اگر OpenCV دستیاب ہو)
    if HAS_CV2:
        try:
            arr = np.array(rgb_img)
            # Edge-preserving bilateral filter تاکہ چہرے کی تفصیل برقرار رہے اور گرین کم ہو
            arr = cv2.bilateralFilter(arr, d=5, sigmaColor=35, sigmaSpace=35)
            rgb_img = Image.fromarray(arr)
        except Exception:
            pass

    # 3. Auto-contrast (ہلکا، قدرتی روشنی اور شیڈو بیلنس)
    rgb_img = ImageOps.autocontrast(rgb_img, cutoff=1)

    # 4. Contrast، Color اور Sharpness کو HD انداز میں بہتر کریں
    rgb_img = ImageEnhance.Contrast(rgb_img).enhance(1.10 if not is_logo else 1.14)
    rgb_img = ImageEnhance.Color(rgb_img).enhance(1.08)
    rgb_img = rgb_img.filter(ImageFilter.UnsharpMask(radius=1.4, percent=135, threshold=3))
    rgb_img = ImageEnhance.Sharpness(rgb_img).enhance(1.22)

    if has_alpha and alpha_channel is not None:
        rgba = rgb_img.convert("RGBA")
        rgba.putalpha(alpha_channel)
        return rgba

    return rgb_img


def enhance_generated_pack(result: dict, upscale_small: bool = True) -> dict:
    """پہلے سے ڈاؤن لوڈ شدہ previews پر کلک کرنے پر تمام تصاویر کو HD enhance کر کے نئی ZIP بناتا ہے"""
    enhanced_previews: list[tuple[str, bytes]] = []
    zip_buf = BytesIO()

    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for fname, raw_bytes in result.get("previews", []):
            is_logo = fname.lower().endswith(".png")
            with Image.open(BytesIO(raw_bytes)) as orig_img:
                hd_img = enhance_single_image_hd(orig_img, is_logo=is_logo, upscale_small=upscale_small)
                out_buf = BytesIO()
                if is_logo:
                    if hd_img.mode not in ("RGB", "RGBA"):
                        hd_img = hd_img.convert("RGBA")
                    hd_img.save(out_buf, format="PNG", optimize=False)
                else:
                    if hd_img.mode != "RGB":
                        hd_img = hd_img.convert("RGB")
                    hd_img.save(out_buf, format="JPEG", quality=95, optimize=False)

                final_bytes = out_buf.getvalue()
                zf.writestr(fname, final_bytes)
                enhanced_previews.append((fname, final_bytes))

    orig_zip_name = result.get("zip_name", "Output_Pack.zip")
    hd_zip_name = (
        orig_zip_name if orig_zip_name.lower().endswith("_hd.zip")
        else re.sub(r"\.zip$", "_HD.zip", orig_zip_name, flags=re.IGNORECASE)
    )

    updated = dict(result)
    updated["zip_name"] = hd_zip_name
    updated["zip_bytes"] = zip_buf.getvalue()
    updated["previews"] = enhanced_previews
    updated["is_enhanced"] = True
    updated["logs"] = list(result.get("logs", [])) + ["Applied HD Image Enhancement (Upscale + Denoise + Clarity + Sharpness)"]
    return updated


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
        "gsrlimit": 4,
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
            if is_logo and any(k in low_title for k in ("uefa", "europe", "football", "logo", "emblem")):
                score += 20.0
            ranked.append((score, src, f"WikiPage:{title} ({key})"))

    ranked.sort(key=lambda x: x[0], reverse=True)
    return ranked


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


def download_image(url: str) -> Image.Image:
    resp = safe_get(url, timeout=15)
    if resp is None:
        raise RuntimeError(f"Failed to fetch image URL: {url}")
    img = Image.open(BytesIO(resp.content))
    img.load()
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


def gather_player_candidates(player: str):
    candidates = search_wikipedia_summary_image(player)
    if candidates:
        return candidates
    return search_wikipedia_pageimages(f"{player} footballer", is_logo=False)


def gather_logo_candidates(logo_query: str):
    candidates = search_wikipedia_pageimages(logo_query, is_logo=True)
    if candidates:
        return candidates
    return search_wikipedia_summary_image("UEFA European Championship")


def build_zip_bytes(
    prompt_text: str,
    size_option: str = "Original (No Resize)",
    fit_mode: str = "Smart Cover Crop",
):
    parsed = parse_master_prompt(prompt_text)
    prefix = parsed["prefix"]
    logs: list[str] = [f"Size Option: {size_option} ({fit_mode})"]
    logs.extend(f"Adjusted: {adj}" for adj in parsed["adjustments"])
    warnings: list[str] = []
    previews: list[tuple[str, bytes]] = []

    zip_buf = BytesIO()

    with tempfile.TemporaryDirectory() as tmp_str:
        temp_dir = Path(tmp_str)
        generated: list[Path] = []

        # 1. Logo
        logs.append(f"Logo Search: {parsed['logo_query']}")
        logo_file = temp_dir / f"{prefix}.png"
        manual_logo = check_manual_override(prefix)
        logo_saved = False

        if manual_logo:
            with Image.open(manual_logo) as m_img:
                sized_logo = apply_size_option(m_img, size_option, fit_mode=fit_mode, is_logo=True)
                save_as_png(sized_logo, logo_file)
            generated.append(logo_file)
            logo_saved = True
            logs.append(f"Saved {logo_file.name} (manual_images)")
        else:
            for _, logo_url, title in gather_logo_candidates(parsed["logo_query"]):
                try:
                    logo_img = download_image(logo_url)
                    sized_logo = apply_size_option(logo_img, size_option, fit_mode=fit_mode, is_logo=True)
                    save_as_png(sized_logo, logo_file)
                    generated.append(logo_file)
                    logo_saved = True
                    logs.append(f"Saved {logo_file.name} ({title})")
                    break
                except Exception:
                    continue

        if not logo_saved:
            warnings.append(f"{prefix}.png (Logo)")
            logs.append(f"Could not download {prefix}.png")

        # 2. Players
        for idx, player in enumerate(parsed["players"], start=1):
            out_file = temp_dir / f"{prefix} ({idx}).jpg"
            manual_player = check_manual_override(f"{prefix} ({idx})")

            if manual_player:
                with Image.open(manual_player) as p_img:
                    sized_p = apply_size_option(p_img, size_option, fit_mode=fit_mode, is_logo=False)
                    save_as_jpg(sized_p, out_file)
                generated.append(out_file)
                logs.append(f"Saved {out_file.name} - {player} (manual_images)")
                continue

            candidates = gather_player_candidates(player)
            saved_player = False
            fallback_img = None

            for _, img_url, title in candidates:
                try:
                    img = download_image(img_url)
                    if fallback_img is None:
                        fallback_img = (img, title)
                    if has_detected_face(img):
                        sized_img = apply_size_option(img, size_option, fit_mode=fit_mode, is_logo=False)
                        save_as_jpg(sized_img, out_file)
                        generated.append(out_file)
                        saved_player = True
                        logs.append(f"Saved {out_file.name} - {player} ({title})")
                        break
                except Exception:
                    continue

            if not saved_player and fallback_img is not None:
                img, title = fallback_img
                sized_img = apply_size_option(img, size_option, fit_mode=fit_mode, is_logo=False)
                save_as_jpg(sized_img, out_file)
                generated.append(out_file)
                warnings.append(f"{prefix} ({idx}).jpg - {player} (fallback without face box)")
                logs.append(f"Saved fallback {out_file.name} - {player} ({title})")
            elif not saved_player:
                warnings.append(f"{prefix} ({idx}).jpg - {player} (missing)")
                logs.append(f"No image found for {player}")

        with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for file_path in generated:
                zf.write(file_path, arcname=file_path.name)
                previews.append((file_path.name, file_path.read_bytes()))

    return {
        "zip_name": parsed["zip_name"],
        "zip_bytes": zip_buf.getvalue(),
        "file_count": len(previews),
        "logs": logs,
        "warnings": warnings,
        "previews": previews,
        "adjustments": parsed["adjustments"],
        "is_enhanced": False,
    }


def main():
    txt_file = BASE_FOLDER / "prompt.txt"
    if txt_file.exists():
        prompt_text = txt_file.read_text(encoding="utf-8").strip()
    else:
        print("Master Prompt پیسٹ کریں اور آخر میں نئی لائن میں END لکھیں:")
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
        print("[ERROR] Prompt خالی ہے۔")
        return

    DEFAULT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    result = build_zip_bytes(prompt_text)
    out_zip = DEFAULT_OUTPUT_DIR / result["zip_name"]
    out_zip.write_bytes(result["zip_bytes"])
    print(f"[DONE] Saved {out_zip} ({result['file_count']}/7 files)")


if __name__ == "__main__":
    main()