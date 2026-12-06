from __future__ import annotations

from pathlib import Path
import streamlit as st

import video_short_builder as vbuilder

st.set_page_config(
    page_title="9:16 Short Video Generator",
    page_icon="🎬",
    layout="wide",
)

st.title("9:16 Short Video Generator")
st.caption(
    "Generate a 9:16 video first, preview it in the cinema player, and click Edit Video to open the dedicated editor page."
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


def _init_generator_state() -> None:
    defaults = {
        "video_plan": None,
        "editor_project_plan": None,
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
        "open_editor_requested": False,
        "last_rendered_duration": 24,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


_init_generator_state()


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


def _reset_generator() -> None:
    st.session_state.video_plan = None
    st.session_state.editor_project_plan = None
    st.session_state.video_mp4 = None
    st.session_state.video_music_note = ""
    st.session_state.fetched_track_bytes = None
    st.session_state.fetched_track_meta = None
    st.session_state.topic_input = ""
    st.session_state.open_editor_requested = False
    st.session_state.editor_nonce += 1


def _open_editor_with_project() -> None:
    """Locks current project state into session_state and routes to the editor page."""
    raw_plan = st.session_state.get("video_plan")
    if isinstance(raw_plan, dict) and raw_plan.get("items"):
        locked_proj = vbuilder.StudioProjectState.from_dict(raw_plan).to_dict()
        st.session_state.video_plan = locked_proj
        st.session_state.editor_project_plan = vbuilder.StudioProjectState.from_dict(locked_proj).to_dict()

    st.session_state.open_editor_requested = True
    st.session_state.editor_nonce = int(st.session_state.get("editor_nonce", 0)) + 1

    if hasattr(st, "switch_page"):
        for target in ("pages/video_editor.py", "video_editor.py", "pages/9_16_Video_Editor.py"):
            try:
                st.switch_page(target)
                return
            except Exception:
                continue

    st.rerun()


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
        placeholder="e.g., Europe vs South America, Top 7 Wonders, PAK vs IND...",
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
        _reset_generator()
        st.rerun()

# 2. Look & Duration Controls
c1, c2, c3, c4, c5 = st.columns([1.0, 1.1, 1.1, 1.0, 1.0])
with c1:
    duration_sec = st.selectbox(
        "Duration", options=[15, 20, 24, 30, 40], index=2, format_func=lambda s: f"{s} sec"
    )
with c2:
    fps_val = st.selectbox(
        "Frame Rate", options=[24, 30], index=0, format_func=lambda f: f"{f} FPS"
    )
with c3:
    transition_style = st.selectbox(
        "Transition", options=vbuilder.TRANSITION_STYLES, index=0
    )
with c4:
    visual_filter = st.selectbox(
        "Color Grade", options=vbuilder.VISUAL_FILTERS, index=0
    )
with c5:
    accent_color = st.selectbox(
        "Accent Trim", options=list(vbuilder.ACCENT_PALETTES.keys()), index=0
    )

e_col1, e_col2 = st.columns(2)
with e_col1:
    show_ranks = st.checkbox("Show Rank / Scene Badges (#1, #2...)", value=True)
with e_col2:
    show_labels = st.checkbox("Show Scene Headlines & Subtitles", value=True)

# 3. Music & Audio Mixing
st.markdown("### Music & Audio")
m_mode_col, m_vol_col, m_fade_col, m_loop_col = st.columns([1.35, 1.05, 1.05, 0.65])
with m_mode_col:
    music_mode = st.selectbox(
        "Music Source",
        options=["Fetch From External Library", "Direct Audio URL", "Upload Custom Audio"],
        index=0,
    )
with m_vol_col:
    music_volume = st.slider("Volume", min_value=0.2, max_value=1.3, value=0.90, step=0.05)
with m_fade_col:
    music_fade_sec = st.slider("Fade In/Out (s)", min_value=0.2, max_value=3.0, value=1.2, step=0.2)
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

# 4. Generate Video Directly
if st.button("Generate 9:16 Video", type="primary", use_container_width=True):
    if not topic.strip():
        st.error("Please enter or select a topic first.")
    else:
        with st.spinner("Fetching images & building video plan..."):
            built = vbuilder.build_universal_scene_plan(
                topic=topic.strip(),
                per_side=int(images_per_side),
                requested_mode=requested_mode,
            )
            proj_obj = vbuilder.StudioProjectState.from_dict(built)
            proj_obj.duration_sec = int(duration_sec)
            proj_obj.fps = int(fps_val)
            proj_obj.transition_style = transition_style
            proj_obj.visual_filter = visual_filter
            proj_obj.accent_color = accent_color
            proj_obj.show_labels = bool(show_labels)
            proj_obj.show_ranks = bool(show_ranks)
            proj_obj.images_per_side = int(images_per_side)
            proj_obj.music_volume = float(music_volume)
            proj_obj.music_fade_sec = float(music_fade_sec)
            proj_obj.loop_music = bool(loop_music)
            built = proj_obj.to_dict()
            st.session_state.video_plan = built
            st.session_state.editor_project_plan = vbuilder.StudioProjectState.from_dict(built).to_dict()
            st.session_state.last_render_mode = built.get("mode", "Spotlight Showcase")
            st.session_state.last_rendered_duration = int(duration_sec)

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
            plan=built,
            transition_style=transition_style,
            visual_filter=visual_filter,
            accent_color=accent_color,
            show_labels=bool(show_labels),
            show_ranks=bool(show_ranks),
            images_per_side=int(images_per_side),
            music_volume=float(music_volume),
            music_fade_sec=float(music_fade_sec),
            loop_music=bool(loop_music),
            duration_sec=int(duration_sec),
            fps=int(fps_val),
            selected_music_bytes=m_bytes,
            selected_music_ext=m_ext,
            selected_music_label=m_label,
            progress_callback=lambda p, txt: prog.progress(p, text=txt),
        )
        prog.empty()
        if mp4_out:
            st.session_state.video_mp4 = mp4_out
            st.session_state.video_music_note = m_note
            st.session_state.open_editor_requested = False
            st.success("9:16 video created. Use 'Edit Video' below to open the editor page.")
        else:
            st.warning(m_note)

# 5. Video Player + Edit Video Trigger (Only after video is created)
if st.session_state.video_mp4:
    st.subheader("Generated Video Preview")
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
        st.markdown("### Video Actions")
        c_m1, c_m2, c_m3 = st.columns(3)
        c_m1.metric("Duration", f"{st.session_state.last_rendered_duration}s")
        c_m2.metric("Format", st.session_state.last_render_mode)
        c_m3.metric("File Size", f"{size_mb:.2f} MB")

        st.markdown(
            """
            <div class="chapter-card">
                <strong>Ready for Editing:</strong><br/>
                Open the dedicated editor page to modify scenes, add/remove slides, adjust timing weights, card shapes, captions, or re-render.
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
        act1, act2 = st.columns(2)
        with act1:
            if st.button("✏️ Edit Video", type="primary", use_container_width=True):
                _open_editor_with_project()
        with act2:
            st.download_button(
                label="⬇ Download (.mp4)",
                data=st.session_state.video_mp4,
                file_name="generated_short_9x16.mp4",
                mime="video/mp4",
                use_container_width=True,
            )

    # Inline fallback if multipage routing is not active in the current runner
    if st.session_state.get("open_editor_requested") and st.session_state.get("video_plan"):
        editor_file = Path("pages/video_editor.py")
        st.markdown("---")
        st.subheader("Dedicated Video Editor")
        if editor_file.exists():
            st.caption("Loaded editor workspace with your generated project.")
            exec(compile(editor_file.read_text(encoding="utf-8"), str(editor_file), "exec"), {})
        else:
            st.warning("`pages/video_editor.py` was not found in the current working directory.")