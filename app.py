import streamlit as st

import prompt_to_zip as core

st.set_page_config(
    page_title="Shorts ZIP Generator",
    page_icon="⚽",
    layout="wide",
)

st.title("⚽ Shorts ZIP Generator")
st.caption("Master Prompt پیسٹ کریں، تصاویر کا پریویو دیکھیں، اور ZIP فائل ڈاؤن لوڈ کریں۔")

default_prompt = ""
prompt_file = core.BASE_FOLDER / "prompt.txt"
if prompt_file.exists():
    try:
        default_prompt = prompt_file.read_text(encoding="utf-8")
    except Exception:
        default_prompt = ""

with st.sidebar:
    st.header("Runtime Info")
    st.write(f"**Chrome TLS (`curl_cffi`):** {'Active' if core.HAS_CFFI else 'Standard TLS'}")
    st.write(f"**Face Check (`cv2`):** {'Active' if core.HAS_CV2 else 'Disabled'}")
    st.markdown(
        "### استعمال کا طریقہ\n"
        "1. نیچے Left یا Right سائیڈ کا Master Prompt پیسٹ کریں۔\n"
        "2. **Generate ZIP** بٹن دبائیں۔\n"
        "3. پریویو چیک کریں اور **Download ZIP** بٹن سے فائل ڈاؤن لوڈ کریں۔"
    )

prompt_text = st.text_area(
    "Master Prompt یہاں پیسٹ کریں:",
    value=default_prompt,
    height=260,
    placeholder="Paste your Master Prompt here...",
)

if "last_result" not in st.session_state:
    st.session_state.last_result = None

if st.button("Generate ZIP", type="primary"):
    if not prompt_text.strip():
        st.error("براہِ مہربانی پہلے Master Prompt پیسٹ کریں۔")
    else:
        with st.spinner("تصاویر تلاش اور ZIP تیار کی جا رہی ہے..."):
            st.session_state.last_result = core.build_zip_bytes(prompt_text)

result = st.session_state.last_result
if result is not None:
    st.success(f"ZIP تیار ہے: `{result['zip_name']}` ({result['file_count']}/7 فائلیں)")

    st.download_button(
        label=f"⬇️ Download {result['zip_name']}",
        data=result["zip_bytes"],
        file_name=result["zip_name"],
        mime="application/zip",
        type="primary",
    )

    if result["warnings"]:
        st.warning("ان فائلوں کو ضرورت پڑنے پر خود چیک کر لیں:\n- " + "\n- ".join(result["warnings"]))

    with st.expander("Process Logs", expanded=False):
        for item in result["logs"]:
            st.write(f"- {item}")

    if result["previews"]:
        st.subheader("Generated Files Preview")
        cols = st.columns(4)
        for idx, (fname, img_bytes) in enumerate(result["previews"]):
            with cols[idx % 4]:
                st.image(img_bytes, caption=fname, use_container_width=True)