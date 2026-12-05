import streamlit as st

import prompt_to_zip as core

st.set_page_config(
    page_title="HamzixTech — Shorts ZIP Generator",
    page_icon="⚽",
    layout="wide",
    menu_items={
        "Get help": None,
        "Report a bug": None,
        "About": "HamzixTech Shorts ZIP Generator",
    },
)

st.markdown(
    """
    <style>
        /* Streamlit کا ڈیفالٹ Header, Toolbar, Fork بٹن اور Footer چھپانے کے لیے */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        header[data-testid="stHeader"] {
            background: transparent;
            height: 0px;
        }
        [data-testid="stToolbar"],
        [data-testid="stStatusWidget"],
        [data-testid="stDecoration"],
        .stDeployButton,
        ._profileContainer_gzau3_53,
        ._viewerBadge_nim44_23 {
            display: none !important;
            visibility: hidden !important;
        }

        /* صاف اور منظم پراجیکٹ پیج لُک */
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2rem;
            max-width: 1120px;
        }
        .brand-banner {
            background: linear-gradient(135deg, #0b1f3a 0%, #133b6e 100%);
            color: #ffffff;
            padding: 18px 22px;
            border-radius: 12px;
            margin-bottom: 18px;
            border: 1px solid rgba(255, 255, 255, 0.12);
        }
        .brand-banner h1 {
            color: #ffffff !important;
            font-size: 1.65rem !important;
            margin: 0 0 4px 0 !important;
            padding: 0 !important;
        }
        .brand-banner p {
            color: #d6e4f0 !important;
            margin: 0 !important;
            font-size: 0.95rem !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="brand-banner">
        <h1>⚽ HamzixTech — Shorts ZIP Generator</h1>
        <p>Master Prompt پیسٹ کریں، سائز منتخب کریں، اور تیار شدہ تصاویر کی ZIP ڈاؤن لوڈ کریں۔</p>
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
    st.markdown("### ⚙️ Pack Settings")
    size_option = st.selectbox(
        "Image Size Select کریں:",
        options=list(core.SIZE_PRESETS.keys()),
        index=0,
    )
    fit_mode = st.selectbox(
        "Resize Fit Mode:",
        options=["Smart Cover Crop", "Contain / Pad"],
        index=0,
        help="Smart Cover Crop فریم بھرتا ہے؛ Contain / Pad پوری تصویر بغیر کٹنگ کے فٹ کرتا ہے۔",
    )
    st.divider()
    st.caption(f"TLS Mode: {'Chrome TLS' if core.HAS_CFFI else 'Standard'}")
    st.caption(f"Face Check: {'Enabled' if core.HAS_CV2 else 'Disabled'}")

prompt_text = st.text_area(
    "Master Prompt یہاں پیسٹ کریں:",
    value=default_prompt,
    height=260,
    placeholder="Paste your prompt here...",
)

if "last_result" not in st.session_state:
    st.session_state.last_result = None

if st.button("Generate ZIP", type="primary"):
    if not prompt_text.strip():
        st.error("براہِ مہربانی پہلے پرامپٹ پیسٹ کریں۔")
    else:
        with st.spinner("تصاویر تلاش، سائز ایڈجسٹ اور ZIP تیار کی جا رہی ہے..."):
            st.session_state.last_result = core.build_zip_bytes(
                prompt_text,
                size_option=size_option,
                fit_mode=fit_mode,
            )

result = st.session_state.last_result
if result is not None:
    st.success(
        f"ZIP تیار ہے: `{result['zip_name']}` ({result['file_count']}/{result['total_expected']} فائلیں)"
    )

    if result.get("adjustments"):
        st.info(
            "پرامپٹ اسٹائل خودکار طور پر ایڈجسٹ کیا گیا:\n- "
            + "\n- ".join(result["adjustments"])
        )

    st.download_button(
        label=f"⬇️ Download {result['zip_name']}",
        data=result["zip_bytes"],
        file_name=result["zip_name"],
        mime="application/zip",
        type="primary",
    )

    if result["warnings"]:
        st.warning(
            "ان فائلوں کو ضرورت پڑنے پر خود چیک کر لیں:\n- "
            + "\n- ".join(result["warnings"])
        )

    with st.expander("Process Logs", expanded=False):
        for item in result["logs"]:
            st.write(f"- {item}")

    if result["previews"]:
        st.subheader("Generated Files Preview")
        cols = st.columns(4)
        for idx, (fname, img_bytes) in enumerate(result["previews"]):
            with cols[idx % 4]:
                st.image(img_bytes, caption=fname, use_container_width=True)