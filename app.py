import streamlit as st

import prompt_to_zip as core

st.set_page_config(
    page_title="Shorts Studio • AI Asset Engine",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="collapsed",
    menu_items={
        "Get help": None,
        "Report a bug": None,
        "About": "Shorts Studio • AI Asset Engine",
    },
)

st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        :root {
            --bg-base: #05070d;
            --glass-bg: rgba(255, 255, 255, 0.045);
            --glass-bg-strong: rgba(255, 255, 255, 0.075);
            --glass-border: rgba(255, 255, 255, 0.12);
            --glass-highlight: rgba(255, 255, 255, 0.22);
            --text-primary: #f5f5f7;
            --text-secondary: #a1a1aa;
            --accent-blue: #0a84ff;
            --accent-indigo: #5e5ce6;
            --accent-cyan: #64d2ff;
        }

        html, body, [class*="css"] {
            font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Inter", sans-serif;
            -webkit-font-smoothing: antialiased;
        }

        /* Hide all default Streamlit chrome */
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

        /* Apple-inspired Ambient Mesh Background */
        .stApp {
            background:
                radial-gradient(650px circle at 18% 6%, rgba(10, 132, 255, 0.18), transparent 60%),
                radial-gradient(580px circle at 84% 12%, rgba(94, 92, 230, 0.20), transparent 60%),
                radial-gradient(700px circle at 50% 95%, rgba(100, 210, 255, 0.08), transparent 65%),
                var(--bg-base);
            color: var(--text-primary);
        }

        .block-container {
            padding-top: 1.4rem;
            padding-bottom: 3.5rem;
            max-width: 1120px;
        }

        /* Dynamic Island Top Pill */
        .island-wrap {
            display: flex;
            justify-content: center;
            margin-bottom: 18px;
        }

        .dynamic-island {
            display: inline-flex;
            align-items: center;
            gap: 10px;
            background: rgba(14, 16, 24, 0.88);
            border: 1px solid rgba(255, 255, 255, 0.14);
            border-radius: 999px;
            padding: 8px 18px;
            box-shadow:
                0 12px 32px rgba(0, 0, 0, 0.65),
                inset 0 1px 0 rgba(255, 255, 255, 0.16);
            backdrop-filter: blur(24px);
            -webkit-backdrop-filter: blur(24px);
        }

        .island-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #30d158;
            box-shadow: 0 0 10px #30d158;
        }

        .island-text {
            font-size: 0.78rem;
            font-weight: 600;
            letter-spacing: 0.03em;
            color: #e5e5ea;
        }

        .island-tag {
            font-size: 0.70rem;
            font-weight: 600;
            color: var(--accent-cyan);
            background: rgba(100, 210, 255, 0.12);
            padding: 2px 8px;
            border-radius: 999px;
        }

        /* Hero Section */
        .hero-box {
            text-align: center;
            padding: 8px 12px 22px 12px;
        }

        .hero-title {
            font-size: 2.35rem !important;
            font-weight: 800 !important;
            letter-spacing: -0.035em;
            line-height: 1.12;
            margin: 0 0 10px 0 !important;
            background: linear-gradient(180deg, #ffffff 0%, #cbd5e1 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .hero-sub {
            font-size: 1.02rem;
            color: var(--text-secondary);
            max-width: 640px;
            margin: 0 auto;
            line-height: 1.55;
            font-weight: 400;
        }

        /* Liquid Glass Squircle Cards */
        .glass-panel {
            background: var(--glass-bg);
            border: 1px solid var(--glass-border);
            border-radius: 26px;
            padding: 22px 24px;
            margin-bottom: 20px;
            box-shadow:
                0 24px 60px rgba(0, 0, 0, 0.5),
                inset 0 1px 0 rgba(255, 255, 255, 0.12);
            backdrop-filter: blur(28px);
            -webkit-backdrop-filter: blur(28px);
        }

        .section-eyebrow {
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: var(--accent-cyan);
            margin-bottom: 12px;
        }

        /* Selectbox & Inputs iOS Glass Polish */
        div[data-baseweb="select"] > div {
            background-color: rgba(255, 255, 255, 0.06) !important;
            border: 1px solid rgba(255, 255, 255, 0.14) !important;
            border-radius: 14px !important;
            color: var(--text-primary) !important;
        }

        .stTextArea textarea {
            background: rgba(8, 11, 19, 0.85) !important;
            color: #f8fafc !important;
            border: 1px solid rgba(255, 255, 255, 0.13) !important;
            border-radius: 18px !important;
            font-size: 0.94rem !important;
            line-height: 1.6 !important;
            padding: 16px 18px !important;
            transition: all 0.2s ease;
        }

        .stTextArea textarea:focus {
            border-color: var(--accent-blue) !important;
            box-shadow: 0 0 0 3px rgba(10, 132, 255, 0.22) !important;
        }

        /* iOS Pill Action Buttons */
        .stButton > button[kind="primary"],
        .stDownloadButton > button[kind="primary"] {
            background: linear-gradient(135deg, #0a84ff 0%, #5e5ce6 100%) !important;
            color: #ffffff !important;
            border: 1px solid rgba(255, 255, 255, 0.22) !important;
            border-radius: 999px !important;
            padding: 0.68rem 1.75rem !important;
            font-size: 0.95rem !important;
            font-weight: 600 !important;
            letter-spacing: -0.01em;
            box-shadow:
                0 12px 28px rgba(10, 132, 255, 0.38),
                inset 0 1px 0 rgba(255, 255, 255, 0.35);
            transition: all 0.18s cubic-bezier(0.22, 1, 0.36, 1);
        }

        .stButton > button[kind="primary"]:hover,
        .stDownloadButton > button[kind="primary"]:hover {
            transform: translateY(-2px) scale(1.01);
            box-shadow:
                0 16px 36px rgba(94, 92, 230, 0.48),
                inset 0 1px 0 rgba(255, 255, 255, 0.45);
        }

        /* Bento Stat Tiles */
        .bento-tile {
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.11);
            border-radius: 18px;
            padding: 14px 18px;
            box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
        }

        .bento-label {
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--text-secondary);
        }

        .bento-value {
            font-size: 1.15rem;
            font-weight: 700;
            color: #ffffff;
            margin-top: 4px;
            letter-spacing: -0.01em;
        }

        /* Preview Image Squircles */
        [data-testid="stImage"] img {
            border-radius: 18px !important;
            border: 1px solid rgba(255, 255, 255, 0.15) !important;
            box-shadow: 0 12px 28px rgba(0, 0, 0, 0.45);
            transition: transform 0.2s ease;
        }

        [data-testid="stImage"] img:hover {
            transform: scale(1.02);
        }

        /* Expander Glass */
        [data-testid="stExpander"] {
            background: rgba(255, 255, 255, 0.03) !important;
            border: 1px solid rgba(255, 255, 255, 0.1) !important;
            border-radius: 16px !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# Top Dynamic Island Status Bar
tls_badge = "Chrome TLS" if core.HAS_CFFI else "Secure TLS"
cv_badge = "Face AI Active" if core.HAS_CV2 else "Adaptive Vision"

st.markdown(
    f"""
    <div class="island-wrap">
        <div class="dynamic-island">
            <span class="island-dot"></span>
            <span class="island-text">Shorts Studio Engine</span>
            <span class="island-tag">{tls_badge} • {cv_badge}</span>
        </div>
    </div>
    <div class="hero-box">
        <h1 class="hero-title">AI Asset Pack Generator</h1>
        <p class="hero-sub">Drop any structured or natural prompt, choose your frame dimensions, and export a verified ZIP bundle in seconds.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

default_prompt = ""
prompt_file = core.BASE_FOLDER / "prompt.txt"
if prompt_file.exists():
    try:
        default_prompt = prompt_file.read_text(encoding="utf-8")
    except Exception:
        default_prompt = ""

# Main Studio Control Panel
st.markdown('<div class="glass-panel">', unsafe_allow_html=True)
st.markdown('<div class="section-eyebrow">01 • Studio Controls & Prompt</div>', unsafe_allow_html=True)

cfg_col1, cfg_col2 = st.columns(2)
with cfg_col1:
    size_option = st.selectbox(
        "Output Resolution",
        options=list(core.SIZE_PRESETS.keys()),
        index=0,
    )
with cfg_col2:
    fit_mode = st.selectbox(
        "Framing Style",
        options=["Smart Cover Crop", "Contain / Pad"],
        index=0,
        help="Smart Cover Crop fills the frame with face-aware framing; Contain / Pad keeps the entire image intact.",
    )

st.write("")
prompt_text = st.text_area(
    "Prompt Input",
    value=default_prompt,
    height=240,
    label_visibility="collapsed",
    placeholder="Paste your football pack prompt here (supports 6, 10, or any custom asset count)...",
)

if "last_result" not in st.session_state:
    st.session_state.last_result = None

st.write("")
btn_col, _ = st.columns([1.4, 3.6])
with btn_col:
    generate_clicked = st.button("✦ Generate ZIP Pack", type="primary", use_container_width=True)

st.markdown("</div>", unsafe_allow_html=True)

if generate_clicked:
    if not prompt_text.strip():
        st.error("Please enter a prompt to generate your ZIP archive.")
    else:
        with st.spinner("Sourcing verified portraits & emblem, formatting frames, and packaging ZIP..."):
            st.session_state.last_result = core.build_zip_bytes(
                prompt_text,
                size_option=size_option,
                fit_mode=fit_mode,
            )

result = st.session_state.last_result
if result is not None:
    st.markdown('<div class="glass-panel">', unsafe_allow_html=True)
    st.markdown('<div class="section-eyebrow">02 • Ready For Export</div>', unsafe_allow_html=True)

    b1, b2, b3 = st.columns(3)
    with b1:
        st.markdown(
            f'<div class="bento-tile"><div class="bento-label">Archive File</div><div class="bento-value">{result["zip_name"]}</div></div>',
            unsafe_allow_html=True,
        )
    with b2:
        st.markdown(
            f'<div class="bento-tile"><div class="bento-label">Assets Packaged</div><div class="bento-value">{result["file_count"]} / {result["total_expected"]} Files</div></div>',
            unsafe_allow_html=True,
        )
    with b3:
        st.markdown(
            f'<div class="bento-tile"><div class="bento-label">Target Size</div><div class="bento-value">{size_option.split(" ")[0]}</div></div>',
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
        st.markdown('<div class="glass-panel">', unsafe_allow_html=True)
        st.markdown('<div class="section-eyebrow">03 • Visual Asset Gallery</div>', unsafe_allow_html=True)
        cols = st.columns(4)
        for idx, (fname, img_bytes) in enumerate(result["previews"]):
            with cols[idx % 4]:
                st.image(img_bytes, caption=fname, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)