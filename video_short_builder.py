from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import random
import re
import subprocess
import tempfile
from typing import Any, Callable
import uuid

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

USER_AGENT = "HamzixTechProStudio/22.1 (https://hamzixtech.local; hamza@hamzixtech.local)"

VIDEO_MODES: list[str] = [
    "Auto Detect",
    "Versus Split",
    "Top List",
    "Story Montage",
    "Spotlight Showcase",
]

CARD_SHAPES: list[str] = [
    "Rounded Card",
    "Circle Medal",
    "Polaroid Frame",
]

WATERMARK_POSITIONS: list[str] = [
    "None",
    "Top Left",
    "Top Right",
    "Bottom Left",
    "Bottom Right",
]

MOTION_STYLES: list[str] = [
    "Dynamic Pulse",
    "Ken Burns Zoom In",
    "Ken Burns Zoom Out",
    "Pan Left-to-Right",
    "Pan Right-to-Left",
    "Float Drift",
]

TRANSITION_STYLES: list[str] = [
    "Smooth Wipe",
    "Crossfade",
    "Slide Reveal",
    "Zoom Cut",
]

VISUAL_FILTERS: list[str] = [
    "Vibrant Punch",
    "Crisp Contrast",
    "Noir Studio",
    "Warm Cinema",
    "Cool Cyber",
    "Natural",
]

ACCENT_PALETTES: dict[str, tuple[int, int, int]] = {
    "Gold": (250, 204, 21),
    "Crimson": (248, 113, 113),
    "Cobalt": (96, 165, 250),
    "Emerald": (52, 211, 153),
    "Violet": (167, 139, 250),
    "Amber": (251, 146, 60),
}

FONT_CANDIDATES: list[str] = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/seguibld.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]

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


class RenderEngineError(RuntimeError):
    """Raised when a critical video rendering or media validation step fails."""


class TrackSource(str, Enum):
    WIKIMEDIA = "Wikimedia Commons"
    ARCHIVE = "Internet Archive"
    DIRECT_URL = "Direct URL"
    UPLOAD = "Custom Upload"


@dataclass
class SceneClip:
    """Represents a single editable scene or lineup slot in the 9:16 timeline."""

    clip_id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    label: str = "Scene"
    subtitle: str = ""
    side: str = "Main"
    status: str = "Ready"
    image: bytes = b""
    sig: str = ""
    selected: bool = True
    duration_weight: float = 1.0
    motion: str = "Dynamic Pulse"
    transition: str = "Smooth Wipe"
    card_shape: str = "Rounded Card"
    filter_override: str = "Inherit"
    zoom_focus: tuple[float, float] = (0.5, 0.24)
    locked: bool = False
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "clip_id": self.clip_id,
            "label": self.label,
            "subtitle": self.subtitle,
            "side": self.side,
            "status": self.status,
            "image": self.image,
            "sig": self.sig,
            "selected": self.selected,
            "duration_weight": self.duration_weight,
            "motion": self.motion,
            "transition": self.transition,
            "card_shape": self.card_shape,
            "filter_override": self.filter_override,
            "zoom_focus": list(self.zoom_focus),
            "locked": self.locked,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SceneClip":
        zf = data.get("zoom_focus", (0.5, 0.24))
        focus_pair = (
            float(zf[0]) if isinstance(zf, (list, tuple)) and len(zf) >= 1 else 0.5,
            float(zf[1]) if isinstance(zf, (list, tuple)) and len(zf) >= 2 else 0.24,
        )
        raw_img = data.get("image", b"")
        if isinstance(raw_img, memoryview):
            raw_img = raw_img.tobytes()
        elif isinstance(raw_img, bytearray):
            raw_img = bytes(raw_img)
        elif isinstance(raw_img, str):
            raw_img = raw_img.encode("latin1", errors="ignore")
        return cls(
            clip_id=str(data.get("clip_id") or uuid.uuid4().hex[:10]),
            label=str(data.get("label") or "Scene"),
            subtitle=str(data.get("subtitle") or ""),
            side=str(data.get("side") or "Main"),
            status=str(data.get("status") or "Ready"),
            image=bytes(raw_img),
            sig=str(data.get("sig") or ""),
            selected=bool(data.get("selected", True)),
            duration_weight=max(0.25, min(4.0, float(data.get("duration_weight", 1.0)))),
            motion=str(data.get("motion") or "Dynamic Pulse"),
            transition=str(data.get("transition") or "Smooth Wipe"),
            card_shape=str(data.get("card_shape") or "Rounded Card"),
            filter_override=str(data.get("filter_override") or "Inherit"),
            zoom_focus=focus_pair,
            locked=bool(data.get("locked", False)),
            notes=str(data.get("notes") or ""),
        )


@dataclass
class StudioProjectState:
    """Complete serializable state for a multi-mode 9:16 video project."""

    project_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    topic: str = ""
    mode: str = "Spotlight Showcase"
    left_side: str = "Left"
    right_side: str = "Right"
    sport: str = "football"
    idea: str = ""
    prompt: str = ""
    items: list[dict[str, Any]] = field(default_factory=list)
    left_items: list[dict[str, Any]] = field(default_factory=list)
    right_items: list[dict[str, Any]] = field(default_factory=list)
    overlay_text: str = "LIKE • SUBSCRIBE • BELL"
    callout_subtext: str = "NEXT REVEAL INCOMING"
    finale_cta: str = "COMMENT YOUR PICK BELOW"
    watermark_text: str = ""
    watermark_pos: str = "Top Right"
    enable_mid_callout: bool = True
    enable_finale_banner: bool = True
    vignette_strength: float = 0.28
    grain_strength: float = 0.03
    duration_sec: int = 24
    fps: int = 24
    transition_style: str = "Smooth Wipe"
    visual_filter: str = "Vibrant Punch"
    accent_color: str = "Gold"
    show_labels: bool = True
    show_ranks: bool = True
    images_per_side: int = 7
    music_volume: float = 0.90
    music_fade_sec: float = 1.2
    loop_music: bool = True

    def sync_sides(self) -> None:
        self.left_items = [x for x in self.items if x.get("side") == "Left"]
        self.right_items = [x for x in self.items if x.get("side") == "Right"]

    def to_dict(self) -> dict[str, Any]:
        self.sync_sides()
        return {
            "project_id": self.project_id,
            "topic": self.topic,
            "mode": self.mode,
            "left_side": self.left_side,
            "right_side": self.right_side,
            "sport": self.sport,
            "idea": self.idea,
            "prompt": self.prompt,
            "items": [SceneClip.from_dict(x).to_dict() for x in self.items],
            "left_items": [SceneClip.from_dict(x).to_dict() for x in self.left_items],
            "right_items": [SceneClip.from_dict(x).to_dict() for x in self.right_items],
            "overlay_text": self.overlay_text,
            "callout_subtext": self.callout_subtext,
            "finale_cta": self.finale_cta,
            "watermark_text": self.watermark_text,
            "watermark_pos": self.watermark_pos,
            "enable_mid_callout": self.enable_mid_callout,
            "enable_finale_banner": self.enable_finale_banner,
            "vignette_strength": self.vignette_strength,
            "grain_strength": self.grain_strength,
            "duration_sec": self.duration_sec,
            "fps": self.fps,
            "transition_style": self.transition_style,
            "visual_filter": self.visual_filter,
            "accent_color": self.accent_color,
            "show_labels": self.show_labels,
            "show_ranks": self.show_ranks,
            "images_per_side": self.images_per_side,
            "music_volume": self.music_volume,
            "music_fade_sec": self.music_fade_sec,
            "loop_music": self.loop_music,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StudioProjectState":
        raw_items = [SceneClip.from_dict(x).to_dict() for x in (data.get("items") or [])]
        st_obj = cls(
            project_id=str(data.get("project_id") or uuid.uuid4().hex[:12]),
            topic=str(data.get("topic") or ""),
            mode=str(data.get("mode") or "Spotlight Showcase"),
            left_side=str(data.get("left_side") or "Left"),
            right_side=str(data.get("right_side") or "Right"),
            sport=str(data.get("sport") or "football"),
            idea=str(data.get("idea") or ""),
            prompt=str(data.get("prompt") or ""),
            items=raw_items,
            overlay_text=str(data.get("overlay_text") or "LIKE • SUBSCRIBE • BELL"),
            callout_subtext=str(data.get("callout_subtext") or "NEXT REVEAL INCOMING"),
            finale_cta=str(data.get("finale_cta") or "COMMENT YOUR PICK BELOW"),
            watermark_text=str(data.get("watermark_text") or ""),
            watermark_pos=str(data.get("watermark_pos") or "Top Right"),
            enable_mid_callout=bool(data.get("enable_mid_callout", True)),
            enable_finale_banner=bool(data.get("enable_finale_banner", True)),
            vignette_strength=float(data.get("vignette_strength", 0.28)),
            grain_strength=float(data.get("grain_strength", 0.03)),
            duration_sec=int(data.get("duration_sec", 24)),
            fps=int(data.get("fps", 24)),
            transition_style=str(data.get("transition_style") or "Smooth Wipe"),
            visual_filter=str(data.get("visual_filter") or "Vibrant Punch"),
            accent_color=str(data.get("accent_color") or "Gold"),
            show_labels=bool(data.get("show_labels", True)),
            show_ranks=bool(data.get("show_ranks", True)),
            images_per_side=int(data.get("images_per_side", 7)),
            music_volume=float(data.get("music_volume", 0.90)),
            music_fade_sec=float(data.get("music_fade_sec", 1.2)),
            loop_music=bool(data.get("loop_music", True)),
        )
        st_obj.sync_sides()
        return st_obj


def _load_ttf(size: int) -> ImageFont.ImageFont:
    for path in FONT_CANDIDATES:
        try:
            p = Path(path)
            if p.exists():
                return ImageFont.truetype(str(p), size=max(8, int(size)))
        except Exception:
            continue
    return ImageFont.load_default()


def _http_get(
    url: str,
    params: dict[str, Any] | None = None,
    timeout: int = 15,
    retries: int = 2,
) -> requests.Response | None:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json,audio/*,image/*,*/*;q=0.8",
    }
    for attempt in range(max(1, retries)):
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=timeout)
            if resp.status_code == 200:
                return resp
            if resp.status_code in (429, 502, 503, 504) and attempt + 1 < retries:
                continue
            return None
        except Exception:
            if attempt + 1 >= retries:
                return None
    return None


def compute_image_signature(img_bytes: bytes) -> str:
    if not img_bytes:
        return ""
    try:
        with Image.open(BytesIO(img_bytes)) as im:
            small = im.convert("RGB").resize((24, 24), Image.Resampling.BILINEAR)
            arr = np.asarray(small, dtype=np.uint8).tobytes()
            return hashlib.sha256(arr).hexdigest()
    except Exception:
        return hashlib.sha256(img_bytes).hexdigest()


def _image_signature(img_bytes: bytes) -> str:
    return compute_image_signature(img_bytes)


def validate_image_bytes(img_bytes: bytes, min_dim: int = 90) -> tuple[bool, str]:
    if not img_bytes or len(img_bytes) < 512:
        return False, "Empty or corrupted image payload."
    try:
        with Image.open(BytesIO(img_bytes)) as im:
            im.verify()
        with Image.open(BytesIO(img_bytes)) as im2:
            im2.load()
            if im2.width < min_dim or im2.height < min_dim:
                return False, f"Image resolution {im2.width}x{im2.height} is too small."
            return True, f"{im2.width}x{im2.height} ({im2.format or 'IMG'})"
    except Exception as exc:
        return False, f"Invalid image file: {exc}"


def make_slate_image(title: str = "Custom Scene", accent: str = "Gold") -> bytes:
    rgb = ACCENT_PALETTES.get(accent, (250, 204, 21))
    img = Image.new("RGB", (720, 900), (15, 23, 42))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((36, 36, 684, 864), radius=36, outline=rgb, width=6)
    draw.ellipse((240, 220, 480, 460), fill=(30, 41, 59), outline=rgb, width=4)
    font_lg = _load_ttf(34)
    font_sm = _load_ttf(22)
    clean_t = (title or "Custom Scene")[:26]
    tb = draw.textbbox((0, 0), clean_t, font=font_lg)
    tw = tb[2] - tb[0]
    draw.text(((720 - tw) // 2, 515), clean_t, fill=(255, 255, 255), font=font_lg)
    sub = "9:16 SCENE SLATE"
    sb = draw.textbbox((0, 0), sub, font=font_sm)
    sw = sb[2] - sb[0]
    draw.text(((720 - sw) // 2, 570), sub, fill=rgb, font=font_sm)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def parse_matchup_sides(topic: str) -> tuple[str, str, str]:
    clean = " ".join((topic or "").strip().split())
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


def detect_video_mode(topic: str, requested_mode: str = "Auto Detect") -> str:
    if requested_mode in ("Versus Split", "Top List", "Story Montage", "Spotlight Showcase"):
        return requested_mode
    low = (topic or "").strip().lower()
    if re.search(r"\b(?:vs\.?|versus)\b", low):
        return "Versus Split"
    if any(k in low for k in ("top ", "best ", "rank", "ranked", "countdown", "list of")):
        return "Top List"
    if any(k in low for k in ("story", "journey", "history", "timeline", "day in", "routine")):
        return "Story Montage"
    return "Spotlight Showcase"


def build_shorts_metadata(plan: dict[str, Any]) -> dict[str, str]:
    mode = str(plan.get("mode") or "Spotlight Showcase")
    topic = str(plan.get("topic") or "9:16 Short").strip()
    left_s = str(plan.get("left_side") or "Left").strip()
    right_s = str(plan.get("right_side") or "Right").strip()
    selected_items = [x for x in (plan.get("items") or []) if x.get("selected", True)]
    highlights = [str(x.get("label") or "").strip() for x in selected_items[:7] if x.get("label")]
    clean_tag = re.sub(r"[^A-Za-z0-9]", "", topic.title())[:24] or "Shorts"

    if mode == "Versus Split":
        clean_l = re.sub(r"[^A-Za-z0-9]", "", left_s) or "SideA"
        clean_r = re.sub(r"[^A-Za-z0-9]", "", right_s) or "SideB"
        title = f"{left_s} vs {right_s} | Ultimate Showdown #Shorts"
        desc = (
            f"🔥 {left_s} vs {right_s} — Who takes the crown?\n\n"
            f"Lineup & Highlights: {', '.join(highlights) if highlights else topic}\n\n"
            f"👇 Drop your pick in the comments and subscribe for more 9:16 matchups!"
        )
        tags = f"#{clean_l}Vs{clean_r} #{clean_l} #{clean_r} #{clean_tag} #Shorts #Comparison"
    elif mode == "Top List":
        title = f"{topic} | Ranked Countdown #Shorts"
        desc = (
            f"🏆 {topic}\n\n"
            f"Ranked Picks: {', '.join(highlights) if highlights else topic}\n\n"
            f"👇 Which spot was #1 for you? Comment below!"
        )
        tags = f"#{clean_tag} #TopList #Countdown #Shorts #ViralShorts"
    elif mode == "Story Montage":
        title = f"{topic} | Visual Story Reel #Shorts"
        desc = (
            f"✨ {topic}\n\n"
            f"Story Chapters: {', '.join(highlights) if highlights else topic}\n\n"
            f"👇 Save & share for more visual stories!"
        )
        tags = f"#{clean_tag} #StoryReel #VisualStory #Shorts"
    else:
        title = f"{topic} | Featured Showcase #Shorts"
        desc = (
            f"⚡ {topic}\n\n"
            f"Spotlight Scenes: {', '.join(highlights) if highlights else topic}\n\n"
            f"👇 Subscribe for more 9:16 showcases!"
        )
        tags = f"#{clean_tag} #Showcase #Highlights #Shorts"

    return {"title": title, "description": desc, "hashtags": tags}


def serialize_project_json(plan: dict[str, Any]) -> str:
    state = StudioProjectState.from_dict(plan)
    return json.dumps(state.to_dict(), indent=2, default=lambda o: f"<bytes:{len(o)}>")


def search_external_music_tracks(query: str, limit: int = 8) -> list[dict[str, Any]]:
    clean_q = " ".join((query or "").strip().split()) or "dark electronic beat"
    tracks: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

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
                title = str(page.get("title") or "").replace("File:", "").strip()
                ii_list = page.get("imageinfo") or []
                if not ii_list:
                    continue
                ii = ii_list[0]
                url = str(ii.get("url") or "")
                size_b = int(ii.get("size") or 0)
                if not url or url in seen_urls or size_b < 25000 or size_b > 28_000_000:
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
                        "source": TrackSource.WIKIMEDIA.value,
                        "url": url,
                        "ext": ext,
                        "size_mb": round(size_b / (1024 * 1024), 2),
                    }
                )
                if len(tracks) >= limit:
                    return tracks
        except Exception:
            pass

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
                    fname = str(f_info.get("name") or "")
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
                            "source": TrackSource.ARCHIVE.value,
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


def download_direct_audio_url(direct_url: str) -> tuple[bytes | None, str, str]:
    clean_url = (direct_url or "").strip()
    if not clean_url.lower().startswith(("http://", "https://")):
        return None, ".mp3", "Please enter a valid http:// or https:// audio URL."

    resp = _http_get(clean_url, timeout=25)
    if resp is None or len(resp.content) < 10000:
        return None, ".mp3", "Could not download audio from the provided URL."

    path_part = clean_url.split("?", 1)[0].lower()
    ext = ".mp3"
    for cand in (".mp3", ".wav", ".ogg", ".m4a", ".aac", ".flac"):
        if path_part.endswith(cand):
            ext = cand
            break

    fname = Path(path_part).name or "direct_audio_track"
    return resp.content, ext, fname[:68]


def _match_side_key(side_label: str) -> str | None:
    s = (side_label or "").strip().lower()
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
                title = str(hit.get("title") or "").strip()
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


def _search_general_topic_candidates(
    topic: str, mode: str, count_needed: int = 12, rng: random.Random | None = None
) -> list[str]:
    rng = rng or random.Random()
    clean_t = " ".join((topic or "").strip().split())
    queries = [
        clean_t,
        f"{clean_t} examples",
        f"{clean_t} guide",
        f"{clean_t} history",
        f"{clean_t} overview",
    ]
    if mode == "Top List":
        queries.insert(0, f"best {clean_t}")
        queries.insert(1, f"famous {clean_t}")
    elif mode == "Story Montage":
        queries.insert(0, f"{clean_t} timeline")
        queries.insert(1, f"{clean_t} story")

    rng.shuffle(queries)
    hits: list[str] = []
    for q in queries:
        if len(hits) >= count_needed + 14:
            break
        resp = _http_get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": q,
                "srlimit": 14,
                "sroffset": rng.choice([0, 4, 8]),
                "format": "json",
            },
        )
        if resp is None:
            continue
        try:
            for item in resp.json().get("query", {}).get("search", []):
                title = str(item.get("title") or "").strip()
                if title and title not in hits:
                    hits.append(title)
        except Exception:
            continue
    return hits


def detect_subject_focus(img_bytes: bytes) -> tuple[float, float]:
    if not img_bytes:
        return (0.5, 0.24)
    try:
        with Image.open(BytesIO(img_bytes)) as im:
            rgb_img = im.convert("RGB")
    except Exception:
        return (0.5, 0.24)

    if HAS_CV2 and FACE_CASCADE is not None:
        try:
            prev = rgb_img.copy()
            prev.thumbnail((420, 420))
            gray = cv2.cvtColor(np.array(prev), cv2.COLOR_RGB2GRAY)
            faces = FACE_CASCADE.detectMultiScale(
                gray, scaleFactor=1.12, minNeighbors=2, minSize=(24, 24)
            )
            if len(faces) > 0:
                x, y, w, h = max(faces, key=lambda r: r[2] * r[3])
                cx = min(0.85, max(0.15, float((x + w * 0.5) / max(prev.width, 1))))
                cy = min(0.75, max(0.12, float((y + h * 0.42) / max(prev.height, 1))))
                return (cx, cy)
        except Exception:
            pass
    return (0.5, 0.24)


def _fetch_unique_wiki_image(
    query_text: str,
    seen_signatures: set[str],
    rng: random.Random,
    require_face: bool = True,
) -> tuple[bytes | None, str, str | None, tuple[float, float]]:
    resp = _http_get(
        "https://en.wikipedia.org/w/api.php",
        params={
            "action": "query",
            "generator": "search",
            "gsrsearch": query_text,
            "gsrlimit": 8,
            "prop": "pageimages",
            "piprop": "thumbnail",
            "pithumbsize": 860,
            "format": "json",
        },
    )
    if resp is None:
        return None, "Lookup failed", None, (0.5, 0.24)

    try:
        pages = list(resp.json().get("query", {}).get("pages", {}).values())
    except Exception:
        return None, "Parse failed", None, (0.5, 0.24)

    rng.shuffle(pages)
    for page in pages:
        title = str(page.get("title") or "")
        thumb = page.get("thumbnail")
        if not isinstance(thumb, dict) or not thumb.get("source"):
            continue
        src = str(thumb["source"])
        if src.lower().endswith(".svg"):
            continue

        img_resp = _http_get(src, timeout=14)
        if img_resp is None or len(img_resp.content) < 2000:
            continue

        ok, _ = validate_image_bytes(img_resp.content, min_dim=110)
        if not ok:
            continue

        sig = _image_signature(img_resp.content)
        if sig in seen_signatures:
            continue

        focus_pt = detect_subject_focus(img_resp.content)
        try:
            with Image.open(BytesIO(img_resp.content)) as im:
                im.load()
                if require_face and HAS_CV2 and FACE_CASCADE is not None:
                    prev = im.convert("RGB")
                    prev.thumbnail((500, 500))
                    gray = cv2.cvtColor(np.array(prev), cv2.COLOR_RGB2GRAY)
                    faces = FACE_CASCADE.detectMultiScale(
                        gray, scaleFactor=1.12, minNeighbors=2, minSize=(30, 30)
                    )
                    if len(faces) == 0:
                        return img_resp.content, f"Unique Wiki ({title} • Soft)", sig, focus_pt
            return img_resp.content, f"Unique Verified ({title})", sig, focus_pt
        except Exception:
            continue

    return None, "No unique image", None, (0.5, 0.24)


def _collect_side_unique(
    side_label: str,
    sport: str,
    side_tag: str,
    seen_signatures: set[str],
    used_labels: set[str],
    rng: random.Random,
    target_per_side: int = 7,
) -> list[dict[str, Any]]:
    candidates = _search_side_candidates(side_label, sport, count_needed=target_per_side, rng=rng)
    collected: list[dict[str, Any]] = []

    for cand in candidates:
        if len(collected) >= target_per_side:
            break
        lbl_key = f"{side_tag}:{cand}".lower()
        if lbl_key in used_labels:
            continue

        img_b, status, sig, focus_pt = _fetch_unique_wiki_image(
            f"{cand} {side_label}", seen_signatures=seen_signatures, rng=rng, require_face=True
        )
        if not img_b:
            img_b, status, sig, focus_pt = _fetch_unique_wiki_image(
                cand, seen_signatures=seen_signatures, rng=rng, require_face=False
            )

        if img_b and sig:
            seen_signatures.add(sig)
            used_labels.add(lbl_key)
            clip = SceneClip(
                label=cand,
                subtitle=f"{side_label} • {sport.title()}",
                side=side_tag,
                status=status,
                image=img_b,
                sig=sig,
                selected=True,
                motion="Dynamic Pulse",
                transition="Smooth Wipe",
                card_shape="Circle Medal",
                zoom_focus=focus_pt,
            )
            collected.append(clip.to_dict())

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
        img_b, status, sig, focus_pt = _fetch_unique_wiki_image(
            q, seen_signatures=seen_signatures, rng=rng, require_face=False
        )
        if img_b and sig:
            seen_signatures.add(sig)
            slot_lbl = f"{side_label} Pick #{len(collected) + 1}"
            clip = SceneClip(
                label=slot_lbl,
                subtitle=f"{side_label} Lineup",
                side=side_tag,
                status=f"{status} (Unique)",
                image=img_b,
                sig=sig,
                selected=True,
                motion="Dynamic Pulse",
                transition="Smooth Wipe",
                card_shape="Circle Medal",
                zoom_focus=focus_pt,
            )
            collected.append(clip.to_dict())

    return collected[:target_per_side]


def _collect_universal_topic_items(
    topic: str,
    mode: str,
    target_count: int,
    seen_signatures: set[str],
    used_labels: set[str],
    rng: random.Random,
) -> list[dict[str, Any]]:
    candidates = _search_general_topic_candidates(topic, mode=mode, count_needed=target_count, rng=rng)
    collected: list[dict[str, Any]] = []
    default_motions = [
        "Ken Burns Zoom In",
        "Pan Left-to-Right",
        "Ken Burns Zoom Out",
        "Pan Right-to-Left",
        "Float Drift",
    ]

    for idx_c, cand in enumerate(candidates):
        if len(collected) >= target_count:
            break
        key_l = cand.lower()
        if key_l in used_labels:
            continue
        img_b, status, sig, focus_pt = _fetch_unique_wiki_image(
            cand, seen_signatures=seen_signatures, rng=rng, require_face=False
        )
        if not img_b:
            img_b, status, sig, focus_pt = _fetch_unique_wiki_image(
                f"{cand} {topic}", seen_signatures=seen_signatures, rng=rng, require_face=False
            )
        if img_b and sig:
            seen_signatures.add(sig)
            used_labels.add(key_l)
            clip = SceneClip(
                label=cand,
                subtitle=topic.strip()[:36],
                side="Main",
                status=status,
                image=img_b,
                sig=sig,
                selected=True,
                motion=default_motions[idx_c % len(default_motions)],
                transition="Smooth Wipe" if idx_c % 2 == 0 else "Crossfade",
                card_shape="Rounded Card",
                zoom_focus=focus_pt,
            )
            collected.append(clip.to_dict())

    fallback_queries = [
        topic,
        f"{topic} gallery",
        f"{topic} art",
        f"{topic} architecture",
        f"{topic} nature",
        f"{topic} design",
    ]
    idx = 0
    while len(collected) < target_count and idx < len(fallback_queries) * 3:
        q = fallback_queries[idx % len(fallback_queries)]
        idx += 1
        img_b, status, sig, focus_pt = _fetch_unique_wiki_image(
            q, seen_signatures=seen_signatures, rng=rng, require_face=False
        )
        if img_b and sig:
            seen_signatures.add(sig)
            lbl = f"{topic.strip()} #{len(collected) + 1}"
            clip = SceneClip(
                label=lbl,
                subtitle=mode,
                side="Main",
                status=f"{status} ({mode})",
                image=img_b,
                sig=sig,
                selected=True,
                motion=default_motions[len(collected) % len(default_motions)],
                transition="Crossfade",
                card_shape="Rounded Card",
                zoom_focus=focus_pt,
            )
            collected.append(clip.to_dict())

    return collected[:target_count]


def build_universal_scene_plan(
    topic: str, per_side: int = 7, requested_mode: str = "Auto Detect"
) -> dict[str, Any]:
    per_side = max(1, min(8, int(per_side)))
    mode = detect_video_mode(topic, requested_mode=requested_mode)
    left_side, right_side, sport = parse_matchup_sides(topic)
    rng = random.Random()
    seen_signatures: set[str] = set()
    used_labels: set[str] = set()

    if mode == "Versus Split":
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
        combined_items: list[dict[str, Any]] = []
        for i in range(max(len(left_items), len(right_items))):
            if i < len(left_items):
                combined_items.append(left_items[i])
            if i < len(right_items):
                combined_items.append(right_items[i])

        idea_text = (
            f"9:16 Versus Split Short for '{topic}' ({len(left_items)} Left + {len(right_items)} Right): "
            f"unique subject-focused cards, zig-zag lineup, mid-video callout, finale card, and external audio."
        )
        prompt_text = (
            f"9:16 (1080x1920) [{mode}] for '{left_side} vs {right_side}':\n"
            f"- Left: {', '.join(x['label'] for x in left_items)}\n"
            f"- Right: {', '.join(x['label'] for x in right_items)}"
        )
        project = StudioProjectState(
            topic=topic,
            mode=mode,
            left_side=left_side,
            right_side=right_side,
            sport=sport,
            idea=idea_text,
            prompt=prompt_text,
            items=combined_items,
            left_items=left_items,
            right_items=right_items,
            images_per_side=per_side,
            callout_subtext="RIVAL SIDE REVEAL NEXT",
            finale_cta=f"{left_side.upper()} VS {right_side.upper()} — WHO WINS?",
        )
        return project.to_dict()

    total_target = min(10, max(4, per_side))
    main_items = _collect_universal_topic_items(
        topic=topic,
        mode=mode,
        target_count=total_target,
        seen_signatures=seen_signatures,
        used_labels=used_labels,
        rng=rng,
    )
    idea_text = (
        f"9:16 [{mode}] Short for '{topic}' ({len(main_items)} unique scenes): "
        f"motion framing, card shapes, captions, transitions, and external audio mix."
    )
    prompt_text = (
        f"9:16 (1080x1920) [{mode}] for '{topic}':\n"
        f"- Scenes ({len(main_items)}): {', '.join(x['label'] for x in main_items)}"
    )
    project = StudioProjectState(
        topic=topic,
        mode=mode,
        left_side=left_side,
        right_side=right_side,
        sport=sport,
        idea=idea_text,
        prompt=prompt_text,
        items=main_items,
        left_items=[],
        right_items=[],
        images_per_side=per_side,
        callout_subtext="MORE SCENES COMING UP",
        finale_cta="SUBSCRIBE FOR MORE 9:16 SHORTS",
    )
    return project.to_dict()


def collect_sixteen_wiki_images(topic: str, per_side: int = 7) -> dict[str, Any]:
    return build_universal_scene_plan(topic=topic, per_side=per_side, requested_mode="Auto Detect")


def _apply_visual_filter(img: Image.Image, filter_name: str) -> Image.Image:
    rgb = img.convert("RGB")
    if filter_name == "Vibrant Punch":
        arr = np.asarray(rgb, dtype=np.float32)
        mean = arr.mean(axis=(0, 1), keepdims=True)
        arr = np.clip((arr - mean) * 1.18 + mean + 6.0, 0, 255).astype(np.uint8)
        return Image.fromarray(arr, mode="RGB")
    if filter_name == "Crisp Contrast":
        arr = np.asarray(rgb, dtype=np.float32)
        arr = np.clip((arr - 128.0) * 1.24 + 128.0, 0, 255).astype(np.uint8)
        return Image.fromarray(arr, mode="RGB")
    if filter_name == "Noir Studio":
        gray = rgb.convert("L")
        arr = np.asarray(gray, dtype=np.float32)
        arr = np.clip((arr - 128.0) * 1.22 + 128.0, 0, 255).astype(np.uint8)
        return Image.fromarray(arr, mode="L").convert("RGB")
    if filter_name == "Warm Cinema":
        arr = np.asarray(rgb, dtype=np.float32)
        arr[..., 0] = np.clip(arr[..., 0] * 1.08 + 8.0, 0, 255)
        arr[..., 1] = np.clip(arr[..., 1] * 1.02 + 3.0, 0, 255)
        arr[..., 2] = np.clip(arr[..., 2] * 0.92, 0, 255)
        return Image.fromarray(arr.astype(np.uint8), mode="RGB")
    if filter_name == "Cool Cyber":
        arr = np.asarray(rgb, dtype=np.float32)
        arr[..., 0] = np.clip(arr[..., 0] * 0.92, 0, 255)
        arr[..., 1] = np.clip(arr[..., 1] * 1.02 + 2.0, 0, 255)
        arr[..., 2] = np.clip(arr[..., 2] * 1.10 + 8.0, 0, 255)
        return Image.fromarray(arr.astype(np.uint8), mode="RGB")
    return rgb


def _apply_motion_crop(
    rgb_img: Image.Image,
    target_w: int,
    target_h: int,
    motion: str,
    frac: float,
    focus: tuple[float, float],
) -> Image.Image:
    f = max(0.0, min(1.0, frac))
    fx, fy = focus
    if motion == "Ken Burns Zoom In":
        scale = 1.0 + 0.14 * f
        return ImageOps.fit(
            rgb_img,
            (max(16, int(target_w * scale)), max(16, int(target_h * scale))),
            method=Image.Resampling.LANCZOS,
            centering=(fx, fy),
        ).resize((target_w, target_h), Image.Resampling.BICUBIC)
    if motion == "Ken Burns Zoom Out":
        scale = 1.14 - 0.14 * f
        return ImageOps.fit(
            rgb_img,
            (max(16, int(target_w * scale)), max(16, int(target_h * scale))),
            method=Image.Resampling.LANCZOS,
            centering=(fx, fy),
        ).resize((target_w, target_h), Image.Resampling.BICUBIC)
    if motion == "Pan Left-to-Right":
        cx = min(0.88, max(0.12, 0.25 + 0.50 * f))
        return ImageOps.fit(
            rgb_img, (target_w, target_h), method=Image.Resampling.LANCZOS, centering=(cx, fy)
        )
    if motion == "Pan Right-to-Left":
        cx = min(0.88, max(0.12, 0.75 - 0.50 * f))
        return ImageOps.fit(
            rgb_img, (target_w, target_h), method=Image.Resampling.LANCZOS, centering=(cx, fy)
        )
    if motion == "Float Drift":
        cy = min(0.82, max(0.18, fy + 0.08 * math.sin(f * math.pi * 2)))
        return ImageOps.fit(
            rgb_img, (target_w, target_h), method=Image.Resampling.LANCZOS, centering=(fx, cy)
        )
    return ImageOps.fit(
        rgb_img, (target_w, target_h), method=Image.Resampling.LANCZOS, centering=(fx, fy)
    )


def _make_pro_card(
    img_bytes: bytes,
    size: int,
    ring_rgb: tuple[int, int, int],
    caption_text: str,
    rank_num: int | None = None,
    show_label: bool = True,
    filter_name: str = "Vibrant Punch",
    focus_pt: tuple[float, float] = (0.5, 0.22),
    is_emblem: bool = False,
) -> Image.Image:
    shadow_pad = 14
    pill_h = 34 if (show_label and not is_emblem) else 0
    canvas_w = size + shadow_pad * 2 + 28
    canvas_h = size + shadow_pad * 2 + pill_h
    out = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

    cx0 = (canvas_w - size) // 2
    cy0 = shadow_pad

    glow = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(glow)
    g_draw.ellipse((cx0 - 4, cy0 - 2, cx0 + size + 4, cy0 + size + 6), fill=(*ring_rgb, 65))
    g_draw.ellipse((cx0 + 3, cy0 + 7, cx0 + size + 3, cy0 + size + 7), fill=(0, 0, 0, 145))
    out = Image.alpha_composite(out, glow.filter(ImageFilter.GaussianBlur(radius=7)))

    with Image.open(BytesIO(img_bytes)) as im:
        filtered = _apply_visual_filter(im, filter_name)
        if is_emblem:
            fitted = ImageOps.contain(filtered, (size, size), method=Image.Resampling.LANCZOS)
            disc = Image.new("RGB", (size, size), (255, 255, 255))
            disc.paste(fitted, ((size - fitted.width) // 2, (size - fitted.height) // 2))
        else:
            disc = ImageOps.fit(
                filtered, (size, size), method=Image.Resampling.LANCZOS, centering=focus_pt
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


def _build_universal_backdrop(
    width: int, height: int, accent_rgb: tuple[int, int, int], mode: str
) -> Image.Image:
    y_grad = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    if mode == "Top List":
        c_top = np.array([20.0, 27.0, 48.0], dtype=np.float32)
        c_bot = np.array([8.0, 12.0, 24.0], dtype=np.float32)
    elif mode == "Story Montage":
        c_top = np.array([42.0, 22.0, 56.0], dtype=np.float32)
        c_bot = np.array([12.0, 14.0, 28.0], dtype=np.float32)
    else:
        c_top = np.array([15.0, 36.0, 48.0], dtype=np.float32)
        c_bot = np.array([8.0, 14.0, 22.0], dtype=np.float32)

    col = np.clip(c_top * (1.0 - y_grad) + c_bot * y_grad, 0, 255).astype(np.uint8)
    arr = np.broadcast_to(col, (height, width, 3)).copy()
    bg = Image.fromarray(arr, mode="RGB").convert("RGBA")
    draw = ImageDraw.Draw(bg)
    draw.rectangle((0, 0, width, 12), fill=(*accent_rgb, 255))
    return bg


def _render_shaped_hero(
    filtered_rgb: Image.Image,
    motion: str,
    local_frac: float,
    focus: tuple[float, float],
    card_shape: str,
    accent_rgb: tuple[int, int, int],
    canvas_w: int,
    canvas_h: int,
) -> tuple[Image.Image, tuple[int, int]]:
    cx = canvas_w // 2
    cy = 910

    if card_shape == "Circle Medal":
        d = 760
        hero_rgb = _apply_motion_crop(filtered_rgb, d, d, motion, local_frac, focus)
        mask = Image.new("L", (d, d), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, d - 1, d - 1), fill=255)
        layer = Image.new("RGBA", (d, d), (0, 0, 0, 0))
        layer.paste(hero_rgb.convert("RGBA"), (0, 0), mask)
        dr = ImageDraw.Draw(layer)
        dr.ellipse((4, 4, d - 5, d - 5), outline=(255, 255, 255, 245), width=8)
        dr.ellipse((12, 12, d - 13, d - 13), outline=(*accent_rgb, 255), width=4)
        return layer, (cx - d // 2, cy - d // 2)

    if card_shape == "Polaroid Frame":
        inner_w, inner_h = 810, 920
        pad_x, pad_top, pad_bot = 36, 36, 118
        fw, fh = inner_w + pad_x * 2, inner_h + pad_top + pad_bot
        hero_rgb = _apply_motion_crop(filtered_rgb, inner_w, inner_h, motion, local_frac, focus)
        layer = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        dr = ImageDraw.Draw(layer)
        dr.rounded_rectangle(
            (0, 0, fw - 1, fh - 1),
            radius=28,
            fill=(248, 250, 252, 248),
            outline=(*accent_rgb, 255),
            width=4,
        )
        layer.paste(hero_rgb.convert("RGBA"), (pad_x, pad_top))
        return layer, (cx - fw // 2, cy - fh // 2)

    card_w, card_h = 880, 1060
    hero_rgb = _apply_motion_crop(filtered_rgb, card_w, card_h, motion, local_frac, focus)
    mask = Image.new("L", (card_w, card_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, card_w - 1, card_h - 1), radius=42, fill=255)
    layer = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    layer.paste(hero_rgb.convert("RGBA"), (0, 0), mask)
    dr = ImageDraw.Draw(layer)
    dr.rounded_rectangle((2, 2, card_w - 3, card_h - 3), radius=42, outline=(*accent_rgb, 255), width=6)
    return layer, (cx - card_w // 2, cy - card_h // 2)


def _draw_watermark(
    frame_rgba: Image.Image,
    watermark_text: str,
    watermark_pos: str,
    accent_rgb: tuple[int, int, int],
) -> Image.Image:
    clean_wm = (watermark_text or "").strip()
    if not clean_wm or watermark_pos == "None":
        return frame_rgba

    w, h = frame_rgba.size
    out = frame_rgba.copy()
    draw = ImageDraw.Draw(out)
    font = _load_ttf(22)
    label = clean_wm[:26]
    bb = draw.textbbox((0, 0), label, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pw, ph = tw + 26, th + 12

    if watermark_pos == "Top Left":
        x0, y0 = 36, 36
    elif watermark_pos == "Bottom Left":
        x0, y0 = 36, h - ph - 44
    elif watermark_pos == "Bottom Right":
        x0, y0 = w - pw - 36, h - ph - 44
    else:
        x0, y0 = w - pw - 36, 36

    draw.rounded_rectangle(
        (x0, y0, x0 + pw, y0 + ph),
        radius=ph // 2,
        fill=(10, 15, 29, 175),
        outline=(*accent_rgb, 180),
        width=2,
    )
    draw.text(
        (x0 + (pw - tw) // 2, y0 + (ph - th) // 2 - 1),
        label,
        fill=(255, 255, 255, 225),
        font=font,
    )
    return out


def _render_universal_scene_frame(
    backdrop: Image.Image,
    item: dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    topic: str,
    mode: str,
    accent_rgb: tuple[int, int, int],
    default_filter: str,
    show_labels: bool,
    show_ranks: bool,
    local_frac: float,
    watermark_text: str = "",
    watermark_pos: str = "None",
) -> Image.Image:
    width, height = backdrop.size
    clip_obj = SceneClip.from_dict(item)
    active_filter = (
        clip_obj.filter_override
        if clip_obj.filter_override and clip_obj.filter_override != "Inherit"
        else default_filter
    )

    with Image.open(BytesIO(clip_obj.image)) as im:
        filtered = _apply_visual_filter(im, active_filter)
        focus = clip_obj.zoom_focus

        bg_cover = (
            ImageOps.fit(filtered, (width, height), method=Image.Resampling.LANCZOS, centering=focus)
            .filter(ImageFilter.GaussianBlur(radius=22))
            .convert("RGBA")
        )
        dim_layer = Image.new("RGBA", (width, height), (6, 10, 20, 145))
        frame = Image.alpha_composite(bg_cover, dim_layer)

        hero_layer, (sx0, sy0) = _render_shaped_hero(
            filtered_rgb=filtered,
            motion=clip_obj.motion,
            local_frac=local_frac,
            focus=focus,
            card_shape=clip_obj.card_shape,
            accent_rgb=accent_rgb,
            canvas_w=width,
            canvas_h=height,
        )

        shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        s_draw = ImageDraw.Draw(shadow)
        s_draw.rounded_rectangle(
            (sx0 + 6, sy0 + 14, sx0 + hero_layer.width + 6, sy0 + hero_layer.height + 14),
            radius=36,
            fill=(0, 0, 0, 175),
        )
        frame = Image.alpha_composite(frame, shadow.filter(ImageFilter.GaussianBlur(radius=10)))
        frame.paste(hero_layer, (sx0, sy0), hero_layer)

    draw = ImageDraw.Draw(frame)
    mode_tag = mode.upper()
    t_font = _load_ttf(34)
    m_font = _load_ttf(20)
    topic_txt = (topic or "9:16 SHORT").strip()[:38]

    draw.rounded_rectangle(
        (80, 84, width - 80, 224),
        radius=28,
        fill=(10, 15, 29, 225),
        outline=(*accent_rgb, 220),
        width=3,
    )
    mb = draw.textbbox((0, 0), mode_tag, font=m_font)
    mw = mb[2] - mb[0]
    draw.text(((width - mw) // 2, 102), mode_tag, fill=(*accent_rgb, 255), font=m_font)

    tb = draw.textbbox((0, 0), topic_txt, font=t_font)
    tw = tb[2] - tb[0]
    draw.text(((width - tw) // 2, 146), topic_txt, fill=(255, 255, 255, 255), font=t_font)

    if show_ranks:
        rank_txt = f"#{scene_idx + 1} / {max(total_scenes, 1)}"
        r_font = _load_ttf(26)
        rb = draw.textbbox((0, 0), rank_txt, font=r_font)
        rw, rh = rb[2] - rb[0], rb[3] - rb[1]
        pw, ph = rw + 36, rh + 18
        px0 = (width - pw) // 2
        py0 = 252
        draw.rounded_rectangle(
            (px0, py0, px0 + pw, py0 + ph),
            radius=ph // 2,
            fill=(15, 23, 42, 245),
            outline=(*accent_rgb, 255),
            width=3,
        )
        draw.text(
            ((width - rw) // 2, py0 + (ph - rh) // 2 - 1),
            rank_txt,
            fill=(255, 255, 255, 255),
            font=r_font,
        )

    if show_labels and clip_obj.label:
        cap_txt = clip_obj.label[:42]
        sub_txt = clip_obj.subtitle[:48]
        c_font = _load_ttf(32)
        s_font = _load_ttf(20)
        cb = draw.textbbox((0, 0), cap_txt, font=c_font)
        cw, ch = cb[2] - cb[0], cb[3] - cb[1]
        extra_h = 28 if sub_txt else 0
        box_w = min(width - 96, max(440, cw + 56))
        box_h = ch + 34 + extra_h
        bx0 = (width - box_w) // 2
        by0 = height - box_h - 110
        draw.rounded_rectangle(
            (bx0, by0, bx0 + box_w, by0 + box_h),
            radius=26,
            fill=(10, 15, 29, 238),
            outline=(*accent_rgb, 240),
            width=3,
        )
        draw.text(
            ((width - cw) // 2, by0 + 14),
            cap_txt,
            fill=(255, 255, 255, 255),
            font=c_font,
        )
        if sub_txt:
            sb = draw.textbbox((0, 0), sub_txt, font=s_font)
            sw = sb[2] - sb[0]
            draw.text(
                ((width - sw) // 2, by0 + 18 + ch),
                sub_txt,
                fill=(*accent_rgb, 255),
                font=s_font,
            )

    return _draw_watermark(frame, watermark_text, watermark_pos, accent_rgb)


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


def _render_callout_overlay(
    width: int,
    height: int,
    scale: float,
    accent_rgb: tuple[int, int, int],
    main_line: str = "LIKE • SUBSCRIBE • BELL",
    sub_line: str = "RIVAL SIDE REVEAL NEXT",
) -> Image.Image:
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 130))
    draw = ImageDraw.Draw(overlay)

    base_w = 780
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

    t1 = (main_line or "LIKE • SUBSCRIBE • BELL")[:36]
    b1 = draw.textbbox((0, 0), t1, font=main_font)
    w1, h1 = b1[2] - b1[0], b1[3] - b1[1]
    draw.text(
        ((width - w1) // 2, y0 + int(ch * 0.34) - h1 // 2),
        t1,
        fill=(255, 255, 255, 255),
        font=main_font,
    )

    t2 = (sub_line or "RIVAL SIDE REVEAL NEXT")[:42]
    b2 = draw.textbbox((0, 0), t2, font=sub_font)
    w2, h2 = b2[2] - b2[0], b2[3] - b2[1]
    draw.text(
        ((width - w2) // 2, y0 + int(ch * 0.67) - h2 // 2),
        t2,
        fill=(*accent_rgb, 255),
        font=sub_font,
    )

    return overlay


def _render_finale_banner(
    width: int,
    height: int,
    left_side: str,
    right_side: str,
    accent_rgb: tuple[int, int, int],
    cta_line: str = "WHO TAKES THE CROWN? COMMENT BELOW",
) -> Image.Image:
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 95))
    draw = ImageDraw.Draw(overlay)
    bw, bh = 880, 150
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

    txt2 = (cta_line or "WHO TAKES THE CROWN? COMMENT BELOW")[:46]
    b2 = draw.textbbox((0, 0), txt2, font=f_sub)
    w2 = b2[2] - b2[0]
    draw.text(((width - w2) // 2, y0 + 84), txt2, fill=(*accent_rgb, 255), font=f_sub)
    return overlay


def _post_process_rgb(
    frame_rgb: np.ndarray,
    progress_frac: float,
    accent_rgb: tuple[int, int, int],
    vignette_strength: float = 0.28,
    grain_strength: float = 0.03,
) -> np.ndarray:
    out = frame_rgb.astype(np.float32)
    h, w, _ = out.shape

    if vignette_strength > 0.0:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        nx = (xx - w * 0.5) / max(w * 0.5, 1.0)
        ny = (yy - h * 0.5) / max(h * 0.5, 1.0)
        dist = np.sqrt(nx * nx + ny * ny)
        vig = np.clip(1.0 - vignette_strength * np.power(dist, 1.65), 0.35, 1.0)[..., None]
        out *= vig

    if grain_strength > 0.0:
        rng = np.random.default_rng(int(progress_frac * 100000) % 9973)
        noise = rng.normal(0.0, grain_strength * 255.0, size=(h, w, 1)).astype(np.float32)
        out += noise

    final_u8 = np.clip(out, 0, 255).astype(np.uint8)
    bar_h = 8
    y0 = h - bar_h
    final_u8[y0:h, 0:w] = np.array([15, 23, 42], dtype=np.uint8)
    fill_w = max(0, min(w, int(w * progress_frac)))
    if fill_w > 0:
        final_u8[y0:h, 0:fill_w] = np.array(accent_rgb, dtype=np.uint8)
    return final_u8


def _encode_lightweight_mp4(
    raw_mp4: Path,
    out_mp4: Path,
    fps: int = 24,
    audio_file: Path | None = None,
    duration_sec: float = 24.0,
    volume: float = 0.85,
    fade_sec: float = 1.2,
    loop_audio: bool = True,
) -> bool:
    """Re-encodes with bounded bitrate/CRF so 1080x1920 shorts stay fast and ~6-18 MB."""
    if not HAS_IMAGEIO or imageio_ffmpeg is None:
        return False
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [exe, "-y", "-i", str(raw_mp4)]
    if audio_file is not None and audio_file.exists():
        if loop_audio:
            cmd.extend(["-stream_loop", "-1"])
        cmd.extend(["-i", str(audio_file)])

    cmd.extend(
        [
            "-t",
            f"{max(1.0, float(duration_sec)):.2f}",
            "-r",
            str(max(12, int(fps))),
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "26",
            "-b:v",
            "2400k",
            "-maxrate",
            "3200k",
            "-bufsize",
            "6400k",
            "-pix_fmt",
            "yuv420p",
        ]
    )

    if audio_file is not None and audio_file.exists():
        safe_fade = max(0.1, min(4.0, float(fade_sec)))
        fade_out_start = max(0.0, float(duration_sec) - safe_fade)
        af_expr = (
            f"volume={max(0.1, min(1.5, float(volume)))},"
            f"afade=t=in:st=0:d={safe_fade:.2f},"
            f"afade=t=out:st={fade_out_start:.2f}:d={safe_fade:.2f}"
        )
        cmd.extend(["-af", af_expr, "-c:a", "aac", "-b:a", "128k"])
    else:
        cmd.append("-an")

    cmd.extend(["-movflags", "+faststart", str(out_mp4)])
    res = subprocess.run(cmd, capture_output=True, text=True)
    return res.returncode == 0 and out_mp4.exists() and out_mp4.stat().st_size > 1024


def _ease_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def _select_unique_items(items: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    selected_only: list[dict[str, Any]] = []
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


def _apply_transition_blend(
    prev_rgb: np.ndarray,
    cur_rgb: np.ndarray,
    alpha: float,
    transition_style: str,
) -> np.ndarray:
    h, w, _ = cur_rgb.shape
    a = max(0.0, min(1.0, alpha))
    if transition_style == "Smooth Wipe":
        split_x = int(w * a)
        blended = prev_rgb.copy()
        blended[:, :split_x] = cur_rgb[:, :split_x]
        return blended
    if transition_style == "Slide Reveal":
        shift_y = int(h * (1.0 - a))
        blended = prev_rgb.copy()
        if shift_y < h:
            blended[shift_y:, :] = cur_rgb[: h - shift_y, :]
        return blended
    if transition_style == "Zoom Cut":
        zoom_f = 1.12 - 0.12 * a
        zw = max(w, int(w * zoom_f))
        zh = max(h, int(h * zoom_f))
        pil_cur = Image.fromarray(cur_rgb, mode="RGB").resize((zw, zh), Image.Resampling.BICUBIC)
        ox = (zw - w) // 2
        oy = (zh - h) // 2
        zoomed_rgb = np.asarray(pil_cur.crop((ox, oy, ox + w, oy + h)))
        return np.clip(prev_rgb * (1.0 - a) + zoomed_rgb * a, 0, 255).astype(np.uint8)
    return np.clip(prev_rgb * (1.0 - a) + cur_rgb * a, 0, 255).astype(np.uint8)


def render_universal_short_video(
    plan: dict[str, Any],
    transition_style: str = "Smooth Wipe",
    visual_filter: str = "Vibrant Punch",
    accent_color: str = "Gold",
    show_labels: bool = True,
    show_ranks: bool = True,
    images_per_side: int = 7,
    music_volume: float = 0.85,
    music_fade_sec: float = 1.2,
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

    project = StudioProjectState.from_dict(plan)
    mode = project.mode or detect_video_mode(project.topic, "Auto Detect")
    accent_rgb = ACCENT_PALETTES.get(accent_color, (250, 204, 21))
    width, height = 1080, 1920
    total_frames = max(int(duration_sec * fps), fps * 6)
    cap_side = max(1, min(8, int(images_per_side)))

    if mode == "Versus Split":
        left_items = _select_unique_items(project.left_items, limit=cap_side)
        right_items = _select_unique_items(project.right_items, limit=cap_side)
        if not left_items and not right_items:
            fallback = _select_unique_items(project.items, limit=cap_side * 2)
            left_items = fallback[:cap_side]
            right_items = fallback[cap_side : cap_side * 2]
        if not left_items and not right_items:
            return None, "No selected unique images available to render the video."
        used_count = len(left_items) + len(right_items)
        scene_items: list[dict[str, Any]] = []
    else:
        scene_items = _select_unique_items(project.items, limit=max(1, min(14, cap_side + 4)))
        if not scene_items:
            return None, "No selected unique images available to render the video."
        used_count = len(scene_items)
        left_items = []
        right_items = []

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        raw_mp4 = tmp_path / "raw_stream.mp4"
        final_mp4 = tmp_path / "final_short.mp4"

        writer = imageio.get_writer(
            str(raw_mp4),
            fps=fps,
            codec="libx264",
            quality=4,
            pixelformat="yuv420p",
            macro_block_size=None,
        )
        prev_rgb: np.ndarray | None = None

        try:
            if mode == "Versus Split":
                half_w = width // 2
                base = _build_split_arena_canvas(
                    width, height, project.left_side, project.right_side, accent_rgb
                )
                finale_overlay = _render_finale_banner(
                    width,
                    height,
                    project.left_side,
                    project.right_side,
                    accent_rgb,
                    cta_line=project.finale_cta,
                )

                emblem_sz = 136
                portrait_sz = 152 if cap_side >= 7 else 160

                left_emblem: tuple[Image.Image, tuple[int, int]] | None = None
                left_portraits_raw = left_items
                if len(left_items) >= 2:
                    c0 = SceneClip.from_dict(left_items[0])
                    e_card = _make_pro_card(
                        c0.image,
                        emblem_sz,
                        accent_rgb,
                        c0.label,
                        show_label=False,
                        filter_name=visual_filter,
                        focus_pt=c0.zoom_focus,
                        is_emblem=True,
                    )
                    left_emblem = (e_card, (half_w // 2 - e_card.width // 2, 126))
                    left_portraits_raw = left_items[1:]

                right_emblem: tuple[Image.Image, tuple[int, int]] | None = None
                right_portraits_raw = right_items
                if len(right_items) >= 2:
                    c0r = SceneClip.from_dict(right_items[0])
                    e_card = _make_pro_card(
                        c0r.image,
                        emblem_sz,
                        accent_rgb,
                        c0r.label,
                        show_label=False,
                        filter_name=visual_filter,
                        focus_pt=c0r.zoom_focus,
                        is_emblem=True,
                    )
                    right_emblem = (e_card, (half_w + (width - half_w) // 2 - e_card.width // 2, 126))
                    right_portraits_raw = right_items[1:]

                left_slots = []
                l_count = max(len(left_portraits_raw), 1)
                for i, raw_it in enumerate(left_portraits_raw):
                    it_clip = SceneClip.from_dict(raw_it)
                    card = _make_pro_card(
                        it_clip.image,
                        portrait_sz,
                        (254, 202, 202),
                        it_clip.label,
                        rank_num=(i + 1) if show_ranks else None,
                        show_label=show_labels,
                        filter_name=visual_filter,
                        focus_pt=it_clip.zoom_focus,
                        is_emblem=False,
                    )
                    left_slots.append(
                        (card, _compute_zigzag_coords("Left", i, l_count, card.width, card.height, width, height))
                    )

                right_slots = []
                r_count = max(len(right_portraits_raw), 1)
                for i, raw_it in enumerate(right_portraits_raw):
                    it_clip = SceneClip.from_dict(raw_it)
                    card = _make_pro_card(
                        it_clip.image,
                        portrait_sz,
                        (191, 219, 254),
                        it_clip.label,
                        rank_num=(i + 1) if show_ranks else None,
                        show_label=show_labels,
                        filter_name=visual_filter,
                        focus_pt=it_clip.zoom_focus,
                        is_emblem=False,
                    )
                    right_slots.append(
                        (card, _compute_zigzag_coords("Right", i, r_count, card.width, card.height, width, height))
                    )

                blur_duration = max(int(2.2 * fps), 24)
                blur_start = int(total_frames * 0.42)
                blur_end = min(total_frames - max(int(1.6 * fps), 18), blur_start + blur_duration)
                blur_end = max(blur_start + 12, blur_end)
                finale_start = max(blur_end + int(0.8 * fps), int(total_frames * 0.86))
                pop_frames = max(int(0.45 * fps), 8)

                left_span = max(blur_start - pop_frames - 4, max(len(left_slots), 1))
                left_step = max(left_span / max(len(left_slots), 1), 1.0)
                left_appear = [int(i * left_step) for i in range(len(left_slots))]

                right_span = max(finale_start - blur_end - pop_frames - 4, max(len(right_slots), 1))
                right_step = max(right_span / max(len(right_slots), 1), 1.0)
                right_appear = [blur_end + int(i * right_step) for i in range(len(right_slots))]

                transition_triggers = sorted(
                    set(left_appear + [blur_start, blur_end, finale_start] + right_appear)
                )

                for f_idx in range(total_frames):
                    frame = base.copy()
                    if left_emblem is not None:
                        e_img, (ex, ey) = left_emblem
                        frame.paste(e_img, (ex, ey), e_img)
                    if right_emblem is not None and f_idx >= blur_end:
                        e_img, (ex, ey) = right_emblem
                        frame.paste(e_img, (ex, ey), e_img)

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
                        nw, nh = max(24, int(c_img.width * scale)), max(24, int(c_img.height * scale))
                        rs = c_img.resize((nw, nh), Image.Resampling.BICUBIC)
                        frame.paste(
                            rs, (tx + (c_img.width - nw) // 2, ty + (c_img.height - nh) // 2 + slide_y), rs
                        )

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
                            nw, nh = max(24, int(c_img.width * scale)), max(24, int(c_img.height * scale))
                            rs = c_img.resize((nw, nh), Image.Resampling.BICUBIC)
                            frame.paste(
                                rs, (tx + (c_img.width - nw) // 2, ty + (c_img.height - nh) // 2 + slide_y), rs
                            )

                    if project.enable_mid_callout and blur_start <= f_idx < blur_end:
                        blurred_bg = (
                            frame.convert("RGB").filter(ImageFilter.GaussianBlur(radius=14)).convert("RGBA")
                        )
                        rel_pos = (f_idx - blur_start) / max(blur_end - blur_start, 1)
                        callout_scale = (
                            _ease_back(min(1.0, rel_pos * 2.5))
                            if rel_pos < 0.4
                            else 1.0 + 0.02 * math.sin(rel_pos * math.pi * 4)
                        )
                        overlay = _render_callout_overlay(
                            width,
                            height,
                            max(0.2, callout_scale),
                            accent_rgb,
                            main_line=project.overlay_text,
                            sub_line=project.callout_subtext,
                        )
                        frame = Image.alpha_composite(blurred_bg, overlay)
                    elif project.enable_finale_banner and f_idx >= finale_start:
                        frame = Image.alpha_composite(frame, finale_overlay)

                    frame = _draw_watermark(
                        frame, project.watermark_text, project.watermark_pos, accent_rgb
                    )
                    cur_rgb = np.asarray(frame.convert("RGB"))
                    if prev_rgb is not None:
                        for sf in transition_triggers:
                            if 0 <= (f_idx - sf) < 6:
                                cur_rgb = _apply_transition_blend(
                                    prev_rgb, cur_rgb, (f_idx - sf + 1) / 6.0, transition_style
                                )
                                break

                    cur_rgb = _post_process_rgb(
                        cur_rgb,
                        (f_idx + 1) / max(total_frames, 1),
                        accent_rgb,
                        vignette_strength=project.vignette_strength,
                        grain_strength=project.grain_strength,
                    )
                    prev_rgb = cur_rgb
                    writer.append_data(cur_rgb)

                    if progress_callback and f_idx % max(fps // 2, 1) == 0:
                        progress_callback(
                            min(0.80, 0.80 * ((f_idx + 1) / total_frames)),
                            f"Rendering 9:16 frames ({int(((f_idx + 1) / total_frames) * 100)}%)...",
                        )
            else:
                backdrop = _build_universal_backdrop(width, height, accent_rgb, mode=mode)
                clips = [SceneClip.from_dict(x) for x in scene_items]
                weights = [max(0.25, c.duration_weight) for c in clips]
                total_w = sum(weights) or float(len(clips))
                span_frames = [max(1.0, total_frames * (w / total_w)) for w in weights]
                starts = []
                acc = 0.0
                for sp in span_frames:
                    starts.append(int(acc))
                    acc += sp

                for f_idx in range(total_frames):
                    s_idx = len(clips) - 1
                    for i_c, st_f in enumerate(starts):
                        end_f = starts[i_c + 1] if i_c + 1 < len(starts) else total_frames
                        if st_f <= f_idx < end_f:
                            s_idx = i_c
                            break
                    s_start = starts[s_idx]
                    s_len = max(
                        (starts[s_idx + 1] - s_start) if s_idx + 1 < len(starts) else (total_frames - s_start),
                        1,
                    )
                    local_el = f_idx - s_start
                    local_frac = local_el / float(s_len)
                    clip_tr = clips[s_idx].transition or transition_style

                    scene_frame = _render_universal_scene_frame(
                        backdrop=backdrop,
                        item=scene_items[s_idx],
                        scene_idx=s_idx,
                        total_scenes=len(clips),
                        topic=project.topic,
                        mode=mode,
                        accent_rgb=accent_rgb,
                        default_filter=visual_filter,
                        show_labels=show_labels,
                        show_ranks=show_ranks,
                        local_frac=local_frac,
                        watermark_text=project.watermark_text,
                        watermark_pos=project.watermark_pos,
                    )
                    cur_rgb = np.asarray(scene_frame.convert("RGB"))

                    if prev_rgb is not None and 0 <= local_el < 6:
                        cur_rgb = _apply_transition_blend(
                            prev_rgb, cur_rgb, (local_el + 1) / 6.0, clip_tr
                        )

                    cur_rgb = _post_process_rgb(
                        cur_rgb,
                        (f_idx + 1) / max(total_frames, 1),
                        accent_rgb,
                        vignette_strength=project.vignette_strength,
                        grain_strength=project.grain_strength,
                    )
                    prev_rgb = cur_rgb
                    writer.append_data(cur_rgb)

                    if progress_callback and f_idx % max(fps // 2, 1) == 0:
                        progress_callback(
                            min(0.80, 0.80 * ((f_idx + 1) / total_frames)),
                            f"Rendering [{mode}] 9:16 frames ({int(((f_idx + 1) / total_frames) * 100)}%)...",
                        )
        finally:
            writer.close()

        actual_dur = float(total_frames / fps)
        audio_path: Path | None = None
        if selected_music_bytes:
            safe_ext = (
                selected_music_ext
                if selected_music_ext.startswith(".")
                else f".{selected_music_ext or 'mp3'}"
            )
            audio_path = tmp_path / f"music_track{safe_ext}"
            audio_path.write_bytes(selected_music_bytes)

        if progress_callback:
            progress_callback(0.90, "Compressing & muxing final 9:16 MP4...")

        encoded_ok = _encode_lightweight_mp4(
            raw_mp4=raw_mp4,
            out_mp4=final_mp4,
            fps=fps,
            audio_file=audio_path,
            duration_sec=actual_dur,
            volume=music_volume,
            fade_sec=music_fade_sec,
            loop_audio=loop_music,
        )

        if encoded_ok:
            out_bytes = final_mp4.read_bytes()
            if audio_path is not None:
                loop_lbl = "looped" if loop_music else "trimmed"
                src_lbl = selected_music_label or f"External/Custom ({audio_path.suffix})"
                audio_status = (
                    f"[{mode}] {src_lbl} ({loop_lbl}, vol {music_volume:.2f}x, fade {music_fade_sec:.1f}s) "
                    f"• {used_count} images"
                )
            else:
                audio_status = f"Silent MP4 [{mode}] ({used_count} selected unique images)"
        else:
            out_bytes = raw_mp4.read_bytes()
            audio_status = f"Direct stream MP4 [{mode}] ({used_count} selected unique images)"

    if progress_callback:
        progress_callback(1.0, "Completed")

    return out_bytes, audio_status


def render_verified_matchup_video(
    plan: dict[str, Any],
    transition_style: str = "Smooth Wipe",
    visual_filter: str = "Vibrant Punch",
    accent_color: str = "Gold",
    show_labels: bool = True,
    show_ranks: bool = True,
    images_per_side: int = 7,
    music_volume: float = 0.85,
    music_fade_sec: float = 1.2,
    loop_music: bool = True,
    duration_sec: int = 24,
    fps: int = 24,
    selected_music_bytes: bytes | None = None,
    selected_music_ext: str = ".mp3",
    selected_music_label: str = "",
    progress_callback: Callable[[float, str], None] | None = None,
) -> tuple[bytes | None, str]:
    patched_plan = dict(plan)
    patched_plan.setdefault("mode", "Versus Split")
    return render_universal_short_video(
        plan=patched_plan,
        transition_style=transition_style,
        visual_filter=visual_filter,
        accent_color=accent_color,
        show_labels=show_labels,
        show_ranks=show_ranks,
        images_per_side=images_per_side,
        music_volume=music_volume,
        music_fade_sec=music_fade_sec,
        loop_music=loop_music,
        duration_sec=duration_sec,
        fps=fps,
        selected_music_bytes=selected_music_bytes,
        selected_music_ext=selected_music_ext,
        selected_music_label=selected_music_label,
        progress_callback=progress_callback,
    )


def build_split_screen_short_mp4(
    previews: list[tuple[str, bytes]],
    side_label: str = "Left",
    duration_sec: int = 20,
    fps: int = 24,
    progress_callback: Callable[[float, str], None] | None = None,
) -> tuple[bytes | None, str]:
    left_side, right_side, sport = parse_matchup_sides(side_label)
    items = [
        SceneClip(
            label=fname,
            side="Left",
            status="Packaged",
            image=img_b,
            sig=_image_signature(img_b),
            selected=True,
        ).to_dict()
        for fname, img_b in previews
        if img_b
    ]
    unique_items = _select_unique_items(items, limit=14)
    plan = {
        "topic": side_label,
        "mode": "Versus Split",
        "left_side": left_side,
        "right_side": right_side,
        "sport": sport,
        "idea": f"9:16 split-screen short for {side_label}",
        "prompt": side_label,
        "items": unique_items,
        "left_items": unique_items[:7],
        "right_items": unique_items[7:14],
    }
    return render_universal_short_video(
        plan=plan,
        transition_style="Smooth Wipe",
        duration_sec=duration_sec,
        fps=fps,
        progress_callback=progress_callback,
    )