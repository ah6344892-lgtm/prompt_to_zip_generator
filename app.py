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
        "bg_b": "rgba(129, 140, 248, 0.24)",
        "bg_c": "rgba(45, 212, 191, 0.11)",
        "base_top": "#040711",
        "base_bot": "#070c1a",
        "accent_1": "#38bdf8",
        "accent_2": "#6366f1",
        "chip_bg": "rgba(56, 189, 248, 0.14)",
        "chip_text": "#bae6fd",
    },
    "Cyber Aurora": {
        "bg_a": "rgba(16, 185, 129, 0.22)",
        "bg_b": "rgba(168, 85, 247, 0.22)",
        "bg_c": "rgba(59, 130, 246, 0.14)",
        "base_top": "#040a09",
        "base_bot": "#070917",
        "accent_1": "#34d399",
        "accent_2": "#a855f7",
        "chip_bg": "rgba(52, 211, 153, 0.14)",
        "chip_text": "#a7f3d0",
    },
    "Royal Midnight": {
        "bg_a": "rgba(244, 63, 94, 0.18)",
        "bg_b": "rgba(99, 102, 241, 0.24)",
        "bg_c": "rgba(251, 191, 36, 0.09)",
        "base_top": "#080611",
        "base_bot": "#0c0818",
        "accent_1": "#fb7185",
        "accent_2": "#6366f1",
        "chip_bg": "rgba(251, 113, 133, 0.14)",
        "chip_text": "#fecdd3",
    },
}


# ==============================================================================
# 2. PAGE CONFIG & SESSION STATE
# ==============================================================================
st.set_page_config(
    page_title="Glass Studio • AI Asset Engine",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="collapsed",
    menu_items={
        "Get help": None,
        "Report a bug": None,
        "About": "Glass Studio • AI Asset Engine",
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
    st.session_state.demo_notice = "Loaded 6-player quick clash template"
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
            return f"{w}×{h} • {kb:.1f} KB"
    except Exception:
        return f"{len(img_bytes) / 1024.0:.1f} KB"


# ==============================================================================
# 3. DYNAMIC GLASS STYLESHEET
# ==============================================================================
def inject_glass_css(theme_name: str, blur_px: int):
    t = THEMES.get(theme_name, THEMES["Obsidian Glass"])
    st.markdown(
        f"""
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

            :root {{
                --glass-blur: {blur_px}px;
                --glass-border: rgba(255, 255, 255, 0.16);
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

            /* Hide Streamlit Chrome */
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

            /* Layered Ambient Glass Backdrop */
            .stApp {{
                background:
                    radial-gradient(760px circle at 14% 10%, {t["bg_a"]}, transparent 60%),
                    radial-gradient(720px circle at 86% 14%, {t["bg_b"]}, transparent 62%),
                    radial-gradient(820px circle at 50% 95%, {t["bg_c"]}, transparent 65%),
                    linear-gradient(180deg, {t["base_top"]} 0%, {t["base_bot"]} 100%);
                color: var(--ink-main);
            }}

            .block-container {{
                padding-top: 1.35rem;
                padding-bottom: 4rem;
                max-width: 1160px;
            }}

            /* Dynamic Island Pill */
            .island-wrap {{
                display: flex;
                justify-content: center;
                margin-bottom: 18px;
            }}

            .dynamic-island {{
                display: inline-flex;
                align-items: center;
                gap: 10px;
                padding: 8px 20px;
                border-radius: 999px;
                background: rgba(255, 255, 255, 0.065);
                border: 1px solid rgba(255, 255, 255, 0.20);
                box-shadow:
                    0 14px 36px rgba(0, 0, 0, 0.5),
                    inset 0 1px 0 rgba(255, 255, 255, 0.32);
                backdrop-filter: blur(var(--glass-blur)) saturate(175%);
                -webkit-backdrop-filter: blur(var(--glass-blur)) saturate(175%);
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
                letter-spacing: 0.01em;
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

            /* Hero Header */
            .hero-wrap {{
                text-align: center;
                padding: 2px 12px 24px 12px;
            }}

            .hero-title {{
                font-size: 2.5rem !important;
                font-weight: 800 !important;
                letter-spacing: -0.04em;
                line-height: 1.08;
                margin: 0 0 10px 0 !important;
                background: linear-gradient(180deg, #ffffff 10%, #cbd5e1 100%);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
            }}

            .hero-subtitle {{
                font-size: 1.02rem;
                color: var(--ink-muted);
                max-width: 650px;
                margin: 0 auto;
                line-height: 1.55;
            }}

            /* Liquid Glass Cards */
            .glass-card {{
                background: linear-gradient(
                    150deg,
                    rgba(255, 255, 255, 0.08) 0%,
                    rgba(255, 255, 255, 0.025) 100%
                );
                border: 1px solid var(--glass-border);
                border-radius: 28px;
                padding: 22px 26px;
                margin-bottom: 20px;
                box-shadow:
                    0 26px 68px rgba(0, 0, 0, 0.52),
                    inset 0 1px 0 var(--glass-rim);
                backdrop-filter: blur(var(--glass-blur)) saturate(170%);
                -webkit-backdrop-filter: blur(var(--glass-blur)) saturate(170%);
            }}

            .glass-eyebrow {{
                font-size: 0.72rem;
                font-weight: 700;
                letter-spacing: 0.09em;
                text-transform: uppercase;
                color: var(--accent-1);
                margin-bottom: 12px;
            }}

            /* Live Inspector Strip */
            .inspector-bar {{
                display: flex;
                flex-wrap: wrap;
                gap: 10px;
                margin-top: 12px;
                margin-bottom: 4px;
            }}

            .inspector-chip {{
                background: rgba(255, 255, 255, 0.055);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 999px;
                padding: 5px 12px;
                font-size: 0.78rem;
                color: #e2e8f0;
                box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.14);
            }}

            .inspector-chip strong {{
                color: #ffffff;
            }}

            /* Select & Textarea Polish */
            div[data-baseweb="select"] > div {{
                background: rgba(255, 255, 255, 0.065) !important;
                border: 1px solid rgba(255, 255, 255, 0.16) !important;
                border-radius: 16px !important;
                color: #f8fafc !important;
                backdrop-filter: blur(18px);
            }}

            .stTextArea textarea {{
                background: rgba(5, 8, 17, 0.68) !important;
                color: #f8fafc !important;
                border: 1px solid rgba(255, 255, 255, 0.15) !important;
                border-radius: 20px !important;
                font-size: 0.93rem !important;
                line-height: 1.6 !important;
                padding: 16px 18px !important;
                box-shadow: inset 0 2px 12px rgba(0, 0, 0, 0.4);
                transition: border-color 0.2s ease, box-shadow 0.2s ease;
            }}

            .stTextArea textarea:focus {{
                border-color: var(--accent-1) !important;
                box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.20), inset 0 2px 12px rgba(0, 0, 0, 0.4) !important;
            }}

            /* Primary Pill Button */
            .stButton > button[kind="primary"],
            .stDownloadButton > button[kind="primary"] {{
                background: linear-gradient(135deg, {t["accent_1"]} 0%, {t["accent_2"]} 100%) !important;
                color: #ffffff !important;
                border: 1px solid rgba(255, 255, 255, 0.36) !important;
                border-radius: 999px !important;
                padding: 0.66rem 1.55rem !important;
                font-weight: 700 !important;
                letter-spacing: -0.01em;
                box-shadow:
                    0 14px 32px rgba(0, 0, 0, 0.38),
                    inset 0 1px 0 rgba(255, 255, 255, 0.48);
                transition: transform 0.18s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.18s ease;
            }}

            .stButton > button[kind="primary"]:hover,
            .stDownloadButton > button[kind="primary"]:hover {{
                transform: translateY(-2px);
                box-shadow:
                    0 18px 38px rgba(0, 0, 0, 0.48),
                    inset 0 1px 0 rgba(255, 255, 255, 0.62);
            }}

            /* Secondary Pill Buttons */
            .stButton > button[kind="secondary"] {{
                background: rgba(255, 255, 255, 0.065) !important;
                color: #f1f5f9 !important;
                border: 1px solid rgba(255, 255, 255, 0.18) !important;
                border-radius: 999px !important;
                padding: 0.66rem 1.3rem !important;
                font-weight: 600 !important;
                backdrop-filter: blur(18px);
                transition: all 0.18s ease;
            }}

            .stButton > button[kind="secondary"]:hover {{
                background: rgba(255, 255, 255, 0.13) !important;
                border-color: rgba(255, 255, 255, 0.32) !important;
                transform: translateY(-1px);
            }}

            /* Bento Stat Tiles */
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
                font-size: 1.15rem;
                font-weight: 800;
                color: #ffffff;
                margin-top: 4px;
            }}

            /* Asset Gallery Card */
            .asset-meta {{
                font-size: 0.76rem;
                color: var(--ink-muted);
                margin-top: 4px;
                margin-bottom: 6px;
            }}

            [data-testid="stImage"] img {{
                border-radius: 18px !important;
                border: 1px solid rgba(255, 255, 255, 0.18) !important;
                box-shadow: 0 14px 30px rgba(0, 0, 0, 0.48);
                transition: transform 0.2s ease, border-color 0.2s ease;
            }}

            [data-testid="stImage"] img:hover {{
                transform: scale(1.02);
                border-color: rgba(255, 255, 255, 0.36) !important;
            }}

            [data-testid="stExpander"] {{
                background: rgba(255, 255, 255, 0.035) !important;
                border: 1px solid rgba(255, 255, 255, 0.12) !important;
                border-radius: 18px !important;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


inject_glass_css(st.session_state.selected_theme, st.session_state.blur_px)

# ==============================================================================
# 4. TOP DYNAMIC ISLAND & HERO
# ==============================================================================
tls_tag = "Chrome TLS" if core.HAS_CFFI else "Standard TLS"
cv_tag = "Face AI" if core.HAS_CV2 else "Vision Ready"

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
        <h1 class="hero-title">Next-Gen AI Asset Studio</h1>
        <p class="hero-subtitle">Clean empty workspace by default, instant file-backed demo script loader, custom frame sizing, live prompt inspection, and one-click ZIP export.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ==============================================================================
# 5. MAIN STUDIO WORKSPACE CARD
# ==============================================================================
st.markdown('<div class="glass-card">', unsafe_allow_html=True)
st.markdown('<div class="glass-eyebrow">01 • Studio Controls & Prompt Workspace</div>', unsafe_allow_html=True)

c1, c2, c3, c4 = st.columns([1.3, 1.2, 1.1, 1.0])
with c1:
    size_option = st.selectbox(
        "Output Resolution",
        options=list(core.SIZE_PRESETS.keys()),
        index=0,
    )
with c2:
    fit_mode = st.selectbox(
        "Framing Style",
        options=["Smart Cover Crop", "Contain / Pad"],
        index=0,
        help="Smart Cover Crop fills the frame with face-aware framing; Contain / Pad preserves the full image.",
    )
with c3:
    st.session_state.selected_theme = st.selectbox(
        "Glass Theme",
        options=list(THEMES.keys()),
        index=list(THEMES.keys()).index(st.session_state.selected_theme),
    )
with c4:
    st.session_state.blur_px = st.select_slider(
        "Glass Blur",
        options=[16, 24, 32, 40],
        value=st.session_state.blur_px,
    )

st.write("")
prompt_text = st.text_area(
    "Prompt Workspace",
    key="prompt_input",
    height=250,
    label_visibility="collapsed",
    placeholder="Paste your prompt here (workspace starts empty) — or click 'Load Demo File' to load from prompt.txt...",
)

# Live Prompt Inspector (shows what will be built before running)
if prompt_text.strip():
    preview_parsed: dict[str, Any] = core.parse_master_prompt(prompt_text)
    st.markdown(
        f"""
        <div class="inspector-bar">
            <div class="inspector-chip">ZIP: <strong>{preview_parsed["zip_name"]}</strong></div>
            <div class="inspector-chip">Side: <strong>{preview_parsed["side_label"]} ({preview_parsed["prefix"]})</strong></div>
            <div class="inspector-chip">Players Detected: <strong>{len(preview_parsed["players"])}</strong></div>
            <div class="inspector-chip">Expected Files: <strong>{preview_parsed["total_expected"]}</strong></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

if st.session_state.demo_notice:
    st.caption(f"📄 {st.session_state.demo_notice}")

st.write("")
b_col1, b_col2, b_col3, b_col4, _ = st.columns([1.45, 1.45, 1.35, 0.95, 1.4])
with b_col1:
    generate_clicked = st.button("✦ Generate ZIP", type="primary", use_container_width=True)
with b_col2:
    st.button("📄 Load Demo File", type="secondary", on_click=_load_demo_file_cb, use_container_width=True)
with b_col3:
    st.button("⚡ 6-Player Preset", type="secondary", on_click=_load_6p_template_cb, use_container_width=True)
with b_col4:
    st.button("Clear", type="secondary", on_click=_clear_workspace_cb, use_container_width=True)

st.markdown("</div>", unsafe_allow_html=True)

# ==============================================================================
# 6. EXECUTION & EXPORT BUNDLE CARD
# ==============================================================================
if generate_clicked:
    if not prompt_text.strip():
        st.error("Prompt workspace is empty. Paste a prompt or click Load Demo File.")
    else:
        st.session_state.focused_asset = None
        with st.spinner("Sourcing verified assets, applying frame rules, and compiling ZIP..."):
            st.session_state.last_result = core.build_zip_bytes(
                prompt_text,
                size_option=size_option,
                fit_mode=fit_mode,
            )

result = st.session_state.last_result
if result is not None:
    st.markdown('<div class="glass-card">', unsafe_allow_html=True)
    st.markdown('<div class="glass-eyebrow">02 • Export & Summary</div>', unsafe_allow_html=True)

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
            f'<div class="bento-card"><div class="bento-k">Output Size</div><div class="bento-v">{size_option.split(" ")[0]}</div></div>',
            unsafe_allow_html=True,
        )
    with m4:
        st.markdown(
            f'<div class="bento-card"><div class="bento-k">Framing</div><div class="bento-v">{fit_mode.split(" ")[0]}</div></div>',
            unsafe_allow_html=True,
        )

    st.write("")
    dl_col, _ = st.columns([1.65, 3.35])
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

    with st.expander("Pipeline Execution Logs", expanded=False):
        for item in result["logs"]:
            st.write(f"• {item}")

    st.markdown("</div>", unsafe_allow_html=True)

    # ==========================================================================
    # 7. ASSET GALLERY & FULL-VIEW INSPECTOR
    # ==========================================================================
    if result["previews"]:
        st.markdown('<div class="glass-card">', unsafe_allow_html=True)
        st.markdown('<div class="glass-eyebrow">03 • Asset Gallery & Inspector</div>', unsafe_allow_html=True)

        preview_map = dict(result["previews"])
        if st.session_state.focused_asset and st.session_state.focused_asset in preview_map:
            f_name = st.session_state.focused_asset
            f_bytes = preview_map[f_name]
            st.markdown(f"**Focused Preview:** `{f_name}` ({_inspect_image_meta(f_bytes)})")
            fc1, fc2 = st.columns([1.5, 3.5])
            with fc1:
                st.image(f_bytes, caption=f_name, use_container_width=True)
                if st.button("Close Full View", type="secondary", use_container_width=True):
                    st.session_state.focused_asset = None
                    st.rerun()
            st.divider()

        cols = st.columns(4)
        for idx, (fname, img_bytes) in enumerate(result["previews"]):
            with cols[idx % 4]:
                st.image(img_bytes, caption=fname, use_container_width=True)
                st.markdown(
                    f'<div class="asset-meta">{_inspect_image_meta(img_bytes)}</div>',
                    unsafe_allow_html=True,
                )
                if st.button(f"Inspect {fname}", key=f"inspect_{idx}_{fname}", type="secondary", use_container_width=True):
                    st.session_state.focused_asset = fname
                    st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)