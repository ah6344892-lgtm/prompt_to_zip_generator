import streamlit as st

import prompt_to_zip as core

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


def get_demo_prompt_from_file() -> tuple[str, str]:
    prompt_file = core.BASE_FOLDER / "prompt.txt"
    if prompt_file.exists():
        try:
            content = prompt_file.read_text(encoding="utf-8").strip()
            if content:
                return content, "Loaded from prompt.txt"
        except Exception:
            pass
    return FALLBACK_DEMO_PROMPT, "Loaded built-in demo script (prompt.txt empty/not found)"


st.set_page_config(
    page_title="Shorts Studio • Glass AI Engine",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="collapsed",
    menu_items={
        "Get help": None,
        "Report a bug": None,
        "About": "Shorts Studio • Glass AI Engine",
    },
)

st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        :root {
            --glass-border: rgba(255, 255, 255, 0.16);
            --glass-rim: rgba(255, 255, 255, 0.32);
            --ink-main: #f8fafc;
            --ink-muted: #94a3b8;
        }

        html, body, [class*="css"] {
            font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", sans-serif;
            -webkit-font-smoothing: antialiased;
        }

        /* Hide default Streamlit UI chrome */
        #MainMenu,
        footer,
        [data-testid="stToolbar"],
        [data-testid="stStatusWidget"],
        [data-testid="stDecoration"],
        [data-testid="collapsedControl"],
        .stDeployButton,
        ._profileContainer_gzau3_53,
        ._viewerBadge_nim44_23 {
            display: none !important;
            visibility: hidden !important;
        }

        header[data-testid="stHeader"] {
            background: transparent !important;
            height: 0px !important;
        }

        /* Deep Translucent Glass Backdrop */
        .stApp {
            background:
                radial-gradient(720px circle at 15% 12%, rgba(56, 189, 248, 0.20), transparent 60%),
                radial-gradient(680px circle at 85% 15%, rgba(129, 140, 248, 0.22), transparent 62%),
                radial-gradient(760px circle at 52% 92%, rgba(45, 212, 191, 0.10), transparent 65%),
                linear-gradient(180deg, #050811 0%, #070b16 100%);
            color: var(--ink-main);
        }

        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 3.5rem;
            max-width: 1120px;
        }

        /* Floating Glass Status Pill */
        .glass-pill-wrap {
            display: flex;
            justify-content: center;
            margin-bottom: 18px;
        }

        .glass-pill {
            display: inline-flex;
            align-items: center;
            gap: 10px;
            padding: 8px 18px;
            border-radius: 999px;
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(255, 255, 255, 0.18);
            box-shadow:
                0 12px 32px rgba(0, 0, 0, 0.45),
                inset 0 1px 0 rgba(255, 255, 255, 0.28);
            backdrop-filter: blur(28px) saturate(160%);
            -webkit-backdrop-filter: blur(28px) saturate(160%);
        }

        .live-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #34d399;
            box-shadow: 0 0 12px #34d399;
        }

        .pill-title {
            font-size: 0.78rem;
            font-weight: 600;
            color: #f1f5f9;
            letter-spacing: 0.02em;
        }

        .pill-chip {
            font-size: 0.70rem;
            font-weight: 600;
            color: #bae6fd;
            background: rgba(56, 189, 248, 0.14);
            border: 1px solid rgba(186, 230, 253, 0.24);
            padding: 2px 9px;
            border-radius: 999px;
        }

        /* Hero Header */
        .hero-section {
            text-align: center;
            padding: 4px 12px 24px 12px;
        }

        .hero-heading {
            font-size: 2.35rem !important;
            font-weight: 800 !important;
            letter-spacing: -0.035em;
            line-height: 1.12;
            margin: 0 0 10px 0 !important;
            background: linear-gradient(180deg, #ffffff 15%, #cbd5e1 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .hero-desc {
            font-size: 1.0rem;
            color: var(--ink-muted);
            max-width: 620px;
            margin: 0 auto;
            line-height: 1.55;
        }

        /* Frosted Glass Cards */
        .glass-card {
            background: linear-gradient(
                145deg,
                rgba(255, 255, 255, 0.075) 0%,
                rgba(255, 255, 255, 0.03) 100%
            );
            border: 1px solid var(--glass-border);
            border-radius: 26px;
            padding: 22px 24px;
            margin-bottom: 20px;
            box-shadow:
                0 24px 64px rgba(0, 0, 0, 0.48),
                inset 0 1px 0 var(--glass-rim);
            backdrop-filter: blur(32px) saturate(165%);
            -webkit-backdrop-filter: blur(32px) saturate(165%);
        }

        .card-label {
            font-size: 0.73rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #7dd3fc;
            margin-bottom: 12px;
        }

        /* Glass Select Inputs */
        div[data-baseweb="select"] > div {
            background: rgba(255, 255, 255, 0.06) !important;
            border: 1px solid rgba(255, 255, 255, 0.16) !important;
            border-radius: 15px !important;
            color: #f8fafc !important;
            backdrop-filter: blur(16px);
        }

        /* Main Prompt Input */
        .stTextArea textarea {
            background: rgba(6, 10, 20, 0.62) !important;
            color: #f8fafc !important;
            border: 1px solid rgba(255, 255, 255, 0.15) !important;
            border-radius: 18px !important;
            font-size: 0.93rem !important;
            line-height: 1.6 !important;
            padding: 16px 18px !important;
            box-shadow: inset 0 2px 10px rgba(0, 0, 0, 0.35);
            transition: border-color 0.2s ease, box-shadow 0.2s ease;
        }

        .stTextArea textarea:focus {
            border-color: rgba(125, 211, 252, 0.75) !important;
            box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.18), inset 0 2px 10px rgba(0, 0, 0, 0.35) !important;
        }

        /* Primary Frosted Accent Pill Button */
        .stButton > button[kind="primary"],
        .stDownloadButton > button[kind="primary"] {
            background: linear-gradient(135deg, rgba(56, 189, 248, 0.88) 0%, rgba(99, 102, 241, 0.92) 100%) !important;
            color: #ffffff !important;
            border: 1px solid rgba(255, 255, 255, 0.34) !important;
            border-radius: 999px !important;
            padding: 0.64rem 1.5rem !important;
            font-weight: 600 !important;
            box-shadow:
                0 12px 28px rgba(56, 189, 248, 0.28),
                inset 0 1px 0 rgba(255, 255, 255, 0.45);
            transition: all 0.2s ease;
        }

        .stButton > button[kind="primary"]:hover,
        .stDownloadButton > button[kind="primary"]:hover {
            transform: translateY(-1px);
            box-shadow:
                0 16px 34px rgba(99, 102, 241, 0.42),
                inset 0 1px 0 rgba(255, 255, 255, 0.55);
        }

        /* Secondary Ghost Glass Buttons */
        .stButton > button[kind="secondary"] {
            background: rgba(255, 255, 255, 0.06) !important;
            color: #e2e8f0 !important;
            border: 1px solid rgba(255, 255, 255, 0.18) !important;
            border-radius: 999px !important;
            padding: 0.64rem 1.35rem !important;
            font-weight: 600 !important;
            backdrop-filter: blur(18px);
            transition: all 0.2s ease;
        }

        .stButton > button[kind="secondary"]:hover {
            background: rgba(255, 255, 255, 0.12) !important;
            border-color: rgba(255, 255, 255, 0.30) !important;
        }

        /* Glass Metric Tiles */
        .glass-metric {
            background: rgba(255, 255, 255, 0.045);
            border: 1px solid rgba(255, 255, 255, 0.13);
            border-radius: 18px;
            padding: 14px 18px;
            box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.14);
        }

        .metric-k {
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--ink-muted);
        }

        .metric-v {
            font-size: 1.12rem;
            font-weight: 700;
            color: #ffffff;
            margin-top: 4px;
        }

        /* Preview Images */
        [data-testid="stImage"] img {
            border-radius: 18px !important;
            border: 1px solid rgba(255, 255, 255, 0.18) !important;
            box-shadow: 0 14px 30px rgba(0, 0, 0, 0.45);
        }

        [data-testid="stExpander"] {
            background: rgba(255, 255, 255, 0.035) !important;
            border: 1px solid rgba(255, 255, 255, 0.12) !important;
            border-radius: 16px !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

if "prompt_input" not in st.session_state:
    st.session_state.prompt_input = ""
if "last_result" not in st.session_state:
    st.session_state.last_result = None
if "demo_notice" not in st.session_state:
    st.session_state.demo_notice = ""


def _load_demo_from_file_callback():
    content, status_msg = get_demo_prompt_from_file()
    st.session_state.prompt_input = content
    st.session_state.demo_notice = status_msg


def _clear_prompt_callback():
    st.session_state.prompt_input = ""
    st.session_state.demo_notice = ""


tls_label = "Chrome TLS" if core.HAS_CFFI else "Standard TLS"
cv_label = "Face AI" if core.HAS_CV2 else "Adaptive Vision"

st.markdown(
    f"""
    <div class="glass-pill-wrap">
        <div class="glass-pill">
            <span class="live-dot"></span>
            <span class="pill-title">Shorts Studio • Glass UI</span>
            <span class="pill-chip">{tls_label} • {cv_label}</span>
        </div>
    </div>
    <div class="hero-section">
        <h1 class="hero-heading">Glass AI Asset Studio</h1>
        <p class="hero-desc">Start with a clean prompt workspace, load the demo prompt from file when needed, select output size, and export your ZIP bundle.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown('<div class="glass-card">', unsafe_allow_html=True)
st.markdown('<div class="card-label">01 • Workspace & Prompt</div>', unsafe_allow_html=True)

c1, c2 = st.columns(2)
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

st.write("")
prompt_text = st.text_area(
    "Prompt Workspace",
    key="prompt_input",
    height=240,
    label_visibility="collapsed",
    placeholder="Paste your main prompt here (starts empty for your live workflow)...",
)

if st.session_state.demo_notice:
    st.caption(f"📄 {st.session_state.demo_notice}")

st.write("")
act1, act2, act3, _ = st.columns([1.45, 1.55, 1.0, 2.0])
with act1:
    generate_clicked = st.button("✦ Generate ZIP", type="primary", use_container_width=True)
with act2:
    st.button("📄 Load Demo File", type="secondary", on_click=_load_demo_from_file_callback, use_container_width=True)
with act3:
    st.button("Clear", type="secondary", on_click=_clear_prompt_callback, use_container_width=True)

st.markdown("</div>", unsafe_allow_html=True)

if generate_clicked:
    if not prompt_text.strip():
        st.error("The prompt workspace is empty. Paste a prompt or click Load Demo File.")
    else:
        with st.spinner("Sourcing assets, applying resolution settings, and packaging ZIP..."):
            st.session_state.last_result = core.build_zip_bytes(
                prompt_text,
                size_option=size_option,
                fit_mode=fit_mode,
            )

result = st.session_state.last_result
if result is not None:
    st.markdown('<div class="glass-card">', unsafe_allow_html=True)
    st.markdown('<div class="card-label">02 • Export Bundle</div>', unsafe_allow_html=True)

    m1, m2, m3 = st.columns(3)
    with m1:
        st.markdown(
            f'<div class="glass-metric"><div class="metric-k">ZIP Archive</div><div class="metric-v">{result["zip_name"]}</div></div>',
            unsafe_allow_html=True,
        )
    with m2:
        st.markdown(
            f'<div class="glass-metric"><div class="metric-k">Files Ready</div><div class="metric-v">{result["file_count"]} / {result["total_expected"]}</div></div>',
            unsafe_allow_html=True,
        )
    with m3:
        st.markdown(
            f'<div class="glass-metric"><div class="metric-k">Frame Size</div><div class="metric-v">{size_option.split(" ")[0]}</div></div>',
            unsafe_allow_html=True,
        )

    st.write("")
    dl_col, _ = st.columns([1.6, 3.4])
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

    with st.expander("Pipeline Logs", expanded=False):
        for item in result["logs"]:
            st.write(f"• {item}")

    st.markdown("</div>", unsafe_allow_html=True)

    if result["previews"]:
        st.markdown('<div class="glass-card">', unsafe_allow_html=True)
        st.markdown('<div class="card-label">03 • Asset Preview Gallery</div>', unsafe_allow_html=True)
        cols = st.columns(4)
        for idx, (fname, img_bytes) in enumerate(result["previews"]):
            with cols[idx % 4]:
                st.image(img_bytes, caption=fname, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)