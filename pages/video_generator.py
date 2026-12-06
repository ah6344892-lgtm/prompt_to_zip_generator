import streamlit as st
import video_short_builder as vbuilder

st.title("Topic-to-9:16 Video Studio")
st.caption(
    "Fetch fresh, non-repeating verified images (up to 8 Left + 8 Right) on every run, "
    "edit/remove/replace any slot, and render a 9:16 Short with each image appearing once."
)

PRESET_TOPICS = [
    "Custom Topic...",
    "Europe vs South America",
    "PAK vs IND",
    "Argentina vs Brazil",
    "Real Madrid vs Barcelona",
    "England vs France",
]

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


p_col, t_col = st.columns([1.2, 2.3])
with p_col:
    chosen_preset = st.selectbox("Quick Preset", options=PRESET_TOPICS, index=0)
with t_col:
    default_topic = "" if chosen_preset == "Custom Topic..." else chosen_preset
    topic = st.text_input("Matchup Topic", value=default_topic, placeholder="e.g., Europe vs South America")

c1, c2, c3, c4 = st.columns(4)
with c1:
    duration_sec = st.selectbox("Duration", options=[15, 20, 24, 30], index=2, format_func=lambda s: f"{s} sec")
with c2:
    transition_style = st.selectbox(
        "Transition Effect", options=["Smooth Wipe", "Crossfade", "Slide Reveal"], index=0
    )
with c3:
    visual_filter = st.selectbox(
        "Color Filter",
        options=["Vibrant Punch", "Crisp Contrast", "Noir Studio", "Natural"],
        index=0,
    )
with c4:
    show_labels = st.checkbox("Show Name Tags on Video", value=True)

music_file = st.file_uploader(
    "Upload Background Music (MP3 / WAV / OGG / M4A)",
    type=["mp3", "wav", "ogg", "m4a"],
)

if st.button("1. Fetch Fresh Unique Images (8 Left + 8 Right)", type="primary"):
    if not topic.strip():
        st.error("Please enter or select a topic first.")
    else:
        with st.spinner("Fetching fresh, non-repeating verified images..."):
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
    st.text_area("Generated Video Prompt", value=plan["prompt"], height=115)

    items = plan.get("items", [])
    st.subheader(
        f"Unique Verified Images ({len(items)} Total • {len(plan['left_items'])} Left / {len(plan['right_items'])} Right)"
    )

    f_col1, f_col2 = st.columns([1.2, 2.8])
    with f_col1:
        side_filter = st.selectbox("Filter by Side", options=["All", "Left", "Right"], index=0)
    with f_col2:
        search_q = st.text_input("Filter by Name", placeholder="Filter slots by player/item name...")

    filtered_indexed: list[tuple[int, dict]] = []
    for orig_idx, it in enumerate(items):
        if side_filter != "All" and it.get("side") != side_filter:
            continue
        if search_q.strip() and search_q.strip().lower() not in it.get("label", "").lower():
            continue
        filtered_indexed.append((orig_idx, it))

    nonce = st.session_state.editor_nonce
    cols = st.columns(4)
    removed_idx: int | None = None

    for disp_pos, (orig_idx, item) in enumerate(filtered_indexed):
        with cols[disp_pos % 4]:
            st.image(item["image"], caption=f"{item['label']} [{item['side']}]", use_container_width=True)
            st.caption(f"✅ {item['status']}")

            replacement = st.file_uploader(
                f"Replace #{orig_idx + 1}",
                type=["png", "jpg", "jpeg", "webp"],
                key=f"replace_img_{nonce}_{orig_idx}",
                label_visibility="collapsed",
            )
            if replacement is not None:
                raw_rep = replacement.getvalue()
                item["image"] = raw_rep
                item["sig"] = vbuilder._image_signature(raw_rep)
                item["status"] = f"Replaced ({replacement.name})"
                st.session_state.video_mp4 = None
                _sync_sides(plan)
                st.rerun()

            if st.button("Remove", key=f"remove_img_{nonce}_{orig_idx}", use_container_width=True):
                removed_idx = orig_idx

    if removed_idx is not None and 0 <= removed_idx < len(items):
        items.pop(removed_idx)
        st.session_state.video_mp4 = None
        st.session_state.editor_nonce += 1
        _sync_sides(plan)
        st.rerun()

    if st.button("2. Render Pro 9:16 Short (Each Image Once)", type="primary"):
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
            visual_filter=visual_filter,
            show_labels=bool(show_labels),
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
            st.success("9:16 Pro MP4 rendered with unique images.")
        else:
            st.warning(m_note)

if st.session_state.video_mp4:
    st.subheader("Final 9:16 Video Preview")
    if st.session_state.video_music_note:
        st.caption(f"🎵 {st.session_state.video_music_note}")

    _, vid_col, info_col, _ = st.columns([1.4, 1.1, 1.5, 1.4])
    with vid_col:
        st.video(st.session_state.video_mp4)
    with info_col:
        st.markdown("**9:16 Pro Split-Screen Short (1080×1920)**")
        st.write("• **Uniqueness:** Each image appears once only")
        st.write(f"• **Filter:** {visual_filter}")
        st.write(f"• **Transition:** {transition_style}")
        st.write(f"• **Duration:** {duration_sec}s")
        st.download_button(
            label="Download 9:16 Short (.mp4)",
            data=st.session_state.video_mp4,
            file_name="matchup_unique_short_9x16.mp4",
            mime="video/mp4",
            type="primary",
        )