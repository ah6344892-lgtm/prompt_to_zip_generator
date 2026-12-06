import streamlit as st
import video_short_builder as vbuilder

st.title("Topic-to-9:16 Video Studio")
st.caption(
    "First fetch & verify 7–8 Wikipedia images for your topic, remove or replace any image if needed, "
    "then render a 9:16 MP4 Short with circular pop-in transitions and background music."
)

if "video_plan" not in st.session_state:
    st.session_state.video_plan = None
if "video_mp4" not in st.session_state:
    st.session_state.video_mp4 = None
if "editor_nonce" not in st.session_state:
    st.session_state.editor_nonce = 0


def _sync_side_lists(plan: dict):
    left_side = plan.get("left_side", "Left")
    right_side = plan.get("right_side", "Right")
    items = plan.get("items", [])
    plan["left_items"] = [x for x in items if x.get("side") == left_side]
    plan["right_items"] = [x for x in items if x.get("side") == right_side]


c_top1, c_top2, c_top3, c_top4 = st.columns([2.0, 0.9, 1.0, 1.0])
with c_top1:
    topic = st.text_input("Topic", placeholder="e.g., PAK vs IND")
with c_top2:
    img_count = st.selectbox("Wiki Images", options=[7, 8], index=1)
with c_top3:
    duration_sec = st.selectbox("Duration", options=[15, 20, 24, 30], index=2, format_func=lambda s: f"{s} sec")
with c_top4:
    transition_style = st.selectbox("Transition", options=["Crossfade", "Smooth Wipe"], index=0)

music_file = st.file_uploader("Background Music (Optional — auto beat generated if omitted)", type=["mp3", "wav", "m4a"])

if st.button("1. Fetch & Verify 7–8 Wikipedia Images", type="primary"):
    if not topic.strip():
        st.error("Please enter a topic first.")
    else:
        with st.spinner("Fetching and verifying Wikipedia images for the topic..."):
            st.session_state.video_plan = vbuilder.collect_wiki_images_for_topic(
                topic=topic.strip(),
                target_count=int(img_count),
            )
            st.session_state.video_mp4 = None
            st.session_state.editor_nonce += 1

plan = st.session_state.video_plan
if plan is not None:
    st.subheader("Idea & Prompt Plan")
    st.info(plan["idea"])
    st.text_area("Generated Video Prompt", value=plan["prompt"], height=120)

    items = plan.get("items", [])
    st.subheader(f"Verified Images ({len(items)} Ready)")

    nonce = st.session_state.editor_nonce
    cols = st.columns(4)
    removed_idx: int | None = None

    for idx, item in enumerate(items):
        with cols[idx % 4]:
            st.image(item["image"], caption=f"{item['label']} ({item['side']})", use_container_width=True)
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
                _sync_side_lists(plan)
                st.rerun()

            if st.button("Remove", key=f"remove_img_{nonce}_{idx}", use_container_width=True):
                removed_idx = idx

    if removed_idx is not None and 0 <= removed_idx < len(items):
        items.pop(removed_idx)
        st.session_state.video_mp4 = None
        st.session_state.editor_nonce += 1
        _sync_side_lists(plan)
        st.rerun()

    if st.button("2. Create 9:16 Video from Verified Images", type="primary"):
        prog = st.progress(0.0, text="Rendering 9:16 MP4...")
        m_bytes = music_file.getvalue() if music_file else None
        m_ext = f".{music_file.name.rsplit('.', 1)[-1].lower()}" if music_file and "." in music_file.name else ".mp3"
        mp4_out, msg = vbuilder.render_verified_matchup_video(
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
            st.success("9:16 MP4 video generated.")
        else:
            st.warning(msg)

if st.session_state.video_mp4:
    st.subheader("Final 9:16 Video")
    st.video(st.session_state.video_mp4)
    st.download_button(
        label="Download 9:16 Short (.mp4)",
        data=st.session_state.video_mp4,
        file_name="wiki_matchup_short_9x16.mp4",
        mime="video/mp4",
        type="primary",
    )