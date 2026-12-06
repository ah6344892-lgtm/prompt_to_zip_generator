from __future__ import annotations

from io import BytesIO
from pathlib import Path
from PIL import Image
import streamlit as st

import video_short_builder as vbuilder

try:
    st.set_page_config(
        page_title="9:16 Video Editor",
        page_icon="✂️",
        layout="wide",
    )
except Exception:
    pass

st.title("9:16 Video Editor")
st.caption(
    "Full timeline & scene editor for your generated 9:16 video. Edit scenes, add/remove slides, adjust motion & styling, and re-render."
)


def _init_editor_state() -> None:
    defaults = {
        "video_plan": None,
        "editor_project_plan": None,
        "video_mp4": None,
        "video_music_note": "",
        "editor_nonce": 0,
        "fetched_track_bytes": None,
        "fetched_track_meta": None,
        "last_render_mode": "Spotlight Showcase",
        "open_editor_requested": False,
        "last_rendered_duration": 24,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


_init_editor_state()


def _go_back_to_generator() -> None:
    st.session_state.open_editor_requested = False
    if hasattr(st, "switch_page"):
        for target in ("pages/video_generator.py", "video_generator.py", "pages/9_16_Video_Studio.py"):
            try:
                st.switch_page(target)
                return
            except Exception:
                continue
    st.rerun()


def _resolve_active_plan() -> dict | None:
    for key in ("editor_project_plan", "video_plan"):
        cand = st.session_state.get(key)
        if isinstance(cand, dict) and cand.get("items"):
            return vbuilder.StudioProjectState.from_dict(cand).to_dict()
    return None


top_l, top_r = st.columns([4.0, 1.2])
with top_r:
    if st.button("⬅ Back to Generator", use_container_width=True, key="ed_back_btn"):
        _go_back_to_generator()

plan: dict | None = _resolve_active_plan()

if not plan:
    st.warning("No generated video project found in session yet. Please generate a video first.")
    st.stop()

proj = vbuilder.StudioProjectState.from_dict(plan)
nonce = int(st.session_state.get("editor_nonce", 0))

st.info(f"Loaded Project: **{proj.topic or 'Untitled Short'}** • Mode: **{proj.mode}** • Scenes: **{len(proj.items)}**")

# Project & Text Settings
st.markdown("### Project & Captions")
p1, p2, p3 = st.columns(3)
with p1:
    proj.topic = st.text_input("Video Topic / Title", value=proj.topic, key=f"ed_topic_{nonce}")
with p2:
    mode_options = ["Spotlight Showcase", "Versus Split", "Top List", "Story Montage"]
    proj.mode = st.selectbox(
        "Layout Mode",
        options=mode_options,
        index=mode_options.index(proj.mode) if proj.mode in mode_options else 0,
        key=f"ed_mode_{nonce}",
    )
with p3:
    acc_options = list(vbuilder.ACCENT_PALETTES.keys())
    proj.accent_color = st.selectbox(
        "Accent Trim",
        options=acc_options,
        index=acc_options.index(proj.accent_color) if proj.accent_color in acc_options else 0,
        key=f"ed_accent_{nonce}",
    )

t1, t2, t3 = st.columns(3)
with t1:
    proj.overlay_text = st.text_input(
        "Mid Callout Headline", value=proj.overlay_text, key=f"ed_callout_{nonce}"
    )
with t2:
    proj.callout_subtext = st.text_input(
        "Mid Callout Subtext", value=proj.callout_subtext, key=f"ed_subtext_{nonce}"
    )
with t3:
    proj.finale_cta = st.text_input(
        "Finale Banner CTA", value=proj.finale_cta, key=f"ed_finale_{nonce}"
    )

if proj.mode == "Versus Split":
    s_l, s_r = st.columns(2)
    with s_l:
        proj.left_side = st.text_input("Left Side Name", value=proj.left_side, key=f"ed_left_{nonce}")
    with s_r:
        proj.right_side = st.text_input(
            "Right Side Name", value=proj.right_side, key=f"ed_right_{nonce}"
        )

# Render & Visual Controls
st.markdown("### Render & Visual Polish")
dur_options = [15, 20, 24, 30, 40]
fps_options = [24, 30]
cnt_options = [5, 6, 7, 8]

r1, r2, r3, r4, r5 = st.columns(5)
with r1:
    proj.duration_sec = st.selectbox(
        "Duration",
        options=dur_options,
        index=dur_options.index(proj.duration_sec) if proj.duration_sec in dur_options else 2,
        format_func=lambda s: f"{s} sec",
        key=f"ed_dur_{nonce}",
    )
with r2:
    proj.fps = st.selectbox(
        "FPS",
        options=fps_options,
        index=fps_options.index(proj.fps) if proj.fps in fps_options else 0,
        format_func=lambda f: f"{f} FPS",
        key=f"ed_fps_{nonce}",
    )
with r3:
    proj.transition_style = st.selectbox(
        "Default Transition",
        options=vbuilder.TRANSITION_STYLES,
        index=vbuilder.TRANSITION_STYLES.index(proj.transition_style)
        if proj.transition_style in vbuilder.TRANSITION_STYLES
        else 0,
        key=f"ed_tr_{nonce}",
    )
with r4:
    proj.visual_filter = st.selectbox(
        "Color Grade",
        options=vbuilder.VISUAL_FILTERS,
        index=vbuilder.VISUAL_FILTERS.index(proj.visual_filter)
        if proj.visual_filter in vbuilder.VISUAL_FILTERS
        else 0,
        key=f"ed_flt_{nonce}",
    )
with r5:
    proj.images_per_side = st.selectbox(
        "Count / Side",
        options=cnt_options,
        index=cnt_options.index(proj.images_per_side) if proj.images_per_side in cnt_options else 2,
        key=f"ed_cnt_{nonce}",
    )

v1, v2, v3, v4 = st.columns(4)
with v1:
    proj.show_labels = st.checkbox("Show Headlines", value=proj.show_labels, key=f"ed_lbl_{nonce}")
with v2:
    proj.show_ranks = st.checkbox("Show Rank Badges", value=proj.show_ranks, key=f"ed_rnk_{nonce}")
with v3:
    proj.enable_mid_callout = st.checkbox(
        "Mid Callout Overlay", value=proj.enable_mid_callout, key=f"ed_mid_{nonce}"
    )
with v4:
    proj.enable_finale_banner = st.checkbox(
        "Finale Banner", value=proj.enable_finale_banner, key=f"ed_fin_{nonce}"
    )

w1, w2, w3, w4 = st.columns([1.4, 1.1, 1.0, 1.0])
with w1:
    proj.watermark_text = st.text_input(
        "Watermark Text", value=proj.watermark_text, placeholder="e.g., @YourChannel", key=f"ed_wm_{nonce}"
    )
with w2:
    proj.watermark_pos = st.selectbox(
        "Watermark Position",
        options=vbuilder.WATERMARK_POSITIONS,
        index=vbuilder.WATERMARK_POSITIONS.index(proj.watermark_pos)
        if proj.watermark_pos in vbuilder.WATERMARK_POSITIONS
        else 2,
        key=f"ed_wmp_{nonce}",
    )
with w3:
    proj.vignette_strength = st.slider(
        "Vignette",
        min_value=0.0,
        max_value=0.75,
        value=float(proj.vignette_strength),
        step=0.05,
        key=f"ed_vig_{nonce}",
    )
with w4:
    proj.grain_strength = st.slider(
        "Film Grain",
        min_value=0.0,
        max_value=0.12,
        value=float(proj.grain_strength),
        step=0.01,
        key=f"ed_grn_{nonce}",
    )

# Add Custom Scene Slide
st.markdown("### Add Custom Scene")
add_c1, add_c2, add_c3, add_c4 = st.columns([1.4, 1.4, 1.4, 0.8])
with add_c1:
    new_scene_label = st.text_input(
        "New Scene Title", placeholder="e.g., Bonus Highlight", key=f"ed_new_lbl_{nonce}"
    )
with add_c2:
    new_scene_sub = st.text_input(
        "Subtitle", placeholder="e.g., Editor Pick", key=f"ed_new_sub_{nonce}"
    )
with add_c3:
    new_scene_img = st.file_uploader(
        "Scene Image (Optional)", type=["png", "jpg", "jpeg", "webp"], key=f"ed_new_img_{nonce}"
    )
with add_c4:
    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    if st.button("➕ Add Scene", use_container_width=True, key=f"ed_add_btn_{nonce}"):
        if new_scene_img is not None:
            raw_b = new_scene_img.getvalue()
            ok, msg = vbuilder.validate_image_bytes(raw_b, min_dim=80)
            img_b = (
                raw_b
                if ok
                else vbuilder.make_slate_image(new_scene_label or "Custom Scene", proj.accent_color)
            )
            if not ok:
                st.warning(f"{msg} Used slate image instead.")
        else:
            img_b = vbuilder.make_slate_image(new_scene_label or "Custom Scene", proj.accent_color)

        side_val = "Left" if proj.mode == "Versus Split" else "Main"
        new_clip = vbuilder.SceneClip(
            label=(new_scene_label or f"Scene #{len(proj.items) + 1}").strip(),
            subtitle=(new_scene_sub or proj.topic or "Custom").strip(),
            side=side_val,
            status="Added in Editor",
            image=img_b,
            sig=vbuilder.compute_image_signature(img_b),
            selected=True,
            motion="Ken Burns Zoom In",
            transition=proj.transition_style,
            card_shape="Rounded Card" if proj.mode != "Versus Split" else "Circle Medal",
            zoom_focus=vbuilder.detect_subject_focus(img_b),
        ).to_dict()
        proj.items.append(new_clip)
        proj.sync_sides()
        saved_dict = proj.to_dict()
        st.session_state.video_plan = saved_dict
        st.session_state.editor_project_plan = saved_dict
        st.session_state.editor_nonce = nonce + 1
        st.rerun()

# Scene Timeline Cards
st.markdown("### Scenes & Timeline Clips")
updated_items: list[dict] = []
delete_indices: set[int] = set()

for idx, raw_item in enumerate(proj.items):
    clip = vbuilder.SceneClip.from_dict(raw_item)
    with st.expander(
        f"Scene #{idx + 1}: {clip.label} ({clip.side}) — {'Active' if clip.selected else 'Muted'}",
        expanded=(idx < 2),
    ):
        col_img, col_meta, col_ctrl = st.columns([1.0, 1.8, 1.6])
        with col_img:
            if clip.image:
                try:
                    st.image(Image.open(BytesIO(clip.image)), use_container_width=True)
                except Exception:
                    st.caption("Preview unavailable")
            clip.selected = st.checkbox(
                "Include in Render", value=clip.selected, key=f"ed_sel_{nonce}_{idx}"
            )
            if st.button("🗑 Remove Scene", key=f"ed_del_{nonce}_{idx}", use_container_width=True):
                delete_indices.add(idx)

        with col_meta:
            clip.label = st.text_input(
                "Headline", value=clip.label, key=f"ed_lbl_item_{nonce}_{idx}"
            )
            clip.subtitle = st.text_input(
                "Subtitle", value=clip.subtitle, key=f"ed_sub_item_{nonce}_{idx}"
            )
            clip.duration_weight = st.slider(
                "Timing Weight",
                min_value=0.25,
                max_value=3.0,
                value=float(clip.duration_weight),
                step=0.25,
                key=f"ed_wgt_{nonce}_{idx}",
            )

        with col_ctrl:
            clip.motion = st.selectbox(
                "Motion Style",
                options=vbuilder.MOTION_STYLES,
                index=vbuilder.MOTION_STYLES.index(clip.motion)
                if clip.motion in vbuilder.MOTION_STYLES
                else 0,
                key=f"ed_mot_{nonce}_{idx}",
            )
            clip.transition = st.selectbox(
                "Entry Transition",
                options=vbuilder.TRANSITION_STYLES,
                index=vbuilder.TRANSITION_STYLES.index(clip.transition)
                if clip.transition in vbuilder.TRANSITION_STYLES
                else 0,
                key=f"ed_trn_{nonce}_{idx}",
            )
            clip.card_shape = st.selectbox(
                "Frame Shape",
                options=vbuilder.CARD_SHAPES,
                index=vbuilder.CARD_SHAPES.index(clip.card_shape)
                if clip.card_shape in vbuilder.CARD_SHAPES
                else 0,
                key=f"ed_shp_{nonce}_{idx}",
            )
            repl_file = st.file_uploader(
                "Replace Image",
                type=["png", "jpg", "jpeg", "webp"],
                key=f"ed_rep_{nonce}_{idx}",
            )
            if repl_file is not None:
                rb = repl_file.getvalue()
                ok, _ = vbuilder.validate_image_bytes(rb, min_dim=80)
                if ok:
                    clip.image = rb
                    clip.sig = vbuilder.compute_image_signature(rb)
                    clip.zoom_focus = vbuilder.detect_subject_focus(rb)

    if idx not in delete_indices:
        updated_items.append(clip.to_dict())

if delete_indices:
    proj.items = updated_items
    proj.sync_sides()
    saved_dict = proj.to_dict()
    st.session_state.video_plan = saved_dict
    st.session_state.editor_project_plan = saved_dict
    st.session_state.editor_nonce = nonce + 1
    st.rerun()

proj.items = updated_items
proj.sync_sides()
synced_plan = proj.to_dict()
st.session_state.video_plan = synced_plan
st.session_state.editor_project_plan = synced_plan

# Re-Render Edited Video
st.markdown("---")
if st.button("🎬 Render Edited 9:16 Video", type="primary", use_container_width=True, key=f"ed_render_{nonce}"):
    prog = st.progress(0.0, text="Re-rendering edited 9:16 MP4...")
    m_bytes = st.session_state.get("fetched_track_bytes")
    t_meta = st.session_state.get("fetched_track_meta") or {}
    m_ext = t_meta.get("ext") or ".mp3"
    m_label = (
        f"{t_meta.get('source', 'External')}: {t_meta.get('title', 'Track')[:32]}"
        if m_bytes
        else ""
    )

    mp4_out, m_note = vbuilder.render_universal_short_video(
        plan=synced_plan,
        transition_style=proj.transition_style,
        visual_filter=proj.visual_filter,
        accent_color=proj.accent_color,
        show_labels=proj.show_labels,
        show_ranks=proj.show_ranks,
        images_per_side=proj.images_per_side,
        music_volume=proj.music_volume,
        music_fade_sec=proj.music_fade_sec,
        loop_music=proj.loop_music,
        duration_sec=proj.duration_sec,
        fps=proj.fps,
        selected_music_bytes=m_bytes,
        selected_music_ext=m_ext,
        selected_music_label=m_label,
        progress_callback=lambda p, txt: prog.progress(p, text=txt),
    )
    prog.empty()
    if mp4_out:
        st.session_state.video_mp4 = mp4_out
        st.session_state.video_music_note = m_note
        st.session_state.last_render_mode = proj.mode
        st.session_state.last_rendered_duration = int(proj.duration_sec)
        st.success("Edited 9:16 video rendered successfully.")
        st.rerun()
    else:
        st.warning(m_note)

if st.session_state.get("video_mp4"):
    st.subheader("Updated Video Preview")
    if st.session_state.get("video_music_note"):
        st.caption(f"🎵 {st.session_state.video_music_note}")
    _, p_col, d_col, _ = st.columns([1.2, 1.3, 1.5, 1.2])
    with p_col:
        st.video(st.session_state.video_mp4, width=290, loop=False)
    with d_col:
        st.download_button(
            label="⬇ Download Edited (.mp4)",
            data=st.session_state.video_mp4,
            file_name="edited_short_9x16.mp4",
            mime="video/mp4",
            use_container_width=True,
        )
        meta_pack = vbuilder.build_shorts_metadata(synced_plan)
        st.text_area("Suggested Title", value=meta_pack["title"], height=68, key=f"ed_meta_t_{nonce}")
        st.text_area("Suggested Hashtags", value=meta_pack["hashtags"], height=68, key=f"ed_meta_h_{nonce}")