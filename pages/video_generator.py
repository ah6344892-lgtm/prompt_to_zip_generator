import streamlit as st
import video_short_builder as vbuilder

st.title("Topic-to-9:16 Video Studio")
st.caption(
    "Fetch up to 16 verified images (8 Left + 8 Right), edit/remove/replace any image, "
    "animate Left portraits first, show a blurred callout break, then animate Right portraits with your uploaded music."
)

if "video_plan" not in st.session_state:
    st.session_state.video_plan = None
if "video_mp4" not in st.session_state:
    st.session_state.video_mp4 = None
if "video_music_note" not in st.session_state:
    st.session_state.video_music_note = ""
if "editor_nonce" not in st.session_state:
    st.session_state.editor_nonce = 0


def _sync_sides(plan: dict):
    items = plan.get("items", [])
    plan["left_items"] = [x for x in items if x.get("side") == "Left"][:8]
    plan["right_items"] = [x for x in items if x.get("side") == "Right"][:8]


c_top1, c_top2, c_top3 = st.columns([2.2, 1.0, 1.1])
with c_top1:
    topic = st.text_input("Topic", placeholder="e.g., Europe vs South America or PAK vs IND")
with c_top2:
    duration_sec = st.selectbox("Duration", options=[15, 20, 24, 30], index=2, format_func=lambda s: f"{s} sec")
with c_top3:
    transition_style = st.selectbox(
        "Transition Effect", options=["Smooth Wipe", "Crossfade", "Slide Reveal"], index=0
    )

music_file = st.file_uploader(
    "Upload Background Music (MP3 / WAV / OGG / M4A)",
    type=["mp3", "wav", "ogg", "m4a"],
)

if st.button("1. Fetch & Verify 16 Images (8 Left + 8 Right)", type="primary"):
    if not topic.strip():
        st.error("Please enter a topic first.")
    else:
        with st.spinner("Fetching and verifying 8 Left + 8 Right images..."):
            st.session_state.video_plan = vbuilder.collect_sixteen_wiki_images(
                topic=topic.strip(),
                per_side=8,
            )
            st.session_state.video_mp4 = None
            st.session_state.video_music_note = ""
            st.session_state.editor_nonce += 1

plan = st.session_state.video_plan
if plan is not None:
    _sync_sides(plan)
    st.subheader("Idea & Prompt Plan")
    st.info(plan["idea"])
    st.text_area("Generated Video Prompt", value=plan["prompt"], height=120)

    items = plan.get("items", [])
    st.subheader(
        f"Verified Images ({len(items)} Total • {len(plan['left_items'])} Left / {len(plan['right_items'])} Right)"
    )

    nonce = st.session_state.editor_nonce
    cols = st.columns(4)
    removed_idx: int | None = None

    for idx, item in enumerate(items):
        with cols[idx % 4]:
            st.image(item["image"], caption=f"{item['label']} [{item['side']}]", use_container_width=True)
            st.caption(f"✅ {item['status']}")

            replacement = st.file_uploader(
                f"Replace #{idx + 1}",
                type=["png", "jpg", "jpeg", "webp"],
                key=f"replace_img_{nonce}_{idx}",
                label_visibility="collapsed",
            )
            if replacement is not None:
                item["image"] = replacement.getvalue()
                item["status"] = f"Replaced ({replacement.name})"
                st.session_state.video_mp4 = None
                _sync_sides(plan)
                st.rerun()

            if st.button("Remove", key=f"remove_img_{nonce}_{idx}", use_container_width=True):
                removed_idx = idx

    if removed_idx is not None and 0 <= removed_idx < len(items):
        items.pop(removed_idx)
        st.session_state.video_mp4 = None
        st.session_state.editor_nonce += 1
        _sync_sides(plan)
        st.rerun()

    if st.button("2. Render 9:16 Short (Left → Blur Callout → Right)", type="primary"):
        prog = st.progress(0.0, text="Rendering 9:16 MP4...")
        m_bytes = music_file.getvalue() if music_file else None
        m_ext = (
            f".{music_file.name.rsplit('.', 1)[-1].lower()}"
            if music_file and "." in music_file.name
            else ".mp3"
        )
        mp4_out, m_note = vbuilder.render_verified_matchup_video(
            plan=plan,
            transition_style=transition_style,
            duration_sec=int(duration_sec),
            fps=24,
            custom_music_bytes=m_bytes,
            custom_music_ext=m_ext,
            progress_callback=lambda p, txt: prog.progress(p, text=txt),
        )
        prog.empty()
        if mp4_out:
            st.session_state.video_mp4 = mp4_out
            st.session_state.video_music_note = m_note
            st.success("9:16 MP4 rendered successfully.")
        else:
            st.warning(m_note)

if st.session_state.video_mp4:
    st.subheader("Final 9:16 Video Preview")
    if st.session_state.video_music_note:
        st.caption(f"🎵 {st.session_state.video_music_note}")

    # Compact responsive preview container
    _, vid_col, info_col, _ = st.columns([1.4, 1.1, 1.5, 1.4])
    with vid_col:
        st.video(st.session_state.video_mp4)
    with info_col:
        st.markdown("**9:16 Split-Screen Short (1080×1920)**")
        st.write("• **Sequence:** Left → Blurred Callout → Right")
        st.write(f"• **Transition:** {transition_style}")
        st.write(f"• **Duration:** {duration_sec}s")
        st.download_button(
            label="Download 9:16 Short (.mp4)",
            data=st.session_state.video_mp4,
            file_name="matchup_16_short_9x16.mp4",
            mime="video/mp4",
            type="primary",
        )