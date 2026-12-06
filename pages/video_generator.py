import streamlit as st
import video_short_builder as vbuilder

st.title("Topic-to-9:16 Pro Video Studio")
st.caption(
    "Pro 9:16 studio: search external tracks, load direct audio URLs, or upload your own audio; "
    "switch saved session tracks, edit slots freely, and watch in a framed 9:16 cinema player."
)

PRESET_TOPICS = [
    "Custom Topic...",
    "Europe vs South America",
    "PAK vs IND",
    "Argentina vs Brazil",
    "Real Madrid vs Barcelona",
    "England vs France",
]

DRAMATIC_MUSIC_QUERIES = [
    "dark dramatic synth beat",
    "deep bass electronic rhythm",
    "dramatic vocal chant beat",
    "intense sports anthem",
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
if "ext_music_results" not in st.session_state:
    st.session_state.ext_music_results = []
if "fetched_track_bytes" not in st.session_state:
    st.session_state.fetched_track_bytes = None
if "fetched_track_meta" not in st.session_state:
    st.session_state.fetched_track_meta = None
if "saved_session_tracks" not in st.session_state:
    st.session_state.saved_session_tracks = []
if "music_query_input" not in st.session_state:
    st.session_state.music_query_input = DRAMATIC_MUSIC_QUERIES[0]


def _register_loaded_track(data: bytes, title: str, source: str, ext: str):
    st.session_state.fetched_track_bytes = data
    meta = {"title": title, "source": source, "ext": ext}
    st.session_state.fetched_track_meta = meta
    st.session_state.video_mp4 = None

    existing = [t for t in st.session_state.saved_session_tracks if t.get("title") == title and t.get("source") == source]
    if not existing:
        st.session_state.saved_session_tracks.append({"bytes": data, "meta": meta})
        st.session_state.saved_session_tracks = st.session_state.saved_session_tracks[-8:]


def _on_preset_change():
    chosen = st.session_state.get("preset_selector", "Custom Topic...")
    if chosen != "Custom Topic...":
        st.session_state.topic_input = chosen


def _on_music_vibe_change():
    chosen_q = st.session_state.get("music_vibe_selector", "")
    if chosen_q:
        st.session_state.music_query_input = chosen_q


def _sync_sides(plan: dict):
    items = plan.get("items", [])
    plan["left_items"] = [x for x in items if x.get("side") == "Left"]
    plan["right_items"] = [x for x in items if x.get("side") == "Right"]


def _reset_studio():
    st.session_state.video_plan = None
    st.session_state.video_mp4 = None
    st.session_state.video_music_note = ""
    st.session_state.fetched_track_bytes = None
    st.session_state.fetched_track_meta = None
    st.session_state.topic_input = ""
    st.session_state.editor_nonce += 1


st.markdown(
    """
    <style>
    .cinema-deck {
        background: radial-gradient(circle at top, #1e293b 0%, #090d16 100%);
        border: 1px solid rgba(250, 204, 21, 0.35);
        border-radius: 24px;
        padding: 16px;
        box-shadow: 0 22px 48px rgba(0, 0, 0, 0.55);
    }
    .cinema-pill {
        display: inline-block;
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: #facc15;
        background: rgba(250, 204, 21, 0.14);
        border: 1px solid rgba(250, 204, 21, 0.35);
        border-radius: 999px;
        padding: 4px 12px;
        margin-bottom: 10px;
    }
    .chapter-card {
        background: rgba(15, 23, 42, 0.65);
        border: 1px solid rgba(148, 163, 184, 0.24);
        border-radius: 16px;
        padding: 14px 16px;
        margin-top: 12px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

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

e_col1, e_col2 = st.columns(2)
with e_col1:
    show_ranks = st.checkbox("Show Rank Badges (#1, #2...)", value=True)
with e_col2:
    show_labels = st.checkbox("Show Name Tags", value=True)

st.markdown("### External Music & Audio Mixing")
m_mode_col, m_vol_col, m_loop_col = st.columns([1.4, 1.2, 0.7])
with m_mode_col:
    music_mode = st.selectbox(
        "Music Source",
        options=["Fetch From External Library", "Direct Audio URL", "Upload Custom Audio"],
        index=0,
    )
with m_vol_col:
    music_volume = st.slider("Volume", min_value=0.2, max_value=1.3, value=0.90, step=0.05)
with m_loop_col:
    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    loop_music = st.checkbox("Loop", value=True)

uploaded_music_file = None
if music_mode == "Upload Custom Audio":
    uploaded_music_file = st.file_uploader(
        "Upload Background Music (MP3 / WAV / OGG / M4A)",
        type=["mp3", "wav", "ogg", "m4a"],
    )
elif music_mode == "Direct Audio URL":
    u_col1, u_col2 = st.columns([2.6, 0.9])
    with u_col1:
        direct_audio_url = st.text_input(
            "Direct Audio File URL",
            placeholder="https://example.com/dramatic-beat.mp3",
            key="direct_audio_url_input",
        )
    with u_col2:
        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        if st.button("Load URL", use_container_width=True):
            with st.spinner("Downloading audio from direct URL..."):
                b_data, ext_f, note_or_name = vbuilder.download_direct_audio_url(direct_audio_url)
                if b_data:
                    _register_loaded_track(b_data, note_or_name, "Direct URL", ext_f)
                    st.success(f"Loaded: {note_or_name}")
                else:
                    st.warning(note_or_name)
else:
    s_col1, s_col2, s_col3 = st.columns([1.25, 1.75, 0.9])
    with s_col1:
        st.selectbox(
            "Dramatic Vibe",
            options=DRAMATIC_MUSIC_QUERIES,
            index=0,
            key="music_vibe_selector",
            on_change=_on_music_vibe_change,
        )
    with s_col2:
        st.text_input(
            "Search External Music",
            key="music_query_input",
            placeholder="e.g., dark dramatic synth beat, intense rhythm...",
        )
    with s_col3:
        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        if st.button("Search Music", use_container_width=True):
            with st.spinner("Searching Wikimedia Commons & Internet Archive..."):
                st.session_state.ext_music_results = vbuilder.search_external_music_tracks(
                    st.session_state.music_query_input, limit=6
                )

    ext_tracks = st.session_state.ext_music_results
    if ext_tracks:
        track_labels = [
            f"{t['title']} ({t['source']} • {t['ext'].lstrip('.').upper()} • {t['size_mb']} MB)"
            for t in ext_tracks
        ]
        chosen_idx = st.selectbox(
            "Select External Track",
            options=list(range(len(track_labels))),
            format_func=lambda idx: track_labels[idx],
        )
        chosen_track = ext_tracks[chosen_idx]
        if st.button("Load & Preview Track", type="secondary"):
            with st.spinner("Downloading track from external source..."):
                b_data, note = vbuilder.download_external_track(chosen_track["url"])
                if b_data:
                    _register_loaded_track(
                        b_data,
                        chosen_track["title"],
                        chosen_track["source"],
                        chosen_track.get("ext") or ".mp3",
                    )
                    st.success(f"Loaded: {chosen_track['title']}")
                else:
                    st.warning(note)

if music_mode != "Upload Custom Audio" and st.session_state.saved_session_tracks:
    saved_list = st.session_state.saved_session_tracks
    saved_names = [f"{s['meta']['title']} [{s['meta']['source']}]" for s in saved_list]
    sv_col1, sv_col2 = st.columns([2.6, 0.9])
    with sv_col1:
        picked_saved_idx = st.selectbox(
            "Saved Session Tracks",
            options=list(range(len(saved_names))),
            format_func=lambda i: saved_names[i],
            key="saved_track_picker",
        )
    with sv_col2:
        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        if st.button("Use Saved", use_container_width=True):
            chosen_sv = saved_list[picked_saved_idx]
            st.session_state.fetched_track_bytes = chosen_sv["bytes"]
            st.session_state.fetched_track_meta = chosen_sv["meta"]
            st.session_state.video_mp4 = None
            st.rerun()

if music_mode != "Upload Custom Audio" and st.session_state.fetched_track_bytes:
    t_meta = st.session_state.fetched_track_meta or {}
    st.caption(f"🎧 Active Track: **{t_meta.get('title', 'Track')}** ({t_meta.get('source', 'External')})")
    st.audio(
        st.session_state.fetched_track_bytes,
        format=f"audio/{(t_meta.get('ext') or '.mp3').lstrip('.')}",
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

    if st.button("2. Render Pro 9:16 Short", type="primary"):
        prog = st.progress(0.0, text="Rendering 9:16 MP4...")

        m_bytes: bytes | None = None
        m_ext = ".mp3"
        m_label = ""

        if music_mode == "Upload Custom Audio" and uploaded_music_file is not None:
            m_bytes = uploaded_music_file.getvalue()
            m_ext = (
                f".{uploaded_music_file.name.rsplit('.', 1)[-1].lower()}"
                if "." in uploaded_music_file.name
                else ".mp3"
            )
            m_label = f"Uploaded ({uploaded_music_file.name})"
        elif st.session_state.fetched_track_bytes:
            m_bytes = st.session_state.fetched_track_bytes
            t_meta = st.session_state.fetched_track_meta or {}
            m_ext = t_meta.get("ext") or ".mp3"
            m_label = f"{t_meta.get('source', 'External')}: {t_meta.get('title', 'Track')[:32]}"

        mp4_out, m_note = vbuilder.render_verified_matchup_video(
            plan=plan,
            transition_style=transition_style,
            visual_filter=visual_filter,
            accent_color=accent_color,
            show_labels=bool(show_labels),
            show_ranks=bool(show_ranks),
            images_per_side=int(images_per_side),
            music_volume=float(music_volume),
            loop_music=bool(loop_music),
            duration_sec=int(duration_sec),
            fps=24,
            selected_music_bytes=m_bytes,
            selected_music_ext=m_ext,
            selected_music_label=m_label,
            progress_callback=lambda p, txt: prog.progress(p, text=txt),
        )
        prog.empty()
        if mp4_out:
            st.session_state.video_mp4 = mp4_out
            st.session_state.video_music_note = m_note
            st.success("Pro 9:16 MP4 rendered successfully.")
        else:
            st.warning(m_note)

if st.session_state.video_mp4:
    st.subheader("Pro 9:16 Cinema Video Player")
    if st.session_state.video_music_note:
        st.caption(f"🎵 {st.session_state.video_music_note}")

    size_mb = len(st.session_state.video_mp4) / (1024 * 1024)
    _, vid_col, info_col, _ = st.columns([1.1, 1.3, 1.8, 1.1])

    with vid_col:
        st.markdown(
            """
            <div class="cinema-deck">
                <div class="cinema-pill">9:16 Cinema Deck • 1080×1920</div>
            """,
            unsafe_allow_html=True,
        )
        st.video(st.session_state.video_mp4, width=300, loop=False)
        st.markdown("</div>", unsafe_allow_html=True)

    with info_col:
        st.markdown("### Production & Playback Inspector")
        c_m1, c_m2, c_m3 = st.columns(3)
        c_m1.metric("Duration", f"{duration_sec}s")
        c_m2.metric("Images / Side", f"{images_per_side}")
        c_m3.metric("File Size", f"{size_mb:.2f} MB")

        st.write(f"• **Filter & Accent:** `{visual_filter}` • `{accent_color}`")
        st.write(f"• **Transition:** `{transition_style}`")
        st.write(
            f"• **Overlays:** Ranks `{'On' if show_ranks else 'Off'}` • Names `{'On' if show_labels else 'Off'}`"
        )

        st.markdown(
            f"""
            <div class="chapter-card">
                <strong>Scene & Chapter Map ({duration_sec}s):</strong><br/>
                • <b>00:00</b> — Side A Lineup Reveal<br/>
                • <b>~{int(duration_sec * 0.42):02d}s</b> — Mid-Video Blur Callout<br/>
                • <b>~{int(duration_sec * 0.54):02d}s</b> — Side B Rival Reveal & Finale Card
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
        st.download_button(
            label="⬇ Download Pro 9:16 Short (.mp4)",
            data=st.session_state.video_mp4,
            file_name="matchup_cinema_short_9x16.mp4",
            mime="video/mp4",
            type="primary",
            use_container_width=True,
        )

    if plan is not None:
        meta = vbuilder.build_shorts_metadata(plan)
        with st.expander("Ready-to-Post Shorts Title, Description & Hashtags"):
            st.text_input("Suggested Title", value=meta["title"])
            st.text_area("Suggested Description", value=meta["description"], height=120)
            st.text_input("Suggested Hashtags", value=meta["hashtags"])