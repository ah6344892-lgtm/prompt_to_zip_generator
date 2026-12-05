import streamlit as st

import prompt_to_zip as core

st.set_page_config(
    page_title="HamzixTech • Shorts ZIP Studio",
    page_icon="⚡",
    layout="wide",
    menu_items={
        "Get help": None,
        "Report a bug": None,
        "About": "HamzixTech Shorts ZIP Studio",
    },
)

st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }

        /* Hide default Streamlit chrome & badges */
        #MainMenu,
        footer,
        [data-testid="stToolbar"],
        [data-testid="stStatusWidget"],
        [data-testid="stDecoration"],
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

        /* Main AI Studio Background */
        .stApp {
            background:
                radial-gradient(circle at 12% 10%, rgba(56, 189, 248, 0.12), transparent 36%),
                radial-gradient(circle at 88% 8%, rgba(129, 140, 248, 0.12), transparent 38%),
                #070b14;
            color: #e2e8f0;
        }

        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 3rem;
            max-width: 1180px;
        }

        /* Sidebar Styling */
        [data-testid="stSidebar"] {
            background: #0c1220 !important;
            border-right: 1px solid rgba(148, 163, 184, 0.14);
        }

        /* Hero Header Card */
        .ai-hero {
            background: linear-gradient(135deg, rgba(15, 23, 42, 0.92) 0%, rgba(19, 34, 62, 0.88) 100%);
            border: 1px solid rgba(99, 102, 241, 0.28);
            border-radius: 18px;
            padding: 24px 28px;
            margin-bottom: 20px;
            box-shadow: 0 20px 45px rgba(0, 0, 0, 0.45);
        }

        .ai-badge {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            font-size: 0.75rem;
            font-weight: 600;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            color: #7dd3fc;
            background: rgba(14, 165, 233, 0.12);
            border: 1px solid rgba(125, 211, 252, 0.25);
            padding: 4px 10px;
            border-radius: 999px;
            margin-bottom: 10px;
        }

        .ai-hero h1 {
            color: #f8fafc !important;
            font-size: 1.85rem !important;
            font-weight: 700 !important;
            letter-spacing: -0.02em;
            margin: 0 0 6px 0 !important;
            padding: 0 !important;
        }

        .ai-hero p {
            color: #94a3b8 !important;
            font-size: 0.96rem !important;
            margin: 0 !important;
            line-height: 1.5;
        }

        /* Surface Cards */
        .studio-card {
            background: rgba(15, 23, 42, 0.78);
            border: 1px solid rgba(148, 163, 184, 0.15);
            border-radius: 16px;
            padding: 20px;
            margin-bottom: 18px;
            backdrop-filter: blur(10px);
        }

        .card-title {
            font-size: 0.85rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #93c5fd;
            margin-bottom: 10px;
        }

        /* Textarea Polish */
        .stTextArea textarea {
            background-color: #090e1a !important;
            color: #f1f5f9 !important;
            border: 1px solid rgba(148, 163, 184, 0.22) !important;
            border-radius: 12px !important;
            font-size: 0.92rem !important;
            line-height: 1.55 !important;
            padding: 14px !important;
        }

        .stTextArea textarea:focus {
            border-color: #38bdf8 !important;
            box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.2) !important;
        }

        /* Primary Button */
        .stButton > button[kind="primary"],
        .stDownloadButton > button[kind="primary"] {
            background: linear-gradient(135deg, #2563eb 0%, #4f46e5 100%) !important;
            color: #ffffff !important;
            border: none !important;
            border-radius: 11px !important;
            padding: 0.62rem 1.35rem !important;
            font-weight: 600 !important;
            letter-spacing: 0.01em;
            box-shadow: 0 10px 24px rgba(37, 99, 235, 0.35);
            transition: transform 0.15s ease, box-shadow 0.15s ease;
        }

        .stButton > button[kind="primary"]:hover,
        .stDownloadButton > button[kind="primary"]:hover {
            transform: translateY(-1px);
            box-shadow: 0 14px 28px rgba(79, 70, 229, 0.45);
        }

        /* Metric Pills */
        .stat-pill {
            background: rgba(30, 41, 59, 0.65);
            border: 1px solid rgba(148, 163, 184, 0.14);
            border-radius: 12px;
            padding: 12px 14px;
        }

        .stat-label {
            font-size: 0.75rem;
            color: #94a3b8;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }

        .stat-value {
            font-size: 1.1rem;
            font-weight: 700;
            color: #f8fafc;
            margin-top: 2px;
        }

        /* Preview Cards */
        [data-testid="stImage"] img {
            border-radius: 12px;
            border: 1px solid rgba(148, 163, 184, 0.18);
        }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="ai-hero">
        <div class="ai-badge">⚡ AI Asset Pipeline</div>
        <h1>Shorts ZIP Studio</h1>
        <p>Paste any structured or flexible prompt, select target output dimensions, preview verified assets, and export a ready-to-use ZIP archive.</p>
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

with st.sidebar:
    st.markdown("### 🎛️ Render Configuration")
    size_option = st.selectbox(
        "Output Resolution",
        options=list(core.SIZE_PRESETS.keys()),
        index=0,
    )
    fit_mode = st.selectbox(
        "Framing Mode",
        options=["Smart Cover Crop", "Contain / Pad"],
        index=0,
        help="Smart Cover Crop fills the target frame with face-aware top framing; Contain / Pad preserves full aspect ratio without cropping.",
    )
    st.divider()
    st.markdown("### 🧠 Engine Status")
    st.caption(f"TLS Transport: {'Chrome Impersonation' if core.HAS_CFFI else 'Standard TLS'}")
    st.caption(f"Face Detector: {'OpenCV Haar Cascade' if core.HAS_CV2 else 'Fallback Mode'}")
    st.caption("Prompt Parser: Adaptive Multi-Format")

st.markdown('<div class="studio-card">', unsafe_allow_html=True)
st.markdown('<div class="card-title">Prompt Input</div>', unsafe_allow_html=True)
prompt_text = st.text_area(
    "Master Prompt",
    value=default_prompt,
    height=250,
    label_visibility="collapsed",
    placeholder="Paste your football comparison prompt in any format...",
)

if "last_result" not in st.session_state:
    st.session_state.last_result = None

generate_clicked = st.button("⚡ Generate ZIP Pack", type="primary")
st.markdown("</div>", unsafe_allow_html=True)

if generate_clicked:
    if not prompt_text.strip():
        st.error("Please paste a prompt before generating the ZIP pack.")
    else:
        with st.spinner("Sourcing portraits & emblem, applying dimensions, and building ZIP..."):
            st.session_state.last_result = core.build_zip_bytes(
                prompt_text,
                size_option=size_option,
                fit_mode=fit_mode,
            )

result = st.session_state.last_result
if result is not None:
    st.markdown('<div class="studio-card">', unsafe_allow_html=True)
    st.markdown('<div class="card-title">Export & Summary</div>', unsafe_allow_html=True)

    m1, m2, m3 = st.columns(3)
    with m1:
        st.markdown(
            f'<div class="stat-pill"><div class="stat-label">Archive Name</div><div class="stat-value">{result["zip_name"]}</div></div>',
            unsafe_allow_html=True,
        )
    with m2:
        st.markdown(
            f'<div class="stat-pill"><div class="stat-label">Bundled Assets</div><div class="stat-value">{result["file_count"]} / {result["total_expected"]}</div></div>',
            unsafe_allow_html=True,
        )
    with m3:
        st.markdown(
            f'<div class="stat-pill"><div class="stat-label">Resolution Preset</div><div class="stat-value">{size_option.split(" ")[0]}</div></div>',
            unsafe_allow_html=True,
        )

    st.write("")
    st.download_button(
        label=f"⬇️ Download {result['zip_name']}",
        data=result["zip_bytes"],
        file_name=result["zip_name"],
        mime="application/zip",
        type="primary",
    )

    if result.get("adjustments"):
        st.info("Prompt auto-adjusted:\n- " + "\n- ".join(result["adjustments"]))

    if result["warnings"]:
        st.warning("Manual review suggested:\n- " + "\n- ".join(result["warnings"]))

    with st.expander("Execution Logs", expanded=False):
        for item in result["logs"]:
            st.write(f"• {item}")

    st.markdown("</div>", unsafe_allow_html=True)

    if result["previews"]:
        st.markdown('<div class="studio-card">', unsafe_allow_html=True)
        st.markdown('<div class="card-title">Asset Preview Grid</div>', unsafe_allow_html=True)
        cols = st.columns(4)
        for idx, (fname, img_bytes) in enumerate(result["previews"]):
            with cols[idx % 4]:
                st.image(img_bytes, caption=fname, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)