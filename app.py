from io import BytesIO
from pathlib import Path
from typing import Any
import zipfile

from PIL import Image
import streamlit as st

import prompt_to_zip as core
import video_short_builder as vbuilder

# ==============================================================================
# 0. GLOBAL PAGE CONFIG (MUST RUN ONCE AT TOP)
# ==============================================================================
st.set_page_config(
    page_title="AI Asset Pack Studio",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "Get help": None,
        "Report a bug": None,
        "About": "AI Asset Pack Studio",
    },
)

# ==============================================================================
# 1. DEMO & PRESET SCRIPTS
# ==============================================================================
FALLBACK_DEMO_PROMPT = """Use web search and Python to source and download authentic, high-resolution real-world photographs for the South America All-Stars football comparison pack. Enforce strict quality and authenticity standards: real photographs only (zero AI-generated visuals, collages, watermarks, or duplicate images). Confirm that every player portrait is sharp, unmistakable, and framed as a clean front-facing close-up or bust/chest-up shot.

Set up a clean working directory, save each asset under its exact required filename, validate file integrity and non-zero size, and bundle all 11 files into `Right_South_America_All_Stars.zip`:

- `rght.png`: Clean, high-clarity official South America / CONMEBOL football emblem or logo on a clear background.
- `rght (1).jpg`: Lionel Messi — authentic front-facing close-up or bust portrait.
- `rght (2).jpg`: Vinícius Júnior — authentic front-facing close-up or bust portrait.
- `rght (3).jpg`: Neymar Jr — authentic front-facing close-up or bust portrait.
- `rght (4).jpg`: Lautaro Martínez — authentic front-facing close-up or bust portrait.
- `rght (5).jpg`: Federico Valverde — authentic front-facing close-up or bust portrait.
- `rght (6).jpg`: Alisson Becker — authentic front-facing close-up or bust portrait.
- `rght (7).jpg`: Julián Álvarez — authentic front-facing close-up or bust portrait.
- `rght (8).jpg`: Rodrygo — authentic front-facing close-up or bust portrait.
- `rght (9).jpg`: Enzo Fernández — authentic front-facing close-up or bust portrait.
- `rght (10).jpg`: Emiliano Martínez — authentic front-facing close-up or bust portrait.

Perform a final check of all 11 filenames (`rght.png` and `rght (1).jpg` through `rght (10).jpg`), verify 100% identity accuracy with zero duplicates, and deliver `Right_South_America_All_Stars.zip` for download."""

QUICK_6_PLAYER_TEMPLATE = """Generate `Left_Europe_Clash.zip` with `lft.png` (Official UEFA European football emblem) and 6 players:
1. Cristiano Ronaldo
2. Kylian Mbappe
3. Erling Haaland
4. Jude Bellingham
5. Kevin De Bruyne
6. Rodri"""

THEME_OPTIONS: list[str] = ["System", "Light", "Dark"]

LIGHT_PALETTE: dict[str, str] = {
    "--bg-page": "linear-gradient(180deg, #f8fafc 0%, #f1f5f9 100%)",
    "--bg-surface": "rgba(255, 255, 255, 0.92)",
    "--bg-field": "rgba(255, 255, 255, 0.96)",
    "--bg-subtle": "rgba(241, 245, 249, 0.92)",
    "--bg-menu": "#ffffff",
    "--bg-hover": "rgba(226, 232, 240, 0.72)",
    "--border-main": "rgba(15, 23, 42, 0.14)",
    "--border-strong": "rgba(15, 23, 42, 0.28)",
    "--ink-primary": "#0f172a",
    "--ink-secondary": "#334155",
    "--ink-muted": "#64748b",
    "--btn-primary-bg": "linear-gradient(135deg, #1e293b 0%, #0f172a 100%)",
    "--btn-primary-hover": "linear-gradient(135deg, #0f172a 0%, #020617 100%)",
    "--btn-primary-ink": "#ffffff",
    "--btn-secondary-bg": "rgba(255, 255, 255, 0.95)",
    "--btn-secondary-ink": "#0f172a",
    "--accent-dot": "#16a34a",
}

DARK_PALETTE: dict[str, str] = {
    "--bg-page": "linear-gradient(180deg, #090d16 0%, #0e1422 100%)",
    "--bg-surface": "rgba(17, 24, 39, 0.88)",
    "--bg-field": "rgba(11, 16, 29, 0.94)",
    "--bg-subtle": "rgba(30, 41, 59, 0.76)",
    "--bg-menu": "#111827",
    "--bg-hover": "rgba(51, 65, 85, 0.75)",
    "--border-main": "rgba(255, 255, 255, 0.14)",
    "--border-strong": "rgba(255, 255, 255, 0.28)",
    "--ink-primary": "#f8fafc",
    "--ink-secondary": "#cbd5e1",
    "--ink-muted": "#94a3b8",
    "--btn-primary-bg": "linear-gradient(135deg, #38bdf8 0%, #2563eb 100%)",
    "--btn-primary-hover": "linear-gradient(135deg, #7dd3fc 0%, #3b82f6 100%)",
    "--btn-primary-ink": "#04101e",
    "--btn-secondary-bg": "rgba(30, 41, 59, 0.86)",
    "--btn-secondary-ink": "#f8fafc",
    "--accent-dot": "#22c55e",
}


# ==============================================================================
# 2. HELPER FUNCTIONS
# ==============================================================================
def get_demo_prompt_from_file() -> tuple[str, str]:
    prompt_file = core.BASE_FOLDER / "prompt.txt"
    if prompt_file.exists():
        try:
            content = prompt_file.read_text(encoding="utf-8").strip()
            if content:
                return content, "Loaded demo script from prompt.txt"
        except Exception:
            pass
    return FALLBACK_DEMO_PROMPT, "Loaded built-in demo script (prompt.txt not found or empty)"


def _load_demo_file_cb():
    content, notice = get_demo_prompt_from_file()
    st.session_state.prompt_input = content
    st.session_state.demo_notice = notice
    st.session_state.focused_asset = None


def _load_6p_template_cb():
    st.session_state.prompt_input = QUICK_6_PLAYER_TEMPLATE
    st.session_state.demo_notice = "Loaded 6-player quick clash preset"
    st.session_state.focused_asset = None


def _clear_workspace_cb():
    st.session_state.prompt_input = ""
    st.session_state.demo_notice = ""
    st.session_state.focused_asset = None


def _inspect_image_meta(img_bytes: bytes) -> str:
    try:
        with Image.open(BytesIO(img_bytes)) as im:
            w, h = im.size
            kb = len(img_bytes) / 1024.0
            return f"{w}×{h}px • {kb:.1f} KB"
    except Exception:
        return f"{len(img_bytes) / 1024.0:.1f} KB"


def _format_bytes_size(size_bytes: int) -> str:
    if size_bytes >= 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.2f} MB"
    return f"{size_bytes / 1024.0:.1f} KB"


def _reformat_existing_result(
    result_data: dict[str, Any],
    new_size_option: str,
    new_fit_mode: str,
) -> dict[str, Any]:
    raw_items: list[tuple[str, bytes, bool]] | None = result_data.get("_raw_sources")
    if not raw_items:
        return result_data

    updated_previews: list[tuple[str, bytes]] = []
    updated_assets: list[dict[str, Any]] = []
    asset_map = {item["filename"]: dict(item) for item in result_data.get("assets", [])}
    zip_buf = BytesIO()

    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for fname, raw_bytes, is_logo in raw_items:
            with Image.open(BytesIO(raw_bytes)) as src_img:
                sized = core.apply_size_option(
                    src_img,
                    size_option=new_size_option,
                    fit_mode=new_fit_mode,
                    is_logo=is_logo,
                )
                out_buf = BytesIO()
                if is_logo or fname.lower().endswith(".png"):
                    rgba = sized.convert("RGBA") if sized.mode not in ("RGB", "RGBA") else sized
                    rgba.save(out_buf, format="PNG", optimize=False)
                else:
                    rgb = sized.convert("RGB")
                    rgb.save(out_buf, format="JPEG", quality=92, optimize=False)
                final_bytes = out_buf.getvalue()

            zf.writestr(fname, final_bytes)
            updated_previews.append((fname, final_bytes))

            if fname in asset_map:
                asset_map[fname]["dimensions"] = f"{sized.width}x{sized.height}"
                updated_assets.append(asset_map[fname])

    cloned = dict(result_data)
    cloned["zip_bytes"] = zip_buf.getvalue()
    cloned["previews"] = updated_previews
    cloned["file_count"] = len(updated_previews)
    if updated_assets:
        cloned["assets"] = updated_assets
    cloned["active_size_option"] = new_size_option
    cloned["active_fit_mode"] = new_fit_mode
    return cloned


def _attach_raw_sources(result_data: dict[str, Any]) -> dict[str, Any]:
    raw_sources: list[tuple[str, bytes, bool]] = []
    for fname, img_bytes in result_data.get("previews", []):
        is_logo = fname.lower().endswith(".png")
        raw_sources.append((fname, img_bytes, is_logo))
    result_data["_raw_sources"] = raw_sources
    result_data["active_size_option"] = st.session_state.size_option_state
    result_data["active_fit_mode"] = st.session_state.fit_mode_state
    return result_data


def _vars_to_css(vars_dict: dict[str, str], selector: str = ":root") -> str:
    lines = [f"  {k}: {v};" for k, v in vars_dict.items()]
    return f"{selector} {{\n" + "\n".join(lines) + "\n}"


def inject_clean_css(theme_mode: str):
    if theme_mode == "Light":
        root_block = _vars_to_css(LIGHT_PALETTE, ":root")
        media_block = ""
    elif theme_mode == "Dark":
        root_block = _vars_to_css(DARK_PALETTE, ":root")
        media_block = ""
    else:
        root_block = _vars_to_css(LIGHT_PALETTE, ":root")
        media_block = (
            "@media (prefers-color-scheme: dark) {\n"
            + _vars_to_css(DARK_PALETTE, ":root")
            + "\n}"
        )

    st.markdown(
        f"""
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

            {root_block}

            {media_block}

            html, body, [class*="css"] {{
                font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", sans-serif;
                -webkit-font-smoothing: antialiased;
                color: var(--ink-primary);
            }}

            #MainMenu,
            footer,
            [data-testid="stToolbar"],
            [data-testid="stStatusWidget"],
            [data-testid="stDecoration"],
            .stDeployButton,
            ._profileContainer_gzau3_53,
            ._viewerBadge_nim44_23 {{
                display: none !important;
                visibility: hidden !important;
            }}

            .stApp {{
                background: var(--bg-page);
                color: var(--ink-primary);
            }}

            .block-container {{
                padding-top: 24px;
                padding-bottom: 64px;
                padding-left: 24px;
                padding-right: 24px;
                max-width: 1180px;
            }}

            .island-wrap {{
                display: flex;
                justify-content: center;
                margin-top: 0;
                margin-bottom: 14px;
            }}

            .dynamic-island {{
                display: inline-flex;
                align-items: center;
                gap: 10px;
                padding: 6px 16px;
                border-radius: 999px;
                background: var(--bg-surface);
                border: 1px solid var(--border-main);
                box-shadow: 0 4px 14px rgba(15, 23, 42, 0.06);
            }}

            .status-dot {{
                width: 8px;
                height: 8px;
                border-radius: 50%;
                background: var(--accent-dot);
                flex-shrink: 0;
            }}

            .island-brand {{
                font-size: 0.80rem;
                font-weight: 700;
                color: var(--ink-primary);
                line-height: 1.2;
            }}

            .island-badge {{
                font-size: 0.72rem;
                font-weight: 600;
                color: var(--ink-secondary);
                background: var(--bg-subtle);
                border: 1px solid var(--border-main);
                padding: 2px 10px;
                border-radius: 999px;
                line-height: 1.3;
            }}

            .hero-wrap {{
                text-align: center;
                margin-top: 0;
                margin-bottom: 18px;
                padding: 0 12px;
            }}

            .hero-title {{
                font-size: 2.25rem !important;
                font-weight: 800 !important;
                letter-spacing: -0.03em;
                line-height: 1.15;
                margin: 0 0 8px 0 !important;
                padding: 0 !important;
                color: var(--ink-primary) !important;
            }}

            .hero-subtitle {{
                font-size: 0.95rem;
                color: var(--ink-secondary);
                max-width: 700px;
                margin: 0 auto;
                padding: 0;
                line-height: 1.55;
            }}

            .stepper-wrap {{
                display: flex;
                justify-content: center;
                align-items: center;
                gap: 10px;
                margin-top: 0;
                margin-bottom: 24px;
                flex-wrap: wrap;
            }}

            .step-pill {{
                display: inline-flex;
                align-items: center;
                gap: 8px;
                padding: 6px 14px;
                border-radius: 999px;
                font-size: 0.76rem;
                font-weight: 600;
                border: 1px solid var(--border-main);
                background: var(--bg-surface);
                color: var(--ink-secondary);
                line-height: 1.2;
            }}

            .step-pill.active {{
                border-color: var(--border-strong);
                background: var(--bg-subtle);
                color: var(--ink-primary);
                font-weight: 700;
            }}

            .step-num {{
                display: inline-flex;
                align-items: center;
                justify-content: center;
                width: 18px;
                height: 18px;
                border-radius: 50%;
                font-size: 0.70rem;
                font-weight: 700;
                background: var(--btn-primary-bg);
                color: var(--btn-primary-ink);
                line-height: 1;
            }}

            .step-arrow {{
                color: var(--ink-muted);
                font-size: 0.85rem;
                line-height: 1;
            }}

            .glass-card {{
                background: var(--bg-surface);
                border: 1px solid var(--border-main);
                border-radius: 22px;
                padding: 24px;
                margin-top: 0;
                margin-bottom: 24px;
                box-shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
            }}

            .glass-eyebrow {{
                font-size: 0.74rem;
                font-weight: 800;
                letter-spacing: 0.08em;
                text-transform: uppercase;
                color: var(--ink-secondary);
                margin-top: 0;
                margin-bottom: 16px;
                padding: 0;
                line-height: 1.3;
            }}

            .stSelectbox label,
            .stTextArea label {{
                font-size: 0.74rem !important;
                font-weight: 700 !important;
                letter-spacing: 0.05em !important;
                text-transform: uppercase !important;
                color: var(--ink-primary) !important;
                margin-bottom: 6px !important;
                padding: 0 !important;
            }}

            div[data-baseweb="select"] > div {{
                background-color: var(--bg-field) !important;
                background: var(--bg-field) !important;
                border: 1px solid var(--border-main) !important;
                border-radius: 12px !important;
                min-height: 42px !important;
                padding-left: 4px !important;
                padding-right: 4px !important;
                color: var(--ink-primary) !important;
            }}

            div[data-baseweb="select"] > div:hover {{
                border-color: var(--border-strong) !important;
            }}

            div[data-baseweb="select"] span,
            div[data-baseweb="select"] div {{
                color: var(--ink-primary) !important;
                font-weight: 500 !important;
                font-size: 0.88rem !important;
            }}

            div[data-baseweb="select"] svg {{
                fill: var(--ink-primary) !important;
            }}

            div[data-baseweb="popover"] > div,
            div[data-baseweb="menu"],
            ul[role="listbox"] {{
                background-color: var(--bg-menu) !important;
                background: var(--bg-menu) !important;
                border: 1px solid var(--border-strong) !important;
                border-radius: 14px !important;
                padding: 6px !important;
                box-shadow: 0 12px 28px rgba(15, 23, 42, 0.14) !important;
            }}

            li[role="option"] {{
                border-radius: 9px !important;
                color: var(--ink-primary) !important;
                font-size: 0.87rem !important;
                margin: 2px 0 !important;
                padding: 8px 12px !important;
            }}

            li[role="option"]:hover,
            li[role="option"][aria-selected="true"] {{
                background: var(--bg-hover) !important;
                color: var(--ink-primary) !important;
                font-weight: 600 !important;
            }}

            .input-shell-bar {{
                display: flex;
                justify-content: space-between;
                align-items: center;
                background: var(--bg-subtle);
                border: 1px solid var(--border-main);
                border-bottom: none;
                border-radius: 14px 14px 0 0;
                padding: 9px 14px;
                margin-top: 0;
                margin-bottom: 0;
            }}

            .input-shell-title {{
                font-size: 0.74rem;
                font-weight: 700;
                letter-spacing: 0.05em;
                text-transform: uppercase;
                color: var(--ink-primary);
            }}

            .input-shell-meta {{
                font-family: 'JetBrains Mono', monospace;
                font-size: 0.73rem;
                font-weight: 600;
                color: var(--ink-secondary);
            }}

            .stTextArea {{
                margin-bottom: 8px !important;
            }}

            .stTextArea textarea {{
                background: var(--bg-field) !important;
                color: var(--ink-primary) !important;
                border: 1px solid var(--border-main) !important;
                border-radius: 0 0 14px 14px !important;
                font-size: 0.91rem !important;
                line-height: 1.6 !important;
                padding: 14px 16px !important;
                margin: 0 !important;
            }}

            .stTextArea textarea:focus {{
                border-color: var(--border-strong) !important;
            }}

            .stTextArea textarea::placeholder {{
                color: var(--ink-muted) !important;
            }}

            .roster-box {{
                background: var(--bg-field);
                border: 1px solid var(--border-main);
                border-radius: 16px;
                padding: 16px;
                min-height: 304px;
                margin: 0;
            }}

            .roster-header {{
                font-size: 0.75rem;
                font-weight: 800;
                letter-spacing: 0.06em;
                text-transform: uppercase;
                color: var(--ink-primary);
                margin-top: 0;
                margin-bottom: 6px;
                padding: 0;
                display: flex;
                justify-content: space-between;
                align-items: center;
            }}

            .roster-submeta {{
                font-size: 0.78rem;
                color: var(--ink-secondary);
                margin-top: 0;
                margin-bottom: 12px;
                padding-bottom: 10px;
                border-bottom: 1px solid var(--border-main);
            }}

            .roster-scroll {{
                max-height: 215px;
                overflow-y: auto;
                padding-right: 4px;
            }}

            .roster-item {{
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 8px;
                padding: 7px 10px;
                margin-top: 0;
                margin-bottom: 6px;
                border-radius: 10px;
                background: var(--bg-subtle);
                border: 1px solid var(--border-main);
                font-size: 0.81rem;
                font-weight: 500;
                color: var(--ink-primary);
                line-height: 1.35;
            }}

            .roster-item:last-child {{
                margin-bottom: 0;
            }}

            .roster-file {{
                font-family: 'JetBrains Mono', monospace;
                font-size: 0.72rem;
                font-weight: 700;
                color: var(--ink-primary);
                white-space: nowrap;
            }}

            .roster-empty {{
                color: var(--ink-muted);
                font-size: 0.84rem;
                line-height: 1.6;
                padding: 48px 12px 12px 12px;
                text-align: center;
            }}

            .action-row-spacer {{
                height: 14px;
            }}

            .stButton > button[kind="primary"],
            .stDownloadButton > button[kind="primary"] {{
                background: var(--btn-primary-bg) !important;
                color: var(--btn-primary-ink) !important;
                border: 1px solid transparent !important;
                border-radius: 12px !important;
                padding: 10px 18px !important;
                min-height: 42px !important;
                font-weight: 700 !important;
                font-size: 0.88rem !important;
            }}

            .stButton > button[kind="primary"]:hover,
            .stDownloadButton > button[kind="primary"]:hover {{
                background: var(--btn-primary-hover) !important;
                color: var(--btn-primary-ink) !important;
            }}

            .stButton > button[kind="secondary"],
            .stDownloadButton > button[kind="secondary"] {{
                background: var(--btn-secondary-bg) !important;
                color: var(--btn-secondary-ink) !important;
                border: 1px solid var(--border-main) !important;
                border-radius: 12px !important;
                padding: 9px 14px !important;
                min-height: 40px !important;
                font-weight: 600 !important;
                font-size: 0.84rem !important;
            }}

            .stButton > button[kind="secondary"]:hover,
            .stDownloadButton > button[kind="secondary"]:hover {{
                background: var(--bg-hover) !important;
                border-color: var(--border-strong) !important;
                color: var(--btn-secondary-ink) !important;
            }}

            .bento-card {{
                background: var(--bg-field);
                border: 1px solid var(--border-main);
                border-radius: 16px;
                padding: 14px 16px;
                margin: 0;
            }}

            .bento-k {{
                font-size: 0.70rem;
                font-weight: 700;
                text-transform: uppercase;
                letter-spacing: 0.06em;
                color: var(--ink-muted);
                margin: 0;
                padding: 0;
                line-height: 1.3;
            }}

            .bento-v {{
                font-size: 1.05rem;
                font-weight: 800;
                color: var(--ink-primary);
                margin-top: 4px;
                margin-bottom: 0;
                padding: 0;
                line-height: 1.35;
                word-break: break-word;
            }}

            .stTabs [data-baseweb="tab-list"] {{
                gap: 6px;
                background: var(--bg-subtle);
                padding: 5px;
                border-radius: 14px;
                border: 1px solid var(--border-main);
                width: fit-content;
                margin-top: 4px;
                margin-bottom: 18px;
            }}

            .stTabs [data-baseweb="tab"] {{
                border-radius: 10px !important;
                padding: 7px 16px !important;
                color: var(--ink-secondary) !important;
                font-weight: 600 !important;
                font-size: 0.85rem !important;
            }}

            .stTabs [aria-selected="true"] {{
                background: var(--bg-field) !important;
                color: var(--ink-primary) !important;
                font-weight: 700 !important;
                border: 1px solid var(--border-main) !important;
            }}

            .asset-meta {{
                font-family: 'JetBrains Mono', monospace;
                font-size: 0.72rem;
                font-weight: 600;
                color: var(--ink-secondary);
                margin-top: 6px;
                margin-bottom: 8px;
                padding: 0;
                line-height: 1.35;
            }}

            [data-testid="stImage"] {{
                margin-bottom: 2px !important;
            }}

            [data-testid="stImage"] img {{
                border-radius: 14px !important;
                border: 1px solid var(--border-main) !important;
            }}

            [data-testid="stImageCaption"] {{
                color: var(--ink-primary) !important;
                font-size: 0.78rem !important;
                font-weight: 600 !important;
                margin-top: 4px !important;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# ==============================================================================
# 3. MAIN ZIP STUDIO PAGE FUNCTION
# ==============================================================================
def render_zip_studio_page():
    if "prompt_input" not in st.session_state:
        st.session_state.prompt_input = ""
    if "last_result" not in st.session_state:
        st.session_state.last_result = None
    if "last_mp4" not in st.session_state:
        st.session_state.last_mp4 = None
    if "demo_notice" not in st.session_state:
        st.session_state.demo_notice = ""
    if "selected_theme" not in st.session_state:
        st.session_state.selected_theme = "System"
    if "focused_asset" not in st.session_state:
        st.session_state.focused_asset = None
    if "gallery_cols" not in st.session_state:
        st.session_state.gallery_cols = 4
    if "status_filter" not in st.session_state:
        st.session_state.status_filter = "All Assets"
    if "size_option_state" not in st.session_state:
        st.session_state.size_option_state = list(core.SIZE_PRESETS.keys())[0]
    if "fit_mode_state" not in st.session_state:
        st.session_state.fit_mode_state = "Smart Cover Crop"
    if "short_duration" not in st.session_state:
        st.session_state.short_duration = 20

    inject_clean_css(st.session_state.selected_theme)

    tls_tag = "Chrome TLS" if core.HAS_CFFI else "Standard TLS"
    cv_tag = "Face AI" if core.HAS_CV2 else "Vision Ready"
    has_prompt = bool(st.session_state.prompt_input.strip())
    has_result = st.session_state.last_result is not None

    st.markdown(
        f"""
        <div class="island-wrap">
            <div class="dynamic-island">
                <span class="status-dot"></span>
                <span class="island-brand">AI Asset Pack Studio</span>
                <span class="island-badge">{st.session_state.selected_theme} • {tls_tag} • {cv_tag}</span>
            </div>
        </div>
        <div class="hero-wrap">
            <h1 class="hero-title">AI Asset Pack Studio</h1>
            <p class="hero-subtitle">Generate ZIP asset packs and 9:16 Split-Screen MP4 Shorts with circular pop-in animations using your downloaded logo and player portraits.</p>
        </div>
        <div class="stepper-wrap">
            <div class="step-pill active"><span class="step-num">1</span> Configure & Prompt</div>
            <span class="step-arrow">→</span>
            <div class="step-pill {'active' if has_prompt else ''}"><span class="step-num">2</span> Verify Roster</div>
            <span class="step-arrow">→</span>
            <div class="step-pill {'active' if has_result else ''}"><span class="step-num">3</span> Export ZIP & 9:16 MP4</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="glass-card">', unsafe_allow_html=True)
    st.markdown('<div class="glass-eyebrow">01 • Studio Controls & Prompt Workspace</div>', unsafe_allow_html=True)

    cfg1, cfg2, cfg3, cfg4 = st.columns([1.35, 1.15, 1.10, 1.10], gap="medium")
    with cfg1:
        st.session_state.size_option_state = st.selectbox(
            "Output Resolution",
            options=list(core.SIZE_PRESETS.keys()),
            index=list(core.SIZE_PRESETS.keys()).index(st.session_state.size_option_state),
        )
    with cfg2:
        st.session_state.fit_mode_state = st.selectbox(
            "Framing Style",
            options=["Smart Cover Crop", "Contain / Pad"],
            index=["Smart Cover Crop", "Contain / Pad"].index(st.session_state.fit_mode_state),
        )
    with cfg3:
        st.session_state.short_duration = st.selectbox(
            "9:16 Short Length",
            options=[12, 20, 30, 40],
            index=[12, 20, 30, 40].index(st.session_state.short_duration),
            format_func=lambda s: f"{s} sec (9:16)",
        )
    with cfg4:
        st.session_state.selected_theme = st.selectbox(
            "Theme",
            options=THEME_OPTIONS,
            index=THEME_OPTIONS.index(st.session_state.selected_theme),
        )

    st.markdown('<div class="action-row-spacer"></div>', unsafe_allow_html=True)

    left_pane, right_pane = st.columns([1.65, 1.0], gap="large")

    with left_pane:
        current_txt = st.session_state.prompt_input
        char_count = len(current_txt)
        line_count = len(current_txt.splitlines()) if current_txt else 0
        st.markdown(
            f"""
            <div class="input-shell-bar">
                <span class="input-shell-title">Prompt Workspace</span>
                <span class="input-shell-meta">{line_count} lines • {char_count} chars</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        prompt_text = st.text_area(
            "Prompt Workspace",
            key="prompt_input",
            height=265,
            label_visibility="collapsed",
            placeholder="Paste your prompt here (starts empty) — or click 'Load Demo File' below...",
        )
        if st.session_state.demo_notice:
            st.caption(f"📄 {st.session_state.demo_notice}")

    with right_pane:
        if prompt_text.strip():
            live_parsed: dict[str, Any] = core.parse_master_prompt(prompt_text)
            prefix = live_parsed["prefix"]
            roster_rows = [
                f'<div class="roster-item"><span>🛡️ {live_parsed["logo_query"][:28]}</span><span class="roster-file">{prefix}.png</span></div>'
            ]
            for idx, p_name in enumerate(live_parsed["players"], start=1):
                roster_rows.append(
                    f'<div class="roster-item"><span>{idx}. {p_name}</span><span class="roster-file">{prefix} ({idx}).jpg</span></div>'
                )
            st.markdown(
                f"""
                <div class="roster-box">
                    <div class="roster-header">
                        <span>Live Roster Blueprint</span>
                        <span class="roster-file">{live_parsed["total_expected"]} Files</span>
                    </div>
                    <div class="roster-submeta">
                        Archive: <strong>{live_parsed["zip_name"]}</strong> • Side: <strong>{live_parsed["side_label"]}</strong>
                    </div>
                    <div class="roster-scroll">
                        {"".join(roster_rows)}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div class="roster-box">
                    <div class="roster-header">
                        <span>Live Roster Blueprint</span>
                        <span class="roster-file">0 Files</span>
                    </div>
                    <div class="roster-empty">
                        Paste a prompt on the left or click <strong>Load Demo File</strong> to preview filenames, side prefix, and player count before generating.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown('<div class="action-row-spacer"></div>', unsafe_allow_html=True)

    b1, b2, b3, b4, _ = st.columns([1.45, 1.45, 1.35, 0.90, 1.3], gap="small")
    with b1:
        generate_clicked = st.button("Generate ZIP", type="primary", use_container_width=True)
    with b2:
        st.button("Load Demo File", type="secondary", on_click=_load_demo_file_cb, use_container_width=True)
    with b3:
        st.button("6-Player Preset", type="secondary", on_click=_load_6p_template_cb, use_container_width=True)
    with b4:
        st.button("Clear", type="secondary", on_click=_clear_workspace_cb, use_container_width=True)

    st.markdown("</div>", unsafe_allow_html=True)

    if generate_clicked:
        if not prompt_text.strip():
            st.error("Prompt workspace is empty. Paste a prompt or click Load Demo File.")
        else:
            st.session_state.focused_asset = None
            st.session_state.last_mp4 = None
            prog_bar = st.progress(0.0, text="Initializing asset pipeline...")

            def _on_progress(pct: float, label: str):
                prog_bar.progress(pct, text=label)

            built = core.build_zip_bytes(
                prompt_text,
                size_option=st.session_state.size_option_state,
                fit_mode=st.session_state.fit_mode_state,
                progress_callback=_on_progress,
            )
            st.session_state.last_result = _attach_raw_sources(built)
            prog_bar.empty()

    result = st.session_state.last_result
    if result is not None:
        if (
            result.get("active_size_option") != st.session_state.size_option_state
            or result.get("active_fit_mode") != st.session_state.fit_mode_state
        ):
            result = _reformat_existing_result(
                result,
                st.session_state.size_option_state,
                st.session_state.fit_mode_state,
            )
            st.session_state.last_result = result

        st.markdown('<div class="glass-card">', unsafe_allow_html=True)
        st.markdown('<div class="glass-eyebrow">02 • Export ZIP, 9:16 Short Video & Verification</div>', unsafe_allow_html=True)

        m1, m2, m3, m4 = st.columns(4, gap="medium")
        with m1:
            st.markdown(
                f'<div class="bento-card"><div class="bento-k">ZIP Archive</div><div class="bento-v">{result["zip_name"]}</div></div>',
                unsafe_allow_html=True,
            )
        with m2:
            st.markdown(
                f'<div class="bento-card"><div class="bento-k">Packaged Files</div><div class="bento-v">{result["file_count"]} / {result["total_expected"]}</div></div>',
                unsafe_allow_html=True,
            )
        with m3:
            st.markdown(
                f'<div class="bento-card"><div class="bento-k">Archive Size</div><div class="bento-v">{_format_bytes_size(len(result["zip_bytes"]))}</div></div>',
                unsafe_allow_html=True,
            )
        with m4:
            st.markdown(
                f'<div class="bento-card"><div class="bento-k">Resolution</div><div class="bento-v">{st.session_state.size_option_state.split(" ")[0]}</div></div>',
                unsafe_allow_html=True,
            )

        st.markdown('<div class="action-row-spacer"></div>', unsafe_allow_html=True)

        dl_col, vid_col, _ = st.columns([1.65, 1.65, 1.7], gap="medium")
        with dl_col:
            st.download_button(
                label=f"Download {result['zip_name']}",
                data=result["zip_bytes"],
                file_name=result["zip_name"],
                mime="application/zip",
                type="primary",
                use_container_width=True,
            )
        with vid_col:
            render_mp4_clicked = st.button("Render 9:16 MP4 Short", type="secondary", use_container_width=True)

        if render_mp4_clicked:
            v_bar = st.progress(0.0, text="Building 9:16 Split-Screen MP4...")

            def _on_v_prog(pct: float, label: str):
                v_bar.progress(pct, text=label)

            parsed_meta = core.parse_master_prompt(prompt_text)
            mp4_bytes, v_status = vbuilder.build_split_screen_short_mp4(
                previews=result.get("previews", []),
                side_label=parsed_meta.get("side_label", "Left"),
                duration_sec=int(st.session_state.short_duration),
                fps=24,
                progress_callback=_on_v_prog,
            )
            v_bar.empty()
            if mp4_bytes:
                st.session_state.last_mp4 = mp4_bytes
                st.success("9:16 Split-Screen MP4 generated with circular pop-in animation.")
            else:
                st.warning(f"Could not render MP4: {v_status}")

        if st.session_state.last_mp4:
            st.markdown('<div class="action-row-spacer"></div>', unsafe_allow_html=True)
            p_col, d_col = st.columns([1.4, 2.6], gap="medium")
            with p_col:
                st.video(st.session_state.last_mp4)
            with d_col:
                st.markdown("**9:16 Split-Screen Short Ready (1080×1920 MP4)**")
                st.caption(f"File size: {_format_bytes_size(len(st.session_state.last_mp4))} • Duration: {st.session_state.short_duration}s")
                st.download_button(
                    label="Download 9:16 Short (.mp4)",
                    data=st.session_state.last_mp4,
                    file_name=f"{result['zip_name'].rsplit('.', 1)[0]}_9x16.mp4",
                    mime="video/mp4",
                    type="primary",
                )

        if result.get("adjustments"):
            st.markdown('<div class="action-row-spacer"></div>', unsafe_allow_html=True)
            st.info("Smart Prompt Adjustments:\n- " + "\n- ".join(result["adjustments"]))

        if result["warnings"]:
            st.markdown('<div class="action-row-spacer"></div>', unsafe_allow_html=True)
            st.warning("Review Suggested:\n- " + "\n- ".join(result["warnings"]))

        st.markdown('<div class="action-row-spacer"></div>', unsafe_allow_html=True)

        tab_gallery, tab_audit, tab_logs = st.tabs(
            ["Asset Gallery", "Verification Table", "Pipeline Logs"]
        )

        with tab_gallery:
            if result["previews"]:
                preview_map = dict(result["previews"])
                if st.session_state.focused_asset and st.session_state.focused_asset in preview_map:
                    f_name = st.session_state.focused_asset
                    f_bytes = preview_map[f_name]
                    st.markdown(f"**Focused Full-View:** `{f_name}` ({_inspect_image_meta(f_bytes)})")
                    fc1, _ = st.columns([1.4, 3.6], gap="medium")
                    with fc1:
                        st.image(f_bytes, caption=f_name, use_container_width=True)
                        st.markdown('<div class="action-row-spacer"></div>', unsafe_allow_html=True)
                        if st.button("Close Full View", type="secondary", use_container_width=True):
                            st.session_state.focused_asset = None
                            st.rerun()
                    st.divider()

                g1, g2, g3, g4 = st.columns([1.35, 1.20, 1.15, 1.25], gap="medium")
                with g1:
                    st.session_state.size_option_state = st.selectbox(
                        "Gallery Resolution",
                        options=list(core.SIZE_PRESETS.keys()),
                        index=list(core.SIZE_PRESETS.keys()).index(st.session_state.size_option_state),
                        key="gallery_res_select",
                    )
                with g2:
                    st.session_state.fit_mode_state = st.selectbox(
                        "Gallery Framing",
                        options=["Smart Cover Crop", "Contain / Pad"],
                        index=["Smart Cover Crop", "Contain / Pad"].index(st.session_state.fit_mode_state),
                        key="gallery_fit_select",
                    )
                with g3:
                    st.session_state.gallery_cols = st.selectbox(
                        "Grid Density",
                        options=[3, 4, 5],
                        index=[3, 4, 5].index(st.session_state.gallery_cols),
                        format_func=lambda n: f"{n} Columns",
                        key="gallery_cols_select",
                    )
                with g4:
                    st.session_state.status_filter = st.selectbox(
                        "Filter View",
                        options=["All Assets", "Emblem Only", "Portraits Only"],
                        index=["All Assets", "Emblem Only", "Portraits Only"].index(st.session_state.status_filter),
                        key="gallery_filter_select",
                    )

                if (
                    result.get("active_size_option") != st.session_state.size_option_state
                    or result.get("active_fit_mode") != st.session_state.fit_mode_state
                ):
                    result = _reformat_existing_result(
                        result,
                        st.session_state.size_option_state,
                        st.session_state.fit_mode_state,
                    )
                    st.session_state.last_result = result
                    st.rerun()

                st.markdown('<div class="action-row-spacer"></div>', unsafe_allow_html=True)

                filtered_previews = result["previews"]
                if st.session_state.status_filter == "Emblem Only":
                    filtered_previews = [p for p in filtered_previews if p[0].lower().endswith(".png")]
                elif st.session_state.status_filter == "Portraits Only":
                    filtered_previews = [p for p in filtered_previews if not p[0].lower().endswith(".png")]

                cols = st.columns(st.session_state.gallery_cols, gap="medium")
                for idx, (fname, img_bytes) in enumerate(filtered_previews):
                    with cols[idx % st.session_state.gallery_cols]:
                        st.image(img_bytes, caption=fname, use_container_width=True)
                        st.markdown(
                            f'<div class="asset-meta">{_inspect_image_meta(img_bytes)}</div>',
                            unsafe_allow_html=True,
                        )
                        act_a, act_b = st.columns(2, gap="small")
                        with act_a:
                            if st.button("Inspect", key=f"insp_{idx}_{fname}", type="secondary", use_container_width=True):
                                st.session_state.focused_asset = fname
                                st.rerun()
                        with act_b:
                            mime_type = "image/png" if fname.lower().endswith(".png") else "image/jpeg"
                            st.download_button(
                                label="Save",
                                data=img_bytes,
                                file_name=fname,
                                mime=mime_type,
                                key=f"dl_{idx}_{fname}",
                                type="secondary",
                                use_container_width=True,
                            )
                        st.markdown('<div class="action-row-spacer"></div>', unsafe_allow_html=True)
            else:
                st.caption("No preview assets available.")

        with tab_audit:
            if result.get("assets"):
                st.dataframe(result["assets"], use_container_width=True, hide_index=True)
            else:
                st.caption("No asset verification records available.")

        with tab_logs:
            for item in result["logs"]:
                st.write(f"• {item}")

        st.markdown("</div>", unsafe_allow_html=True)


# ==============================================================================
# 4. MULTIPAGE NAVIGATION ROUTER
# ==============================================================================
_BASE_DIR = Path(__file__).resolve().parent
_nav_pages = [
    st.Page(render_zip_studio_page, title="Asset Pack ZIP Studio", icon="📦", default=True),
]

_video_page_path = _BASE_DIR / "pages" / "video_generator.py"
if _video_page_path.exists():
    _nav_pages.append(st.Page(str(_video_page_path), title="9:16 Video Studio", icon="🎬"))

_image_page_path = _BASE_DIR / "pages" / "topic_image_studio.py"
if _image_page_path.exists():
    _nav_pages.append(st.Page(str(_image_page_path), title="Topic Image Creator", icon="🎨"))

pg = st.navigation(_nav_pages, position="sidebar")
pg.run()