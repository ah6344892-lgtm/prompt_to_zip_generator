from io import BytesIO
from typing import Any

import streamlit as st
from PIL import Image

import prompt_to_zip as core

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

THEMES: dict[str, dict[str, str]] = {
    "Obsidian Glass": {
        "bg_a": "rgba(56, 189, 248, 0.22)",
        "bg_b": "rgba(99, 102, 241, 0.24)",
        "bg_c": "rgba(45, 212, 191, 0.12)",
        "base_top": "#03060f",
        "base_bot": "#070c1a",
        "accent_1": "#38bdf8",
        "accent_2": "#6366f1",
        "chip_bg": "rgba(56, 189, 248, 0.14)",
        "chip_text": "#bae6fd",
    },
    "Cyber Aurora": {
        "bg_a": "rgba(16, 185, 129, 0.22)",
        "bg_b": "rgba(168, 85, 247, 0.24)",
        "bg_c": "rgba(59, 130, 246, 0.14)",
        "base_top": "#030908",
        "base_bot": "#060916",
        "accent_1": "#34d399",
        "accent_2": "#a855f7",
        "chip_bg": "rgba(52, 211, 153, 0.14)",
        "chip_text": "#a7f3d0",
    },
    "Royal Midnight": {
        "bg_a": "rgba(244, 63, 94, 0.20)",
        "bg_b": "rgba(99, 102, 241, 0.24)",
        "bg_c": "rgba(251, 191, 36, 0.10)",
        "base_top": "#080510",
        "base_bot": "#0c0819",
        "accent_1": "#fb7185",
        "accent_2": "#6366f1",
        "chip_bg": "rgba(251, 113, 133, 0.14)",
        "chip_text": "#fecdd3",
    },
    "Titanium Frost": {
        "bg_a": "rgba(148, 163, 184, 0.20)",
        "bg_b": "rgba(56, 189, 248, 0.18)",
        "bg_c": "rgba(226, 232, 240, 0.08)",
        "base_top": "#06080d",
        "base_bot": "#0b0f17",
        "accent_1": "#e2e8f0",
        "accent_2": "#38bdf8",
        "chip_bg": "rgba(226, 232, 240, 0.12)",
        "chip_text": "#f1f5f9",
    },
}


# ==============================================================================
# 2. PAGE CONFIG & SESSION STATE
# ==============================================================================
st.set_page_config(
    page_title="Glass Studio Pro • AI Asset Engine",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="collapsed",
    menu_items={
        "Get help": None,
        "Report a bug": None,
        "About": "Glass Studio Pro • AI Asset Engine",
    },
)

if "prompt_input" not in st.session_state:
    st.session_state.prompt_input = ""
if "last_result" not in st.session_state:
    st.session_state.last_result = None
if "demo_notice" not in st.session_state:
    st.session_state.demo_notice = ""
if "selected_theme" not in st.session_state:
    st.session_state.selected_theme = "Obsidian Glass"
if "blur_px" not in st.session_state:
    st.session_state.blur_px = 32
if "focused_asset" not in st.session_state:
    st.session_state.focused_asset = None
if "gallery_cols" not in st.session_state:
    st.session_state.gallery_cols = 4
if "status_filter" not in st.session_state:
    st.session_state.status_filter = "All Assets"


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


# ==============================================================================
# 3. MODERN GLASS INPUTS, SELECTS & STUDIO STYLESHEET
# ==============================================================================
def inject_glass_css(theme_name: str, blur_px: int):
    t = THEMES.get(theme_name, THEMES["Obsidian Glass"])
    st.markdown(
        f"""
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

            :root {{
                --glass-blur: {blur_px}px;
                --glass-border: rgba(255, 255, 255, 0.15);
                --glass-rim: rgba(255, 255, 255, 0.34);
                --ink-main: #f8fafc;
                --ink-muted: #94a3b8;
                --accent-1: {t["accent_1"]};
                --accent-2: {t["accent_2"]};
            }}

            html, body, [class*="css"] {{
                font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", sans-serif;
                -webkit-font-smoothing: antialiased;
            }}

            #MainMenu,
            footer,
            [data-testid="stToolbar"],
            [data-testid="stStatusWidget"],
            [data-testid="stDecoration"],
            [data-testid="collapsedControl"],
            .stDeployButton,
            ._profileContainer_gzau3_53,
            ._viewerBadge_nim44_23 {{
                display: none !important;
                visibility: hidden !important;
            }}

            header[data-testid="stHeader"] {{
                background: transparent !important;
                height: 0px !important;
            }}

            .stApp {{
                background:
                    radial-gradient(820px circle at 12% 8%, {t["bg_a"]}, transparent 60%),
                    radial-gradient(780px circle at 88% 12%, {t["bg_b"]}, transparent 62%),
                    radial-gradient(860px circle at 50% 96%, {t["bg_c"]}, transparent 65%),
                    linear-gradient(180deg, {t["base_top"]} 0%, {t["base_bot"]} 100%);
                color: var(--ink-main);
            }}

            .block-container {{
                padding-top: 1.3rem;
                padding-bottom: 4.5rem;
                max-width: 1200px;
            }}

            /* Field & Select Labels */
            .stSelectbox label,
            .stSlider label,
            .stTextArea label {{
                font-size: 0.72rem !important;
                font-weight: 700 !important;
                letter-spacing: 0.07em !important;
                text-transform: uppercase !important;
                color: #cbd5e1 !important;
                margin-bottom: 6px !important;
            }}

            /* Modern Glass Select Box Control */
            div[data-baseweb="select"] > div {{
                background: linear-gradient(
                    135deg,
                    rgba(255, 255, 255, 0.085) 0%,
                    rgba(255, 255, 255, 0.04) 100%
                ) !important;
                border: 1px solid rgba(255, 255, 255, 0.18) !important;
                border-radius: 16px !important;
                min-height: 46px !important;
                color: #f8fafc !important;
                box-shadow:
                    0 8px 24px rgba(0, 0, 0, 0.28),
                    inset 0 1px 0 rgba(255, 255, 255, 0.24) !important;
                backdrop-filter: blur(20px) saturate(165%) !important;
                transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.15s ease !important;
            }}

            div[data-baseweb="select"] > div:hover {{
                border-color: rgba(255, 255, 255, 0.34) !important;
                box-shadow:
                    0 10px 28px rgba(0, 0, 0, 0.36),
                    inset 0 1px 0 rgba(255, 255, 255, 0.36) !important;
            }}

            div[data-baseweb="select"] span {{
                color: #f8fafc !important;
                font-weight: 500 !important;
                font-size: 0.90rem !important;
            }}

            div[data-baseweb="select"] svg {{
                fill: #cbd5e1 !important;
                transition: transform 0.2s ease;
            }}

            /* Modern Glass Dropdown Menu Popover */
            div[data-baseweb="popover"] > div,
            div[data-baseweb="menu"],
            ul[role="listbox"] {{
                background: rgba(11, 16, 30, 0.94) !important;
                border: 1px solid rgba(255, 255, 255, 0.18) !important;
                border-radius: 18px !important;
                box-shadow:
                    0 22px 50px rgba(0, 0, 0, 0.65),
                    inset 0 1px 0 rgba(255, 255, 255, 0.22) !important;
                backdrop-filter: blur(28px) saturate(180%) !important;
                padding: 6px !important;
            }}

            li[role="option"] {{
                border-radius: 12px !important;
                color: #e2e8f0 !important;
                font-size: 0.88rem !important;
                margin: 2px 0 !important;
                padding: 9px 12px !important;
                transition: background 0.15s ease, color 0.15s ease !important;
            }}

            li[role="option"]:hover,
            li[role="option"][aria-selected="true"] {{
                background: linear-gradient(135deg, {t["accent_1"]}33, {t["accent_2"]}33) !important;
                color: #ffffff !important;
                font-weight: 600 !important;
            }}

            /* Modern Glass Select Slider */
            div[data-testid="stSlider"] div[data-baseweb="slider"] > div:first-child {{
                background: rgba(255, 255, 255, 0.14) !important;
                height: 6px !important;
                border-radius: 999px !important;
            }}

            div[data-testid="stSlider"] div[role="slider"] {{
                background: linear-gradient(135deg, {t["accent_1"]}, {t["accent_2"]}) !important;
                border: 2px solid #ffffff !important;
                width: 18px !important;
                height: 18px !important;
                box-shadow: 0 4px 14px rgba(0, 0, 0, 0.45) !important;
            }}

            div[data-testid="stSlider"] [data-testid="stTickBarMin"],
            div[data-testid="stSlider"] [data-testid="stTickBarMax"],
            div[data-testid="stSlider"] div[data-testid="stThumbValue"] {{
                color: #cbd5e1 !important;
                font-family: 'JetBrains Mono', monospace !important;
                font-size: 0.74rem !important;
            }}

            /* Modern Glass Prompt Input Box */
            .input-shell-bar {{
                display: flex;
                justify-content: space-between;
                align-items: center;
                background: rgba(255, 255, 255, 0.055);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-bottom: none;
                border-radius: 20px 20px 0 0;
                padding: 9px 16px;
                font-size: 0.74rem;
                color: #94a3b8;
                backdrop-filter: blur(18px);
            }}

            .input-shell-title {{
                font-weight: 700;
                letter-spacing: 0.06em;
                text-transform: uppercase;
                color: #e2e8f0;
            }}

            .input-shell-meta {{
                font-family: 'JetBrains Mono', monospace;
                font-size: 0.72rem;
                color: {t["accent_1"]};
            }}

            .stTextArea textarea {{
                background: rgba(5, 8, 17, 0.74) !important;
                color: #f8fafc !important;
                border: 1px solid rgba(255, 255, 255, 0.15) !important;
                border-radius: 0 0 20px 20px !important;
                font-size: 0.92rem !important;
                line-height: 1.64 !important;
                padding: 16px 18px !important;
                box-shadow: inset 0 2px 14px rgba(0, 0, 0, 0.45) !important;
                transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
            }}

            .stTextArea textarea:focus {{
                border-color: {t["accent_1"]} !important;
                box-shadow:
                    0 0 0 3px rgba(56, 189, 248, 0.20),
                    inset 0 2px 14px rgba(0, 0, 0, 0.45) !important;
            }}

            .stTextArea textarea::placeholder {{
                color: #64748b !important;
            }}

            /* Floating Dynamic Island */
            .island-wrap {{
                display: flex;
                justify-content: center;
                margin-bottom: 16px;
            }}

            .dynamic-island {{
                display: inline-flex;
                align-items: center;
                gap: 11px;
                padding: 8px 20px;
                border-radius: 999px;
                background: rgba(255, 255, 255, 0.065);
                border: 1px solid rgba(255, 255, 255, 0.20);
                box-shadow:
                    0 14px 36px rgba(0, 0, 0, 0.52),
                    inset 0 1px 0 rgba(255, 255, 255, 0.34);
                backdrop-filter: blur(var(--glass-blur)) saturate(180%);
                -webkit-backdrop-filter: blur(var(--glass-blur)) saturate(180%);
            }}

            .pulse-dot {{
                width: 8px;
                height: 8px;
                border-radius: 50%;
                background: #34d399;
                box-shadow: 0 0 12px #34d399;
            }}

            .island-brand {{
                font-size: 0.80rem;
                font-weight: 700;
                color: #f8fafc;
            }}

            .island-badge {{
                font-size: 0.70rem;
                font-weight: 600;
                color: {t["chip_text"]};
                background: {t["chip_bg"]};
                border: 1px solid rgba(255, 255, 255, 0.16);
                padding: 2px 10px;
                border-radius: 999px;
            }}

            .hero-wrap {{
                text-align: center;
                padding: 0 12px 18px 12px;
            }}

            .hero-title {{
                font-size: 2.55rem !important;
                font-weight: 800 !important;
                letter-spacing: -0.04em;
                line-height: 1.08;
                margin: 0 0 8px 0 !important;
                background: linear-gradient(180deg, #ffffff 10%, #cbd5e1 100%);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
            }}

            .hero-subtitle {{
                font-size: 0.98rem;
                color: var(--ink-muted);
                max-width: 650px;
                margin: 0 auto;
                line-height: 1.55;
            }}

            .stepper-wrap {{
                display: flex;
                justify-content: center;
                align-items: center;
                gap: 10px;
                margin-bottom: 22px;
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
                border: 1px solid rgba(255, 255, 255, 0.12);
                background: rgba(255, 255, 255, 0.04);
                color: var(--ink-muted);
                backdrop-filter: blur(16px);
            }}

            .step-pill.active {{
                border-color: rgba(255, 255, 255, 0.30);
                background: rgba(255, 255, 255, 0.10);
                color: #ffffff;
                box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.28);
            }}

            .step-num {{
                display: inline-flex;
                align-items: center;
                justify-content: center;
                width: 18px;
                height: 18px;
                border-radius: 50%;
                font-size: 0.68rem;
                font-weight: 700;
                background: rgba(255, 255, 255, 0.14);
                color: #ffffff;
            }}

            .step-arrow {{
                color: rgba(148, 163, 184, 0.45);
                font-size: 0.85rem;
            }}

            .glass-card {{
                background: linear-gradient(
                    150deg,
                    rgba(255, 255, 255, 0.082) 0%,
                    rgba(255, 255, 255, 0.025) 100%
                );
                border: 1px solid var(--glass-border);
                border-radius: 28px;
                padding: 22px 26px;
                margin-bottom: 20px;
                box-shadow:
                    0 26px 68px rgba(0, 0, 0, 0.54),
                    inset 0 1px 0 var(--glass-rim);
                backdrop-filter: blur(var(--glass-blur)) saturate(175%);
                -webkit-backdrop-filter: blur(var(--glass-blur)) saturate(175%);
            }}

            .glass-eyebrow {{
                font-size: 0.72rem;
                font-weight: 700;
                letter-spacing: 0.09em;
                text-transform: uppercase;
                color: var(--accent-1);
                margin-bottom: 12px;
            }}

            .roster-box {{
                background: rgba(6, 10, 20, 0.58);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 20px;
                padding: 16px 18px;
                min-height: 302px;
                box-shadow: inset 0 2px 12px rgba(0, 0, 0, 0.35);
            }}

            .roster-header {{
                font-size: 0.75rem;
                font-weight: 700;
                letter-spacing: 0.07em;
                text-transform: uppercase;
                color: #cbd5e1;
                margin-bottom: 10px;
                display: flex;
                justify-content: space-between;
                align-items: center;
            }}

            .roster-item {{
                display: flex;
                align-items: center;
                justify-content: space-between;
                padding: 6px 10px;
                margin-bottom: 6px;
                border-radius: 11px;
                background: rgba(255, 255, 255, 0.045);
                border: 1px solid rgba(255, 255, 255, 0.08);
                font-size: 0.81rem;
                color: #f1f5f9;
            }}

            .roster-file {{
                font-family: 'JetBrains Mono', monospace;
                font-size: 0.72rem;
                color: var(--accent-1);
            }}

            .roster-empty {{
                color: var(--ink-muted);
                font-size: 0.84rem;
                line-height: 1.55;
                padding-top: 38px;
                text-align: center;
            }}

            .stButton > button[kind="primary"],
            .stDownloadButton > button[kind="primary"] {{
                background: linear-gradient(135deg, {t["accent_1"]} 0%, {t["accent_2"]} 100%) !important;
                color: #ffffff !important;
                border: 1px solid rgba(255, 255, 255, 0.38) !important;
                border-radius: 999px !important;
                padding: 0.66rem 1.55rem !important;
                font-weight: 700 !important;
                box-shadow:
                    0 14px 32px rgba(0, 0, 0, 0.40),
                    inset 0 1px 0 rgba(255, 255, 255, 0.50);
                transition: transform 0.18s cubic-bezier(0.22, 1, 0.36, 1);
            }}

            .stButton > button[kind="primary"]:hover,
            .stDownloadButton > button[kind="primary"]:hover {{
                transform: translateY(-2px);
            }}

            .stButton > button[kind="secondary"],
            .stDownloadButton > button[kind="secondary"] {{
                background: rgba(255, 255, 255, 0.065) !important;
                color: #f1f5f9 !important;
                border: 1px solid rgba(255, 255, 255, 0.18) !important;
                border-radius: 999px !important;
                padding: 0.56rem 1.15rem !important;
                font-weight: 600 !important;
                font-size: 0.84rem !important;
                backdrop-filter: blur(18px);
            }}

            .stButton > button[kind="secondary"]:hover,
            .stDownloadButton > button[kind="secondary"]:hover {{
                background: rgba(255, 255, 255, 0.14) !important;
                border-color: rgba(255, 255, 255, 0.34) !important;
            }}

            .bento-card {{
                background: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 20px;
                padding: 15px 18px;
                box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.16);
            }}

            .bento-k {{
                font-size: 0.70rem;
                font-weight: 700;
                text-transform: uppercase;
                letter-spacing: 0.07em;
                color: var(--ink-muted);
            }}

            .bento-v {{
                font-size: 1.12rem;
                font-weight: 800;
                color: #ffffff;
                margin-top: 4px;
            }}

            .stTabs [data-baseweb="tab-list"] {{
                gap: 8px;
                background: rgba(255, 255, 255, 0.04);
                padding: 6px;
                border-radius: 999px;
                border: 1px solid rgba(255, 255, 255, 0.12);
                width: fit-content;
                margin-bottom: 14px;
            }}

            .stTabs [data-baseweb="tab"] {{
                border-radius: 999px !important;
                padding: 6px 18px !important;
                color: var(--ink-muted) !important;
                font-weight: 600 !important;
                font-size: 0.85rem !important;
            }}

            .stTabs [aria-selected="true"] {{
                background: rgba(255, 255, 255, 0.13) !important;
                color: #ffffff !important;
            }}

            .asset-meta {{
                font-family: 'JetBrains Mono', monospace;
                font-size: 0.73rem;
                color: var(--ink-muted);
                margin-top: 4px;
                margin-bottom: 8px;
            }}

            [data-testid="stImage"] img {{
                border-radius: 18px !important;
                border: 1px solid rgba(255, 255, 255, 0.18) !important;
                box-shadow: 0 14px 30px rgba(0, 0, 0, 0.48);
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


inject_glass_css(st.session_state.selected_theme, st.session_state.blur_px)

# ==============================================================================
# 4. HEADER & STEPPER
# ==============================================================================
tls_tag = "Chrome TLS" if core.HAS_CFFI else "Standard TLS"
cv_tag = "Face AI" if core.HAS_CV2 else "Vision Ready"
has_prompt = bool(st.session_state.prompt_input.strip())
has_result = st.session_state.last_result is not None

st.markdown(
    f"""
    <div class="island-wrap">
        <div class="dynamic-island">
            <span class="pulse-dot"></span>
            <span class="island-brand">Glass Studio Pro</span>
            <span class="island-badge">{st.session_state.selected_theme} • {tls_tag} • {cv_tag}</span>
        </div>
    </div>
    <div class="hero-wrap">
        <h1 class="hero-title">AI Asset Pack Studio</h1>
        <p class="hero-subtitle">Empty prompt workspace by default, file-backed demo loader, duplicate-safe image sourcing, live progress tracking, and one-click ZIP export.</p>
    </div>
    <div class="stepper-wrap">
        <div class="step-pill active"><span class="step-num">1</span> Configure & Prompt</div>
        <span class="step-arrow">→</span>
        <div class="step-pill {'active' if has_prompt else ''}"><span class="step-num">2</span> Verify Roster</div>
        <span class="step-arrow">→</span>
        <div class="step-pill {'active' if has_result else ''}"><span class="step-num">3</span> Export & Inspect</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ==============================================================================
# 5. WORKSPACE, MODERN INPUTS & LIVE ROSTER
# ==============================================================================
st.markdown('<div class="glass-card">', unsafe_allow_html=True)
st.markdown('<div class="glass-eyebrow">01 • Studio Controls & Prompt Workspace</div>', unsafe_allow_html=True)

cfg1, cfg2, cfg3, cfg4 = st.columns([1.3, 1.15, 1.15, 1.0])
with cfg1:
    size_option = st.selectbox("Output Resolution", options=list(core.SIZE_PRESETS.keys()), index=0)
with cfg2:
    fit_mode = st.selectbox("Framing Style", options=["Smart Cover Crop", "Contain / Pad"], index=0)
with cfg3:
    st.session_state.selected_theme = st.selectbox(
        "Glass Theme",
        options=list(THEMES.keys()),
        index=list(THEMES.keys()).index(st.session_state.selected_theme),
    )
with cfg4:
    st.session_state.blur_px = st.select_slider("Glass Frost", options=[16, 24, 32, 40], value=st.session_state.blur_px)

st.write("")
left_pane, right_pane = st.columns([1.65, 1.0], gap="large")

with left_pane:
    current_txt = st.session_state.prompt_input
    char_count = len(current_txt)
    line_count = len(current_txt.splitlines()) if current_txt else 0
    st.markdown(
        f"""
        <div class="input-shell-bar">
            <span class="input-shell-title">✦ Prompt Workspace</span>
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
                    <span style="color:#38bdf8;">{live_parsed["total_expected"]} Files</span>
                </div>
                <div style="font-size:0.76rem; color:#94a3b8; margin-bottom:10px;">
                    Archive: <strong style="color:#f8fafc;">{live_parsed["zip_name"]}</strong> • Side: <strong style="color:#f8fafc;">{live_parsed["side_label"]}</strong>
                </div>
                <div style="max-height:225px; overflow-y:auto; padding-right:4px;">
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
                    <span>0 Files</span>
                </div>
                <div class="roster-empty">
                    Paste a prompt on the left or click <strong>Load Demo File</strong> to preview filenames, side prefix, and player count before generating.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.write("")
b1, b2, b3, b4, _ = st.columns([1.45, 1.45, 1.35, 0.90, 1.3])
with b1:
    generate_clicked = st.button("✦ Generate ZIP", type="primary", use_container_width=True)
with b2:
    st.button("📄 Load Demo File", type="secondary", on_click=_load_demo_file_cb, use_container_width=True)
with b3:
    st.button("⚡ 6-Player Preset", type="secondary", on_click=_load_6p_template_cb, use_container_width=True)
with b4:
    st.button("Clear", type="secondary", on_click=_clear_workspace_cb, use_container_width=True)

st.markdown("</div>", unsafe_allow_html=True)

# ==============================================================================
# 6. LIVE PROGRESS & RESULTS WORKSPACE
# ==============================================================================
if generate_clicked:
    if not prompt_text.strip():
        st.error("Prompt workspace is empty. Paste a prompt or click Load Demo File.")
    else:
        st.session_state.focused_asset = None
        prog_bar = st.progress(0.0, text="Initializing asset pipeline...")

        def _on_progress(pct: float, label: str):
            prog_bar.progress(pct, text=label)

        st.session_state.last_result = core.build_zip_bytes(
            prompt_text,
            size_option=size_option,
            fit_mode=fit_mode,
            progress_callback=_on_progress,
        )
        prog_bar.empty()

result = st.session_state.last_result
if result is not None:
    st.markdown('<div class="glass-card">', unsafe_allow_html=True)
    st.markdown('<div class="glass-eyebrow">02 • Export & Verification Summary</div>', unsafe_allow_html=True)

    m1, m2, m3, m4 = st.columns(4)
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
            f'<div class="bento-card"><div class="bento-k">Resolution</div><div class="bento-v">{size_option.split(" ")[0]}</div></div>',
            unsafe_allow_html=True,
        )

    st.write("")
    dl_col, _ = st.columns([1.7, 3.3])
    with dl_col:
        st.download_button(
            label=f"⬇️ Download {result['zip_name']}",
            data=result["zip_bytes"],
            file_name=result["zip_name"],
            mime="application/zip",
            type="primary",
            use_container_width=True,
        )

    if result.get("adjustments"):
        st.info("Smart Prompt Adjustments:\n- " + "\n- ".join(result["adjustments"]))

    if result["warnings"]:
        st.warning("Review Suggested:\n- " + "\n- ".join(result["warnings"]))

    st.write("")
    tab_gallery, tab_audit, tab_logs = st.tabs(
        ["🖼️ Asset Gallery", "📋 Verification Table", "🧾 Pipeline Logs"]
    )

    with tab_gallery:
        if result["previews"]:
            preview_map = dict(result["previews"])
            if st.session_state.focused_asset and st.session_state.focused_asset in preview_map:
                f_name = st.session_state.focused_asset
                f_bytes = preview_map[f_name]
                st.markdown(f"**Focused Full-View:** `{f_name}` ({_inspect_image_meta(f_bytes)})")
                fc1, _ = st.columns([1.4, 3.6])
                with fc1:
                    st.image(f_bytes, caption=f_name, use_container_width=True)
                    if st.button("Close Full View", type="secondary", use_container_width=True):
                        st.session_state.focused_asset = None
                        st.rerun()
                st.divider()

            c_left, c_right, _ = st.columns([1.2, 1.2, 2.6])
            with c_left:
                st.session_state.gallery_cols = st.selectbox(
                    "Grid Density",
                    options=[3, 4, 5],
                    index=[3, 4, 5].index(st.session_state.gallery_cols),
                    format_func=lambda n: f"{n} Columns",
                )
            with c_right:
                st.session_state.status_filter = st.selectbox(
                    "Filter View",
                    options=["All Assets", "Emblem Only", "Portraits Only"],
                    index=["All Assets", "Emblem Only", "Portraits Only"].index(st.session_state.status_filter),
                )

            filtered_previews = result["previews"]
            if st.session_state.status_filter == "Emblem Only":
                filtered_previews = [p for p in filtered_previews if p[0].lower().endswith(".png")]
            elif st.session_state.status_filter == "Portraits Only":
                filtered_previews = [p for p in filtered_previews if not p[0].lower().endswith(".png")]

            cols = st.columns(st.session_state.gallery_cols)
            for idx, (fname, img_bytes) in enumerate(filtered_previews):
                with cols[idx % st.session_state.gallery_cols]:
                    st.image(img_bytes, caption=fname, use_container_width=True)
                    st.markdown(
                        f'<div class="asset-meta">{_inspect_image_meta(img_bytes)}</div>',
                        unsafe_allow_html=True,
                    )
                    act_a, act_b = st.columns(2)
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