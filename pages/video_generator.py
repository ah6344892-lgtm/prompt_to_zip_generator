import streamlit as st
import video_short_builder as vbuilder

st.title("Topic-to-9:16 Pro Video Studio")
st.caption(
    "Full pro 9:16 studio: auto-generated background music or uploaded tracks, "
    "intro hook + blur callout + finale card, 7 per side unique slots, and smart editing."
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
if "topic_input" not in st.session_state:
    st.session_state.topic_input = ""


def _on_preset_change():
    chosen = st.session_state.get("preset_selector", "Custom Topic...")
    if chosen != "Custom Topic...":
        st.session_state.topic_input = chosen


def _sync_sides(plan: dict):
    items = plan.get("items", [])
    plan["left_items"] = [x for x in items if x.get("side") == "Left"]
    plan["right_items"] = [x for x in items if x.get("side") == "Right"]


def _reset_studio():
    st.session_state.video_plan = None
    st.session_state.video_mp4 = None
    st.session_state.video_music_note = ""
    st.session_state.topic_input = ""
    st.session_state.editor_nonce += 1


p_col, t_col, n_col, rst_col = st.columns([1.15, 1.9, 0.9, 0.75])
with p_col:
    st.selectbox(
        "Quick Preset",
        options=PRESET_TOPICS,
        index=0,
        key="preset_selector",
        on_change=_on_preset_change,
    )
with t_col:
    topic = st.text_input(
        "Matchup Topic",
        key="topic_input",
        placeholder="e.g., Europe vs South America",
    )
with n_col:
    images_per_side = st.selectbox(
        "Images / Side",
        options=[7, 8, 6, 5],
        index=0,
        format_func=lambda n: f"{n} / Side",
    )
with rst_col:
    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    if st.button("Reset", use_container_width=True):
        _reset_studio()
        st.rerun()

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
    accent_color = st.selectbox(
        "Accent Trim",
        options=["Gold", "Crimson", "Cobalt", "Emerald"],
        index=0,
    )

e_col1, e_col2, e_col3 = st.columns(3)
with e_col1:
    show_intro_hook = st.checkbox("Intro Hook Banner", value=True)
with e_col2:
    show_ranks = st.checkbox("Show Rank Badges (#1, #2...)", value=True)
with e_col3:
    show_labels = st.checkbox("Show Name Tags", value=True)

a_col1, a_col2, a_col3, a_col4 = st.columns([1.3, 1.3, 1.1, 0.65])
with a_col1:
    music_source = st.selectbox(
        "Music Engine",
        options=["Auto Generated Music", "Upload Custom Music"],
        index=0,
    )
with a_col2:
    auto_music_mood = st.selectbox(
        "Auto Music Vibe",
        options=["Stadium Pulse", "Hype Synth", "Cinematic Tension"],
        index=0,
        disabled=(music_source != "Auto Generated Music"),
    )
with a_col3:
    music_volume = st.slider("Volume", min_value=0.2, max_value=1.3, value=0.85, step=0.05)
with a_col4:
    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    loop_music = st.checkbox("Loop", value=True)

music_file = None
if music_source == "Upload Custom Music":
    music_file = st.file_uploader(
        "Upload Background Music (MP3 / WAV / OGG / M4A)",
        type=["mp3", "wav", "ogg", "m4a"],
    )

if st.button("1. Fetch Fresh Unique Images", type="primary"):
    if not topic.strip():
        st.error("Please enter or select a topic first.")
    else:
        with st.spinner(f"Fetching fresh unique images ({images_per_side} per side)..."):
            st.session_state.video_plan = vbuilder.collect_sixteen_wiki_images(
                topic=topic.strip(),
                per_side=int(images_per_side),
            )
            st.session_state.video_mp4 = None
            st.session_state.video_music_note = ""
            st.session_state.editor_nonce += 1

plan = st.session_state.video_plan
if plan is not None:
    _sync_sides(plan)
    items = plan.get("items", [])

    st.subheader("Idea & Prompt Plan")
    st.info(plan["idea"])
    st.text_area("Generated Video Prompt", value=plan["prompt"], height=105)

    with st.expander("Add Custom Image Slot (Left or Right)"):
        add_c1, add_c2, add_c3 = st.columns([1.4, 1.0, 1.6])
        with add_c1:
            custom_name = st.text_input("Player / Item Name", placeholder="e.g., Custom Star", key="custom_img_name")
        with add_c2:
            custom_side = st.selectbox("Target Side", options=["Left", "Right"], index=0, key="custom_img_side")
        with add_c3:
            custom_upload = st.file_uploader(
                "Upload Image",
                type=["png", "jpg", "jpeg", "webp"],
                key=f"custom_add_uploader_{st.session_state.editor_nonce}",
            )
        if custom_upload is not None and st.button("Append Custom Image", key="append_custom_btn"):
            raw_c = custom_upload.getvalue()
            clean_lbl = custom_name.strip() or custom_upload.name.rsplit(".", 1)[0]
            items.append(
                {
                    "label": clean_lbl,
                    "side": custom_side,
                    "status": f"Custom ({custom_upload.name})",
                    "image": raw_c,
                    "sig": vbuilder._image_signature(raw_c),
                    "selected": True,
                }
            )
            st.session_state.video_mp4 = None
            st.session_state.editor_nonce += 1
            _sync_sides(plan)
            st.rerun()

    selected_total = sum(1 for x in items if x.get("selected", True))
    st.subheader(
        f"Image Selection & Editor ({selected_total} Selected / {len(items)} Total • "
        f"{len(plan['left_items'])} Left / {len(plan['right_items'])} Right)"
    )

    bulk_c1, bulk_c2, bulk_c3, f_col1, f_col2 = st.columns([0.85, 0.95, 1.0, 0.95, 1.25])
    with bulk_c1:
        if st.button("Select All", use_container_width=True):
            for it in items:
                it["selected"] = True
            st.session_state.video_mp4 = None
            st.rerun()
    with bulk_c2:
        if st.button(f"Top {images_per_side}/Side", use_container_width=True):
            l_seen = 0
            r_seen = 0
            for it in items:
                if it.get("side") == "Left":
                    it["selected"] = l_seen < int(images_per_side)
                    l_seen += 1
                else:
                    it["selected"] = r_seen < int(images_per_side)
                    r_seen += 1
            st.session_state.video_mp4 = None
            st.rerun()
    with bulk_c3:
        if st.button("Auto-Balance", use_container_width=True):
            cap = int(images_per_side)
            l_list = [x for x in items if x.get("side") == "Left"]
            r_list = [x for x in items if x.get("side") == "Right"]
            if len(l_list) > cap:
                for extra in l_list[cap:]:
                    extra["side"] = "Right"
            if len(r_list) > cap:
                for extra in r_list[cap:]:
                    extra["side"] = "Left"
            st.session_state.video_mp4 = None
            st.session_state.editor_nonce += 1
            _sync_sides(plan)
            st.rerun()
    with f_col1:
        side_filter = st.selectbox("Side Filter", options=["All", "Left", "Right"], index=0)
    with f_col2:
        search_q = st.text_input("Search Name", placeholder="Filter by name...")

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
    swapped_idx: int | None = None
    move_pair: tuple[int, int] | None = None

    for disp_pos, (orig_idx, item) in enumerate(filtered_indexed):
        with cols[disp_pos % 4]:
            st.image(item["image"], caption=f"{item['label']} [{item['side']}]", use_container_width=True)

            checked = st.checkbox(
                "Use in Video",
                value=bool(item.get("selected", True)),
                key=f"sel_img_{nonce}_{orig_idx}",
            )
            if checked != bool(item.get("selected", True)):
                item["selected"] = checked
                st.session_state.video_mp4 = None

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
                item["selected"] = True
                item["status"] = f"Replaced ({replacement.name})"
                st.session_state.video_mp4 = None
                _sync_sides(plan)
                st.rerun()

            m1, m2 = st.columns(2)
            with m1:
                if st.button("↑ Up", key=f"up_img_{nonce}_{orig_idx}", disabled=(orig_idx == 0), use_container_width=True):
                    move_pair = (orig_idx, orig_idx - 1)
            with m2:
                if st.button("↓ Down", key=f"dn_img_{nonce}_{orig_idx}", disabled=(orig_idx >= len(items) - 1), use_container_width=True):
                    move_pair = (orig_idx, orig_idx + 1)

            b1, b2 = st.columns(2)
            with b1:
                target_side = "Right" if item.get("side") == "Left" else "Left"
                if st.button(f"→ {target_side}", key=f"side_img_{nonce}_{orig_idx}", use_container_width=True):
                    swapped_idx = orig_idx
            with b2:
                if st.button("Remove", key=f"remove_img_{nonce}_{orig_idx}", use_container_width=True):
                    removed_idx = orig_idx

    if move_pair is not None:
        a, b = move_pair
        items[a], items[b] = items[b], items[a]
        st.session_state.video_mp4 = None
        st.session_state.editor_nonce += 1
        _sync_sides(plan)
        st.rerun()

    if swapped_idx is not None and 0 <= swapped_idx < len(items):
        cur_s = items[swapped_idx].get("side", "Left")
        items[swapped_idx]["side"] = "Right" if cur_s == "Left" else "Left"
        st.session_state.video_mp4 = None
        st.session_state.editor_nonce += 1
        _sync_sides(plan)
        st.rerun()

    if removed_idx is not None and 0 <= removed_idx < len(items):
        items.pop(removed_idx)
        st.session_state.video_mp4 = None
        st.session_state.editor_nonce += 1
        _sync_sides(plan)
        st.rerun()

    if st.button("2. Render Full Pro 9:16 Short", type="primary"):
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
            accent_color=accent_color,
            show_labels=bool(show_labels),
            show_ranks=bool(show_ranks),
            show_intro_hook=bool(show_intro_hook),
            images_per_side=int(images_per_side),
            music_source=music_source,
            auto_music_mood=auto_music_mood,
            music_volume=float(music_volume),
            loop_music=bool(loop_music),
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
            st.success("Full Pro 9:16 MP4 rendered successfully.")
        else:
            st.warning(m_note)

if st.session_state.video_mp4:
    st.subheader("Final 9:16 Video Preview")
    if st.session_state.video_music_note:
        st.caption(f"🎵 {st.session_state.video_music_note}")

    size_mb = len(st.session_state.video_mp4) / (1024 * 1024)
    _, vid_col, info_col, _ = st.columns([1.5, 1.0, 1.5, 1.5])
    with vid_col:
        st.video(st.session_state.video_mp4, width=260, loop=False)
    with info_col:
        st.markdown("**9:16 Full Pro Split-Screen Short (1080×1920)**")
        st.write(f"• **Images / Side:** {images_per_side}")
        st.write(f"• **Filter & Trim:** {visual_filter} • {accent_color}")
        st.write(f"• **Transition:** {transition_style}")
        st.write(f"• **Duration & Size:** {duration_sec}s • {size_mb:.2f} MB")
        st.download_button(
            label="Download 9:16 Short (.mp4)",
            data=st.session_state.video_mp4,
            file_name="matchup_full_pro_short_9x16.mp4",
            mime="video/mp4",
            type="primary",
        )

    if plan is not None:
        meta = vbuilder.build_shorts_metadata(plan)
        with st.expander("Ready-to-Post Shorts Title, Description & Hashtags"):
            st.text_input("Suggested Title", value=meta["title"])
            st.text_area("Suggested Description", value=meta["description"], height=120)
            st.text_input("Suggested Hashtags", value=meta["hashtags"])