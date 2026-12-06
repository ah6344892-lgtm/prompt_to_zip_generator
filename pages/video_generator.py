from __future__ import annotations

import streamlit as st

import pro_timeline_editor as timeline_editor
import video_short_builder as vbuilder

st.set_page_config(
    page_title="Universal 9:16 Pro Video Studio",
    page_icon="🎬",
    layout="wide",
)

st.title("Universal 9:16 Pro Video Studio")
st.caption(
    "Build any 9:16 short style — Versus Split, Top List Countdown, Story Montage, or Spotlight Showcase — "
    "with the Pro Timeline Editor, custom scenes, external music mixing, and cinema preview."
)

PRESET_TOPICS = [
    "Custom Topic...",
    "Europe vs South America",
    "Top 7 Wonders of the World",
    "Golden Age Story Montage",
    "PAK vs IND",
    "Luxury Supercars Showcase",
]

DRAMATIC_MUSIC_QUERIES = [
    "dark dramatic synth beat",
    "deep bass electronic rhythm",
    "dramatic vocal chant beat",
    "intense sports anthem",
]


def _init_studio_state() -> None:
    defaults = {
        "video_plan": None,
        "video_mp4": None,
        "video_music_note": "",
        "editor_nonce": 0,
        "topic_input": "",
        "ext_music_results": [],
        "fetched_track_bytes": None,
        "fetched_track_meta": None,
        "saved_session_tracks": [],
        "music_query_input": DRAMATIC_MUSIC_QUERIES[0],
        "last_render_mode": "Spotlight Showcase",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


_init_studio_state()


def _mark_dirty() -> None:
    st.session_state.video_mp4 = None


def _register_loaded_track(data: bytes, title: str, source: str, ext: str) -> None:
    st.session_state.fetched_track_bytes = data
    meta = {"title": title, "source": source, "ext": ext}
    st.session_state.fetched_track_meta = meta
    st.session_state.video_mp4 = None

    existing = [
        t
        for t in st.session_state.saved_session_tracks
        if t.get("title") == title and t.get("source") == source
    ]
    if not existing:
        st.session_state.saved_session_tracks.append({"bytes": data, "meta": meta})
        st.session_state.saved_session_tracks = st.session_state.saved_session_tracks[-8:]


def _on_preset_change() -> None:
    chosen = st.session_state.get("preset_selector", "Custom Topic...")
    if chosen != "Custom Topic...":
        st.session_state.topic_input = chosen


def _on_music_vibe_change() -> None:
    chosen_q = st.session_state.get("music_vibe_selector", "")
    if chosen_q:
        st.session_state.music_query_input = chosen_q


def _reset_studio() -> None:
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

# 1. Top Brief & Format Bar
p_col, t_col, mode_col, n_col, rst_col = st.columns([1.05, 1.75, 1.15, 0.8, 0.7])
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
        "Video Topic / Title",
        key="topic_input",
        placeholder="Any topic: Europe vs South America, Top 7 Wonders, Morning Story...",
    )
with mode_col:
    requested_mode = st.selectbox(
        "Video Format",
        options=vbuilder.VIDEO_MODES,
        index=0,
    )
with n_col:
    images_per_side = st.selectbox(
        "Count / Side",
        options=[7, 8, 6, 5],
        index=0,
        format_func=lambda n: f"{n}",
    )
with rst_col:
    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    if st.button("Reset", use_container_width=True):
        _reset_studio()
        st.rerun()

# 2. Global Cinema & Look Controls
c1, c2, c3, c4 = st.columns(4)
with c1:
    duration_sec = st.selectbox(
        "Duration", options=[15, 20, 24, 30], index=2, format_func=lambda s: f"{s} sec"
    )
with c2:
    transition_style = st.selectbox(
        "Default Transition", options=vbuilder.TRANSITION_STYLES, index=0
    )
with c3:
    visual_filter = st.selectbox(
        "Master Color Grade", options=vbuilder.VISUAL_FILTERS, index=0
    )
with c4:
    accent_color = st.selectbox(
        "Accent Trim", options=list(vbuilder.ACCENT_PALETTES.keys()), index=0
    )

e_col1, e_col2 = st.columns(2)
with e_col1:
    show_ranks = st.checkbox("Show Rank / Scene Badges (#1, #2...)", value=True)
with e_col2:
    show_labels = st.checkbox("Show Scene Headlines & Subtitles", value=True)

# 3. External Music & Audio Mixing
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
            placeholder="https://example.com/background-beat.mp3",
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
            "Audio Vibe",
            options=DRAMATIC_MUSIC_QUERIES,
            index=0,
            key="music_vibe_selector",
            on_change=_on_music_vibe_change,
        )
    with s_col2:
        st.text_input(
            "Search External Music",
            key="music_query_input",
            placeholder="e.g., dark dramatic synth beat, acoustic story...",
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
    st.caption(
        f"🎧 Active Track: **{t_meta.get('title', 'Track')}** ({t_meta.get('source', 'External')})"
    )
    st.audio(
        st.session_state.fetched_track_bytes,
        format=f"audio/{(t_meta.get('ext') or '.mp3').lstrip('.')}",
    )

# 4. Step 1: Build Scene Plan or Start Blank Pro Timeline
b_step1, b_blank = st.columns([1.6, 1.0])
with b_step1:
    if st.button("1. Build Scene Plan & Fetch Images", type="primary", use_container_width=True):
        if not topic.strip():
            st.error("Please enter or select a topic first.")
        else:
            with st.spinner("Building 9:16 scene plan and fetching fresh unique images..."):
                built = vbuilder.build_universal_scene_plan(
                    topic=topic.strip(),
                    per_side=int(images_per_side),
                    requested_mode=requested_mode,
                )
                st.session_state.video_plan = built
                st.session_state.last_render_mode = built.get("mode", "Spotlight Showcase")
                st.session_state.video_mp4 = None
                st.session_state.video_music_note = ""
                st.session_state.editor_nonce += 1
with b_blank:
    if st.button("Start Blank Pro Timeline", use_container_width=True):
        chosen_mode = vbuilder.detect_video_mode(topic.strip() or "Custom Short", requested_mode)
        left_s, right_s, sp = vbuilder.parse_matchup_sides(topic.strip() or "Side A vs Side B")
        blank_proj = vbuilder.StudioProjectState(
            topic=(topic.strip() or "Custom 9:16 Project"),
            mode=chosen_mode,
            left_side=left_s,
            right_side=right_s,
            sport=sp,
            idea="Blank Pro Timeline initialized. Add scenes and images in the editor below.",
            prompt=f"9:16 (1080x1920) [{chosen_mode}] custom timeline",
            items=[],
        )
        st.session_state.video_plan = blank_proj.to_dict()
        st.session_state.last_render_mode = chosen_mode
        st.session_state.video_mp4 = None
        st.session_state.editor_nonce += 1
        st.rerun()

plan = st.session_state.video_plan
if plan is not None:
    proj_obj = vbuilder.StudioProjectState.from_dict(plan)
    proj_obj.sync_sides()
    plan.clear()
    plan.update(proj_obj.to_dict())

    active_mode = plan.get("mode", "Spotlight Showcase")
    st.session_state.last_render_mode = active_mode

    st.subheader(f"Scene Plan • Mode: `{active_mode}`")
    st.info(plan.get("idea", ""))
    st.text_area("Generated Video Prompt", value=plan.get("prompt", ""), height=95)

    # 5. Pro Timeline & Scene Editor
    timeline_editor.render_pro_timeline_editor(
        plan=plan,
        active_mode=active_mode,
        images_per_side=int(images_per_side),
        duration_sec=int(duration_sec),
        accent_color=accent_color,
        nonce=int(st.session_state.editor_nonce),
        on_mutated=_mark_dirty,
    )

    # 6. Step 2: Render Final 9:16 MP4
    if st.button("2. Render Universal 9:16 Video", type="primary"):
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

        mp4_out, m_note = vbuilder.render_universal_short_video(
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
            st.session_state.last_render_mode = active_mode
            st.success("Universal 9:16 MP4 rendered successfully.")
        else:
            st.warning(m_note)

# 7. Pro 9:16 Cinema Video Player & Metadata Export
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
        c_m2.metric("Format", st.session_state.last_render_mode)
        c_m3.metric("File Size", f"{size_mb:.2f} MB")

        st.write(f"• **Grade & Accent:** `{visual_filter}` • `{accent_color}`")
        st.write(f"• **Default Transition:** `{transition_style}`")
        st.write(
            f"• **Overlays:** Badges `{'On' if show_ranks else 'Off'}` • Captions `{'On' if show_labels else 'Off'}`"
        )

        st.markdown(
            f"""
            <div class="chapter-card">
                <strong>Timeline Playback ({duration_sec}s):</strong><br/>
                • <b>00:00</b> — Opening Scenes, Motion & Framing<br/>
                • <b>Mid</b> — Custom Scene Weights, Transitions & Callouts<br/>
                • <b>End</b> — Closing Banner & Audio Fade-Out
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
        st.download_button(
            label="⬇ Download 9:16 Pro Short (.mp4)",
            data=st.session_state.video_mp4,
            file_name="universal_pro_short_9x16.mp4",
            mime="video/mp4",
            type="primary",
            use_container_width=True,
        )

    if plan is not None:
        meta = vbuilder.build_shorts_metadata(plan)
        with st.expander("Ready-to-Post Shorts Title, Description, Hashtags & Blueprint JSON"):
            st.text_input("Suggested Title", value=meta["title"])
            st.text_area("Suggested Description", value=meta["description"], height=120)
            st.text_input("Suggested Hashtags", value=meta["hashtags"])
            st.code(vbuilder.serialize_project_json(plan)[:4000], language="json")