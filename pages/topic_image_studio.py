import streamlit as st
import topic_image_creator as tcreator

st.set_page_config(page_title="Topic Image Creator", page_icon="🎨", layout="wide")

st.title("Topic-to-Image Studio")
st.caption("Enter any topic and create an image from it.")

topic = st.text_input("Topic", placeholder="e.g., Football stadium under night lights, Sunset over mountains, Sci-fi city...")

c1, c2, c3 = st.columns([1.3, 1.1, 1.6])
with c1:
    style_label = st.selectbox(
        "Visual Style",
        options=["Cinematic Visual", "Digital Illustration", "Sports Poster", "Minimalist Modern"],
        index=0,
    )
with c2:
    aspect_ratio = st.selectbox(
        "Aspect Ratio",
        options=["9:16", "1:1", "4:5", "16:9"],
        index=0,
    )
with c3:
    user_api_key = st.text_input("Gemini API Key (Optional for AI Image)", type="password", placeholder="AIza...")

if st.button("Create Image", type="primary"):
    if not topic.strip():
        st.error("Please enter a topic first.")
    else:
        prog = st.progress(0.0, text="Starting...")
        img_bytes, info = tcreator.create_image_for_topic(
            topic=topic,
            style_label=style_label,
            aspect_ratio=aspect_ratio,
            api_key=user_api_key,
            progress_callback=lambda p, msg: prog.progress(p, text=msg),
        )
        prog.empty()
        st.caption(info)
        st.image(img_bytes, caption=topic.strip(), use_container_width=True)
        st.download_button(
            label="Download Image (.png)",
            data=img_bytes,
            file_name="topic_image.png",
            mime="image/png",
            type="primary",
        )