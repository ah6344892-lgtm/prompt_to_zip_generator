import streamlit as st
import video_short_builder as vbuilder

st.set_page_config(page_title="9:16 Video Generator", page_icon="🎬", layout="wide")

st.title("9:16 Split-Screen Video Generator")
st.caption("Enter a topic, optionally upload custom music or portraits, and generate a 9:16 Short with circular pop-in animation.")

topic = st.text_input(
    "Video Topic",
    placeholder="e.g., Europe vs South America Football Stars",
)

c1, c2, c3 = st.columns([1.2, 1.4, 1.4])
with c1:
    duration_sec = st.selectbox("Length (sec)", options=[15, 20, 30, 40], index=1)
with c2:
    music_file = st.file_uploader("Background Music (Optional)", type=["mp3", "wav", "m4a"])
with c3:
    portrait_files = st.file_uploader(
        "Custom Portraits (Optional)",
        type=["png", "jpg", "jpeg", "webp"],
        accept_multiple_files=True,
    )

if st.button("Generate 9:16 Video", type="primary"):
    if not topic.strip() and not portrait_files:
        st.error("Please enter a topic or upload portraits.")
    else:
        prog = st.progress(0.0, text="Starting video generator...")
        uploaded_list = [(f.name, f.getvalue()) for f in portrait_files] if portrait_files else None
        music_bytes = music_file.getvalue() if music_file else None
        music_ext = f".{music_file.name.rsplit('.', 1)[-1].lower()}" if music_file and "." in music_file.name else ".mp3"

        mp4_data, status = vbuilder.build_topic_split_short_mp4(
            topic=topic.strip() or "Football Stars Clash",
            uploaded_portraits=uploaded_list,
            custom_music_bytes=music_bytes,
            custom_music_ext=music_ext,
            duration_sec=int(duration_sec),
            fps=24,
            progress_callback=lambda p, msg: prog.progress(p, text=msg),
        )
        prog.empty()

        if mp4_data:
            st.success("9:16 Video generated!")
            st.video(mp4_data)
            st.download_button(
                label="Download 9:16 Short (.mp4)",
                data=mp4_data,
                file_name="split_screen_short_9x16.mp4",
                mime="video/mp4",
                type="primary",
            )
        else:
            st.warning(status)