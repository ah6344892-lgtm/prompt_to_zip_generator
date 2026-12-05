import streamlit as st

import prompt_to_zip as core

st.set_page_config(
    page_title="Shorts ZIP Generator",
    page_icon="⚽",
    layout="wide",
)

st.title("⚽ Shorts ZIP Generator")
st.caption("Master Prompt پیسٹ کریں، سائز منتخب کریں، تصاویر کو HD Enhance کریں، اور ZIP ڈاؤن لوڈ کریں۔")

default_prompt = ""
prompt_file = core.BASE_FOLDER / "prompt.txt"
if prompt_file.exists():
    try:
        default_prompt = prompt_file.read_text(encoding="utf-8")
    except Exception:
        default_prompt = ""

with st.sidebar:
    st.header("Image Size & Enhancement")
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
    upscale_small = st.checkbox(
        "2x Upscale Small Images on Enhance",
        value=True,
        help="Enhance دبانے پر اگر کوئی تصویر 1000px سے چھوٹی ہو تو اسے 2 گنا بڑا اور صاف کرے گا۔",
    )
    st.divider()
    st.write(f"**Chrome TLS (`curl_cffi`):** {'Active' if core.HAS_CFFI else 'Standard TLS'}")
    st.write(f"**Face Check (`cv2`):** {'Active' if core.HAS_CV2 else 'Disabled'}")

prompt_text = st.text_area(
    "Master Prompt یہاں پیسٹ کریں:",
    value=default_prompt,
    height=240,
    placeholder="Paste your prompt in any format...",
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
    badge = " (HD Enhanced ✨)" if result.get("is_enhanced") else ""
    st.success(f"ZIP تیار ہے: `{result['zip_name']}`{badge} ({result['file_count']}/7 فائلیں)")

    if result.get("adjustments"):
        st.info("پرامپٹ اسٹائل خودکار طور پر ایڈجسٹ کیا گیا:\n- " + "\n- ".join(result["adjustments"]))

    # ZIP ڈاؤن لوڈ بٹن کے بالکل ساتھ Enhance Images (HD) بٹن
    btn_col1, btn_col2, _ = st.columns([1.4, 1.4, 2.2])
    with btn_col1:
        st.download_button(
            label=f"⬇️ Download {result['zip_name']}",
            data=result["zip_bytes"],
            file_name=result["zip_name"],
            mime="application/zip",
            type="primary",
            use_container_width=True,
        )
    with btn_col2:
        if st.button(
            "✨ Enhance Images (HD)",
            disabled=bool(result.get("is_enhanced")),
            use_container_width=True,
        ):
            with st.spinner("تمام تصاویر کو HD کوالٹی میں Enhance کیا جا رہا ہے..."):
                st.session_state.last_result = core.enhance_generated_pack(
                    result,
                    upscale_small=upscale_small,
                )
                st.rerun()

    if result["warnings"]:
        st.warning("ان فائلوں کو ضرورت پڑنے پر خود چیک کر لیں:\n- " + "\n- ".join(result["warnings"]))

    with st.expander("Process Logs", expanded=False):
        for item in result["logs"]:
            st.write(f"- {item}")

    if result["previews"]:
        st.subheader("Generated Files Preview" + (" — HD Enhanced" if result.get("is_enhanced") else ""))
        cols = st.columns(4)
        for idx, (fname, img_bytes) in enumerate(result["previews"]):
            with cols[idx % 4]:
                st.image(img_bytes, caption=fname, use_container_width=True)